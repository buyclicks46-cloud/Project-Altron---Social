"""H1 black box: one append-only file per client, _system/logs/{slug}-runs.jsonl, one line per step.

Usage (workspace = the client folder):
  ledger.py start  <ws> <step> [--run R]                       -> prints the run id
  ledger.py end    <ws> <step> --status OK|STOPPED|FAILED [--reason "..."] [--file REL ...] [--run R]
                   [--provider P --model M --fallback --cost USD]
  ledger.py close  <ws> [--run R]       mark every step that never ended as ENDED_NO_RESULT
  ledger.py hook   <ws>                 read a Claude Code hook JSON on stdin; log a start when the tool is Skill
  ledger.py tail   <ws> [N]

Never stores a secret (values that look like keys are blanked) and never records a path outside the client folder.
Line shape: ts, run, client, step, skill_version, event (start|end), status, reason, files[{path,sha1}], provider, model, fallback_used, cost_usd.
"""
import argparse
import hashlib
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

SECRET = re.compile(r"(sk-[A-Za-z0-9_-]{12,}|key[-_ ]?[A-Za-z0-9]{24,}|[A-Za-z0-9_-]{40,})")
SKILL_DIRS = [Path.home() / ".claude" / "skills"]
SKILLS_SRC = Path(__file__).resolve().parents[3]


def ws_path(arg):
    ws = Path(arg).resolve()
    if not (ws / "_system").is_dir():
        sys.exit(f"not a client folder (no _system): {ws}")
    return ws


def client_slug(ws):
    for p in (ws / "01-brand").glob("*-onboarding-intake.json"):
        return p.name.split("-onboarding-intake.json")[0]
    return ws.name.lower().replace(" ", "-")


def log_path(ws):
    d = ws / "_system" / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{client_slug(ws)}-runs.jsonl"


def skill_version(step):
    """sha1 of the skill's SKILL.md (first 8), 'unknown' when the skill is not found. Tells you which version caused a problem."""
    name = step.split("/")[0]
    cands = [d / name / "SKILL.md" for d in SKILL_DIRS]
    if SKILLS_SRC.is_dir():
        cands += list(SKILLS_SRC.glob(f"*/{name}/SKILL.md"))
    for c in cands:
        if c.is_file():
            return "sha1:" + hashlib.sha1(c.read_bytes()).hexdigest()[:8]
    return "unknown"


def scrub(text):
    return SECRET.sub("[hidden]", text or "")


def file_entry(ws, rel):
    p = (ws / rel).resolve()
    try:
        r = p.relative_to(ws)
    except ValueError:
        sys.exit(f"refused: {rel} is outside the client folder")
    sha = hashlib.sha1(p.read_bytes()).hexdigest()[:12] if p.is_file() else None
    return {"path": r.as_posix(), "sha1": sha}


def read_lines(ws):
    p = log_path(ws)
    if not p.exists():
        return []
    out = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(ln))
        except ValueError:
            pass  # a torn last line must not stop the doctor
    return out


def append(ws, rec):
    rec = {"ts": datetime.now().astimezone().isoformat(timespec="seconds"), "client": client_slug(ws), **rec}
    with open(log_path(ws), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def new_run():
    return time.strftime("r-%Y%m%d-%H%M%S")


def open_steps(lines):
    """Steps with a start and no later end in the same run."""
    open_ = {}
    for r in lines:
        k = (r.get("run"), r.get("step"))
        if r.get("event") == "start":
            open_[k] = r
        elif r.get("event") == "end":
            open_.pop(k, None)
    return list(open_.values())


def cmd_start(a):
    ws = ws_path(a.ws)
    run = a.run or new_run()
    append(ws, {"run": run, "step": a.step, "skill_version": skill_version(a.step), "event": "start"})
    print(run)


def cmd_end(a):
    ws = ws_path(a.ws)
    if a.status != "OK" and not a.reason:
        sys.exit("a STOPPED or FAILED line needs --reason in plain words")
    append(ws, {"run": a.run, "step": a.step, "skill_version": skill_version(a.step), "event": "end", "status": a.status,
                "reason": scrub(a.reason), "files": [file_entry(ws, f) for f in a.file],
                "provider": a.provider, "model": a.model, "fallback_used": a.fallback, "cost_usd": a.cost})


def cmd_close(a):
    ws = ws_path(a.ws)
    n = 0
    for r in open_steps(read_lines(ws)):
        if a.run and r.get("run") != a.run:
            continue
        append(ws, {"run": r["run"], "step": r["step"], "skill_version": r.get("skill_version"), "event": "end",
                    "status": "ENDED_NO_RESULT", "reason": "The session ended before this step wrote a result.", "files": []})
        n += 1
    print(f"closed {n} open step(s)")


def cmd_hook(a):
    try:
        h = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return  # a hook must never break the session
    skill = (h.get("tool_input") or {}).get("skill") if h.get("tool_name") == "Skill" else None
    if not skill:
        return
    ws = Path(a.ws).resolve()
    if not (ws / "_system").is_dir():  # the chat sits in another folder: find the client from the files being used
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import pass_slip
            found = pass_slip.find_clients(h) if pass_slip.steps(skill.split(":")[-1]) else []  # only skills of the workflow
        except (Exception, SystemExit):
            return
        ws = found[0] if found else None
    if ws:
        append(ws, {"run": "s-" + str(h.get("session_id", "?"))[:8], "step": skill, "skill_version": skill_version(skill), "event": "start"})


def cmd_tail(a):
    for r in read_lines(ws_path(a.ws))[-a.n:]:
        print(json.dumps(r, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start"); s.add_argument("ws"); s.add_argument("step"); s.add_argument("--run"); s.set_defaults(f=cmd_start)
    e = sub.add_parser("end"); e.add_argument("ws"); e.add_argument("step"); e.add_argument("--run", required=True)
    e.add_argument("--status", required=True, choices=["OK", "STOPPED", "FAILED"]); e.add_argument("--reason", default="")
    e.add_argument("--file", action="append", default=[]); e.add_argument("--provider"); e.add_argument("--model")
    e.add_argument("--fallback", action="store_true"); e.add_argument("--cost", type=float, default=0.0); e.set_defaults(f=cmd_end)
    c = sub.add_parser("close"); c.add_argument("ws"); c.add_argument("--run"); c.set_defaults(f=cmd_close)
    h = sub.add_parser("hook"); h.add_argument("ws"); h.set_defaults(f=cmd_hook)
    t = sub.add_parser("tail"); t.add_argument("ws"); t.add_argument("n", nargs="?", type=int, default=10); t.set_defaults(f=cmd_tail)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
