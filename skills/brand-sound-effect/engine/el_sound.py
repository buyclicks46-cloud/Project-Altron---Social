#!/usr/bin/env python3
"""Fallback 2 (added 2026-11-19): make a sound with ElevenLabs sound generation when neither the library nor Openverse
had one that passed listening. Paid (ElevenLabs credits), so it runs only when the client's sound settings allow it
(providers.json "sound": {"elevenlabs": true}, set by /brand-audio) and pick_sounds.py is given --elevenlabs <workspace>.

  python el_sound.py --role cut --out work/candidates/m03/el_cut.wav --workspace <client folder> [--ms 600] [--prompt "..."]

Prints one JSON line: {"file", "prompt", "seconds"}. Never prints the key.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve()
for p in (HERE.parents[2] / "brand-connect" / "scripts", HERE.parents[3] / "0 Pillars" / "brand-connect" / "scripts"):
    if (p / "eligoo_secrets.py").exists():
        sys.path.insert(0, str(p))
        break
from eligoo_secrets import find_secret            # noqa: E402
from providers_config import load_section         # noqa: E402
for p in (HERE.parents[2] / "harness-layer" / "scripts", HERE.parents[3] / "0 Pillars" / "harness-layer" / "scripts"):
    if (p / "gateway.py").exists():
        sys.path.insert(0, str(p))
        break
import gateway as gw                               # noqa: E402  (retries, money cap, saved results, black box)

API = os.environ.get("EL_SOUND_URL", "https://api.elevenlabs.io/v1/sound-generation")  # env override is for tests
# short, literal prompts per moment role; the role names are the ones pick_sounds.py uses
PROMPT = {"cut": "a short clean whoosh transition, no music", "hit": "a short punchy impact hit, no music",
          "ui": "a soft clean user-interface click pop", "accent": "a short bright accent chime",
          "shutter": "a camera shutter click", "build": "a short rising riser swell building tension, no music"}


def allowed(ws):
    return bool((load_section(ws, "sound")[0] or {}).get("elevenlabs"))


def generate(role, out, ws, ms=None, prompt=None):
    key = find_secret("ELEVENLABS_API_KEY", ws, walk_up=6)
    if not key:
        raise RuntimeError("ELEVENLABS_API_KEY not in the client's _system/.env")
    secs = max(0.5, min(5.0, (ms or 1200) / 1000))
    text = prompt or PROMPT.get(role, f"a short {role} sound effect")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        jf, mp3 = Path(t) / "b.json", Path(t) / "s.mp3"
        jf.write_text(json.dumps({"text": text, "duration_seconds": round(secs, 2), "prompt_influence": 0.6}), encoding="utf-8")
        def one():
            r = subprocess.run(["curl", "-s", "-m", "120", "-X", "POST", API, "-H", "xi-api-key: " + key, "-H", "Content-Type: application/json",
                                "--data-binary", f"@{jf.as_posix()}", "-o", str(mp3), "-w", "%{http_code}"], capture_output=True, text=True)
            c = int(r.stdout.strip()) if r.stdout.strip().isdigit() else 0
            ok = c == 200 and mp3.is_file() and mp3.stat().st_size >= 500
            return (200 if ok else (c if c != 200 else 502)), (mp3.read_bytes() if mp3.is_file() else b"")
        try:   # same prompt + length = the saved sound; money cap kind "sound"; retries 408/429/5xx/network only
            code, audio = gw.paid(str(Path(ws).resolve()), "el_sound/generate", "elevenlabs", "sound-generation", "sound", one,
                                  request=jf.read_bytes())
        except gw.Stop as e:
            raise RuntimeError(str(e))
        if code != 200:
            raise RuntimeError(f"ElevenLabs sound generation failed: http {code} {audio[:200].decode('utf-8', 'replace')}")
        mp3.write_bytes(audio)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-ar", "48000", "-ac", "2", str(out)], check=True)
    return {"file": str(out), "prompt": text, "seconds": round(secs, 2)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", required=True); ap.add_argument("--out", required=True); ap.add_argument("--workspace", required=True)
    ap.add_argument("--ms", type=int); ap.add_argument("--prompt")
    a = ap.parse_args()
    if not allowed(a.workspace):
        sys.exit("blocked: this client's sound settings do not allow ElevenLabs generation (/brand-audio sets it)")
    print(json.dumps(generate(a.role, a.out, a.workspace, a.ms, a.prompt)))
