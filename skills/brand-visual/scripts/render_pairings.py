"""Render the picker's heading + body pairings as one image each plus a contact sheet, in the brand's palette, with the real font files from the local Google Fonts repo.
The owner chooses one in /brand-onboarding-ig's second round (no _brand_context.json yet: neutral palette + optional logo accent); /brand-visual then runs pick_fonts.py --lock.
Usage: python render_pairings.py --pairs <pick_fonts output .json> [--context <_brand_context.json>] [--brand "Name"] [--accent "#F94D19"] --out <client>/01-brand/style-references/font-pairings [--headline "..."] [--body "..."] [--cta "..."]"""
import argparse, json, os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
LIB = Path(os.environ.get("FONT_LIBRARY", str(Path(__file__).resolve().parents[3] / "Master Assets" / "Font Assets")))

def font(fam, weight, size, master):
    v = master["families"][fam]; d = Path(os.environ.get("GOOGLE_FONTS_REPO") or master["repo"]).expanduser() / v["folder"]
    files = [f for f in v["files"] if "Italic" not in f] or v["files"]
    static = [f for f in files if "[" not in f]
    want = "-Bold." if weight >= 700 else "-SemiBold." if weight >= 600 else "-Regular."
    path = d / (next((f for f in files if "[" in f), None) or next((f for f in static if want in f), None) or next((f for f in static if "-Regular." in f), static[0]))
    ft = ImageFont.truetype(str(path), size)
    if "[" in path.name and "wght" in path.name:
        axes = ft.get_variation_axes(); vals = []
        for a in axes:
            name = a["name"].decode() if isinstance(a["name"], bytes) else a["name"]
            vals.append(min(max(weight, a["minimum"]), a["maximum"]) if name.lower() in ("weight", "wght") else a["default"])
        ft.set_variation_by_axes(vals)
    return ft

def wrap(draw, text, ft, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=ft) <= width or not cur: cur = t
        else: lines.append(cur); cur = w
    return lines + [cur]

def render(p, pal, master, txt, out):
    W, H, M = 1080, 1350, 80
    bg, fg, acc = (tuple(pal[k]["rgb"]) for k in ("deep_foundation", "temperature_neutral", "primary"))
    im = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(im)
    h, b, c = p["heading"]["family"], p["body"]["family"], p["caption"]
    d.text((M, M), f"Option {p['n']}", font=font(b, 400, 30, master), fill=acc)
    y = M + 80
    hf = font(h, 700, 112, master)
    for line in wrap(d, txt["headline"], hf, W - 2 * M): d.text((M, y), line, font=hf, fill=fg); y += 128
    y += 20; sf = font(b, 600, 44, master)
    for line in wrap(d, txt["support"], sf, W - 2 * M): d.text((M, y), line, font=sf, fill=acc); y += 56
    y += 30; bf = font(b, 400, 34, master)
    for line in wrap(d, txt["body"], bf, W - 2 * M): d.text((M, y), line, font=bf, fill=fg); y += 48
    rupee = master["families"][h]["glyphs"].get("rupee")
    price = txt["price"] if rupee else txt["price"].replace("₹", "Rs ")      # the master records which fonts lack the rupee sign
    y += 40; pf = font(h, 700, 96, master); d.text((M, y), price, font=pf, fill=acc)
    if not rupee: d.text((M, y + 118), f"{h} has no ₹ sign: prices are written Rs", font=font(b, 400, 24, master), fill=fg)
    y += 160
    cf = font(c["family"], c["weight"], 40, master); tw = d.textlength(txt["cta"], font=cf)
    d.rounded_rectangle((M, y, M + tw + 80, y + 84), 42, fill=acc); d.text((M + 40, y + 42), txt["cta"], font=cf, fill=bg, anchor="lm")
    capf = font(c["family"], c["weight"], 46, master)
    d.rounded_rectangle((M, H - 230, W - M, H - 150), 16, fill=fg); d.text((W // 2, H - 190), txt["caption"], font=capf, fill=bg, anchor="mm")
    lf = font(b, 400, 26, master)
    d.text((M, H - 110), f"Heading: {h}   Body: {b}   Captions: {c['family']} {c['weight']}", font=lf, fill=fg)
    d.text((M, H - 72), "Pair check: " + (p["pair_check"] if p["pair_check"] == "ok" else f"{p['pair_check']} ({p['pair_note']})"), font=lf, fill=fg)
    f = out / f"option-{p['n']}.png"; im.save(f); return f

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--pairs", required=True); ap.add_argument("--context"); ap.add_argument("--brand"); ap.add_argument("--accent"); ap.add_argument("--out", required=True)
    ap.add_argument("--headline"); ap.add_argument("--body"); ap.add_argument("--cta", default="Get started"); ap.add_argument("--price", default="₹999 / month"); a = ap.parse_args()
    res = json.loads(Path(a.pairs).read_text(encoding="utf-8")); ctx = json.loads(Path(a.context).read_text(encoding="utf-8")) if a.context else {}
    rgb = lambda h: [int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    pal = ctx.get("palette") or {"deep_foundation": {"rgb": [250, 249, 247]}, "temperature_neutral": {"rgb": [24, 24, 24]}, "primary": {"rgb": rgb(a.accent or "#3A3A3A")}}   # neutral until /brand-visual sets the palette
    master = json.loads((LIB / "font-master.json").read_text(encoding="utf-8"))
    name = a.brand or ((ctx.get("brand") or {}).get("name") if isinstance(ctx.get("brand"), dict) else ctx.get("brand"))
    txt = dict(headline=a.headline or f"Meet your new AI team", support=f"{name or 'Your brand'} works while you sleep", cta=a.cta, price=a.price, caption="This is how captions look on a reel",
               body=a.body or "Every post, reply and report is drafted for you, checked against your brand, and waiting for one tap of approval. This paragraph shows how body text reads at phone size.")
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    files = [render(p, pal, master, txt, out) for p in res["pairings"]]
    ims = [Image.open(f).resize((432, 540)) for f in files]
    sheet = Image.new("RGB", (432 * len(ims) + 16 * (len(ims) + 1), 572), (40, 40, 40))
    for i, im in enumerate(ims): sheet.paste(im, (16 + i * 448, 16))
    sheet.save(out / "all-options.png"); print("PAIRINGS_RENDERED", [str(f) for f in files], str(out / "all-options.png"))
