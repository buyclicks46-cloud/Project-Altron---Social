"""DRAFT premium caption layers: one transparent PNG per caption chunk (rounded dark panel, brand heading font, key word in the brand's dark-panel accent colour,
thin accent rule under the line) + a list of timed image layers for `finish.py compose` (slide-up + fade in/out). No Claude tokens.
Brand rules used: panel = deep_foundation colour, text = canvas colour, accent = complement (gold is allowed on dark panels only), headline font uppercase.
Usage: python premium_captions.py --context <_brand_context.json> --font <heading ttf> --srt <captions.srt> --out <dir> [--chunk-words 4] [--offset 0] [--duration N] [--y 1380]
Writes <dir>/cap_*.png and <dir>/captions_images.json (paste into plan['images'])."""
import argparse, json, re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
ap = argparse.ArgumentParser()
for k in ("context", "font", "srt", "out"): ap.add_argument(f"--{k}", required=True)
ap.add_argument("--chunk-words", type=int, default=4); ap.add_argument("--offset", type=float, default=0.0); ap.add_argument("--duration", type=float, default=0.0)
ap.add_argument("--y", type=int, default=1380); ap.add_argument("--size", type=int, default=66); ap.add_argument("--end", type=float, default=0.0); a = ap.parse_args()
P = json.load(open(a.context, encoding="utf-8"))["palette"]; DARK, CANVAS, ACCENT = P["deep_foundation"]["hex"], P["canvas"]["hex"], P["complement"]["hex"]
W = 1080; SAFE = 900; STOP = set("THE A AN OF TO IN ON AND FOR WITH IS ARE OH ODA LA A-LA KU".split())
def secs(x): h, m, r = x.strip().split(":"); s, ms = r.split(","); return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000
def accent_index(words):                                   # a number/price first, else the longest meaningful word
    for i, w in enumerate(words):
        if re.search(r"\d", w): return i
    cand = [(len(re.sub(r"\W", "", w)), i) for i, w in enumerate(words) if re.sub(r"\W", "", w) not in STOP]
    return max(cand)[1] if cand else 0
chunks = []
for blk in re.split(r"\n\s*\n", Path(a.srt).read_text(encoding="utf-8-sig").strip()):
    ln = blk.strip().splitlines()
    if len(ln) < 3: continue
    t0, t1 = [secs(x) for x in ln[1].split("-->")]; toks = " ".join(ln[2:]).split(); gs = [toks[i:i + a.chunk_words] for i in range(0, len(toks), a.chunk_words)]
    tot = sum(len(" ".join(g)) for g in gs) or 1; t = t0
    for g in gs:
        d = (t1 - t0) * len(" ".join(g)) / tot; chunks.append((t, t + d - 0.05, [w.upper() for w in g])); t += d
out = Path(a.out); out.mkdir(parents=True, exist_ok=True); layers = []
for k, (t0, t1, words) in enumerate(chunks):
    s0, s1 = t0 - a.offset, t1 - a.offset
    if s1 <= 0 or (a.duration and s0 >= a.duration) or (a.end and t0 >= a.end): continue
    size = a.size
    while size > 34:
        f = ImageFont.truetype(a.font, size); sp = size * 0.04; tw = sum(f.getlength(w) + sp * len(w) for w in words) + f.getlength(" ") * (len(words) - 1)
        if tw <= SAFE - 100: break
        size -= 2
    ai = accent_index(words); padx, pady = 56, 34; h = size + 2 * pady + 22; w = int(tw + 2 * padx)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(img); d.rounded_rectangle((0, 0, w - 1, h - 1), 26, fill=DARK + "F0")
    x = padx; cy = pady + size // 2 + 2
    for i, wd in enumerate(words):
        for ch in wd:
            d.text((x, cy), ch, font=f, fill=ACCENT if i == ai else CANVAS, anchor="lm"); x += f.getlength(ch) + sp
        x += f.getlength(" ")
    rw = 120; d.rectangle(((w - rw) // 2, h - pady + 4, (w + rw) // 2, h - pady + 8), fill=ACCENT)           # thin accent rule
    name = f"cap_{k:03d}.png"; img.save(out / name)
    at = max(0.0, s0); dur = min(s1, a.duration or s1) - at
    layers.append({"png": str(out / name), "at": round(at, 2), "dur": round(dur, 2), "fade_s": 0.2, "x": (W - w) // 2, "y": a.y - h // 2, "slide_px": 26})
json.dump(layers, open(out / "captions_images.json", "w"), indent=1); print(len(layers), "caption layers")
