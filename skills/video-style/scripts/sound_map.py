"""Name the sounds that land on cuts and moves in the reference reels (step 3b of /video-style).

Usage: python sound_map.py <workspace>

Reads _breakdown/{NN}/shots.json (written by breakdown.py). For every cut or move with a sound hit it cuts a 0.7 s snippet
from the reel (voice removed: _breakdown/NN/no_vocals.wav from breakdown.py, else the full mix) and asks earshot (the listening model /brand-sound-effect uses) which it sounds like: one of the six sound-effect
roles, a person speaking, or music. Speech, music or a weak match = not a sound effect. Writes role + score back into
shots.json, and the sound map into _breakdown/summary.json: effects per 10 s, and per role how often it is used and how long
it rings. catalog_sheet.py turns that into each scene type's sound (from the animations the type lists).
Needs earshot: EARSHOT_PY (default: the earshot repo venv) and /brand-sound-effect's engine/listen.py next to this skill.

--vdir DIR (any script): work in DIR instead of 01-brand/style-references/video, for a one-off study of one reel
(fastlane "another reel's style"). DIR must be inside the workspace; the brand's approved style is never touched.
"""
import json
import os
import statistics
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROLE_TEXT = {  # same wording as /brand-sound-effect pool.py, so a role means the same sound in both skills
    "cut": "a short whoosh or swish for a fast cut",
    "hit": "a punchy impact hit",
    "accent": "a bright chime or notification ding",
    "ui": "a soft clean UI pop or click",
    "build": "a rising tension riser that builds up",
    "shutter": "a camera shutter click",
}
OTHER = {"speech": "a person speaking", "music": "background music"}
EARSHOT_DEFAULT = str(Path.home() / ".claude-video-skills-data" / "earshot" / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
LISTEN = Path(os.environ.get("LISTEN_PY") or Path(__file__).resolve().parents[2] / "brand-sound-effect" / "engine" / "listen.py")


def snippet(video, t, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0.0, t - 0.1):.3f}", "-i", str(video), "-t", "0.7",
                    "-vn", "-ac", "1", "-ar", "48000", str(out)], check=False)
    return out.exists() and out.stat().st_size > 1000


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ws = Path(sys.argv[1])
    vdir = Path(sys.argv[sys.argv.index("--vdir") + 1]) if "--vdir" in sys.argv else ws / "01-brand" / "style-references" / "video"  # --vdir: a one-off style study (fastlane), outside the brand style
    py = os.environ.get("EARSHOT_PY") or EARSHOT_DEFAULT
    if not Path(py).exists() or not LISTEN.exists():
        sys.exit(f"blocked_missing_dependency: earshot python ({py}) or listen.py ({LISTEN}) not found")
    src = {r["n"]: r for r in json.loads((vdir / "_source" / "sources.json").read_text(encoding="utf-8"))["reels"] if r["status"] == "ok"}

    events, items, shotfiles = [], [], {}
    for n, r in src.items():
        sf = vdir / "_breakdown" / f"{n:02d}" / "shots.json"
        if not sf.exists():
            continue
        d = json.loads(sf.read_text(encoding="utf-8"))
        shotfiles[n] = (sf, d)
        sdir = sf.parent / "snd"
        sdir.mkdir(exist_ok=True)
        nv = sf.parent / "no_vocals.wav"
        audio = nv if nv.exists() else ws / r["file"]   # name the sound with the voice removed when breakdown.py could
        for s in d["shots"]:
            marks = [("cut", s["start"], s.get("sound"))] + [(f"move-{m['region']}", s["start"] + m["at_ms"] / 1000, m.get("sound")) for m in s["moves"]]
            for kind, t, snd in marks:
                if not (snd or {}).get("hit"):
                    continue
                eid = f"{s['id']}-{len(events):04d}"
                wav = sdir / f"{eid}.wav"
                if snippet(audio, t + snd["offset_ms"] / 1000, wav):
                    events.append({"id": eid, "shot": s["id"], "kind": kind, "snd": snd})
                    items += [{"id": f"{eid}|{q}", "file": str(wav), "query": txt, "realness": False}
                              for q, txt in {**ROLE_TEXT, **OTHER}.items()]
    if not events:
        sys.exit("no sound hits in shots.json: run breakdown.py first (a reel with no sound has no sound map)")
    inp, outp = vdir / "_breakdown" / "sound_listen_in.json", vdir / "_breakdown" / "sound_listen_out.json"
    inp.write_text(json.dumps(items), encoding="utf-8")
    print(f"listening to {len(events)} sounds x {len(ROLE_TEXT) + len(OTHER)} descriptions ...")
    p = subprocess.run([py, str(LISTEN), str(inp), str(outp)], capture_output=True, text=True, errors="replace")
    if p.returncode != 0:
        sys.exit(f"blocked_listen_failed: {(p.stderr.strip().splitlines() or ['?'])[-1][:300]}")
    res = json.loads(outp.read_text(encoding="utf-8"))

    for ev in events:
        scores = {q: (res.get(f"{ev['id']}|{q}") or {}) for q in {**ROLE_TEXT, **OTHER}}
        best = max(scores, key=lambda q: scores[q].get("z") or -99)
        fx = max(ROLE_TEXT, key=lambda q: scores[q].get("z") or -99)
        verdict = scores[fx].get("verdict")
        # voice removed: what is left is effects or music, so the best effect wins unless music clearly does
        # (tested 2026-11-19 on 17 known effects: 11 named right this way, 9 on the full mix; hit vs whoosh is the usual mix-up)
        role = fx if best != "music" and verdict in ("strong", "plausible") else None
        ev["snd"].update(role=role, heard_as=best, z=scores[best].get("z"), verdict=verdict)

    for n, (sf, d) in shotfiles.items():   # the snd dicts were updated in place
        sf.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")

    effects = [e for e in events if e["snd"]["role"]]
    total_s = sum(d.get("duration") or 0 for _, d in shotfiles.values())
    by_role = {}
    for role, n in Counter(e["snd"]["role"] for e in effects).most_common():
        rings = [e["snd"].get("ring_ms") for e in effects if e["snd"]["role"] == role and e["snd"].get("ring_ms") is not None]
        on = Counter(e["kind"].split("-")[0] for e in effects if e["snd"]["role"] == role)
        by_role[role] = {"count": n, "on_cuts": on.get("cut", 0), "on_moves": on.get("move", 0),
                         "ring_ms": [int(statistics.quantiles(rings, n=4)[0]), int(statistics.median(rings)), int(statistics.quantiles(rings, n=4)[2])] if len(rings) >= 4 else rings}
    sm = {"heard": len(events), "effects": len(effects), "not_effects": dict(Counter(e["snd"]["heard_as"] for e in events if not e["snd"]["role"])),
          "effects_per_10s": round(len(effects) / total_s * 10, 2) if total_s else None, "roles": by_role,
          "note": "earshot match on 0.7 s snippets with the voice removed (Demucs) when breakdown.py could: about 2 in 3 roles right in a test, hit and whoosh are often swapped; check by ear before relying on a role"}
    sp = vdir / "_breakdown" / "summary.json"
    summ = json.loads(sp.read_text(encoding="utf-8"))
    summ["sound"] = sm
    sp.write_text(json.dumps(summ, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(sm, indent=1))


if __name__ == "__main__":
    main()
