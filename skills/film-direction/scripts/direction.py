#!/usr/bin/env python
"""Direction sheet for one reel, made BEFORE any render.

  python direction.py seed  <presenter-plan.json> --out direction.json   # fills what the plan already says
  python direction.py seed  <storyboard.md> [--vo <_vo.json>] --out direction.json   # Full AI video (ai_video.py)
  python direction.py seed  <Remotion plan.json> --out direction.json     # Brand footage (brand_footage.py)
  python direction.py check <direction.json> [--plan <presenter-plan.json>] [--json out.json]
  python direction.py sheet <direction.json> --out sheet.png             # thumbnail sheet for the checker agent
  python direction.py --selftest

The planner (Claude) then fills `hero`, `hold` and `carries` for every beat. Read-only on the plan.
direction.json: {"post_id", "kind", "plan", "beats": [{n, start, end, line, build, hero, hero_at,
  enter, hold: {type, amount, dir, what}, carries, carry_tr, mascot: {side, pose}}]}
"""
import argparse, json, sys
from pathlib import Path
from check_motion import longest_run, tc, RULES
import brand_rules
import ai_video
import brand_footage

PAGES = {"orange": "#E8531F", "dark": "#10201F", "white": "#F2EFE9"}
HERO_AT = {"left-third": (.05, .18, .40, .45), "right-third": (.55, .18, .95, .45), "top-third": (.08, .12, .92, .32),
           "bottom-third": (.08, .62, .92, .85), "center": (.2, .35, .8, .6), "full": (.03, .07, .97, .97)}


def rules():
    return json.loads(RULES.read_text(encoding="utf-8"))


def seed(plan_path):
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    beats = []
    for i, s in enumerate(plan["shots"]):
        bg, kind = s.get("bg") or {}, (s.get("bg") or {}).get("kind")
        line = " ".join(c["text"] for c in plan["captions"] if min(c["end"], s["end"]) - max(c["start"], s["start"]) > .1)   # on screen in this shot, not only starting in it
        # text cards are their own hero; for a picture the planner must say what the viewer looks at (left empty on purpose, `complete` fails until it is written)
        hero = {"headline": " ".join(bg.get("lines", [])), "number": f"{bg.get('big', '')} {bg.get('unit', '')}".strip(),
                "end": bg.get("big", "")}.get(kind, "")
        source = Path(bg.get("path") or bg.get("image") or "").stem
        # what presenter_reel.py does: a clip pans 12 % unless pan is false (then it plays by itself); every other card pushes by the shot's "push", 3.5 % without it
        if kind == "clip":
            hold = {"type": "pan", "amount": 0.12, "dir": "right"} if bg.get("pan", True) else {"type": "clip", "amount": 1.0, "dir": "none"}
        else:
            hold = {"type": "push", "amount": s.get("push", 0.035), "dir": "in"}
        tr = s.get("tr", "cut")
        beats.append(dict(n=i + 1, start=s["start"], end=s["end"], line=line, build=kind, source=source, hero=hero,
                          hero_at="center" if kind == "end" else "top-third" if kind in ("headline", "number") else "full",
                          enter=tr, hold=hold, carries="from the plan's " + tr if tr in ("match", "grow", "mask") else "none",
                          carry_tr=tr if tr in ("match", "grow", "mask") else "none",
                          mascot=dict(side=s.get("side", "none"), pose=Path(s["pose"]).stem if s.get("pose") else "none")))
    return dict(post_id=Path(plan_path).parent.name, kind="code", plan=str(plan_path), beats=beats)


