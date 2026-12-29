"""Presenter reel (mode brand-video-render; reel_build code = cards, screens, photos and clips, code_ai = the same plus 2 to 4 AI-made clips
placed as `clip` shots; see pro-edit SKILL 'Render: how each kind is built'). Built 2026-11-19 from the study of reel DfjvhnotZjn.

Every shot = a brand card behind (slow push-in, the only movement), the mascot's own still pose in the lower frame (never
animated, never redrawn: pose, side and size change only on a cut) and 1-3 word captions in the brand's box. Voice underneath.

  python presenter_reel.py <plan.json>

plan.json:
  {"workspace": "<client folder>", "out": "<file.mp4>", "audio": "<voiceover.wav>", "tail": 1.0,
   "shots": [{"start": 0.0, "end": 1.3, "pose": "<png>", "side": "left|right|center", "scale": 0.46,
              "bg": {"kind": "headline", "lines": ["Instagram runs", "on you alone?"], "accent": ["alone?"]}}],
   "captions": [{"start": 0.0, "end": 0.6, "text": "If Instagram", "emph": false}],
   "logo": "<logo png>", "logo_zone": {"x_pct": 0.79, "y_pct": 0.05, "w_pct": 0.1}}   # logo_zone: composition-derived (owner 2026-11-23), chosen by the plan; without it the old top-right spot
bg kinds: headline {lines, accent} · portrait {image, name, role} · checklist {title, items: [[text, done]], highlight}
          calendar {title, label} · diagram {title, nodes} · icon {icon: pause, lines} · end {small, big, line}
          window {image} / screen {image}: a REAL screen capture, framed as an app window or a rounded card (v3 2026-11-20)
          grid {images: [up to 4], crops}: real screens as a 2x2 board in the card area
          full {image}: a real screen capture filling the frame; window/screen/full take "crop": [x, y, w, h] fractions
          clip {path, offset, frame}: any video (e.g. Pinterest b-roll), muted, looped if short (2026-11-20); "frame": "window"
          plays it inside the same app-window board as the screens, "split" across the top half; no frame = full screen
          beat {}: plain page colour, the caption drawn large and plain (a mascot beat)
          world {shot: "W01", offset: 0, lines, accent}: OLD PLANS ONLY (3D was removed on 2026-12-03, never plan a new one): an approved /video-world shot plays behind the pose, muted, looped if
          the shot is longer than the clip, no push (the clip moves its own camera). Captions on a world shot sit at the foot
          of the shot's text_zone (the area the 3D shot keeps free); optional headline lines are drawn in that zone too. A shot
          still pending the owner's approval is used only when the plan says "allow_pending": true (a review render). 2026-11-20.
Per shot (2026-11-24, ox8erlin study): "tr": cut (default) | swipe | flash | punch | burn (+ "tr_clip": a library burn/flash clip, screen-blended), the shot's entrance, plan "transition_s"
(default 0.22); the mascot swaps pose with a pop (no slide), "sink" crops it at the knees, "emote" adds reaction marks; clip frames also window_s | card | phone | post | titled | story | player | polaroid | tv | widget | bubble; clips pan slowly;
bg kind number {big, unit, line}; animated UI kinds notify | chat | toggle | progress | ticklist | kinetic (see ui_layer); per shot "sticker" {text, x, y, rot, arrow, at}: a callout that pops in.
Carry-over entrances (2026-11-30, study of reel DgTUFpXOFC5): one thing from the outgoing shot carries into the new one.
"tr": "match" + "tr_at": [x, y, r] (a round shape both shots hold at the same spot: it changes first, the surroundings follow)
| "grow" + "tr_from": [x, y, w, h] (that card in the outgoing frame grows into the new shot) | "mask" + "tr_word": "OPEN"
(the word fills with the new shot, then zooms until it is the whole frame). x, w, r are fractions of the width, y, h of the
height. Length "tr_s" per shot (default 0.4 / 0.35 / 1.0 s, never longer than the shot).
Parts from the 2026-12-01 taste study (use only where the reel's own style shows them; ox8erlin code reels mostly do not):
bg kind live {id, title, frame: window|phone, tilt, steps: [{at, type: msg|row|bar|chips|image|clip|number|text, ...}]} a card
that grows as its steps land on their spoken word (shots sharing an id keep one card) · per shot "head" {kicker, text, accent,
at: [one time per word]} headline words land when said · plan "pose_pop": "back" the pose swap overshoots a little.
headline bg takes "size" (default 104): one big word, ox8erlin's 'the thing's own name' title (CPU, RUNE, Pocketsflow).
Self-check: python presenter_reel.py --selftest
Per shot "push" (film direction, 2026-12-07): how far a card pushes in over its shot, as a share of the frame (default
0.035). A flat text card (headline, number, end) reads as frozen at the default: give it a stronger one, about 0.16 per
second of shot (measured 2026-12-07, film-direction/references/motion-rules.json). 0 to 0.4. A shot with the field moves
in sub-pixel steps, and on a flat page wide words start smaller instead of being pushed off the sides. Clips, "live" cards
and UI layers ignore it.
Per shot: "page": dark (default) | orange | white | glow | depth | power (the brand gradients; colours swap so text stays readable), "cap": box | plain.
"pose" is optional: a shot without one (the owner chose no mascot) has its card and caption moved to the middle of the
frame (2026-11-23). A caption on a tall window or window clip sits on the window's bottom edge, never inside it.
Brand: palette and fonts from 01-brand/style-references/_brand_context.json (heading font = the bold display face).
Palette model (2026-11-30, /brand-visual): under "core_and_shades" the depth page uses the brand colour's darker step, never the
complement; when brand_ruleset.text_on exists a page's text colour is kept only if it reads on every colour the page is painted
with, else swapped to one that does (a page where none does prints a WARNING). Brands without these fields render as before.
Writes h264 1080x1920 30 fps with the voice (AAC). Shot cards are drawn once; frames only push, swap and caption.
"""
import copy
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
TOP, BOTTOM = 170, 820        # the card area; captions sit at CAP_Y, the mascot below
CAP_Y = 905
def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class Brand:
    def __init__(self, ws):
        ws = Path(ws)
        c = json.loads((ws / "01-brand/style-references/_brand_context.json").read_text(encoding="utf-8"))
        p = c["palette"]
        get = lambda k, d: hexrgb(p[k]["hex"]) if k in p else hexrgb(d)
        self.canvas, self.text, self.accent = get("deep_foundation", "#101010"), get("temperature_neutral", "#F4F1EE"), get("primary", "#F94D19")
        self.tint, self.cool = get("tint", "#FF8A5C"), get("complement", "#1FB5C9")
        self.shade, self.grad = get("shade", "#B8320C"), None
        # six_seats brands (2026-12-29): the shade slot is a third colour, so shadows come from the main colour's own family
        fam = (p.get("primary") or {}).get("family") or {}
        if fam.get("shadow"):
            self.shade = hexrgb(fam["shadow"])
        # brand-visual 2026-11-30: palette model + measured text-on-colour table; absent on older brands (then nothing changes)
        self.model = (c.get("visual_defaults") or {}).get("palette_model")
        self.text_on = (c.get("brand_ruleset") or {}).get("text_on") or {}
        self.slot_rgb = {k: hexrgb(v["hex"]) for k, v in p.items() if isinstance(v, dict) and "hex" in v}
        self.warned = set()
        fonts = ws / "00-client-files" / "fonts"
        self.head = next(iter(sorted(fonts.rglob("Fredoka*.ttf"))), None) or next(iter(sorted(fonts.rglob("*.ttf"))))
        self.body = next(iter(sorted(fonts.rglob("*Medium.ttf"))), None) or self.head

    def font(self, size, heavy=True):
        f = ImageFont.truetype(str(self.head if heavy else self.body), size)
        try:
            axes = f.get_variation_axes()
            f.set_variation_by_axes([100 if a.get("name", b"") in (b"Width", "Width") else (700 if heavy else 500) for a in axes])
        except Exception:
            pass   # a static font file: use it as it is
        return f


def themed(b, page):
    """The brand with its colours swapped for a page colour (v3 style, rule 18: orange and white alternate; dark for dark screens).
    canvas = page, text = what reads on it, accent = the one highlight, tint = small labels."""
    t = copy.copy(b)
    if page == "white":
        t.canvas, t.text, t.accent, t.tint = b.text, b.canvas, b.accent, b.accent
    elif page == "orange":
        t.canvas, t.text, t.accent, t.tint = b.accent, b.text, b.canvas, b.text
    elif page in GRADS:   # the brand's named gradients (guidelines 2026-11-24: Glow, Depth, Power); canvas = the end colour
        a, z, ang = GRADS[page](b)
        t.grad, t.canvas, t.text, t.tint = (a, z, ang), z, b.text, b.text
        t.accent = b.canvas if page == "power" else b.accent
    return fit_text(b, t, page)


TEXT_PREF = ("temperature_neutral", "deep_foundation", "primary", "shade", "tint", "complement")


def page_slots(b, page):
    """The palette slots a page is really painted with (both ends of a gradient page)."""
    core = getattr(b, "model", None) == "core_and_shades"
    return {"dark": ["deep_foundation"], "white": ["temperature_neutral"], "orange": ["primary"],
            "glow": ["tint", "deep_foundation"], "depth": ["shade" if core else "complement", "deep_foundation"],
            "power": ["primary", "primary_shadow" if getattr(b, "model", None) == "six_seats" else "shade"]}.get(page)


def fit_text(b, t, page):
    """Keep the page's text colour when brand_ruleset.text_on lists it as headline-safe on every colour the page is painted
    with (the engine's text is 46 px and up); otherwise swap to the first colour that is. None safe: warn once."""
    text_on, slots = getattr(b, "text_on", {}), page_slots(b, page)
    if not text_on or not slots or any(s not in text_on for s in slots):
        return t   # older brand or unknown page: as before
    ok = set.intersection(*(set(text_on[s]["headline"]) for s in slots))
    allowed = [b.slot_rgb[s] for s in TEXT_PREF if s in ok and s in b.slot_rgb]
    if t.text in allowed:
        return t
    if allowed:
        t.text = allowed[0]
    elif page not in b.warned:
        b.warned.add(page)
        print(f"WARNING: no brand colour reads across the whole '{page}' page ({' to '.join(slots)}, brand_ruleset.text_on): "
              "keep text over its darker end or use another page")
    return t


# under core_and_shades the complement never fills a page: the depth page uses the brand colour's darker step instead
GRADS = {"glow": lambda b: (b.tint, b.canvas, 90),
         "depth": lambda b: (b.shade if getattr(b, "model", None) == "core_and_shades" else b.cool, b.canvas, 180),
         "power": lambda b: (b.accent, b.shade, 135)}


