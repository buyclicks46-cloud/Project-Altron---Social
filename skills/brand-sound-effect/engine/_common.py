"""Shared helpers: tool discovery, hashing. No hardcoded OS paths."""
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path


def need(tool: str) -> str:
    p = shutil.which(tool)
    if not p:
        sys.exit(f"blocked_missing_dependency: '{tool}' not found on PATH. "
                 f"Install it (Windows: winget install Gyan.FFmpeg) and restart the shell.")
    return p


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"blocked_tool_error: {' '.join(cmd[:3])} ...\n{r.stderr[-800:]}")
    return r


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def duration_ms(path) -> int:
    r = run([need("ffprobe"), "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)])
    return int(float(r.stdout.strip()) * 1000)
