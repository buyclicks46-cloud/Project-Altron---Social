"""Find the real cut points in a rough cut (including same-framing jump cuts).

Usage: python find_cuts.py <source.mp4> [--track src/track.json] [--z 6]
A jump cut on a locked talking-head shot barely changes the scene, so scene detection misses it.
Instead: per-frame mean absolute difference (64×114 grey), compared to its local median; a spike
much larger than the neighbours (robust z-score > z) is a cut. Head-track jumps (if track.json is
given) confirm it. Prints `t_seconds score` per cut and a JSON list on the last line.
"""
import argparse
import json
import subprocess

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--track", default=None)
    ap.add_argument("--z", type=float, default=6.0)
    a = ap.parse_args()
    out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                   "stream=r_frame_rate", "-of", "csv=p=0", a.video]).decode().strip()
    num, den = out.split("/")
    fps = float(num) / float(den)
    w, h = 64, 114
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", a.video, "-vf", f"scale={w}:{h}",
                                   "-f", "rawvideo", "-pix_fmt", "gray", "-"])
    fr = np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)
    d = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))
    d = np.concatenate([[0], d])
    k = 15
    pad = np.pad(d, k, mode="edge")
    med = np.array([np.median(pad[i:i + 2 * k + 1]) for i in range(len(d))])
    mad = np.array([np.median(np.abs(pad[i:i + 2 * k + 1] - med[i])) for i in range(len(d))]) + 0.15
    z = (d - med) / mad
    head = None
    if a.track:
        tr = json.load(open(a.track))
        hx = np.array([p["x"] for p in tr])
        head = np.abs(np.diff(hx, prepend=hx[0]))
    cuts = []
    for i in range(1, len(d) - 1):
        if z[i] > a.z and d[i] >= d[i - 1] and d[i] >= d[i + 1]:
            if cuts and i - cuts[-1][0] < fps * 0.4:
                continue
            cuts.append((i, float(z[i])))
    res = []
    for i, s in cuts:
        hj = f" headjump {head[i]*1000:.1f}" if head is not None and i < len(head) else ""
        print(f"{i / fps:6.2f}s  z={s:5.1f}  diff={d[i]:.1f}{hj}")
        res.append(round(i / fps, 2))
    print(json.dumps(res))


if __name__ == "__main__":
    main()
