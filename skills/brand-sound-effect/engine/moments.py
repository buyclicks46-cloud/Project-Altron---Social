#!/usr/bin/env python3
"""STEP 1 - find the moments that need a sound. Writes <workdir>/moments.json: [{id, at_ms, role, label, source, strength}] + skipped.

  python moments.py --video reel.mp4 --workdir work [--words work/words.json] [--scripts <slug>-reel-scripts.json --reel <id> [--durations 4,6,6,6,6]]
                    [--plan plan.json --style video_style.json [--picks copied-plan.txt]]
                    [--add "1200|ui|text pops onto screen|left"] [--scene-threshold 0.35] [--min-gap-ms 500] [--max-per-min 24]

Sources (strongest first): your own --add lines (strength 4), the reel script's sound notes and a pro-edit plan's cut-away beats (3,
each beat's role from its scene type's sound in the learned video style), hard cuts found in the picture (2), emphasis words in the
transcript (1). Moments closer than --min-gap-ms keep only the stronger one. Too many moments: the weakest go first (less is better).
Nothing here needs torch: any Python with ffmpeg on PATH works.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from _common import duration_ms, need
_HERE = Path(__file__).resolve()
for _p in (_HERE.parents[2] / "conductor" / "scripts", _HERE.parents[3] / "0 Pillars" / "conductor" / "scripts"):
    if (_p / "reel_modes.py").exists():
        sys.path.insert(0, str(_p))
        break
import reel_modes as RM   # noqa: E402  (the 4 reel mode names + old numbers; docs/reel-modes-v2.md)

ROLES = ["hit", "build", "cut", "accent", "shutter", "ui"]   # also the order that wins a tie
LEAD_MS = {"cut": 300, "build": 1000}                                    # same lead as cues_to_events.py: sit just before the cut / reveal
CTA = {"free", "now", "today", "book", "call", "join", "limited", "offer", "discount", "save", "sale", "new", "enrol", "enroll", "register", "apply", "visit", "download", "start", "only"}


def scene_cuts(video, thr):
    r = subprocess.run([need("ffmpeg"), "-hide_banner", "-i", str(video), "-vf", f"select='gt(scene,{thr})',showinfo", "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    return sorted({int(float(m.group(1)) * 1000) for m in re.finditer(r"pts_time:([\d.]+)", r.stderr)})


def script_moments(path, reel_id, durations):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    reels = d["reels"] if "reels" in d else [d]
    reel = next((r for r in reels if reel_id in (None, r.get("reel_id"))), None)
    if reel is None or (reel_id is None and len(reels) > 1):
        sys.exit(f"give --reel: one of {[r.get('reel_id') for r in reels]}")
    scenes = reel["scenes"]
    durs = durations or [s.get("duration_s") for s in scenes]
    if len(durs) != len(scenes) or any(x in (None, "") for x in durs):
        sys.exit("blocked_missing_durations: give --durations or fill duration_s for every scene (scene times are never guessed)")
    t, out, skipped = 0.0, [], []
    for s, dur in zip(scenes, durs):
        a, b = int(t), int(t + float(dur) * 1000)
        t += float(dur) * 1000
        for c in s.get("cues", []):
            if c["type"] != "sfx":
                continue
            at = a if c["at"] == "scene_start" else (a + b) // 2 if c["at"] == "scene_mid" else max(a, b - LEAD_MS.get(c["role"], 300))
            out.append(dict(at_ms=int(at), role=c["role"], label=f"scene {s['scene']}: {c['phrase']}", source="script", strength=3))
        for u in s.get("unparsed", []):
            skipped.append(dict(at_ms=a, role=None, label=f"scene {s['scene']}: {u}", reason="note not understood (no role found)"))
    return out, skipped


def word_moments(words_path):
    w = json.loads(Path(words_path).read_text(encoding="utf-8"))["words"]
    out = []
    for x in w:
        word = re.sub(r"[^\w%₹$.-]", "", x["word"]).lower()
        if not word:
            continue
        if re.search(r"\d", word) or word in CTA:
            out.append(dict(at_ms=int(float(x["start"]) * 1000), role="accent", label=f"emphasis on '{word}'", source="transcript", strength=1))
    return out


def plan_moments(plan_path, style_path, picks_path=None):
    """One moment per beat of a pro-edit plan whose pick is not 'stay on the speaker': the role is the most used sound role of
    that scene type in the brand's video style (video_style.json scene_types[].sound), else 'cut'. Picks: the owner's copied
    plan text (Pick: B ...) when given, else the plan's 'suggested'. Strength 3, like a script's sound note."""
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    style = json.loads(Path(style_path).read_text(encoding="utf-8")) if style_path else {}
    types = {t["id"]: t for t in style.get("scene_types", [])}
    chosen = {}
    if picks_path:
        cur = None
        for line in Path(picks_path).read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*Beat (\d+)", line)
            if m:
                cur = int(m.group(1))
            m = re.match(r"\s*Pick: (\w)", line)
            if m and cur is not None:
                chosen[cur] = m.group(1)
    out = []
    for b in plan["beats"]:
        key = chosen.get(b["n"], b.get("suggested"))
        o = next((x for x in b["options"] if x["key"] == key), None)
        if not o or o.get("kind") == "aroll":
            continue
        roles = ((types.get(o.get("scene_type")) or {}).get("sound") or {}).get("roles") or {}
        role = max(roles, key=roles.get) if roles else "cut"
        if role not in ROLES:
            role = "cut"
        at = int(b["start"] * 1000) - LEAD_MS.get(role, 0)
        out.append(dict(at_ms=max(0, at), role=role, label=f"beat {b['n']}: {o['title']}", source="plan", strength=3))
    return out


def merge(moments, min_gap, max_per_min, total_ms):
    skipped, keep = [], []
    rank = lambda m: (m["strength"], -ROLES.index(m["role"]))
    for m in sorted(moments, key=lambda m: m["at_ms"]):
        if not 0 <= m["at_ms"] < total_ms:
            skipped.append(dict(m, reason="outside the video")); continue
        if keep and m["at_ms"] - keep[-1]["at_ms"] < min_gap:
            lo, hi = (m, keep[-1]) if rank(m) < rank(keep[-1]) else (keep[-1], m)
            skipped.append(dict(lo, reason=f"closer than {min_gap} ms to a stronger moment ({hi['role']} at {hi['at_ms']} ms)"))
            if lo is keep[-1]:
                keep[-1] = m
        else:
            keep.append(m)
    cap = max(1, int(total_ms / 60000 * max_per_min))
    while len(keep) > cap:
        worst = min(keep, key=rank)
        keep.remove(worst)
        skipped.append(dict(worst, reason=f"too many sounds ({max_per_min}/min cap): weakest dropped, less is better"))
    return keep, skipped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--words")
    ap.add_argument("--scripts")
    ap.add_argument("--reel")
    ap.add_argument("--durations")
    ap.add_argument("--add", action="append", default=[], help='"at_ms|role|label" or "at_ms|role|label|left" / "|right" when the thing that makes the sound is on that side of the screen (role: %s)' % "/".join(ROLES))
    ap.add_argument("--scene-threshold", type=float, default=0.35)
    ap.add_argument("--min-gap-ms", type=int, default=500)
    ap.add_argument("--max-per-min", type=int, default=None, help="cap on sounds a minute (default 24, or the reel mode's own density with --style)")
    ap.add_argument("--no-cuts", action="store_true")
    ap.add_argument("--plan", help="a /brand-edit pro-edit plan.json: one moment per beat that cuts away from the speaker")
    ap.add_argument("--style", help="the brand's video_style.json: picks each plan beat's role from its scene type's learned sound")
    ap.add_argument("--picks", help="the owner's copied plan text (Pick: lines); default: the plan's suggested options")
    a = ap.parse_args()

    total = duration_ms(a.video)
    found, skipped = [], []
    for line in a.add:
        at, role, label, side = (line.split("|", 3) + ["", "", ""])[:4]
        side = side.strip().lower()
        if side not in ("", "left", "right"):
            sys.exit(f"--add side must be left or right, got '{side}'")
        if role not in ROLES:
            sys.exit(f"--add role must be one of {ROLES}, got '{role}'")
        found.append(dict(at_ms=int(at), role=role, label=label.strip(), source="manual", strength=4, **({"side": side} if side else {})))
    if a.scripts:
        m, s = script_moments(a.scripts, a.reel, [float(x) for x in a.durations.split(",")] if a.durations else None)
        found += m
        skipped += s
    if a.plan:
        found += plan_moments(a.plan, a.style, a.picks)
    if not a.no_cuts:
        for t in scene_cuts(a.video, a.scene_threshold):
            found.append(dict(at_ms=max(0, t - LEAD_MS["cut"]), role="cut", label="hard cut to a new shot", source="picture", strength=2))
    if a.words:
        found += word_moments(a.words)

    mode = RM.norm(json.loads(Path(a.plan).read_text(encoding="utf-8")).get("reel_mode")) if a.plan else None   # old numbers read, new name stored
    cap = a.max_per_min
    if cap is None:   # with a learned style: about 1.5x the effects a minute the reference reels of this mode use (never under 12)
        mi = RM.mode_block(json.loads(Path(a.style).read_text(encoding="utf-8")).get("modes"), mode) if a.style and mode else {}
        dens = ((mi.get("use") or mi).get("sound") or {}).get("effects_per_10s")   # use: own, sibling, pooled or all reels (2026-11-19)
        cap = max(12, round(dens * 6 * 1.5)) if dens else 24
    keep, dropped = merge(found, a.min_gap_ms, cap, total)
    for i, m in enumerate(sorted(keep, key=lambda m: m["at_ms"]), 1):
        m["id"] = f"m{i:02d}"
    out = dict(video=str(a.video), total_ms=total, min_gap_ms=a.min_gap_ms, reel_mode=mode, max_per_min=cap, moments=sorted(keep, key=lambda m: m["at_ms"]), skipped=skipped + dropped)
    wd = Path(a.workdir)
    wd.mkdir(parents=True, exist_ok=True)
    (wd / "moments.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    for m in out["moments"]:
        print(f"{m['id']}  {m['at_ms']:>6} ms  {m['role']:<8} {m['source']:<10} {m['label']}")
    for s in out["skipped"]:
        print(f"  SKIPPED {s['at_ms']:>6} ms {s.get('role')} {s['label']}: {s['reason']}")
    print(f"{len(out['moments'])} moments ({len(out['skipped'])} skipped) -> {wd / 'moments.json'}")


if __name__ == "__main__":
    main()
