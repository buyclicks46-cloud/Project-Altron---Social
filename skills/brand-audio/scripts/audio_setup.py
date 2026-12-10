#!/usr/bin/env python3
"""brand-audio: the brand's voice (and sound-effect source) setup. Never prints a key.

  python -I audio_setup.py voices   <ws>                         free: ElevenLabs account voices (labels, preview) + Sarvam
                                                                 bulbul:v3 speakers -> 01-brand/audio/voice-options.json
  python -I audio_setup.py previews <ws> --voices ID,ID          free: ElevenLabs' own preview clips -> 01-brand/audio/samples/
  python -I audio_setup.py sample   <ws> --provider sarvam|elevenlabs --voices a,b --text "..." [--lang en-IN] [--pace 1.0]
                                                                 [--model eleven_multilingual_v2]   PAID: one line per voice
  python -I audio_setup.py save     <ws> --provider sarvam|elevenlabs --voice ID [--name N] [--status provisional|approved]
                                    [--route library|clone] [--profile DIR] [--model M] [--pace P] [--lang L] [--character NAME]
  python -I audio_setup.py sound    <ws> --elevenlabs on|off     whether brand-sound-effect may generate missing sounds
  python -I audio_setup.py show     <ws>
  python -I audio_setup.py selftest

Settings go to <ws>/_system/providers.json, sections "voice" and "sound" (brand-connect's providers_config.py).
Most brands have one voice: the top-level voice. --character keeps extra voices under voice.characters (for brands with
several presenters, e.g. Eligoo's AI employees); voiceover-render uses the top-level one unless told otherwise.
"""
import argparse, base64, json, re, subprocess, sys, tempfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve()
for p in (HERE.parents[2] / "voice-profile-build" / "scripts",):
    sys.path.insert(0, str(p))
import voice_lib as V   # ElevenLabs calls + the shared key finder (it also loads brand-connect)

for p in (HERE.parents[2] / "brand-connect" / "scripts", HERE.parents[3] / "0 Pillars" / "brand-connect" / "scripts"):
    if (p / "providers_config.py").exists():
        sys.path.insert(0, str(p))
        break
from providers_config import load_section, save_section

SPEAKERS = HERE.parents[1] / "references" / "sarvam-speakers.json"
SARVAM = "https://api.sarvam.ai/text-to-speech"


def audio_dir(ws):
    d = Path(ws) / "01-brand" / "audio"
    (d / "samples").mkdir(parents=True, exist_ok=True)
    return d


def safe(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40]


def curl_get(url, out):
    r = subprocess.run(["curl", "-sSL", "-m", "60", "-o", str(out), "-w", "%{http_code}", url], capture_output=True, text=True)
    return r.stdout.strip() == "200" and Path(out).is_file() and Path(out).stat().st_size > 1000


def el_voices(key):
    code, body = V._el(key, "GET", "/v2/voices?page_size=100", timeout=60)
    if code != 200:
        raise V.VoiceError(f"ElevenLabs voice list failed: http {code}")
    out = []
    for v in json.loads(body).get("voices", []):
        out.append({"voice_id": v["voice_id"], "name": v["name"], "category": v.get("category"),
                    "labels": v.get("labels") or {}, "description": (v.get("description") or "")[:240],
                    "preview_url": v.get("preview_url")})
    return out


