"""Measure the Pinterest layer reference images LOCALLY: palette, brightness, contrast, saturation, warmth, busyness, empty space, orientation. Zero Claude tokens.
  tag   python layer_refs.py tag --style-refs <workspace>/01-brand/style-references   -> (re)writes layer_refs_index.json
The table the creative agents read is layer_tags.json, built by layer_table.py. Existing entries keep their source_keyword / title / permitted_category."""
import argparse, json, sys
from datetime import date
from pathlib import Path
import numpy as np
from PIL import Image

CAT = {"background": "abstract_backgrounds", "texture": "abstract_backgrounds", "typography": "abstract_backgrounds", "hero": "talent_photography", "lighting": "talent_photography",
       "ui-elements": "product_ui_renders", "atmosphere": "product_ui_renders", "world-architecture": "environmental", "ground": "environmental"}
EXT = {".jpg", ".jpeg", ".png", ".webp"}
# thresholds set on 273 real layer images from two brands (2026-11-04); see calibrate note in the report
T = dict(warm=0.12, cool=-0.03, calm=0.032, energetic=0.075, bold_contrast=0.26, soft_contrast=0.17, sat_bold=0.40, sat_soft=0.25, empty_ratio=0.45)

def sobel(L):
    gx = np.abs(L[:, 2:] - L[:, :-2])[1:-1, :]; gy = np.abs(L[2:, :] - L[:-2, :])[:, 1:-1]; return (gx[:, :gy.shape[1]] + gy[:gx.shape[0], :gx.shape[1]]) / 2

def features(path):
    im = Image.open(path).convert("RGB"); w, h = im.size; im.thumbnail((200, 200)); a = np.asarray(im, np.float32) / 255
    L = a @ np.array([.2126, .7152, .0722], np.float32); mx, mn = a.max(-1), a.min(-1); sat = np.where(mx > 0.05, (mx - mn) / (mx + 1e-6), 0)
    lit = (L > 0.12) & (L < 0.95); warm = float((a[..., 0] - a[..., 2])[lit].mean()) if lit.any() else 0.0
    g = sobel(L); busy = float(g.mean()); gh, gw = g.shape
    side = {"left": g[:, : gw // 3].mean(), "right": g[:, -gw // 3:].mean(), "top": g[: gh // 3].mean(), "bottom": g[-gh // 3:].mean()}
    best = min(side, key=side.get); empty = best if side[best] < T["empty_ratio"] * busy else "none"
    q = im.quantize(colors=5, method=Image.Quantize.MEDIANCUT); pal = q.getpalette()[:15]; cnt = sorted(q.getcolors(), reverse=True)[:3]
    palette = [{"hex": "#%02X%02X%02X" % tuple(pal[3 * i: 3 * i + 3]), "share": round(c / (im.size[0] * im.size[1]), 2)} for c, i in cnt]
    return dict(width=w, height=h, orientation="landscape" if w > h * 1.1 else "portrait" if h > w * 1.1 else "square", brightness=round(float(L.mean()), 2), contrast=round(float(L.std()), 2),
                saturation=round(float(sat.mean()), 2), warmth=round(warm, 3), busyness=round(busy, 3), empty_space=empty, palette=palette)

def tag(root):
    lay = root / "layers"; idxp = root / "layer_refs_index.json"; old = {}
    if idxp.exists():
        try: old = {e["filename"]: e for e in json.loads(idxp.read_text(encoding="utf-8")).get("images", [])}
        except Exception: pass
    out = []; missing = []
    for d in sorted(p for p in lay.iterdir() if p.is_dir()):
        files = sorted(f for f in d.iterdir() if f.suffix.lower() in EXT)
        if not files: missing.append(d.name)
        for f in files:
            fn = f"{d.name}/{f.name}"; e = dict(old.get(fn, {})); e.update(filename=fn, layer=d.name, permitted_category=CAT.get(d.name, e.get("permitted_category", "")))
            e.setdefault("source_keyword", ""); e["subject_tags"] = e.get("source_keyword", ""); e["subject_tags_src"] = "search keyword (not looked at)"
            ft = features(f); e.pop("feel", None); e.update(**ft); e["tag_method"] = "measured-local"      # subjects / has_person / has_text from tag_subjects.py are kept (they live in e from the old entry)
            for k in ("color_mood", "composition_notes"): e.pop(k, None)                        # replaced by measured palette/feel/empty_space
            out.append(e)
    doc = dict(generated=str(date.today()), tag_method="measured-local: palette, brightness, contrast, saturation, warmth, busyness, empty_space, orientation from pixels; subject_tags = search keyword only",
               total=len(out), missing_layers=missing, images=out)
    idxp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8"); return doc

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["tag"]); ap.add_argument("--style-refs", required=True); a = ap.parse_args()
    d = tag(Path(a.style_refs)); print(f"measured {d['total']} images; layers with no files: {d['missing_layers'] or 'none'}")
