"""Finish a rendered reel or story: voiceover, burned captions, sound effects, real logo, loudness. Deterministic.

Usage: python finish_video.py <workspace> reel|story [--variant en|ta] [--captions on|off] [--no-voice] [--force-voice]
  --variant ta  Tamil version: speaks each scene's Tamil-script line (`vo_voice_ta`, else `vo_ta`), captions in Tanglish (`vo_ta`, Latin
                letters) unless --captions off. Output 03-creatives/{kind}/{stem}_final_ta.mp4; the English final is never touched.

Reel : assemble the 5 clips (render-provider/assemble.py) -> fal MiniMax speech per scene (the English line from the Master Table)
       -> timed voice track -> /brand-edit compose (captions + voice) -> /brand-sound-effect (cuts, one hit, one accent)
       -> logo at logo_zones.reel -> loudness normalise -> 03-creatives/reel/reel_{post}_{date}_final.mp4
Story: assemble the clip -> hold the closing frame -> sound effects -> logo at logo_zones.story -> loudness -> ..._final.mp4
Completion markers are appended to _system/logs/{slug}-brand-edit-log.md and -sound-effect-log.md (the conductor reads them).

Needs: ffmpeg, FAL_KEY (voice), the engines in brand-edit and brand-sound-effect (uv venv for the SFX engine,
override its path with RR_SFX_VENV). Optional routine.json keys: "voice", "caption": {"fontfile", "font", "size"}.
Voice providers ("voice": {"provider": ...}):
  minimax (default)  {"voice_id": "Wise_Woman", "speed": 1.05}                         English, via fal; needs FAL_KEY
  sarvam             {"language": "ta-IN"|"en-IN"|"hi-IN"..., "model": "bulbul:v3", "speaker": "kavitha", "pace": 1.0}
                     Indian languages incl. Tamil; needs SARVAM_API_KEY in the workspace .env. The line spoken is the scene's
                     "vo_voice" if set, else "vo_ta" for ta-IN, else "vo_en". Captions follow the same language.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from rr_common import CREATIVES, SYSTEM, brand_context, env_value, load_routine, log, logo_zone_for, workspace, write_zone_sidecar

for _p in (Path(__file__).resolve().parents[2] / "harness-layer" / "scripts",):
    sys.path.insert(0, str(_p))
import gateway as gw  # noqa: E402  (retries, money cap, black box)

SKILLS = Path(__file__).resolve().parents[2]
RP = SKILLS / "render-provider" / "scripts"
EDIT_ENGINE = SKILLS / "brand-edit" / "engine"
SFX_ENGINE = SKILLS / "brand-sound-effect" / "engine"
SFX_VENV = os.environ.get("RR_SFX_VENV", str(Path.home() / ".claude-video-skills-data" / "soundeffects-venv"))
TTS = "fal-ai/minimax/speech-2.6-hd"


def run(cmd, cwd=None, env=None):
    p = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode:
        sys.exit(f"failed: {' '.join(str(c) for c in cmd[:4])}...\n{p.stdout[-800:]}\n{p.stderr[-800:]}")
    return p.stdout


def fal(ws, url, body=None):
    """POST = a paid speech job (money cap kind tts, retries, black box); GET = free status/result (retries only)."""
    hdr = {"Authorization": f"Key {env_value(ws, 'FAL_KEY')}", "Content-Type": "application/json"}
    data = json.dumps(body).encode() if body else None
    one = lambda: gw.http("POST" if data else "GET", url, hdr, data, 120)
    try:
        if data:
            code, raw = gw.paid(ws, "finish_video/fal_tts", "fal", TTS, "tts", one, request=data, use_cache=False)
        else:
            code, raw, _h, _n = gw.retry(one)
    except gw.Stop as e:
        sys.exit(str(e))
    if code >= 400 or code == 0:
        sys.exit(f"fal failed: HTTP {code} {raw.decode(errors='replace')[:300]}")
    return json.loads(raw.decode())


def sarvam_tts(ws, voice, text, dest):
    """Sarvam Bulbul text-to-speech -> WAV file. POST https://api.sarvam.ai/text-to-speech, header api-subscription-key,
    answer {"audios": [base64 WAV]}. Max 2500 characters per request for bulbul:v3."""
    import base64
    key = env_value(ws, "SARVAM_API_KEY")
    if not key:
        sys.exit("blocked_missing_secret: SARVAM_API_KEY not set (workspace .env)")
    body = {"text": text[:2500], "language_code": voice.get("language", "ta-IN"), "model": voice.get("model", "bulbul:v3"),
            "speaker": voice.get("speaker", "kavitha"), "pace": voice.get("pace", 1.0), "speech_sample_rate": 48000, "output_audio_codec": "wav"}
    payload = json.dumps(body).encode()
    one = lambda: gw.http("POST", os.environ.get("SARVAM_TTS_URL", "https://api.sarvam.ai/text-to-speech"),
                          {"api-subscription-key": key, "Content-Type": "application/json"}, payload, 120)
    try:   # same text and settings = the saved audio (a re-speak at a new pace is a different request)
        code, raw = gw.paid(ws, "finish_video/sarvam_tts", "sarvam", body["model"], "tts", one, request=payload)
    except gw.Stop as e:
        sys.exit(str(e))
    if code >= 400 or code == 0:
        sys.exit(f"sarvam voice failed: HTTP {code} {raw.decode(errors='replace')[:300]}")
    data = json.loads(raw.decode())
    dest.write_bytes(base64.b64decode(data["audios"][0]))


def voice_text(item, voice, variant="en"):
    """The line a scene speaks. Tamil variant: Tamil-script vo_voice_ta, else vo_ta. English: vo_voice, else vo_en."""
    if variant == "ta":
        return item.get("vo_voice_ta") or item.get("vo_ta") or ""
    return item.get("vo_voice") or item.get("vo_en") or ""


def make_voice(ws, r, manifest, force, voice, variant="en"):
    """One TTS line per scene -> _system/render/vo/{scene}.mp3|wav -> vo_track.wav with each line at its scene start."""
    sarvam = voice.get("provider") == "sarvam"
    ext = "wav" if sarvam else "mp3"
    out = ws / SYSTEM / "render" / ("vo" if variant == "en" else f"vo_{variant}")
    out.mkdir(parents=True, exist_ok=True)
    jobs = {}
    for it in manifest["items"]:
        f = out / f"{it['id']}.{ext}"
        text = voice_text(it, voice, variant)
        if (f.exists() and not force) or not text:
            continue
        if sarvam:
            sarvam_tts(ws, voice, text, f)
            continue
        jobs[it["id"]] = fal(ws, f"https://queue.fal.run/{TTS}", {"prompt": text, "output_format": "url", "voice_setting": {
            "voice_id": voice.get("voice_id", "Wise_Woman"), "speed": voice.get("speed", 1.05), "english_normalization": True}})
    for sid, j in jobs.items():
        for _ in range(120):
            st = fal(ws, j["status_url"])
            if st.get("status") == "COMPLETED":
                break
            if st.get("status") in ("FAILED", "ERROR"):
                sys.exit(f"voice job failed for {sid}: {st}")
            gw._sleep(3)
        else:
            sys.exit(f"PENDING voice job {sid} (fal request {j.get('request_id')}): still running after 6 minutes. This script does not save the job id, so a re-run would submit and pay again: check fal first.")
        urllib.request.urlretrieve(fal(ws, j["response_url"])["audio"]["url"], out / f"{sid}.{ext}")
    # a spoken line must end before its scene does (0.5 s margin): re-speak faster once, else stop and ask for shorter copy
    for it in manifest["items"]:
        f = out / f"{it['id']}.{ext}"
        limit = it.get("duration", 0) - 0.5
        if not f.exists() or limit <= 0:
            continue
        d = audio_len(f)
        if d > limit:
            if not sarvam:
                print(f"WARNING: {it['id']} voice line is {d:.1f}s in a {it['duration']}s scene; shorten the line", flush=True)
                continue
            pace = round(voice.get("pace", 1.0) * d / limit * 1.03, 2)
            if pace > 1.4:
                sys.exit(f"voice line for {it['id']} is {d:.1f}s but the scene is {it['duration']}s (would need pace {pace}): shorten the line")
            sarvam_tts(ws, {**voice, "pace": pace}, voice_text(it, voice, variant), f)
            d2 = audio_len(f)
            print(f"  {it['id']}: line was {d:.1f}s for a {it['duration']}s scene; re-spoken at pace {pace} -> {d2:.1f}s", flush=True)
            if d2 > limit + 0.15:
                sys.exit(f"voice line for {it['id']} still {d2:.1f}s after speeding up: shorten the line")
    # place each line at its scene start (+0.3 s)
    inputs, filt, t0, labels = [], [], 0.0, []
    total = sum(it.get("duration", 0) for it in manifest["items"])
    for it in manifest["items"]:
        f = out / f"{it['id']}.{ext}"
        if f.exists():
            inputs += ["-i", str(f)]
            ms = int((t0 + 0.3) * 1000)
            filt.append(f"[{len(labels)}:a]adelay={ms}|{ms}[a{len(labels)}]")
            labels.append(f"[a{len(labels)}]")
        t0 += it.get("duration", 0)
    base = len(labels)
    inputs += ["-f", "lavfi", "-t", str(total), "-i", "anullsrc=r=48000:cl=stereo"]
    track = out / "vo_track.wav"
    run(["ffmpeg", "-loglevel", "error", "-y", *inputs, "-filter_complex",
         ";".join(filt) + f";[{base}:a]{''.join(labels)}amix=inputs={base + 1}:duration=first:normalize=0,aresample=48000[o]",
         "-map", "[o]", "-ac", "2", track])
    return track


def audio_len(p):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]).strip())


def sfx_events(manifest, lib_keys, story_dur=None):
    ev, t = [], 0.0
    items = manifest["items"]
    if manifest["kind"] == "story":
        d = story_dur or 7.5
        pick = lambda *ks: next((k for k in ks if k in lib_keys), None)
        for k, at in ((pick("cut_1", "whoosh"), 0.7), (pick("ui_1", "ui_pop"), d * 0.59), (pick("accent_1", "ding"), d * 0.8)):
            if k:
                ev.append({"sfx": k, "at_ms": int(at * 1000)})
        return ev
    cuts = [k for k in ("cut_1", "cut_2", "cut_3", "cut_4") if k in lib_keys] or ["whoosh"]
    if "hit_1" in lib_keys:
        ev.append({"sfx": "hit_1", "at_ms": 900})
    for i, it in enumerate(items):
        t += it.get("duration", 0)
        if i < len(items) - 1:
            ev.append({"sfx": cuts[i % len(cuts)], "at_ms": int(t * 1000)})
    if "accent_1" in lib_keys:
        ev.append({"sfx": "accent_1", "at_ms": int((t - 3.5) * 1000)})
    return sorted(ev, key=lambda e: e["at_ms"])


def main():
    a = sys.argv[1:]
    if len(a) < 2 or a[1] not in ("reel", "story"):
        sys.exit(__doc__)
    ws = workspace(a[0])
    kind = a[1]
    r = load_routine(ws)
    slug = r["slug"]
    ctx = brand_context(ws)
    zone = (ctx.get("logo_zones") or {}).get(kind)                     # the brand default; the render manifest's own logo_zone wins below
    logo = ws / (ctx.get("asset_paths") or {}).get("logo", "logo/none.png")
    mp = next(iter(sorted((ws / SYSTEM / "render").glob(f"{kind}_*/render.json"))), None)
    if not mp:
        sys.exit(f"no {kind} render manifest under _system/render/")
    m = json.loads(mp.read_text(encoding="utf-8"))
    zone, zone_src = logo_zone_for(m, ctx, kind)
    stem, fin = m["stem"], ws / SYSTEM / "render" / "finish"
    fin.mkdir(parents=True, exist_ok=True)
    outv = ws / CREATIVES / kind
    if kind == "reel":                                                   # a reel has its own folder (same rule as render_pack.out_base)
        outv = outv / re.match(r"reel_(.+?)(?:_\d{8})?$", stem).group(1)
    outv.mkdir(parents=True, exist_ok=True)

    variant = a[a.index("--variant") + 1] if "--variant" in a else "en"
    sfx = "" if variant == "en" else f"_{variant}"                      # suffix on every per-variant file
    captions_on = not ("--captions" in a and a[a.index("--captions") + 1] == "off")
    base_voice = r.get("voice", {})
    voice = {**base_voice, **base_voice.get("variants", {}).get(variant, {})}
    if voice.get("provider") == "sarvam":
        voice.setdefault("language", "ta-IN" if variant == "ta" else "en-IN")
    run([sys.executable, RP / "assemble.py", mp.relative_to(ws), "--captions", "ta" if variant == "ta" else "en"], cwd=ws)
    srt = outv / f"{stem}{sfx}.srt"
    if variant != "en":
        (outv / f"{stem}.srt").replace(srt)
    base = outv / f"{stem}.mp4"
    cur = base
    sfx_dir = ws / SYSTEM / "render" / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)

    if kind == "reel":
        if "--no-voice" not in a:
            track = make_voice(ws, r, m, "--force-voice" in a, voice, variant)
            cap = r.get("caption", {})
            plan = {"input": str(base), "output": str(outv / f"{stem}_edit{sfx}.mp4"),
                    "captions": {"srt": str(srt), "fontfiles": [cap.get("fontfile", "C:/Windows/Fonts/bahnschrift.ttf")],
                                 "font": cap.get("font", "Bahnschrift"), "size": cap.get("size", 86), "bold": True, "chunk_words": 3,
                                 "uppercase": True, "text": "FBF8F6", "box": "CD131A", "box_alpha": 0, "pad": 22, "margin_v": 480,
                                 "end_s": sum(i.get("duration", 0) for i in m["items"])},
                    "audio": [{"wav": str(track), "gain_db": 0}]}
            if not captions_on:
                plan.pop("captions")
            (fin / f"{kind}_compose{sfx}.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
            run([sys.executable, EDIT_ENGINE / "finish.py", "compose", fin / f"{kind}_compose{sfx}.json"], env=dict(os.environ, PYTHONIOENCODING="utf-8"))
            cur = outv / f"{stem}_edit{sfx}.mp4"
            (ws / SYSTEM / "logs").mkdir(parents=True, exist_ok=True)
            with open(ws / SYSTEM / "logs" / f"{slug}-brand-edit-log.md", "a", encoding="utf-8") as f:
                f.write(f"- {time.strftime('%Y-%m-%d')} · compose (captions + voiceover) · {base.name} -> {cur}\n")
    else:
        hold = float(r.get("story_hold_s", 2.5))
        if hold > 0:  # keep the CTA on screen: freeze the last frame
            held = fin / f"{stem}_held.mp4"
            run(["ffmpeg", "-loglevel", "error", "-y", "-i", base, "-vf", f"tpad=stop_mode=clone:stop_duration={hold},fps=30,format=yuv420p",
                 "-an", "-c:v", "libx264", "-crf", "18", held])
            cur = held

    # sound effects (cuts, one hit, one accent) mixed onto the current cut
    lib = json.loads((ws / SYSTEM / f"{slug}-sfx-library.json").read_text(encoding="utf-8")) if (ws / SYSTEM / f"{slug}-sfx-library.json").exists() else {}
    dur = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", cur]).strip())
    ev = sfx_events(m, set(lib.keys()), dur)
    evf = sfx_dir / f"{kind}_events{sfx}.json"
    evf.write_text(json.dumps(ev, indent=1), encoding="utf-8")
    sfx_mix = fin / f"_{kind}_sfx{sfx}.mp4"
    env = dict(os.environ, UV_PROJECT_ENVIRONMENT=SFX_VENV, PYTHONIOENCODING="utf-8")
    run(["uv", "run", "python", SFX_ENGINE / "build_sfx_track.py", "--events", evf, "--video", cur, "--output", sfx_dir / f"{kind} - SFX Track{sfx}.wav",
         "--client-id", slug, "--brand-slug", slug, "--library", ws / SYSTEM / f"{slug}-sfx-library.json", "--mux-out", sfx_mix, "--allow-violations"],
        cwd=SFX_ENGINE, env=env)

    # logo, then loudness
    staged = sfx_mix
    if zone and logo.exists():
        stamped = fin / f"_{kind}_logo{sfx}.mp4"
        run([sys.executable, RP / "stamp_logo_video.py", sfx_mix, logo, "--x-pct", zone["x_pct"], "--y-pct", zone["y_pct"], "--w-pct", zone["w_pct"], "--out", stamped])
        staged = stamped
    final = outv / f"{stem}_final{sfx}.mp4"
    if zone and logo.exists():
        write_zone_sidecar(final, zone, zone_src)                       # QA checks the logo where it was really stamped
    run(["ffmpeg", "-loglevel", "error", "-y", "-i", staged, "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", final])
    (ws / SYSTEM / "logs").mkdir(parents=True, exist_ok=True)
    with open(ws / SYSTEM / "logs" / f"{slug}-sound-effect-log.md", "a", encoding="utf-8") as f:
        f.write(f"- {time.strftime('%Y-%m-%d')} · {cur.name} -> {final} · {len(ev)} events · rights_status unverified_assets_used (check before paid use)\n")
    log(ws, slug, "finish_video", kind=kind, final=str(final))
    print(f"finished {kind}: {final}")


if __name__ == "__main__":
    main()
