"""Turn a reel script's sound cues into events.json for build_sfx_track.py. Stdlib only (any python, no uv needed).
Cues come from sound_cues.py (edit-asset-intelligence), stored per scene as scene["cues"]; this picks the brand's own sound for each role and a time for each cue.
  python cues_to_events.py --scripts <slug>-reel-scripts.json --reel <reel_id> --library <slug>-sfx-library.json --out events.json [--durations 4,6,6,6,6] [--total-ms N]
Scene times: --durations, else every scene's duration_s. Missing -> stop (times are never guessed). Spacing >= 0.5 s is enforced like the builder does; dropped cues are listed, not hidden.
Music / marker cues are NOT sounds: they are returned as music_cues / markers for the music pick and the edit."""
import argparse, json, re, sys
from pathlib import Path

ALIASES = {"hit": ["hit", "impact"], "cut": ["cut", "whoosh"], "accent": ["accent", "notify", "ding", "bell", "piano"], "ui": ["ui", "click", "pluck", "pop"],
           "build": ["build", "riser"], "shutter": ["shutter"]}   # "texture" (ambience) removed 2026-11-23
LEAD_MS = {"cut": 300, "build": 1000}   # sit just before the cut / reveal they lead into
PRIORITY = ["hit", "build", "cut", "accent", "shutter", "ui"]   # which cue survives a spacing clash
MIN_GAP = 500                    # v3: 0.5 s (was 1.5 s); same as build_sfx_track.py

def pick(lib, role, used):
    keys = [k for k in lib if not k.startswith("_")]
    words = lambda k: [w for w in re.split(r"[_\W\d]+", k.lower()) if w]   # cta_notify -> cta, notify
    cands = list(dict.fromkeys(k for pre in ALIASES[role] for k in keys if any(w.startswith(pre) for w in words(k))))
    if not cands: return None
    used[role] = used.get(role, 0) + 1
    return cands[(used[role] - 1) % len(cands)]

def build(reel, lib, durations=None, total_ms=None):
    scenes = reel["scenes"]; durs = durations or [s.get("duration_s") for s in scenes]
    if len(durs) != len(scenes) or any(d in (None, "") for d in durs):
        raise SystemExit("blocked_missing_durations: give --durations (one number of seconds per scene) or fill duration_s for every scene")
    t = 0; spans = []
    for d in durs: spans.append((int(t), int(t + float(d) * 1000))); t += float(d) * 1000
    total = total_ms or int(t); used = {}; raw = []; skipped = []; music = []; markers = []
    for s, (a, b) in zip(scenes, spans):
        for c in s.get("cues", []):
            if c["type"] == "sfx":
                at = a if c["at"] == "scene_start" else (a + b) // 2 if c["at"] == "scene_mid" else max(a, b - LEAD_MS.get(c["role"], 300))
                if c["role"] not in ALIASES: skipped.append({"scene": s["scene"], "role": c["role"], "why": "role removed (ambience layer dropped)"}); continue   # old scripts may still carry "texture"
                key = pick(lib, c["role"], used)
                if key is None: skipped.append({"scene": s["scene"], "role": c["role"], "why": "no sound with this role in the library"}); continue
                if at >= total: skipped.append({"scene": s["scene"], "role": c["role"], "why": "after the end of the video"}); continue
                raw.append({"sfx": key, "at_ms": int(at), "role": c["role"], "scene": s["scene"], "phrase": c["phrase"]})
            elif c["type"] == "music": music.append({"scene": s["scene"], "action": c["action"], "scene_start_ms": a, "scene_end_ms": b, "phrase": c["phrase"]})
            else: markers.append({"scene": s["scene"], "marker": c["marker"], "scene_start_ms": a, "scene_end_ms": b, "phrase": c["phrase"]})
        for u in s.get("unparsed", []): skipped.append({"scene": s["scene"], "role": None, "why": f"note not understood: {u}"})
    keep = []
    for e in sorted(raw, key=lambda e: e["at_ms"]):
        if keep and e["at_ms"] - keep[-1]["at_ms"] < MIN_GAP:
            lo, hi = (keep[-1], e) if PRIORITY.index(keep[-1]["role"]) > PRIORITY.index(e["role"]) else (e, keep[-1])
            skipped.append({"scene": lo["scene"], "role": lo["role"], "why": f"closer than {MIN_GAP} ms to a {hi['role']} cue"})
            if lo is keep[-1]: keep[-1] = e
        else: keep.append(e)
    return {"events": keep, "music_cues": music, "markers": markers, "skipped": skipped, "total_ms": total}

def selftest():
    lib = {"impact_soft": {}, "whoosh_a": {}, "whoosh_b": {}, "cta_notify": {}, "ui_pluck": {}}
    cue = lambda **k: k
    reel = {"scenes": [{"scene": 1, "cues": [cue(type="sfx", role="hit", at="scene_start", phrase="h"), cue(type="sfx", role="cut", at="scene_end", phrase="c")]},
                       {"scene": 2, "cues": [cue(type="sfx", role="accent", at="scene_start", phrase="a"), cue(type="music", action="lift", phrase="m"), cue(type="sfx", role="texture", at="scene_start", phrase="t")]}]}
    r = build(reel, lib, [4, 6])
    assert [(e["sfx"], e["at_ms"]) for e in r["events"]] == [("impact_soft", 0), ("whoosh_a", 3700)], r["events"]   # accent@4000 is 300 ms after the whoosh: lower priority, dropped
    gaps = [b["at_ms"] - a["at_ms"] for a, b in zip(r["events"], r["events"][1:])]; assert all(g >= MIN_GAP for g in gaps), gaps   # whoosh@3700 vs accent@4000 clash -> one dropped
    assert any(s["role"] == "texture" and "role removed" in s["why"] for s in r["skipped"]) and len(r["music_cues"]) == 1
    print("selftest OK")

if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]: selftest(); sys.exit()
    ap = argparse.ArgumentParser(); ap.add_argument("--scripts", required=True); ap.add_argument("--reel"); ap.add_argument("--library", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--durations"); ap.add_argument("--total-ms", type=int); a = ap.parse_args()
    d = json.loads(Path(a.scripts).read_text(encoding="utf-8"))
    reels = d["reels"] if "reels" in d else [d]
    reel = next((r for r in reels if a.reel in (None, r.get("reel_id"))), None)
    if reel is None or (a.reel is None and len(reels) > 1): sys.exit(f"give --reel: one of {[r.get('reel_id') for r in reels]}")
    r = build(reel, json.loads(Path(a.library).read_text(encoding="utf-8")), [float(x) for x in a.durations.split(",")] if a.durations else None, a.total_ms)
    Path(a.out).write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    for e in r["events"]: print(f'{e["at_ms"]:>6} ms  s{e["scene"]}  {e["role"]:<8} -> {e["sfx"]}   ({e["phrase"]})')
    for m in r["music_cues"]: print(f'  music  s{m["scene"]}  {m["action"]:<8} {m["scene_start_ms"]}-{m["scene_end_ms"]} ms  ({m["phrase"]})')
    for s in r["skipped"]: print(f'  SKIPPED s{s["scene"]} {s["role"]}: {s["why"]}')
    print(f'{len(r["events"])} events -> {a.out}')
