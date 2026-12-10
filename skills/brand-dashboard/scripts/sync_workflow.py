"""Read-only sync: a client workspace -> data.json for the brand-dashboard.

Works on both layouts: the six-folder layout (00-client-files .. _system, see the conductor's client-layout.json) and a flat
client folder (files at the root, {slug}_brain/, outputs/). Totals and counts only. Never saves customer names, phone numbers,
emails, review text or file paths. A source that is missing or cannot give a trustworthy number is saved as null with the
reason, and the page shows "no data". Nothing here publishes, renders or spends.

    python sync_workflow.py --workspace <client folder> [--slug S] [--out data.json] [--sample]
"""
import argparse
import csv
import glob
import json
import os
import re
import sys
from datetime import datetime

FORMATS = ("reel", "carousel", "poster", "story")
FOUNDATION = ["brand-dna", "icp", "brand-messaging", "visual-identity", "brand-guidelines", "channel-audit", "content-strategy", "facts-confirmed"]
LABEL = {"brand-dna": "Brand DNA", "icp": "Customer profile", "brand-messaging": "Messaging", "visual-identity": "Visual identity",
         "brand-guidelines": "Brand guidelines", "channel-audit": "Channel audit", "content-strategy": "Content strategy", "facts-confirmed": "Confirmed facts"}


def slug_of(ws):
    return re.sub(r"[^a-z0-9]+", "-", os.path.basename(os.path.abspath(ws)).lower()).strip("-")


class Source:
    def __init__(self, ws, slug=None):
        self.ws = os.path.abspath(ws)
        self.slug = slug or slug_of(ws)
        self.six = os.path.isdir(os.path.join(self.ws, "01-brand"))
        self.data = {"synced_at": datetime.now().replace(microsecond=0).isoformat(), "mode": "real", "layout": "six-folder" if self.six else "flat", "groups": {}}

    def P(self, *a):
        return os.path.join(self.ws, *a)

    def put(self, group, key, value, period, source, note=None):
        self.data["groups"].setdefault(group, {})[key] = {"value": value, "period": period, "source": source, **({"note": note} if note else {})}

    def find(self, patterns, dirs=None, deep=False):
        """First file matching any glob pattern, searching the layout's folders then the workspace root and {slug}_brain."""
        dirs = dirs or (["01-brand", "02-content-plan", "03-creatives", "04-delivery", "_system", "_system/logs", "00-client-files", ""] if self.six else ["", "%s_brain" % self.slug, "exports", "outputs", "style-references"])
        for d in dirs:
            for pat in patterns:
                hits = sorted(glob.glob(os.path.join(self.ws, d, pat)))
                if hits:
                    return hits[0]
        if deep:
            for pat in patterns:
                hits = sorted(glob.glob(os.path.join(self.ws, "**", pat), recursive=True))
                if hits:
                    return hits[0]
        return None


def jload(path):
    try:
        with open(path, encoding="utf8") as f:
            return json.load(f)
    except (OSError, ValueError, TypeError):
        return None


def mdate(path):
    return datetime.fromtimestamp(os.path.getmtime(path)).date().isoformat()


def creative_files(S):
    """Every finished-or-working creative file, whatever the layout. Prompts (.md) are kept for the stage check."""
    roots = [S.P("03-creatives", k) for k in FORMATS] if S.six else [S.P("outputs")]
    out = []
    for r in roots:
        if os.path.isdir(r):
            for dp, dn, fn in os.walk(r):
                dn[:] = [d for d in dn if not d.startswith(("_", "REVIEW", "prompts", "render"))] if dp == r and not S.six else dn
                if dp.count(os.sep) - r.count(os.sep) > 2:
                    continue
                out += [os.path.join(dp, f) for f in fn]
    return out


