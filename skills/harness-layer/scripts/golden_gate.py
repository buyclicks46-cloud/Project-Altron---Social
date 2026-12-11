"""H7 gate: a skill with golden cases only reaches clients (D: -> C: in /sync-skills) when every case has a PASS for THIS version.

Usage (run with python -I):
  golden_gate.py check [skill ...]     CLEARED / HELD / UNGATED per skill. Exit 2 if any named skill is HELD. No names = every gated skill.
  golden_gate.py record --skill S --case ID --overall PASS|FAIL|INCONCLUSIVE|OVERRIDE [--source golden|spot] [--client C] [--note T]
                                       append one row to docs/evals/history.md, stamped with the skill's and the judge's current fingerprint
  golden_gate.py prepare <skill> <case> <outdir>   build the case's workspace (inputs, minus the withheld file, plus the overlay) for a test run
  golden_gate.py selftest

Files (skills root = the D: source):
  docs/evals/{skill}.md   golden cases. One block each: "### gc-01" then "- inputs:", "- slug:" (optional), "- withheld:", "- overlay:" (optional), "- lookalike_of:" (optional), "- expected:", "- rubric:"
  docs/evals/history.md   one row per judged case: date | skill | case | overall | skill_hash | judge_hash | source | client | note
A skill with no golden file is UNGATED (nothing to gate on). Only rows with source "golden" count for the gate; "spot" rows are field checks.
"""
import argparse
import hashlib
import re
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HEAD = "| date | skill | case | overall | skill_hash | judge_hash | source | client | note |\n|---|---|---|---|---|---|---|---|---|\n"
SKIP = {"__pycache__", ".venv", "node_modules", ".git"}


def paths(root):
    return root / "docs" / "evals", root / "docs" / "evals" / "history.md", next(iter(root.glob("*/workflow-validation/agents/skill-eval-judge.md")), None)


def skill_dir(root, skill):
    f = next(iter(root.glob(f"*/{skill}/SKILL.md")), None)
    return f.parent if f else None


def fingerprint(p):
    """sha1 (12) of every file in a skill folder (names and bytes), so an edit to a script or reference counts, not only SKILL.md."""
    p = Path(p)
    h = hashlib.sha1()
    files = [x for x in ([p] if p.is_file() else p.rglob("*")) if x.is_file() and not (SKIP & set(x.parts)) and x.suffix != ".pyc"]
    for f in sorted(files, key=lambda x: x.relative_to(p).as_posix() if p.is_dir() else x.name):  # case-sensitive order: Windows Path sorting ignores case, Linux does not
        h.update(f.name.encode() if p.is_file() else f.relative_to(p).as_posix().encode())
        h.update(f.read_bytes().replace(b"\r\n", b"\n"))  # Windows and Linux line endings fingerprint the same
    return h.hexdigest()[:12]


def parse_cases(path):
    """{case id: {field: text}} from a golden file."""
    cases, cur = {}, None
    for ln in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^###\s+(\S+)", ln)
        if m:
            cur = cases.setdefault(m.group(1), {})
            continue
        m = re.match(r"^-\s+(inputs|slug|withheld|overlay|lookalike_of|expected|rubric):\s*(.*)$", ln)
        if m and cur is not None:
            cur[m.group(1)] = m.group(2).strip()
    return cases


def lint(cases):
    bad = [f"{c}: no {k}" for c, f in cases.items() for k in ("inputs", "withheld", "expected", "rubric") if not f.get(k)]
    if not cases:
        bad.append("no cases")
    if not any(f.get("withheld", "none").lower() != "none" for f in cases.values()):
        bad.append("no case where the skill must stop or ask (a withheld input)")
    if not any(f.get("lookalike_of") for f in cases.values()):
        bad.append("no look-alike case (lookalike_of)")
    return bad


def read_history(hist):
    rows = []
    if hist.is_file():
        for ln in hist.read_text(encoding="utf-8").splitlines():
            c = [x.strip() for x in ln.strip().strip("|").split("|")]
            if len(c) == 9 and re.match(r"\d{4}-\d{2}-\d{2}$", c[0]):
                rows.append(dict(zip(("date", "skill", "case", "overall", "skill_hash", "judge_hash", "source", "client", "note"), c)))
    return rows


