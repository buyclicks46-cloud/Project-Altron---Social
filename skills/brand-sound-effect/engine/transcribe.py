#!/usr/bin/env python3
"""Word-level Whisper transcript (local model, no API key).

  uv run python transcribe.py <video_or_audio> --out words.json [--lang auto|en|ta|hi...] [--model base]

Writes {"source","duration_ms","language","words":[{"word","start","end"}]}.
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

from _common import duration_ms, need, run


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--out", required=True)
    ap.add_argument("--lang", default="auto", help="'auto' detects; use en/ta/hi/... to force")
    ap.add_argument("--model", default="base", help="tiny|base|small|medium (small+ recommended for non-English)")
    a = ap.parse_args()

    src = Path(a.input)
    if not src.is_file():
        sys.exit(f"blocked_missing_input: {src}")
    import whisper  # heavy import, keep after arg parsing

    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "audio16k.wav"
        run([need("ffmpeg"), "-y", "-i", str(src), "-vn", "-acodec", "pcm_s16le",
             "-ar", "16000", "-ac", "1", str(wav)])
        model = whisper.load_model(a.model)
        res = model.transcribe(str(wav), word_timestamps=True,
                               language=None if a.lang == "auto" else a.lang)

    words = [{"word": w["word"].strip(), "start": round(w["start"], 3), "end": round(w["end"], 3)}
             for seg in res["segments"] for w in seg.get("words", [])]
    out = {"source": str(src), "duration_ms": duration_ms(src),
           "language": res.get("language"), "words": words}
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(words)} words, language={out['language']}, duration={out['duration_ms']/1000:.1f}s -> {a.out}")


if __name__ == "__main__":
    main()
