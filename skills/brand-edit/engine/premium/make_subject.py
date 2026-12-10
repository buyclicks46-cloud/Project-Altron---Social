"""Cut the person out of every frame -> transparent WebM used for text-behind-subject.

Usage: python make_subject.py <source.mp4> <subject.webm> [--work 540] [--smooth 0.35]
Requires: pip install rembg onnxruntime pillow numpy   (rembg downloads its model once)

Pipeline: ffmpeg decode (downscaled) -> rembg person mask -> temporal smoothing (reduces
edge flicker) -> grey matte video at full res -> ffmpeg alphamerge -> VP9 yuva420p WebM.
Runs on CPU: expect roughly 0.2-0.6 s per frame. Run it in the background.
"""
import argparse
import json
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image
from rembg import new_session, remove


def probe(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,nb_frames:format=duration", "-of", "json", path,
    ])
    j = json.loads(out)
    s = j["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    fps = float(num) / float(den)
    dur = float(j["format"]["duration"])
    return int(s["width"]), int(s["height"]), fps, dur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("out")
    ap.add_argument("--work", type=int, default=540, help="processing width (height keeps aspect)")
    ap.add_argument("--smooth", type=float, default=0.35, help="0 = none, 0.5 = strong temporal smoothing")
    ap.add_argument("--model", default="u2net_human_seg")
    a = ap.parse_args()

    W, H, fps, dur = probe(a.source)
    w2 = a.work
    h2 = int(round(H * w2 / W / 2) * 2)
    total = int(round(dur * fps))
    matte = os.path.splitext(a.out)[0] + "_matte.mp4"

    session = new_session(a.model)
    dec = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-i", a.source, "-vf", f"scale={w2}:{h2}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        stdout=subprocess.PIPE,
    )
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w2}x{h2}", "-r", f"{fps}",
         "-i", "-", "-vf", f"scale={W}:{H}:flags=bicubic,gblur=sigma=1.2", "-c:v", "libx264", "-crf", "10",
         "-pix_fmt", "yuv420p", matte],
        stdin=subprocess.PIPE,
    )

    frame_bytes = w2 * h2 * 3
    prev = None
    n = 0
    t0 = time.time()
    while True:
        buf = dec.stdout.read(frame_bytes)
        if len(buf) < frame_bytes:
            break
        img = Image.fromarray(np.frombuffer(buf, np.uint8).reshape(h2, w2, 3))
        m = remove(img, session=session, only_mask=True, post_process_mask=True)
        m = np.asarray(m.convert("L"), dtype=np.float32) / 255.0
        prev = m if prev is None else (1 - a.smooth) * m + a.smooth * prev
        enc.stdin.write((np.clip(prev, 0, 1) * 255).astype(np.uint8).tobytes())
        n += 1
        if n % 30 == 0:
            el = time.time() - t0
            print(f"{n}/{total} frames  {el:.0f}s elapsed  ~{el / n * (total - n):.0f}s left", flush=True)
    enc.stdin.close()
    enc.wait()
    dec.wait()

    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-i", a.source, "-i", matte,
        "-filter_complex", "[1:v]format=gray[m];[0:v][m]alphamerge,format=yuva420p[v]", "-map", "[v]",
        "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "28",
        "-deadline", "good", "-cpu-used", "4", "-row-mt", "1", "-auto-alt-ref", "0",
        "-g", "15",  # keyframe every 15 frames: Remotion intermittently fails "No frame found at position" seeking a sparse-keyframe alpha WebM
        "-an", a.out,
    ], check=True)
    print(f"done: {n} frames -> {a.out} (matte kept at {matte})")


if __name__ == "__main__":
    sys.exit(main())
