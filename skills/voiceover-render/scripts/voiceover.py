#!/usr/bin/env python3
"""voiceover-render: voice a script in an approved voice profile.

  python -I voiceover.py run  --profile DIR --script FILE --out DIR [--takes 3] [--pace P] [--only 4,8 --base v1] [--pick 2=3 --base v1] [--env FILE]
  python -I voiceover.py pron --profile DIR --word salon --spell சலூன்        (save a pronunciation fix; --remove to delete)

--engine: sarvam (default) or elevenlabs (added 2026-11-19). Takes are checked by the same vendor's transcription.
  elevenlabs + --profile DIR   clones the approved profile's reference clip for this run and deletes it after (paid plan).
  elevenlabs + --voice-id ID   an existing ElevenLabs voice (a stock or designed voice, e.g. a mascot's); no profile, no
                               clone, no consent file, because no person's voice is copied. --model (eleven_multilingual_v2).
  --pace on ElevenLabs is its speed, 0.7 to 1.2 (clamped).

--script: .json list of {"n":1,"say":"<text to send, Tamil script + English>","orig":"<Tanglish line, optional>"}
          or .txt, one line per phrase.
--out:    a folder; each run writes the next v1, v2, ... inside it and never overwrites a version you may have heard.
Exit codes: 0 ok | 1 vendor/ffmpeg error | 3 profile missing, not approved, or consent missing | 5 bad script.
shortcut: takes are generated one by one (a 10-line script is about 4 minutes); add threads only if scripts get long.
"""
import argparse, contextlib, datetime, json, re, shutil, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "voice-profile-build" / "scripts"))
import voice_lib as V

MIN_SCORE = 0.75  # below this, take more (up to 6); if still below, the line is flagged for a human listen


def die(code, msg):
    print("ERROR:", msg)
    sys.exit(code)


def gate(pdir):
    f = pdir / "voice-profile.json"
    if not f.is_file():
        die(3, f"no voice profile at {pdir}. Run /voice-profile-build first.")
    prof = json.loads(f.read_text(encoding="utf-8"))
    if prof.get("status") != "approved":
        die(3, f"voice profile is '{prof.get('status')}', not approved. Listen to its sample.mp3 and approve it first.")
    c = pdir / "consent.json"
    if not c.is_file() or not json.loads(c.read_text(encoding="utf-8")).get("permitted_uses"):
        die(3, "consent.json missing or empty: this voice was never cleared. Run /voice-profile-build.")
    return prof


