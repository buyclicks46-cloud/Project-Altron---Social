"""Read a brand's reference pictures as rows WITHOUT opening any image. Returns the best rows for each layer: what the picture shows, the
technique worth copying, what never to copy, composition and text space, light, type style, mood, quality, colours.
Usage: python query_layers.py --style-refs <workspace>/01-brand/style-references [--layer hero] [--want "warm rim-lit shop owner"] [--space left] [--limit 3] [--format poster]
Since 2026-12-10 it reads the brand's own picture list, <style-refs>/pictures.db (edit-asset-intelligence/scripts/picture_lib.py): every picture deep-read once, ranked by
words + picture fingerprints (CLIP) + the brand's rendering lock and palette. --want takes plain words or comma tags. --format defaults to the
skill this copy sits in (poster, carousel, story, reel). If the brand has no pictures.db it falls back to the brand's layer_tags.json.
Same file in senior-poster-designer, senior-carousel-designer, story-director and reel-director: change all four together. Never open the image files."""
import argparse, json, sqlite3, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
FMT = {"senior-poster-designer": "poster", "senior-carousel-designer": "carousel", "story-director": "story", "reel-director": "reel"}.get(HERE.parent.name)
ap = argparse.ArgumentParser(); ap.add_argument("--style-refs", required=True); ap.add_argument("--layer"); ap.add_argument("--want", default=""); ap.add_argument("--space", choices=["left", "right", "top", "bottom"]); ap.add_argument("--limit", type=int, default=3)
ap.add_argument("--format", choices=["poster", "carousel", "story", "reel"], default=FMT); a = ap.parse_args()
root = Path(a.style_refs)

# 1. the brand's picture library (code from edit-asset-intelligence; D: phase folder or the flat C: skills folder: both are two levels up)
try:
    sys.path.insert(0, str(HERE.parents[1] / "edit-asset-intelligence" / "scripts")); import picture_lib
    a.brand_context = str(root / "_brand_context.json"); res = picture_lib.query(a)
    if res:
        new = picture_lib.missing(root / "layers")
        if new: res["notes"].append(f"{new} pictures in this brand's layer folders are not in the library yet: run picture_lib.py add --folder {root / 'layers'} --brand <slug>, deep-read them (picture_lib.py todo), then query again")
        print(json.dumps(res, ensure_ascii=False, indent=0)); sys.exit()
except (ImportError, OSError, sqlite3.Error):  # no library on this PC: use the old table
    pass

# 2. fallback: the brand's own one-line tag table
table = root / "layer_tags.json"
if not table.exists():
    raise SystemExit(json.dumps({"rows": [], "notes": ["no layer_tags.json for this brand: derive every zone from the brand docs, write 'brand-docs (no table)' as its source, and tell the user that /brand-visual has not built this brand's image table. Do not open layer images."]}))
rows = json.loads(table.read_text(encoding="utf-8"))["images"]; prof = root / "_brand_tags.json"; P = json.loads(prof.read_text(encoding="utf-8")) if prof.exists() else {"want": {}, "avoid": {}}
extra = {t.strip() for t in a.want.split(",") if t.strip()}
def score(e):
    s = 0
    for g, ts in e["tags"].items():
        for t in ts:
            if t in P["want"].get(g, []) or t in extra: s += 2 if g == "subject" else 1
            if t in P["avoid"].get(g, []): s -= 2
    return s + (1 if a.space and f"text space {a.space}" in e["tags"]["use"] else 0)
out = {}; notes = ["no pictures.db for this brand: ranked from layer_tags.json"] + ([] if prof.exists() else ["no _brand_tags.json: rows are in file order, not ranked for this brand"])
for layer in ([a.layer] if a.layer else sorted({e["layer"] for e in rows})):
    best = sorted((e for e in rows if e["layer"] == layer), key=lambda e: (-score(e), e["file"]))[: a.limit]
    out[layer] = [{"file": e["file"], "shows": e["desc"], "worth_copying": e["copy"], "look": e["tags"]["look"], "style": e["tags"]["style"], "colours": e["colours"][:2], "text_space": [u[11:] for u in e["tags"]["use"] if u.startswith("text space")]} for e in best]
    if not best: notes.append(f"{layer}: no rows; derive this zone from the brand docs")
print(json.dumps({"layers": out, "notes": notes}, ensure_ascii=False, indent=0))
