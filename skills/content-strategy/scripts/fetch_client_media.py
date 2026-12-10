"""Download the sampled images and reels of the client's own posts, so the session can WATCH them (/content-strategy STEP 1 step 3c).

Usage: python fetch_client_media.py <workspace> [--envelope FILE] [--all-images] [--dry-run] [--selftest]

Run it right after the social.profile_posts scrape, in the same session: Instagram media links expire
(reel video about 1.5 days, images about 4 days).
Reads the newest <workspace>/_system/scrape/social.profile_posts/*.json (or --envelope).
Writes <workspace>/02-content-plan/_research/client-media/: each sampled image, every carousel slide, each reel's cover,
video, separate audio file (when the scrape has one) and an 8-frame sheet, plus media-index.json.
Sample: the top 3 posts by likes+comments (ties included, zero never counts as top), the 3 lowest, every carousel, every reel.
--all-images adds every image post. An expired or failed link is recorded in the index and never stops the run.
Public links only: no login, no cookies.
"""
import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

MAX_VIDEO = 60 * 1024 * 1024
FRAMES = 8


def interactions(p):
    return (p.get("likesCount") or 0) + (p.get("commentsCount") or 0)


def kind(p):
    t, pt = (p.get("type") or "").lower(), (p.get("productType") or "").lower()
    if t == "sidecar" or pt == "carousel_container":
        return "carousel"
    if t == "video" or pt == "clips":
        return "reel"
    return "image"


def key(p):
    return p.get("shortCode") or p.get("id")


def sample(posts, all_images=False):
    """-> {post key: reason}"""
    out = {}
    desc = sorted(posts, key=interactions, reverse=True)
    if len(desc) >= 3 and interactions(desc[2]) > 0:
        floor = interactions(desc[2])
        for p in desc:
            if interactions(p) >= floor:
                out[key(p)] = "top"
    elif desc:  # fewer than 3 posts, or fewer than 3 with any interaction: take only those that have some
        for p in desc[:3]:
            if interactions(p) > 0:
                out[key(p)] = "top"
    newest_first = sorted(posts, key=lambda p: p.get("timestamp") or "", reverse=True)
    for p in sorted(newest_first, key=interactions)[:3]:   # stable: equal interactions keep newest first
        out.setdefault(key(p), "lowest")
    for p in posts:
        k = kind(p)
        if k in ("carousel", "reel"):
            out[key(p)] = k if key(p) not in out else out[key(p)] + "+" + k
        elif all_images:
            out.setdefault(key(p), "image")
    return out