def page_image(b):
    """The page: a flat colour, or the brand gradient (CSS angle: 90 = left to right, 180 = top to bottom, 135 = diagonal)."""
    if not b.grad:
        return Image.new("RGB", (W, H), b.canvas)
    a, z, ang = b.grad
    x, y = np.meshgrid(np.linspace(0, 1, W), np.linspace(0, 1, H))
    f = {90: x, 180: y}.get(ang, (x + y) / 2)[..., None]
    return Image.fromarray((np.array(a) * (1 - f) + np.array(z) * f).astype(np.uint8), "RGB")


def centred(d, y, text, font, fill, x0=0, x1=W):
    w = d.textlength(text, font=font)
    d.text(((x0 + x1 - w) / 2, y), text, font=font, fill=fill)


def rounded_image(im, w, radius=36):
    im = im.convert("RGB")
    im = im.resize((w, int(im.height * w / im.width)), Image.LANCZOS)
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius, fill=255)
    out = Image.new("RGBA", im.size)
    out.paste(im, (0, 0), m)
    return out


def cropped(im, crop):
    """crop = [x, y, w, h] as fractions of the image (2026-11-20: a different part of one screen per cut)."""
    if not crop:
        return im
    x, y, w, h = crop
    return im.crop((int(x * im.width), int(y * im.height), int((x + w) * im.width), int((y + h) * im.height)))


