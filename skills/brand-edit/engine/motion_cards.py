"""Animated scene templates for pro-edit: cards that move (Option 3, built 2026-11-19), for every reel mode, in pure Python.

  python motion_cards.py <motion_plan.json>                    # render the plan over its base video
  python motion_cards.py --demo <workspace> <base video> <out> # one of every template, to check the motion

motion_plan.json:
  {"input": "<base video>", "output": "<out.mp4>", "workspace": "<client folder>", "audio": "copy" | "none",
   "scenes": [{"template": "big_number", "scene_type": "big-number", "at": 11.3, "dur": 3.1, "region": "full" | "top" | "bottom",
               "content": {...template fields...}}],
   "captions": [{"words": [{"w": "three", "start": 12.0, "end": 12.4}], "emph": "three", "at": 12.0, "dur": 1.2, "y": 1400}],
   "logo": {"file": "<the brand's logo file>", "chip": true}}   # optional: one fixed logo in the brand's reel zone

Templates (content fields): headline {line1, line2, sub} · card {title, body} · name_card {number, label} · big_number {value, unit,
prefix, suffix} · line_diagram {nodes: [{label, icon}], key} · cast_grid {images: [png], label} · screen_card {image, label,
highlight: [x0,y0,x1,y1] in the image} · end_card {handle, line, button, avatar} · mascot {image, label} · signpost {small, big} ·
paste_step {action, source | source_image, fill} · cross_out {text | image, label, mascot (a still pose png)}   (the last two added 2026-11-23).
Brand: fonts from 01-brand/style-references/_brand_context.json brand_ruleset.typography (font files in 00-client-files/fonts/),
colours from its palette (darkest = canvas, lightest = text, primary = the one accent). Timing: each scene type's entrance
length is MEASURED from the brand's animation library (median length of the first move of its animations in video_style.json),
with a default per template when the style has none. Writes h264 1080x1920 30 fps; the base video's sound is copied.
"""
import colorsys
import json
import math
import statistics
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
SAFE_TOP = int(H * 0.21)   # text starts below the brand's logo zone (top right, about 12-20% of the height) and the platform's top bar
DEFAULT_IN_MS = {"headline": 450, "card": 330, "name_card": 600, "big_number": 700, "line_diagram": 400, "cast_grid": 300,
                 "screen_card": 330, "end_card": 500, "mascot": 350, "signpost": 450, "caption": 100, "paste_step": 400, "cross_out": 300}


# ---------------------------------------------------------------- easing
def clamp(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def out_cubic(t):
    return 1 - (1 - clamp(t)) ** 3


def out_back(t):
    t = clamp(t)
    c1 = 1.70158
    return 1 + (c1 + 1) * (t - 1) ** 3 + c1 * (t - 1) ** 2


# ---------------------------------------------------------------- brand
class Brand:
    def __init__(self, ws):
        ws = Path(ws)
        ctx = json.loads((ws / "01-brand/style-references/_brand_context.json").read_text(encoding="utf-8"))
        pal = {k: v["hex"] for k, v in ctx.get("palette", {}).items() if isinstance(v, dict) and v.get("hex")}
        lum = lambda h: colorsys.rgb_to_hls(*[int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])[1]
        self.accent = self.rgb(pal.get("primary") or next(iter(pal.values())))
        self.dark = self.rgb(min(pal.values(), key=lum))
        self.light = self.rgb(max(pal.values(), key=lum))
        self.second = self.rgb(pal.get("complement") or pal.get("tint") or pal.get("primary"))
        typo = ctx.get("brand_ruleset", {}).get("typography", {}).get("picks", {})
        fonts = ws / "00-client-files" / "fonts"
        self.body_files = self.files(fonts, (typo.get("body") or {}).get("family"))
        self.head_files = self.files(fonts, (typo.get("heading") or {}).get("family")) or self.body_files
        self._cache = {}

    @staticmethod
    def rgb(h):
        return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))

    @staticmethod
    def files(root, family):
        if not family or not (root / family).exists():
            return []
        return sorted((root / family).glob("*.ttf")) + sorted((root / family).glob("*.otf"))

    def font(self, size, role="body", weight="SemiBold"):
        key = (size, role, weight)
        if key in self._cache:
            return self._cache[key]
        files = self.head_files if role == "head" else self.body_files
        if not files:
            raise SystemExit("blocked_missing_font: no brand font files in 00-client-files/fonts/<family>/ (never a default font)")
        named = [f for f in files if weight.lower() in f.stem.lower()]
        f = ImageFont.truetype(str((named or files)[0]), size)
        if "[" in (named or files)[0].stem:   # a variable font: set the weight axis
            try:
                f.set_variation_by_axes([{"Regular": 400, "Medium": 500, "SemiBold": 600, "Bold": 700}.get(weight, 700)] +
                                        [100] * (len(f.get_variation_axes()) - 1))
            except Exception:
                pass
        self._cache[key] = f
        return f


