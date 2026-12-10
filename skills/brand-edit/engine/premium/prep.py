"""Normalize any input video to a constant-frame-rate H.264 master.

Usage: python prep.py <input> <output.mp4> [--aspect 9:16|16:9] [--fps 30] [--start S] [--end E]
  --aspect 9:16 (default) -> 1080x1920 reel; 16:9 -> 1920x1080 YouTube.
  The input is scaled to fill and centre-cropped; rotation metadata (iPhone) is applied.
  --fps: keep the camera's native rate when possible (25 stays 25) to avoid judder.
Prints JSON: {"duration": s, "width": W, "height": H, "fps": F}
"""
import argparse
import json
import subprocess


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--aspect", default="9:16", choices=["9:16", "16:9"])
    ap.add_argument("--start", type=float, default=None)
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--fps", type=int, default=30)
    a = ap.parse_args()
    W, H = (1080, 1920) if a.aspect == "9:16" else (1920, 1080)

    cmd = ["ffmpeg", "-v", "error", "-y"]
    if a.start is not None:
        cmd += ["-ss", str(a.start)]
    if a.end is not None:
        cmd += ["-to", str(a.end)]
    cmd += [
        "-i", a.input, "-map", "0:v:0", "-map", "0:a:0?",
        "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={a.fps},setsar=1",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart", a.output,
    ]
    subprocess.run(cmd, check=True)
    dur = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.output,
    ]).decode().strip())
    print(json.dumps({"duration": round(dur, 3), "width": W, "height": H, "fps": a.fps}))


if __name__ == "__main__":
    main()