def cmd_voices(a):
    d = audio_dir(a.ws)
    opts = {"made": str(date.today()), "elevenlabs": [], "sarvam": json.loads(SPEAKERS.read_text(encoding="utf-8")), "notes": []}
    try:
        key = V.find_el_key(a.ws)
        opts["elevenlabs"] = el_voices(key)
        c, b = V._el(key, "GET", "/v1/user/subscription", timeout=60)
        tier = json.loads(b).get("tier") if c == 200 else None
        opts["elevenlabs_tier"] = tier or "unknown (key cannot read the plan)"
        for v in opts["elevenlabs"]:   # free plan: only ElevenLabs' own premade voices can be used through the API (found live 2026-11-19, HTTP 402)
            v["usable_by_api"] = v["category"] == "premade" or (tier is not None and tier != "free")
        if tier == "free":
            opts["notes"].append("ElevenLabs free plan: suggest only premade voices (usable_by_api), or tell the owner a paid plan unlocks the library voices")
    except V.VoiceError as e:
        opts["notes"].append(f"ElevenLabs not listed: {e}")
    (d / "voice-options.json").write_text(json.dumps(opts, indent=1, ensure_ascii=False), encoding="utf-8")
    for v in opts["elevenlabs"]:
        lab = v["labels"]
        print(f"EL {v['voice_id']} | {v['name'][:40]:40} | {lab.get('gender', '')} {lab.get('age', '')} {lab.get('accent', '')} | "
              f"{lab.get('descriptive', '')} {lab.get('use_case', '')}" + ("" if v.get("usable_by_api", True) else " | NEEDS PAID PLAN"))
    print(f"Sarvam {opts['sarvam']['model']}: {len(opts['sarvam']['speakers'])} speakers (no descriptions: listen to samples)")
    for n in opts["notes"]:
        print("--", n)
    print(f"-> {d / 'voice-options.json'}")


def cmd_previews(a):
    d = audio_dir(a.ws)
    opts = json.loads((d / "voice-options.json").read_text(encoding="utf-8"))
    by = {v["voice_id"]: v for v in opts["elevenlabs"]}
    for vid in a.voices.split(","):
        v = by.get(vid.strip())
        if not v or not v.get("preview_url"):
            print(f"-- {vid}: not in voice-options.json or has no preview")
            continue
        out = d / "samples" / f"el-{safe(v['name'].split(' - ')[0])}-preview.mp3"
        print(("ok  " if curl_get(v["preview_url"], out) else "FAIL") + f" {out.name}")


def sarvam_tts(key, speaker, text, lang, pace):
    """Stock Sarvam voice, wav bytes. Field name differs between doc versions: target_language_code, then language_code."""
    last = ""
    for lang_field in ("target_language_code", "language_code"):
        body = {"text": text, lang_field: lang, "speaker": speaker, "model": "bulbul:v3", "pace": pace}
        with tempfile.TemporaryDirectory() as t:
            jf = Path(t) / "b.json"
            jf.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run(["curl", "-s", "-m", "90", "-X", "POST", SARVAM, "-H", "api-subscription-key: " + key,
                                "-H", "Content-Type: application/json", "--data-binary", f"@{jf.as_posix()}"], capture_output=True)
        try:
            j = json.loads(r.stdout.decode("utf-8", "replace"))
            if j.get("audios"):
                return base64.b64decode(j["audios"][0])
            last = json.dumps(j)[:200]
        except ValueError:
            last = r.stdout[:200].decode("utf-8", "replace")
    raise V.VoiceError(f"Sarvam speech failed for {speaker}: {last}")


def cmd_sample(a):
    d = audio_dir(a.ws)
    spent = 0
    key = V.find_el_key(a.ws) if a.provider == "elevenlabs" else V.find_key(a.ws)
    for v in [x.strip() for x in a.voices.split(",") if x.strip()]:
        wav = d / "samples" / f"{a.provider}-{safe(v)}.wav"
        data = (V.el_tts(key, v, a.text, a.model, a.pace or 1.0) if a.provider == "elevenlabs"
                else sarvam_tts(key, v, a.text, a.lang, a.pace or 1.0))
        wav.write_bytes(data)
        V.to_mp3(wav, wav.with_suffix(".mp3"))
        wav.unlink()
        spent += len(a.text)
        print(f"ok   {wav.with_suffix('.mp3').name}")
    print(f"characters sent: {spent} ({a.provider})")