def measured_in_ms(ws, scene_type, template):
    """Median length of the first move of this scene type's animations in the brand's library (the measured entrance)."""
    try:
        vdir = Path(ws) / "01-brand/style-references/video"
        st = json.loads((vdir / "video_style.json").read_text(encoding="utf-8"))
        t = next(x for x in st["scene_types"] if x["id"] == scene_type)
        firsts = []
        for a in t.get("animations", []):
            sf = vdir / "_breakdown" / a[1:3] / "shots.json"
            for s in json.loads(sf.read_text(encoding="utf-8"))["shots"]:
                if s.get("id") == a and s.get("moves"):
                    firsts.append(s["moves"][0]["dur_ms"])
        if len(firsts) >= 3:
            return int(min(900, max(150, statistics.median(firsts))))
    except (StopIteration, FileNotFoundError, KeyError, ValueError):
        pass
    return DEFAULT_IN_MS.get(template, 350)


# ---------------------------------------------------------------- drawing helpers
def text_img(brand, text, size, color, role="body", weight="SemiBold", box=None, pad=0.3, max_w=W - 120):
    """Text as a transparent image (in a rounded accent box when box is a colour); shrinks to fit max_w, never runs off the frame."""
    f = brand.font(size, role, weight)
    d0 = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    l, t, r, b = d0.textbbox((0, 0), text, font=f)
    full = r - l + 2 * (int(size * pad) if box else 4)
    if max_w and full > max_w and size > 20:
        return text_img(brand, text, int(size * max_w / full * 0.98), color, role, weight, box, pad, max_w)
    p = int(size * pad) if box else 4
    im = Image.new("RGBA", (r - l + 2 * p, int(size * 1.35) + 2 * (p // 2 if box else 0)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if box:
        d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=int(size * 0.32), fill=box)
    d.text((p - l, im.height // 2), text, font=f, fill=color, anchor="lm")
    return im


def panel(w, h, color, radius=0):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=color + (255,) if len(color) == 3 else color)
    return im


def fit(im, w, h):
    im = im.copy()
    im.thumbnail((w, h))
    return im


# ---------------------------------------------------------------- the engine
class El:
    """One animated element: an image (or a line or a counter) with an entrance, a hold and an exit."""

    def __init__(self, at, dur, x, y, img=None, fx="fade", in_ms=300, out_ms=120, line=None, counter=None, z=0, dist=70):
        self.at, self.dur, self.x, self.y, self.img, self.fx = at, dur, x, y, img, fx
        self.in_ms, self.out_ms, self.line, self.counter, self.z, self.dist = in_ms, out_ms, line, counter, z, dist
        self._blur = {}

    def layer(self, t):
        lt = t - self.at
        if lt < 0 or lt > self.dur:
            return None
        pin = clamp(lt * 1000 / max(1, self.in_ms))
        a = clamp((self.dur - lt) * 1000 / max(1, self.out_ms))
        x, y = self.x, self.y
        if self.line:
            return self.draw_line(out_cubic(pin), a)
        img = self.counter(out_cubic(pin)) if self.counter else self.img
        e = out_cubic(pin)
        if self.fx == "pop":
            s = 0.55 + 0.45 * out_back(pin)
            if abs(s - 1) > 0.005:
                w, h = max(1, int(img.width * s)), max(1, int(img.height * s))
                x, y = x + (img.width - w) // 2, y + (img.height - h) // 2
                img = img.resize((w, h), Image.BILINEAR)
            a *= clamp(pin * 4)
        elif self.fx in ("fade", "count"):
            a *= e
        elif self.fx == "blur":
            a *= e
            r = round(10 * (1 - e))
            if r > 0:
                img = self._blur.setdefault(r, self.img.filter(ImageFilter.GaussianBlur(r)))
        elif self.fx.startswith("slide"):
            d = int(self.dist * (1 - e))
            x, y = {"slide_up": (x, y + d), "slide_down": (x, y - d), "slide_left": (x + d, y), "slide_right": (x - d, y)}[self.fx]
            a *= e
        elif self.fx == "wipe":
            w = max(1, int(img.width * e))
            img = img.crop((0, 0, w, img.height))
        if a < 0.999:
            img = img.copy()
            img.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
        return img, x, y

    def draw_line(self, e, a):
        pts, width, color = self.line
        segs = [(pts[i], pts[i + 1], math.dist(pts[i], pts[i + 1])) for i in range(len(pts) - 1)]
        total, todo = sum(s[2] for s in segs), sum(s[2] for s in segs) * e
        x0, y0 = min(p[0] for p in pts) - width, min(p[1] for p in pts) - width
        x1, y1 = max(p[0] for p in pts) + width, max(p[1] for p in pts) + width
        im = Image.new("RGBA", (int(x1 - x0) + 1, int(y1 - y0) + 1), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        col = color + (int(255 * a),)
        r = width // 2
        for (p, q, L) in segs:
            if todo <= 0:
                break
            k = min(1.0, todo / L) if L else 1.0
            qq = (p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k)
            d.line([(p[0] - x0, p[1] - y0), (qq[0] - x0, qq[1] - y0)], fill=col, width=width)
            for c in (p, qq):
                d.ellipse((c[0] - x0 - r, c[1] - y0 - r, c[0] - x0 + r, c[1] - y0 + r), fill=col)
            todo -= L
        return im, int(x0), int(y0)


def render(base, out, els, audio=True):
    els = sorted(els, key=lambda e: e.z)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(base), "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    tmp = Path(out).with_suffix(".video.mp4")
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(tmp)], stdin=subprocess.PIPE)
    n, size = 0, W * H * 3
    while True:
        buf = dec.stdout.read(size)
        if len(buf) < size:
            break
        t = n / FPS
        live = [e for e in els if e.at <= t <= e.at + e.dur]
        if live:
            frame = Image.frombuffer("RGB", (W, H), buf, "raw", "RGB", 0, 1).copy()
            for e in live:
                got = e.layer(t)
                if got:
                    img, x, y = got
                    frame.paste(img, (int(x), int(y)), img)
            buf = frame.tobytes()
        enc.stdin.write(buf)
        n += 1
    enc.stdin.close(); enc.wait(); dec.wait()
    if enc.returncode != 0 or n == 0:
        raise SystemExit("blocked_render_failed: the encoder stopped")
    amap = ["-map", "0:v", "-map", "1:a?", "-c:a", "aac", "-b:a", "192k"] if audio else ["-map", "0:v"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-i", str(base)] + amap + ["-c:v", "copy", "-shortest", "-movflags", "+faststart", str(out)], check=True)
    tmp.unlink(missing_ok=True)
    return n


# ---------------------------------------------------------------- templates (each returns elements)
def region_box(region):
    return {"full": (0, 0, W, H), "top": (0, 0, W, H // 2), "bottom": (0, H // 2, W, H)}[region]


def bg(brand, sc, color=None):
    x0, y0, x1, y1 = region_box(sc.get("region", "full"))
    return El(sc["at"], sc["dur"], x0, y0, panel(x1 - x0, y1 - y0, color or brand.dark), fx="fade", in_ms=80, out_ms=80, z=-1)


def t_headline(brand, sc, ms):
    c, x0, y0, x1, y1 = sc["content"], *region_box(sc.get("region", "top"))
    l1 = text_img(brand, c["line1"], 64, brand.light, "body", "Bold")
    l2 = text_img(brand, c["line2"], 104, brand.light, "head", "Bold", box=brand.accent)
    cx, top = (x0 + x1) // 2, max(y0 + (y1 - y0) // 4, SAFE_TOP)   # below the logo zone
    at = sc["at"]
    els = [bg(brand, sc), El(at + 0.05, sc["dur"] - 0.05, cx - l1.width // 2, top, l1, "blur", ms),
           El(at + 0.05 + ms / 1000 * 0.6, sc["dur"] - 0.05 - ms / 1000 * 0.6, cx - l2.width // 2, top + l1.height + 18, l2, "wipe", ms)]
    if c.get("sub"):
        s = text_img(brand, c["sub"].upper(), 34, brand.light, "body", "Medium", box=brand.dark + (230,))
        els.append(El(at + 0.15 + ms / 1000, sc["dur"] - 0.15 - ms / 1000, cx - s.width // 2, top + l1.height + l2.height + 60, s, "slide_up", 300))
    return els


def t_card(brand, sc, ms):
    c, (x0, y0, x1, y1) = sc["content"], region_box(sc.get("region", "top"))
    pw, ph = int((x1 - x0) * 0.86), int((y1 - y0) * 0.62)
    px, py = x0 + ((x1 - x0) - pw) // 2, y0 + ((y1 - y0) - ph) // 2
    els = [El(sc["at"], sc["dur"], px, py, panel(pw, ph, brand.light, 44), "slide_down" if sc.get("region") == "top" else "slide_up", ms)]
    words = c["title"].split()
    f = brand.font(72, "body", "Bold")
    d0 = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    x, y, line_h = px + 60, py + 70, 96
    for i, wd in enumerate(words):   # word by word, as measured in the references: each fades in with blur
        emph = wd.strip(".,!?").lower() == (c.get("emph") or "").lower()
        im = text_img(brand, wd, 76 if emph else 72, brand.light if emph else brand.dark, "head" if emph else "body", "Bold", box=brand.accent if emph else None)
        if x + im.width > px + pw - 50:
            x, y = px + 60, y + line_h
        els.append(El(sc["at"] + ms / 1000 + i * 0.12, sc["dur"] - ms / 1000 - i * 0.12, x, y, im, "blur", 180))
        x += im.width + 14
    if c.get("body"):
        b = text_img(brand, c["body"], 40, brand.dark, "body", "Regular")
        els.append(El(sc["at"] + ms / 1000 + len(words) * 0.12, sc["dur"] - ms / 1000 - len(words) * 0.12, px + 60, py + ph - 130, b, "fade", 250))
    return els


def t_name_card(brand, sc, ms):
    c, (x0, y0, x1, y1) = sc["content"], region_box(sc.get("region", "full"))
    num = text_img(brand, str(c["number"]), 150, brand.light, "head", "Bold", box=brand.accent)
    lab = text_img(brand, c["label"], 130, brand.light, "body", "Bold")
    tw = num.width + 40 + lab.width
    sx, cy = x0 + ((x1 - x0) - tw) // 2, y0 + (y1 - y0) // 2 - num.height // 2
    return [bg(brand, sc), El(sc["at"] + 0.03, sc["dur"], sx, cy, num, "pop", max(250, ms // 2)),
            El(sc["at"] + 0.03 + ms / 2000, sc["dur"] - ms / 2000, sx + num.width + 40, cy + (num.height - lab.height) // 2, lab, "slide_left", ms // 2, dist=90)]


def t_big_number(brand, sc, ms):
    c, (x0, y0, x1, y1) = sc["content"], region_box(sc.get("region", "full"))
    val = float(str(c["value"]).replace(",", ""))
    dec = 0 if val == int(val) else 1
    cache = {}

    def counter(e):
        v = round(val * e, dec)
        if v not in cache:
            s = f"{c.get('prefix', '')}{v:,.{dec}f}{c.get('suffix', '')}"
            cache[v] = text_img(brand, s, 330, brand.accent, "head", "Bold")
        return cache[v]
    full = counter(1.0)
    cx, cy = (x0 + x1) // 2, y0 + (y1 - y0) // 2 - full.height // 2 - 40
    el = El(sc["at"] + 0.03, sc["dur"], cx - full.width // 2, cy, None, "count", ms, counter=counter)
    unit = text_img(brand, c.get("unit", ""), 64, brand.light, "body", "Medium")
    return [bg(brand, sc), el, El(sc["at"] + ms / 1000 * 0.8, sc["dur"] - ms / 1000 * 0.8, cx - unit.width // 2, cy + full.height + 10, unit, "slide_up", 300)]


def t_line_diagram(brand, sc, ms):
    c, (x0, y0, x1, y1) = sc["content"], region_box(sc.get("region", "full"))
    nodes = c["nodes"]
    n = len(nodes)
    ys = y0 + int((y1 - y0) * 0.36)
    xs = [x0 + int((x1 - x0) * (i + 1) / (n + 1)) for i in range(n)]
    key_y = y0 + int((y1 - y0) * 0.72)
    els, t = [bg(brand, sc)], sc["at"] + 0.05
    for i, (nd, x) in enumerate(zip(nodes, xs)):   # nodes pop one after another
        im = text_img(brand, nd["label"], 54, brand.light, "body", "Bold", box=brand.dark)
        ring = panel(im.width + 16, im.height + 16, brand.light, 40)
        ring.paste(im, (8, 8), im)
        els.append(El(t + i * 0.2, sc["dur"] - (t - sc["at"]) - i * 0.2, x - ring.width // 2, ys - ring.height // 2, ring, "pop", 280))
    t_lines = t + n * 0.2
    for i, x in enumerate(xs):   # then the lines draw node to node into the key node
        pts = [(x, ys + 50), (x, (ys + key_y) // 2), ((x0 + x1) // 2, (ys + key_y) // 2), ((x0 + x1) // 2, key_y - 60)]
        els.append(El(t_lines + i * 0.12, sc["dur"] - (t_lines - sc["at"]) - i * 0.12, 0, 0, fx="draw", in_ms=ms, line=(pts, 8, brand.light), z=0))
    key = text_img(brand, c["key"], 96, brand.light, "head", "Bold", box=brand.accent)
    tk = t_lines + n * 0.12 + ms / 1000
    els.append(El(tk, sc["dur"] - (tk - sc["at"]), (x0 + x1) // 2 - key.width // 2, key_y - key.height // 2, key, "pop", 320, z=1))
    return els


def t_cast_grid(brand, sc, ms):
    c, (x0, y0, x1, y1) = sc["content"], region_box(sc.get("region", "full"))
    imgs = [fit(Image.open(p).convert("RGBA"), 300, 380) for p in c["images"]]
    cols = min(3, len(imgs))
    rows = math.ceil(len(imgs) / cols)
    cw, ch = (x1 - x0) // cols, int((y1 - y0) * 0.6) // rows
    els = [bg(brand, sc, brand.light)]
    for i, im in enumerate(imgs):   # one by one, as measured: about 0.15 s apart
        r, k = divmod(i, cols)
        x = x0 + k * cw + (cw - im.width) // 2
        y = y0 + int((y1 - y0) * 0.18) + r * ch + (ch - im.height) // 2
        els.append(El(sc["at"] + 0.05 + i * 0.15, sc["dur"] - 0.05 - i * 0.15, x, y, im, "pop", ms))
    if c.get("label"):
        lab = text_img(brand, c["label"].upper(), 48, brand.light, "body", "Medium", box=brand.dark)
        tl = 0.05 + len(imgs) * 0.15
        els.append(El(sc["at"] + tl, sc["dur"] - tl, (x0 + x1) // 2 - lab.width // 2, y0 + int((y1 - y0) * 0.86), lab, "slide_up", 300))
    return els


def t_screen_card(brand, sc, ms):
    c, (x0, y0, x1, y1) = sc["content"], region_box(sc.get("region", "full"))
    shot = fit(Image.open(c["image"]).convert("RGBA"), int((x1 - x0) * 0.82), int((y1 - y0) * 0.66))
    card = panel(shot.width + 24, shot.height + 24, brand.light, 36)
    card.paste(shot, (12, 12), shot)
    cx, cy = x0 + ((x1 - x0) - card.width) // 2, y0 + ((y1 - y0) - card.height) // 2
    els = [bg(brand, sc), El(sc["at"] + 0.03, sc["dur"], cx, cy, card, "slide_up", ms, dist=90)]
    if c.get("highlight"):
        ow, oh = Image.open(c["image"]).size
        hx0, hy0, hx1, hy1 = max(0, c["highlight"][0]), max(0, c["highlight"][1]), min(ow, c["highlight"][2]), min(oh, c["highlight"][3])
        k = shot.width / ow   # the highlight stays inside the screenshot
        bar = panel(int((hx1 - hx0) * k), max(6, int((hy1 - hy0) * k)), brand.accent + (90,), 8)
        els.append(El(sc["at"] + ms / 1000 + 0.15, sc["dur"] - ms / 1000 - 0.15, cx + 12 + int(hx0 * k), cy + 12 + int(hy0 * k), bar, "wipe", 400, z=1))
    if c.get("label"):
        lab = text_img(brand, c["label"].upper(), 42, brand.light, "body", "Medium", box=brand.dark)
        els.append(El(sc["at"] + ms / 1000, sc["dur"] - ms / 1000, (x0 + x1) // 2 - lab.width // 2, cy + card.height + 24, lab, "slide_up", 250, z=1))
    return els


def t_end_card(brand, sc, ms):
    c, (x0, y0, x1, y1) = sc["content"], region_box(sc.get("region", "full"))
    cw, ch = int((x1 - x0) * 0.8), 300
    card = panel(cw, ch, brand.light, 44)
    d = ImageDraw.Draw(card)
    if c.get("avatar"):
        av = fit(Image.open(c["avatar"]).convert("RGBA"), 200, 200)
        mask = Image.new("L", av.size, 0)
        ImageDraw.Draw(mask).ellipse((0, 0, av.width - 1, av.height - 1), fill=255)
        card.paste(av, (40, (ch - av.height) // 2), mask)
    d.text((280, ch // 2 - 40), c.get("name", ""), font=brand.font(64, "body", "Bold"), fill=brand.dark, anchor="lm")
    d.text((280, ch // 2 + 40), c.get("handle", ""), font=brand.font(44, "body", "Regular"), fill=brand.dark, anchor="lm")
    cx, cy = x0 + ((x1 - x0) - cw) // 2, y0 + int((y1 - y0) * 0.38)
    line = text_img(brand, c.get("line", ""), 52, brand.light, "body", "Medium")
    btn = text_img(brand, c.get("button", "Follow"), 70, brand.light, "head", "Bold", box=brand.accent)
    return [bg(brand, sc), El(sc["at"] + 0.03, sc["dur"], (x0 + x1) // 2 - line.width // 2, cy - 110, line, "fade", 250),
            El(sc["at"] + 0.1, sc["dur"] - 0.1, cx, cy, card, "slide_up", ms, dist=140),
            El(sc["at"] + 0.1 + ms / 1000, sc["dur"] - 0.1 - ms / 1000, (x0 + x1) // 2 - btn.width // 2, cy + ch + 50, btn, "pop", 320)]


def t_mascot(brand, sc, ms):
    c, (x0, y0, x1, y1) = sc["content"], region_box(sc.get("region", "full"))
    im = fit(Image.open(c["image"]).convert("RGBA"), int((x1 - x0) * 0.7), int((y1 - y0) * 0.62))
    els = [bg(brand, sc, brand.light), El(sc["at"] + 0.03, sc["dur"], x0 + ((x1 - x0) - im.width) // 2, y1 - im.height - int((y1 - y0) * 0.08), im, "pop", ms)]
    if c.get("label"):
        lab = text_img(brand, c["label"], 84, brand.light, "head", "Bold", box=brand.accent)
        els.append(El(sc["at"] + ms / 1000, sc["dur"] - ms / 1000, (x0 + x1) // 2 - lab.width // 2, max(y0 + int((y1 - y0) * 0.12), SAFE_TOP), lab, "wipe", 350))
    return els


def t_signpost(brand, sc, ms):
    c, (x0, y0, x1, y1) = sc["content"], region_box(sc.get("region", "full"))
    small = text_img(brand, c.get("small", ""), 60, brand.light, "body", "Medium")
    words = c["big"].upper().split()
    els, y = [bg(brand, sc)], y0 + int((y1 - y0) * 0.3)
    els.append(El(sc["at"] + 0.03, sc["dur"], (x0 + x1) // 2 - small.width // 2, y, small, "blur", ms))
    y += small.height + 30
    for i, wd in enumerate(words):   # the biggest text in the reel, one word at a time
        im = text_img(brand, wd, 190, brand.accent, "head", "Bold")
        els.append(El(sc["at"] + ms / 1000 + i * 0.18, sc["dur"] - ms / 1000 - i * 0.18, (x0 + x1) // 2 - im.width // 2, y, im, "pop", 320))
        y += im.height - 10
    return els


def outlined(w, h, brand, radius=30, edge=6):
    """A white card with a thin dark edge, readable on the light canvas."""
    card = panel(w, h, brand.dark, radius)
    card.paste(panel(w - 2 * edge, h - 2 * edge, (255, 255, 255), radius - edge), (edge, edge))
    return card


def t_paste_step(brand, sc, ms):
    """How-to step (learned 2026-11-23 from Eligoo's 'paste-step'): a small source card at the top, an accent arrow draws down,
    then the input card at the bottom fills with the pasted text; a dark pill names the action. About 3 s."""
    c, (x0, y0, x1, y1) = sc["content"], region_box(sc.get("region", "full"))
    cx, at, dur = (x0 + x1) // 2, sc["at"], sc["dur"]
    els = [bg(brand, sc, brand.light)]
    pill = text_img(brand, c.get("action", "PASTE").upper(), 52, brand.light, "body", "Bold", box=brand.dark)
    top = max(y0 + int((y1 - y0) * 0.08), SAFE_TOP)
    els.append(El(at + 0.03, dur - 0.03, cx - pill.width // 2, top, pill, "pop", 260, z=1))
    sw, sh = int((x1 - x0) * 0.62), int((y1 - y0) * 0.16)
    src = outlined(sw, sh, brand)
    if c.get("source_image"):
        shot = fit(Image.open(c["source_image"]).convert("RGBA"), sw - 36, sh - 36)
        src.paste(shot, ((sw - shot.width) // 2, (sh - shot.height) // 2), shot)
    else:
        t = text_img(brand, c.get("source", ""), 46, brand.dark, "body", "SemiBold", max_w=sw - 60)
        src.paste(t, ((sw - t.width) // 2, (sh - t.height) // 2), t)
    sy = top + pill.height + 40
    els.append(El(at + 0.1, dur - 0.1, cx - sw // 2, sy, src, "slide_down", ms))
    tw, th = int((x1 - x0) * 0.78), int((y1 - y0) * 0.14)
    ty = min(y1 - th - int((y1 - y0) * 0.1), sy + sh + 330)
    els.append(El(at + 0.25, dur - 0.25, cx - tw // 2, ty, outlined(tw, th, brand), "fade", 250))
    a0, a1 = sy + sh + 30, ty - 40                                        # the arrow draws down between the two cards
    t_arrow, draw = at + 0.1 + ms / 1000, max(400, ms)
    els.append(El(t_arrow, dur - (t_arrow - at), 0, 0, fx="draw", in_ms=draw, line=([(cx, a0), (cx, a1)], 16, brand.accent), z=1))
    head = Image.new("RGBA", (70, 50), (0, 0, 0, 0))
    ImageDraw.Draw(head).polygon([(0, 0), (70, 0), (35, 50)], fill=brand.accent + (255,))
    t_head = t_arrow + draw / 1000
    els.append(El(t_head, dur - (t_head - at), cx - 35, a1 - 12, head, "pop", 180, z=1))
    fill = text_img(brand, c.get("fill", ""), 44, brand.dark, "body", "Medium", max_w=tw - 60)
    t_fill = t_head + 0.1
    els.append(El(t_fill, dur - (t_fill - at), cx - tw // 2 + 30, ty + (th - fill.height) // 2, fill, "wipe", 500, z=2))
    return els


def t_cross_out(brand, sc, ms):
    """Rejection beat (learned 2026-11-23 from Eligoo's 'cross-out'): the old way named in the centre, a thick accent X drawn over it
    fast (two strokes, about 0.3 s; the sound step puts a hit on it), a caption naming what is rejected, and the brand's mascot as a
    still pose cut-out in the lower part (never animated, never redrawn). 1 to 1.5 s. Never strike a competitor's logo or name."""
    c, (x0, y0, x1, y1) = sc["content"], region_box(sc.get("region", "full"))
    cx, at, dur = (x0 + x1) // 2, sc["at"], sc["dur"]
    els = [bg(brand, sc, brand.light)]
    mid = y0 + int((y1 - y0) * (0.34 if c.get("mascot") else 0.45))
    if c.get("image"):
        obj = fit(Image.open(c["image"]).convert("RGBA"), int((x1 - x0) * 0.6), int((y1 - y0) * 0.22))
    else:
        obj = text_img(brand, c.get("text", ""), 120, brand.dark, "head", "Bold", max_w=int((x1 - x0) * 0.8))
    ox, oy = cx - obj.width // 2, mid - obj.height // 2
    els.append(El(at, dur, ox, oy, obj, "fade", 60))
    pad, stroke = 40, max(150, min(ms, 450)) / 2                          # each stroke half the entrance, never slower than 0.45 s for both
    p0, p1 = (ox - pad, oy - pad), (ox + obj.width + pad, oy + obj.height + pad)
    els.append(El(at + 0.12, dur - 0.12, 0, 0, fx="draw", in_ms=stroke, line=([p0, p1], 30, brand.accent), z=1))
    t2 = at + 0.12 + stroke / 1000
    els.append(El(t2, dur - (t2 - at), 0, 0, fx="draw", in_ms=stroke, line=([(p1[0], p0[1]), (p0[0], p1[1])], 30, brand.accent), z=1))
    if c.get("label"):
        lab = text_img(brand, c["label"], 56, brand.light, "body", "Bold", box=brand.dark)
        ly = oy + obj.height + pad + 50
        els.append(El(at + 0.12, dur - 0.12, cx - lab.width // 2, ly, lab, "fade", 120, z=1))
    if c.get("mascot"):                                                   # the owner's still pose: appears on the cut, no animation
        pose = fit(Image.open(c["mascot"]).convert("RGBA"), int((x1 - x0) * 0.55), int((y1 - y0) * 0.42))
        els.append(El(at, dur, cx - pose.width // 2, y1 - pose.height, pose, "fade", 1, z=0))
    return els


TEMPLATES = {"headline": t_headline, "card": t_card, "name_card": t_name_card, "big_number": t_big_number, "line_diagram": t_line_diagram,
             "cast_grid": t_cast_grid, "screen_card": t_screen_card, "end_card": t_end_card, "mascot": t_mascot, "signpost": t_signpost,
             "paste_step": t_paste_step, "cross_out": t_cross_out}


def captions(brand, caps):
    """Captions word by word: each word fades in on its own time; the emphasised word pops in an accent box."""
    els = []
    for c in caps:
        words = c["words"]
        imgs = []
        for w in words:
            emph = w["w"].strip(".,!?").lower() == (c.get("emph") or "").lower()
            imgs.append(text_img(brand, w["w"], 68 if emph else 62, brand.light, "head" if emph else "body", "Bold",
                                 box=brand.accent if emph else brand.dark + (215,)))
        total = sum(i.width for i in imgs) + 12 * (len(imgs) - 1)
        x, y = (W - total) // 2, c.get("y", 1500)
        end = c["at"] + c["dur"]
        for w, im in zip(words, imgs):
            emph = w["w"].strip(".,!?").lower() == (c.get("emph") or "").lower()
            st = max(c["at"], w["start"])
            els.append(El(st, max(0.1, end - st), x, y + (62 - im.height) // 2 + 20, im, "pop" if emph else "fade", 220 if emph else 90, 60, z=5))
            x += im.width + 12
    return els


def build(plan):
    brand = Brand(plan["workspace"])
    els = []
    for sc in plan.get("scenes", []):
        ms = sc.get("in_ms") or measured_in_ms(plan["workspace"], sc.get("scene_type"), sc["template"])
        sc_els = TEMPLATES[sc["template"]](brand, sc, ms)
        for e in sc_els:
            e.dur = min(e.dur, sc["at"] + sc["dur"] - e.at)   # nothing outlives its scene
        els += sc_els
    full = sorted((sc["at"], sc["at"] + sc["dur"]) for sc in plan.get("scenes", []) if sc.get("region", "full") == "full")
    caps = []
    for c in plan.get("captions", []):
        if any(fa - 0.05 <= c["at"] < fb for fa, fb in full):
            continue   # the card says it
        nxt = min([fa for fa, _ in full if fa > c["at"]] or [10 ** 6])
        c = dict(c, dur=min(c["dur"], nxt - c["at"] - 0.02), words=[w for w in c["words"] if w["start"] < nxt - 0.05])
        if c["words"] and c["dur"] > 0.15:
            caps.append(c)
    els += captions(brand, caps)
    lg = plan.get("logo")
    if lg:   # one fixed logo for the whole reel in the brand's reel zone (_brand_context.json logo_zones.reel), on a small chip so it reads on any frame
        ctx = json.loads((Path(plan["workspace"]) / "01-brand/style-references/_brand_context.json").read_text(encoding="utf-8"))
        zx, zy, zw = lg.get("zone") or [ctx.get("logo_zones", {}).get("reel", {}).get(k) for k in ("x_pct", "y_pct", "w_pct")]
        side = int(W * zw)
        im = Image.open(lg["file"]).convert("RGBA")
        im = im.crop(im.getbbox() or (0, 0, im.width, im.height))
        im.thumbnail((side - 24, side - 24))
        if lg.get("chip", True):
            chip = panel(im.width + 24, im.height + 24, brand.light + (235,), 22)
            ImageDraw.Draw(chip).rounded_rectangle((0, 0, chip.width - 1, chip.height - 1), radius=22, outline=brand.dark + (200,), width=3)   # reads on light cards too
            chip.paste(im, (12, 12), im)
            im = chip
        els.append(El(0, 10 ** 6, int(W * zx), int(H * zy), im, "none", 1, 1, z=20))
    return els


def demo(ws, base, out):
    """One of every template over the base video, about 2.5 s each, to check the motion."""
    ws = Path(ws)
    chars = sorted((ws / "00-client-files/characters/poses").rglob("*.png"))[:3] or sorted((ws / "00-client-files/characters").glob("*.*"))[:3]
    shots = sorted((ws / "01-brand/style-references/video/animations").glob("*/still.jpg"))
    sc = [
        dict(template="headline", scene_type="headline-card", region="top", content=dict(line1="I gave my AI agents", line2="3 senses", sub="see · hear · read")),
        dict(template="card", scene_type="graphic-over-speaker", region="top", content=dict(title="Claude can now hear your video", emph="hear")),
        dict(template="name_card", scene_type="name-card", content=dict(number="#1", label="SEE")),
        dict(template="big_number", scene_type="big-number", content=dict(value=3, unit="senses")),
        dict(template="line_diagram", scene_type="line-diagram", content=dict(nodes=[{"label": "SEE"}, {"label": "HEAR"}, {"label": "READ"}], key="PROCESS")),
        dict(template="screen_card", scene_type="screen-proof", content=dict(image=str(shots[0]) if shots else "", label="the agent at work", highlight=[0, 200, 600, 260])),
        dict(template="signpost", scene_type="name-card", content=dict(small="only if you bring your", big="domain knowledge")),
    ]
    if chars:
        sc.insert(4, dict(template="cast_grid", scene_type="cast-grid", content=dict(images=[str(p) for p in chars], label="my AI team")))
        sc.append(dict(template="mascot", scene_type="mascot-world", content=dict(image=str(chars[0]), label="another level")))
    sc.append(dict(template="end_card", scene_type="end-card", content=dict(name="Your Brand", handle="@yourbrand", line="follow my business journey",
                                                                            button="Follow", avatar=str(chars[0]) if chars else None)))
    t = 0.3
    for s in sc:
        s.update(at=t, dur=2.6)
        t += 2.8
    plan = {"workspace": str(ws), "scenes": [s for s in sc if s["template"] != "screen_card" or s["content"]["image"]],
            "captions": [{"words": [{"w": "watch", "start": 0.5, "end": 0.8}, {"w": "this", "start": 0.8, "end": 1.0}, {"w": "move", "start": 1.0, "end": 1.4}],
                          "emph": "move", "at": 0.5, "dur": 2.0}]}
    cut = Path(out).with_suffix(".base.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(base), "-t", f"{t + 0.5:.1f}", "-c", "copy", str(cut)], check=True)
    n = render(cut, out, build(plan))
    cut.unlink(missing_ok=True)
    print(f"demo: {len(plan['scenes'])} templates, {n} frames -> {out}")


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "--demo":
        return demo(a[1], a[2], a[3])
    plan = json.loads(Path(a[0]).read_text(encoding="utf-8"))
    n = render(plan["input"], plan["output"], build(plan), audio=plan.get("audio", "copy") != "none")
    print(f"{len(plan.get('scenes', []))} scenes, {len(plan.get('captions', []))} captions, {n} frames -> {plan['output']}")


if __name__ == "__main__":
    main()
