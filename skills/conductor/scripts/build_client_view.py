#!/usr/bin/env python3
"""SUPERSEDED 2026-11-04 by /brand-dashboard (_claude-workflow/brand-dashboard), which keeps this builder's data layer, brand theming, gallery, daily summary and live refresh and replaces the flat 3D stage with the business-type 3D office.
This file still works and is kept for reference; new clients should use /brand-dashboard.

Build the client-facing live view of a brand's Instagram workflow: one self-contained HTML page.

    python build_client_view.py --workspace <client folder> [--slug S] [--brand-name "Name"]
                                [--workflow-url how-we-work.pdf] [--demo] [--out client-view.html]

Reads the six-folder layout (references/client-layout.json) and the conductor's status, and writes the page from
client_view_template.html. Then publish --out with the Artifact tool (same file path = same URL, so the link never changes).

It shows the client only: stage progress, their own creatives, captions, dates, approvals and Instagram links.
It never includes the channel audit, brand DNA, ICP, strategy, competitors, budgets or any file path.
Needs Pillow; ffmpeg for video thumbnails (without it a reel or story shows a placeholder tile).
"""
import argparse
import base64
import datetime
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import brand_theme  # noqa: E402

# (conductor stage id, number, room, plain title, who) in running order; stage 5 is wide on the floor plan
STAGES = [("F0", 1, "Brand room", "Your brand rulebook", "Maven"),
          ("I1", 2, "Planning room", "This month's plan", "Sage"),
          ("I2", 3, "Studio", "Designs and images", "Pixel"),
          ("S2", 4, "Edit bay", "Video finishing", "Pixel"),
          ("I3", 5, "Approval desk", "Review and publishing", "Sage"),
          ("E", 6, "Results desk", "Results and next steps", "Ledger")]
# the AI team shown to an Instagram client (the "build organic demand" pod); portraits are cut from the character sheets by prepare_team_art.py
TEAM = [("Atlas", "Coordinates every step and keeps the plan on track"), ("Maven", "Brand and campaign strategy"),
        ("Sage", "Content, captions and publishing"), ("Pixel", "Designs, images and video"), ("Ledger", "Results and reporting")]
ART = HERE.parent / "assets" / "team"
FRIENDLY = {
    "brand-onboarding-ig": "Business intake", "onboarding": "Business intake", "brand-discovery": "Market read",
    "brand-dna": "Customers and voice", "brand-visual": "Visual style", "brand-messaging": "Messages and taglines",
    "content-strategy": "Content strategy", "content-writer": "Captions and calendar",
    "senior-poster-designer": "Poster design", "poster-render": "Poster image",
    "senior-carousel-designer": "Carousel design", "carousel-render": "Carousel slides",
    "reel-director": "Reel storyboard", "reel-render": "Reel video",
    "story-director": "Story storyboard", "story-render": "Story video",
    "edit-asset-intelligence": "Edit style", "brand-edit": "Voiceover and captions", "brand-sound-effect": "Sound effects",
    "client-handoff": "Review pack", "ig-fb-publish": "Publish and verify",
}
KINDS = ("poster", "carousel", "reel", "story")
THUMB_W = 520


def die(msg):
    sys.exit("build_client_view: " + msg)


def when(ts):
    return datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%dT%H:%M")


