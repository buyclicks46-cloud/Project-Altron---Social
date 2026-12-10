"""H6 doctor: reads one client folder and its black box, gives each area green / amber / red with the fix in plain words.

Usage: doctor.py <workspace> [--quiet] [--no-write] [--plant-test]
Reads only. Writes two files inside the client folder: _system/health.json and 04-delivery/HEALTH.md.
Exit code 0 = green or amber, 2 = at least one red (so a hook or a schedule can react).
--plant-test: run on a throw-away copy with one planted failure and check that it turns red (the alarm test).
"""
import hashlib
import json
import re
import shutil
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402

STALE_DAYS = 7
ORDER = {"green": 0, "amber": 1, "red": 2}
WIN_PATH = re.compile(r"[A-Za-z]:\\[^|\"'\n]*?\.[A-Za-z0-9]{2,4}\b")  # paths here contain spaces, so stop at the file extension


class Report:
    def __init__(self):
        self.items = []

    def add(self, level, area, message, fix=""):
        self.items.append({"level": level, "area": area, "message": message, "fix": fix})


def jload(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def check_keys(ws, rep):
    c = jload(ws / "_system" / "connections.json")
    if c is None:
        rep.add("amber", "Keys", "No key check on file.", "Run /brand-connect to check the keys.")
        return
    bad = [k for k, v in (c.get("providers") or {}).items() if v != "ok"]
    for k in bad:
        rep.add("red", "Keys", f"{k} was not accepted ({c['providers'][k]}).", f"Fix {k} in the client's _system/.env, then run /brand-connect.")
    if c.get("ready") is False and not bad:
        rep.add("red", "Keys", "The last key check said the client is not ready.", "Run /brand-connect and follow what it lists.")
    try:
        age = (date.today() - date.fromisoformat(c.get("checked", ""))).days
    except ValueError:
        age = None
    if age is None:
        rep.add("amber", "Keys", "The key check has no date.", "Run /brand-connect.")
    elif age > STALE_DAYS:
        rep.add("amber", "Keys", f"Keys were last checked {age} days ago.", "Run /brand-connect (free).")
    if not bad and c.get("ready") is not False and age is not None and age <= STALE_DAYS:
        rep.add("green", "Keys", f"All {len(c.get('providers') or {})} keys were accepted {age} day(s) ago.")


def walk_fallbacks(node, path=""):
    if isinstance(node, dict):
        if "fallbacks" in node and not node["fallbacks"]:
            yield path
        for k, v in node.items():
            yield from walk_fallbacks(v, f"{path}.{k}" if path else k)


def check_providers(ws, rep):
    p = jload(ws / "_system" / "providers.json")
    if p is None:
        rep.add("amber", "Providers", "No providers.json.", "Run /brand-connect.")
        return
    none = list(walk_fallbacks(p))
    for n in none:
        rep.add("amber", "Providers", f"No backup model listed for {n}.", "If the model is busy this step stops. Add a backup you approve, or accept the stop.")
    if not none:
        rep.add("green", "Providers", "Every step that can have a backup model lists one.")


def latest_ends(lines):
    last = {}
    for r in lines:
        if r.get("event") == "end":
            last.setdefault(r["step"], []).append(r)
    return last


def check_blackbox(ws, rep):
    lines = ledger.read_lines(ws)
    if not lines:
        rep.add("amber", "Black box", "Nothing is being recorded yet for this client.",
                "Install the recording hook (see /harness), or log steps with ledger.py.")
        return
    ends = latest_ends(lines)
    bad = 0
    for step, es in ends.items():
        e = es[-1]
        if e["status"] in ("STOPPED", "FAILED"):
            rep.add("red", step, f"{e['status'].title()}: {e.get('reason') or 'no reason given'}", "Fix the cause, then re-run this step.")
            bad += 1
        elif e["status"] == "ENDED_NO_RESULT":
            rep.add("amber", step, "The session ended before this step wrote a result.", "Re-run the step.")
            bad += 1
        if e.get("fallback_used"):
            rep.add("amber", step, f"The backup model was used ({e.get('provider')}/{e.get('model')}).", "Check the result looks right; no action if it does.")
        if len(es) > 1 and es[-1].get("skill_version") != es[-2].get("skill_version"):
            rep.add("amber", step, "First run on a new version of this skill.", "Spot check this output with the judge.")
        good = [x for x in es if x["status"] == "OK"]
        if good:
            changed = [f["path"] for f in good[-1].get("files", []) if f.get("sha1") and _sha(ws / f["path"]) != f["sha1"]]
            if changed:
                rep.add("amber", step, f"Changed since the last good run: {', '.join(changed[:3])}.", "Re-run the step, or confirm the change was on purpose.")
    now = datetime.now().astimezone()
    for r in ledger.open_steps(lines):
        if now - datetime.fromisoformat(r["ts"]) > timedelta(hours=1):
            rep.add("amber", r["step"], "Started and never reported a result.", "Run: ledger.py close, then re-run the step.")
    age = (now - datetime.fromisoformat(lines[-1]["ts"])).days
    if age > STALE_DAYS:
        rep.add("amber", "Silence", f"Nothing recorded for {age} days.", "The client's computer may be off, or Claude is not running there.")
    if not bad and age <= STALE_DAYS:
        rep.add("green", "Black box", f"{len(lines)} lines recorded, last one {age} day(s) ago, no failed step.")


def _sha(p):
    return hashlib.sha1(p.read_bytes()).hexdigest()[:12] if p.is_file() else None


def check_outside_paths(ws, rep):
    home, outside = str(ws).lower(), {}
    for f in (ws / "_system" / "logs").glob("*"):
        if f.suffix not in (".md", ".jsonl", ".txt", ".log") or f.name.endswith("-runs.jsonl"):
            continue
        for m in WIN_PATH.findall(f.read_text(encoding="utf-8-sig", errors="ignore")):
            if not m.lower().startswith(home):
                outside.setdefault(f.name, set()).add(m)
    for name, paths in sorted(outside.items()):
        eg = Path(sorted(paths)[0].replace("\\", "/")).name  # file name only: HEALTH.md is copied to Drive and the dashboard
        rep.add("amber", "Logs", f"{name} points at {len(paths)} file(s) outside the client folder, e.g. {eg}.",
                "A later check cannot find those files. Copy them into the client folder next time.")
    if not outside:
        rep.add("green", "Logs", "Every file named in the logs is inside the client folder.")


def check_stuck_jobs(ws, rep):
    stuck = []
    for st in (ws / "_system" / "render").glob("*/state.json"):
        s = jload(st) or {}
        for k in s:
            if k.startswith("id:") and f"url:{k[3:]}" not in s:
                stuck.append(f"{st.parent.name}/{k[3:]}")
    if stuck:
        rep.add("red", "Paid jobs", f"{len(stuck)} job(s) were started and never finished, e.g. {stuck[0]}.",
                "Re-run the render: it keeps waiting for the same job and does not pay twice.")
    else:
        rep.add("green", "Paid jobs", "No paid job is waiting or stuck.")


def check_caps_and_pause(ws, rep):
    """Red when today's paid calls reached a cap (design H6); amber when the pause switch is on."""
    h = jload(ws / "_system" / "harness.json")
    if isinstance(h, dict) and h.get("paused") is True:
        rep.add("amber", "Pause switch", f"This client is paused ({h.get('reason') or 'no reason written'}). Nothing spends or publishes.",
                'Set "paused": false in _system/harness.json to resume.')
    caps = ((jload(ws / "_system" / "routine.json") or {}).get("caps") or {}).get("max_jobs") or {}
    used = jload(ws / "_system" / "cache" / f"calls-{date.today():%Y%m%d}.json") or {}
    full = [k for k, cap in caps.items() if isinstance(cap, int) and used.get(k, 0) >= cap > 0]
    for k in full:
        rep.add("red", "Money cap", f"Today's paid '{k}' calls reached the cap ({used.get(k, 0)} of {caps[k]}). Paid steps of that kind are refused.",
                "Only you raise a cap: edit caps.max_jobs in _system/routine.json, or wait until tomorrow.")


def last_activity(ws):
    t = [f.stat().st_mtime for f in (ws / "_system" / "logs").glob("*") if f.is_file()]
    return datetime.fromtimestamp(max(t)).date().isoformat() if t else None


def diagnose(ws):
    rep = Report()
    for chk in (check_keys, check_providers, check_blackbox, check_outside_paths, check_stuck_jobs, check_caps_and_pause):
        chk(ws, rep)
    overall = max((i["level"] for i in rep.items), key=ORDER.get, default="green")
    return {"checked": datetime.now().astimezone().isoformat(timespec="seconds"), "client": ledger.client_slug(ws),
            "overall": overall, "last_activity": last_activity(ws), "items": sorted(rep.items, key=lambda i: -ORDER[i["level"]])}


def to_markdown(h):
    icon = {"red": "RED", "amber": "AMBER", "green": "GREEN"}
    out = [f"# Health: {h['client']}", "", f"**Overall: {icon[h['overall']]}**. Checked {h['checked'][:16].replace('T', ' ')}. Last activity in the logs: {h['last_activity'] or 'none'}.", ""]
    for lvl, title in (("red", "Needs you now"), ("amber", "Worth a look"), ("green", "Fine")):
        rows = [i for i in h["items"] if i["level"] == lvl]
        if rows:
            out += [f"## {title}", ""]
            out += [f"- **{i['area']}**: {i['message']}" + (f" Fix: {i['fix']}" if i["fix"] else "") for i in rows] + [""]
    return "\n".join(out)


def write_outputs(ws, h):
    (ws / "_system" / "health.json").write_text(json.dumps(h, indent=1, ensure_ascii=False), encoding="utf-8")
    (ws / "04-delivery").mkdir(exist_ok=True)
    (ws / "04-delivery" / "HEALTH.md").write_text(to_markdown(h), encoding="utf-8")


def plant_test(ws):
    """Alarm test: copy the client's small system files to a temp folder, plant one failed step, require RED."""
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t) / "alarmtest"
        (tmp / "_system" / "logs").mkdir(parents=True)
        (tmp / "01-brand").mkdir()
        for n in ("connections.json", "providers.json"):
            if (ws / "_system" / n).exists():
                shutil.copy(ws / "_system" / n, tmp / "_system" / n)
        run = ledger.new_run()
        ledger.append(tmp, {"run": run, "step": "planted-test", "event": "start"})
        ledger.append(tmp, {"run": run, "step": "planted-test", "event": "end", "status": "FAILED", "reason": "planted failure", "files": []})
        h = diagnose(tmp)
        ok = h["overall"] == "red" and any(i["area"] == "planted-test" and i["level"] == "red" for i in h["items"])
        print("ALARM TEST:", "PASS (planted failure turned red)" if ok else "FAIL (planted failure did NOT turn red)")
        return ok


def hook(path):
    """Stop-hook mode: refresh health.json and HEALTH.md when the session sits in a client folder. Silent, and always exit 0,
    because a hook that exits 2 would stop Claude from finishing its turn."""
    try:
        ws = Path(path).resolve()
        if (ws / "_system").is_dir():
            write_outputs(ws, diagnose(ws))
    except Exception:
        pass
    sys.exit(0)


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--hook":
        hook(sys.argv[2])
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if not a:
        sys.exit(__doc__)
    ws = ledger.ws_path(a[0])
    if "--plant-test" in sys.argv:
        sys.exit(0 if plant_test(ws) else 1)
    h = diagnose(ws)
    if "--no-write" not in sys.argv:
        write_outputs(ws, h)
    if "--quiet" not in sys.argv:
        print(to_markdown(h))
    sys.exit(2 if h["overall"] == "red" else 0)


if __name__ == "__main__":
    main()
