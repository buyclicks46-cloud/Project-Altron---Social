"""Reel cover + caption file, made once a reel's _final.mp4 exists (owner rule 2026-11-25).

The cover background turns in a fixed order so the profile grid is never one flat colour:
primary (orange) -> deep_foundation (dark green) -> temperature_neutral (cloud white) -> primary ...
The next colour is read from the newest earlier cover in 03-creatives/reel/*/, so no state file is needed.

  python reel_cover.py <workspace> <post_id> --top "Reels keep flopping?" --big 6 \
      --lines "REEL" "FORMATS" --pill "most niches aren't using yet" --pose <pose.png>
  python reel_cover.py --selftest

Writes, next to the final cut: reel_{post_id}_{date}_cover.png (1080x1920, words inside the
3:4 centre the profile grid shows) and reel_{post_id}_{date}_caption.txt (caption + hashtags).
Then puts the cover into _final.mp4 as its first 0.3 s, so no cover is uploaded by hand (owner rule 2026-12-02).
The reel without it stays in _build/{stem}_nocover.mp4; running again swaps the cover, it never adds a second one.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from presenter_reel import Brand, hexrgb

W, H = 1080, 1920
ORDER = ["primary", "deep_foundation", "temperature_neutral"]
COVER_S, TAG = 0.3, "cover-in"


def probe(path, *args):
    return subprocess.run(["ffprobe", "-v", "error", *args, "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout.strip()


def embed(final, cover):
    """Cover = first COVER_S of the reel; picture and sound move later together. The file's comment tag says a cover is already in."""
    plain = final.parent / "_build" / final.name.replace("_final.mp4", "_nocover.mp4")
    dur = lambda f: float(probe(f, "-show_entries", "format=duration"))
    # covered already: tagged, or (older reels, no tag) exactly COVER_S longer than the saved plain reel
    covered = TAG in probe(final, "-show_entries", "format_tags=comment") or (plain.exists() and abs(dur(final) - dur(plain) - COVER_S) < 0.05)
    if not covered:   # a fresh mix: this is the new plain reel
        plain.parent.mkdir(exist_ok=True)
        shutil.copy2(final, plain)
    elif not plain.exists():
        sys.exit(f"blocked_no_plain_reel: {final} already has a cover and {plain} is gone; rebuild the final mix first")
    w, h, fps = probe(plain, "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate").split(",")[:3]
    sound = bool(probe(plain, "-select_streams", "a", "-show_entries", "stream=index"))
    norm = f"scale={w}:{h},setsar=1,fps={fps},format=yuv420p"
    graph = f"[0:v]{norm}[c];[1:v]{norm}[m];[c][m]concat=n=2:v=1:a=0[v]"
    # shortcut: the cover's 0.3 s is silent, because the music is already mixed in; mix music from 0.0 if that ever matters
    if sound:
        graph += f";[1:a]adelay={int(COVER_S * 1000)}:all=1[a]"
    tmp = final.with_name("_cover-in.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", fps, "-t", str(COVER_S), "-i", str(cover), "-i", str(plain),
                    "-filter_complex", graph, "-map", "[v]", *(["-map", "[a]", "-c:a", "aac", "-b:a", "192k"] if sound else []),
                    "-c:v", "libx264", "-crf", "16", "-metadata", f"comment={TAG}", "-movflags", "+faststart", str(tmp)], check=True)
    tmp.replace(final)


def next_bg(prev_rgb, colours):
    """colours: the ORDER palette as rgb tuples. Returns the index after the one closest to prev_rgb."""
    if prev_rgb is None:
        return 0
    near = min(range(len(colours)), key=lambda i: sum((a - b) ** 2 for a, b in zip(prev_rgb, colours[i])))
    return (near + 1) % len(colours)


def find_post(ws, post_id):
    f = ws / "02-content-plan/fastlane" / f"{post_id}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    for cal in (ws / "02-content-plan").glob("*content-calendar.json"):
        for p in json.loads(cal.read_text(encoding="utf-8")).get("posts", []):
            if p.get("id") == post_id:
                return p
    sys.exit(f"blocked_no_post: {post_id} not in 02-content-plan/fastlane or the content calendar")


