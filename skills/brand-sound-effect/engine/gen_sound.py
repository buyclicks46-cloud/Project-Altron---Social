#!/usr/bin/env python3
"""STEP 3 last resort - make a sound in code from earshot's bank when nothing real fits the moment (run with the EARSHOT python):

  <earshot-venv>/python gen_sound.py --role hit --out work/candidates/m05/gen_hit.wav [--dur 0.6]

Renders the best-matching bank sound for the role (no model, no network, deterministic). The caller still runs it through listen.py like any other candidate.
Prints one JSON line: {"file", "bank_id", "role"}.
"""
import argparse
import json
import sys
from pathlib import Path

from pool import GENERATE_HINT   # engine/pool.py (pure python + numpy)


def pick_id(role, listing):
    ids = []
    sounds = listing.get("sounds") if isinstance(listing, dict) else listing
    if isinstance(sounds, dict):
        ids = list(sounds)
    elif isinstance(sounds, list):
        ids = [s["id"] if isinstance(s, dict) else str(s) for s in sounds]
    for hint in GENERATE_HINT.get(role, [role]):
        for i in sorted(ids):
            if hint in i.lower():
                return i
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dur", type=float)
    a = ap.parse_args()
    from earshot import api
    sid = pick_id(a.role, api.sfx_list())
    if not sid:
        sys.exit(f"no bank sound for role '{a.role}'")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    api.sfx_render(sid, a.out, dur=a.dur)
    print(json.dumps(dict(file=a.out, bank_id=sid, role=a.role)))


if __name__ == "__main__":
    main()
