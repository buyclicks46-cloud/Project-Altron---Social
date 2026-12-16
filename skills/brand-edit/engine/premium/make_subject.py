# /// script
# requires-python = "==3.12.*"
# dependencies = [
#   "numpy",
#   "onnxruntime-directml; sys_platform == 'win32'",
#   "onnxruntime; sys_platform != 'win32'",
# ]
# ///
"""Cut the person out of every frame -> transparent WebM used for text-behind-subject.

Usage: uv run premium/make_subject.py <source.mp4> <subject.webm>   (from the engine folder)

Model: RobustVideoMatting mobilenetv3 (github.com/PeterL1n/RobustVideoMatting, GPL-3.0), downloaded
once (15 MB). It remembers earlier frames, so edges do not flicker. Uses the fastest of the graphics
adapters (Windows DirectML) or the processor.

Pipeline: ffmpeg decode -> RVM matte -> grey matte video -> ffmpeg alphamerge -> VP9 yuva420p WebM.
"""
import argparse
import hashlib
import json
import os
import subprocess
import time
import urllib.request

import numpy as np
import onnxruntime as ort

MODEL_URL = "https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx"
MODEL_SHA256 = "88d4531297118f595bf2fd60f6f566aec2e559393802d1f436c380f0cbbd2828"
MODEL = os.path.expanduser("~/.claude-video-skills-data/models/rvm_mobilenetv3_fp32.onnx")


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


def fetch_model():
    if os.path.exists(MODEL):
        return
    os.makedirs(os.path.dirname(MODEL), exist_ok=True)
    print("downloading the RVM model (15 MB, once)", flush=True)
    urllib.request.urlretrieve(MODEL_URL, MODEL + ".part")
    with open(MODEL + ".part", "rb") as f:
        got = hashlib.sha256(f.read()).hexdigest()
    if got != MODEL_SHA256:
        raise SystemExit(f"model download does not match the expected file (sha256 {got}); nothing was installed")
    os.replace(MODEL + ".part", MODEL)


def matte(sess, frame, rec, ratio):
    """One RGB frame -> (alpha 0..1, new memory)."""
    x = frame.transpose(2, 0, 1)[None].astype(np.float32) / 255
    pha, *rec = sess.run(["pha", "r1o", "r2o", "r3o", "r4o"],
                         {"src": x, "r1i": rec[0], "r2i": rec[1], "r3i": rec[2], "r4i": rec[3], "downsample_ratio": ratio})
    return pha[0, 0], rec


def fastest_session(h, w, ratio):
    """Time each graphics adapter and the processor on blank frames: adapter numbers differ per PC."""
    choices = [("processor", "CPUExecutionProvider")]
    if "DmlExecutionProvider" in ort.get_available_providers():
        choices += [(f"graphics adapter {i}", ("DmlExecutionProvider", {"device_id": i})) for i in range(2)]
    best = None
    blank = np.zeros((h, w, 3), np.uint8)
    for name, provider in choices:
        try:
            opts = ort.SessionOptions()
            opts.enable_mem_pattern = False  # required by DirectML
            opts.log_severity_level = 3
            sess = ort.InferenceSession(MODEL, opts, providers=[provider])
            rec = matte(sess, blank, [np.zeros((1, 1, 1, 1), np.float32)] * 4, ratio)[1]  # first run compiles
            t = time.time()
            for _ in range(3):
                rec = matte(sess, blank, rec, ratio)[1]
            t = (time.time() - t) / 3
        except Exception as e:  # a missing or unsupported adapter must not stop the others
            print(f"{name}: not usable ({type(e).__name__})", flush=True)
            continue
        if best is None or t < best[0]:
            best = (t, name, sess)
    if best is None:
        raise SystemExit("RVM could not run on this computer")
    print(f"running on the {best[1]} (~{best[0] * 1000:.0f} ms/frame)", flush=True)
    return best[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("out")
    a = ap.parse_args()

    W, H, fps, dur = probe(a.source)
    total = int(round(dur * fps))
    matte_path = os.path.splitext(a.out)[0] + "_matte.mp4"
    ratio = np.array([min(512 / max(W, H), 1)], np.float32)  # RVM's own rule for the internal size

    fetch_model()
    sess = fastest_session(H, W, ratio)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", a.source, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", f"{fps}",
         "-i", "-", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", matte_path],
        stdin=subprocess.PIPE,
    )

    def read():
        buf = dec.stdout.read(W * H * 3)
        return np.frombuffer(buf, np.uint8).reshape(H, W, 3) if len(buf) == W * H * 3 else None

    head = []
    while len(head) < round(2 * fps) and (f := read()) is not None:
        head.append(f)
    # Warm the memory by playing the first 2 s backwards into frame 0; without it, background objects
    # show for the first seconds of the cut-out.
    rec = [np.zeros((1, 1, 1, 1), np.float32)] * 4
    for f in reversed(head[1:]):
        rec = matte(sess, f, rec, ratio)[1]

    def frames():
        yield from head
        while (f := read()) is not None:
            yield f

    n = 0
    t0 = time.time()
    for f in frames():
        pha, rec = matte(sess, f, rec, ratio)
        # Levels on the matte: alpha under 90/255 -> clear, over 220/255 -> solid. Removes the faint smudges RVM
        # leaves beside a shoulder. shortcut: very fine hair wisps get thinner too; lower 90 if a clip loses hair.
        enc.stdin.write((np.clip((pha * 255 - 90) / 130, 0, 1) * 255).astype(np.uint8).tobytes())
        n += 1
        if n % 90 == 0:
            el = time.time() - t0
            print(f"{n}/{total} frames  {el:.0f}s elapsed  ~{el / n * max(total - n, 0):.0f}s left", flush=True)
    enc.stdin.close()
    if enc.wait() or dec.wait() or not n:
        raise SystemExit(f"matte failed after {n} frames")

    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-i", a.source, "-i", matte_path,
        "-filter_complex", "[1:v]format=gray[m];[0:v][m]alphamerge,format=yuva420p[v]", "-map", "[v]",
        "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "28",
        "-deadline", "good", "-cpu-used", "4", "-row-mt", "1", "-auto-alt-ref", "0",
        "-g", "15",  # keyframe every 15 frames: Remotion intermittently fails "No frame found at position" seeking a sparse-keyframe alpha WebM
        "-an", a.out,
    ], check=True)
    print(f"done: {n} frames -> {a.out} (matte kept at {matte_path})")


if __name__ == "__main__":
    main()