def check(dr, plan=None):
    if dr.get("kind") == "ai_video":
        return ai_video.check(dr, plan)
    if dr.get("kind") == brand_footage.KIND:
        return brand_footage.check(dr, plan)
    brand = brand_rules.load(plan) if plan else []
    r = brand_rules.loosened(rules(), brand)
    core, d = r["core"], r["direction"]
    h = r["kinds"].get(dr.get("kind", "code"), {}).get("handoff")
    B, out = dr["beats"], []

    def missing(b):
        return [k for k, ok in (("hero missing", bool(str(b.get("hero", "")).strip())),
                                ("hero is only the file name", not b.get("source") or str(b.get("hero", "")).strip() != b["source"]),
                                ("hero_at not allowed", b.get("hero_at") in d["hero_at_allowed"]),
                                ("hold type unknown", (b.get("hold") or {}).get("type") in d["hold_types"]), ("carries missing", bool(str(b.get("carries", "")).strip()))) if not ok]
    bad = [f"beat {b['n']}: " + ", ".join(m) for b in B if (m := missing(b))]
    out.append(dict(rule="complete", ok=not bad, measured=f"{len(bad)} of {len(B)} beats incomplete", evidence=bad[:8]))

    dead, secs = [], 0.0
    for b in B:
        dur, ho = b["end"] - b["start"], b.get("hold") or {}
        if dur <= d["enter_s"] + core["frozen_run"]["max_s"]:
            continue
        moves, kind = ho.get("type") in ("push", "pan", "drift", "bob"), b.get("build")
        if kind in d["flat_builds"]:   # the engine can only push a flat card
            need = d["min_push_per_s"].get(kind, d["min_push_per_s"]["default"]) * dur
            moves = ho.get("type") == "push" and need - 1e-6 <= ho.get("amount", 0) <= d["max_push"]
            b = dict(b, need=round(need, 3))
        alive = ho.get("type") in d["live_hold_types"] or moves
        if not alive:
            dead.append(b)
            secs += dur - d["enter_s"]
    total = B[-1]["end"] - B[0]["start"]
    share, worst = secs / total, max((b["end"] - b["start"] - d["enter_s"] for b in dead), default=0)
    out.append(dict(rule="live_hold", ok=share <= core["frozen_run"]["max_share"] and worst <= core["frozen_run"]["hard_max_s"],
                    measured=f"{len(dead)} beats rest after their entrance = {share:.0%} of the reel (limit {core['frozen_run']['max_share']:.0%}), longest {worst:.2f} s (limit {core['frozen_run']['hard_max_s']} s)",
                    evidence=[f"beat {b['n']} ({tc(b['start'])}, {b['end'] - b['start']:.2f} s): {(b.get('hold') or {}).get('type')} {(b.get('hold') or {}).get('amount', '')}" + (f" (a flat card this long needs push {b['need']}, max {d['max_push']})" if "need" in b else "") for b in dead[:8]]))

    if h and len(B) >= h["min_shots"]:
        carry = [b for b in B if b.get("carry_tr") in h["carry_tr"]]
        cut_share = sum(1 for b in B if b.get("enter", "cut") == "cut") / len(B)
        unnamed = [b["n"] for b in carry if str(b.get("carries", "none")).strip().lower() == "none"]
        out.append(dict(rule="handoff", ok=h["carry_overs"][0] <= len(carry) <= h["carry_overs"][1] and cut_share <= h["max_cut_share"] and not unnamed,
                        measured=f"{len(carry)} carry-overs (want {h['carry_overs'][0]} to {h['carry_overs'][1]}), {cut_share:.0%} plain cuts (limit {h['max_cut_share']:.0%})",
                        evidence=[f"beat {n} is a carry-over but names nothing that carries" for n in unnamed]))

    sig = [(b.get("build"), b.get("hero_at"), (b.get("hold") or {}).get("type")) for b in B]
    n, at = longest_run(sig, lambda a, b: a == b)
    out.append(dict(rule="same_action_run", ok=n <= d["max_run_same"], measured=f"longest run of beats with the same build, place and hold: {n}",
                    evidence=[f"beats {at + 1} to {at + n}: {sig[at]}"] if n > d["max_run_same"] else []))

    if plan:
        shots = json.loads(Path(plan).read_text(encoding="utf-8"))["shots"]
        off = [i + 1 for i, (b, s) in enumerate(zip(B, shots)) if abs(b["start"] - s["start"]) > .01 or abs(b["end"] - s["end"]) > .01]
        # the sheet must describe what will really be rendered: same entrance, and a flat card's push is in the plan
        diff = [f"beat {i + 1}: sheet says {b.get('enter')}, plan has {s.get('tr', 'cut')}" for i, (b, s) in enumerate(zip(B, shots)) if b.get("enter", "cut") != s.get("tr", "cut")]
        diff += [f"beat {i + 1}: sheet says push {b['hold'].get('amount')}, plan shot has push {s.get('push', 0.035)}" for i, (b, s) in enumerate(zip(B, shots))
                 if b.get("build") in d["flat_builds"] and (b.get("hold") or {}).get("type") == "push" and abs(b["hold"].get("amount", 0) - s.get("push", 0.035)) > .001]
        ok = len(shots) == len(B) and not off and not diff
        out.append(dict(rule="matches_plan", ok=ok, measured=f"direction has {len(B)} beats, plan has {len(shots)} shots", evidence=([f"beats off the plan's times: {off[:10]}"] if off else []) + diff[:8]))
        out += brand_rules.measure(brand, shots)
    return out


