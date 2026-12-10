#!/usr/bin/env python
"""A brand's own motion rules, saved by /calibrate, read by the film-direction checks.

  python brand_rules.py list <brand folder or any file inside it>   # what the checks will read; fails on a rule it cannot read
  python brand_rules.py --selftest

Rules live in 01-brand/{slug}-calibration.md (this brand) and references/all-brands-motion-rules.md (only when the owner said all brands).
A motion rule is a block "## R-001 | title | active" with "- Applies to: motion..." and one "- Check:" line:
  - Check: script {"what": "shot_s", "max": 2}          measured by the scripts
  - Check: direction-checker                            judged by that agent, before the render
  - Check: reel-reviewer                                judged by that agent, from frames of the finished reel
  - Check: loosen {"rule": "shot_length", "key": "max_s", "value": 4}   needs a "- Loosen approved:" line too
A rule that cannot be read stops the check: a saved rule is never skipped in silence.
"""
import copy, json, re, sys
from itertools import groupby
from pathlib import Path

ALL_BRANDS = Path(__file__).resolve().parent.parent / "references" / "all-brands-motion-rules.md"
AGENTS = ("direction-checker", "reel-reviewer")
FIELD_VALUES = {   # the names presenter_reel.py draws; a misspelt one would make a rule that never fires
    "tr": "cut swipe punch flash burn match grow mask dissolve fade wipe",
    "mascot": "yes no",
    "build": "bar beat calendar chat checklist chips clip diagram duo end full grid headline icon image kinetic live msg notify number "
             "portrait progress row screen stack text ticklist toggle trio window world ai_scene footage"}
PLAN_WHATS = ("shot_s", "first_shot_s", "count", "share", "run", "push_per_s")
VIDEO_WHATS = ("still_share", "longest_still_s")


def rule_files(near):
    """The brand's calibration file (walking up from `near`), plus the all-brands file."""
    near, found = Path(near).resolve(), []
    for p in ([near] if near.is_dir() else []) + list(near.parents):
        brand = p / "01-brand"
        found = sorted(brand.glob("*-calibration.md")) if brand.is_dir() else sorted(p.glob("*-calibration.md"))
        if found or brand.is_dir():   # a brand root with no file yet: do not borrow a parent's rules
            break
    return found + ([ALL_BRANDS] if ALL_BRANDS.is_file() else [])


def parse(text, source="rules"):
    out = []
    for block in re.split(r"(?m)^## ", text)[1:]:
        head, *body = block.splitlines()
        parts = [x.strip() for x in head.split("|")]
        fields = dict(m.groups() for line in body if (m := re.match(r"- ([A-Za-z ]+?):\s*(.*)", line)))
        if len(parts) < 3 or parts[-1].lower() != "active" or "motion" not in fields.get("Applies to", "").lower():
            continue
        rid, check = parts[0], fields.get("Check", "").strip()

        def bad(why):
            raise SystemExit(f"cannot read motion rule {rid} in {source}: {why}. Fix or retire it with /calibrate.")
        kind, _, arg = check.partition(" ")
        r = dict(id=rid, title=parts[1], rule=fields.get("Rule", parts[1]), kind=kind)
        if kind in ("script", "loosen"):
            try:
                r["arg"] = json.loads(arg)
            except ValueError:
                bad("the Check line is not valid JSON")
        if kind == "script":
            a = r["arg"]
            if a.get("what") not in PLAN_WHATS + VIDEO_WHATS:
                bad(f"unknown measure {a.get('what')!r}")
            if not any(isinstance(a.get(k), (int, float)) for k in ("max", "min")):
                bad("no max or min number")
            if a["what"] in VIDEO_WHATS and "max" not in a:
                bad("a still-time rule needs max")
            if a["what"] in ("count", "share", "run", "push_per_s"):
                field = "build" if a["what"] == "push_per_s" else a.get("field")
                known = FIELD_VALUES.get(field, "").split()
                if not a.get("is") or not set(a["is"]) <= set(known):
                    bad(f"'is' must be a list from: {' '.join(known) or 'field must be tr, build or mascot'}")
        elif kind == "loosen":
            if not fields.get("Loosen approved", "").strip():
                bad("it loosens a core rule without a 'Loosen approved' line")
        elif kind not in AGENTS:
            bad("Check must be script {...}, loosen {...}, direction-checker or reel-reviewer")
        out.append(r)
    return out


def load(near):
    return [r for f in rule_files(near) for r in parse(f.read_text(encoding="utf-8"), f)]


def loosened(core_rules, brand):
    """motion-rules.json with this brand's owner-approved loosenings applied (a copy)."""
    out = copy.deepcopy(core_rules)
    for r in (x for x in brand if x["kind"] == "loosen"):
        a = r["arg"]
        for group in (out["core"], *out["kinds"].values()):
            if a.get("key") in group.get(a.get("rule"), {}) and a.get("value") is not None:
                group[a["rule"]][a["key"]] = a["value"]
                break
        else:
            raise SystemExit(f"cannot read motion rule {r['id']}: there is no core number {a.get('rule')}.{a.get('key')}")
    return out


def _limits(a):
    return " and ".join(f"{word} {a[k]}" for k, word in (("max", "at most"), ("min", "at least")) if k in a)


