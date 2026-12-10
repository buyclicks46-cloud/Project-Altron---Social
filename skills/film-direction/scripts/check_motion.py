#!/usr/bin/env python
"""Measure a finished reel (and its presenter plan) against references/motion-rules.json.

  python check_motion.py <video.mp4> [--plan <presenter-plan.json, AI storyboard.md or Brand footage plan.json>] [--footage <reel-render mp4>] [--kind code] [--json out.json]
  Full AI video: give the edited reel as <video.mp4> and reel-render's stitched file as --footage: model_cut is measured on the
  footage, because the edit's own cards and end card are planned changes the storyboard does not list.
  Brand footage: the plan is pro-edit's Remotion plan.json (read by brand_footage.py); its protected end card is left out of
  frozen_run and shot_length and measured by end_card_silence instead.
  python check_motion.py --selftest

Read-only: never edits the reel or the plan. Exit 0 = every measured rule passed, 1 = at least one flag.
Needs only numpy and ffmpeg/ffprobe on PATH.
"""
import argparse, json, subprocess, sys
from pathlib import Path
import numpy as np
import brand_rules

RULES = Path(__file__).resolve().parent.parent / "references" / "motion-rules.json"
W, H = 108, 192  # small gray frames are enough to measure motion


def load_frames(video):
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
         "-of", "csv=p=0", str(video)], capture_output=True, text=True, check=True).stdout.strip()
    n, d = probe.split(",")[0].split("/")   # some files print "25/1,"
    fps = float(n) / float(d)
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"scale={W}:{H},format=gray", "-f", "rawvideo", "-"],
        capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W), fps


def motion(frames):
    """d[t] = mean absolute pixel change from frame t-1 to t (0-255); d[0] = 0."""
    f = frames.astype(np.int16)
    return np.concatenate([[0.0], np.abs(np.diff(f, axis=0)).mean(axis=(1, 2))])


def find_cuts(d, fps, floor=12.0):
    """A cut = a spike far above the surrounding motion and above an absolute floor."""
    cuts = []
    for t in range(1, len(d)):
        lo, hi = max(0, t - 15), min(len(d), t + 16)
        local = np.median(d[lo:hi])
        if d[t] > floor and d[t] > 4 * max(local, 0.5) and (not cuts or t - cuts[-1] > 3):
            cuts.append(t)
    return [c / fps for c in cuts]


def frozen_runs(d, fps, eps, min_s, skip_tail_s):
    n_end = len(d) - int(skip_tail_s * fps)
    runs, start = [], None
    for t in range(1, n_end + 1):
        still = t < n_end and d[t] < eps
        if still and start is None:
            start = t
        if not still and start is not None:
            if (t - start) / fps >= min_s:
                runs.append((start / fps, t / fps))
            start = None
    return runs


def tc(s):
    return f"{int(s // 60)}:{s % 60:05.2f}"


def longest_run(vals, same):
    best, best_start, cur, cur_start = (1, 0, 1, 0) if vals else (0, 0, 0, 0)
    for i in range(1, len(vals)):
        if same(vals[i], vals[i - 1]):
            cur += 1
        else:
            cur, cur_start = 1, i
        if cur > best:
            best, best_start = cur, cur_start
    return best, best_start


def load_plan(path, video_s=None):
    """(shots, tail) from a presenter plan (.json), a Full AI video storyboard (.md, ai_video.py) or a Brand footage plan (brand_footage.py)."""
    if str(path).lower().endswith(".md"):
        import ai_video
        return ai_video.shots(path, video_s), 0.5
    import brand_footage
    if brand_footage.is_plan(path):
        return brand_footage.shots(path), brand_footage.tail(path)
    plan = json.loads(Path(path).read_text(encoding="utf-8"))
    return plan["shots"], float(plan.get("tail", 0.5))


