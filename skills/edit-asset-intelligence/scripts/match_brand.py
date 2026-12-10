"""Match a brand's _brand_tags.json to the library: fonts, clips, LUTs, sounds, music, and the brand's layer images. Read-only.
Score = wanted tag strength minus twice the avoided strength; subject counts double. A tag not set counts 0 and only means no evidence.
Usage: python match_brand.py <style-references> [--db <edit_assets.db>] [--limit 3]"""
import argparse, json, math, os, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); import assetlib
ap = argparse.ArgumentParser(); ap.add_argument("style_refs"); ap.add_argument("--db", default=str(assetlib.DB_PATH)); ap.add_argument("--limit", type=int, default=3); AR = ap.parse_args()
S = Path(AR.style_refs); P = json.loads((S / "_brand_tags.json").read_text(encoding="utf-8")); db = sqlite3.connect(f"file:{AR.db}?mode=ro", uri=True); IM = json.loads((S / "layer_tags.json").read_text(encoding="utf-8"))["images"] if (S / "layer_tags.json").exists() else []; N = AR.limit
INDEX = Path(__file__).resolve().parents[2] / "brand-visual" / "references" / "fonts" / "google-fonts-index.json"
R = P.get("fonts", {}); POP = {k: v.get("popularity", 2000) for k, v in json.loads(INDEX.read_text(encoding="utf-8")).items()}
W = {(g, t) for g in P["want"] for t in P["want"][g]}; A = {(g, t) for g in P["avoid"] for t in P["avoid"][g]}
def rank(items, role=None):
    """items: {id: {(group, tag): score}}. Subject counts double: what an image shows matters more than how it looks. role = heading or body: only that role's font tags count, and popularity breaks ties."""
    want = {(g, t) for g in R.get(role, {}) for t in R[role][g]} if role else W
    out = []
    for k, tg in items.items():
        hit = [t for (g, t) in tg if (g, t) in want]; bad = [t for (g, t) in tg if (g, t) in A]
        s = sum(tg[x] * (2 if x[0] == "subject" else 1) for x in tg if x in want) / 100 - 2 * sum(tg[x] for x in tg if x in A) / 100
        if role: s -= .03 * math.log(POP.get(k, 2000) + 1)
        out.append((round(s, 2), k, hit, bad))
    return sorted(out, key=lambda r: (-r[0], r[1]))
def load(kind, need=None, block=()):
    d = {}
    for a, g, t, s in db.execute("select asset_id, grp, tag, score from asset_tags where kind=?", (kind,)): d.setdefault(a, {})[(g, t)] = s
    return {a: v for a, v in d.items() if (not need or ("use", need) in v) and not any(("style", b) in v for b in block)}
names = dict(db.execute("select asset_id, name from assets"))
def show(rows, label=lambda k: k): return [dict(name=label(k), score=s, matched=h, clashes=b) for s, k, h, b in rows[:N]]
BLOCK = ("non-latin-first", "barcode font", "symbol font", "redaction font")
res = {"fonts_heading": rank(load("font", "heading", BLOCK), "heading"), "fonts_body": rank(load("font", "body", BLOCK + ("display",)), "body"), "clips_transition": rank(load("clip", "transition")), "clips_overlay": rank(load("clip", "overlay")), "luts": rank(load("lut")), "sound_effects": rank(load("sound")), "music": rank(load("music"))}
out = {k: show(v, (lambda x: x) if k.startswith("fonts") else (lambda x: names.get(x, x))) for k, v in res.items()}
for fam, kind in (("Oswald", "fonts_heading"), ("Inter", "fonts_body")):
    L = [r[1] for r in res[kind]]; out[f"rank_of_{fam}"] = (L.index(fam) + 1 if fam in L else None, len(L))
out["images"] = {}
for layer in sorted({e["layer"] for e in IM}):
    items = {e["file"]: {(g, t): 100 for g, ts in e["tags"].items() for t in ts} for e in IM if e["layer"] == layer}; D = {e["file"]: e for e in IM}
    out["images"][layer] = [dict(file=k, score=s, desc=D[k]["desc"], clashes=b) for s, k, h, b in rank(items)[:N]]
print(json.dumps(out, ensure_ascii=False, indent=1))
