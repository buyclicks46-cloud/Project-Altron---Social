#!/usr/bin/env python
"""Frames of a finished reel for the reel-reviewer agent. Read-only on the video and the plan.

  python review_frames.py <video.mp4> --plan <presenter-plan.json> --out <folder>
The plan may also be a Full AI video storyboard (.md). Writes: shots-N.png (each shot: just in, middle, just before it leaves), changes-N.png (each change of shot, 6 frames),
close-N.png (8 shots at half size, for cut-offs, overlaps and the mascot's light). Old pngs of those names are removed first.
"""
import argparse, json, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from check_motion import load_frames, load_plan, motion, find_cuts, plan_offset, tc
import brand_rules

TR_S = {"match": 0.4, "grow": 0.35, "mask": 1.0}   # presenter_reel.py CARRY; other entrances use plan "transition_s"


def grab(video, wanted):
    """{frame number: full-size PIL image}, one pass through the file."""
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(video), "-vf", "scale=1080:1920", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    out, n, size = {}, 0, 1080 * 1920 * 3
    while len(raw := p.stdout.read(size)) == size:
        if n in wanted:
            out[n] = Image.frombytes("RGB", (1080, 1920), raw)
        n += 1
    p.wait()
    return out


def pages(rows, tw, th, per_row, rows_per_page, out, name):
    """rows = [(label, [images])]; per_row rows side by side."""
    font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 20)
    cells = len(rows[0][1])
    gw = cells * (tw + 4) + 20
    per_page = per_row * rows_per_page
    files = []
    for p in range(0, len(rows), per_page):
        chunk = rows[p:p + per_page]
        im = Image.new("RGB", (per_row * gw, -(-len(chunk) // per_row) * (th + 34)), "#303030")
        dw = ImageDraw.Draw(im)
        for i, (label, frames) in enumerate(chunk):
            x, y = (i % per_row) * gw, (i // per_row) * (th + 34)
            dw.text((x + 4, y + 4), label, fill="white", font=font)
            for k, f in enumerate(frames):
                im.paste(f.resize((tw, th), Image.LANCZOS), (x + k * (tw + 4), y + 30))
        files.append(out / f"{name}-{p // per_page + 1}.png")
        im.save(files[-1])
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video"), ap.add_argument("--plan", required=True), ap.add_argument("--out", required=True)
    a = ap.parse_args()
    frames, fps = load_frames(a.video)
    shots, _ = load_plan(a.plan, len(frames) / fps)
    plan = {} if a.plan.lower().endswith(".md") else json.loads(Path(a.plan).read_text(encoding="utf-8"))
    last = len(frames) - 1
    off = plan_offset(find_cuts(motion(frames), fps), shots)
    f = lambda s: max(0, min(last, int(round((s + off) * fps))))
    per_shot, changes = [], []
    for i, s in enumerate(shots):
        a0, b0 = f(s["start"]), f(s["end"]) - 1
        per_shot.append((f"shot {i + 1}  {tc(a0 / fps)} to {tc((b0 + 1) / fps)}", [min(a0 + int(0.3 * fps), b0), (a0 + b0) // 2, max(a0, b0 - 1)]))
        if i:
            tr = s.get("tr", "cut")
            n = int(round(float(s.get("tr_s", TR_S.get(tr, plan.get("transition_s", 0.22)))) * fps)) if tr != "cut" else 4
            changes.append((f"into shot {i + 1}  {tc(a0 / fps)}  {tr}", [max(0, min(last, a0 + k)) for k in (-3, -1, n // 4, n // 2, 3 * n // 4, n + 2)]))
    step = max(1, len(shots) // 8)
    close = [(f"shot {i + 1}", [(f(shots[i]["start"]) + f(shots[i]["end"])) // 2]) for i in range(0, len(shots), step)][:8]
    got = grab(a.video, {n for _, ns in per_shot + changes + close for n in ns})
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for old in [*out.glob("shots-*.png"), *out.glob("changes-*.png"), *out.glob("close-*.png")]:
        old.unlink()
    take = lambda rows: [(label, [got[n] for n in ns]) for label, ns in rows]
    files = pages(take(per_shot), 180, 320, 2, 5, out, "shots")
    if changes:
        files += pages(take(changes), 135, 240, 2, 7, out, "changes")
    files += pages(take(close), 540, 960, 4, 2, out, "close")
    for_agent = brand_rules.write_for("reel-reviewer", a.plan, out)
    print("\n".join(str(x) for x in files + ([for_agent] if for_agent else [])))


if __name__ == "__main__":
    main()