def main(a):
    ws = Path(a.workspace)
    folder = ws / "03-creatives/reel" / a.post_id
    finals = sorted(folder.glob(f"reel_{a.post_id}_*_final.mp4"))
    if not finals:
        sys.exit(f"blocked_not_final: no reel_{a.post_id}_*_final.mp4 in {folder}")
    stem = finals[-1].name[: -len("_final.mp4")]
    cover, captxt = folder / f"{stem}_cover.png", folder / f"{stem}_caption.txt"

    b = Brand(ws)
    pal = json.loads((ws / "01-brand/style-references/_brand_context.json").read_text(encoding="utf-8"))["palette"]
    defaults = {"primary": "#F94D19", "deep_foundation": "#101010", "temperature_neutral": "#F4F1EE"}
    cols = [hexrgb(pal[k]["hex"]) if k in pal else hexrgb(defaults[k]) for k in ORDER]

    if a.bg:
        i = ORDER.index(a.bg)
    else:
        prev = [p for p in (ws / "03-creatives/reel").glob("*/reel_*_cover.png") if p.parent.name != a.post_id]
        prev = max(prev, key=lambda p: p.stat().st_mtime, default=None)
        i = next_bg(Image.open(prev).convert("RGB").getpixel((8, 8)) if prev else None, cols)
    bg = cols[i]
    orange, dark, white = cols
    # what reads on each page: (small text, big number, headline, pill fill, pill text)
    ink = {0: (white, dark, white, dark, white),
           1: (white, orange, white, orange, white),
           2: (dark, orange, dark, dark, white)}[i]

    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)

    def fit(text, size):
        while d.textlength(text, font=b.font(size)) > W - 120:
            size -= 6
        return b.font(size)

    def centre(y, text, f, fill):
        d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=fill)

    # all words sit inside y 240-1680: the 3:4 crop the profile grid shows
    y = 290
    if a.top:
        centre(y, a.top, fit(a.top, 68), ink[0])
    y = 360
    if a.big:
        centre(y, a.big, fit(a.big, 440), ink[1])
        y = 800
    for ln in a.lines:
        centre(y, ln, fit(ln, 180), ink[2])
        y += 170
    if a.pill:
        f = fit(a.pill, 52)
        tw = d.textlength(a.pill, font=f)
        py = y + 50
        d.rounded_rectangle(((W - tw) / 2 - 30, py, (W + tw) / 2 + 30, py + 85), 22, fill=ink[3])
        centre(py + 7, a.pill, f, ink[4])
    if a.pose:
        m = Image.open(a.pose).convert("RGBA")
        m.thumbnail((720, H - (y + 140) - 40))
        im.paste(m, ((W - m.width) // 2, H - m.height - 40), m)
    files = ws / "00-client-files"
    # brand rule: the dark logo file on the dark cover (deep_foundation), the light file elsewhere (was reversed: fl-07 cover, 2026-11-26)
    logo = next(iter(sorted(files.glob("*dark*.png" if ORDER[i] == "deep_foundation" else "*light*.png"))), None) or next(iter(sorted(files.glob("*light*.png"))), None)
    if logo:
        lg = Image.open(logo).convert("RGBA")
        lg.thumbnail((200, 90))
        im.paste(lg, (W - lg.width - 50, 252), lg)   # below the top bar, inside the 3:4 grid crop
    im.save(cover)

    post = find_post(ws, a.post_id)
    tags = " ".join(post.get("hashtags", []))
    captxt.write_text(post.get("caption", "").strip() + ("\n\n" + tags if tags else "") + "\n", encoding="utf-8")
    embed(finals[-1], cover)
    print(f"cover ({ORDER[i]}): {cover}\ncaption: {captxt}\ncover is the first {COVER_S} s of {finals[-1]}")


def selftest():
    c = [(249, 77, 25), (8, 20, 20), (244, 241, 238)]
    assert next_bg(None, c) == 0
    assert next_bg((250, 80, 30), c) == 1
    assert next_bg((10, 22, 20), c) == 2
    assert next_bg((240, 240, 240), c) == 0
    with tempfile.TemporaryDirectory() as t:
        f, png = Path(t) / "reel_x_1_final.mp4", Path(t) / "c.png"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=blue:s=108x192:r=30:d=1", "-f", "lavfi", "-i", "sine=d=1",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", str(f)], check=True)
        for colour in ("red", "lime"):   # the second run swaps the cover, the reel does not grow again
            Image.new("RGB", (108, 192), colour).save(png)
            embed(f, png)
            assert abs(float(probe(f, "-select_streams", "v", "-show_entries", "stream=duration")) - 1.3) < 0.05
        px = lambda s: subprocess.run(["ffmpeg", "-v", "error", "-ss", str(s), "-i", str(f), "-frames:v", "1", "-f", "rawvideo",
                                       "-pix_fmt", "rgb24", "-"], capture_output=True).stdout[:3]
        assert px(0)[1] > 200 and px(0.25)[1] > 200 and px(0.35)[2] > 200, "cover, then the reel"
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
        sys.exit()
    ap = argparse.ArgumentParser()
    ap.add_argument("workspace")
    ap.add_argument("post_id")
    ap.add_argument("--top", default="")
    ap.add_argument("--big", default="")
    ap.add_argument("--lines", nargs="+", default=[])
    ap.add_argument("--pill", default="")
    ap.add_argument("--pose", default="")
    ap.add_argument("--bg", choices=ORDER, help="force a colour; default = next in turn")
    main(ap.parse_args())