def collect(ws, slug=None):
    S = Source(ws, slug)

    # foundation: which brand files exist
    have = {k: bool(S.find(["%s-%s.*" % (S.slug, k), "*%s*.md" % k, "*%s*.html" % k])) for k in FOUNDATION}
    files = [S.find(["%s-%s.*" % (S.slug, k), "*%s*.md" % k]) for k in FOUNDATION]
    dates = [mdate(f) for f in files if f]
    S.put("foundation", "files_present", sum(have.values()), "all time", "client folder")
    S.put("foundation", "files_expected", len(FOUNDATION), "all time", "client folder")
    S.put("foundation", "missing", [LABEL[k] for k, v in have.items() if not v], "all time", "client folder")
    S.put("foundation", "last_updated", max(dates) if dates else None, "all time", "client folder")

    # monthly plan
    cal = jload(S.find(["%s-content-calendar.json" % S.slug, "*content-calendar*.json"]) or "")
    if cal:
        posts = cal.get("posts", [])
        # drop a trailing "(10-31 Oct)" day range: it reads as a phone number to the privacy scan
        S.put("plan", "month", re.sub(r"\s*\([^)]*\)\s*$", "", cal.get("month") or "") or None, "this month", "content calendar")
        S.put("plan", "generated", cal.get("generated"), "this month", "content calendar")
        S.put("plan", "planned_total", len(posts), "this month", "content calendar")
        S.put("plan", "planned_by_format", {p.get("type"): p.get("scheduled_date") for p in posts}, "this month", "content calendar")
    else:
        S.put("plan", "planned_total", None, "this month", "content calendar", "no content calendar file found")

    # production: the stage each format has reached, from the file names
    cf = creative_files(S)
    names = [os.path.basename(f) for f in cf]
    pack = None
    for pat in ("**/REVIEW*/STATUS.json",):
        hits = sorted(glob.glob(S.P(pat), recursive=True))
        if hits:
            pack = hits[-1]
    pack_dir = os.path.dirname(pack) if pack else None
    pack_files = os.listdir(pack_dir) if pack_dir else []
    stages = {}
    for fmt in FORMATS:
        mine = [n for n in names if re.match(r"%s[_-]" % fmt, n) and not re.match(r"%s[_-]manual-" % fmt, n)]  # manual-NN files are test pieces, not the plan's posts
        media = [n for n in mine if n.endswith((".mp4", ".png", ".jpg", ".jpeg"))]
        edited = any("_edit" in n for n in media) or (fmt in ("carousel", "poster") and bool(media))
        final = any("_final" in n for n in media) or any(re.match(r"\d+ %s " % fmt.capitalize(), n) for n in pack_files)
        stages[fmt] = {"prompt": any(n.endswith(".md") for n in mine), "render": bool(media), "edit": edited, "final": final}
    S.put("production", "stages_by_format", stages, "this month", "creatives folder")
    mt = [os.path.getmtime(f) for f in cf]
    S.put("production", "newest_output", datetime.fromtimestamp(max(mt)).date().isoformat() if mt else None, "all time", "creatives folder")

    # approvals and caps
    routine = jload(S.find(["routine.json"]) or "") or {}
    status = jload(pack) if pack else None
    items = {m.group(1) for n in pack_files if (m := re.match(r"(\d+) (Reel|Carousel|Poster|Story)", n))}
    waiting = len(items) if status and status.get("state") == "awaiting_review" else (0 if status else None)
    ap = routine.get("approvals") or {}
    S.put("approvals", "waiting_for_owner", waiting, "this month", "review pack", None if status else "no review pack yet")
    S.put("approvals", "pack_state", status.get("state") if status else None, "this month", "review pack")
    S.put("approvals", "modes", {k: ap.get(k) for k in ("render", "publish", "brand_changes") if ap.get(k)} or None, "standing", "routine.json")
    S.put("approvals", "blocked", bool(status and (status.get("facts_blocking") or status.get("qa_blocking"))) if status else None, "this month", "review pack")
    caps = (routine.get("caps") or {})
    S.put("caps", "max_jobs", caps.get("max_jobs"), "this month", "routine.json")
    S.put("caps", "jobs_used", (status or {}).get("jobs"), "this month", "review pack", None if (status or {}).get("jobs") else "no run report yet")
    S.put("caps", "voice_lines", (status or {}).get("voice_lines"), "this month", "review pack")
    S.put("caps", "max_runtime_minutes", caps.get("max_runtime_minutes"), "this month", "routine.json")

    # run log: counts and the latest state only (no free text)
    log = S.find(["%s-routine-log.jsonl" % S.slug, "*routine-log*.jsonl"], deep=False)
    last, n = None, 0
    if log:
        with open(log, encoding="utf8") as f:
            for line in f:
                if line.strip():
                    try:
                        last = json.loads(line); n += 1
                    except ValueError:
                        pass
    S.put("runs", "log_events", n if log else None, "all time", "routine log")
    S.put("runs", "last_run_at", last.get("t") if last else None, "all time", "routine log")
    S.put("runs", "last_state", last.get("state") if last else None, "all time", "routine log")

    # reviews: a count only; a rating or date only when the sheet has such a column
    rv = S.find(["*review*.xlsx"], dirs=(["00-client-files", ""] if S.six else [""]), deep=S.six)
    if rv:
        try:
            import openpyxl
            ws = openpyxl.load_workbook(rv, read_only=True, data_only=True).worksheets[0]
            rows = list(ws.iter_rows(values_only=True))
            head = [str(h).strip().lower() if h else "" for h in rows[0]]
            body = [r for r in rows[1:] if any(c is not None for c in r)]
            S.put("reviews", "count", len(body), "all time", "reviews sheet")
            ri = next((i for i, h in enumerate(head) if h in ("rating", "stars", "star rating")), None)
            vals = [float(r[ri]) for r in body if ri is not None and isinstance(r[ri], (int, float))]
            S.put("reviews", "average_rating", round(sum(vals) / len(vals), 2) if vals else None, "all time", "reviews sheet", None if vals else "sheet has columns %s, no rating column" % head)
            di = next((i for i, h in enumerate(head) if "date" in h or h == "time"), None)
            dv = [r[di] for r in body if di is not None and hasattr(r[di], "date")]
            S.put("reviews", "newest", max(dv).date().isoformat() if dv else None, "all time", "reviews sheet", None if dv else "sheet has no date column")
        except Exception as e:
            S.put("reviews", "count", None, "all time", "reviews sheet", "could not read: %s" % type(e).__name__)
    else:
        S.put("reviews", "count", None, "all time", "reviews sheet", "no reviews export in the client folder")

    # finance: only a clean ledger (csv: date,type,amount) is trusted; free-form sheets stay null
    fin = S.find(["*finance*.csv", "*ledger*.csv"])
    if fin:
        try:
            with open(fin, encoding="utf8") as f:
                rows = list(csv.DictReader(f))
            month = datetime.now().strftime("%Y-%m")
            tot = {}
            for r in rows:
                if str(r.get("date", "")).startswith(month):
                    tot[r.get("type", "other")] = tot.get(r.get("type", "other"), 0) + float(str(r.get("amount", 0)).replace(",", "") or 0)
            S.put("finance", "month_totals", tot or None, "this month", "finance ledger", None if tot else "no rows for this month")
        except Exception as e:
            S.put("finance", "month_totals", None, "this month", "finance ledger", "could not read: %s" % type(e).__name__)
    else:
        S.put("finance", "month_totals", None, "this month", "finance sheet", "no clean ledger (csv with date,type,amount); a free-form sheet cannot give a trustworthy total")
    # health: the harness doctor's result (red/amber/green + the fix). Paths are blanked, text is capped, greens are counted not listed.
    hl = jload(S.P("_system", "health.json")) if S.six else None
    if hl and hl.get("overall"):
        clean = lambda s: re.sub(r"[A-Za-z]:\\[^|\"'\n]*?\.[A-Za-z0-9]{2,4}\b|[\w./-]*(?:_system|01-brand|04-delivery)[\w./-]*", "a file", str(s))[:200]
        its = hl.get("items") or []
        S.put("health", "overall", hl["overall"], "now", "harness doctor")
        S.put("health", "checked", (hl.get("checked") or "")[:10] or None, "now", "harness doctor")
        S.put("health", "green_count", sum(i.get("level") == "green" for i in its), "now", "harness doctor")
        S.put("health", "problems", [{"level": i["level"], "area": clean(i.get("area")), "message": clean(i.get("message")), "fix": clean(i.get("fix"))}
                                     for i in its if i.get("level") in ("red", "amber")][:12], "now", "harness doctor")
    else:
        S.put("health", "overall", None, "now", "harness doctor", "the harness doctor has not run for this client (run /harness)")
    S.put("results", "instagram", None, "this month", "instagram export", "no Instagram insights export connected")
    return S.data


