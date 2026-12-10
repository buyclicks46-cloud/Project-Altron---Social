"""Fetch the owner's reference reels for /video-style.

Usage: python fetch_reels.py <workspace> <links.txt> [--yt-dlp PATH]

links.txt: one reel URL, local video file or FOLDER of videos per line (blank lines and # comments ignored; a folder counts as every video in it).
Writes 01-brand/style-references/video/_source/{NN}.mp4 and _source/sources.json.
No login, no cookies: a reel that needs a login fails and is listed, never worked around.
An NN.mp4 already in _source is kept (re-runs do not download again); numbers follow the order of links.txt; on a re-run a
known video keeps its number and a new one gets the next free number, so videos dropped into the folder later never renumber the studied ones.
Exit 0 = at least one reel ready, 2 = none.

--vdir DIR (any script): work in DIR instead of 01-brand/style-references/video, for a one-off study of one reel
(fastlane "another reel's style"). DIR must be inside the workspace; the brand's approved style is never touched.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}
YTDLP_CANDIDATES = [os.environ.get("YTDLP"), shutil.which("yt-dlp")]


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True)
    j = json.loads(out.stdout or "{}")
    s = (j.get("streams") or [{}])[0]
    return {"duration": round(float((j.get("format") or {}).get("duration") or 0), 2),
            "w": s.get("width"), "h": s.get("height")}


def sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def expand(lines):
    """links.txt lines -> one source each: a folder becomes its videos (all levels), oldest name order."""
    out = []
    for ln in lines:
        out += sorted(p.as_posix() for p in Path(ln).rglob("*") if p.suffix.lower() in VIDEO_EXT) if not ln.startswith("http") and Path(ln).is_dir() else [ln]
    return list(dict.fromkeys(out))


def number(sources, before, on_disk):
    """[(n, source)]: first run = list order; later = the number it had, new ones after the highest number ever used."""
    if not before:
        return list(enumerate(sources, 1))
    nxt, out = max([*before.values(), *on_disk]) + 1, []
    for s in sources:
        if s in before:
            out.append((before[s], s))
        else:
            out.append((nxt, s))
            nxt += 1
    return out


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        for n in ("b.mp4", "a.MOV", "notes.txt"):
            (Path(t) / n).write_bytes(b"x")
        assert [Path(p).name for p in expand([t, "https://x/1", t])] == ["a.MOV", "b.mp4", "1"]
    assert number(["x", "y"], {}, []) == [(1, "x"), (2, "y")]
    assert number(["new", "x", "y"], {"x": 1, "y": 2}, [1, 2, 3]) == [(4, "new"), (1, "x"), (2, "y")]
    print("fetch_reels selftest ok")


def main():
    a = sys.argv[1:]
    if a == ["selftest"]:
        return selftest()
    if len(a) < 2:
        sys.exit(__doc__)
    ws, links_file = Path(a[0]), Path(a[1])
    ytdlp = a[a.index("--yt-dlp") + 1] if "--yt-dlp" in a else next((c for c in YTDLP_CANDIDATES if c and Path(c).exists()), None)
    links = expand([ln.strip() for ln in links_file.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.strip().startswith("#")])
    out = (Path(sys.argv[sys.argv.index("--vdir") + 1]) if "--vdir" in sys.argv else ws / "01-brand" / "style-references" / "video") / "_source"  # --vdir: a one-off style study (fastlane), outside the brand style
    out.mkdir(parents=True, exist_ok=True)

    old = json.loads((out / "sources.json").read_text(encoding="utf-8"))["reels"] if (out / "sources.json").exists() else []
    rows = []
    for n, src in number(links, {r["source"]: r["n"] for r in old}, [int(p.stem) for p in out.glob("*.mp4") if p.stem.isdigit()]):
        dest = out / f"{n:02d}.mp4"
        row = {"n": n, "source": src, "file": None, "status": "failed", "error": None}
        try:
            if dest.exists():
                row["note"] = "already in _source, kept"
            elif Path(src).suffix.lower() in VIDEO_EXT and Path(src).exists():
                shutil.copyfile(src, dest)
            elif src.startswith(("http://", "https://")):
                if not ytdlp:
                    row["error"] = "yt-dlp not found (set YTDLP or pass --yt-dlp)"
                else:
                    p = subprocess.run([ytdlp, "--no-playlist", "--no-progress", "-f", "b[ext=mp4]/bv*+ba/b",
                                        "--merge-output-format", "mp4", "-o", str(dest), src],
                                       capture_output=True, text=True, errors="replace", timeout=300)
                    if p.returncode != 0 or not dest.exists():
                        row["error"] = (p.stderr.strip().splitlines() or ["download failed"])[-1][:300]
            else:
                row["error"] = "not a link and not a video file on disk"
            if dest.exists():
                row.update(file=dest.relative_to(ws).as_posix(), sha1=sha1(dest), status="ok", **probe(dest))
        except subprocess.TimeoutExpired:
            row["error"] = "download timed out after 300 s"
        rows.append(row)

    (out / "sources.json").write_text(json.dumps({"fetched": time.strftime("%Y-%m-%d %H:%M"), "reels": rows},
                                                 indent=1, ensure_ascii=False), encoding="utf-8")
    ok = [r for r in rows if r["status"] == "ok"]
    print(f"reels ready: {len(ok)} of {len(rows)}  ->  {out}")
    for r in rows:
        if r["status"] != "ok":
            print(f"  FAILED {r['n']:02d}: {r['source']}  ({r['error']})")
    if len(ok) < len(rows):
        print("For a failed reel: save it by hand as _source/NN.mp4 (same number) and run again.")
    sys.exit(0 if ok else 2)


if __name__ == "__main__":
    main()
