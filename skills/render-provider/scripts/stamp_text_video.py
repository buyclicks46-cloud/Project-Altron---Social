"""Set the exact copy on a finished VIDEO (story, or any clip) in the brand's real font files (video sibling of stamp_text.py / stamp_logo_video.py).
The model draws no text; this script builds a transparent text layer per timing window with stamp_text.py and overlays it with ffmpeg.

Usage:  python stamp_text_video.py <video.mp4> --layout <layout.json> --context <_brand_context.json> [--out <path>] [--fonts-dir <dir>]
Each text zone is the same as in stamp_text.py plus ONE timing: "frame": 1|2 (story: frame 1 = first half of the video, frame 2 = second half), or "start_s"/"end_s"; none = whole video.
Exit codes follow stamp_text.py (3 = a block did not fit, 4 = a block could not be drawn). Needs ffmpeg + ffprobe on PATH. Write to a temp name and replace: ffmpeg cannot read and write one file."""
import argparse, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser(); ap.add_argument("video"); ap.add_argument("--layout", required=True); ap.add_argument("--context"); ap.add_argument("--fonts-dir"); ap.add_argument("--out"); a = ap.parse_args()
pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", a.video], capture_output=True, text=True)
info = json.loads(pr.stdout); W, H = info["streams"][0]["width"], info["streams"][0]["height"]; D = float(info["format"]["duration"])
zones = json.loads(Path(a.layout).read_text(encoding="utf-8")).get("text_zones", [])
def window(z):
    if "start_s" in z or "end_s" in z: return (float(z.get("start_s", 0)), float(z.get("end_s", D)))
    return {1: (0.0, D / 2), 2: (D / 2, D)}.get(z.get("frame"), (0.0, D))
groups = {}
for z in zones: groups.setdefault(window(z), []).append(z)
tmp = Path(tempfile.mkdtemp(prefix="stamp_text_")); pngs = []; code = 0
for i, (win, zs) in enumerate(groups.items()):
    lay = tmp / f"l{i}.json"; lay.write_text(json.dumps({"text_zones": zs}, ensure_ascii=False), encoding="utf-8"); png = tmp / f"t{i}.png"
    cmd = [sys.executable, str(HERE / "stamp_text.py"), "x", "--layout", str(lay), "--blank", f"{W}x{H}", "--out", str(png)] + (["--context", a.context] if a.context else []) + (["--fonts-dir", a.fonts_dir] if a.fonts_dir else [])
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8"); print(r.stdout, file=sys.stderr)
    if r.returncode == 4: sys.exit("a text block could not be drawn (font file missing or glyph missing); see report above")
    code = code or r.returncode; pngs.append((win, png))
out = Path(a.out) if a.out else Path(a.video).with_name(Path(a.video).stem + "_text" + Path(a.video).suffix)
if not pngs: sys.exit("layout has no text_zones")
inputs = ["-i", a.video] + sum([["-loop", "1", "-t", f"{D:.3f}", "-i", str(p)] for _, p in pngs], []); chain, last = [], "0:v"
for i, ((s, e), _) in enumerate(pngs, 1):
    chain.append(f"[{last}][{i}:v]overlay=0:0:enable='between(t,{s:.3f},{e:.3f})':format=auto[v{i}]"); last = f"v{i}"
r = subprocess.run(["ffmpeg", "-y", "-v", "error"] + inputs + ["-filter_complex", ";".join(chain), "-map", f"[{last}]", "-map", "0:a?", "-c:a", "copy", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out)], capture_output=True, text=True, encoding="utf-8", errors="replace")
if r.returncode: sys.exit("ffmpeg failed:\n" + r.stderr[-1500:])
print(str(out)); sys.exit(code)
