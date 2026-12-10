#!/usr/bin/env python3
"""Preflight: reports exactly what is missing, so the skill can answer blocked_* instead of failing mid-run.
  uv run python doctor.py
MISS = the step cannot run. WARN = a fallback is used (the run still works, say so in the report).
"""
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

ok = True
for tool in ("ffmpeg", "ffprobe"):
    p = shutil.which(tool)
    print(f"{'OK  ' if p else 'MISS'} {tool}: {p or 'not on PATH (winget install Gyan.FFmpeg, restart shell)'}")
    ok &= bool(p)
for mod, why in (("pydub", "mixing"), ("whisper", "transcription (openai-whisper)"), ("numpy", "analysis")):
    f = importlib.util.find_spec(mod) is not None
    print(f"{'OK  ' if f else 'MISS'} python module {mod} ({why})")
    ok &= f
for mod, why in (("transformers", "CLAP text model: ranks sounds by meaning"), ("torch", "CLAP text model")):
    f = importlib.util.find_spec(mod) is not None
    print(f"{'OK  ' if f else 'WARN'} python module {mod} ({why}; without it sounds are ranked by brand fit only)")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pool  # noqa: E402

ep = os.environ.get("EARSHOT_PY") or str(Path.home() / ".claude-video-skills-data" / "earshot" / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
if Path(ep).exists():
    r = subprocess.run([ep, "-c", "import earshot, numpy, soundfile; print('ok')"], capture_output=True, text=True)
    good = r.returncode == 0
    print(f"{'OK  ' if good else 'MISS'} earshot python: {ep}{'' if good else ' (import failed: ' + r.stderr[-80:].strip() + ')'}")
    ok &= good
else:
    print(f"MISS earshot python not found at {ep} (set EARSHOT_PY to the earshot repo's .venv python)")
    ok = False
try:
    pl = pool.pickable_pool()
    print(f"OK   sound library: {pool.lib_dir()} -> {len(pl)} pickable sounds")
    ok &= len(pl) > 0
    print(f"OK   brand rules: {pool.rules_path()}")
except SystemExit as e:
    print("MISS", e)
    ok = False
print("python", sys.version.split()[0])
print("READY" if ok else "blocked_missing_dependency - see MISS lines; run `uv sync` in engine/ with UV_PROJECT_ENVIRONMENT set (see SKILL.md)")
sys.exit(0 if ok else 1)