def cmd_save(a):
    voice = load_section(a.ws, "voice")[0] or {}
    entry = {"provider": a.provider, "voice_id": a.voice, "name": a.name or a.voice, "status": a.status,
             "route": a.route, "saved": str(date.today())}
    for k in ("model", "pace", "lang", "profile"):
        if getattr(a, k) is not None:
            entry[k] = getattr(a, k)
    if a.character:
        voice.setdefault("characters", {})[a.character.lower()] = entry
    else:
        voice.update(entry)
    p = save_section(a.ws, "voice", voice)
    print(f"saved {'character ' + a.character if a.character else 'brand voice'}: {a.provider} {entry['name']} ({a.status}) -> {p}")


def cmd_sound(a):
    sound = load_section(a.ws, "sound")[0] or {}
    sound.update({"elevenlabs": a.elevenlabs == "on", "saved": str(date.today())})
    print(f"sound.elevenlabs = {sound['elevenlabs']} -> {save_section(a.ws, 'sound', sound)}")


def cmd_show(a):
    print(json.dumps({"voice": load_section(a.ws, "voice")[0], "sound": load_section(a.ws, "sound")[0]}, indent=1, ensure_ascii=False))


def selftest():
    with tempfile.TemporaryDirectory() as t:
        ns = argparse.Namespace
        cmd_save(ns(ws=t, provider="elevenlabs", voice="X1", name="Srivatsa", status="provisional", route="library",
                    model=None, pace=None, lang=None, profile=None, character=None))
        cmd_save(ns(ws=t, provider="sarvam", voice="aditya", name="aditya", status="provisional", route="library",
                    model=None, pace=1.1, lang="en-IN", profile=None, character="Sage"))
        cmd_sound(ns(ws=t, elevenlabs="on"))
        v = load_section(t, "voice")[0]
        assert v["voice_id"] == "X1" and v["characters"]["sage"]["voice_id"] == "aditya", v
        assert load_section(t, "sound")[0]["elevenlabs"] is True
        cmd_save(ns(ws=t, provider="elevenlabs", voice="X2", name="Kathiravan", status="approved", route="library",
                    model=None, pace=None, lang=None, profile=None, character=None))
        v = load_section(t, "voice")[0]
        assert v["voice_id"] == "X2" and v["status"] == "approved" and "sage" in v["characters"], "re-save keeps characters"
    sp = json.loads(SPEAKERS.read_text(encoding="utf-8"))
    assert sp["model"] == "bulbul:v3" and len(sp["speakers"]) == len(set(sp["speakers"])) > 30
    print("selftest ok")


if __name__ == "__main__":
    V.utf8_io()
    if sys.argv[1:] == ["selftest"]:
        selftest()
        sys.exit(0)
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    for c in ("voices", "previews", "sample", "save", "sound", "show"):
        x = sp.add_parser(c)
        x.add_argument("ws")
        if c in ("previews", "sample"):
            x.add_argument("--voices", required=True)
        if c == "sample":
            x.add_argument("--provider", choices=["sarvam", "elevenlabs"], required=True)
            x.add_argument("--text", required=True); x.add_argument("--lang", default="en-IN")
            x.add_argument("--pace", type=float); x.add_argument("--model", default="eleven_multilingual_v2")
        if c == "save":
            x.add_argument("--provider", choices=["sarvam", "elevenlabs"], required=True); x.add_argument("--voice", required=True)
            x.add_argument("--name"); x.add_argument("--status", choices=["provisional", "approved"], default="provisional")
            x.add_argument("--route", choices=["library", "clone"], default="library"); x.add_argument("--profile")
            x.add_argument("--model"); x.add_argument("--pace", type=float); x.add_argument("--lang"); x.add_argument("--character")
        if c == "sound":
            x.add_argument("--elevenlabs", choices=["on", "off"], required=True)
    a = ap.parse_args()
    try:
        {"voices": cmd_voices, "previews": cmd_previews, "sample": cmd_sample, "save": cmd_save, "sound": cmd_sound, "show": cmd_show}[a.cmd](a)
    except V.VoiceError as e:
        print("ERROR:", e)
        sys.exit(1)
