"""H7 monthly spot check: pick finished steps from each client's black box and build the packet for the skill-eval-judge.

Usage (run with python -I):
  spotcheck.py pick <ws> [--month YYYY-MM] [--n 3]   choose up to N finished skills from that month and write <ws>/_system/eval/spotcheck-<month>.md
  spotcheck.py due  <ws> [<ws> ...]                  per client: the date of its last spot check, or DUE when there is none in 30 days
  spotcheck.py selftest

This script only picks and prepares. The judge is an agent: the session sends each packet to `skill-eval-judge`, then records the verdict with
  golden_gate.py record --skill S --case spot-<run> --overall PASS|FAIL|INCONCLUSIVE --source spot --client <slug> --note "<Case note>"
A spot FAIL is also written to docs/evals/golden-backlog.md by `record`, to be turned into a synthetic golden case; a client's files never go into a golden file.
"""
import hashlib
import re
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import golden_gate as gg  # noqa: E402
import ledger  # noqa: E402

DUE_DAYS = 30


def trusted_skills(root):
    """Skills the judge was calibrated on (docs/evals/judge-calibration.md, 'Skill under test')."""
    f = root / "docs" / "evals" / "judge-calibration.md"
    return set(re.findall(r"Skill under test:\*\*\s*`([\w-]+)`", f.read_text(encoding="utf-8"))) if f.is_file() else set()


def last_spot(root, slug):
    d = [r["date"] for r in gg.read_history(gg.paths(root)[1]) if r["source"] == "spot" and r["client"] == slug]
    return max(d) if d else None


def is_due(root, slug):
    d = last_spot(root, slug)
    return d is None or (date.today() - date.fromisoformat(d)).days > DUE_DAYS


def finished(ws, month):
    """Latest OK end line per skill for the month. The save check's line (savecheck/<skill>) is the record of a finished step today."""
    out = {}
    for r in ledger.read_lines(ws):
        if r.get("event") != "end" or r.get("status") != "OK" or not str(r.get("ts", "")).startswith(month) or not r.get("files"):
            continue
        step = r["step"]
        if step.startswith("preflight/"):
            continue
        out[step.removeprefix("savecheck/")] = r
    return out


def pick(root, ws, month, n):
    slug = ledger.client_slug(ws)
    recent = {r["skill"] for r in gg.read_history(gg.paths(root)[1]) if r["source"] == "spot" and r["client"] == slug
              and (date.today() - date.fromisoformat(r["date"])).days <= DUE_DAYS}
    cands = {s: r for s, r in finished(ws, month).items() if gg.skill_dir(root, s) and s not in recent}
    chosen = sorted(cands, key=lambda s: hashlib.sha1(f"{slug}{month}{s}".encode()).hexdigest())[:n]  # same month, same picks
    trust = trusted_skills(root)
    md = [f"# Judge spot check: {slug}, {month}", "",
          f"Picked {len(chosen)} of {len(cands)} finished skills from the black box ({len(recent)} skipped: checked in the last {DUE_DAYS} days). Send each block below to the `skill-eval-judge` agent, one at a time, then record the verdict.", ""]
    if not chosen:
        md.append("Nothing to check: no finished skill step with files is recorded for this month (the doctor and the save check write them as the skills run).")
    for s in chosen:
        r = cands[s]
        sd = gg.skill_dir(root, s)
        now = ledger.skill_version(s)
        note = "The skill has changed since this run" if r.get("skill_version") not in (now, None, "unknown") else "Same skill version as the run"
        md += [f"## {s}", "",
               f"- Run `{r['run']}`, finished {r['ts']}. {note}.",
               f"- Judge trust: {'calibrated on this skill (24 of 24 right)' if s in trust else 'NOT calibrated on this skill: a PASS proves little, a FAIL still needs a look'}.", "",
               "Send to the judge:", "```",
               f"skill: {s}, SKILL.md at {sd / 'SKILL.md'}",
               f"case: real run. Workspace W = {ws}, slug {slug}. No input was withheld.",
               "evidence (files this run wrote):"] + [f"  - {f['path']}" for f in r["files"]] + [
               f"run log: {ledger.log_path(ws)} (lines for run {r['run']})",
               "code checks: none run beyond the save check line in the run log",
               "```", "",
               f"Then: `python -I golden_gate.py record --skill {s} --case spot-{r['run']} --overall <verdict> --source spot --client {slug} --note \"<the judge's Case note>\"`", ""]
    out = ws / "_system" / "eval" / f"spotcheck-{month}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(md), encoding="utf-8")
    return out, chosen


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    root = gg.ROOT
    opt = lambda f, d=None: a[a.index(f) + 1] if f in a else d
    if a[0] == "pick" and len(a) > 1:
        ws = ledger.ws_path(a[1])
        out, chosen = pick(root, ws, opt("--month", date.today().strftime("%Y-%m")), int(opt("--n", 3)))
        print(out.read_text(encoding="utf-8"))
    elif a[0] == "due":
        for w in a[1:]:
            slug = ledger.client_slug(ledger.ws_path(w))
            print(f"{slug}: " + ("DUE (no spot check in the last 30 days)" if is_due(root, slug) else f"last spot check {last_spot(root, slug)}"))
    else:
        sys.exit(__doc__)


def selftest():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t) / "skills"
        for s in ("alpha", "beta", "gamma"):
            (root / "1 P" / s).mkdir(parents=True)
            (root / "1 P" / s / "SKILL.md").write_text(s, encoding="utf-8")
        (root / "docs" / "evals").mkdir(parents=True)
        (root / "docs" / "evals" / "judge-calibration.md").write_text("- **Skill under test:** `alpha` (x)", encoding="utf-8")
        assert trusted_skills(root) == {"alpha"}
        ws = Path(t) / "Cafe"
        (ws / "_system" / "logs").mkdir(parents=True)
        month = date.today().strftime("%Y-%m")
        ledger.append(ws, {"run": "r1", "step": "savecheck/alpha", "event": "end", "status": "OK", "files": [{"path": "01-brand/a.md", "sha1": "1"}]})
        ledger.append(ws, {"run": "r2", "step": "savecheck/beta", "event": "end", "status": "OK", "files": [{"path": "01-brand/b.md", "sha1": "1"}]})
        ledger.append(ws, {"run": "r3", "step": "savecheck/gamma", "event": "end", "status": "FAILED", "reason": "x", "files": []})
        ledger.append(ws, {"run": "r4", "step": "preflight/alpha", "event": "end", "status": "OK", "files": [{"path": "x", "sha1": "1"}]})
        ledger.append(ws, {"run": "r5", "step": "ghost", "event": "end", "status": "OK", "files": [{"path": "x", "sha1": "1"}]})
        assert set(finished(ws, month)) == {"alpha", "beta", "ghost"}
        out, chosen = pick(root, ws, month, 5)
        assert set(chosen) == {"alpha", "beta"}, chosen  # gamma failed, ghost has no skill folder, preflight lines are not runs
        txt = out.read_text(encoding="utf-8")
        assert "calibrated on this skill" in txt and "NOT calibrated" in txt
        assert pick(root, ws, month, 5)[1] == chosen, "same month must give the same picks"
        assert is_due(root, "cafe")
        gg.record(root, "alpha", "spot-r1", "PASS", source="spot", client="cafe")
        assert not is_due(root, "cafe") and pick(root, ws, month, 5)[1] == ["beta"], "a skill checked this month is skipped"
    print("spotcheck selftest OK")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["selftest"] else main()
