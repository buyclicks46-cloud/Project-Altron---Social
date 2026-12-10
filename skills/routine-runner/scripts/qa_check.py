"""Automatic quality check of a month's finished assets. Spend-free.

Usage: python qa_check.py <workspace>     # writes 04-delivery/REVIEW/qa-report.md and 04-delivery/REVIEW/contact-sheet.jpg
Exit 0 = clean, 3 = blocking findings (the kinds listed in _system/routine.json quality.block_on).

Per image: exact locked size, real logo present in its fixed zone, text on the image matches the copy quoted in its design prompt (OCR).
Per video: locked size, audio track, loudness, real logo present, and captions readable on a mid frame (reels).
OCR needs `pip install rapidocr-onnxruntime`; without it text findings become 'needs eyes' and the contact sheet is the review aid.
A human (or the scheduled Claude session) still looks at contact-sheet.jpg: OCR cannot see an invented object or a wrong colour.
"""
import difflib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageStat

from rr_common import CANVAS_PX, CREATIVES, DELIVERY, brand_context, load_routine, log, norm, read_zone_sidecar, workspace

_ocr = None


def ocr_lines(img_path):
    global _ocr
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError:
        return None
    _ocr = _ocr or RapidOCR()
    res, _ = _ocr(str(img_path))
    return [t[1] for t in (res or [])]


def text_ratio(expected, lines):
    """Best fuzzy match of `expected` inside the OCR text (single lines, adjacent pairs, everything), 0..1.
    Compared with spaces removed on both sides: OCR often drops the gaps between words ("IN7DAYS")."""
    e = norm(expected).replace(" ", "")
    if not e:
        return 1.0
    cands = [norm(x).replace(" ", "") for x in lines] + [norm(" ".join(lines[i:i + 2])).replace(" ", "") for i in range(len(lines))] +             [norm(" ".join(lines)).replace(" ", "")]
    if any(e in c for c in cands):
        return 1.0
    return max((difflib.SequenceMatcher(None, e, c).ratio() for c in cands), default=0.0)


def quoted(md):
    return [q.strip() for q in re.findall(r'"([^"\n]{4,90})"', md) if not re.search(r"\b(?:logo|aspect|portrait|Frame|Scene)\b", q)]


def logo_present(img, zone, logo_path):
    """Compare the zone of the image with the real logo scaled to the zone width. True if they are close."""
    W, H = img.size
    lg = Image.open(logo_path).convert("RGB")
    tw = max(1, round(W * zone["w_pct"]))
    th = max(1, round(lg.height * tw / lg.width))
    x, y = round(W * zone["x_pct"]), round(H * zone["y_pct"])
    crop = img.convert("RGB").crop((x, y, x + tw, y + th))
    if crop.size != (tw, th):
        return False
    diff = ImageStat.Stat(ImageChops.difference(crop, lg.resize((tw, th)))).mean
    return sum(diff) / 3 < 28


def probe(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration", "-of", "json", str(p)],
                       capture_output=True, text=True)
    d = json.loads(r.stdout or "{}")
    v = next((s for s in d.get("streams", []) if s["codec_type"] == "video"), {})
    return {"w": v.get("width"), "h": v.get("height"), "dur": float(d.get("format", {}).get("duration", 0)),
            "audio": any(s["codec_type"] == "audio" for s in d.get("streams", []))}


def loudness(p):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(p), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"mean_volume: (-?[\d.]+) dB", r.stderr)
    x = re.search(r"max_volume: (-?[\d.]+) dB", r.stderr)
    return (float(m.group(1)) if m else None, float(x.group(1)) if x else None)


def frame(p, t, out):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(t), "-i", str(p), "-frames:v", "1", str(out)], check=False)
    return Image.open(out).convert("RGB")