def run_checks(d, fps, shots, rules, kind, tail, brand=()):
    rules = brand_rules.loosened(rules, brand)
    out = []
    core = rules["core"]

    fr = core["frozen_run"]
    runs = frozen_runs(d, fps, fr["eps"], fr["max_s"], tail)
    worst = max((b - a for a, b in runs), default=0)
    card = shots and (shots[-1].get("bg") or {}).get("protected")   # a Brand footage end card: skipped as the tail, so not in the share either
    share = sum(b - a for a, b in runs) / (len(d) / fps - (tail if card else 0))
    out.append(dict(rule="frozen_run", ok=share <= fr["max_share"] and worst <= fr["hard_max_s"],
                    measured=f"{len(runs)} still stretches over {fr['max_s']} s = {share:.1%} of the reel (limit {fr['max_share']:.0%}), longest {worst:.2f} s (limit {fr['hard_max_s']} s)",
                    evidence=[f"{tc(a)} to {tc(b)} ({b - a:.2f} s)" for a, b in sorted(runs, key=lambda r: r[0] - r[1])[:8]]))

    cuts = find_cuts(d, fps)
    if shots:
        lens = [s["end"] - s["start"] for s in shots if not (s.get("bg") or {}).get("protected")]
        src = "plan"
    else:
        edges = [0.0] + cuts + [len(d) / fps]
        lens = [b - a for a, b in zip(edges, edges[1:])]
        src = "detected cuts"
    sl = rules["kinds"].get(kind, {}).get("shot_length", core["shot_length"])   # a kind may set its own
    med = float(np.median(lens))
    longest = [(i, l) for i, l in enumerate(lens) if l > sl["max_s"]]
    ok = sl["median_s"][0] <= med <= sl["median_s"][1] and not longest
    out.append(dict(rule="shot_length", ok=ok, measured=f"{len(lens)} shots ({src}), median {med:.2f} s, longest {max(lens):.2f} s",
                    evidence=[f"shot {i + 1} is {l:.2f} s" for i, l in longest[:8]]))

    lv = core["length_variety"]
    n, at = longest_run(lens, lambda a, b: abs(a - b) <= lv["tolerance"] * max(a, b))
    out.append(dict(rule="length_variety", ok=n <= lv["max_run_same_length"],
                    measured=f"longest run of near-equal shot lengths: {n}",
                    evidence=[f"shots {at + 1} to {at + n}"] if n > lv["max_run_same_length"] else []))

    if shots:
        tr = [s.get("tr", "cut") for s in shots]
        tn = rules["kinds"].get(kind, {}).get("transition_run", core["transition_run"])   # a kind may switch it off
        n, at = longest_run(tr, lambda a, b: a == b)
        out.append(dict(rule="transition_run", ok=True, measured=f"not used for this kind (longest run of '{tr[at]}': {n})", evidence=[]) if tn.get("off") else
                   dict(rule="transition_run", ok=n <= tn["max_run_same_tr"],
                        measured=f"longest run of the same transition ('{tr[at]}'): {n}",
                        evidence=[f"shots {at + 1} to {at + n}"] if n > tn["max_run_same_tr"] else []))

        k = rules["kinds"].get(kind, {})
        if "handoff" in k:
            h = k["handoff"]
            if len(shots) >= h["min_shots"]:
                carry = [i for i, t in enumerate(tr) if t in h["carry_tr"]]
                cut_share = tr.count("cut") / len(tr)
                ok = h["carry_overs"][0] <= len(carry) <= h["carry_overs"][1] and cut_share <= h["max_cut_share"]
                out.append(dict(rule="handoff", ok=ok,
                                measured=f"{len(carry)} carry-overs (want {h['carry_overs'][0]} to {h['carry_overs'][1]}), {cut_share:.0%} plain cuts (limit {h['max_cut_share']:.0%})",
                                evidence=[]))
            else:
                out.append(dict(rule="handoff", ok=True, measured=f"skipped: only {len(shots)} shots", evidence=[]))
        if "dead_space" in k:
            ds = k["dead_space"]
            kinds = [(s.get("bg") or {}).get("kind") for s in shots]
            text_only = [i for i, x in enumerate(kinds) if x in ds["text_only_kinds"] or x is None]
            share = len(text_only) / len(shots)
            out.append(dict(rule="dead_space", ok=share <= ds["max_share"],
                            measured=f"{len(text_only)} of {len(shots)} shots are text-only ({share:.0%}, limit {ds['max_share']:.0%})",
                            evidence=[]))
    stills = [b - a for a, b in frozen_runs(d, fps, fr["eps"], 0, tail)]
    counted = sum(s for s in stills if s >= fr["max_s"])
    out += brand_rules.measure(brand, shots, (counted / (len(d) / fps), max(stills, default=0)))
    return out, cuts


