"""Layer study helpers for video-style Step 4c (built 2026-11-24 from the ox8erlin study of Eligoo).

Measures three layers of the reels already broken down in <video dir>/_breakdown/NN/ (shots.json, words.json, no_vocals.wav):

  python layer_study.py cuts  <video dir> [--skip 20]   per reel: hard cuts vs flashes vs moving transitions (every cut, 30 fps, 72x128)
  python layer_study.py voice <video dir> [--skip 20]   per reel: words, words a minute, first word time, first 10 words (the hook)
  python layer_study.py bed   <video dir> [--skip 20]   per reel: how much of the time the voice-removed track carries a bed (> -50 / > -40 dB)

<video dir> = <client>/01-brand/style-references/video. --skip = reel numbers that are duplicates of another reel; --only 17-37 limits it to one creator's reels.
Cuts classify as: flash (a frame >25 grey levels brighter than both ends), move (the frames between differ from both ends by
more than 18: slide, zoom, dissolve, glitch), cut (neither). Counts only; the session still LOOKS at the frames it saves
(`--sheet out.jpg` on `cuts` writes the first 3 non-cut transitions of each reel as 9-frame strips).
Free, local: needs ffmpeg, numpy and Pillow (the video-style venv has them).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np


ONLY = None   # (low, high) reel numbers, set by --only


def reels(v, skip):
    out = []
    for d in sorted((v / "_breakdown").iterdir(), key=lambda p: int(p.name) if p.name.isdigit() else 10 ** 9):
        if d.name.isdigit() and int(d.name) not in skip and (ONLY is None or ONLY[0] <= int(d.name) <= ONLY[1]) and (d / "shots.json").exists():
            out.append(d.name)           # the folder name as is ("01"), the paths need it; --skip takes plain numbers
    return out


def cuts(v, skip, sheet):
    res, strips = {}, []
    for r in reels(v, skip):
        s = json.loads((v / f"_breakdown/{r}/shots.json").read_text(encoding="utf-8"))
        src = v / f"_source/{r}.mp4"
        if not src.exists():
            src = v / f"_source/{int(r)}.mp4"
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-vf", "scale=72:128,fps=30", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True).stdout
        fr = np.frombuffer(raw, np.uint8).reshape(-1, 128, 72, 3).astype(np.float32)
        kinds = []
        for c in [x["start"] for x in s["shots"][1:]]:
            i = int(round(c * 30))
            if i - 3 < 0 or i + 7 >= len(fr):
                continue
            a, b = fr[i - 3], fr[i + 7]
            lum = [m.mean() for m in fr[i - 1:i + 5]]
            if max(lum) > max(a.mean(), b.mean()) + 25:
                k = "flash"
            else:
                k = "move" if max(min(np.abs(m - a).mean(), np.abs(m - b).mean()) for m in fr[i:i + 5]) > 18 else "cut"
            kinds.append(k)
            if sheet and k != "cut" and sum(1 for x in strips if x[0] == r) < 3:
                strips.append((r, np.concatenate([fr[j] for j in range(i - 2, i + 7)], axis=1)))
        res[f"V{r}"] = {k: kinds.count(k) for k in ("cut", "flash", "move")}
    tot = {k: sum(x[k] for x in res.values()) for k in ("cut", "flash", "move")}
    print(json.dumps(res))
    print("TOTAL", tot, "share", {k: round(100 * t / max(1, sum(tot.values()))) for k, t in tot.items()})
    if sheet and strips:
        from PIL import Image
        Image.fromarray(np.concatenate([s for _, s in strips], axis=0).astype(np.uint8)).save(sheet)
        print(len(strips), "strips ->", sheet)


def voice(v, skip):
    for r in reels(v, skip):
        p = v / f"_breakdown/{r}/words.json"
        if not p.exists():
            continue
        w = json.loads(p.read_text(encoding="utf-8"))
        w = w.get("words", w) if isinstance(w, dict) else w
        if not w:
            continue
        span = w[-1]["end"] - w[0]["start"]
        print(f"V{r} {len(w)} words, {60 * len(w) / span:.0f} wpm, first word {w[0]['start']:.2f}s | " + " ".join(x["word"] for x in w[:10]))


def bed(v, skip):
    for r in reels(v, skip):
        f = v / f"_breakdown/{r}/no_vocals.wav"
        if not f.exists():
            continue
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], capture_output=True).stdout
        a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        w = a[:len(a) // 800 * 800].reshape(-1, 800)
        db = 20 * np.log10(np.sqrt((w ** 2).mean(1)) + 1e-9)
        print(f"V{r} bed>-50dB {100 * (db > -50).mean():3.0f}% | >-40dB {100 * (db > -40).mean():3.0f}% | median {np.median(db):.0f} dB")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["cuts", "voice", "bed"])
    ap.add_argument("video_dir")
    ap.add_argument("--skip", default="", help="comma list of reel numbers to leave out (duplicates)")
    ap.add_argument("--only", default="", help="a reel-number range such as 17-37 (one creator's reels)")
    ap.add_argument("--sheet", default="", help="cuts only: write transition strips to this .jpg")
    a = ap.parse_args()
    skip = {int(x) for x in a.skip.split(",") if x}
    if a.only:
        ONLY = tuple(int(x) for x in a.only.split("-"))
    v = Path(a.video_dir)
    {"cuts": lambda: cuts(v, skip, a.sheet), "voice": lambda: voice(v, skip), "bed": lambda: bed(v, skip)}[a.what]()
