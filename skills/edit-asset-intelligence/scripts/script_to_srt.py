"""English caption lines + the Tamil voice recording -> a timed .srt. Stdlib + ffmpeg only (any python).
  python script_to_srt.py --audio voice.wav --scripts <slug>-reel-scripts.json --reel <reel_id> --out reel.srt        (lines = each scene's vo_en)
  python script_to_srt.py --audio voice.wav --lines-json lines.json --out reel.srt                                    (lines.json = ["line 1", "line 2", ...])
Method (default, --engine silence): ffmpeg finds the stretches of speech; the N-1 longest pauses split the voice into N stretches; line k gets stretch k.
Needs a pause between lines (one clip per scene, or a short breath). Output also gets <out>.alignment.json with the pauses used and a confidence flag; LOW = check by ear.
Tested 2026-11-05 on a client's reel-01: silence engine found all 4 scene gaps; Whisper (medium, ta) did not (Tanglish speech: 24 words, timings smeared), so Whisper is
only an option (--engine whisper, needs the openai-whisper venv, e.g. ~\\.claude-video-skills-data\\soundeffects-venv\\Scripts\\python.exe)."""
import argparse, json, re, subprocess, sys
from pathlib import Path

def spans_from_log(log, duration=None):
    """ffmpeg silencedetect log text -> speech spans [{'w','start','end'}] (stretches between silences, clicks under 80 ms dropped)."""
    if duration is None:
        m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", log); duration = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
    sil = [(float(a), float(b)) for a, b in re.findall(r"silence_start:\s*([\d.]+)[\s\S]*?silence_end:\s*([\d.]+)", log)]
    spans, cur = [], 0.0
    for s, e in sil:
        if s - cur > 0.08: spans.append({"w": "", "start": cur, "end": s})
        cur = e
    if duration - cur > 0.08: spans.append({"w": "", "start": cur, "end": duration})
    return spans

def speech_spans(audio, noise_db=-35, min_pause=0.25):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(audio), "-af", f"silencedetect=noise={noise_db}dB:d={min_pause}", "-f", "null", "-"], capture_output=True, text=True)
    return spans_from_log(r.stderr)

def words_of(audio, model, lang, cache):
    if cache.exists(): return json.loads(cache.read_text(encoding="utf-8"))["words"]
    import whisper
    r = whisper.load_model(model).transcribe(str(audio), language=lang, word_timestamps=True, condition_on_previous_text=False, fp16=False)
    words = [{"w": w["word"].strip(), "start": w["start"], "end": w["end"]} for s in r["segments"] if s.get("no_speech_prob", 0) < 0.8 for w in s.get("words", [])]
    cache.write_text(json.dumps({"audio": str(audio), "model": model, "lang": lang, "words": words}, ensure_ascii=False, indent=1), encoding="utf-8"); return words

def split(words, n):
    """n stretches from the n-1 longest pauses. Returns (groups, report)."""
    if len(words) < n: raise SystemExit(f"blocked_not_enough_speech: Whisper found {len(words)} words for {n} lines")
    gaps = sorted(((words[i + 1]["start"] - words[i]["end"], i) for i in range(len(words) - 1)), reverse=True)
    cut = sorted(i for _, i in gaps[:n - 1]); edges = [0] + [i + 1 for i in cut] + [len(words)]
    groups = [words[a:b] for a, b in zip(edges, edges[1:])]
    chosen = [round(g, 2) for g, _ in gaps[:n - 1]]; next_gap = round(gaps[n - 1][0], 2) if len(gaps) >= n else 0.0
    weak = (min(chosen) if chosen else 9) < 0.25 or (chosen and next_gap > 0 and min(chosen) < 1.3 * next_gap)
    return groups, {"chosen_pauses_s": chosen, "next_longest_pause_s": next_gap, "confidence": "LOW" if weak else "ok"}

def ts(t):
    t = max(0.0, t); h, r = divmod(int(round(t * 1000)), 3600000); m, r = divmod(r, 60000); s, ms = divmod(r, 1000); return f"{h:02}:{m:02}:{s:02},{ms:03}"