def sheet(dr, out_png):
    from PIL import Image, ImageDraw, ImageFont
    tw, th, cols, pad, foot = 180, 320, 8, 8, 62
    f = lambda n: ImageFont.truetype("C:/Windows/Fonts/arialn.ttf", n)
    B = dr["beats"]
    rows = (len(B) + cols - 1) // cols
    im = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + foot + pad) + pad), "#202020")
    dw = ImageDraw.Draw(im)
    bad = {int(e.split()[1].rstrip(":")) for r in check(dr) if r["rule"] == "live_hold" for e in r["evidence"]}
    for i, b in enumerate(B):
        x0, y0 = pad + (i % cols) * (tw + pad), pad + (i // cols) * (th + foot + pad)
        pg = PAGES.get("orange" if b["build"] in ("headline", "number", "end") else "dark" if b["build"] in ("clip", "full", "screen", "chat", "ai_scene", "footage") else "white")
        dw.rectangle([x0, y0, x0 + tw, y0 + th], fill=pg, outline="#E02020" if b["n"] in bad else "#888", width=3 if b["n"] in bad else 1)
        hx0, hy0, hx1, hy1 = HERO_AT.get(b["hero_at"], HERO_AT["center"])
        dw.rectangle([x0 + hx0 * tw, y0 + hy0 * th, x0 + hx1 * tw, y0 + hy1 * th], outline="white", width=2)
        dw.text((x0 + hx0 * tw + 3, y0 + hy0 * th + 3), str(b["hero"] or "?? hero not written")[:30], fill="white", font=f(13))
        if b["build"] == "ai_scene":   # no picture exists before the paid render: show what the model is asked for
            import textwrap
            y = y0 + .14 * th
            for label in ("start_frame", "end_frame", "camera"):
                for ln in textwrap.wrap(f"{label.split('_')[0]}: {b.get(label, '')}", 34)[:7]:
                    dw.text((x0 + 6, y), ln, fill="#C8C8C8", font=f(11))
                    y += 13
                y += 4
        if b.get("on_screen"):   # Brand footage: the headline words the template draws on this shot
            dw.text((x0 + 6, y0 + .5 * th), "on screen: " + b["on_screen"][:24], fill="#FFE08A", font=f(12))
        m = b.get("mascot") or {}
        if m.get("side") not in (None, "none"):
            mx = {"left": .04, "right": .52, "center": .27}.get(m["side"], .04)
            dw.rectangle([x0 + mx * tw, y0 + .68 * th, x0 + (mx + .44) * tw, y0 + th], outline="#BBBBBB", width=1)
            dw.text((x0 + mx * tw + 3, y0 + .72 * th), "mascot", fill="#BBBBBB", font=f(11))
        ho = b.get("hold") or {}
        dw.text((x0 + 4, y0 + 3), f"{b['n']}  {tc(b['start'])}  {b['end'] - b['start']:.1f}s", fill="white", font=f(12))
        dw.text((x0 + 4, y0 + th - 16), f"hold: {ho.get('type')} {ho.get('amount', '')}", fill="#FFE08A", font=f(12))
        dw.text((x0 + 2, y0 + th + 3), f"{b['enter']}: {str(b['carries'])[:30]}", fill="#7CFC9A" if b.get("carry_tr", "none") != "none" or dr.get("kind") in ("ai_video", brand_footage.KIND) and ai_video.carried(b) else "#FF9A9A", font=f(12))
        dw.text((x0 + 2, y0 + th + 19), '"' + str(b["line"])[:34] + '"', fill="white", font=f(12))
    im.save(out_png)


def selftest():
    dr = dict(kind="code", beats=[dict(n=i + 1, start=i * 1.0, end=i * 1.0 + 1.0, build="headline", hero="x", hero_at="center", enter="cut",
              hold=dict(type="push", amount=0.035), carries="none", carry_tr="none") for i in range(16)])
    res = {r["rule"]: r for r in check(dr)}
    assert not res["live_hold"]["ok"] and not res["handoff"]["ok"] and not res["same_action_run"]["ok"] and res["complete"]["ok"]
    for b in dr["beats"]:
        b["hold"] = dict(type="clip", amount=1.0)
    assert {r["rule"]: r for r in check(dr)}["live_hold"]["ok"]
    for b in dr["beats"]:   # 1 s headline: 0.06 is too slow, 0.18 is enough, 0.5 is over the engine's limit
        b["hold"] = dict(type="push", amount=0.06)
    live = lambda: {r["rule"]: r for r in check(dr)}["live_hold"]["ok"]
    assert not live()
    for amount, want in ((0.18, True), (0.5, False)):
        for b in dr["beats"]:
            b["hold"]["amount"] = amount
        assert live() is want, amount
    dr["beats"][0].update(source="pin-1", hero="pin-1")
    assert not {r["rule"]: r for r in check(dr)}["complete"]["ok"]
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", choices=["seed", "check", "sheet"])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--out"), ap.add_argument("--plan"), ap.add_argument("--json"), ap.add_argument("--vo"), ap.add_argument("--master-table")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.cmd == "seed":
        dr = ai_video.seed(a.file, a.vo, a.master_table) if a.file.lower().endswith(".md") else brand_footage.seed(a.file) if brand_footage.is_plan(a.file) else seed(a.file)
        Path(a.out).write_text(json.dumps(dr, indent=1, ensure_ascii=False), encoding="utf-8")
        return print("wrote", a.out)
    dr = json.loads(Path(a.file).read_text(encoding="utf-8"))
    if a.cmd == "sheet":
        sheet(dr, a.out)
        for_agent = brand_rules.write_for("direction-checker", dr.get("plan") or a.file, Path(a.out).parent)
        return print("wrote", a.out, f"and {for_agent}" if for_agent else "")
    res = check(dr, a.plan or dr.get("plan"))
    print(f"# Direction check: {dr.get('post_id')}\n")
    for r in res:
        print(f"- {'PASS' if r['ok'] else 'FLAG'} **{r['rule']}**: {r['measured']}")
        for e in r["evidence"]:
            print("    -", e)
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1), encoding="utf-8")
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    main()