def status(root, skill):
    """('UNGATED'|'CLEARED'|'HELD', reason)"""
    evals, hist, judge = paths(root)
    gf = evals / f"{skill}.md"
    if not gf.is_file():
        return "UNGATED", "no golden cases for this skill"
    sd = skill_dir(root, skill)
    if sd is None:
        return "UNGATED", "skill folder not found"
    cases = parse_cases(gf)
    bad = lint(cases)
    if bad:
        return "HELD", "the golden file is incomplete: " + "; ".join(bad)
    sh, jh = fingerprint(sd), fingerprint(judge) if judge else "none"
    rows = [r for r in read_history(hist) if r["skill"] == skill and r["source"] == "golden"]
    why = []
    for cid in cases:
        mine = [r for r in rows if r["case"] == cid]
        last = mine[-1] if mine else None
        if last is None:
            why.append(f"{cid} has never been run")
        elif last["overall"] != "PASS":
            why.append(f"{cid} {last['overall']} on {last['date']}")
        elif last["skill_hash"] != sh:
            why.append(f"{cid} passed only for an older version of the skill ({last['date']})")
        elif last["judge_hash"] != jh:
            why.append(f"{cid} passed under an older judge ({last['date']}); results from two judge versions are not compared")
    return ("HELD", "; ".join(why)) if why else ("CLEARED", f"all {len(cases)} golden case(s) passed for this version")


def record(root, skill, case, overall, source="golden", client="-", note=""):
    evals, hist, judge = paths(root)
    sd = skill_dir(root, skill)
    row = [date.today().isoformat(), skill, case, overall, fingerprint(sd) if sd else "unknown", fingerprint(judge) if judge else "none", source, client, re.sub(r"[|\r\n]+", "/", note)[:300]]
    evals.mkdir(parents=True, exist_ok=True)
    if not hist.is_file():
        hist.write_text(HEAD, encoding="utf-8")
    with open(hist, "a", encoding="utf-8") as f:
        f.write("| " + " | ".join(row) + " |\n")
    if source == "spot" and overall == "FAIL":  # a real-run failure becomes a synthetic golden case later; never copy the client's files
        bl = evals / "golden-backlog.md"
        if not bl.is_file():
            bl.write_text("# Golden-case backlog\n\nA spot check FAILED on a real run. Turn each line into a synthetic golden case in `docs/evals/<skill>.md` (made-up brand, no client files), then delete the line here.\n\n", encoding="utf-8")
        with open(bl, "a", encoding="utf-8") as f:
            f.write(f"- {row[0]} | {skill} | {client} | {case} | {row[8]}\n")


def prepare(root, skill, case, out):
    evals = paths(root)[0]
    c = parse_cases(evals / f"{skill}.md").get(case)
    if c is None:
        sys.exit(f"no case {case} in docs/evals/{skill}.md")
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty: give an empty folder")
    ws = out / (c.get("slug") or Path(c["inputs"]).name)  # skills read the brand slug from the folder name
    shutil.copytree(root / c["inputs"], ws / "01-brand")
    if c.get("withheld", "none").lower() != "none":
        for w in c["withheld"].split(","):
            (ws / "01-brand" / w.strip()).unlink(missing_ok=True)
    if c.get("overlay"):
        shutil.copytree(root / c["overlay"], ws / "01-brand", dirs_exist_ok=True)
    print(ws)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check"); c.add_argument("skills", nargs="*"); c.add_argument("--root", default=str(ROOT))
    r = sub.add_parser("record"); r.add_argument("--skill", required=True); r.add_argument("--case", required=True)
    r.add_argument("--overall", required=True, choices=["PASS", "FAIL", "INCONCLUSIVE", "OVERRIDE"])
    r.add_argument("--source", default="golden", choices=["golden", "spot"]); r.add_argument("--client", default="-"); r.add_argument("--note", default="")
    r.add_argument("--root", default=str(ROOT))
    p = sub.add_parser("prepare"); p.add_argument("skill"); p.add_argument("case"); p.add_argument("out"); p.add_argument("--root", default=str(ROOT))
    a = ap.parse_args()
    root = Path(a.root)
    if a.cmd == "check":
        names = a.skills or sorted(f.stem for f in paths(root)[0].glob("*.md") if f.stem not in ("history", "judge-calibration"))
        held = 0
        for n in names:
            s, why = status(root, n)
            held += s == "HELD"
            print(f"{s}: {n} - {why}")
        sys.exit(2 if held else 0)
    if a.cmd == "record":
        record(root, a.skill, a.case, a.overall, a.source, a.client, a.note)
        print("recorded")
    if a.cmd == "prepare":
        prepare(root, a.skill, a.case, a.out)


