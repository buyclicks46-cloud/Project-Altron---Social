"""H6 all-clients view: one row per client from each client's _system/health.json, with the silence alarm and the monthly alarm test.

Usage: rollup.py [<workspace> ...] [--list FILE] [--refresh] [--test-alarm] [--out FILE] [--quiet]
  Clients come from the arguments, else from --list, else from <home>/.claude/harness-clients.txt (one client folder per line, # = comment).
  --refresh     run the doctor on every client first (writes that client's health.json and 04-delivery/HEALTH.md)
  --test-alarm  run the alarm test now (it also runs by itself when the last one is over 30 days old)
  --out FILE    where the report goes (default: next to the list file, harness-clients-report.md)
Silence: a client with no health.json, or one checked more than 7 days ago, shows amber "silent": its computer may be off or Claude is not running there.
Exit code 0 = no red, 2 = at least one red client or a failed alarm test.
"""
import json
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import doctor  # noqa: E402
import ledger  # noqa: E402
import spotcheck  # noqa: E402

SILENT_DAYS = 7
ALARM_DAYS = 30
DEFAULT_LIST = Path.home() / ".claude" / "harness-clients.txt"


def read_list(p):
    try:
        return [Path(x.strip()) for x in p.read_text(encoding="utf-8-sig").splitlines() if x.strip() and not x.lstrip().startswith("#")]
    except OSError:
        return []


def month_calls(ws):
    """Paid calls this month by kind, and today's, from the gateway's per-day counters."""
    mo, today = {}, doctor.jload(ws / "_system" / "cache" / f"calls-{date.today():%Y%m%d}.json") or {}
    for f in (ws / "_system" / "cache").glob(f"calls-{date.today():%Y%m}*.json"):
        for k, v in (doctor.jload(f) or {}).items():
            mo[k] = mo.get(k, 0) + v
    caps = ((doctor.jload(ws / "_system" / "routine.json") or {}).get("caps") or {}).get("max_jobs") or {}
    return mo, today, caps


def row(ws):
    h = doctor.jload(ws / "_system" / "health.json")
    r = {"client": ws.name, "path": str(ws), "overall": "silent", "reds": 0, "ambers": 0, "report": None, "age_days": None, "first_red": None}
    if not h:
        r["note"] = "No health report yet. The doctor has never run here."
        return r
    r["reds"] = sum(i["level"] == "red" for i in h["items"])
    r["ambers"] = sum(i["level"] == "amber" for i in h["items"])
    r["report"] = h["checked"][:10]
    r["age_days"] = (datetime.now().astimezone() - datetime.fromisoformat(h["checked"])).days
    red = next((i for i in h["items"] if i["level"] == "red"), None)
    r["first_red"] = f"{red['area']}: {red['message']} Fix: {red['fix']}" if red else None
    r["overall"] = "silent" if r["age_days"] > SILENT_DAYS else h["overall"]
    if r["overall"] == "silent":
        r["note"] = f"Last report {r['age_days']} days ago. The client's computer may be off, or Claude is not running there."
        if h["overall"] == "red":
            r["overall"] = "red"  # never let silence hide a red that was already known
    mo, today, caps = month_calls(ws)
    r["paid_calls_month"] = sum(mo.values())
    r["today_vs_cap"] = {k: f"{today.get(k, 0)}/{c}" for k, c in caps.items()}
    r["spot_due"] = spotcheck.is_due(spotcheck.gg.ROOT, ledger.client_slug(ws))
    return r


def alarm_state(path, force):
    st = doctor.jload(path) or {}
    try:
        age = (date.today() - date.fromisoformat(st.get("date", ""))).days
    except ValueError:
        age = None
    if force or age is None or age > ALARM_DAYS:
        ok = doctor.plant_test(Path("_no_client_"))  # the test only needs a throw-away copy, no real client files
        st = {"date": date.today().isoformat(), "passed": ok}
        path.write_text(json.dumps(st), encoding="utf-8")
        age = 0
    return st, age


