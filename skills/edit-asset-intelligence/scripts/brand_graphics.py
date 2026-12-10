"""DRAFT brand motion-graphic layers (transparent 1080x1920 PNGs) from a brand's _brand_context.json palette + brand fonts. No Claude tokens.
Kinds: logo | price (big figure + pill) | label (headline with ONE accent word) | cta (colour bar with headline + contact line).
Brand rules baked in: headline font uppercase, accent word in the primary colour on a light panel (never on dark: contrast), complement colour only on dark panels,
text auto-shrinks to fit the safe width. Usage: python brand_graphics.py --context <_brand_context.json> --heading-font <ttf> --body-font <ttf> --logo <png> --spec spec.json --out <dir>
spec.json: [{"name":"price","kind":"price","text":"₹2,400","sub":"PER SQ FT","y":420}, {"name":"s2","kind":"label","parts":[["EXPERT",null],["CRAFTSMANSHIP","accent"]],"y":420},
            {"name":"cta","kind":"cta","head":[["BUILD WITH ",null],["TRUST","accent"]],"sub":"96009 70165 · PONDICHERRY","y":1500}, {"name":"logo","kind":"logo","x":60,"y":150,"w":210}]"""
import argparse, json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
ap = argparse.ArgumentParser()
for k in ("context", "heading-font", "body-font", "logo", "spec", "out"): ap.add_argument(f"--{k}", required=True)
a = ap.parse_args(); ctx = json.load(open(a.context, encoding="utf-8")); P = ctx["palette"]
hexc = lambda k: P[k]["hex"]; RED, DARK, CANVAS, GOLD = hexc("primary"), hexc("deep_foundation"), hexc("canvas"), hexc("complement")
W, H, SAFE = 1080, 1920, 864                                                          # 10% safe margin each side
font = lambda path, size: ImageFont.truetype(path, size)
def fit(parts, path, size, maxw):
    while size > 30:
        f = font(path, size)
        if sum(f.getlength(t) for t, _ in parts) <= maxw: return f, size
        size -= 2
    return font(path, 30), 30
def centered_panel(canvas, y, w, h, fill, radius=28):
    d = ImageDraw.Draw(canvas); x = (W - w) // 2; d.rounded_rectangle((x, y, x + w, y + h), radius, fill=fill); return x
out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
for it in json.load(open(a.spec, encoding="utf-8")):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img); y = it.get("y", 420)
    if it["kind"] == "logo":
        lg = Image.open(a.logo).convert("RGBA"); w = it.get("w", 210); lg = lg.resize((w, int(lg.height * w / lg.width)), Image.LANCZOS); x0, pad = it.get("x", 60), 20
        d.rounded_rectangle((x0 - pad, y - pad, x0 + w + pad, y + lg.height + pad), 30, fill=CANVAS)     # brand rule: red logo only on a light panel
        img.alpha_composite(lg, (x0, y))
    elif it["kind"] == "price":
        f, _ = fit([(it["text"], 0)], a.heading_font, 190, 640); fs = font(a.heading_font, 58)
        pw = int(f.getlength(it["text"])) + 120; x = centered_panel(img, y, pw, 250, DARK)
        d.text((W // 2, y + 125), it["text"], font=f, fill=GOLD, anchor="mm")
        sw = int(fs.getlength(it["sub"])) + 90; sx = (W - sw) // 2; d.rounded_rectangle((sx, y + 262, sx + sw, y + 262 + 92), 46, fill=RED)
        d.text((W // 2, y + 262 + 46), it["sub"], font=fs, fill=CANVAS, anchor="mm")
    elif it["kind"] == "label":
        parts = [(t.upper(), c) for t, c in it["parts"]]; f, size = fit(parts, a.heading_font, 92, SAFE - 110); tw = int(sum(f.getlength(t) for t, _ in parts))
        centered_panel(img, y, tw + 110, size + 70, CANVAS); x = (W - tw) // 2
        for t, c in parts:
            d.text((x, y + (size + 70) // 2), t, font=f, fill=RED if c == "accent" else DARK, anchor="lm"); x += f.getlength(t)
    elif it["kind"] == "cta":
        parts = [(t.upper(), c) for t, c in it["head"]]; f, size = fit(parts, a.heading_font, 96, SAFE - 60); fs = font(a.body_font, 44); h = size + 130
        d.rectangle((0, y, W, y + h), fill=RED); tw = int(sum(f.getlength(t) for t, _ in parts)); x = (W - tw) // 2
        for t, c in parts:
            d.text((x, y + size // 2 + 34), t, font=f, fill=DARK if c == "accent" else CANVAS, anchor="lm"); x += f.getlength(t)
        d.text((W // 2, y + size + 70), it["sub"], font=fs, fill=CANVAS, anchor="mm")
    elif it["kind"] == "endplate":
        d.rectangle((0, 0, W, H), fill=CANVAS)
        lg = Image.open(a.logo).convert("RGBA"); w = it.get("w", 780); lg = lg.resize((w, int(lg.height * w / lg.width)), Image.LANCZOS); img.alpha_composite(lg, ((W - w) // 2, it.get("y", 330)))
        ly = it.get("y", 330) + lg.height + 60; d.rectangle((W // 2 - 70, ly, W // 2 + 70, ly + 8), fill=RED)
        fb, fr = font(a.body_font, 46), font(a.body_font.replace("Bold", "Regular"), 42)
        for k, line in enumerate(it.get("lines", [])): d.text((W // 2, ly + 70 + k * 64), line, font=fb if k == 0 else fr, fill=DARK, anchor="mm")
        by = 1440; d.rectangle((0, by, W, by + 250), fill=RED); fh, _ = fit([(it["phone"].upper(), 0)], a.heading_font, 120, SAFE)
        d.text((W // 2, by + 100), it["phone"].upper(), font=fh, fill=CANVAS, anchor="mm"); d.text((W // 2, by + 195), it["sub"], font=font(a.body_font, 40), fill=CANVAS, anchor="mm")
    img.save(out / f"{it['name']}.png"); print("wrote", it["name"])
