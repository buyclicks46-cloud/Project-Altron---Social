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
from datetime import datetime, timedelta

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
        # one line per post for the calendar card; title cut to the privacy scan's 60-char limit
        S.put("plan", "schedule", sorted(({"date": p.get("scheduled_date"), "type": p.get("type"), "title": (p.get("title") or p.get("id") or "")[:60]} for p in posts if p.get("scheduled_date")), key=lambda x: x["date"]), "this month", "content calendar")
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
    work(S)
    results(S)
    factory(S)
    return S.data


# ------------------------------------------------------------------ live work: AI jobs, posts step by step, the approval queue
STAGE_OF = [("Research", ("scrape",)), ("Pictures", ("t2i", "i2i", "i2v")), ("Voice", ("tts",)), ("Listen", ("stt",))]


def stage_of(ev):
    k, step = ev.get("kind") or "", (ev.get("step") or "").lower()
    if "publish" in step:
        return "Posting"
    for name, kinds in STAGE_OF:
        if k in kinds:
            return name
    return "Writing" if any(w in step for w in ("hook", "writer", "script", "caption", "plan")) else "Other"


def when(ts):
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        return d if d.tzinfo else d.astimezone()
    except ValueError:
        return None


def work(S):
    now = datetime.now().astimezone()
    # 1. AI jobs per stage, from the gateway's run log (counts and times only)
    log = S.find(["%s-runs.jsonl" % S.slug, "*-runs.jsonl"], dirs=["_system/logs", "logs", ""])
    if log:
        st = {}
        with open(log, encoding="utf8") as f:
            for line in f:
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                t = when(ev.get("ts"))
                if not t:
                    continue
                x = st.setdefault(stage_of(ev), {"today": 0, "week": 0, "failed_week": 0, "last_at": None})
                age = (now - t).total_seconds()
                x["today"] += t.date() == now.date()
                x["week"] += age <= 7 * 86400
                x["failed_week"] += age <= 7 * 86400 and ev.get("status") == "FAILED"
                loc = t.astimezone().replace(microsecond=0, tzinfo=None).isoformat()  # local time, no offset: "+05:30" reads as a phone number to the privacy scan
                if not x["last_at"] or loc > x["last_at"]:
                    x["last_at"] = loc
        order = ["Research", "Writing", "Pictures", "Voice", "Listen", "Posting", "Other"]
        S.put("agents", "stages", [dict(name=k, **st[k]) for k in order if k in st], "live", "AI job log")
    else:
        S.put("agents", "stages", None, "live", "AI job log", "no AI job log yet")

    # 2. every post (calendar + fast lane), step by step, from the files it left behind
    posts = []
    cal = jload(S.find(["%s-content-calendar.json" % S.slug, "*content-calendar*.json"]) or "") or {}
    for p in cal.get("posts", []):
        posts.append({"id": p.get("id"), "type": p.get("type"), "title": (p.get("title") or p.get("id") or "")[:60], "date": p.get("scheduled_date"),
                      "hook": p.get("hook_pattern"), "qa": p.get("qa_gate")})
    for f in sorted(glob.glob(S.P("02-content-plan", "fastlane", "fl-*.json"))):
        if not re.fullmatch(r"fl-\d+\.json", os.path.basename(f)):
            continue
        j = jload(f) or {}
        if re.search(r"test only|superseded", str(j.get("status") or ""), re.I):
            continue
        posts.append({"id": j.get("id") or os.path.basename(f)[:-5], "type": j.get("type") or "reel", "title": (j.get("title") or j.get("hook") or "")[:60], "date": j.get("scheduled_date"),
                      "hook": j.get("hook_pattern"), "qa": j.get("qa_gate")})
    pub = {}
    plog = S.find(["%s-ig-fb-publish-log.md" % S.slug, "*publish-log*.md"], dirs=["04-delivery", "_system/logs", ""])
    if plog:
        cur = None
        for line in open(plog, encoding="utf8"):
            m = re.match(r"## (\S+) · (\d{4}-\d{2}-\d{2})", line)
            if m:
                cur = m.groups()
            elif cur and re.match(r"- status: succeeded", line):
                pub[cur[0]] = cur[1]
    pr = S.find(["%s-post-results.csv" % S.slug, "*post-results*.csv"], dirs=["_system/logs", ""])
    if pr:
        for r in csv.DictReader(open(pr, encoding="utf8")):
            m = re.search(r"posted (\d{4}-\d{2}-\d{2})", r.get("note") or "")
            pub.setdefault(r.get("post_id"), m.group(1) if m else r.get("date"))
    files = [f for f in creative_files(S) if not re.search(r"[\\/]_", os.path.relpath(f, S.P("03-creatives")))]  # _build, _check and _test folders are working files
    out, queue, sched = [], [], []
    S._rows, S._pub = [], pub
    for p in posts:
        pid = p["id"] or ""
        tok = re.compile(r"(^|[_-])%s([_.-]|$)" % re.escape(pid))
        mine = [f for f in files if tok.search(os.path.basename(f)) or ("%s%s%s" % (os.sep, pid, os.sep)) in f]
        names = [os.path.basename(f) for f in mine]
        folder = S.P("03-creatives", p["type"] or "", pid)
        has = lambda sub: os.path.isdir(os.path.join(folder, sub)) and bool(os.listdir(os.path.join(folder, sub)))
        apf = S.P("04-delivery", "fastlane", "%s-approval.md" % pid)
        ok = os.path.isfile(apf) and "APPROVED" in open(apf, encoding="utf8", errors="ignore").read(600)
        media = [n for n in names if n.lower().endswith((".mp4", ".png", ".jpg", ".jpeg"))]
        if p["type"] == "reel":
            steps = [("Script", True), ("Voice", has("voiceover")), ("Sound", has("sfx")), ("Edit", any("_edit" in n for n in names)),
                     ("Final", any("_final." in n for n in names)), ("Cover + caption", any("_cover" in n for n in names) and any("_caption" in n for n in names))]
        else:
            steps = [("Script", True), ("Picture", bool(media))]
        steps += [("Your OK", ok or pid in pub), ("Posted", pid in pub)]
        last = max((i for i, s in enumerate(steps) if s[1]), default=-1)
        # a step with no file before a later finished one was skipped (a music-only reel has no voice), not missed
        st = [{"name": n, "state": "done" if d else ("skipped" if i < last else "todo")} for i, (n, d) in enumerate(steps)]
        mt = max([os.path.getmtime(f) for f in mine] + ([os.path.getmtime(apf)] if os.path.isfile(apf) else []), default=None)
        nxt = next((s["name"] for s in st if s["state"] == "todo"), None)
        row = {"id": pid, "type": p["type"], "title": p["title"], "steps": st, "next": nxt, "hook": p.get("hook"),
               "last_change": datetime.fromtimestamp(mt).replace(microsecond=0).isoformat() if mt else None, "posted": pub.get(pid)}
        out.append(row)
        ready = st[-3]["state"] == "done" if p["type"] == "reel" else bool(media)
        S._rows.append(dict(row, date=p["date"], apf=apf if os.path.isfile(apf) else None, ok=ok, ready=ready, has_files=bool(mine),
                            final=next((f for f in mine if "_final." in os.path.basename(f)), None), qa=p.get("qa")))
        if ready and not ok and pid not in pub:
            queue.append({"id": pid, "type": p["type"], "title": p["title"], "since": row["last_change"]})
        d = pub.get(pid) or p["date"]
        if d:
            sched.append({"date": d[:10], "id": pid, "type": p["type"], "title": p["title"],
                          "status": "Posted" if pid in pub else "Ready to post" if ok else "Waiting for your OK" if ready else "Being made" if mine else "Idea"})
    out.sort(key=lambda r: r["last_change"] or "", reverse=True)
    S.put("work", "posts", out[:10] or None, "live", "creatives, approvals, publish log", None if out else "no posts found")
    S.put("work", "queue", queue, "live", "creatives, approvals, publish log")
    if sched:
        S.put("plan", "schedule", sorted(sched, key=lambda x: x["date"]), "this month", "content calendar, fast lane, publish log")