def measure(brand, shots, still=None):
    """Result rows for the script rules. shots = plan shots; still = (share, longest) of a finished video, None before render."""
    out = []
    for r in (x for x in brand if x["kind"] == "script"):
        a, what, evidence = r["arg"], r["arg"]["what"], []
        broken = lambda v: ("max" in a and v > a["max"] + 1e-6) or ("min" in a and v < a["min"] - 1e-6)
        if what in VIDEO_WHATS:
            if still is None:
                continue
            value = still[0] if what == "still_share" else still[1]
            ok, shown = not broken(value), f"{value:.2f}"
        elif not shots:
            ok, shown, evidence = False, "not measured", ["this rule needs the presenter plan (--plan)"]
        else:
            lens = [s["end"] - s["start"] for s in shots]
            if what in ("shot_s", "first_shot_s"):
                values = [(i, v) for i, v in enumerate(lens if what == "shot_s" else lens[:1])]
            else:
                get = {"tr": lambda s: s.get("tr", "cut"), "mascot": lambda s: "yes" if s.get("pose") else "no",
                       "build": lambda s: (s.get("bg") or {}).get("kind")}["build" if what == "push_per_s" else a["field"]]
                hit = [get(s) in a["is"] for s in shots]
                where = ", ".join(str(i + 1) for i, h in enumerate(hit) if h)[:80]
                if what == "push_per_s":
                    values = [(i, s.get("push", 0.035) / lens[i]) for i, s in enumerate(shots) if hit[i]]
                else:
                    v = sum(hit) if what == "count" else sum(hit) / len(hit) if what == "share" else max((len(list(g)) for k, g in groupby(hit) if k), default=0)
                    values = [(None, v)]
            wrong = [(i, v) for i, v in values if broken(v)]
            ok = not wrong
            if values and values[0][0] is None:
                shown = f"{values[0][1]:.2f}" if what == "share" else str(values[0][1])
                evidence = [] if ok else [f"matching shots: {where or 'none'}"]
            else:
                shown = f"{len(wrong)} of {len(values)} shots break it"
                evidence = [f"shot {i + 1}: {v:.2f}" for i, v in wrong[:8]]
        label = what + (f" of {a.get('field', 'build')} {'/'.join(a['is'])}" if a.get("is") else "")
        out.append(dict(rule=f"brand {r['id']}", ok=ok, measured=f"{r['title']}: {label} {_limits(a)}, got {shown}", evidence=evidence))
    return out


def write_for(agent, near, folder):
    """Put the rules one agent must judge into folder/brand-rules.md, so no step can forget to pass them on."""
    mine = [r for r in load(near) if r["kind"] == agent]
    path = Path(folder) / "brand-rules.md"
    if not mine:
        path.unlink(missing_ok=True)
        return None
    path.write_text(f"# Owner-approved brand rules for {agent}\n\n" + "".join(f"- {r['id']}: {r['rule']}\n" for r in mine), encoding="utf-8")
    return path


def selftest():
    import tempfile
    block = lambda rid, check, extra="", status="active", to="motion; reel": f"## {rid} | t | {status}\n- Rule: r\n- Applies to: {to}\n- Check: {check}\n{extra}\n"
    text = (block("R-1", 'script {"what": "shot_s", "max": 2}') + block("R-2", 'script {"what": "run", "field": "build", "is": ["number"], "max": 1}')
            + block("R-3", "reel-reviewer") + block("R-4", "script {}", status="retired 2026-01-01") + block("R-5", "script {}", to="copy; all")
            + block("R-6", 'script {"what": "longest_still_s", "max": 0.2}'))
    rules = parse(text)
    assert [r["id"] for r in rules] == ["R-1", "R-2", "R-3", "R-6"]
    shot = lambda s, e, kind: dict(start=s, end=e, bg=dict(kind=kind))
    shots = [shot(0, 1, "number"), shot(1, 2, "number"), shot(2, 5, "clip")]
    assert [x["ok"] for x in measure(rules, shots)] == [False, False]   # still-time rule waits for the video
    assert [x["ok"] for x in measure(rules, [shot(0, 1, "number"), shot(1, 2, "clip")], (0.0, 0.1))] == [True, True, True]
    core = dict(core=dict(shot_length=dict(max_s=3.0)), kinds=dict(code={}))
    loose = 'loosen {"rule": "shot_length", "key": "max_s", "value": 4}'
    assert loosened(core, parse(block("R-7", loose, '- Loosen approved: 2026-12-07, "yes"')))["core"]["shot_length"]["max_s"] == 4
    assert core["core"]["shot_length"]["max_s"] == 3.0
    for wrong in (block("R-8", loose), block("R-9", "somebody"), block("R-10", 'script {"what": "count", "field": "build", "is": ["headlines"], "max": 1}')):
        try:
            parse(wrong)
        except SystemExit:
            continue
        raise AssertionError("accepted: " + wrong)
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "01-brand").mkdir()
        (Path(t) / "01-brand" / "x-calibration.md").write_text(text, encoding="utf-8")
        reel = Path(t) / "03-creatives" / "reel" / "p1"
        reel.mkdir(parents=True)
        assert [r["id"] for r in load(reel / "plan.json") if r["id"].startswith("R-")] == ["R-1", "R-2", "R-3", "R-6"]
        assert "R-3" in write_for("reel-reviewer", reel / "plan.json", reel).read_text(encoding="utf-8")
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    elif len(sys.argv) == 3 and sys.argv[1] == "list":
        files = rule_files(sys.argv[2])
        print("files read:", ", ".join(map(str, files)) or "none")
        for r in load(sys.argv[2]):
            print(f"- {r['id']} [{r['kind']}] {r['title']}" + (f"  {json.dumps(r['arg'])}" if "arg" in r else ""))
    else:
        sys.exit(__doc__)