def to_markdown(rows, st, age):
    lvl = {"red": 0, "silent": 1, "amber": 2, "green": 3}
    out = ["# All clients: health", "", f"Checked {datetime.now():%Y-%m-%d %H:%M}. Red needs you now; silent = no report for over {SILENT_DAYS} days.", "",
           "| Client | Status | Last report | Reds | Ambers | Paid calls this month | Today vs cap |", "|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: lvl[r["overall"]]):
        out.append(f"| {r['client']} | {r['overall'].upper()} | {r['report'] or 'never'} | {r['reds']} | {r['ambers']} | {r.get('paid_calls_month', '-')} | "
                   f"{', '.join(f'{k} {v}' for k, v in r.get('today_vs_cap', {}).items()) or '-'} |")
    out.append("")
    for r in rows:
        for t in (r.get("first_red"), r.get("note")):
            if t:
                out.append(f"- **{r['client']}**: {t}")
    ok = st.get("passed")
    out += ["", f"**Alarm test:** {'passed' if ok else 'FAILED'} on {st.get('date')} ({age} day(s) ago). "
            + ("" if ok else "A planted failure did not turn red, so the alarms cannot be trusted. Fix doctor.py before anything else.")]
    due = [r["client"] for r in rows if r.get("spot_due")]
    out += ["", "**Judge spot check:** " + (f"DUE for {', '.join(due)}. Run `spotcheck.py pick <client folder>` and send each block to the judge." if due else "every client was checked in the last 30 days.")]
    return "\n".join(out)


def main():
    argv = sys.argv[1:]
    if not argv and not DEFAULT_LIST.exists():
        sys.exit(__doc__)
    opt = lambda f: argv[argv.index(f) + 1] if f in argv else None
    skip = {i + 1 for i, x in enumerate(argv) if x in ("--list", "--out")}
    pos = [Path(x) for i, x in enumerate(argv) if not x.startswith("--") and i not in skip]
    lst = Path(opt("--list")) if opt("--list") else DEFAULT_LIST
    clients = pos or read_list(lst)
    if not clients:
        sys.exit(f"No clients. Give folders, or put one folder per line in {lst}.")
    if "--refresh" in argv:
        for c in clients:
            doctor.write_outputs(c, doctor.diagnose(c))
    out = Path(opt("--out")) if opt("--out") else lst.with_name("harness-clients-report.md")
    st, age = alarm_state(lst.with_name("harness-alarm-test.json"), "--test-alarm" in argv)
    rows = [row(c) for c in clients]
    md = to_markdown(rows, st, age)
    out.write_text(md, encoding="utf-8")
    if "--quiet" not in argv:
        print(md)
    sys.exit(2 if any(r["overall"] == "red" for r in rows) or not st.get("passed") else 0)


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for name, checked in (("fresh", datetime.now().astimezone()), ("old", datetime.now().astimezone().replace(year=2020)), ("none", None)):
            (t / name / "_system").mkdir(parents=True)
            if checked:
                (t / name / "_system" / "health.json").write_text(json.dumps({"checked": checked.isoformat(timespec="seconds"), "overall": "green", "items": []}), encoding="utf-8")
        got = {n: row(t / n)["overall"] for n in ("fresh", "old", "none")}
        assert got == {"fresh": "green", "old": "silent", "none": "silent"}, got
        (t / "old" / "_system" / "health.json").write_text(json.dumps({"checked": "2020-01-01T00:00:00+00:00", "overall": "red", "items": [{"level": "red", "area": "x", "message": "m", "fix": "f"}]}), encoding="utf-8")
        assert row(t / "old")["overall"] == "red", "silence must not hide a known red"
        sf = t / "alarm.json"
        assert alarm_state(sf, True)[0]["passed"] is True
        sf.write_text(json.dumps({"date": "2020-01-01", "passed": False}), encoding="utf-8")
        assert alarm_state(sf, False)[0]["passed"] is True, "an old alarm test must re-run"
    print("rollup selftest OK")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["selftest"] else main()
