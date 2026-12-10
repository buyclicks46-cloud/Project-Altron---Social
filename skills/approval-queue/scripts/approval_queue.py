#!/usr/bin/env python3
"""Durable approval queue for monthly Instagram batches (Project Booster). Stdlib only.

State lives in one file:  {ws}/_system/{slug}-approval-queue.json
Nothing here posts, sends or spends. Other skills read it (check-release) before they act.

    approval_queue.py init     --workspace W [--batch 2026-11] [--utc-offset +05:30] [--default-time 10:00]
    approval_queue.py status   --workspace W [--batch B] [--json]
    approval_queue.py calendar --workspace W --batch B --decision approve|reject --by NAME
                               [--note T] [--release-on-client-approval] [--valid-days 40]
    approval_queue.py set-asset  --workspace W --batch B --post ID --path REL
    approval_queue.py send-review --workspace W --batch B [--posts ID,ID]
    approval_queue.py approve  --workspace W --batch B --post ID --by NAME [--note T]
    approval_queue.py changes  --workspace W --batch B --post ID --text T [--kind copy|visual|schedule|other] --by NAME
    approval_queue.py revised  --workspace W --batch B --post ID
    approval_queue.py ingest   --workspace W --batch B --by NAME --text "approve 1,3; change 2: shorter hook"
    approval_queue.py check-release --workspace W --batch B --post ID [--now ISO]
    approval_queue.py mark     --workspace W --batch B --post ID --to scheduled|published|failed --route R
                               [--request-id X] [--scheduled-at ISO] [--note T]
    approval_queue.py review-pack --workspace W --batch B [--out FILE]
    approval_queue.py pause|resume --workspace W [--note T]

Exit 0 = ok. check-release exits 1 when the post must NOT be released (reason printed as JSON).
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys

STATES = ["draft", "rendered", "in_review", "changes_requested", "revised", "approved",
          "scheduled", "published", "failed", "rejected"]
ALLOWED = {
    "draft": {"rendered", "in_review", "rejected"},
    "rendered": {"in_review", "draft", "rejected"},
    "in_review": {"approved", "changes_requested", "rejected"},
    "changes_requested": {"revised", "rejected"},
    "revised": {"in_review"},
    "approved": {"in_review", "scheduled", "published", "failed", "rejected"},   # in_review = edited after approval; published = operator posted it by hand via /ig-fb-publish
    "scheduled": {"published", "failed", "in_review"},
    "published": set(),
    "failed": {"approved", "in_review"},
    "rejected": {"draft"},
}
MAX_ROUNDS = 3
MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"])}


def now_iso():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def slug_of(ws, slug):
    return slug or os.path.basename(os.path.abspath(ws))


def qpath(ws, slug):
    return os.path.join(ws, "_system", "%s-approval-queue.json" % slug)


def load(ws, slug, must_exist=True):
    p = qpath(ws, slug)
    if not os.path.exists(p):
        if must_exist:
            die("no queue file at %s - run `init` first" % p)
        return {"version": 1, "slug": slug, "paused": False, "paused_note": None, "batches": {}, "events": []}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save(ws, slug, q):
    p = qpath(ws, slug)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(q, f, indent=2, ensure_ascii=False)
    os.replace(tmp, p)


def die(msg, code=2):
    print(json.dumps({"ok": False, "error": msg}))
    sys.exit(code)


def event(q, batch, post, ev, by=None, note=None, **extra):
    e = {"at": now_iso(), "batch": batch, "post": post, "event": ev, "by": by, "note": note}
    e.update(extra)
    q["events"].append(e)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def batch_id_from_month(month):
    m = re.match(r"\s*([A-Za-z]+)\s+(\d{4})", month or "")
    if m and m.group(1).lower() in MONTHS:
        return "%s-%02d" % (m.group(2), MONTHS[m.group(1).lower()])
    return None


def get_batch(q, bid):
    if bid not in q["batches"]:
        die("unknown batch %r (have: %s)" % (bid, ", ".join(q["batches"]) or "none"))
    return q["batches"][bid]


def get_post(b, pid):
    if pid not in b["posts"]:
        die("unknown post %r (have: %s)" % (pid, ", ".join(b["posts"])))
    return b["posts"][pid]


def move(q, bid, pid, post, to, by=None, note=None):
    cur = post["status"]
    if to not in ALLOWED.get(cur, set()):
        die("illegal move %s -> %s for %s (allowed: %s)" % (cur, to, pid, sorted(ALLOWED.get(cur, set())) or "none"))
    post["status"] = to
    event(q, bid, pid, "%s->%s" % (cur, to), by, note)


def ordered(b):
    return sorted(b["posts"].items(), key=lambda kv: (kv[1].get("scheduled_date") or "9999", kv[0]))


# ---------------------------------------------------------------- commands
def cmd_init(a, ws, slug):
    cal_path = os.path.join(ws, "02-content-plan", "%s-content-calendar.json" % slug)
    if not os.path.exists(cal_path):
        die("calendar not found: %s" % cal_path)
    cal = json.load(open(cal_path, encoding="utf-8"))
    bid = a.batch or batch_id_from_month(cal.get("month")) or die("cannot derive batch id; pass --batch")
    q = load(ws, slug, must_exist=False)
    b = q["batches"].setdefault(bid, {
        "month": cal.get("month"), "utc_offset": a.utc_offset, "default_time": a.default_time,
        "calendar_gate": {"status": "pending", "by": None, "at": None, "note": None,
                          "release_on_client_approval": False, "valid_until": None},
        "posts": {}})
    added = []
    for p in cal.get("posts", []):
        if p["id"] not in b["posts"]:
            b["posts"][p["id"]] = {"type": p.get("type"), "scheduled_date": p.get("scheduled_date"),
                                   "title": p.get("title"), "status": "draft", "round": 0,
                                   "asset": None, "asset_sha256": None, "changes": [],
                                   "approved_by": None, "approved_at": None,
                                   "publish": {"route": None, "request_id": None, "scheduled_at": None, "note": None}}
            added.append(p["id"])
    if added:
        event(q, bid, None, "init", None, "added %s" % ", ".join(added))
    save(ws, slug, q)
    print(json.dumps({"ok": True, "batch": bid, "posts_added": added, "queue": qpath(ws, slug)}))


def summary(q, only=None):
    out = []
    for bid, b in q["batches"].items():
        if only and bid != only:
            continue
        counts = {}
        for _, p in b["posts"].items():
            counts[p["status"]] = counts.get(p["status"], 0) + 1
        needs_owner = [pid for pid, p in b["posts"].items()
                       if p["status"] == "changes_requested" and p["round"] >= MAX_ROUNDS]
        out.append({"batch": bid, "month": b.get("month"), "calendar_gate": b["calendar_gate"]["status"],
                    "counts": counts, "needs_owner": needs_owner,
                    "waiting_on": ("owner:calendar" if b["calendar_gate"]["status"] != "approved" else
                                   "client" if counts.get("in_review") else
                                   "revision" if counts.get("changes_requested") or counts.get("revised") else
                                   "render" if counts.get("draft") else
                                   "send-review" if counts.get("rendered") else
                                   "release" if counts.get("approved") else "none")})
    return out


def cmd_status(a, ws, slug):
    q = load(ws, slug)
    s = summary(q, a.batch)
    if a.json:
        print(json.dumps({"paused": q["paused"], "batches": s,
                          "posts": {bid: {pid: p["status"] for pid, p in b["posts"].items()}
                                    for bid, b in q["batches"].items()}}, indent=1))
        return
    print("Approval queue - %s%s" % (slug, "  [PAUSED: %s]" % q["paused_note"] if q["paused"] else ""))
    for x in s:
        print("  batch %s (%s) calendar=%s waiting_on=%s %s" % (
            x["batch"], x["month"], x["calendar_gate"], x["waiting_on"], x["counts"]))
        if x["needs_owner"]:
            print("    ESCALATE (>=%d rounds): %s" % (MAX_ROUNDS, ", ".join(x["needs_owner"])))
        for pid, p in ordered(q["batches"][x["batch"]]):
            print("    %-12s %-17s round %d  %s" % (pid, p["status"], p["round"], p.get("scheduled_date") or ""))


def cmd_calendar(a, ws, slug):
    q = load(ws, slug)
    b = get_batch(q, a.batch)
    if not a.by:
        die("--by is required: a named human decides this gate")
    g = b["calendar_gate"]
    g["status"] = "approved" if a.decision == "approve" else "rejected"
    g.update(by=a.by, at=now_iso(), note=a.note, release_on_client_approval=bool(
        a.release_on_client_approval and a.decision == "approve"))
    g["valid_until"] = ((dt.date.today() + dt.timedelta(days=a.valid_days)).isoformat()
                        if a.decision == "approve" else None)
    event(q, a.batch, None, "calendar:%s" % g["status"], a.by, a.note,
          release_on_client_approval=g["release_on_client_approval"])
    save(ws, slug, q)
    print(json.dumps({"ok": True, "calendar_gate": g}))


def cmd_set_asset(a, ws, slug):
    q = load(ws, slug)
    b = get_batch(q, a.batch)
    p = get_post(b, a.post)
    full = os.path.join(ws, a.path)
    if not os.path.isfile(full):
        die("asset not found: %s" % full)
    changed = p["asset_sha256"] is not None and p["asset_sha256"] != sha256(full)
    p["asset"] = a.path.replace("\\", "/")
    p["asset_sha256"] = sha256(full)
    if p["status"] == "draft":
        move(q, a.batch, a.post, p, "rendered", note="asset recorded")
    elif changed and p["status"] in ("approved", "scheduled"):
        move(q, a.batch, a.post, p, "in_review", note="asset changed after approval - approval voided")
        p["approved_by"] = p["approved_at"] = None
    event(q, a.batch, a.post, "asset", None, a.path)
    save(ws, slug, q)
    print(json.dumps({"ok": True, "post": a.post, "status": p["status"], "sha256": p["asset_sha256"]}))


def cmd_send_review(a, ws, slug):
    q = load(ws, slug)
    b = get_batch(q, a.batch)
    if b["calendar_gate"]["status"] != "approved":
        die("calendar gate not approved for batch %s - the owner approves the month first" % a.batch)
    ids = a.posts.split(",") if a.posts else [pid for pid, p in b["posts"].items()
                                              if p["status"] in ("rendered", "revised")]
    sent = []
    for pid in ids:
        p = get_post(b, pid)
        if p["status"] == "revised":
            p["round"] += 1
        move(q, a.batch, pid, p, "in_review", note="sent to client review (round %d)" % p["round"])
        sent.append(pid)
    save(ws, slug, q)
    print(json.dumps({"ok": True, "sent": sent}))


def cmd_approve(a, ws, slug):
    q = load(ws, slug)
    b = get_batch(q, a.batch)
    p = get_post(b, a.post)
    if not a.by:
        die("--by is required")
    if not p["asset"]:
        die("%s has no recorded asset - nothing to approve" % a.post)
    full = os.path.join(ws, p["asset"])
    if not os.path.isfile(full) or sha256(full) != p["asset_sha256"]:
        die("asset for %s changed or is missing since it was recorded; set-asset and review again" % a.post)
    move(q, a.batch, a.post, p, "approved", a.by, a.note)
    p["approved_by"], p["approved_at"] = a.by, now_iso()
    save(ws, slug, q)
    print(json.dumps({"ok": True, "post": a.post, "status": "approved", "by": a.by}))


def cmd_changes(a, ws, slug):
    q = load(ws, slug)
    b = get_batch(q, a.batch)
    p = get_post(b, a.post)
    if not a.text or not a.text.strip():
        die("a change request needs text")
    move(q, a.batch, a.post, p, "changes_requested", a.by, a.text)
    p["changes"].append({"round": p["round"], "kind": a.kind, "text": a.text, "by": a.by, "at": now_iso()})
    save(ws, slug, q)
    print(json.dumps({"ok": True, "post": a.post, "status": "changes_requested", "kind": a.kind,
                      "round": p["round"], "escalate": p["round"] + 1 >= MAX_ROUNDS}))


def cmd_revised(a, ws, slug):
    q = load(ws, slug)
    b = get_batch(q, a.batch)
    p = get_post(b, a.post)
    move(q, a.batch, a.post, p, "revised")
    save(ws, slug, q)
    print(json.dumps({"ok": True, "post": a.post, "status": "revised"}))


def parse_ids(token, order):
    ids = []
    for part in re.split(r"[,\s]+(?:and\s+)?|\band\b", token.strip()):
        part = part.strip().lower()
        if not part:
            continue
        if part.isdigit():
            i = int(part) - 1
            if 0 <= i < len(order):
                ids.append(order[i])
            else:
                ids.append("?" + part)
        elif re.match(r"^[a-z]+-\d+$", part):
            ids.append(part)
        elif part == "all":
            ids.append("ALL")
        else:
            ids.append("?" + part)
    return ids


def cmd_ingest(a, ws, slug):
    """Grammar: 'approve 1,3' | 'approve poster-01' | 'approve all' | 'change 2: text' | 'change carousel-01: text'.
    Numbers are positions in the review pack (in_review posts, by scheduled date). Anything else is returned
    as unresolved - vague approval ('looks good') is never treated as approval."""
    q = load(ws, slug)
    b = get_batch(q, a.batch)
    order = [pid for pid, p in ordered(b) if p["status"] == "in_review"]
    applied, unresolved = [], []
    for clause in [c.strip() for c in re.split(r"[;\n]+", a.text) if c.strip()]:
        m = re.match(r"^(approve|approved|ok\s+to\s+publish)\s+(.+)$", clause, re.I)
        c = re.match(r"^(change|changes|revise|edit)\s+([^:]+):\s*(.+)$", clause, re.I | re.S)
        if m:
            for pid in parse_ids(m.group(2), order):
                if pid == "ALL":
                    targets = list(order)
                elif pid.startswith("?") or pid not in b["posts"]:
                    unresolved.append({"clause": clause, "why": "unknown post %s" % pid.lstrip("?")})
                    continue
                else:
                    targets = [pid]
                for t in targets:
                    p = b["posts"][t]
                    if p["status"] != "in_review":
                        unresolved.append({"clause": clause, "why": "%s is %s, not in review" % (t, p["status"])})
                        continue
                    try:
                        move(q, a.batch, t, p, "approved", a.by, "ingest")
                        p["approved_by"], p["approved_at"] = a.by, now_iso()
                        applied.append({"post": t, "action": "approve"})
                    except SystemExit:
                        raise
        elif c:
            for pid in parse_ids(c.group(2), order):
                if pid.startswith("?") or pid not in b["posts"] or pid == "ALL":
                    unresolved.append({"clause": clause, "why": "unknown post %s" % pid.lstrip("?")})
                    continue
                p = b["posts"][pid]
                if p["status"] != "in_review":
                    unresolved.append({"clause": clause, "why": "%s is %s, not in review" % (pid, p["status"])})
                    continue
                text = c.group(3).strip()
                kind = ("visual" if re.search(r"\b(image|colour|color|logo|font|layout|visual|photo|design)\b", text, re.I)
                        else "schedule" if re.search(r"\b(date|time|day|week|postpone|earlier|later)\b", text, re.I)
                        else "copy")
                move(q, a.batch, pid, p, "changes_requested", a.by, text)
                p["changes"].append({"round": p["round"], "kind": kind, "text": text, "by": a.by, "at": now_iso()})
                applied.append({"post": pid, "action": "change", "kind": kind})
        else:
            unresolved.append({"clause": clause, "why": "not understood - say 'approve 1,3' or 'change 2: ...'"})
    save(ws, slug, q)
    print(json.dumps({"ok": True, "applied": applied, "unresolved": unresolved}, indent=1))


def cmd_check_release(a, ws, slug):
    q = load(ws, slug)
    b = get_batch(q, a.batch)
    p = get_post(b, a.post)
    g = b["calendar_gate"]
    now = dt.datetime.fromisoformat(a.now) if a.now else dt.datetime.now(dt.timezone.utc)
    why = None
    if q["paused"]:
        why = "autopilot paused: %s" % q["paused_note"]
    elif g["status"] != "approved":
        why = "calendar gate is %s - the owner must approve the month" % g["status"]
    elif g["valid_until"] and now.date().isoformat() > g["valid_until"]:
        why = "calendar approval expired on %s - reconfirm the month" % g["valid_until"]
    elif not g["release_on_client_approval"]:
        why = "owner did not enable release-on-client-approval for this batch"
    elif p["status"] not in ("approved", "scheduled"):
        why = "post is %s - needs client approval" % p["status"]
    elif not p["asset"] or not os.path.isfile(os.path.join(ws, p["asset"])):
        why = "recorded asset missing"
    elif sha256(os.path.join(ws, p["asset"])) != p["asset_sha256"]:
        why = "asset changed since approval - approval voided"
    ok = why is None
    print(json.dumps({"ok": ok, "post": a.post, "status": p["status"], "asset": p["asset"],
                      "scheduled_date": p.get("scheduled_date"), "utc_offset": b["utc_offset"],
                      "default_time": b["default_time"], "reason": why}))
    sys.exit(0 if ok else 1)


def cmd_mark(a, ws, slug):
    q = load(ws, slug)
    b = get_batch(q, a.batch)
    p = get_post(b, a.post)
    if a.to == "scheduled":
        # re-verify release inside the same call so a stale caller cannot skip the gate
        g = b["calendar_gate"]
        if q["paused"] or g["status"] != "approved" or not g["release_on_client_approval"] or p["status"] != "approved":
            die("release conditions not met for %s - run check-release" % a.post)
    move(q, a.batch, a.post, p, a.to, note=a.note)
    p["publish"].update(route=a.route, request_id=a.request_id, scheduled_at=a.scheduled_at, note=a.note)
    save(ws, slug, q)
    print(json.dumps({"ok": True, "post": a.post, "status": a.to}))


def cmd_review_pack(a, ws, slug):
    q = load(ws, slug)
    b = get_batch(q, a.batch)
    cal_path = os.path.join(ws, "02-content-plan", "%s-content-calendar.json" % slug)
    cal = {p["id"]: p for p in json.load(open(cal_path, encoding="utf-8")).get("posts", [])} if os.path.exists(cal_path) else {}
    lines = ["# Content review - %s" % (b.get("month") or a.batch), "",
             "Reply with one line per decision, e.g. `approve 1,3` and `change 2: make the hook shorter`.",
             "Say `approve all` only if you mean every post below. Anything vague (\"looks good\") will be asked again.", ""]
    n = 0
    for pid, p in ordered(b):
        if p["status"] != "in_review":
            continue
        n += 1
        c = cal.get(pid, {})
        lines += ["## %d. %s - %s (%s)" % (n, p.get("title") or pid, pid, p.get("scheduled_date")),
                  "- Format: %s" % p.get("type"), "- Asset: %s" % (p.get("asset") or "not rendered"),
                  "- Round: %d" % p["round"], "", "**Hook:** %s" % c.get("hook", ""), "",
                  "**Caption:**", "", (c.get("caption") or "(no caption)"), "",
                  "**Hashtags:** %s" % " ".join(c.get("hashtags") or []) or "(none)", ""]
    if n == 0:
        lines.append("_Nothing is waiting for review._")
    text = "\n".join(lines) + "\n"
    if a.out:
        with open(os.path.join(ws, a.out), "w", encoding="utf-8") as f:
            f.write(text)
    print(text if not a.out else json.dumps({"ok": True, "out": a.out, "posts": n}))


def cmd_pause(a, ws, slug, value):
    q = load(ws, slug)
    q["paused"], q["paused_note"] = value, a.note if value else None
    event(q, None, None, "paused" if value else "resumed", None, a.note)
    save(ws, slug, q)
    print(json.dumps({"ok": True, "paused": value}))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["init", "status", "calendar", "set-asset", "send-review", "approve", "changes",
                                    "revised", "ingest", "check-release", "mark", "review-pack", "pause", "resume"])
    ap.add_argument("--workspace", default=".")
    ap.add_argument("--slug")
    ap.add_argument("--batch")
    ap.add_argument("--post")
    ap.add_argument("--posts")
    ap.add_argument("--by")
    ap.add_argument("--note")
    ap.add_argument("--text")
    ap.add_argument("--kind", default="other", choices=["copy", "visual", "schedule", "other"])
    ap.add_argument("--decision", choices=["approve", "reject"])
    ap.add_argument("--release-on-client-approval", action="store_true")
    ap.add_argument("--valid-days", type=int, default=40)
    ap.add_argument("--path")
    ap.add_argument("--to")
    ap.add_argument("--route")
    ap.add_argument("--request-id")
    ap.add_argument("--scheduled-at")
    ap.add_argument("--utc-offset", default="+05:30")
    ap.add_argument("--default-time", default="10:00")
    ap.add_argument("--now")
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    ws = os.path.abspath(a.workspace)
    slug = slug_of(ws, a.slug)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if a.cmd in ("calendar",) and not a.decision:
        die("--decision is required")
    if a.cmd in ("set-asset",) and not (a.post and a.path):
        die("--post and --path are required")
    if a.cmd in ("mark",) and not (a.post and a.to and a.route):
        die("--post, --to and --route are required")
    if a.cmd in ("approve", "changes", "revised", "check-release") and not a.post:
        die("--post is required")
    if a.cmd in ("calendar", "set-asset", "send-review", "approve", "changes", "revised", "ingest",
                 "check-release", "mark", "review-pack") and not a.batch:
        die("--batch is required")
    if a.cmd == "ingest" and not (a.text and a.by):
        die("--text and --by are required")
    if a.cmd in ("pause", "resume"):
        return cmd_pause(a, ws, slug, a.cmd == "pause")
    {"init": cmd_init, "status": cmd_status, "calendar": cmd_calendar, "set-asset": cmd_set_asset,
     "send-review": cmd_send_review, "approve": cmd_approve, "changes": cmd_changes, "revised": cmd_revised,
     "ingest": cmd_ingest, "check-release": cmd_check_release, "mark": cmd_mark,
     "review-pack": cmd_review_pack}[a.cmd](a, ws, slug)


if __name__ == "__main__":
    main()