def plan_offset(cuts, shots):
    """Median gap in seconds between each plan shot start and the nearest detected cut (a finished file can lead with extra frames)."""
    if not cuts or not shots or len(shots) < 2:
        return 0.0
    c = np.array(cuts)
    # only cuts near a planned start: a blended scene change has no hard cut, and a far-off cut (fast action) gave a false offset
    gaps = [g for g in (c[np.argmin(abs(c - s["start"]))] - s["start"] for s in shots[1:]) if abs(g) <= 1.0]
    return float(np.median(gaps)) if gaps else 0.0


def report(video, res, cuts, shots):
    lines = [f"# Motion check: {Path(video).name}", ""]
    for r in res:
        lines.append(f"- {'PASS' if r['ok'] else 'FLAG'} **{r['rule']}**: {r['measured']}")
        lines += [f"    - {e}" for e in r["evidence"]]
    lines.append("")
    if shots:
        off = plan_offset(cuts, shots)
        lines.append(f"Info: plan has {len(shots)} shots (ending at {', '.join(tc(s['end']) for s in shots)}), {len(cuts)} hard cuts detected in the render, render runs {off:+.2f} s against the plan's times.")
    return "\n".join(lines)


def selftest():
    d = np.array([0.0] + [5.0] * 10 + [0.0] * 20 + [5.0] * 10)  # 20 still frames at 30 fps = 0.67 s
    assert len(frozen_runs(d, 30, 0.25, 0.5, 0)) == 1
    assert frozen_runs(np.array([0.0] + [5.0] * 40), 30, 0.25, 0.5, 0) == []
    d2 = np.full(120, 2.0); d2[60] = 40.0
    assert [round(c * 30) for c in find_cuts(d2, 30)] == [60]
    assert longest_run([1, 1, 1, 2, 2], lambda a, b: a == b) == (3, 0)
    assert round(plan_offset([2.8, 21.8, 22.03], [dict(start=s) for s in (0, 4, 10, 16, 22)]), 3) == 0.03   # far cuts ignored
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video", nargs="?")
    ap.add_argument("--plan")
    ap.add_argument("--kind", default="code")
    ap.add_argument("--json"), ap.add_argument("--footage")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.video:
        ap.error("video is required")
    rules = json.loads(RULES.read_text(encoding="utf-8"))
    frames, fps = load_frames(a.video)
    shots, tail = load_plan(a.plan, len(frames) / fps) if a.plan else (None, 0.5)
    import brand_footage
    kind = "ai_video" if a.plan and a.plan.lower().endswith(".md") else brand_footage.KIND if a.plan and brand_footage.is_plan(a.plan) else a.kind
    brand = brand_rules.load(a.plan or a.video)
    d = motion(frames)
    res, cuts = run_checks(d, fps, shots, rules, kind, tail, brand)
    if kind == "ai_video" and shots:
        import ai_video
        if a.footage:
            ff, f_fps = load_frames(a.footage)
            f_cuts = find_cuts(motion(ff), f_fps)
            f_shots = load_plan(a.plan, len(ff) / f_fps)[0]
        else:
            f_fps, f_cuts, f_shots = fps, cuts, shots
        res += ai_video.render_checks(a.footage or a.video, f_fps, f_shots, brand_rules.loosened(rules, brand), f_cuts, plan_offset(f_cuts, f_shots))
    if kind == brand_footage.KIND and shots:
        res += brand_footage.render_checks(a.video, len(frames) / fps, shots, brand_rules.loosened(rules, brand))
    print(report(a.video, res, cuts, shots))
    if a.json:
        Path(a.json).write_text(json.dumps(dict(video=str(a.video), fps=fps, results=res), indent=1), encoding="utf-8")
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    main()