def jpeg_uri(img):
    from PIL import Image
    img = img.convert("RGB")
    if img.width > THUMB_W:
        img = img.resize((THUMB_W, round(img.height * THUMB_W / img.width)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=72, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def thumb_of(path):
    """Data-URI thumbnail of an image, or of the frame at ~1s of a video. None when it cannot be made."""
    try:
        from PIL import Image
        if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
            return jpeg_uri(Image.open(path))
        ff = shutil.which("ffmpeg")
        if not ff:
            return None
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "f.jpg"
            subprocess.run([ff, "-loglevel", "quiet", "-y", "-ss", "1", "-i", str(path), "-frames:v", "1", str(out)], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if not out.exists():
                subprocess.run([ff, "-loglevel", "quiet", "-y", "-i", str(path), "-frames:v", "1", str(out)], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return jpeg_uri(Image.open(out)) if out.exists() else None
    except Exception:
        return None


def portrait(name):
    f = ART / (name.lower() + ".jpg")
    return "data:image/jpeg;base64," + base64.b64encode(f.read_bytes()).decode() if f.exists() else None


def first(ws, pattern):
    hits = sorted(glob.glob(str(ws / pattern)))
    return Path(hits[0]) if hits else None


def parse_log(path):
    """{post_id: {"status", "url", "t"}} from the publish log. Entries are '## <post_id>' blocks with 'post_id:', 'status:', 'url:' lines."""
    out = {}
    if not path.exists():
        return out
    text = path.read_text(encoding="utf-8", errors="ignore")
    for block in re.split(r"(?m)^##\s+", text)[1:]:
        head, _, body = block.partition("\n")
        pid = re.search(r"post_id:\s*`?([\w\-]+)", body) or re.match(r"\s*([\w\-]+)", head)
        st = re.search(r"status:\s*\**\s*([^\n*]+)", body, re.I)
        url = re.search(r"(https?://[^\s)>\]]+)", body)
        t = re.search(r"(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}))?", head + "\n" + body)
        if pid and st:
            out[pid.group(1)] = {"status": st.group(1).strip().lower(), "url": url.group(1) if url else None,
                                 "t": (t.group(1) + "T" + (t.group(2) or "12:00")) if t else None}
    return out


def status_json(ws, slug):
    cmd = [sys.executable, "-I", str(HERE / "pipeline_status.py"), "--workspace", str(ws), "--slug", slug, "--json"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    try:
        return json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError:
        return json.loads(raw.decode("cp1252"))


def S(label, value, of=None, period="this month", source="content calendar"):
    """One number on a card: the figure, its period and where it came from. Totals and counts only."""
    d = {"label": label, "value": value, "period": period, "source": source}
    if of is not None:
        d["of"] = of
    return d


def history_and_summary(ws, counts):
    """Keep a small daily history in _system/live-history.json; return up to 3 plain lines on what changed since yesterday."""
    f = ws / "_system" / "live-history.json"
    try:
        hist = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        hist = []
    now = datetime.datetime.now()
    if not hist or hist[-1]["counts"] != counts or (now - datetime.datetime.fromisoformat(hist[-1]["t"])).total_seconds() > 3600:
        hist.append({"t": now.isoformat(timespec="minutes"), "counts": counts})
    hist = hist[-80:]
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(hist), encoding="utf-8")
    except OSError:
        pass
    old = [h for h in hist if (now - datetime.datetime.fromisoformat(h["t"])).total_seconds() > 20 * 3600]
    base = old[-1]["counts"] if old else None
    total = sum(counts.values())
    if base is None:
        return ["Tracking started today.", "%d of %d posts are live." % (counts.get("posted", 0), total)][:3]
    lines = []
    d = counts.get("posted", 0) - base.get("posted", 0)
    lines.append("%d more post%s went live in the last day." % (d, "" if d == 1 else "s") if d > 0 else "No new posts went live in the last day.")
    if counts.get("ready", 0):
        lines.append("%d creative%s waiting for your review." % (counts["ready"], " is" if counts["ready"] == 1 else "s are"))
    elif counts.get("approved", 0):
        lines.append("%d approved post%s scheduled to go live." % (counts["approved"], "" if counts["approved"] == 1 else "s"))
    if counts.get("in_production", 0) or counts.get("planned", 0):
        lines.append("%d in production, %d still planned." % (counts.get("in_production", 0), counts.get("planned", 0)))
    return lines[:3]


def build(ws, slug, brand, demo, workflow_url):
    cal_path = ws / "02-content-plan" / ("%s-content-calendar.json" % slug)
    cal = json.loads(cal_path.read_text(encoding="utf-8")) if cal_path.exists() else {"posts": []}
    delivery = ws / "04-delivery" / ("%s-client-delivery.md" % slug)
    approved = delivery.exists() and "APPROVED" in delivery.read_text(encoding="utf-8", errors="ignore")[:900].split("---")[0]
    plog = parse_log(ws / "04-delivery" / ("%s-ig-fb-publish-log.md" % slug))
    need_edit = (ws / "_system" / ("%s-edit-asset-profile.json" % slug)).exists()

    posts, events = [], []
    for p in cal.get("posts", []):
        pid, kind = p.get("id"), p.get("type")
        if not pid or kind not in KINDS:
            continue
        d = "03-creatives/reel/%s/" % pid if kind == "reel" else "03-creatives/%s/" % kind   # a reel has its own folder
        brief = first(ws, d + "%s_%s_*.md" % (kind, pid))
        art, count, raw = None, 1, None
        if kind == "poster":
            art = first(ws, "03-creatives/poster/poster_%s_*.png" % pid)
        elif kind == "carousel":
            slides = sorted(glob.glob(str(ws / ("03-creatives/carousel/carousel_%s_*_slide*.png" % pid))))
            art, count = (Path(slides[0]) if slides else None), max(len(slides), 1)
        else:
            art = first(ws, d + "%s_%s_*_final.mp4" % (kind, pid)) or first(ws, d + "%s_%s_*_edit.mp4" % (kind, pid))
            raw = first(ws, d + "%s_%s_[0-9]*.mp4" % (kind, pid))
            if not art and raw and not need_edit:
                art = raw
            elif not art and raw:
                art, count = None, 1            # raw render only: still being finished
        log = plog.get(pid)
        if log and log["status"].startswith("succeeded"):
            status = "posted"
        elif art and approved:
            status = "approved"
        elif art:
            status = "ready"
        elif brief or (kind in ("reel", "story") and first(ws, d + "%s_%s_*.mp4" % (kind, pid))):
            status = "in_production"
        else:
            status = "planned"
        tags = " ".join(p.get("hashtags") or [])
        caption = "\n\n".join(x for x in (p.get("caption") or "", tags) if x)
        hook = (p.get("hook") or "").strip()
        title = (p.get("title") or p.get("theme") or hook or "%s %s" % (kind.capitalize(), pid))[:90]
        posts.append({"id": pid, "type": kind, "title": title, "date": p.get("scheduled_date"), "status": status,
                      "thumb": thumb_of(art) if art else None, "slides": count if kind == "carousel" else 1,
                      "hook": hook if hook and hook != title else "", "caption": caption,
                      "url": log["url"] if status == "posted" and log else None,
                      "_made": bool(art or raw), "_finished": bool(art)})
        if art and status != "posted":
            events.append({"t": when(art.stat().st_mtime), "text": "%s \"%s\" finished" % (kind.capitalize(), title)})
        if status == "posted" and log and log.get("t"):
            events.append({"t": log["t"], "text": "%s \"%s\" is live on Instagram" % (kind.capitalize(), title)})
    posts.sort(key=lambda x: (x["date"] or "9999", x["id"]))

    # stages, from the conductor
    st = status_json(ws, slug)
    by_id = {s["id"]: s for s in st["stages"]}
    nxt_stage = {n["stage"] for n in st.get("next", [])}
    stages = []

    def kind_tasks(label, kinds, key):
        out = []
        for k in kinds:
            mine = [p for p in posts if p["type"] == k]
            if mine:
                n = sum(1 for p in mine if p[key])
                out.append({"name": "%s (%d of %d)" % (label[k], n, len(mine)), "done": n == len(mine)})
        return out

    for sid, n, room, title, who in STAGES:
        s = by_id.get(sid)
        steps = [x for x in (s["steps"] if s else []) if x["skill"] in FRIENDLY]
        tasks = [{"name": FRIENDLY[x["skill"]], "done": x["status"] in ("done", "stale")} for x in steps]
        done_n = sum(t["done"] for t in tasks)
        detail = ""
        if sid in ("F0", "I1"):
            if tasks and done_n == len(tasks):
                state, detail = "done", "All steps finished."
            elif done_n or sid in nxt_stage:
                state, detail = "working", "%d of %d steps done." % (done_n, len(tasks))
            else:
                state, detail = "todo", "Starts when the stage before it is done."
            folder = {"F0": "01-brand", "I1": "02-content-plan"}[sid]
            newest = max((f.stat().st_mtime for f in (ws / folder).rglob("*") if f.is_file()), default=None)
            if state == "done" and newest:
                d = datetime.datetime.fromtimestamp(newest)
                detail = "Finished %s." % d.strftime("%#d %b" if os.name == "nt" else "%-d %b")
                events.append({"t": when(newest), "text": {"F0": "Brand rulebook finished", "I1": "Content calendar ready"}[sid]})
        elif sid == "I2":
            tasks = kind_tasks({"poster": "Posters", "carousel": "Carousels", "reel": "Reels", "story": "Stories"}, KINDS, "_made")
            made = sum(1 for p in posts if p["_made"])
            if posts and made == len(posts):
                state, detail = "done", "Every design and image is made."
            elif made or any(p["status"] == "in_production" for p in posts):
                state, detail = "working", "%d of %d creatives made." % (made, len(posts))
            else:
                state, detail = "todo", "Starts once the plan is ready."
        elif sid == "S2":
            tasks = kind_tasks({"reel": "Reels edited", "story": "Stories edited"}, ("reel", "story"), "_finished")
            video = [p for p in posts if p["type"] in ("reel", "story")]
            fin = sum(1 for p in video if p["_finished"])
            if not video:
                state, detail = "optional", "Used when you send us your own footage."
            elif fin == len(video):
                state, detail = "done", "Voiceover, captions and sound are finished."
            elif fin or any(p["_made"] for p in video):
                state, detail = "working", "%d of %d videos finished." % (fin, len(video))
            else:
                state, detail = "todo", "Starts when the videos are made."
        elif sid == "I3":
            posted = sum(1 for p in posts if p["status"] == "posted")
            tasks = [{"name": "Review pack prepared", "done": delivery.exists()},
                     {"name": "Your approval", "done": approved},
                     {"name": "Posted and checked live (%d of %d)" % (posted, len(posts)), "done": bool(posts) and posted == len(posts)}]
            if posts and posted == len(posts):
                state, detail = "done", "Every post is live and checked."
            elif any(p["status"] == "ready" for p in posts) and not approved:
                state, detail = "waiting", "We need your approval before anything is posted."
            elif posted or approved:
                state, detail = "working", "%d of %d posts live." % (posted, len(posts))
            elif delivery.exists():
                state, detail = "waiting", "Your review pack is ready."
            else:
                state, detail = "todo", "Starts when the creatives are ready."
        else:  # E: results, after the posts have run
            insights = list((ws / "_system" / "logs").glob("*-insights-log.md")) if (ws / "_system" / "logs").is_dir() else []
            all_live = bool(posts) and all(p["status"] == "posted" for p in posts)
            tasks = [{"name": "Results report", "done": bool(insights)}, {"name": "Ideas for next month", "done": bool(insights)}]
            if insights:
                state, detail = "done", "This month's results are in."
            elif all_live:
                state, detail = "working", "Collecting results from your posts."
            else:
                state, detail = "todo", "Starts once your posts have been live for a couple of weeks."
        nposts = len(posts)
        if sid in ("F0", "I1"):
            stats = [S("Steps done", done_n, len(tasks), "one-time setup" if sid == "F0" else "this month", "brand and plan files")]
        elif sid == "I2":
            stats = [S("Creatives made", sum(1 for p in posts if p["_made"]), nposts, source="creatives folder")]
            for k, lab in (("poster", "Posters"), ("carousel", "Carousels"), ("reel", "Reels"), ("story", "Stories")):
                mine = [p for p in posts if p["type"] == k]
                if mine:
                    stats.append(S(lab, sum(1 for p in mine if p["_made"]), len(mine), source="creatives folder"))
        elif sid == "S2":
            video = [p for p in posts if p["type"] in ("reel", "story")]
            stats = [S("Videos finished", sum(1 for p in video if p["_finished"]), len(video), source="creatives folder")]
            for k, lab in (("reel", "Reels edited"), ("story", "Stories edited")):
                mine = [p for p in video if p["type"] == k]
                if mine:
                    stats.append(S(lab, sum(1 for p in mine if p["_finished"]), len(mine), source="creatives folder"))
        elif sid == "I3":
            stats = [S("Posts live", sum(1 for p in posts if p["status"] == "posted"), nposts, source="publish log"),
                     S("Approved, not yet posted", sum(1 for p in posts if p["status"] == "approved"), None, source="delivery approval"),
                     S("Waiting for your review", sum(1 for p in posts if p["status"] == "ready"), None, source="delivery approval")]
        else:
            stats = [S("Results reports", 1 if tasks and tasks[0]["done"] else 0, 1, "after launch", "results log")]
        stages.append({"id": sid, "n": n, "room": room.upper(), "title": title, "employee": who, "state": state,
                       "detail": detail, "tasks": tasks, "stats": stats})
    if delivery.exists():
        events.append({"t": when(delivery.stat().st_mtime), "text": "Your approval was recorded" if approved else "Review pack prepared for you"})
    events.sort(key=lambda e: e["t"], reverse=True)

    for p in posts:
        p.pop("_made", None)
        p.pop("_finished", None)
    counts = {k: sum(1 for p in posts if p["status"] == k) for k in ("posted", "approved", "ready", "in_production", "planned")}
    src = {"posted": "publish log", "approved": "delivery approval", "ready": "delivery approval", "in_production": "creatives folder", "planned": "content calendar"}
    lab = {"posted": "Posted", "approved": "Approved, scheduled", "ready": "Ready for your review", "in_production": "In production", "planned": "Planned"}
    numbers = [{"key": k, "label": lab[k], "value": counts[k], "period": "this month", "source": src[k]} for k in counts]
    now = datetime.datetime.now()
    return {"brand": brand, "synced_at": now.isoformat(timespec="seconds"), "numbers": numbers, "summary": history_and_summary(ws, counts),
            "updated": now.strftime("%d %b %Y, %H:%M").lstrip("0"), "demo": demo,
            "workflow_url": workflow_url, "team": [{"name": n, "role": r, "img": portrait(n)} for n, r in TEAM], "stages": stages, "posts": posts, "events": events[:10]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--slug")
    ap.add_argument("--brand-name")
    ap.add_argument("--workflow-url")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--brand-from", help="read colours, fonts and logo from this other client folder (for a demo)")
    ap.add_argument("--theme", choices=("auto", "light", "dark"), default="auto", help="auto = light when the brand has a light paper colour")
    ap.add_argument("--no-logo", action="store_true")
    ap.add_argument("--out", default="client-view.html")
    ap.add_argument("--out-dir", help="write index.html AND data.json here (the page re-reads data.json every minute when served)")
    a = ap.parse_args()
    ws = Path(a.workspace).resolve()
    if not ws.is_dir():
        die("not a folder: %s" % ws)
    slug = a.slug or re.sub(r"[^a-z0-9]+", "-", ws.name.lower()).strip("-")
    brand = a.brand_name
    if not brand:
        rj = ws / "_system" / "routine.json"
        if rj.exists():
            brand = json.loads(rj.read_text(encoding="utf-8")).get("brand_name")
    brand = brand or ws.name
    data = build(ws, slug, brand, a.demo, a.workflow_url)
    bt = brand_theme.brand_block(Path(a.brand_from) if a.brand_from else ws, a.theme, not a.no_logo)
    data["logo"] = bt["logo"]
    data["palette"] = bt["palette"]
    tpl = (HERE / "client_view_template.html").read_text(encoding="utf-8").replace("__FONTS__", bt["fonts"]).replace("__BRAND_CSS__", bt["css"])
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    title = ("%s Live Board" % brand).replace("<", "").replace(">", "")
    page = tpl.replace("__TITLE__", title).replace("__DATA__", payload)
    if a.out_dir:                                   # served mode: page + data.json side by side; the page re-reads data.json every minute
        od = Path(a.out_dir)
        od.mkdir(parents=True, exist_ok=True)
        tmp = od / "data.json.tmp"
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        tmp.replace(od / "data.json")               # swap in whole, so a viewer never reads half a file
        (od / "index.html").write_text(page, encoding="utf-8")
        a.out = str(od / "index.html")
    else:
        Path(a.out).write_text(page, encoding="utf-8")
    c = {}
    for p in data["posts"]:
        c[p["status"]] = c.get(p["status"], 0) + 1
    print("look: %s%s%s" % (bt["mode"], "  +logo" if bt["logo"] else "", ("  notes: " + "; ".join(bt["notes"])) if bt["notes"] else ""))
    print("wrote %s  (%d KB)  posts: %s  stages: %s" % (a.out, Path(a.out).stat().st_size // 1024, c or "none",
                                                          ", ".join("%s=%s" % (s["id"], s["state"]) for s in data["stages"])))


if __name__ == "__main__":
    main()