# ------------------------------------------------------------------ results: the latest Instagram insights pull, each reel against the brand's own usual number
def results(S):
    pulls = sorted(glob.glob(S.P("_system", "logs", "*ig-insights-*.json")) + glob.glob(S.P("*ig-insights-*.json")))
    if not pulls:
        S.put("results", "pulled", None, "latest pull", "Instagram insights", "no Instagram insights pull in _system/logs yet")
        return
    day = lambda f: (re.search(r"(\d{4}-\d{2}-\d{2})", os.path.basename(f)) or [None, mdate(f)])[1]
    d = jload(pulls[-1]) or {}
    pulled = day(pulls[-1])
    acct = d.get("account") or {}
    S.put("results", "pulled", pulled, "latest pull", "Instagram insights")
    fol = int(acct["followers_count"]) if str(acct.get("followers_count", "")).isdigit() else None
    S.put("results", "followers", fol, "at pull", "Instagram insights")
    prev = jload(pulls[-2]) if len(pulls) > 1 else None
    pf = (prev or {}).get("account", {}).get("followers_count")
    gap = (datetime.fromisoformat(pulled) - datetime.fromisoformat(day(pulls[-2]))).days if prev else 0
    S.put("results", "followers_per_day", round((fol - int(pf)) / gap, 1) if fol is not None and str(pf).isdigit() and gap > 0 else None, "between pulls", "Instagram insights",
          None if prev else "needs two pulls to measure growth")
    reels = []
    for m in d.get("media") or []:
        v = (m.get("insights") or {}).get("views") if isinstance(m.get("insights"), dict) else None
        t = when((m.get("timestamp") or "").replace("+0000", "+00:00"))
        if isinstance(v, int) and t:
            first = re.split(r"[\n.!?]", (m.get("caption") or "").strip())[0]
            reels.append({"views": v, "at": t, "title": re.sub(r"\d{6,}", "", first)[:50] or "(no caption)",
                          "saves": m["insights"].get("saved"), "shares": m["insights"].get("shares")})
    if not reels:
        S.put("results", "reels", None, "latest pull", "Instagram insights", "the pull has no posts with views")
        return
    vs = sorted(r["views"] for r in reels)
    usual = vs[len(vs) // 2] if len(vs) % 2 else (vs[len(vs) // 2 - 1] + vs[len(vs) // 2]) / 2  # the median: one viral reel does not move it
    for r in reels:
        r["times"] = round(r["views"] / usual, 1) if usual else None
    S.put("results", "usual_views", usual, "latest pull", "Instagram insights")
    S.put("results", "strong", sum((r["times"] or 0) >= 1.5 for r in reels), "latest pull", "Instagram insights")
    S.put("results", "weak", sum((r["times"] or 0) <= 0.5 for r in reels), "latest pull", "Instagram insights")
    end = datetime.fromisoformat(pulled).date()
    S.put("results", "posts_last_7_days", sum(0 <= (end - r["at"].astimezone().date()).days < 7 for r in reels), "7 days to pull", "Instagram insights")
    top = sorted(reels, key=lambda r: -r["views"])[:5]
    S.put("results", "top", [{"title": r["title"], "views": r["views"], "times": r["times"], "date": r["at"].date().isoformat(), "saves": r["saves"], "shares": r["shares"]} for r in top],
          "latest pull", "Instagram insights")
    S.put("results", "reels", len(reels), "latest pull", "Instagram insights")
    S.put("results", "recent", [{"date": r["at"].date().isoformat(), "views": r["views"], "times": r["times"]} for r in sorted(reels, key=lambda r: r["at"])[-12:]],
          "latest pull", "Instagram insights")  # the views chart
    # best hour: only with enough posts to trust it (10 posts, 3 of them at that hour); the PC's time zone
    byh = {}
    for r in reels:
        byh.setdefault(r["at"].astimezone().hour, []).append(r["times"] or 0)
    good = {h: sum(v) / len(v) for h, v in byh.items() if len(v) >= 3}
    if len(reels) >= 10 and good:
        h = max(good, key=good.get)
        S.put("results", "best_hour", {"hour": h, "times": round(good[h], 1), "posts": len(byh[h])}, "latest pull", "Instagram insights")
    else:
        S.put("results", "best_hour", None, "latest pull", "Instagram insights", "%d posts so far; needs 10, with 3 at the same hour" % len(reels))


# ------------------------------------------------------------------ the content factory (owner, 2026-12-18): rooms, checks, draft rounds, the 5 posting gates,
# activity, AI spend, copy QA, hook results, lessons, trend radar, brand colours. Counts, dates, ids and short labels only.
ROOMS = ["Planned", "Being made", "Your OK", "Ready to post", "Posted", "Learned"]
VERDICT = re.compile(r"\b(reel|caption|cover|poster|carousel|story|slides?|picture|copy|words)\s+(CONFIRMED|FLAG|PASS|FAIL|BLOCK\w*)(\s*\((?:[^)]*?)\))?", re.I)


def sha1_of(path):
    import hashlib
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


RESULT_LINE = re.compile(r"^\s*(?:-\s*)?(?:verdict(?: line)?|words|picture(?: and sound)?|opening(?: gate)?|copy|caption|reel|cover)\b", re.I)
WORD = re.compile(r"\b(CONFIRMED|FLAG|PASS|FAIL|BLOCK)\b")


def checks_of(S, pid):
    """Every checker round on a post, from its verifier reports: date, verdict words, notes and blocking counts.
    shortcut: the reports are free text, so a round written in an unusual way can be missed; a fixed report format would make this exact."""
    rounds = []
    for f in sorted(glob.glob(S.P("04-delivery", "fastlane", "%s-verifier*.md" % pid))):
        day = mdate(f)
        for line in open(f, encoding="utf8", errors="ignore"):
            m = re.search(r"(\d{4}-\d{2}-\d{2})", line)
            if line.startswith("#") and m:
                day = m.group(1)
            if not RESULT_LINE.match(line):
                continue
            runs = re.findall(r"run \d+ (PASS|FAIL|FLAG|BLOCK)", line) or WORD.findall(line)[:3]
            if not runs:
                continue
            nb = [int(n) for n in re.findall(r"(\d+) blocking", line)]
            for i, w in enumerate(runs if re.search(r"run \d+", line) else [" · ".join(dict.fromkeys(runs))]):
                block = (sum(nb) if nb else int(w in ("BLOCK", "FAIL") or "(blocking)" in line)) if i == len(runs) - 1 or not re.search(r"run \d+", line) else int(w in ("BLOCK", "FAIL"))
                rounds.append({"date": (m.group(1) if m and not line.startswith("#") else day), "verdict": w[:60],
                               "notes": sum(int(n) for n in re.findall(r"(\d+) notes?", line)), "blocking": block})
    return rounds


def factory(S):
    rows, pub, now = getattr(S, "_rows", []), getattr(S, "_pub", {}), datetime.now()
    hj = S.P("_system", "harness.json")  # the pause switch ig-fb-publish obeys
    paused = bool((jload(hj) or {}).get("paused")) if os.path.isfile(hj) else False
    usual = (S.data["groups"].get("results", {}).get("usual_views") or {}).get("value")
    views = {}
    pr = S.find(["%s-post-results.csv" % S.slug, "*post-results*.csv"], dirs=["_system/logs", ""])
    if pr:
        for r in csv.DictReader(open(pr, encoding="utf8")):
            if str(r.get("views", "")).isdigit():
                views[r.get("post_id")] = int(r["views"])
    if usual is None and views:
        vs = sorted(views.values())
        usual = vs[len(vs) // 2]

    # rooms: where every post is now (the guide's order: idea, script, made, OK, posted, learned)
    room = lambda r: ("Learned" if r["id"] in views else "Posted") if r["posted"] else "Ready to post" if r["ok"] else "Your OK" if r["ready"] else "Being made" if r["has_files"] else "Planned"
    counts = {k: 0 for k in ROOMS}
    for r in rows:
        counts[room(r)] += 1
    S.put("factory", "rooms", [{"name": k, "count": counts[k]} for k in ROOMS] if rows else None, "live", "calendar, creatives, approvals, publish log, results",
          None if rows else "no posts found")

    # checks per post: the copy QA score and every checker round (draft history)
    chk = []
    for r in rows:
        q = r.get("qa") or {}
        rounds = checks_of(S, r["id"])
        if not rounds and not isinstance(q.get("total"), (int, float)):
            continue
        last = rounds[-1] if rounds else None
        chk.append({"id": r["id"], "type": r["type"], "title": r["title"], "qa": q.get("total") if isinstance(q.get("total"), (int, float)) else None,
                    "qa_pass": q.get("pass"), "rounds": len(rounds), "fixed": sum(x["blocking"] for x in rounds[:-1]),
                    "last": last, "history": rounds[-6:], "room": room(r)})
    chk.sort(key=lambda c: (c["last"] or {}).get("date") or "", reverse=True)
    S.put("factory", "checks", chk[:12] or None, "live", "QA scores in the post files, checker reports", None if chk else "no QA scores or checker reports yet")

    # the 5 posting gates, for what waits (OK given or asked) and, when nothing waits, the newest post that went out
    def gates(r):
        txt = open(r["apf"], encoding="utf8", errors="ignore").read() if r["apf"] else ""
        g = [{"name": "You said OK", "ok": bool(r["ok"]), "why": "approved" if r["ok"] else "waiting for your OK: silence means no"}]
        m, a = re.search(r"sha1 ([0-9a-f]{40})", txt), re.search(r"asset:\s*(\S+)", txt)
        cur = S.P(*a.group(1).split("/")) if a else r.get("final")
        if not r["ok"]:
            g.append({"name": "Same file as approved", "ok": None, "why": "checked after your OK"})
        elif m and cur and os.path.isfile(cur):
            same = sha1_of(cur) == m.group(1)
            g.append({"name": "Same file as approved", "ok": same, "why": "fingerprint matches" if same else "file changed after your OK: ask again"})
        else:
            g.append({"name": "Same file as approved", "ok": None, "why": "no fingerprint in the approval"})
        sl = re.search(r"slot:\s*(\d{4}-\d{2}-\d{2})(?:\s+(\d{2}):(\d{2}))?", txt)
        day = sl.group(1) if sl else (r["posted"] or r.get("date") or "")[:10] or None
        same_day = sum(1 for x in rows if x is not r and ((x["posted"] or "")[:10] == day)) + 1 if day else None
        g.append({"name": "At most 2 posts that day", "ok": None if day is None else same_day <= 2,
                  "why": "no date yet" if day is None else "%d post%s on %s" % (same_day, "" if same_day == 1 else "s", datetime.fromisoformat(day).strftime("%d %b"))})
        hr = int(sl.group(2)) if sl and sl.group(2) else None
        if r["posted"]:
            g.append({"name": "Right time", "ok": True, "why": "went out %s" % datetime.fromisoformat(r["posted"][:10]).strftime("%d %b")})
        elif sl and sl.group(2):
            t = datetime.fromisoformat("%s %s:%s" % (sl.group(1), sl.group(2), sl.group(3)))
            g.append({"name": "Right time", "ok": t >= now and 7 <= hr <= 22, "why": "slot passed: move to the next slot" if t < now else "late at night" if not 7 <= hr <= 22 else "slot %s" % t.strftime("%d %b %H:%M")})
        else:
            g.append({"name": "Right time", "ok": None, "why": "no time slot yet"})
        g.append({"name": "Nothing is paused", "ok": not paused, "why": "the factory is paused" if paused else "running"})
        return {"id": r["id"], "type": r["type"], "title": r["title"], "room": room(r), "gates": g, "ready": all(x["ok"] for x in g)}
    wait = [r for r in rows if not r["posted"] and (r["ok"] or r["ready"])]
    lastp = sorted((r for r in rows if r["posted"] and r["apf"]), key=lambda r: r["posted"], reverse=True)[:1]
    S.put("factory", "gates", [gates(r) for r in (wait or lastp)][:8] or None, "live", "approvals, creatives, publish log, harness.json", None if (wait or lastp) else "no approval files yet")
    S.put("factory", "gates_for", "waiting" if wait else ("last post" if lastp else None), "live", "approvals")
    S.put("factory", "paused", paused, "standing", "_system/harness.json")

    # activity: the newest things that happened to posts
    ev = []
    for r in rows:
        if r.get("final") and os.path.isfile(r["final"]):
            ev.append((datetime.fromtimestamp(os.path.getmtime(r["final"])), r, "final cut made", "make"))
        for c in checks_of(S, r["id"])[-1:]:
            ev.append((datetime.fromisoformat(c["date"]), r, "checked: " + ("blocking problem" if c["blocking"] else "notes only" if c["notes"] else "clean"), "check"))
        if r["apf"]:
            ev.append((datetime.fromtimestamp(os.path.getmtime(r["apf"])), r, "approved by you", "ok"))
        if r["posted"]:
            ev.append((datetime.fromisoformat(r["posted"][:10]), r, "posted", "post"))
    ev.sort(key=lambda e: e[0], reverse=True)
    S.put("factory", "activity", [{"at": t.replace(microsecond=0).isoformat(), "id": r["id"], "type": r["type"], "what": w, "kind": k} for t, r, w, k in ev[:12]] or None,
          "live", "creatives, checker reports, approvals, publish log", None if ev else "nothing has happened yet")

    # AI spend and money-cap stops, from the gateway's job log (amounts and counts only)
    log = S.find(["%s-runs.jsonl" % S.slug, "*-runs.jsonl"], dirs=["_system/logs", "logs", ""])
    if log:
        m0, w0 = now.strftime("%Y-%m"), now.astimezone() - timedelta(days=7)
        sp = {"month_usd": 0.0, "week_usd": 0.0, "calls_month": 0, "stopped_month": 0, "by_kind": {}}
        for line in open(log, encoding="utf8"):
            try:
                e = json.loads(line)
            except ValueError:
                continue
            t = when(e.get("ts"))
            if not t:
                continue
            c = float(e.get("cost_usd") or 0)
            if t.strftime("%Y-%m") == m0:
                sp["month_usd"] += c
                sp["calls_month"] += e.get("event") == "call"
                sp["stopped_month"] += e.get("status") == "STOPPED"
                if c:
                    k = JOBK.get(e.get("kind"), e.get("kind") or "other")
                    sp["by_kind"][k] = round(sp["by_kind"].get(k, 0) + c, 2)
            if t >= w0:
                sp["week_usd"] += c
        sp["month_usd"], sp["week_usd"] = round(sp["month_usd"], 2), round(sp["week_usd"], 2)
        S.put("factory", "spend", sp, "this month", "AI job log")
    else:
        S.put("factory", "spend", None, "this month", "AI job log", "no AI job log yet")

    # copy QA: the newest batch in the QA gate log (counts and the criterion that failed most)
    ql = S.find(["%s-qa-gate-log.md" % S.slug, "*qa-gate-log*.md"], dirs=["_system/logs", ""])
    qa = None
    if ql:
        txt = open(ql, encoding="utf8", errors="ignore").read()
        secs = re.split(r"\n(?=## )", txt)
        sec = next((x for x in reversed(secs) if re.search(r"Pieces reviewed", x)), "")
        num = lambda pat: int(m.group(1)) if (m := re.search(pat, sec)) else None
        if sec:
            crit = re.search(r"Most common failing criterion:\s*(C\d)\s*\(([^)]{1,40})\)", sec)
            qa = {"batch": (re.search(r"## (\d{4}-\d{2}-\d{2})", sec) or [None, None])[1], "reviewed": num(r"Pieces reviewed:\s*(\d+)"),
                  "first_time": num(r"Passed first time:\s*(\d+)"), "revised": num(r"Revised before passing:\s*(\d+)"), "blocked": num(r"Blocked:\s*(\d+)"),
                  "top_fail": ("%s %s" % crit.groups())[:60] if crit else None}
    S.put("factory", "qa", qa, "latest batch", "QA gate log", None if qa else "no QA gate log yet")

    # hook results: each hook pattern, won (at or above the brand's usual views) or lost
    hk = {}
    for r in rows:
        if r.get("hook") and r["id"] in views and usual:
            h = hk.setdefault(r["hook"], {"pattern": r["hook"], "won": 0, "lost": 0, "planned": 0})
            h["won" if views[r["id"]] >= usual else "lost"] += 1
    for r in rows:
        if r.get("hook") and not r["posted"]:
            hk.setdefault(r["hook"], {"pattern": r["hook"], "won": 0, "lost": 0, "planned": 0})["planned"] += 1
    S.put("factory", "hooks", sorted(hk.values(), key=lambda h: (-(h["won"] - h["lost"]), -h["won"])) or None, "posted so far", "post files, post results",
          None if hk else "no hook patterns with results yet")

    # lessons: owner corrections turned into rules (titles and their state only)
    cal = S.find(["%s-calibration.md" % S.slug], dirs=["01-brand", ""])
    ls = []
    if cal:
        for line in open(cal, encoding="utf8", errors="ignore"):
            m = re.match(r"## (T-\d+)\s*\|\s*(.+?)\s*\|\s*(.+)$", line.strip())
            if m and "removed" not in m.group(3).lower():
                r = m.group(2) if len(m.group(2)) <= 60 else m.group(2)[:58].rsplit(" ", 1)[0] + " …"  # cut at a word
                ls.append({"id": m.group(1), "rule": r, "state": m.group(3)[:30]})
    S.put("factory", "lessons", ls or None, "standing", "calibration rules", None if ls else "no owner corrections turned into rules yet")

    # trend radar: the newest trend_radar.py file
    tr = sorted(glob.glob(S.P("_system", "logs", "*-trends-*.json")))
    if tr:
        t = jload(tr[-1]) or {}
        S.put("factory", "trends", [{"topic": x["topic"][:40], "score": x["score"], "stories": x["stories_24h"], "speed": x["speed"][:20], "sites": x["sites"],
                                     "story": re.sub(r"\s+-\s+[^-]+$", "", x.get("top_story") or "")[:60]} for x in t.get("topics", [])[:8]],
              (t.get("checked_at") or "")[:10], "Google News, trend radar")
        S.put("factory", "trends_checked", (t.get("checked_at") or "")[:16] or None, "latest", "trend radar")
    else:
        S.put("factory", "trends", None, "latest", "trend radar", "the trend radar has not run (scripts/trend_radar.py)")

    # brand colours: the palette, the palette model and the harmony options (brand-visual)
    bc = jload(S.P("01-brand", "style-references", "_brand_context.json")) if S.six else None
    if bc and bc.get("palette"):
        slots = ("primary", "tint", "shade", "complement", "temperature_neutral", "deep_foundation")
        S.put("brand", "palette", [{"slot": k.replace("_", " "), "name": str(bc["palette"][k].get("name") or "")[:40], "hex": bc["palette"][k].get("hex")}
                                   for k in slots if bc["palette"].get(k, {}).get("hex")], "standing", "visual identity")
        vd = bc.get("visual_defaults") or {}
        S.put("brand", "model", vd.get("palette_model"), "standing", "visual identity")
        po = jload(S.P("01-brand", "style-references", "_palette_options.json")) or {}
        S.put("brand", "harmony", [{"option": o["option"], "mood": o["mood"], "scheme": o["scheme"], "hexes": [o["hexes"][k] for k in slots]} for o in po.get("options", [])] or None,
              "standing", "colour harmony", None if po else "no harmony options yet (brand-visual scripts/harmony.py)")
        S.put("brand", "harmony_in_use", (vd.get("palette_harmony") or {}).get("option"), "standing", "visual identity")
    else:
        S.put("brand", "palette", None, "standing", "visual identity", "no palette file")


JOBK = {"t2i": "Images", "i2i": "Image edits", "i2v": "Video clips", "tts": "Voice", "stt": "Speech to text", "sound": "Sound effects", "scrape": "Data pulls"}


def sample():
    """A labelled sample so the look can be previewed for a client with no files yet. Never mixed with real numbers."""
    g = {}
    def put(grp, k, v, p="this month"): g.setdefault(grp, {})[k] = {"value": v, "period": p, "source": "sample"}
    put("foundation", "files_present", 6, "all time"); put("foundation", "files_expected", 8, "all time"); put("foundation", "missing", ["Messaging", "Content strategy"], "all time"); put("foundation", "last_updated", datetime.now().date().isoformat(), "all time")
    put("plan", "month", datetime.now().strftime("%B %Y")); put("plan", "generated", datetime.now().date().isoformat()); put("plan", "planned_total", 4)
    put("plan", "planned_by_format", {"reel": "03-Nov", "carousel": "10-Nov", "poster": "17-Nov", "story": "24-Nov"})
    put("plan", "schedule", [{"date": (datetime.now().date() + timedelta(days=d)).isoformat(), "type": t, "title": "Sample %s post" % t} for d, t in ((0, "reel"), (3, "carousel"), (6, "poster"), (10, "story"))])
    put("production", "stages_by_format", {"reel": {"prompt": True, "render": True, "edit": True, "final": False}, "carousel": {"prompt": True, "render": True, "edit": False, "final": False}, "poster": {"prompt": True, "render": False, "edit": False, "final": False}, "story": {"prompt": False, "render": False, "edit": False, "final": False}})
    put("approvals", "waiting_for_owner", 2); put("approvals", "pack_state", "awaiting_review"); put("approvals", "modes", {"render": "ask", "publish": "manual", "brand_changes": "manual"}, "standing"); put("approvals", "blocked", False)
    put("caps", "max_jobs", {"t2i": 14, "i2i": 14, "i2v": 6}); put("caps", "jobs_used", {"t2i": 5, "i2i": 7, "i2v": 2}); put("caps", "voice_lines", 4); put("caps", "max_runtime_minutes", 150)
    put("runs", "log_events", 12, "all time"); put("runs", "last_run_at", datetime.now().replace(microsecond=0).isoformat(), "all time"); put("runs", "last_state", "awaiting_review", "all time")
    now = datetime.now().replace(microsecond=0)
    ago = lambda **k: (now - timedelta(**k)).isoformat()
    put("agents", "stages", [{"name": n, "today": t, "week": w, "failed_week": 0, "last_at": ago(minutes=m)} for n, t, w, m in (("Research", 2, 9, 300), ("Writing", 3, 12, 4), ("Pictures", 1, 6, 90), ("Voice", 4, 15, 30))], "live")
    st = lambda *d: [{"name": n, "state": "done" if i < len(d) and d[i] else "todo"} for i, n in enumerate(("Script", "Voice", "Sound", "Edit", "Final", "Cover + caption", "Your OK", "Posted"))]
    put("work", "posts", [{"id": "reel-01", "type": "reel", "title": "Sample reel", "steps": st(1, 1, 1, 1, 1, 1), "next": "Your OK", "last_change": ago(hours=2), "posted": None},
                          {"id": "reel-02", "type": "reel", "title": "Sample reel two", "steps": st(1, 1), "next": "Sound", "last_change": ago(minutes=20), "posted": None}], "live")
    put("work", "queue", [{"id": "reel-01", "type": "reel", "title": "Sample reel", "since": ago(hours=2)}], "live")
    put("results", "pulled", now.date().isoformat(), "latest pull"); put("results", "followers", 1200, "at pull"); put("results", "followers_per_day", 6.5, "between pulls")
    put("results", "usual_views", 800, "latest pull"); put("results", "strong", 2, "latest pull"); put("results", "weak", 1, "latest pull"); put("results", "posts_last_7_days", 4, "7 days")
    put("results", "top", [{"title": "Sample best reel", "views": 2400, "times": 3.0, "date": now.date().isoformat(), "saves": 40, "shares": 22}], "latest pull")
    put("results", "best_hour", {"hour": 19, "times": 1.3, "posts": 4}, "latest pull")
    put("results", "recent", [{"date": (now - timedelta(days=3 * i)).date().isoformat(), "views": v, "times": round(v / 800, 1)} for i, v in enumerate((2400, 650, 900, 800, 400, 1300, 760, 820))][::-1], "latest pull")
    put("reviews", "count", None, "all time"); put("reviews", "average_rating", None, "all time"); put("reviews", "newest", None, "all time")
    G = lambda n, ok, why: {"name": n, "ok": ok, "why": why}
    put("factory", "rooms", [{"name": k, "count": n} for k, n in zip(ROOMS, (3, 2, 1, 0, 4, 2))], "live")
    put("factory", "gates", [{"id": "reel-01", "type": "reel", "title": "Sample reel", "room": "Your OK", "ready": False,
                              "gates": [G("You said OK", False, "waiting for your OK: silence means no"), G("Same file as approved", None, "checked after your OK"),
                                        G("At most 2 posts that day", True, "1 post that day"), G("Right time", True, "sample slot"), G("Nothing is paused", True, "running")]}], "live")
    put("factory", "gates_for", "waiting", "live"); put("factory", "paused", False, "standing")
    put("factory", "checks", [{"id": "reel-01", "type": "reel", "title": "Sample reel", "qa": 22, "qa_pass": True, "rounds": 2, "fixed": 1, "room": "Your OK",
                               "last": {"date": ago(hours=3)[:10], "verdict": "PASS", "notes": 1, "blocking": 0},
                               "history": [{"date": ago(hours=5)[:10], "verdict": "FAIL", "notes": 0, "blocking": 1}, {"date": ago(hours=3)[:10], "verdict": "PASS", "notes": 1, "blocking": 0}]}], "live")
    put("factory", "activity", [{"at": ago(hours=2), "id": "reel-01", "type": "reel", "what": "final cut made", "kind": "make"}, {"at": ago(hours=3), "id": "reel-01", "type": "reel", "what": "checked: notes only", "kind": "check"}], "live")
    put("factory", "spend", {"month_usd": 4.2, "week_usd": 1.1, "calls_month": 120, "stopped_month": 1, "by_kind": {"Images": 1.5, "Video clips": 2.2, "Voice": 0.5}})
    put("factory", "qa", {"batch": ago(days=3)[:10], "reviewed": 8, "first_time": 5, "revised": 3, "blocked": 0, "top_fail": "C4 first line stops the scroll"}, "latest batch")
    put("factory", "hooks", [{"pattern": "question-pain", "won": 2, "lost": 1, "planned": 1}, {"pattern": "contrarian", "won": 1, "lost": 2, "planned": 0}], "posted so far")
    put("factory", "lessons", [{"id": "T-001", "rule": "Sample rule: keep the logo small", "state": "trying"}], "standing")
    put("factory", "trends", [{"topic": "Sample topic", "score": 74, "stories": 20, "speed": "1.6x yesterday", "sites": 12, "story": "A sample headline"}], "latest")
    put("factory", "trends_checked", ago(hours=1)[:16], "latest")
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
