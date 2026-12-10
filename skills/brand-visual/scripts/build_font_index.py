"""Build references/fonts/google-fonts-index.json: one row per Google Fonts family (category, weights, scripts, popularity + MEASURED metrics from the real regular file).
Font files are measured and thrown away; only numbers are kept. Resumable (skips families already in the index). No Claude tokens.
Usage: python build_font_index.py [--limit N] [--workers 8]
Needs: fontTools (pip install fonttools). Source list: https://fonts.google.com/metadata/fonts. Fonts are open source (licence: each family's folder in github.com/google/fonts).
Metrics (from glyph outlines): ink (ink per unit width x x-height = measured weight), xh (x-height / em), cap (cap-height / em), avg_w (mean lowercase advance / em = width), italic_angle."""
import argparse, io, json, os, re, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

OUT = Path(__file__).resolve().parent.parent / "references" / "fonts" / "google-fonts-index.json"
UA = "Mozilla/5.0 (Linux; U; Android 2.2; en-us; Nexus One Build/FRF91) AppleWebKit/533.1 (KHTML, like Gecko) Version/4.0 Mobile Safari/533.1"   # this UA makes Google return plain TrueType
LATINISH = {"latin", "latin-ext", "cyrillic", "cyrillic-ext", "greek", "greek-ext", "vietnamese", "math", "symbols", "menu"}
INDIC = {"devanagari", "bengali", "gujarati", "gurmukhi", "kannada", "malayalam", "oriya", "tamil", "telugu"}
SCRIPTS = ("latin", "tamil", "devanagari", "telugu", "malayalam", "kannada", "bengali", "gujarati", "arabic")

def get(url, tries=3):
    for i in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=40).read()
        except Exception:
            if i == tries - 1: raise
            time.sleep(1.5 * (i + 1))

CACHE = Path(os.environ.get("CLAUDE_FONT_DATA_DIR", str(Path(__file__).resolve().parents[3] / "Master Assets" / "Font Assets"))) / "ttf"; CACHE.mkdir(parents=True, exist_ok=True)   # kept OUTSIDE the skills tree; lets new metrics be added without re-downloading

def shapes(b):
    """Rasterise 'o' and 'l' at 240px: contrast = vertical stem / horizontal stroke thickness (high = Didone-like), square = how fully the outer 'o' fills its box
    (round ~.79, squarish ~.9+), lean = slant of the 'l' stem (+ = leans right)."""
    ft = ImageFont.truetype(io.BytesIO(b), 240)
    def img(ch): im = Image.new("L", (480, 480), 0); ImageDraw.Draw(im).text((240, 240), ch, font=ft, fill=255, anchor="mm"); return np.asarray(im) > 127
    o = img("o"); ys, xs = np.where(o); cy, cx = (ys.min() + ys.max()) // 2, (xs.min() + xs.max()) // 2
    stem, bar = o[cy].sum() / 2, o[:, cx].sum() / 2
    ext = [np.where(o[y])[0] for y in range(ys.min(), ys.max() + 1)]; fill = sum(e.max() - e.min() + 1 for e in ext if len(e)) / ((xs.max() - xs.min() + 1) * (ys.max() - ys.min() + 1))
    l = img("l"); ly, lx = np.where(l); h = ly.max() - ly.min() + 1
    top = lx[(ly >= ly.min() + .2 * h) & (ly <= ly.min() + .35 * h)].mean(); bot = lx[(ly >= ly.min() + .65 * h) & (ly <= ly.min() + .8 * h)].mean()
    return dict(contrast=round(float(stem / max(bar, 1)), 2), square=round(float(fill), 3), lean=round(float((top - bot) / (.45 * h)), 3))

def measure(fam, weight):
    cf = CACHE / (re.sub(r"\W+", "_", fam) + f"_{weight}.ttf")
    if not cf.exists():
        css = get(f"https://fonts.googleapis.com/css?family={urllib.parse.quote_plus(fam)}:{weight}").decode()
        cf.write_bytes(get(re.search(r"url\((https://[^)]+)\)", css).group(1)))
    return metrics(cf.read_bytes())

def metrics(raw):
    """measured numbers from one font file's bytes (also used by build_font_master.py on the local Google Fonts repo)"""
    f = TTFont(io.BytesIO(raw))
    upm, cm, adv, gs = f["head"].unitsPerEm, f.getBestCmap(), f["hmtx"], f.getGlyphSet()
    def bounds(ch): p = BoundsPen(gs); gs[cm[ord(ch)]].draw(p); return p.bounds
    def ink(ch): p = AreaPen(gs); gs[cm[ord(ch)]].draw(p); return abs(p.value)
    lower = [c for c in "abcdefghijklmnopqrstuvwxyz" if ord(c) in cm]
    xh = bounds("x")[3] / upm; cap = bounds("H")[3] / upm                          # real letter heights, not the often-blank OS/2 fields
    tot_adv = sum(adv[cm[ord(c)]][0] for c in lower)
    return dict(ink=round(sum(ink(c) for c in lower) / (tot_adv * xh * upm), 3),   # ink per unit width x x-height: ~0.2 thin ... 0.5+ black (a measured weight)
                xh=round(xh, 3), cap=round(cap, 3), avg_w=round(tot_adv / len(lower) / upm, 3), italic_angle=round(float(f["post"].italicAngle), 1), **shapes(raw))

def row(m):
    w = sorted({int(re.match(r"\d+", k).group()) for k in m["fonts"]})
    r = dict(family=m["family"], category=m["category"], stroke=m["stroke"], classifications=m["classifications"], weights=w, has_italic=any(k.endswith("i") for k in m["fonts"]),
             variable=[x["tag"] for x in m["axes"]], scripts=[s for s in m["subsets"] if s in SCRIPTS], popularity=m["popularity"], foreign_scripts=sorted(x for x in m["subsets"] if x not in LATINISH and x not in INDIC), measured_weight_req=400 if 400 in w else w[0])
    try: r.update(measure(m["family"], r["measured_weight_req"]))
    except Exception as e: r["measure_error"] = str(e)[:80]
    return r

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int); ap.add_argument("--workers", type=int, default=8); a = ap.parse_args()
    raw = get("https://fonts.google.com/metadata/fonts").decode(); fams = json.loads(raw[raw.index("{"):])["familyMetadataList"]
    idx = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    todo = [m for m in fams if idx.get(m["family"], {}).get("contrast") is None][: a.limit]
    print(len(fams), "families,", len(todo), "to measure", flush=True)
    with ThreadPoolExecutor(a.workers) as ex:
        for n, r in enumerate(ex.map(row, todo), 1):
            idx[r["family"]] = r
            if n % 100 == 0: OUT.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8"); print(f"{n}/{len(todo)}", flush=True)
    OUT.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
    bad = [k for k, v in idx.items() if "measure_error" in v]
    print(f"FONT_INDEX_DONE {len(idx)} families, {len(bad)} could not be measured", bad[:10])
