"""Head tracking from the person matte (made by make_subject.py).

Usage: python track_head.py <subject_matte.mp4> <src/track.json> [--smooth 7]
Writes per-frame head data, normalised 0..1 to the frame:
  [{"x": head-centre x, "y": head-centre y, "top": top of hair, "w": head width}, ...]
The template uses it to (a) keep the camera zoom centred on the face (shots with
"follow": true) and (b) make elements with "track": true move with the head.
Method: in each matte frame, find the top-most row of the person, take a band below it about
one head tall, and measure that band's centre and width. A centred moving average removes jitter.
"""
import argparse
import json
import subprocess

import numpy as np


def probe(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", path,
    ])
    s = json.loads(out)["streams"][0]
    return int(s["width"]), int(s["height"])


def smooth(arr, k):
    if k <= 1 or len(arr) < 3:
        return arr
    pad = k // 2
    a = np.pad(np.asarray(arr, dtype=np.float64), (pad, pad), mode="edge")
    return np.convolve(a, np.ones(k) / k, mode="valid")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("matte")
    ap.add_argument("out")
    ap.add_argument("--smooth", type=int, default=7)
    a = ap.parse_args()

    W, H = probe(a.matte)
    w = 320
    h = int(round(H * w / W / 2) * 2)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", a.matte, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    xs, ys, tops, ws = [], [], [], []
    last = (0.5, 0.35, 0.2, 0.12)
    while True:
        buf = dec.stdout.read(w * h)
        if len(buf) < w * h:
            break
        m = np.frombuffer(buf, np.uint8).reshape(h, w) > 128
        rows = m.sum(axis=1)
        filled = np.where(rows > max(3, 0.015 * w))[0]
        if len(filled) == 0:
            x, y, top, hw = last
        else:
            t = filled[0]
            band_h = max(4, int(0.16 * h))  # roughly one head tall in a seated/standing framing
            band = m[t:t + band_h]
            cols = np.where(band.any(axis=0))[0]
            colsum = band.sum(axis=0)
            cx = float((colsum * np.arange(w)).sum() / max(1, colsum.sum()))
            hw = (cols[-1] - cols[0] + 1) / w if len(cols) else last[3]
            x, y, top = cx / w, (t + band_h * 0.55) / h, t / h
            hw = min(hw, 0.45)
        last = (x, y, top, hw)
        xs.append(x); ys.append(y); tops.append(top); ws.append(hw)
    dec.wait()
    xs, ys, tops, ws = (smooth(v, a.smooth) for v in (xs, ys, tops, ws))
    data = [{"x": round(float(x), 4), "y": round(float(y), 4), "top": round(float(t), 4), "w": round(float(q), 4)}
            for x, y, t, q in zip(xs, ys, tops, ws)]
    json.dump(data, open(a.out, "w"), separators=(",", ":"))
    print(f"{len(data)} frames tracked -> {a.out}; head x {min(xs):.3f}-{max(xs):.3f}, top {min(tops):.3f}-{max(tops):.3f}")


if __name__ == "__main__":
    main()