def design_md(out, kind, post_id):
    pats = {"poster": f"poster/poster_{post_id}_*.md", "carousel": f"carousel/carousel_{post_id}_*.md"}
    return next(iter(sorted(out.glob(pats[kind]))), None)


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    ws = workspace(a[0])
    r = load_routine(ws)
    slug = r["slug"]
    ctx = brand_context(ws)
    zones = ctx.get("logo_zones") or {}
    logo = ws / (ctx.get("asset_paths") or {}).get("logo", "logo/none.png")
    fmts = ctx.get("canvas_formats") or {"poster": "3:4", "carousel": "3:4", "reel": "9:16", "story": "9:16"}
    out = ws / CREATIVES
    rev = ws / DELIVERY / "REVIEW"
    findings, thumbs, ocr_on = [], [], True
    tmp = Path(tempfile.mkdtemp(prefix="qa_"))

    def add(kind, asset, msg):
        findings.append((kind, asset, msg))

    # ---- images
    for kind, pat in (("poster", "poster_*.png"), ("carousel", "carousel_*_slide*.png")):
        for p in sorted((out / kind).glob(pat)):
            img = Image.open(p).convert("RGB")
            want = CANVAS_PX[fmts[kind]]
            if img.size != want:
                add("wrong_size", p.name, f"{img.size[0]}x{img.size[1]}, locked size is {want[0]}x{want[1]}")
            zone = read_zone_sidecar(p) or zones.get(kind)               # the zone this creative was stamped at, else the brand default
            if zone and logo.exists() and not logo_present(img, zone, logo):
                add("missing_logo", p.name, "the real logo is not at its logo zone")
            post_id = p.stem.split("_")[1]
            md = design_md(out, kind, post_id)
            lines = ocr_lines(p)
            if lines is None:
                ocr_on = False
            elif md:
                text = md.read_text(encoding="utf-8")
                if kind == "carousel":
                    n = int(re.search(r"slide(\d)", p.stem).group(1))
                    m = re.search(rf"Slide {n} thumbnail:(.*?)(?:\n\n|$)", text, re.S)  # one paragraph per slide
                    text = m.group(1) if m else ""
                for q in quoted(text):
                    ratio = text_ratio(q, lines)
                    if ratio < 0.85:
                        add("text_mismatch", p.name, f'expected text not found on the image: "{q}" (best OCR match {ratio:.0%})')
            thumbs.append((p.name, img))
    # ---- videos: the finished cut
    for kind in ("reel", "story"):
        for p in sorted((out / kind).glob(f"{kind}_*_final*.mp4")):
            info = probe(p)
            want = CANVAS_PX[fmts[kind]]
            if (info["w"], info["h"]) != want:
                add("wrong_size", p.name, f"{info['w']}x{info['h']}, locked size is {want[0]}x{want[1]}")
            if not info["audio"]:
                add("no_audio", p.name, "no audio track")
            else:
                mean, mx = loudness(p)
                if mean is None or not (-24 <= mean <= -12) or (mx is not None and mx > -1.0):
                    add("bad_loudness", p.name, f"mean {mean} dB / peak {mx} dB; target mean -24..-12 and peak <= -1")
            mid = frame(p, max(0.1, min(info["dur"] * 0.45, info["dur"] - 0.2)), tmp / f"{p.stem}_mid.png")
            zone = read_zone_sidecar(p) or zones.get(kind)
            if zone and logo.exists() and not logo_present(frame(p, 1.0, tmp / f"{p.stem}_t1.png"), zone, logo):
                add("missing_logo", p.name, "the real logo is not at its logo zone at t=1s")
            if kind == "story":
                # a story carries its copy inside the frames: read the first and last frame and compare with the quoted copy in its storyboard
                md = next(iter(sorted((out / "story").glob(f"story_{p.stem.split('_')[1]}_*.md"))), None)
                first = frame(p, 0.2, tmp / f"{p.stem}_f0.png")
                last = frame(p, max(0.2, info["dur"] - 0.3), tmp / f"{p.stem}_f1.png")
                if md:
                    text = md.read_text(encoding="utf-8")
                    m1 = re.search(r"Frame 1 \(Opening\):(.*?)Frame 2 \(Closing\):", text, re.S)
                    m2 = re.search(r"Frame 2 \(Closing\):(.*?)Motion Spec:", text, re.S)
                    for img_path, seg in ((tmp / f"{p.stem}_f0.png", m1), (tmp / f"{p.stem}_f1.png", m2)):
                        lines = ocr_lines(img_path)
                        if lines is None:
                            ocr_on = False
                            break
                        for q in quoted(seg.group(1) if seg else ""):
                            ratio = text_ratio(q, lines)
                            if ratio < 0.85:
                                add("text_mismatch", p.name, f'expected text not on the {"first" if img_path.name.endswith("f0.png") else "last"} frame: "{q}" ({ratio:.0%})')
            if kind == "reel":
                lines = ocr_lines(tmp / f"{p.stem}_mid.png")
                if lines is None:
                    ocr_on = False
                elif not any(len(norm(x)) >= 3 for x in lines):
                    add("text_mismatch", p.name, "no readable caption text found on a mid frame")
            thumbs.append((p.name, mid))
    # ---- contact sheet
    rev.mkdir(parents=True, exist_ok=True)
    if thumbs:
        tw, th = 270, 360
        cols = min(5, len(thumbs))
        rows = (len(thumbs) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * tw, rows * (th + 16)), "white")
        d = ImageDraw.Draw(sheet)
        for i, (name, im) in enumerate(thumbs):
            t = im.copy()
            t.thumbnail((tw - 6, th))
            x, y = (i % cols) * tw, (i // cols) * (th + 16)
            sheet.paste(t, (x + 3, y + 16))
            d.text((x + 3, y + 2), name[:38], fill="black")
        sheet.save(rev / "contact-sheet.jpg", quality=85)
    block = set(r.get("quality", {}).get("block_on", []))
    if not thumbs:
        findings.append(("no_assets", "-", "no finished posters, carousel slides or *_final.mp4 videos found: nothing was checked"))
        block.add("no_assets")
    blocking = [f for f in findings if f[0] in block]
    rep = [f"# QA report - {r['brand_name']}", "",
           f"Assets checked: {len(thumbs)}. OCR text check: {'on' if ocr_on else 'OFF (install rapidocr-onnxruntime) - read the contact sheet for text'}.", "",
           "## Blocking", ""] + ([f"- **{k}** `{n}`: {m}" for k, n, m in blocking] or ["- none"]) + \
          ["", "## Other findings", ""] + ([f"- **{k}** `{n}`: {m}" for k, n, m in findings if (k, n, m) not in blocking] or ["- none"]) + \
          ["", "Open `contact-sheet.jpg` too: automatic checks cannot see an invented object, a wrong colour or an odd pose."]
    (rev / "qa-report.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    log(ws, slug, "qa_check", assets=len(thumbs), blocking=len(blocking), ocr=ocr_on)
    print(f"qa: {len(thumbs)} assets, {len(blocking)} blocking, {len(findings) - len(blocking)} other -> {rev / 'qa-report.md'}")
    for k, n, m in findings:
        print(f"  {'BLOCK' if (k, n, m) in blocking else 'note '} {k} {n}: {m}")
    sys.exit(3 if blocking else 0)


if __name__ == "__main__":
    main()
