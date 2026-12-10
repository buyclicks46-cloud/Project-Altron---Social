"""Fast graphics pass: decode with ffmpeg, alpha-blend each timed PNG into only its own patch, encode with ffmpeg.
  python fast_overlay.py <compose_plan.json>     (same plan format as finish.py compose 'images'; no audio, no LUT)"""
import json, subprocess, sys, pathlib
import numpy as np
from PIL import Image

plan = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
src, out = plan["input"], plan["output"]
W, H, FPS = 1080, 1920, 30
items = []
for it in plan["images"]:
    im = np.asarray(Image.open(it["png"]).convert("RGBA"), dtype=np.float32)
    x, y = it["x"], it["y"]; h, w = im.shape[:2]
    items.append({"rgb": im[..., :3], "a": im[..., 3:4] / 255.0, "x": x, "y": y, "h": h, "w": w,
                  "t0": it["at"], "t1": it["at"] + it["dur"], "fade": it.get("fade_s", 0.15)})

dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out],
                       stdin=subprocess.PIPE)
n, size = 0, W * H * 3
while True:
    buf = dec.stdout.read(size)
    if len(buf) < size:
        break
    frame = np.frombuffer(buf, dtype=np.uint8).reshape(H, W, 3)
    t = n / FPS
    live = [i for i in items if i["t0"] <= t < i["t1"]]
    if live:
        frame = frame.copy()
        for i in live:
            k = min(1.0, (t - i["t0"]) / i["fade"], (i["t1"] - t) / i["fade"]) if i["fade"] > 0 else 1.0
            k = max(0.0, k)
            y0, x0 = i["y"], i["x"]; y1, x1 = min(H, y0 + i["h"]), min(W, x0 + i["w"])
            a = i["a"][: y1 - y0, : x1 - x0] * k
            patch = frame[y0:y1, x0:x1].astype(np.float32)
            frame[y0:y1, x0:x1] = (patch * (1 - a) + i["rgb"][: y1 - y0, : x1 - x0] * a).astype(np.uint8)
    enc.stdin.write(frame.tobytes()); n += 1
enc.stdin.close(); enc.wait(); dec.wait()
print("frames", n, "->", out, "exit", enc.returncode)
