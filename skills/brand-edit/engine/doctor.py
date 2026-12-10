#!/usr/bin/env python3
"""Preflight: reports what is missing so the skill answers blocked_* instead of failing mid-run.
  uv run python doctor.py [<client folder>]
"""
import importlib.util
import os
import shutil
import sys
from pathlib import Path

ok = True
for tool in ("ffmpeg", "ffprobe"):
    p = shutil.which(tool)
    print(f"{'OK  ' if p else 'MISS'} {tool}: {p or 'not on PATH (Windows: winget install Gyan.FFmpeg, restart shell)'}")
    ok &= bool(p)
for mod in ("numpy", "rapidfuzz", "faster_whisper"):
    f = importlib.util.find_spec(mod) is not None
    print(f"{'OK  ' if f else 'MISS'} python module {mod}")
    ok &= f
ws = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(".").resolve()
from stt_router import declared_language, find_secret, pick_engine, settings  # noqa: E402
has_openai, has_sarvam = bool(find_secret("OPENAI_API_KEY", ws)), bool(find_secret("SARVAM_API_KEY", ws))
print(f"{'OK  ' if has_openai else 'WARN'} OPENAI_API_KEY {'found' if has_openai else 'not set: English transcription uses the slower local model'}")
print(f"{'OK  ' if has_sarvam else 'WARN'} SARVAM_API_KEY {'found' if has_sarvam else 'not set: Tamil / Hindi / Tanglish transcription is blocked_missing_secret'}")
lang = declared_language(ws, settings(ws))
print(f"INFO speech language: {lang or 'not declared (English assumed)'} -> engine {pick_engine('auto', ws)[0]}  (workspace {ws}; settings: _system/providers.json 'transcribe')")
print("READY" if ok else "blocked_missing_dependency - run `uv sync` in engine/ (set UV_PROJECT_ENVIRONMENT first, see SKILL.md)")
sys.exit(0 if ok else 1)
