"""Trend radar for the brand-dashboard: which of the brand's topics is the news talking about today? (owner, 2026-12-18,
idea from the 'Build your own AI content factory' guide, room 1).

    python trend_radar.py --workspace <client> [--topics "a, b, c"] [--region IN]   fetch, score, save
    python trend_radar.py test                                                       self-check, no network

Topics: --topics saves them to _system/dashboard/trend-topics.json for next time; without it that file is read.
Source: Google News RSS (free, no key, nothing about the client is sent, only the topic words).
Score out of 100, no AI guess inside it, only things anyone can check:
  40 how many stories in the last 24 h · 35 how fast it grows against the 24 h before · 25 how many different sites.
Writes _system/logs/{slug}-trends-YYYY-MM-DD.json; sync_workflow.py shows the newest file on the dashboard.
"""
import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

FEED = "https://news.google.com/rss/search?hl=en-{r}&gl={r}&ceid={r}:en&q="


def score(today, before, sites, capped):
    """Points out of 100 from counts only. capped: Google sends at most 100 stories, so a huge topic has no fair 'before'."""
    stories = min(40, today * 40 / 30)                          # 30+ stories in a day = full points
    speed = 35 if capped else min(35, max(0.0, (today / max(before, 1) - 0.5) * 35 / 1.5))  # 2x yesterday or more = full points
    spread = min(25, sites * 25 / 15)                            # 15+ different sites = full points
    return round(stories + speed + spread)


def fetch(topic, region):
    q = urllib.parse.quote('"%s" when:2d' % topic)
    req = urllib.request.Request(FEED.format(r=region) + q, headers={"User-Agent": "brand-dashboard trend radar"})
    xml = urllib.request.urlopen(req, timeout=20).read()
    items = list(ET.fromstring(xml).iter("item"))
    now = datetime.now(timezone.utc)
    today = before = 0
    sites, top, link = set(), "", ""
    for it in items:
        try:
            hours = (now - parsedate_to_datetime(it.findtext("pubDate"))).total_seconds() / 3600
        except (TypeError, ValueError):
            continue
        if hours <= 24:
            today += 1
            sites.add((it.findtext("source") or "").strip())
            if not top:
                top, link = it.findtext("title") or "", it.findtext("link") or ""
        elif hours <= 48:
            before += 1
    capped = len(items) > 95
    return {"topic": topic, "score": score(today, before, len(sites - {""}), capped), "stories_24h": today, "stories_before": before,
            "sites": len(sites - {""}), "speed": "100+, very busy" if capped else "%.1fx yesterday" % (today / max(before, 1)),
            "top_story": re.sub(r"\s+", " ", top)[:120], "link": link}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--topics")
    ap.add_argument("--region", default="IN")
    ap.add_argument("--slug")
    a = ap.parse_args()
    ws = Path(a.workspace)
    tf = ws / "_system" / "dashboard" / "trend-topics.json"
    if a.topics:
        topics = [t.strip() for t in a.topics.split(",") if t.strip()]
        tf.parent.mkdir(parents=True, exist_ok=True)
        tf.write_text(json.dumps({"topics": topics, "region": a.region}, indent=1), encoding="utf-8")
    elif tf.exists():
        topics = json.loads(tf.read_text(encoding="utf-8")).get("topics") or []
    else:
        print("FAIL: no topics. Run once with --topics \"topic one, topic two\" (the brand's own subjects).")
        return 2
    slug = a.slug or re.sub(r"[^a-z0-9]+", "-", ws.name.lower()).strip("-")
    rows, failed = [], []
    for t in topics[:12]:
        try:
            rows.append(fetch(t, a.region))
        except Exception as e:  # one topic failing never stops the others
            failed.append({"topic": t, "error": type(e).__name__})
    rows.sort(key=lambda r: -r["score"])
    out = ws / "_system" / "logs" / ("%s-trends-%s.json" % (slug, datetime.now().date().isoformat()))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"checked_at": datetime.now().replace(microsecond=0).isoformat(), "region": a.region, "source": "Google News RSS",
                               "topics": rows, "failed": failed}, indent=1, ensure_ascii=False), encoding="utf-8")
    for r in rows:
        print("%3d  %-24s %3d stories today  %-16s %s" % (r["score"], r["topic"][:24], r["stories_24h"], r["speed"], r["top_story"][:60]))
    for f in failed:
        print("     %-24s could not fetch (%s)" % (f["topic"][:24], f["error"]))
    print("wrote", out)
    return 0 if rows else 1


def test():
    assert score(0, 0, 0, False) == 0
    assert score(30, 15, 15, False) == 100
    assert score(10, 10, 5, False) < score(20, 5, 10, False)
    assert score(100, 0, 20, True) == 100
    print("PASS trend radar self-check")
    return 0


if __name__ == "__main__":
    sys.exit(test() if sys.argv[1:2] == ["test"] else main())