def sample():
    """A labelled sample so the look can be previewed for a client with no files yet. Never mixed with real numbers."""
    g = {}
    def put(grp, k, v, p="this month"): g.setdefault(grp, {})[k] = {"value": v, "period": p, "source": "sample"}
    put("foundation", "files_present", 6, "all time"); put("foundation", "files_expected", 8, "all time"); put("foundation", "missing", ["Messaging", "Content strategy"], "all time"); put("foundation", "last_updated", datetime.now().date().isoformat(), "all time")
    put("plan", "month", datetime.now().strftime("%B %Y")); put("plan", "generated", datetime.now().date().isoformat()); put("plan", "planned_total", 4)
    put("plan", "planned_by_format", {"reel": "03-Nov", "carousel": "10-Nov", "poster": "17-Nov", "story": "24-Nov"})
    put("production", "stages_by_format", {"reel": {"prompt": True, "render": True, "edit": True, "final": False}, "carousel": {"prompt": True, "render": True, "edit": False, "final": False}, "poster": {"prompt": True, "render": False, "edit": False, "final": False}, "story": {"prompt": False, "render": False, "edit": False, "final": False}})
    put("approvals", "waiting_for_owner", 2); put("approvals", "pack_state", "awaiting_review"); put("approvals", "modes", {"render": "ask", "publish": "manual", "brand_changes": "manual"}, "standing"); put("approvals", "blocked", False)
    put("caps", "max_jobs", {"t2i": 14, "i2i": 14, "i2v": 6}); put("caps", "jobs_used", {"t2i": 5, "i2i": 7, "i2v": 2}); put("caps", "voice_lines", 4); put("caps", "max_runtime_minutes", 150)
    put("runs", "log_events", 12, "all time"); put("runs", "last_run_at", datetime.now().replace(microsecond=0).isoformat(), "all time"); put("runs", "last_state", "awaiting_review", "all time")
    put("reviews", "count", None, "all time"); put("reviews", "average_rating", None, "all time"); put("reviews", "newest", None, "all time")
    return {"synced_at": datetime.now().replace(microsecond=0).isoformat(), "mode": "sample", "layout": "sample", "groups": g}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--slug")
    ap.add_argument("--out")
    ap.add_argument("--sample", action="store_true")
    a = ap.parse_args()
    d = sample() if a.sample else collect(a.workspace, a.slug)
    out = a.out or os.path.join(a.workspace, "_system", "dashboard", "data.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf8") as f:
        json.dump(d, f, indent=1, ensure_ascii=False)
    print("%-11s %-22s %-36s %-11s %s" % ("GROUP", "KEY", "VALUE", "PERIOD", "SOURCE / NOTE"))
    for grp, kv in d["groups"].items():
        for k, v in kv.items():
            print("%-11s %-22s %-36s %-11s %s" % (grp, k, json.dumps(v["value"], ensure_ascii=False)[:36], v["period"], v["source"] + (("  [" + v["note"][:70] + "]") if v.get("note") else "")))
    sys.exit(0)