def load_lines(path):
    p = Path(path)
    if not p.is_file():
        die(5, f"script file not found: {p}")
    if p.suffix.lower() == ".json":
        items = json.loads(p.read_text(encoding="utf-8"))
        lines = [{"n": int(i.get("n", k)), "say": i["say"], "orig": i.get("orig", "")} for k, i in enumerate(items, 1)]
    else:
        raw = [l.strip() for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
        lines = [{"n": k, "say": l, "orig": ""} for k, l in enumerate(raw, 1)]
    if not lines or len({l["n"] for l in lines}) != len(lines):
        die(5, "script is empty or has duplicate line numbers")
    return lines


def next_version(out):
    out.mkdir(parents=True, exist_ok=True)
    n = 1 + max([int(m.group(1)) for d in out.iterdir() if (m := re.fullmatch(r"v(\d+)", d.name))] or [0])
    return out / f"v{n}"


MAX_TAKES = 6   # hard limit per line: never more vendor calls than this, whatever the batch size


def take_score(heard, *meant):
    """How close the transcript is to any form of the line: the text sent, the line as written and the original script.
    The transcriber writes numbers as digits ('0.01%'), so 'Zero point zero one percent' alone scored a correct take as a
    mismatch and re-took it until the cap (fl-04, 2026-11-23: 7 takes of a 2-second line)."""
    return max(V.similarity(m, heard) for m in meant if m)


def best_take(speak, hear, intended, pron, takes_dir, n, takes, orig=""):
    """Generate takes, transcribe each, keep the best. Score = how close the transcript is to the words meant, mixed with
    whether the pronunciation-list words (salon, Prime, ...) were heard. The transcriber sometimes writes English words in
    Tamil script, so similarity alone is noisy; the list words are the check that catches a real mispronunciation."""
    say = V.apply_pron(intended, pron)
    results, k = [], 0
    while k < MAX_TAKES:
        for _ in range(min(takes if k == 0 else 3, MAX_TAKES - k)):
            k += 1
            raw = takes_dir / f"line{n:02d}_t{k}.wav"
            raw.write_bytes(speak(say))
            with tempfile.TemporaryDirectory() as t:
                s16 = Path(t) / "s.wav"
                V.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-ar", "16000", "-ac", "1", str(s16)])
                heard = hear(s16)
            sim = take_score(heard, say, intended, orig)
            hit, tot = V.pron_hits(intended, heard, pron)
            pol = raw.with_suffix(".pol.wav")
            V.polish(raw, pol)
            edge = V.edge_bursts(pol)
            pol.unlink()
            results.append({"take": k, "score": round(sim if not tot else 0.5 * sim + 0.5 * hit / tot, 3),
                            "missed_words": tot - hit, "edge": edge, "heard": heard, "file": raw.name})
        if max(r["score"] for r in results) >= MIN_SCORE:
            break
    top = max(r["score"] for r in results)
    # among takes about as good as the best, prefer one without a stray burst at the line's edges (breath / 'hm' sound)
    near = [r for r in results if r["score"] >= top - 0.02]
    best = min(near, key=lambda r: (len(r["edge"]), -r["score"], r["take"]))
    return say, best, results


def run_cmd(a):
    eleven = a.engine == "elevenlabs"
    if a.voice_id and not eleven:
        die(5, "--voice-id is for --engine elevenlabs")
    if not a.profile and not a.voice_id:
        die(5, "give --profile (a cloned client voice) or, with --engine elevenlabs, --voice-id (an existing voice)")
    pdir = Path(a.profile) if a.profile else None
    # a stock / designed ElevenLabs voice copies no person, so it needs no approved profile or consent record
    prof = gate(pdir) if pdir and not a.voice_id else {"voice_slug": f"elevenlabs-{a.voice_id}", "pace": 1.0}
    lines = load_lines(a.script)
    picks = {int(k): int(v) for k, v in (p.split("=") for p in a.pick.split(","))} if a.pick else {}
    only = {int(x) for x in a.only.split(",")} if a.only else (set() if picks else None)
    out = Path(a.out)
    base = out / a.base if a.base else None
    if (only is not None or picks) and not (base and base.is_dir()):
        die(5, "--only / --pick need --base vN (the earlier version whose other lines are kept)")
    pron, pace, lang = V.load_pron(pdir) if pdir else {}, a.pace or prof["pace"], prof.get("language", "ta-IN")
    key_from = pdir or out
    key = V.find_el_key(key_from) if eleven else V.find_key(key_from, a.env)   # also finds the client folder (V.WS)
    prev = json.loads((base / "runs.json").read_text(encoding="utf-8")) if base else {}
    runs, todo = {}, [l for l in lines if only is None or l["n"] in only]
    if todo and V.WS:   # money cap and pause switch before any folder is made: a blocked run leaves no empty vN (fl-04, 2026-11-23)
        try:
            V.gw.check_pause(V.WS)
            for kind in ("tts", "stt"):
                V.gw.check_cap(V.WS, kind)
        except V.gw.Stop as e:
            die(1, str(e))
    ver = next_version(out)
    (ver / "lines").mkdir(parents=True)
    (ver / "takes").mkdir()

    for l in lines:  # keep accepted lines from the base version
        if l not in todo:
            n = l["n"]
            if n in picks:  # choose another take already made for this line: no vendor call, no cost
                old = prev.get(str(n), {})
                t = next((x for x in old.get("takes", []) if x["take"] == picks[n]), None)
                if t is None:
                    die(5, f"line {n} has no take {picks[n]} in {a.base}")
                shutil.copyfile(base / "takes" / t["file"], ver / "takes" / t["file"])
                V.polish(ver / "takes" / t["file"], ver / "lines" / f"line{n:02d}.wav")
                runs[str(n)] = {**old, "chosen": t["take"], "score": t["score"], "heard": t["heard"],
                                "listen": t["score"] < MIN_SCORE or t.get("missed_words", 0) > 0, "picked_from": a.base}
                continue
            src = base / "lines" / f"line{n:02d}.wav"
            if not src.is_file():
                die(5, f"line {n} not in {a.base}; include it in --only")
            shutil.copyfile(src, ver / "lines" / src.name)
            runs[str(n)] = {**prev.get(str(n), {}), "kept_from": a.base}

    if todo:
        if a.voice_id:      # existing ElevenLabs voice: nothing to create or delete
            voice = contextlib.nullcontext(a.voice_id)
        elif eleven:
            voice = V.el_temp_voice(key, f"vo-{prof['voice_slug']}", pdir / prof["reference"])
        else:
            voice = V.temp_voice(key, f"vo-{prof['voice_slug']}", pdir / prof["reference"], lang)
        with voice as vid:
            if eleven:
                speak = lambda t: V.el_tts(key, vid, t, a.model, pace)
                hear = lambda w: V.el_stt(key, w)
            else:
                speak = lambda t: V.clone(key, vid, t, lang, pace)
                hear = lambda w: V.stt(key, w)
            for l in todo:
                say, best, results = best_take(speak, hear, l["say"], pron, ver / "takes", l["n"], a.takes, orig=l.get("orig", ""))
                V.polish(ver / "takes" / best["file"], ver / "lines" / f"line{l['n']:02d}.wav")
                runs[str(l["n"])] = {"orig": l["orig"], "sent": say, "chosen": best["take"], "score": best["score"],
                                     "heard": best["heard"], "takes": results,
                                     "listen": best["score"] < MIN_SCORE or best["missed_words"] > 0}
    wavs = [ver / "lines" / f"line{l['n']:02d}.wav" for l in lines]
    times = V.join(wavs, ver / "voiceover.wav")
    V.to_mp3(ver / "voiceover.wav", ver / "voiceover.mp3")
    timing = [{"n": l["n"], "start": s, "end": e} for l, (s, e) in zip(lines, times)]
    (ver / "timing.json").write_text(json.dumps(timing, indent=1), encoding="utf-8")
    (ver / "runs.json").write_text(json.dumps(runs, ensure_ascii=False, indent=1), encoding="utf-8")
    total = V.duration(ver / "voiceover.wav")
    rows = ["| # | sent to the voice | take | match | machine heard | listen? |", "|---|---|---|---|---|---|"]
    for l in lines:
        r = runs[str(l["n"])]
        rows.append(f"| {l['n']} | {r.get('sent', '(kept from ' + str(r.get('kept_from')) + ')')} | {r.get('chosen', '-')} | "
                    f"{r.get('score', '-')} | {r.get('heard', '-')} | {'yes' if r.get('listen') else ''} |")
    (ver / "voiceover-report.md").write_text(
        f"# Voiceover {ver.name} ({datetime.date.today()})\n\nVoice: {prof['voice_slug']} | engine {a.engine}"
        f"{' ' + a.model if eleven else ''} | pace {pace} | {total:.1f} s | "
        f"vendor voices left: 0\n\nMachine-checked by transcription only; naturalness and the English words need a human listen.\n\n"
        + "\n".join(rows) + "\n", encoding="utf-8")
    print(json.dumps({"version": str(ver), "voiceover": str(ver / "voiceover.mp3"), "seconds": round(total, 2),
                      "lines": len(lines), "regenerated": [l["n"] for l in todo], "pace": pace,
                      "listen_lines": [int(n) for n, r in runs.items() if r.get("listen")], "vendor_voices_left": 0},
                     ensure_ascii=False, indent=1))


def pron_cmd(a):
    f = Path(a.profile) / "pronunciation.json"
    d = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    if a.remove:
        d.pop(a.word, None)
    else:
        d[a.word] = a.spell
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"pronunciation.json: {len(d)} entries")


if __name__ == "__main__":
    V.utf8_io()
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run")
    r.add_argument("--profile"); r.add_argument("--script", required=True); r.add_argument("--out", required=True)
    r.add_argument("--engine", choices=["sarvam", "elevenlabs"], default="sarvam")
    r.add_argument("--voice-id", dest="voice_id", help="ElevenLabs only: an existing voice id, instead of cloning a profile")
    r.add_argument("--model", default="eleven_multilingual_v2", help="ElevenLabs model id")
    r.add_argument("--takes", type=int, default=3); r.add_argument("--pace", type=float)
    r.add_argument("--only"); r.add_argument("--base"); r.add_argument("--env")
    r.add_argument("--pick", help="re-choose an existing take, no vendor call: line=take pairs, e.g. 2=3,8=2 (needs --base)")
    p = sp.add_parser("pron")
    p.add_argument("--profile", required=True); p.add_argument("--word", required=True)
    p.add_argument("--spell", default=""); p.add_argument("--remove", action="store_true")
    a = ap.parse_args()
    try:
        run_cmd(a) if a.cmd == "run" else pron_cmd(a)
    except V.VoiceError as e:
        die(1, e)
