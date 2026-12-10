#!/usr/bin/env python3
"""Word-level transcript, routed by language (stt_router.py): English -> OpenAI (local model if no key), Indian languages and Tanglish -> Sarvam.

  uv run python transcribe.py <video_or_audio> --out words.json [--lang auto|en|ta|hi] [--workspace <client folder>] [--engine auto|openai|sarvam|local]
Keys come from the client's _system/.env (or the environment); never paste one in chat. Audio is sent as 64k mono mp3 (keeps files under OpenAI's 25MB cap).
words.json: {"source", "duration_ms", "language", "engine", "timing", "words": [{"word", "start", "end"}]}.
timing is "word" for OpenAI and local (words the engine gave no duration are spread up to the next real word and counted in the label), "proportional" for Sarvam (it returns text per speech window, so word times are spread over each window).
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

from _common import duration_ms, need, run
from stt_router import make_client, repair_word_times, settings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--out", required=True)
    ap.add_argument("--lang", default="auto")
    ap.add_argument("--workspace", default=".", help="the client folder (holds _system/providers.json and _system/.env)")
    ap.add_argument("--engine", default="auto", choices=["auto", "openai", "sarvam", "local"])
    a = ap.parse_args()
    src, ws = Path(a.input), Path(a.workspace).resolve()
    if not src.is_file():
        sys.exit(f"blocked_missing_input: {src}")
    client, engine, code = make_client(a.lang, ws, forced=a.engine)
    with tempfile.TemporaryDirectory() as td:
        mp3 = Path(td) / "a.mp3"
        run([need("ffmpeg"), "-y", "-i", str(src), "-vn", "-ac", "1", "-b:a", "64k", str(mp3)])
        kw = {} if a.lang == "auto" else {"language": a.lang.split("-")[0]}
        with open(mp3, "rb") as f:
            r = client.audio.transcriptions.create(model=settings(ws)["english_model"], file=f, response_format="verbose_json",
                                                   timestamp_granularities=["word"], **kw)
    words = [{"word": w.word.strip(), "start": round(w.start, 3), "end": round(getattr(w, "end", w.start), 3)} for w in (r.words or [])]
    timing, dur = getattr(r, "timing", "word"), duration_ms(src)
    if timing == "word":  # OpenAI and local engines return collapsed words on music or compressed audio: spread them
        empty = sum(1 for w in words if w["end"] - w["start"] <= 0.001)
        fixed = repair_word_times(words, dur / 1000)
        timing = "word" if not empty else f"word ({empty} of {len(words)} words came back with no duration; {fixed} were spread, approximate)"
    out = {"source": str(src), "duration_ms": dur, "language": getattr(r, "language", None) or code, "engine": engine,
           "timing": timing, "words": words}
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(words)} words, language={out['language']}, engine={engine}, timing={out['timing']} -> {a.out}")


if __name__ == "__main__":
    main()