def to_srt(lines, groups, lead=0.05, hold=0.35):
    out = []
    for k, (line, g) in enumerate(zip(lines, groups)):
        a = max(0.0, g[0]["start"] - lead); b = g[-1]["end"] + hold
        if k + 1 < len(groups): b = min(b, groups[k + 1][0]["start"] - 0.02)
        out.append(f"{k + 1}\n{ts(a)} --> {ts(max(b, a + 0.3))}\n{line}\n")
    return "\n".join(out)

def selftest():
    W = lambda a, b: {"w": "x", "start": a, "end": b}
    words = [W(0.2, 0.6), W(0.7, 1.2), W(2.4, 2.9), W(3.0, 3.6), W(5.0, 5.5)]          # pauses: 0.1, 1.2, 0.1, 1.4
    g, rep = split(words, 3); assert [len(x) for x in g] == [2, 2, 1] and rep["confidence"] == "ok", (g, rep)
    s = to_srt(["a", "b", "c"], g); assert "00:00:00,150 --> 00:00:01,550" in s and "00:00:04,950 --> 00:00:05,850" in s, s
    g2, rep2 = split([W(0, 1), W(1.1, 2), W(2.2, 3)], 3); assert rep2["confidence"] == "LOW"
    log = """Duration: 00:00:28.00, start: 0.000000
silence_start: 0
silence_end: 0.329896 | silence_duration: 0.329896
silence_start: 3.133771
silence_end: 4.644375
silence_start: 5.852667
silence_end: 6.442521
silence_start: 9.272146
silence_end: 10.523083
silence_start: 12.777354
silence_end: 13.237375
silence_start: 14.628479
silence_end: 16.338979
silence_start: 16.812792
silence_end: 17.164729
silence_start: 18.424479
silence_end: 22.547583
silence_start: 25.068437
silence_end: 25.794396
silence_start: 27.515125
silence_end: 28"""                                                   # real a client's reel-01 Tamil voice track: scene gaps at 3.1, 9.3, 14.6, 18.4 s
    sp = spans_from_log(log); g3, rep3 = split(sp, 5)
    assert [round(g[0]["start"], 1) for g in g3] == [0.3, 4.6, 10.5, 16.3, 22.5] and rep3["confidence"] == "ok", (g3, rep3)
    print("selftest OK")

if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]: selftest(); sys.exit()
    ap = argparse.ArgumentParser(); ap.add_argument("--audio", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--scripts"); ap.add_argument("--reel"); ap.add_argument("--field", default="vo_en"); ap.add_argument("--lines-json")
    ap.add_argument("--lang", default="ta"); ap.add_argument("--model", default="medium"); ap.add_argument("--engine", choices=["silence", "whisper"], default="silence")
    ap.add_argument("--noise-db", type=float, default=-35); ap.add_argument("--min-pause", type=float, default=0.25); a = ap.parse_args()
    if a.lines_json: lines = json.loads(Path(a.lines_json).read_text(encoding="utf-8"))
    else:
        d = json.loads(Path(a.scripts).read_text(encoding="utf-8")); reels = d["reels"] if "reels" in d else [d]
        reel = next((r for r in reels if a.reel in (None, r.get("reel_id"))), None)
        if reel is None or (a.reel is None and len(reels) > 1): sys.exit(f"give --reel: one of {[r.get('reel_id') for r in reels]}")
        lines = [s[a.field].strip("“”\" ") for s in reel["scenes"]]
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True); audio = Path(a.audio)
    words = speech_spans(audio, a.noise_db, a.min_pause) if a.engine == "silence" else words_of(audio, a.model, a.lang, out.with_name(audio.stem + ".whisper.json"))
    groups, rep = split(words, len(lines)); out.write_text(to_srt(lines, groups), encoding="utf-8")   # UTF-8, no BOM (compose requires it)
    rep["stretches"] = [{"line": i + 1, "start": round(g[0]["start"], 2), "end": round(g[-1]["end"], 2), "words": len(g)} for i, g in enumerate(groups)]
    out.with_suffix(".alignment.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    for s in rep["stretches"]: print(f'line {s["line"]}: {s["start"]:>6.2f}s - {s["end"]:>6.2f}s  ({s["words"]} words)')
    print(f'pauses used: {rep["chosen_pauses_s"]}  next longest: {rep["next_longest_pause_s"]}  confidence: {rep["confidence"]}\n-> {out}')