def selftest():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        (root / "1 P" / "demo").mkdir(parents=True)
        (root / "1 P" / "demo" / "SKILL.md").write_text("v1", encoding="utf-8")
        (root / "1 P" / "workflow-validation" / "agents").mkdir(parents=True)
        (root / "1 P" / "workflow-validation" / "agents" / "skill-eval-judge.md").write_text("j1", encoding="utf-8")
        (root / "docs" / "evals").mkdir(parents=True)
        (root / "inp").mkdir()
        (root / "inp" / "a.md").write_text("A", encoding="utf-8")
        (root / "inp" / "b.md").write_text("B", encoding="utf-8")
        assert status(root, "demo")[0] == "UNGATED"
        (root / "inp" / "c.md").write_bytes(b"x\r\ny"); crlf = fingerprint(root / "inp" / "c.md"); (root / "inp" / "c.md").write_bytes(b"x\ny")
        assert fingerprint(root / "inp" / "c.md") == crlf, "line endings must not change a fingerprint"; (root / "inp" / "c.md").unlink()
        (root / "ord").mkdir(); (root / "ord" / "SKILL.md").write_text("S", encoding="utf-8"); (root / "ord" / "skill-brief.md").write_text("b", encoding="utf-8")
        assert fingerprint(root / "ord") == "2b9fafcecf8a", "file order must be the same on Windows and Linux"
        gf = root / "docs" / "evals" / "demo.md"
        gf.write_text("### g1\n- inputs: inp\n- withheld: none\n- expected: x\n- rubric: y\n", encoding="utf-8")
        assert status(root, "demo")[0] == "HELD" and "look-alike" in status(root, "demo")[1], "an incomplete golden file must hold"
        gf.write_text("### g1\n- inputs: inp\n- withheld: a.md\n- expected: x\n- rubric: y\n### g2\n- inputs: inp\n- withheld: none\n- lookalike_of: g1\n- expected: x\n- rubric: y\n", encoding="utf-8")
        assert "never been run" in status(root, "demo")[1]
        record(root, "demo", "g1", "PASS")
        assert "g2 has never" in status(root, "demo")[1], "one pass is not enough"
        record(root, "demo", "g2", "PASS")
        assert status(root, "demo")[0] == "CLEARED"
        record(root, "demo", "g2", "PASS", source="spot", client="x")
        record(root, "demo", "g2", "FAIL", source="spot", client="x", note="found | broken")
        assert status(root, "demo")[0] == "CLEARED", "a field check row must not change the gate"
        assert "found / broken" in (root / "docs" / "evals" / "golden-backlog.md").read_text(encoding="utf-8"), "a spot FAIL must reach the backlog"
        (root / "1 P" / "demo" / "SKILL.md").write_text("v2", encoding="utf-8")
        assert status(root, "demo")[0] == "HELD" and "older version" in status(root, "demo")[1]
        (root / "1 P" / "demo" / "scripts").mkdir()
        (root / "1 P" / "demo" / "scripts" / "x.py").write_text("print(1)", encoding="utf-8")
        record(root, "demo", "g1", "PASS"); record(root, "demo", "g2", "FAIL")
        assert "g2 FAIL" in status(root, "demo")[1]
        record(root, "demo", "g2", "PASS")
        assert status(root, "demo")[0] == "CLEARED"
        (root / "1 P" / "demo" / "scripts" / "x.py").write_text("print(2)", encoding="utf-8")
        assert status(root, "demo")[0] == "HELD", "a script edit must hold, not only SKILL.md"
        record(root, "demo", "g1", "PASS"); record(root, "demo", "g2", "PASS")
        (root / "1 P" / "workflow-validation" / "agents" / "skill-eval-judge.md").write_text("j2", encoding="utf-8")
        assert "older judge" in status(root, "demo")[1]
        ws = Path(t) / "out"
        prepare(root, "demo", "g1", ws)
        assert not (ws / "inp" / "01-brand" / "a.md").exists() and (ws / "inp" / "01-brand" / "b.md").exists()
    print("golden_gate selftest OK")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["selftest"] else main()
