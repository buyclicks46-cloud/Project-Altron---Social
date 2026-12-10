"""Composite a brand's real logo file onto a finished video as a persistent watermark, deterministically.

Why this exists (2026-09-22): reel-director/story-director forbid the generative model from ever
drawing a logo into a frame (S14) — a model can't hold a static mark consistent across motion or
across 5 independently-generated scenes, so reels/stories have shipped with no logo anywhere at all.
This closes that gap the same way stamp_logo.py does for static images: composite the real logo PNG
in at an exact, fixed position, for the assembled video's full duration.

Usage:
  python stamp_logo_video.py <video.mp4> <logo_png> --x-pct <x> --y-pct <y> --w-pct <w> [--out <path>]

Same coordinate contract as stamp_logo.py: x_pct/y_pct = top-left corner as a fraction of frame
width/height (0-1); w_pct = logo width as a fraction of frame width (0-1), height follows the logo's
own aspect ratio. Requires ffmpeg + ffprobe on PATH.

Unlike the poster/carousel zone (composition-derived, varies per creative), the video zone is a
FIXED position for a given brand's reels/stories — finding guaranteed-clear space across 5 scenes
of motion isn't tractable the way it is for one static frame, so this uses one small corner watermark
consistently, positioned inside the storyboard's own safe content zone.
"""
import argparse
import subprocess
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import logo_alpha  # noqa: E402


def probe_size(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    w, h = r.stdout.strip().split(",")[:2]
    return int(w), int(h)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("video")
    p.add_argument("logo_png")
    p.add_argument("--x-pct", type=float, required=True)
    p.add_argument("--y-pct", type=float, required=True)
    p.add_argument("--w-pct", type=float, required=True)
    p.add_argument("--out", default=None)
    p.add_argument("--logo-mode", default="auto", choices=logo_alpha.MODES,
                   help="auto: transparent as-is, solid-background logo as a badge tile; badge; knockout (see logo_alpha.py)")
    a = p.parse_args()

    video_path = Path(a.video)
    logo_path = Path(a.logo_png)
    if not video_path.exists():
        sys.exit(f"video not found: {video_path}")
    if not logo_path.exists():
        sys.exit(f"logo not found: {logo_path}")
    if not (__import__("shutil").which("ffmpeg") and __import__("shutil").which("ffprobe")):
        sys.exit("ffmpeg/ffprobe not on PATH")

    logo, note = logo_alpha.prepare(logo_path, a.logo_mode)
    print(f"logo: {note}", file=sys.stderr)
    # ffmpeg reads the logo from disk, so hand it the prepared (possibly keyed-out) version
    prepared = Path(__import__("tempfile").gettempdir()) / f"stamp_logo_{logo_path.stem}.png"
    logo.save(prepared)

    video_w, video_h = probe_size(video_path)
    target_w = max(1, round(video_w * a.w_pct))
    target_h = max(1, round(logo.height * (target_w / logo.width)))
    x = round(video_w * a.x_pct)
    y = round(video_h * a.y_pct)

    out_path = Path(a.out) if a.out else video_path.with_name(video_path.stem + "_logo" + video_path.suffix)
    # shortest=1 is an overlay-filter option, not the global -shortest flag: with a -loop 1 image
    # input (infinite by design), only the per-filter option stops the graph at the main video's own
    # length. The global flag only trims between multiple *mapped output* streams, so alone it never
    # terminates this graph — that combination hangs ffmpeg indefinitely (found the hard way).
    filt = f"[1:v]scale={target_w}:{target_h}[logo];[0:v][logo]overlay=x={x}:y={y}:shortest=1[out]"
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(video_path), "-loop", "1", "-i", str(prepared),
           "-filter_complex", filt, "-map", "[out]", "-map", "0:a?", "-c:a", "copy",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out_path)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        sys.exit(f"ffmpeg failed:\n{r.stderr[-1500:]}")
    print(str(out_path))


if __name__ == "__main__":
    main()
