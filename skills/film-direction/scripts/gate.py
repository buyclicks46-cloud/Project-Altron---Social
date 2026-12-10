#!/usr/bin/env python
"""The film-direction loop's counter and lock: one attempt of one stage -> PASS, FIX (2 rounds) or HOLD.

  python gate.py <loop.json> plan   --direction <direction.json> --plan <plan.json> --agent PASS|FAIL [--fault "..."]
  python gate.py <loop.json> render --video <reel.mp4>           --plan <plan.json> --agent PASS|FAIL [--fault "..."]
       Full AI video: --plan <storyboard.md> --footage <reel-render's stitched mp4> (the plan stage uses the storyboard too)
       Brand footage: --plan <the Remotion plan.json> at both stages; the kind is read from the plan
  python gate.py --selftest

The script check of that stage is run here again (it cannot be reported by hand); --agent is the verdict on the agent's pass slip.
Exit 0 = PASS, 1 = FIX and try again, 2 = HOLD (HOLD.md and, for a render, hold.png are written next to loop.json) or refused.
A held reel stays held: only the owner clears it, by deleting loop.json.
"""
import argparse, hashlib, json, re, subprocess, sys, tempfile
from pathlib import Path
import brand_rules

HERE = Path(__file__).resolve().parent
ROUNDS = 2


def script_check(stage, a):
    """[failed rules] from direction.py check or check_motion.py, each with its evidence."""
    with tempfile.TemporaryDirectory() as t:
        j = Path(t) / "r.json"
        cmd = [sys.executable, "-B"] + ([str(HERE / "direction.py"), "check", a.direction, "--plan", a.plan] if stage == "plan"
                                        else [str(HERE / "check_motion.py"), a.video, "--plan", a.plan, "--kind", a.kind] + (["--footage", a.footage] if a.footage else [])) + ["--json", str(j)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if not j.is_file():
            sys.exit(f"the {stage} check did not run:\n{r.stderr}")
        res = json.loads(j.read_text(encoding="utf-8"))
    return [x for x in (res["results"] if isinstance(res, dict) else res) if not x["ok"]]


def decide(history, stage, passed, target):
    """history = earlier attempts. Returns (verdict, fix round used up)."""
    if any(h["verdict"] == "HOLD" for h in history):
        return "HELD", 0
    if stage == "render" and not any(h["stage"] == "plan" for h in history if h["verdict"] == "PASS"):
        return "NO PLAN PASS", 0
    if passed:
        return "PASS", 0
    fails = 1 + sum(1 for h in history if h["stage"] == stage and h["verdict"] == "FIX")
    return ("FIX", fails) if fails <= ROUNDS else ("HOLD", ROUNDS)


def fail_times(text):
    """The moments to show: the middle of every "a to b" stretch, and every timecode that stands alone."""
    sec = lambda t: int(t.split(":")[0]) * 60 + float(t.split(":")[1])
    one = r"\d+:\d\d\.\d\d"
    spans = re.findall(rf"({one}) to ({one})", text)
    alone = re.findall(one, re.sub(rf"{one} to {one}", "", text))
    return [(sec(a) + sec(b)) / 2 for a, b in spans] + [sec(t) for t in alone]


def hold_files(folder, stage, a, failed, faults):
    lines = [f"# HOLD: {stage} check failed after {ROUNDS} fix rounds", "",
             "This reel must not be delivered or published. The owner decides what happens next.", ""]
    for r in failed:
        lines += [f"- **{r['rule']}**: {r['measured']}"] + [f"    - {e}" for e in r["evidence"]]
    lines += [f"- reviewer: {f}" for f in faults]
    (folder / "HOLD.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    times = fail_times(chr(10).join(lines))
    if stage == "render" and times:
        from PIL import Image, ImageDraw
        shots = sorted(set(times))[:12]
        sheet = Image.new("RGB", (6 * 274, -(-len(shots) // 6) * 510), "#303030")
        for i, t in enumerate(shots):
            png = folder / "_hold_frame.png"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", a.video, "-frames:v", "1", "-vf", "scale=270:480", str(png)], check=True)
            x, y = (i % 6) * 274, (i // 6) * 510
            sheet.paste(Image.open(png), (x, y + 24))
            ImageDraw.Draw(sheet).text((x + 4, y + 6), f"{int(t // 60)}:{t % 60:05.2f}", fill="white")
            png.unlink()
        sheet.save(folder / "hold.png")


def selftest():
    h = []
    for want in ("FIX", "FIX", "HOLD", "HELD"):
        v, _ = decide(h, "plan", False, None)
        assert v == want, (v, want)
        h.append(dict(stage="plan", verdict=v))
    assert fail_times("0:01.00 to 0:02.00 (1.00 s), shot 3, 1:05.50") == [1.5, 65.5]
    assert decide([], "render", True, None)[0] == "NO PLAN PASS"
    assert decide([dict(stage="plan", verdict="PASS")], "render", True, None)[0] == "PASS"
    print("selftest ok")


def main():
    if "--selftest" in sys.argv:
        return selftest()
    ap = argparse.ArgumentParser()
    ap.add_argument("loop"), ap.add_argument("stage", choices=["plan", "render"])
    ap.add_argument("--plan", required=True), ap.add_argument("--direction"), ap.add_argument("--video")
    ap.add_argument("--kind", default="code"), ap.add_argument("--footage"), ap.add_argument("--agent", required=True, choices=["PASS", "FAIL"])
    ap.add_argument("--fault", action="append", default=[])
    a = ap.parse_args()
    target = a.direction if a.stage == "plan" else a.video
    if not target:
        ap.error("plan needs --direction, render needs --video")
    path = Path(a.loop)
    state = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"history": []}
    brand = brand_rules.load(a.plan)
    print("brand motion rules read:", ", ".join(f"{r['id']} ({r['kind']})" for r in brand) or "none")
    failed = script_check(a.stage, a)
    if a.stage == "render":   # a repair may have changed the plan: the approved sheet must still describe it
        approved = [h["file"] for h in state["history"] if h["stage"] == "plan" and h["verdict"] == "PASS"]
        if approved:
            a.direction = approved[-1]
            seen = {r["rule"] for r in failed}   # brand rules are measured by both checks
            failed += [r for r in script_check("plan", a) if r["rule"] not in seen]
    verdict, n = decide(state["history"], a.stage, not failed and a.agent == "PASS", target)
    if verdict in ("HELD", "NO PLAN PASS"):
        print(f"REFUSED: {'this reel is held (see HOLD.md); only the owner clears it' if verdict == 'HELD' else 'no plan check has passed, so nothing may be rendered or passed'}")
        sys.exit(2)
    state["history"].append(dict(stage=a.stage, verdict=verdict, agent=a.agent, file=str(target), sha1=hashlib.sha1(Path(target).read_bytes()).hexdigest(),
                                 failed=[r["rule"] for r in failed], faults=a.fault))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=1, ensure_ascii=False), encoding="utf-8")
    for r in failed:
        print(f"FLAG {r['rule']}: {r['measured']}")
        for e in r["evidence"]:
            print("    -", e)
    if verdict == "HOLD":
        hold_files(path.parent, a.stage, a, failed, a.fault)
    print({"PASS": f"PASS ({a.stage})", "FIX": f"FIX: round {n} of {ROUNDS}. Repair only what is listed, then run this again.",
           "HOLD": f"HOLD: written to {path.parent / 'HOLD.md'}"}[verdict])
    sys.exit({"PASS": 0, "FIX": 1, "HOLD": 2}[verdict])


if __name__ == "__main__":
    main()