def fetch(url, dest, limit=None):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read(limit + 1) if limit else r.read()
    except urllib.error.HTTPError as e:
        return "expired" if e.code in (403, 404, 410) else "error: HTTP %s" % e.code
    except (urllib.error.URLError, TimeoutError) as e:
        return "error: %s" % e
    if limit and len(data) > limit:
        return "skipped: larger than %d MB" % (limit // 1048576)
    dest.write_bytes(data)
    return "ok"


def sheet(video, dur, out):
    from PIL import Image, ImageDraw
    frames = []
    for i in range(FRAMES):
        t = dur * (i + 0.5) / FRAMES
        f = out.with_name("%s_f%d.jpg" % (out.stem, i))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.2f" % t, "-i", str(video), "-frames:v", "1",
                        "-vf", "scale=-2:360", str(f)], check=True)
        frames.append((t, f))
    ims = [Image.open(f) for _, f in frames]
    w, h = ims[0].size
    cols = 4
    S = Image.new("RGB", (w * cols, h * 2), "white")
    for k, ((t, _), im) in enumerate(zip(frames, ims)):
        x, y = (k % cols) * w, (k // cols) * h
        S.paste(im, (x, y))
        ImageDraw.Draw(S).text((x + 4, y + 4), "%.1fs" % t, fill="yellow")
    S.save(out, quality=85)
    for im in ims:
        im.close()
    for _, f in frames:
        f.unlink()


def process(p, why, outdir, client):
    k, sc = kind(p), key(p)
    rec = {"post": sc, "kind": k, "why": why, "owner": p.get("ownerUsername"), "date": p.get("timestamp"),
           "likes": p.get("likesCount"), "comments": p.get("commentsCount"), "plays": p.get("videoPlayCount"),
           "url": p.get("url"), "caption": (p.get("caption") or "")[:200], "files": [], "status": {}}
    if k == "reel" and client and (p.get("ownerUsername") or "").lower() != client:
        rec["collab"] = True
    urls = {"image": [p.get("displayUrl")], "carousel": p.get("images") or [p.get("displayUrl")],
            "reel": [p.get("displayUrl")]}[k]
    for i, u in enumerate(x for x in urls if x):
        name = "%s-%s.jpg" % (sc, ("cover" if k == "reel" else "s%d" % (i + 1)) if k != "image" else "image")
        rec["status"][name] = fetch(u, outdir / name)
        if rec["status"][name] == "ok":
            rec["files"].append(name)
    if k == "reel" and p.get("audioUrl"):   # Instagram often serves a reel's sound as a separate file; the video file may have none
        name = "%s-audio.mp4" % sc
        rec["status"][name] = fetch(p["audioUrl"], outdir / name, MAX_VIDEO)
        if rec["status"][name] == "ok":
            rec["files"].append(name)
    if k == "reel" and p.get("videoUrl"):
        name = "%s.mp4" % sc
        rec["status"][name] = fetch(p["videoUrl"], outdir / name, MAX_VIDEO)
        if rec["status"][name] == "ok":
            rec["files"].append(name)
            if not p.get("videoDuration"):
                rec["status"]["%s-sheet.jpg" % sc] = "skipped: no videoDuration in the scrape"
            else:
                try:
                    sheet(outdir / name, float(p["videoDuration"]), outdir / ("%s-sheet.jpg" % sc))
                    rec["status"]["%s-sheet.jpg" % sc] = "ok"
                    rec["files"].append("%s-sheet.jpg" % sc)
                except (FileNotFoundError, subprocess.CalledProcessError) as e:
                    rec["status"]["%s-sheet.jpg" % sc] = "error: ffmpeg " + type(e).__name__
    return rec


def selftest():
    mk = lambda i, n, **kw: {"shortCode": "P%02d" % i, "likesCount": n, "commentsCount": 0,
                             "timestamp": "2026-11-%02d" % (i + 1), "type": "Image", "productType": "feed", **kw}
    posts = [mk(i, n) for i, n in enumerate([23, 9, 9, 9, 3, 2, 1, 0, 0, 0])]
    posts += [mk(20, 5, type="Sidecar", productType="carousel_container"), mk(21, 1, type="Video", productType="clips")]
    s = sample(posts)
    assert {k for k, v in s.items() if "top" in v} == {"P00", "P01", "P02", "P03"}, s      # the tie at 9 is kept
    assert {k for k, v in s.items() if "lowest" in v} == {"P07", "P08", "P09"}, s
    assert "P20" in s and "P21" in s and len(s) == 9, s                                    # carousel and reel always in
    assert len(sample(posts, all_images=True)) == 12
    zeros = [mk(i, 0) for i in range(6)]
    z = sample(zeros)
    assert not any("top" in v for v in z.values()) and len(z) == 3, z                      # zero never counts as top
    assert sample([]) == {}
    print("selftest ok")


def main():
    a = sys.argv[1:]
    if "--selftest" in a:
        return selftest()
    if not a:
        sys.exit(__doc__)
    ws = Path(a[0])
    env_file = Path(a[a.index("--envelope") + 1]) if "--envelope" in a else None
    if env_file is None:
        found = sorted((ws / "_system" / "scrape" / "social.profile_posts").glob("*.json"))
        if not found:
            sys.exit("no social.profile_posts scrape under %s: run the scrape first (STEP 1 step 3b)" % ws)
        env_file = found[-1]
    env = json.loads(env_file.read_text(encoding="utf-8"))
    posts = [p for p in env.get("items", []) if isinstance(p, dict) and key(p)]
    if not posts:
        sys.exit("the scrape holds no posts")
    client = str((env.get("input") or {}).get("handle") or "").lstrip("@").lower()
    chosen = sample(posts, "--all-images" in a)
    by_key = {key(p): p for p in posts}
    print("%d of %d posts sampled: %s" % (len(chosen), len(posts), ", ".join("%s(%s)" % (k, v) for k, v in chosen.items())))
    if "--dry-run" in a:
        return
    outdir = ws / "02-content-plan" / "_research" / "client-media"
    outdir.mkdir(parents=True, exist_ok=True)
    recs = [process(by_key[k], why, outdir, client) for k, why in chosen.items()]
    (outdir / "media-index.json").write_text(json.dumps(
        {"scrape": env_file.name, "fetched_at": env.get("fetched_at"), "client": client, "posts_in_scrape": len(posts),
         "sampled": len(recs), "posts": recs}, indent=1, ensure_ascii=False), encoding="utf-8")
    flat = [s for r in recs for s in r["status"].values()]
    print("files ok: %d, other: %d -> %s" % (flat.count("ok"), len(flat) - flat.count("ok"), outdir / "media-index.json"))
    for r in recs:
        for n, s in r["status"].items():
            if s != "ok":
                print("  %s: %s" % (n, s))


if __name__ == "__main__":
    main()