def card(b, bg):
    img = page_image(b)
    d = ImageDraw.Draw(img)
    k = bg["kind"]
    if k == "headline":
        size = bg.get("size", 104)
        f = b.font(size)
        lines = bg["lines"]
        while size > 60 and max(d.textlength(ln, font=f) for ln in lines) > W - 120:   # a big word never runs off the frame
            size -= 8
            f = b.font(size)
        lh = int(size * 1.23)
        y = TOP + (BOTTOM - TOP - len(lines) * lh) / 2
        for ln in lines:
            words = ln.split(" ")
            x = (W - d.textlength(ln, font=f)) / 2
            for wd in words:
                d.text((x, y), wd, font=f, fill=b.accent if wd in bg.get("accent", []) else b.text)
                x += d.textlength(wd + " ", font=f)
            y += lh
    elif k == "portrait":
        p = rounded_image(Image.open(bg["image"]), 330)
        x, y = (W - p.width) // 2 - 170, TOP + 10
        d.rounded_rectangle([x - 14, y - 14, x + p.width + 14, y + p.height + 14], 46, fill=b.text)
        img.paste(p, (x, y), p)
        tx = x + p.width + 60
        d.text((tx, y + 150), bg["name"].upper(), font=b.font(96), fill=b.accent)
        fr = b.font(50, heavy=False)
        yy = y + 270
        for ln in bg.get("role", "").split("\n"):
            d.text((tx, yy), ln, font=fr, fill=b.text)
            yy += 64
    elif k == "checklist":
        centred(d, TOP + 10, bg["title"], b.font(70), b.text)
        f = b.font(54, heavy=False)
        y = TOP + 130
        for i, (t, done) in enumerate(bg["items"]):
            hi = i == bg.get("highlight")
            if hi:
                d.rounded_rectangle([150, y - 14, W - 150, y + 82], 22, fill=b.accent)
            d.rounded_rectangle([180, y + 6, 230, y + 56], 10, outline=b.text, width=5)
            if done:
                d.line([(190, y + 30), (203, y + 46), (224, y + 14)], fill=b.text, width=7)
            d.text((260, y + 2), t, font=f, fill=b.text)
            y += 118
    elif k == "calendar":
        centred(d, TOP + 10, bg["title"], b.font(70), b.text)
        cw, chh, x0, y0 = 118, 84, (W - 7 * 118) // 2, TOP + 140
        for i in range(35):
            r, c = divmod(i, 7)
            x, y = x0 + c * cw, y0 + r * chh
            d.rounded_rectangle([x + 6, y + 6, x + cw - 6, y + chh - 6], 14, fill=(30, 46, 46))
            if i % 2 == 0 and i < 31:   # a post every other day: an illustration, not a real schedule
                d.ellipse([x + cw / 2 - 14, y + chh / 2 - 14, x + cw / 2 + 14, y + chh / 2 + 14], fill=b.accent)
        centred(d, y0 + 5 * chh + 20, bg.get("label", ""), b.font(46, heavy=False), b.tint)
    elif k == "diagram":
        if bg.get("title"):
            centred(d, TOP + 10, bg["title"], b.font(70), b.text)
        nodes = bg["nodes"]
        bw, gap = 212, (W - 120 - len(nodes) * 212) // max(1, len(nodes) - 1)
        size = 44
        while size > 24 and max(d.textlength(n, font=b.font(size)) for n in nodes) > bw - 28:
            size -= 2   # shrink until the longest node name fits its box
        f = b.font(size)
        y = TOP + 270
        for i, n in enumerate(nodes):
            x = 60 + i * (bw + gap)
            last = i == len(nodes) - 1
            d.rounded_rectangle([x, y, x + bw, y + 150], 30, fill=b.accent if last else (30, 46, 46), outline=b.accent, width=4)
            centred(d, y + 48, n, f, (244, 241, 238), x, x + bw)   # light words: the boxes are dark or accent on every page
            if not last:
                ax = x + bw + 8
                d.line([(ax, y + 75), (ax + gap - 16, y + 75)], fill=b.tint, width=8)
                d.polygon([(ax + gap - 16, y + 60), (ax + gap - 2, y + 75), (ax + gap - 16, y + 90)], fill=b.tint)
    elif k == "icon":
        cx, cy, r = W // 2, TOP + 210, 170
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=b.accent)
        if bg["icon"] == "pause":
            d.rounded_rectangle([cx - 70, cy - 85, cx - 20, cy + 85], 12, fill=b.text)
            d.rounded_rectangle([cx + 20, cy - 85, cx + 70, cy + 85], 12, fill=b.text)
        y = cy + r + 40
        for ln in bg.get("lines", []):
            centred(d, y, ln, b.font(64), b.text)
            y += 82
    elif k == "grid":
        # up to 4 real screens as a 2x2 board (2026-11-20: 'twenty free tools' shown, not just said); each image's top part
        gap, x0, y0, gw, gh = 20, 60, TOP - 20, W - 120, BOTTOM - TOP + 50
        cw, chh = (gw - gap) // 2, (gh - gap) // 2
        for i, path in enumerate(bg["images"][:4]):
            im = cropped(Image.open(path).convert("RGB"), (bg.get("crops") or [None] * 4)[i])
            s = max(cw / im.width, chh / im.height)
            im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS).crop((0, 0, cw, chh))
            m = Image.new("L", (cw, chh), 0)
            ImageDraw.Draw(m).rounded_rectangle([0, 0, cw - 1, chh - 1], 22, fill=255)
            x, y = x0 + (i % 2) * (cw + gap), y0 + (i // 2) * (chh + gap)
            d.rounded_rectangle([x - 5, y - 5, x + cw + 4, y + chh + 4], 26, fill=(20, 20, 20))
            img.paste(im, (x, y), m)
    elif k == "full":
        # a real screen capture filling the frame (reel 19 style): `crop` [x, y, w, h] as fractions picks the part shown
        shot = cropped(Image.open(bg["image"]).convert("RGB"), bg.get("crop"))
        s = max(W / shot.width, H / shot.height)
        shot = shot.resize((int(shot.width * s) + 1, int(shot.height * s) + 1), Image.LANCZOS)
        img.paste(shot.crop((0, 0, W, H)), (0, 0))
    elif k in ("window", "screen"):
        # a real screen capture (never a made-up screen): framed as an app window with three dots, or as a rounded card
        shot = cropped(Image.open(bg["image"]).convert("RGB"), bg.get("crop"))
        bw = W - 120
        sh = rounded_image(shot, bw - (40 if k == "window" else 0), radius=18 if k == "window" else 36)
        hmax = BOTTOM - TOP + 120
        if sh.height > hmax:
            sh = sh.crop((0, 0, sh.width, hmax))
        x0, y0 = 60, TOP - 20
        if k == "window":
            frame_h = sh.height + 90
            d.rounded_rectangle([x0, y0, x0 + bw, y0 + frame_h], 34, fill=(250, 248, 245), outline=(20, 20, 20), width=5)
            for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
                d.ellipse([x0 + 34 + i * 46, y0 + 26, x0 + 66 + i * 46, y0 + 58], fill=c)
            img.paste(sh, (x0 + 20, y0 + 72), sh)
            bg["_bottom"] = y0 + frame_h      # the caption sits on this edge (the seam), never inside the screen
        else:
            img.paste(sh, (x0, y0), sh)
            bg["_bottom"] = y0 + sh.height
    elif k in ("duo", "trio"):   # 2026-11-24, other creators (V09/V10/V14): pictures side by side, each with a black label strip
        n = 2 if k == "duo" else 3
        gap = 36
        tw = (W - 120 - gap * (n - 1)) // n
        th = 540 if n == 2 else 440
        y0 = TOP + (BOTTOM - TOP - th - 70) // 2
        labels = bg.get("labels", [""] * n)
        for i, path in enumerate(bg["images"][:n]):
            im = Image.open(path).convert("RGB")
            s_ = max(tw / im.width, th / im.height)
            im = im.resize((int(im.width * s_) + 1, int(im.height * s_) + 1), Image.LANCZOS)
            im = im.crop(((im.width - tw) // 2, (im.height - th) // 2, (im.width - tw) // 2 + tw, (im.height - th) // 2 + th))
            m = Image.new("L", (tw, th), 0)
            ImageDraw.Draw(m).rounded_rectangle([0, 0, tw - 1, th - 1], 22, fill=255)
            x = 60 + i * (tw + gap)
            img.paste(im, (x, y0), m)
            if labels[i]:
                fl = b.font(40)
                lw = d.textlength(labels[i], font=fl) + 36
                d.rounded_rectangle([x + (tw - lw) / 2, y0 + th + 14, x + (tw + lw) / 2, y0 + th + 70], 12, fill=(14, 14, 14))
                centred(d, y0 + th + 20, labels[i], fl, (244, 241, 238), x, x + tw)
        if k == "duo" and bg.get("vs"):
            cx, cy = W // 2, y0 + th // 2
            d.ellipse([cx - 62, cy - 62, cx + 62, cy + 62], fill=b.accent if b.accent != b.canvas else b.text)
            centred(d, cy - 36, "VS", b.font(64), (244, 241, 238))
        bg["_bottom"] = y0 + th + 80
    elif k == "stack":   # 2026-11-24: two or three photos fanned like prints, white borders, slight tilts
        for i, (path, rot, dx, dy) in enumerate(zip(bg["images"][:3], (-8, 6, -2), (-150, 150, 0), (-20, 10, 40))):
            im = Image.open(path).convert("RGB")
            pw, ph = 560, 420
            s_ = max(pw / im.width, ph / im.height)
            im = im.resize((int(im.width * s_) + 1, int(im.height * s_) + 1), Image.LANCZOS)
            im = im.crop(((im.width - pw) // 2, (im.height - ph) // 2, (im.width - pw) // 2 + pw, (im.height - ph) // 2 + ph))
            card_ = Image.new("RGBA", (pw + 32, ph + 32), (250, 248, 245, 255))
            card_.paste(im, (16, 16))
            card_ = card_.rotate(rot, resample=Image.BICUBIC, expand=True)
            img.paste(card_, ((W - card_.width) // 2 + dx, TOP + (BOTTOM - TOP - card_.height) // 2 + dy), card_)
    elif k == "number":   # number proof (ox8erlin NUM, 2026-11-24): one big number, its unit and a short line
        f = b.font(300)
        centred(d, TOP + 20, bg["big"], f, b.accent)
        centred(d, TOP + 360, bg.get("unit", ""), b.font(96), b.text)
        centred(d, TOP + 490, bg.get("line", ""), b.font(60, heavy=False), b.tint)
    elif k in UI_KINDS:
        pass   # animated UI: the page only here; ui_layer() draws the UI every frame
    elif k == "beat":
        pass   # plain page colour: the words come from the caption, drawn large and plain on this shot
    elif k == "end":
        centred(d, TOP + 40, bg.get("small", ""), b.font(64, heavy=False), b.text)
        size = 220
        f = b.font(size)
        while d.textlength(bg["big"], font=f) > W - 240 and size > 120:   # fl-05 2026-11-25: "FOUNDER" ran edge to edge
            size -= 10
            f = b.font(size)
        tw = d.textlength(bg["big"], font=f)
        d.rounded_rectangle([(W - tw) / 2 - 50, TOP + 160, (W + tw) / 2 + 50, TOP + 440], 50, fill=b.accent)
        centred(d, TOP + 168 + (220 - size) // 2, bg["big"], f, b.text)   # keep a smaller word centred in the box
        centred(d, TOP + 500, bg.get("line", ""), b.font(52, heavy=False), b.tint)
    else:
        raise ValueError(f"unknown bg kind {k}")
    return img


# ---- presenter page taste (2026-12-01, video/sanjai-editing-taste.md, changes A-E) --------------------------------------
# A living card: one card per section whose steps appear on their spoken word (plan builder gives absolute "at" seconds).
# B words appear when said: headline words blur in at their "at"; numbers count.  C weight: ease-out-back entrances of
# 0.4-0.5 s, the old card leaves (0.15 s) before the new one lands.  (D, gradient pages, removed 2026-12-01: owner.)  E material: dark outline + hard offset shadow on cards, tilted phone that plays a real clip.
ENTER_S, EXIT_S, STEP_S = 0.5, 0.15, 0.4


def back(x):
    """ease-out-back: overshoots about 10 % then settles (the drop-and-settle seen in sanjai V38/V46)."""
    x = max(0.0, min(1.0, x))
    c1 = 1.70158
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


def placed(layer, q, dy=40, s0=0.9, blur=0.0, centre=None):
    """layer (full-frame RGBA) at entrance progress q: back-eased scale and rise, alpha in the first 40 %, optional blur."""
    if q >= 1:
        return layer
    e = back(q)
    s = s0 + (1 - s0) * e
    cx, cy = centre or (W // 2, (TOP + CAP_Y) // 2)
    w, h = max(1, int(W * s)), max(1, int(H * s))
    im = layer.resize((w, h), Image.BILINEAR)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.paste(im, (int(cx - cx * s), int(cy - cy * s + dy * (1 - e))))
    if blur and q < 0.6:
        from PIL import ImageFilter
        out = out.filter(ImageFilter.GaussianBlur(blur * (1 - q / 0.6)))
    a = out.getchannel("A").point(lambda v: int(v * min(1.0, q / 0.4)))
    out.putalpha(a)
    return out


def fade(layer, k):
    if k >= 1:
        return layer
    out = layer.copy()
    out.putalpha(out.getchannel("A").point(lambda v: int(v * max(0.0, k))))
    return out


class Head:
    """Kicker + headline whose words blur in at their spoken time (B). head["at"] = one time per headline word; without it
    the words land 0.07 s apart from the shot's start."""
    def __init__(self, b, head, t0):
        self.b, self.items = b, []
        d = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        y = 170
        if head.get("kicker"):
            f = b.font(34, heavy=False)
            k = head["kicker"].upper()
            w = int(d.textlength(k, font=f))
            im = Image.new("RGBA", (w + 44, 54), (0, 0, 0, 0))
            ImageDraw.Draw(im).rounded_rectangle([0, 0, w + 43, 53], 10, fill=b.text)
            ImageDraw.Draw(im).text((22, 7), k, font=f, fill=b.canvas)
            self.items.append((im, ((W - im.width) // 2, y), t0))
            y += 80
        lines = head["text"] if isinstance(head["text"], list) else [head["text"]]
        size = 104
        f = b.font(size)
        while size > 60 and max(d.textlength(ln.upper(), font=f) for ln in lines) > W - 140:
            size -= 6
            f = b.font(size)
        acc = {a.upper() for a in head.get("accent", [])}
        ats = list(head.get("at") or [])
        n = 0
        for ln in lines:
            ln = ln.upper()
            x = (W - d.textlength(ln, font=f)) / 2
            for wd in ln.split(" "):
                ww = int(d.textlength(wd, font=f))
                im = Image.new("RGBA", (ww + 28, int(size * 1.25)), (0, 0, 0, 0))
                dd = ImageDraw.Draw(im)
                if wd in acc:
                    dd.rounded_rectangle([2, 4, ww + 26, int(size * 1.12)], 14, fill=b.accent)
                    dd.text((14, 0), wd, font=f, fill=(255, 255, 255))
                else:
                    dd.text((14, 0), wd, font=f, fill=b.text)
                at = ats[n] if n < len(ats) else t0 + 0.12 + 0.07 * n
                self.items.append((im, (int(x) - 14, y), at))
                x += ww + d.textlength(" ", font=f)
                n += 1
            y += int(size * 1.18)

    def draw(self, frame, t):
        from PIL import ImageFilter
        for im, (x, y), at in self.items:
            q = (t - at) / 0.3
            if q <= 0:
                continue
            if q < 1:
                e = back(q)
                im2 = im.filter(ImageFilter.GaussianBlur(6 * (1 - min(1.0, q / 0.6)))) if q < 0.6 else im
                frame.alpha_composite(fade(im2, min(1.0, q / 0.4)), (x, y + int(18 * (1 - e))))
            else:
                frame.alpha_composite(im, (x, y))


def card_shell(b, x0, y0, x1, y1, title=None):
    """White card with a dark outline and a hard offset shadow (E); an app bar with three dots when titled."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([x0 + 12, y0 + 14, x1 + 12, y1 + 14], 34, fill=b.text + (255,))
    d.rounded_rectangle([x0, y0, x1, y1], 34, fill=(255, 255, 255, 255), outline=b.text, width=5)
    if title:
        for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            d.ellipse([x0 + 30 + i * 40, y0 + 26, x0 + 56 + i * 40, y0 + 52], fill=c)
        d.text((x0 + 160, y0 + 18), title, font=b.font(36), fill=(8, 20, 20))   # the card is always white: dark ink (found on fl-14, 2026-12-03: light page text vanished on it)
        d.line([(x0 + 5, y0 + 74), (x1 - 5, y0 + 74)], fill=(225, 225, 225), width=3)
    return im


STEP_H = {"msg": 104, "row": 92, "bar": 118, "chips": 84, "number": 210}


class Live:
    """A living card (A): bg = {kind: live, id, frame: window|phone, title, tilt, steps: [{at, type, ...}]}.
    step types: msg {who: me|them, text} · row {text, sub, done_at} · bar {label, dur} · chips {items} ·
    image {path, h, scroll: [from, to], dur} (a real screen, scrolled) · clip {path, h} (a real video, muted) ·
    number {from, to, dur, suffix, label} · text {text, dur} (typed)."""
    def __init__(self, b, bg):
        self.b, self.bg, self.steps = b, bg, bg["steps"]
        self.phone = bg.get("frame") == "phone"
        if self.phone:
            self.sw, self.sh = 330, 586
            self.x0, self.y0 = (W - self.sw) // 2, TOP - 60
            self.shell = None
        else:
            self.x0, self.x1 = 70, W - 70
            self.y0 = TOP - 40 + int(bg.get("dy", 0))   # "dy": move the card down, clear of the logo (fl-14)
            self.inner = self.x1 - self.x0 - 60
            hgt = 74 * bool(bg.get("title")) + 30 + sum(self.h(s) for s in self.steps) + 20
            self.y1 = min(CAP_Y - 90, self.y0 + hgt)
            self.shell = {}   # the card grows with its steps (sanjai V38/V40): one shell per drawn height
        self.cache = {}

    def height(self, t):
        """The card's height at t: the header, then each step's room as it arrives, eased in 0.35 s."""
        h = 74 * bool(self.bg.get("title")) + 30 + 20
        grown = 0.0
        for s in self.steps:
            q = (t - s["at"]) / 0.35
            if q > 0:
                grown += self.h(s) * (1 - (1 - min(1.0, q)) ** 3)
        return int(min(self.y1 - self.y0, h + max(grown, 90)))

    def h(self, s):
        if s["type"] in ("image", "clip"):
            return s.get("h", 360) + 24
        if s["type"] == "text":
            return 52 * len(self.wrap(s["text"], self.b.font(40, heavy=False), self.inner)) + 24
        return STEP_H[s["type"]]

    @staticmethod
    def wrap(text, f, width):
        d, out, cur = ImageDraw.Draw(Image.new("RGB", (1, 1))), [], ""
        for w in text.split():
            if cur and d.textlength(cur + " " + w, font=f) > width:
                out.append(cur)
                cur = w
            else:
                cur = (cur + " " + w).strip()
        return out + [cur]

    def media(self, s, w, h):
        key = id(s)
        if key not in self.cache:
            if s["type"] == "image":
                im = Image.open(s["path"]).convert("RGB")
                self.cache[key] = im.resize((w, int(im.height * w / im.width)), Image.LANCZOS)
            else:   # a real video, decoded once at the size it is shown, muted
                raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(s.get("offset", 0)), "-t", str(s.get("max_s", 8)), "-i", s["path"], "-an",
                                      "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={FPS}",
                                      "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
                n = w * h * 3
                self.cache[key] = [Image.frombytes("RGB", (w, h), raw[i:i + n]) for i in range(0, len(raw) - n + 1, n)]
        return self.cache[key]

    def view(self, s, w, h, t):
        """The visible piece of an image (scrolled) or the clip's frame, with rounded corners."""
        m = self.media(s, w, h)
        if s["type"] == "image":
            a, z = s.get("scroll", [0, 0])
            p = (t - s["at"]) / s.get("dur", 3.0)
            p = max(0.0, min(1.0, p))
            p = p * p * (3 - 2 * p)
            top = int((m.height - h) * (a + (z - a) * p)) if m.height > h else 0
            pic = m.crop((0, top, w, top + h))
        else:
            pic = m[min(len(m) - 1, int((t - s["at"]) * FPS)) % max(1, len(m))] if m else Image.new("RGB", (w, h), (0, 0, 0))
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], 22, fill=255)
        out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        out.paste(pic, (0, 0), mask)
        return out

    def draw(self, t):
        b = self.b
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if self.phone:
            d = ImageDraw.Draw(im)
            x0, y0 = self.x0, self.y0
            d.rounded_rectangle([x0 - 10 + 12, y0 - 10 + 14, x0 + self.sw + 10 + 12, y0 + self.sh + 10 + 14], 58, fill=b.text)
            d.rounded_rectangle([x0 - 18, y0 - 18, x0 + self.sw + 18, y0 + self.sh + 18], 62, fill=(14, 14, 14), outline=b.text, width=4)
            for s in self.steps:
                if t >= s["at"] and s["type"] in ("clip", "image"):
                    im.alpha_composite(self.view(s, self.sw, self.sh, t), (x0, y0))
            d.rounded_rectangle([x0 + self.sw // 2 - 50, y0 + 10, x0 + self.sw // 2 + 50, y0 + 36], 13, fill=(14, 14, 14))
            tilt = self.bg.get("tilt", 0)
            return im.rotate(tilt, resample=Image.BICUBIC, center=(W // 2, y0 + self.sh // 2)) if tilt else im
        ch = self.height(t)
        if ch not in self.shell:
            self.shell[ch] = card_shell(b, self.x0, self.y0, self.x1, self.y0 + ch, self.bg.get("title"))
        im.alpha_composite(self.shell[ch])
        d = ImageDraw.Draw(im)
        y = self.y0 + 74 * bool(self.bg.get("title")) + 28
        x, inner = self.x0 + 30, self.inner
        for s in self.steps:
            hh = self.h(s)
            q = (t - s["at"]) / STEP_S
            if q > 0 and y + hh <= self.y0 + ch + 10:
                layer = Image.new("RGBA", (W, hh + 40), (0, 0, 0, 0))
                ld = ImageDraw.Draw(layer)
                self.step(ld, layer, s, x, inner, t)
                e = back(q)
                if q < 1:
                    sc = 0.85 + 0.15 * e
                    lw, lh = int(W * sc), int(layer.height * sc)
                    small = layer.resize((lw, lh), Image.BILINEAR)
                    layer = Image.new("RGBA", (W, hh + 40), (0, 0, 0, 0))
                    layer.paste(small, ((W - lw) // 2, int(18 * (1 - e))))
                    layer = fade(layer, min(1.0, q / 0.35))
                im.alpha_composite(layer, (0, y))
            y += hh
        return im

    def step(self, d, layer, s, x, inner, t):
        b, k = self.b, s["type"]
        ink, sub = (8, 20, 20), (120, 126, 126)   # white card: dark ink on any page (fl-14, 2026-12-03)
        if k == "msg":
            f = b.font(40, heavy=False)
            tw = int(d.textlength(s["text"], font=f)) + 56
            me = s.get("who") == "me"
            bx = x + inner - tw if me else x
            d.rounded_rectangle([bx, 6, bx + tw, 90], 38, fill=b.accent if me else (238, 238, 236))
            d.text((bx + 28, 24), s["text"], font=f, fill=(255, 255, 255) if me else ink)
        elif k == "row":
            done = t >= s.get("done_at", 1e9)
            q = back((t - s.get("done_at", 1e9)) / 0.3) if done else 0
            r = 26
            cx, cy = x + r + 4, 42
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(190, 190, 190), width=5)
            if done:
                rr = r * q
                d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=b.accent)
                if q > 0.6:
                    d.line([(cx - 12, cy + 1), (cx - 3, cy + 11), (cx + 14, cy - 10)], fill=(255, 255, 255), width=7)
            d.text((x + 80, 14 if s.get("sub") else 22), s["text"], font=b.font(42), fill=ink)
            if s.get("sub"):
                d.text((x + 80, 58), s["sub"], font=b.font(30, heavy=False), fill=sub)
        elif k == "bar":
            p = max(0.0, min(1.0, (t - s["at"]) / s.get("dur", 1.2)))
            p = 1 - (1 - p) ** 3
            d.text((x, 6), s.get("label", ""), font=b.font(36, heavy=False), fill=ink)
            pct = f"{int(round(100 * p))}%"
            pf = b.font(36)
            d.text((x + inner - d.textlength(pct, font=pf), 6), pct, font=pf, fill=ink)
            d.rounded_rectangle([x, 60, x + inner, 100], 20, fill=(232, 232, 230), outline=ink, width=3)
            d.rounded_rectangle([x, 60, x + max(40, int(inner * p)), 100], 20, fill=b.accent, outline=ink, width=3)
        elif k == "chips":
            cx = x
            f = b.font(34)
            for i, it in enumerate(s["items"]):
                q = (t - s["at"] - 0.15 * i) / 0.3
                if q <= 0:
                    break
                w = int(d.textlength(it, font=f)) + 44
                sc = back(q)
                hh = int(60 * sc)
                d.rounded_rectangle([cx, 40 - hh // 2, cx + int(w * sc), 40 + hh // 2], 30, fill=b.canvas if i % 2 else b.accent, outline=ink, width=3)
                if q > 0.5:
                    d.text((cx + 22, 20), it, font=f, fill=(255, 255, 255) if not i % 2 else ink)
                cx += w + 16
        elif k in ("image", "clip"):
            hh = s.get("h", 360)
            layer.alpha_composite(self.view(s, inner, hh, t), (x, 8))
            d.rounded_rectangle([x, 8, x + inner - 1, 8 + hh - 1], 22, outline=ink, width=3)
        elif k == "number":
            p = max(0.0, min(1.0, (t - s["at"]) / s.get("dur", 1.0)))
            p = 1 - (1 - p) ** 3
            v = s.get("from", 0) + (s["to"] - s.get("from", 0)) * p
            txt = f"{int(round(v))}{s.get('suffix', '')}"
            f = b.font(150)
            d.text((x + (inner - d.textlength(txt, font=f)) / 2, 0), txt, font=f, fill=b.accent)
            lf = b.font(36, heavy=False)
            d.text((x + (inner - d.textlength(s.get("label", ""), font=lf)) / 2, 160), s.get("label", ""), font=lf, fill=ink)
        elif k == "text":
            f = b.font(40, heavy=False)
            n = int(len(s["text"]) * max(0.0, min(1.0, (t - s["at"]) / s.get("dur", 1.5))))
            shown = s["text"][:n]
            yy = 8
            for ln in self.wrap(s["text"], f, inner):
                part = shown[:len(ln)]
                shown = shown[len(ln) + 1:]
                d.text((x, yy), part, font=f, fill=ink)
                yy += 52


def board(b, kind, bg=None):
    """A clip's frame on the brand page (owner 2026-11-20: b-roll must not fill the screen and blend with the brand colours).
    window = the same app-window board as the real screens, the clip inside it; split = the clip across the top, page below.
    Returns the page image, the clip's rect (x, y, w, h) and a rounded mask."""
    img = page_image(b)
    d = ImageDraw.Draw(img)
    if kind in ("window", "window_s"):   # window_s: a smaller app window (ox8erlin V25/V32: window size varies shot to shot)
        x0, y0, bw, ih = (60, TOP - 20, W - 120, BOTTOM - TOP + 120) if kind == "window" else (130, TOP + 20, W - 260, 520)
        d.rounded_rectangle([x0, y0, x0 + bw, y0 + ih + 90], 34, fill=(250, 248, 245), outline=(20, 20, 20), width=5)
        for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            d.ellipse([x0 + 34 + i * 46, y0 + 26, x0 + 66 + i * 46, y0 + 58], fill=c)
        x, y, w, h, r = x0 + 20, y0 + 72, bw - 40, ih, 18
    elif kind == "card":                 # a photo card with a white border (ox8erlin V31)
        x0, y0, bw, bh = (W - 760) // 2, TOP - 10, 760, 640
        d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], 30, fill=(250, 248, 245))
        x, y, w, h, r = x0 + 16, y0 + 16, bw - 32, bh - 32, 20
    elif kind == "titled":               # a bold title over the picture (other creators' V09/V10/V15): bg "title", accent word in "accent"
        bw = W - 160
        f = b.font(76)
        title = (bg or {}).get("title", "")
        x = (W - d.textlength(title, font=f)) / 2
        for wd in title.split(" "):
            d.text((x, TOP - 60), wd, font=f, fill=b.accent if wd in (bg or {}).get("accent", []) else b.text)
            x += d.textlength(wd + " ", font=f)
        x, y, w, h, r = 80, TOP + 60, bw, 600, 26
    elif kind == "post":                 # a generic social post card (no platform logo): avatar, handle, picture, action row
        x0, y0, bw = (W - 760) // 2, TOP - 60, 760
        mh = 560
        d.rounded_rectangle([x0, y0, x0 + bw, y0 + 100 + mh + 90], 28, fill=(250, 248, 245))
        d.ellipse([x0 + 24, y0 + 22, x0 + 80, y0 + 78], fill=b.tint)
        d.text((x0 + 100, y0 + 30), "@yourbusiness", font=b.font(36, heavy=False), fill=(20, 20, 20))
        for i in range(3):
            d.ellipse([x0 + bw - 70 + i * 16, y0 + 46, x0 + bw - 62 + i * 16, y0 + 54], fill=(20, 20, 20))
        fy = y0 + 100 + mh + 24
        hx = x0 + 30   # heart, speech bubble, paper plane as plain outlines
        d.polygon([(hx + 21, fy + 40), (hx, fy + 16), (hx + 6, fy + 2), (hx + 21, fy + 10), (hx + 36, fy + 2), (hx + 42, fy + 16)], outline=(20, 20, 20), width=4)
        d.ellipse([hx + 70, fy, hx + 112, fy + 40], outline=(20, 20, 20), width=4)
        d.polygon([(hx + 140, fy + 20), (hx + 184, fy), (hx + 166, fy + 42)], outline=(20, 20, 20), width=4)
        x, y, w, h, r = x0, y0 + 100, bw, mh, 0
    elif kind in ("story", "player", "polaroid", "tv", "widget", "bubble"):   # 2026-11-24: containers for a Pinterest clip, ideas from UI refs
        acc_ = b.accent if b.accent != b.canvas else b.text
        light_ = (244, 241, 238)
        if kind == "story":      # Instagram-story look: progress segments, avatar + handle, tall clip (no platform logo)
            x0, y0, bw, bh = (W - 560) // 2, TOP - 70, 560, 760
            d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], 44, fill=(14, 14, 14))
            for i in range(4):
                d.rounded_rectangle([x0 + 24 + i * 128, y0 + 20, x0 + 24 + i * 128 + 116, y0 + 28], 4, fill=light_ if i < 2 else (90, 90, 90))
            d.ellipse([x0 + 24, y0 + 44, x0 + 80, y0 + 100], fill=acc_)
            d.text((x0 + 96, y0 + 52), "@yourbusiness", font=b.font(34, heavy=False), fill=light_)
            x, y, w, h, r = x0 + 12, y0 + 116, bw - 24, bh - 128, 32
        elif kind == "player":   # a video player: control bar with play button and progress under the clip
            x0, y0, bw, vh = 70, TOP - 10, W - 140, 560
            d.rounded_rectangle([x0, y0, x0 + bw, y0 + vh + 130], 34, fill=(14, 14, 14))
            by = y0 + vh + 62
            d.polygon([(x0 + 40, by - 18), (x0 + 40, by + 18), (x0 + 72, by)], fill=light_)
            d.rounded_rectangle([x0 + 100, by - 5, x0 + bw - 110, by + 5], 5, fill=(90, 90, 90))
            d.rounded_rectangle([x0 + 100, by - 5, x0 + 100 + int((bw - 210) * 0.38), by + 5], 5, fill=acc_)
            d.ellipse([x0 + 100 + int((bw - 210) * 0.38) - 12, by - 12, x0 + 100 + int((bw - 210) * 0.38) + 12, by + 12], fill=light_)
            x, y, w, h, r = x0 + 14, y0 + 14, bw - 28, vh, 26
        elif kind == "polaroid": # a print with a thick border and a strip of tape
            x0, y0, bw, bh = (W - 720) // 2, TOP - 10, 720, 700
            d.rectangle([x0, y0, x0 + bw, y0 + bh], fill=(250, 248, 245))
            d.rectangle([x0 + bw // 2 - 90, y0 - 24, x0 + bw // 2 + 90, y0 + 20], fill=b.tint)
            x, y, w, h, r = x0 + 26, y0 + 26, bw - 52, bh - 150, 0
        elif kind == "tv":       # a small television on a stand
            x0, y0, bw, bh = 80, TOP - 10, W - 160, 600
            d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh + 30], 40, fill=(30, 30, 30), outline=(70, 70, 70), width=6)
            d.rectangle([W // 2 - 120, y0 + bh + 30, W // 2 + 120, y0 + bh + 70], fill=(60, 60, 60))
            d.rounded_rectangle([W // 2 - 220, y0 + bh + 70, W // 2 + 220, y0 + bh + 92], 10, fill=(60, 60, 60))
            x, y, w, h, r = x0 + 22, y0 + 22, bw - 44, bh - 22, 18
        elif kind == "widget":   # a rounded widget: label chip on top, thin progress bar at the bottom
            x0, y0, bw, bh = 90, TOP - 20, W - 180, 680
            d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], 44, fill=(250, 248, 245))
            chip = (bg or {}).get("chip", "NOW")
            fc = b.font(30)
            cw_ = int(d.textlength(chip, font=fc)) + 56
            d.rounded_rectangle([x0 + 28, y0 + 22, x0 + 28 + cw_, y0 + 76], 27, fill=acc_)
            d.text((x0 + 56, y0 + 32), chip, font=fc, fill=light_)
            d.rounded_rectangle([x0 + 28, y0 + bh - 50, x0 + bw - 28, y0 + bh - 34], 8, fill=(220, 218, 214))
            d.rounded_rectangle([x0 + 28, y0 + bh - 50, x0 + 28 + int((bw - 56) * 0.62), y0 + bh - 34], 8, fill=acc_)
            x, y, w, h, r = x0 + 20, y0 + 96, bw - 40, bh - 96 - 70, 28
        else:                    # bubble: the clip inside a speech bubble with a tail
            x0, y0, bw, bh = 110, TOP - 10, W - 220, 600
            d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], 60, fill=acc_)
            d.polygon([(x0 + 80, y0 + bh - 4), (x0 + 40, y0 + bh + 70), (x0 + 170, y0 + bh - 4)], fill=acc_)
            x, y, w, h, r = x0 + 18, y0 + 18, bw - 36, bh - 36, 46
    elif kind == "phone":                # a phone frame, the clip as its screen
        x0, y0, bw, bh = (W - 400) // 2, TOP - 60, 400, 760
        d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], 56, fill=(14, 14, 14))
        x, y, w, h, r = x0 + 16, y0 + 16, bw - 32, bh - 32, 42
    else:
        x, y, w, h, r = 0, 0, W, 840, 0
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], r, fill=255)
    return img, (x, y, w, h), m


def world_shot(ws, bg, allow_pending=False):
    p = Path(ws) / "01-brand/style-references/video/world/video_world.json"
    doc = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    shot = next((s for s in doc.get("shots", []) if s["id"] == bg.get("shot")), None)
    if not doc.get("approved") or not shot:
        sys.exit(f"world shot {bg.get('shot')} is not in an approved video_world.json")
    if shot.get("status", "approved") != "approved":
        if not allow_pending:
            sys.exit(f"world shot {shot['id']} is pending the owner's approval: only a review render may use it (allow_pending)")
        print(f"note: using world shot {shot['id']}, still pending the owner's approval (review render)", file=sys.stderr)
    return Path(ws) / "01-brand" / shot["clip"], shot.get("text_zone") or [0.09, 0.25]


def world_title(b, bg, zone):
    """Headline lines over a world shot, inside its text_zone above the caption: brand heading font, accent words in
    orange, a soft dark band behind so they read on any frame."""
    y0, y1 = int(H * zone[0]), int(H * zone[1]) - 130
    lines = bg["lines"]
    size = min(96, max(48, (y1 - y0) // max(1, len(lines)) - 14))
    f = b.font(size)
    im = Image.new("RGBA", (W, max(1, y1 - y0)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lh = size + 14
    top = max(0, (im.height - lh * len(lines)) // 2)
    band = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(band).rounded_rectangle([60, max(0, top - 18), W - 60, min(im.height - 1, top + lh * len(lines) + 10)], 28, fill=(8, 20, 20, 150))
    im.alpha_composite(band)
    for i, ln in enumerate(lines):
        words = ln.split(" ")
        widths = [d.textlength(w + " ", font=f) for w in words]
        x = (W - sum(widths)) // 2
        for w, wd in zip(words, widths):
            d.text((x, top + i * lh), w, font=f, fill=b.accent if w in bg.get("accent", []) else b.text)
            x += wd
    return im, (0, y0)


def pose_layer(path, side, scale, sink=0.0):
    """sink (2026-11-24, ox8erlin): the share of the pose height pushed below the frame's bottom edge, so a big mascot is cut
    at the knees (ox8erlin shows its mascot large and waist-up). 0 = feet on the bottom edge as before."""
    p = Image.open(path).convert("RGBA")
    p = p.crop(p.getchannel("A").getbbox())
    h = int(H * scale)
    p = p.resize((int(p.width * h / p.height), h), Image.LANCZOS)
    x = {"left": 30, "right": W - p.width - 30}.get(side, (W - p.width) // 2)
    return p, (x, H - h + 20 + int(h * sink))


def emote_layer(b, w, h, side):
    """Reaction marks (ox8erlin V36/V37): three short accent strokes beside the head, on the side away from the frame edge."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = int(w * (0.86 if side != "right" else 0.14))
    sgn = 1 if side != "right" else -1
    for ang in (-50, -20, 10):
        a = np.radians(ang)
        x0, y0 = cx + sgn * 20 * np.cos(a), int(h * 0.12) + 20 * np.sin(a)
        d.line([(x0, y0), (x0 + sgn * 60 * np.cos(a), y0 + 60 * np.sin(a))], fill=b.accent, width=12)
    return im


UI_KINDS = ("notify", "chat", "toggle", "progress", "ticklist", "kinetic")


def _ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def ui_layer(b, bg, dt):
    """Animated brand UI in the card area, drawn every frame (2026-11-24; ideas from the brand's ui-elements refs and a Pinterest
    UI-idea search, drawn in our own colours, never copied). dt = seconds into the shot.
      notify    {items: [[title, text], ...]}    toasts drop in one by one, newest on top
      chat      {msgs: [[me|them, text], ...], typing: true}   bubbles pop in, then typing dots
      toggle    {off: label, on: label, at: 0.45}             a big switch flips from off to on
      progress  {label, value: 0-100, unit}                   a bar fills and the number counts up
      ticklist  {title, items: [...]}                          items tick one by one (the static "checklist" kind is older)
      kinetic   {word, rows: 7}                                the word repeated in rows, the middle row inverted"""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    dark = sum(b.canvas) / 3 < 128
    panel, ink, sub = ((244, 241, 238), (8, 20, 20), (110, 118, 118)) if dark else ((14, 26, 26), (244, 241, 238), (150, 160, 160))
    acc = b.accent if b.accent != b.canvas else b.text
    k = bg["kind"]
    if k == "notify":
        items = bg["items"][:4]
        for i, (title, text) in enumerate(items):
            q = _ease((dt - 0.12 - i * 0.22) / 0.25)
            if q <= 0:
                continue
            row = len(items) - 1 - i                      # the newest sits on top
            y = TOP + 20 + row * 150 - int((1 - q) * 60)
            x0, x1 = 90, W - 90
            box = Image.new("RGBA", (x1 - x0, 128), (0, 0, 0, 0))
            bd = ImageDraw.Draw(box)
            bd.rounded_rectangle([0, 0, x1 - x0 - 1, 127], 30, fill=panel + (int(245 * q),))
            bd.ellipse([24, 30, 92, 98], fill=acc + (int(255 * q),))
            bd.text((116, 22), title, font=b.font(40), fill=ink + (int(255 * q),))
            bd.text((116, 70), text, font=b.font(34, heavy=False), fill=sub + (int(255 * q),))
            im.alpha_composite(box, (x0, y))
    elif k == "chat":
        y = TOP
        for i, (who, text) in enumerate(bg["msgs"][:4]):
            q = _ease((dt - 0.1 - i * 0.35) / 0.2)
            if q <= 0:
                break
            f = b.font(44, heavy=False)
            tw = int(d.textlength(text, font=f)) + 60
            me = who == "me"
            x0 = W - 90 - tw if me else 90
            sc = 0.6 + 0.4 * q
            bw_, bh_ = int(tw * sc), int(96 * sc)
            bx = x0 + (tw - bw_) // (1 if me else 2 ** 30)
            d.rounded_rectangle([bx, y, bx + bw_, y + bh_], 40, fill=acc if me else panel)
            if q > 0.7:
                d.text((bx + 30, y + 20), text, font=f, fill=(244, 241, 238) if me else ink)
            y += 126
        n = len(bg["msgs"][:4])
        if bg.get("typing") and dt > 0.1 + n * 0.35:
            d.rounded_rectangle([90, y, 290, y + 96], 40, fill=panel)
            for j in range(3):
                a = 0.5 + 0.5 * np.sin((dt * 8) - j * 0.9)
                d.ellipse([130 + j * 50, y + 34, 158 + j * 50, y + 62], fill=tuple(int(c * (0.5 + 0.5 * a)) for c in sub))
    elif k == "toggle":
        q = _ease((dt - bg.get("at", 0.45)) / 0.25)
        tw_, th_ = 600, 280
        x0, y0 = (W - tw_) // 2, TOP + 120
        off_c = (120, 128, 128)
        col = tuple(int(off_c[c] + (acc[c] - off_c[c]) * q) for c in range(3))
        d.rounded_rectangle([x0, y0, x0 + tw_, y0 + th_], th_ // 2, fill=col)
        kx = x0 + 20 + int((tw_ - th_) * q)
        d.ellipse([kx, y0 + 20, kx + th_ - 40, y0 + th_ - 20], fill=(244, 241, 238))
        lab = bg["on"] if q > 0.5 else bg["off"]
        centred(d, y0 - 110, lab, b.font(80), b.text)
    elif k == "progress":
        q = _ease((dt - 0.15) / 0.9)
        v = bg.get("value", 100) * q
        x0, y0, bw_ = 110, TOP + 220, W - 220
        centred(d, TOP + 30, f"{int(round(v))}{bg.get('unit', '')}", b.font(150), acc)
        d.rounded_rectangle([x0, y0, x0 + bw_, y0 + 70], 35, fill=panel)
        d.rounded_rectangle([x0, y0, x0 + max(70, int(bw_ * v / 100)), y0 + 70], 35, fill=acc)
        centred(d, y0 + 100, bg.get("label", ""), b.font(52, heavy=False), b.text)
    elif k == "ticklist":
        x0, y0 = 120, TOP + 10
        d.rounded_rectangle([x0 - 30, y0, W - 90, y0 + 120 + 110 * len(bg["items"])], 36, fill=panel)
        d.text((x0, y0 + 26), bg.get("title", ""), font=b.font(56), fill=ink)
        for i, it in enumerate(bg["items"]):
            y = y0 + 130 + i * 110
            q = _ease((dt - 0.25 - i * 0.3) / 0.15)
            d.ellipse([x0, y, x0 + 64, y + 64], outline=sub, width=6, fill=acc if q > 0.5 else None)
            if q > 0.5:
                d.line([(x0 + 14, y + 34), (x0 + 28, y + 48), (x0 + 52, y + 18)], fill=(244, 241, 238), width=8)
            d.text((x0 + 96, y + 4), it, font=b.font(48, heavy=False), fill=ink if q <= 0.5 else sub)
    elif k == "kinetic":
        word = bg["word"].upper()
        rows = bg.get("rows", 7)
        f = b.font(130)
        lh = 118
        y0 = TOP - 40
        mid = rows // 2
        for r in range(rows):
            off = int((dt * 220) * (1 if r % 2 else -1)) % 600
            y = y0 + r * lh
            tw = d.textlength(word + " ", font=f)
            if r == mid:
                d.rectangle([0, y + 8, W, y + lh + 4], fill=acc)
            for n in range(-1, int(W / tw) + 3):
                d.text((n * tw - off, y), word, font=f, fill=(244, 241, 238) if r == mid else b.text)
    return im


def sticker_layer(b, st):
    """A callout sticker (ox8erlin V33 'best AI model?' + arrow): Cloud White label, Night Teal words, a Burnt Signal border and
    an arrow pointing at the picture. st = {text, x, y (fractions of the frame for the label's centre), rot (degrees),
    arrow: left | right | down | none, at (seconds into the shot)}. Returns the RGBA image and its top-left position."""
    f = b.font(54)
    d0 = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    tw = int(d0.textlength(st["text"], font=f))
    lw, lh = tw + 60, 96
    pad = 120
    im = Image.new("RGBA", (lw + 2 * pad, lh + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([pad, pad, pad + lw, pad + lh], 22, fill=b.text if b.text != b.canvas else (244, 241, 238), outline=b.shade, width=6)
    d.text((pad + 30, pad + 14), st["text"], font=f, fill=b.canvas if b.canvas != b.text else (8, 20, 20))
    a = st.get("arrow", "down")
    cx, cy = pad + lw // 2, pad + lh // 2
    end = {"left": (pad - 90, cy + 40), "right": (pad + lw + 90, cy + 40), "down": (cx - 40, pad + lh + 100)}.get(a)
    if end:
        start = {"left": (pad, cy), "right": (pad + lw, cy), "down": (cx, pad + lh)}[a]
        d.line([start, end], fill=b.shade, width=8)
        ang = np.arctan2(end[1] - start[1], end[0] - start[0])
        for da in (2.6, -2.6):
            d.line([end, (end[0] + 34 * np.cos(ang + da), end[1] + 34 * np.sin(ang + da))], fill=b.shade, width=8)
    im = im.rotate(st.get("rot", -5), resample=Image.BICUBIC, expand=False)
    return im, (int(W * st["x"]) - im.width // 2, int(H * st["y"]) - im.height // 2)


def caption_layer(b, text, emph, style="box", base=None):
    """box: 1-3 words in the page's accent box (white words); emph swaps to the page's text colour.
    plain: large words straight on the page, no box (mascot beats, v3 rule 13)."""
    d0 = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    light = (base or b).text if base else b.text
    if style == "plain":
        f = b.font(96)
        tw = d0.textlength(text, font=f)
        im = Image.new("RGBA", (int(tw) + 20, 130), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 6), text, font=f, fill=b.text)
        return im
    f = b.font(66)
    tw = d0.textlength(text, font=f)
    im = Image.new("RGBA", (int(tw) + 56, 104), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fill, ink = (b.text, b.canvas) if emph else (b.accent, light)
    if fill == b.canvas:   # never a box the same colour as the page
        fill, ink = b.text, b.canvas
    d.rounded_rectangle([0, 0, im.width - 1, im.height - 1], 18, fill=fill)
    d.text((28, 10), text, font=f, fill=ink)
    return im


CARRY = {"match": ("tr_at", 0.4), "grow": ("tr_from", 0.35), "mask": ("tr_word", 1.0)}   # tr: (key it needs, default seconds)


def carry(b, prev, new, s, q):
    """One frame of a carry-over entrance, q from 0 (the outgoing picture) to 1 (the new one). RGBA in, RGBA out."""
    if q >= 1:
        return new
    p = q * q * (3 - 2 * q)
    if s["tr"] == "match":
        x, y, r = s["tr_at"]
        cx, cy, r = x * W, y * H, r * W
        a = Image.new("L", (W, H), int(255 * max(0.0, (p - 0.35) / 0.65)))
        ImageDraw.Draw(a).ellipse([cx - r, cy - r, cx + r, cy + r], fill=int(255 * min(1.0, p / 0.65)))
        return Image.composite(new, prev, a)
    if s["tr"] == "grow":
        x, y, w, h = s["tr_from"]
        rx, ry = int(x * W * (1 - p)), int(y * H * (1 - p))
        rw, rh = max(2, int(w * W + (W - w * W) * p)), max(2, int(h * H + (H - h * H) * p))
        k = max(rw / W, rh / H)                                     # cover the box, never stretch the picture
        sw, sh = max(rw, int(W * k)), max(rh, int(H * k))
        piece = new.resize((sw, sh), Image.BILINEAR).crop(((sw - rw) // 2, (sh - rh) // 2, (sw - rw) // 2 + rw, (sh - rh) // 2 + rh))
        m = Image.new("L", (rw, rh), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, rw - 1, rh - 1], int(36 * (1 - p)), fill=int(255 * min(1.0, q / 0.2)))   # fades in over the old card: no pop
        out = prev.copy()
        out.paste(piece, (rx, ry), m)
        return out
    # mask: 0-0.25 the word arrives on the plain page, 0.25-0.55 the new picture fills the letters from the foot up,
    # 0.55-1 the letters zoom; the last fifth fades to the full picture so no gap between letters can be left over
    cy = (TOP + BOTTOM) // 2                                       # the word sits in the card area: above the mascot, on the picture
    if "_big" not in s:                                             # the letters, drawn once at 4x so the zoom stays sharp
        width = ImageDraw.Draw(Image.new("L", (1, 1))).textlength(s["tr_word"], font=b.font(400))
        f = b.font(min(1600, int(400 * 0.82 * W * 4 / max(1, width))))
        big = Image.new("L", (W * 4, H * 4), 0)
        ImageDraw.Draw(big).text((W * 2, cy * 4), s["tr_word"], font=f, fill=255, anchor="mm")
        s["_big"] = big
    z = 14.0 ** max(0.0, (q - 0.55) / 0.45)
    bw, bh = W * 4 / z, H * 4 / z
    m = s["_big"].resize((W, H), Image.BILINEAR, box=((W * 4 - bw) / 2, cy * 4 - bh * cy / H, (W * 4 + bw) / 2, cy * 4 + bh * (1 - cy / H)))
    page = Image.new("RGBA", (W, H), tuple(b.canvas[:3]) + (255,))
    page.paste(Image.new("RGBA", (W, H), tuple(b.text[:3]) + (255,)), (0, 0), m)
    if q < 0.25:
        return Image.blend(prev, page, q / 0.25)
    if q < 0.55:                                                    # only the lower part of each letter is filled yet
        box = s["_big"].getbbox()
        top, foot = box[1] / 4, box[3] / 4
        ImageDraw.Draw(m).rectangle([0, 0, W, int(foot - (foot - top) * (q - 0.25) / 0.3)], fill=0)
    out = Image.composite(new, page, m)
    return Image.blend(out, new, max(0.0, (q - 0.8) / 0.2))


def push_view(card_im, prog, push=None):
    """The slow push into a shot's card. push None = the old fixed 0.035 on whole pixels, so old plans render byte for byte.
    With a number: sub-pixel steps, and on a flat page the words are never pushed off the sides (the card starts smaller
    instead of ending bigger)."""
    mid = (TOP + BOTTOM) / 2
    if push is None:
        z = 1.0 + 0.035 * prog
        cw, ch = int(W / z), int(H / z)
        cx, cy = (W - cw) // 2, max(0, int(mid - ch * mid / H))
        return card_im.crop((cx, cy, cx + cw, cy + ch)).resize((W, H), Image.BILINEAR)
    card_im = card_im.convert("RGB")
    bg = card_im.getpixel((2, 2))
    z0 = 1.0
    if all(card_im.getpixel(p) == bg for p in ((W - 3, 2), (2, H - 3), (W - 3, H - 3))):
        box = ImageChops.difference(card_im, Image.new("RGB", (W, H), bg)).convert("L").point(lambda v: 255 if v > 24 else 0).getbbox()
        if box:
            safe = max(1.0, (W / 2 - 44) / max(1, W / 2 - box[0], box[2] - W / 2))
            z0 = min(1.0 + push, safe) - push
    z = z0 + push * prog
    return card_im.transform((W, H), Image.AFFINE, (1 / z, 0, W / 2 - W / 2 / z, 0, 1 / z, mid - mid / z), Image.BILINEAR, fillcolor=bg)


def selftest():
    # push: no field = the old crop, 0 = no movement, a bigger number moves further
    ruled = Image.new("RGB", (W, H))
    ImageDraw.Draw(ruled).rectangle([200, 300, 880, 700], fill=(255, 255, 255))
    old_w, old_h = int(W / 1.035), int(H / 1.035)
    old_y = int((TOP + BOTTOM) / 2 - old_h * ((TOP + BOTTOM) / 2) / H)
    old = ruled.crop(((W - old_w) // 2, old_y, (W - old_w) // 2 + old_w, old_y + old_h)).resize((W, H), Image.BILINEAR)
    assert push_view(ruled, 1.0).tobytes() == old.tobytes(), "a plan without push must render as before"
    assert push_view(ruled, 1.0, 0).tobytes() == ruled.tobytes()
    wide = Image.new("RGB", (W, H))
    ImageDraw.Draw(wide).rectangle([70, 300, 1010, 700], fill=(255, 255, 255))
    solid = lambda q: push_view(wide, q, 0.3).convert("L").point(lambda v: 255 if v > 127 else 0).getbbox()
    assert solid(1.0)[0] >= 40 and solid(1.0)[2] <= W - 40 and solid(0.0)[0] > 150, "a wide card must start smaller, not be cut off"
    left = lambda p: push_view(ruled, 1.0, p).convert("L").point(lambda v: 255 if v > 127 else 0).getbbox()[0]
    assert left(0.2) < left(0.035) < left(0), "a stronger push must move the card's edge further"

    class B:
        canvas, text = (10, 10, 10), (240, 240, 240)
        font = staticmethod(lambda n, heavy=True: ImageFont.truetype("arialbd.ttf", n))
    a, z = Image.new("RGBA", (W, H), (200, 0, 0, 255)), Image.new("RGBA", (W, H), (0, 0, 200, 255))
    specs = {"match": {"tr_at": [0.5, 0.4, 0.15]}, "grow": {"tr_from": [0.1, 0.5, 0.4, 0.1]}, "mask": {"tr_word": "OPEN"}}
    for kind, spec in specs.items():
        s = {"tr": kind, **spec}
        first, mid, end = (carry(B, a, z, s, q) for q in (0.0, 0.5, 1.0))
        assert first.tobytes() == a.tobytes(), kind + ": does not start on the outgoing picture"
        assert end.tobytes() == z.tobytes(), kind + ": does not end on the new picture"
        assert mid.tobytes() not in (a.tobytes(), z.tobytes()), kind + ": no in-between frame"
        assert carry(B, a, z, s, 0.99).getpixel((5, 5))[2] > 150, kind + ": the corner has not arrived by the end"
    # palette model + text_on (2026-11-30)
    pb = B()
    pb.canvas, pb.text, pb.accent, pb.tint, pb.shade, pb.cool, pb.grad = (8, 20, 20), (244, 241, 238), (249, 77, 25), (255, 138, 92), (184, 50, 12), (31, 181, 201), None
    pb.slot_rgb = {"deep_foundation": pb.canvas, "temperature_neutral": pb.text, "primary": pb.accent, "shade": pb.shade}
    pb.text_on = {"primary": {"headline": ["deep_foundation"]}, "shade": {"headline": ["temperature_neutral"]},
                  "deep_foundation": {"headline": ["temperature_neutral", "primary"]}}
    pb.warned, pb.model = set(), "core_and_shades"
    assert themed(pb, "orange").text == pb.canvas, "text not swapped to a colour text_on allows"
    assert themed(pb, "white").text == pb.canvas, "a page with no text_on row must keep its colours"
    assert themed(pb, "depth").text == pb.text, "gradient page: text must read on both ends"
    assert GRADS["depth"](pb)[0] == pb.shade, "core_and_shades must keep complement off the depth page"
    pb.model = "six_seats"
    assert page_slots(pb, "power") == ["primary", "primary_shadow"] and GRADS["depth"](pb)[0] == pb.cool
    pb.model = "core_and_shades"
    pb.model = "full_six"
    assert GRADS["depth"](pb)[0] == pb.cool
    # A-E (2026-12-01): back() overshoots then settles; head words land on their time; a live row ticks on done_at
    assert abs(back(0)) < 1e-9 and abs(back(1) - 1) < 1e-9 and max(back(x / 50) for x in range(51)) > 1.05, "ease-out-back must overshoot"
    pb.font = B.font
    hd = Head(pb, {"kicker": "k", "text": ["ab cd"], "at": [1.0, 2.0]}, 0.0)
    f0, f1 = (Image.new("RGBA", (W, H), (0, 0, 0, 0)) for _ in range(2))
    hd.draw(f0, 1.5)
    hd.draw(f1, 2.5)
    assert f1.getbbox()[2] > f0.getbbox()[2], "the second headline word must appear only at its time"
    lv = Live(pb, {"kind": "live", "steps": [{"at": 0.0, "type": "row", "text": "x", "done_at": 1.0}]})
    acc_on = lambda im: sum(1 for p in im.getdata() if p[:3] == pb.accent)
    assert acc_on(lv.draw(0.9)) == 0 and acc_on(lv.draw(1.5)) > 0, "the row must tick only after done_at"
    print("selftest ok")


def main(plan_path):
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    b = Brand(plan["workspace"])
    shots = plan["shots"]
    for i, x in enumerate(shots):   # fail before rendering, not halfway through
        need = CARRY.get(x.get("tr"), (None,))[0]
        if need and not x.get(need):
            sys.exit(f'shot {i + 1}: "tr": "{x["tr"]}" needs "{need}" (see the notes at the top of presenter_reel.py)')
        if "push" in x and not (isinstance(x["push"], (int, float)) and 0 <= x["push"] <= 0.4):
            sys.exit(f'shot {i + 1}: "push" must be a number from 0 to 0.4, got {x["push"]!r}')
    dur = shots[-1]["end"] + float(plan.get("tail", 0))
    shots[-1]["end"] = dur
    world = [s["bg"]["kind"] in ("world", "clip") for s in shots]   # both play a video behind the pose, muted
    themes = [themed(b, s.get("page", "dark")) for s in shots]
    cards = [None if w or s["bg"]["kind"] == "live" else card(th, s["bg"]) for s, w, th in zip(shots, world, themes)]
    # parts A-C/E (2026-12-01), usable by any reel: bg kind "live" (a card that grows on its spoken words; shots sharing a
    # bg "id" keep the same card), per-shot "head" (headline words land when said), plan "pose_pop": "back" (overshoot)
    lives, heads = [], []
    for i, (s, th) in enumerate(zip(shots, themes)):
        same = i and s["bg"].get("id") and s["bg"].get("id") == shots[i - 1]["bg"].get("id")
        lives.append((lives[-1] if same else Live(th, s["bg"])) if s["bg"]["kind"] == "live" else None)
        heads.append(Head(th, s["head"], s["start"]) if s.get("head") else None)
    boards = [board(th, s["bg"]["frame"], s["bg"]) if s["bg"]["kind"] == "clip" and s["bg"].get("frame") in ("window", "window_s", "split", "card", "phone", "post", "titled", "story", "player", "polaroid", "tv", "widget", "bubble") else None
              for s, th in zip(shots, themes)]
    capcache = {}
    # clip (2026-11-20): any video file, e.g. Pinterest b-roll, cover-fitted to 9:16; captions sit at the normal caption line
    wsh = [((Path(s["bg"]["path"]), None) if s["bg"]["kind"] == "clip" else world_shot(plan["workspace"], s["bg"], plan.get("allow_pending")))
           if w else None for s, w in zip(shots, world)]
    clips = [x[0] if x else None for x in wsh]
    zones = [x[1] if x else None for x in wsh]
    titles = [world_title(b, s["bg"], z) if z and s["bg"].get("lines") else None for s, z in zip(shots, zones)]
    reader, reader_si = None, None
    poses = [pose_layer(s["pose"], s.get("side", "center"), s.get("scale", 0.46), s.get("sink", 0.0)) if s.get("pose") else None for s in shots]
    emotes = {}
    caps = [(c["start"], c["end"], c) for c in plan.get("captions", [])]
    # no mascot on a shot (fl-04 2026-11-23): the card area was made for a mascot below it, so the content is moved to the
    # middle of the frame. Measured once per shot (the push-in would make it jump); world shots and full-frame video fill the frame.
    centre = [not s.get("pose") and s["bg"]["kind"] not in ("world", "full") and not (s["bg"]["kind"] == "clip" and not boards[k])
              for k, s in enumerate(shots)]
    dys = {}
    logo = None
    if plan.get("logo"):
        lz = plan.get("logo_zone") or {"x_pct": (W - 100 - 48) / W, "y_pct": 56 / H, "w_pct": 100 / W}      # old fixed spot only when the plan gave none
        lw = max(24, int(W * lz["w_pct"]))
        logo = Image.open(plan["logo"]).convert("RGBA").resize((lw, lw), Image.LANCZOS)
        logo_xy = (int(W * lz["x_pct"]), int(H * lz["y_pct"]))
        busy = []                                                           # how detailed the picture under the logo is (0 = flat), sampled twice a second
    out = Path(plan["out"])
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if plan.get("audio"):
        cmd += ["-i", plan["audio"], "-filter_complex", f"[1:a]apad=whole_dur={dur:.3f}[a]", "-map", "0:v", "-map", "[a]", "-c:a", "aac", "-b:a", "160k"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-t", f"{dur:.3f}", "-movflags", "+faststart", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(round(dur * FPS))
    TR = float(plan.get("transition_s", 0.22))
    yy, xx = np.mgrid[0:H, 0:W]
    glow = np.clip(1.15 - np.hypot((xx - W * 0.15) / W, (yy - H * 0.35) / H) * 1.6, 0, 1)[..., None]
    leak = Image.fromarray(np.concatenate([(np.array(b.text) * glow + np.array(b.tint) * (1 - glow)).astype(np.uint8),
                                           (glow * 235).astype(np.uint8)], axis=2), "RGBA")   # Soft Ember with a Cloud White core
    blank = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    prev_bg = cur_bg = None
    last_si = -1
    burns = {}   # tr_clip path -> its frames at 9:16 (the library's landscape burns are cover-cropped)
    for s in shots:
        c = s.get("tr_clip")
        if s.get("tr") == "burn" and c and c not in burns:
            raw = subprocess.run(["ffmpeg", "-v", "error", "-i", c, "-vf", f"scale=-2:{H},crop={W}:{H},fps={FPS}", "-f", "rawvideo",
                                  "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
            burns[c] = [Image.frombytes("RGB", (W, H), raw[i:i + W * H * 3]) for i in range(0, len(raw) - W * H * 3 + 1, W * H * 3)]
    stickers = [sticker_layer(b, s["sticker"]) if s.get("sticker") else None for s in shots]
    si = 0
    for fr in range(n):
        t = fr / FPS
        while si < len(shots) - 1 and t >= shots[si]["end"]:
            si += 1
        s = shots[si]
        prog = (t - s["start"]) / max(0.01, s["end"] - s["start"])
        if lives[si]:   # a living card on the shot's page; it lands with weight (C) when its id is new
            frame = page_image(themes[si]).convert("RGBA")
            lay = lives[si].draw(t)
            new = si == 0 or lives[si] is not lives[si - 1]
            frame.alpha_composite(placed(lay, (t - s["start"]) / ENTER_S) if new else lay)
        elif clips[si]:   # a world shot or a clip: read its frames in order while this shot lasts
            cw_, ch_ = boards[si][1][2:] if boards[si] else (W, H)
            pan = s["bg"]["kind"] == "clip" and s["bg"].get("pan", True)   # "pan": false = a clip that already moves (image-to-video) is not zoomed; 2026-11-24 (ox8erlin): a picture never sits still: read it 12 % larger and pan left to right
            rw, rh = (int(cw_ * 1.12) // 2 * 2, int(ch_ * 1.12) // 2 * 2) if pan else (cw_, ch_)
            if reader_si != si:
                if reader:
                    reader.kill()
                reader = subprocess.Popen(["ffmpeg", "-v", "error", "-stream_loop", "-1", "-ss", str(s["bg"].get("offset", 0)), "-i", str(clips[si]),
                                           "-an", "-vf", f"scale={rw}:{rh}:force_original_aspect_ratio=increase,crop={rw}:{rh}",
                                           "-f", "rawvideo", "-pix_fmt", "rgb24", "-r", str(FPS), "-"], stdout=subprocess.PIPE)
                reader_si = si
            vid = Image.frombytes("RGB", (rw, rh), reader.stdout.read(rw * rh * 3))
            if pan:
                ox, oy = int((rw - cw_) * prog), (rh - ch_) // 2
                vid = vid.crop((ox, oy, ox + cw_, oy + ch_))
            if boards[si]:
                frame = boards[si][0].convert("RGBA")
                frame.paste(vid, boards[si][1][:2], boards[si][2])
            else:
                frame = vid.convert("RGBA")
            if titles[si]:
                frame.alpha_composite(titles[si][0], titles[si][1])
        else:
            frame = push_view(cards[si], prog, s.get("push")).convert("RGBA")   # the slow push: the card's own movement
            if s["bg"]["kind"] in UI_KINDS:
                frame.alpha_composite(ui_layer(themes[si], s["bg"], t - s["start"]))
        if heads[si]:   # B: headline words land when they are said
            heads[si].draw(frame, t)
        # transitions (2026-11-24, ox8erlin study): "tr" per shot = swipe (the new shot slides in from the left over the old one),
        # flash (a Soft Ember light leak, 3 frames), punch (a quick zoom-out from 108 %), cut (default). TR seconds long.
        if si != last_si:
            prev_bg, last_si = cur_bg, si
        cur_bg = frame.copy()   # the picture only: the mascot and the caption are drawn on top afterwards, never swiped
        dt = t - s["start"]
        tr = s.get("tr", "cut")
        tr_s = min(float(s.get("tr_s", CARRY[tr][1])), s["end"] - s["start"]) if tr in CARRY else TR
        p = 1 - (1 - min(1.0, dt / tr_s)) ** 3                     # ease out
        if si > 0 and dt < tr_s and prev_bg is not None and tr != "cut":
            if tr in CARRY:
                frame = carry(themes[si], prev_bg, frame, s, dt / tr_s)
            elif tr == "swipe":
                f2 = Image.new("RGBA", (W, H))
                f2.paste(prev_bg, (int(p * W), 0))
                f2.paste(frame, (int((p - 1) * W), 0))
                frame = f2
            elif tr == "punch":
                zz = 1.08 - 0.08 * p
                pw, ph = int(W / zz), int(H / zz)
                frame = frame.crop(((W - pw) // 2, (H - ph) // 2, (W - pw) // 2 + pw, (H - ph) // 2 + ph)).resize((W, H), Image.BILINEAR)
            elif tr == "flash":
                frame = frame.copy()
                frame.alpha_composite(Image.blend(blank, leak, 1 - p))
        if poses[si]:
            # mascot movement (2026-11-24, ox8erlin study): it stays put and swaps pose on the cut with a quick pop (108 % -> 100 %
            # in 0.15 s, anchored at its feet); under a burn the old pose cross-fades into the new one; reaction marks pop beside
            # the head. No sliding across the frame (owner: "just swipe left to right" was not how ox8erlin moves).
            pim, (px, py) = poses[si]
            prev = poses[si - 1] if si > 0 else None
            if prev and tr == "burn" and dt < 0.2:
                q = dt / 0.2
                frame.alpha_composite(Image.blend(Image.new("RGBA", prev[0].size, (0, 0, 0, 0)), prev[0], 1 - q), prev[1])
                pim = Image.blend(Image.new("RGBA", pim.size, (0, 0, 0, 0)), pim, q)
            elif plan.get("pose_pop") == "back" and prev and s.get("pose") != shots[si - 1].get("pose") and dt < 0.3:   # C: the new pose lands with a small overshoot
                sc = 0.9 + 0.1 * back(dt / 0.3)
                w2, h2 = int(pim.width * sc), int(pim.height * sc)
                px, py = px + (pim.width - w2) // 2, py + (pim.height - h2)
                pim = pim.resize((w2, h2), Image.BILINEAR)
            elif prev and (s.get("pose") != shots[si - 1].get("pose") or prev[1] != poses[si][1]) and dt < 0.15:
                q = 1 - (1 - dt / 0.15) ** 3
                sc = 1.08 - 0.08 * q
                w2, h2 = int(pim.width * sc), int(pim.height * sc)
                px, py = px + (pim.width - w2) // 2, py + (pim.height - h2) - int(14 * (1 - q))
                pim = pim.resize((w2, h2), Image.BILINEAR)
            frame.alpha_composite(pim, (px, py))
            if s.get("emote") and dt >= 0.08:
                if si not in emotes:
                    emotes[si] = emote_layer(b, poses[si][0].width, poses[si][0].height, s.get("side", "center"))
                q = min(1.0, (dt - 0.08) / 0.12)
                e = emotes[si]
                if q < 1:
                    e = Image.blend(Image.new("RGBA", e.size, (0, 0, 0, 0)), e, q)
                frame.alpha_composite(e, poses[si][1])
        style = s.get("cap", "plain" if s["bg"]["kind"] == "beat" else "box")
        placed_caps = []
        for k, (c0, c1, c) in enumerate(caps):
            if c0 <= t < c1:
                key = (k, si)
                if key not in capcache:
                    capcache[key] = caption_layer(themes[si], c["text"], c.get("emph"), style, base=b)
                im = capcache[key]
                seam = s["bg"].get("_bottom") or (TOP - 20 + BOTTOM - TOP + 120 + 90 if boards[si] and s["bg"].get("frame") == "window" else None)
                y = (int(H * zones[si][1]) - 60 if zones[si] else TOP + 330 if style == "plain" else max(CAP_Y, seam) if seam else CAP_Y) - im.height // 2   # world shot: foot of its free zone; a tall window: its bottom edge
                if s.get("cap_y"):   # a full scene with its own subject (e.g. a mascot inside the picture): the caption sits where the plan says (fraction of the height)
                    y = int(H * s["cap_y"]) - im.height // 2
                frame.alpha_composite(im, ((W - im.width) // 2, y))
                placed_caps.append((im, ((W - im.width) // 2, y)))
        if centre[si]:
            page = frame.getpixel((2, H - 2))
            if si not in dys:
                own = cur_bg.copy()   # this shot's own picture + captions, so a transition's first frame cannot set the shift
                for im, xy in placed_caps:
                    own.alpha_composite(im, xy)
                box = ImageChops.difference(own.convert("RGB"), Image.new("RGB", (W, H), page[:3])).convert("L").point(lambda v: 255 if v > 24 else 0).getbbox()
                dys[si] = max(0, (H - box[1] - box[3]) // 2) if box else 0
            if dys[si]:
                moved = Image.new("RGBA", (W, H), page)
                moved.paste(frame.crop((0, 0, W, H - dys[si])), (0, dys[si]))
                frame = moved
        if stickers[si] and dt >= s["sticker"].get("at", 0.12):   # a callout sticker pops in (scale 0.3 -> 1.08 -> 1.0 in 0.2 s)
            q = min(1.0, (dt - s["sticker"].get("at", 0.12)) / 0.2)
            sc = 0.3 + 0.78 * q if q < 0.9 else 1.08 - 0.8 * (q - 0.9)
            st, (sx, sy) = stickers[si]
            im = st.resize((max(1, int(st.width * sc)), max(1, int(st.height * sc))), Image.BILINEAR)
            frame.alpha_composite(im, (sx + (st.width - im.width) // 2, sy + (st.height - im.height) // 2))
        if s.get("tr") == "burn" and si > 0 and s.get("tr_clip"):   # a real burn clip from the library over the whole frame, screen-blended
            bf = burns[s["tr_clip"]]
            k = int(dt * FPS)
            nb = min(len(bf), int(0.2 * FPS))   # ox8erlin's flashes last 2-4 frames: at most 0.2 s, fading out, so a short card still reads
            if k < nb:
                lit = ImageChops.screen(frame.convert("RGB"), bf[min(len(bf) - 1, k + len(bf) // 3)])   # start near the burn's peak
                frame = Image.blend(frame.convert("RGB"), lit, 1 - (k / nb) ** 2).convert("RGBA")
        if logo:
            if fr % (FPS // 2) == 0:
                busy.append(float(np.asarray(frame.crop((*logo_xy, logo_xy[0] + logo.width, logo_xy[1] + logo.height)).convert("L")).std()))
            frame.alpha_composite(logo, logo_xy)
        ff.stdin.write(frame.convert("RGB").tobytes())
    if reader:
        reader.kill()
    if logo and busy and sum(1 for b in busy if b > 38) > len(busy) * 0.2:
        print(f"WARNING: the picture under the logo is busy in {sum(1 for b in busy if b > 38)} of {len(busy)} samples: choose a logo_zone that is empty in every shot")
    ff.stdin.close()
    if ff.wait() != 0:
        sys.exit("ffmpeg failed")
    print(json.dumps({"out": str(out), "seconds": round(dur, 2), "shots": len(shots), "captions": len(caps)}))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if sys.argv[1] == "--selftest":
        sys.exit(selftest())
    main(sys.argv[1])
