"""Fill the asset_tags table in edit_assets.db from the one master tag list. Every tag is checked against the list; an unknown tag stops the build.
Fonts: Google tags + measured shape. Clips: analysis + asset_scores. LUTs: measured colour. Sounds: existing analysis. Music: measured tempo and vocals.
Run with the vision environment's Python:  python build_tags.py [--db <edit_assets.db>]
--clap also tags music genre and instruments with the sound model. Off by default: checked against track titles on 2026-11-04 they looked wrong (a circus track as Indian classical). Keep off until checked by ear."""
import argparse, json, os, re, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); import assetlib
os.environ.setdefault("HF_HOME", assetlib.HF_HOME)
HERE = Path(__file__).resolve().parent; BV = HERE.parents[1] / "brand-visual"
ap = argparse.ArgumentParser(); ap.add_argument("--db", default=str(assetlib.DB_PATH)); ap.add_argument("--clap", action="store_true"); A = ap.parse_args()
M = json.loads((BV / "references" / "master-tags.json").read_text(encoding="utf-8")); DB, IDX = A.db, BV / "references" / "fonts" / "google-fonts-index.json"; CLAP = A.clap; PRIMARY = assetlib.FONT_PRIMARY
KNOWN = {g: set(M[g]) for g in ("subject", "style", "look", "use")}
rows = {}; unknown = set()
def add(kind, aid, group, tag, score, source):
    if tag not in KNOWN[group]: unknown.add((group, tag)); return
    k = (kind, aid, group, tag)
    if k not in rows or rows[k][0] < score: rows[k] = (round(float(score), 1), source)

# ---------- fonts
FONT_MAP = {"Sans/Geometric": "geometric sans", "Sans/Humanist": "humanist sans", "Sans/Grotesque": "grotesque sans", "Sans/Neo Grotesque": "neo grotesque sans", "Sans/Rounded": "rounded sans", "Sans/Superellipse": "superellipse sans", "Sans/Glyphic": "glyphic sans",
            "Serif/Didone": "didone serif", "Serif/Fat Face": "fat face serif", "Serif/Old Style Garalde": "old style serif", "Serif/Modern": "modern serif", "Serif/Transitional": "transitional serif", "Serif/Humanist Venetian": "venetian serif", "Serif/Scotch": "scotch serif",
            "Slab/Humanist": "humanist slab", "Slab/Geometric": "geometric slab", "Slab/Clarendon": "clarendon slab", "Script/Formal": "formal script", "Script/Informal": "informal script", "Script/Upright Script": "upright script", "Script/Handwritten": "handwritten",
            "Monospace/Monospace": "monospace", "Special use/Barcode": "barcode font", "Special use/Symbols": "symbol font", "Special use/Redaction": "redaction font"}
CATS = {"Sans Serif": "sans-serif", "Serif": "serif", "Display": "display", "Handwriting": "handwritten", "Monospace": "monospace"}
NAMED = re.compile(r"\b(Tamil|Telugu|Kannada|Malayalam|Oriya|Odia|Bengali|Gujarati|Gurmukhi|Devanagari|Sinhala|Arabic|Hebrew|Thai|Lao|Khmer|Myanmar|Tibetan|Armenian|Georgian|Ethiopic)\b")
def val(r): return r["score"] if "score" in r else sum(r["by_wght"].values()) / len(r["by_wght"])
idx = json.load(open(IDX, encoding="utf-8")); PRIM = json.loads(PRIMARY.read_text()) if PRIMARY.exists() else {}
for fam, v in idx.items():
    s = v.get("scores", {})
    for name, r in s.get("physical", {}).items():
        if val(r) >= 30: add("font", fam, "style", FONT_MAP.get(name, name), val(r), "google-tags")
    for name, r in s.get("subject", {}).items():
        kind, nm = name.split("/", 1)
        if val(r) < 30: continue
        if kind == "Theme": add("font", fam, "style", nm.lower(), val(r), "google-tags")
        else: add("font", fam, "use", nm.lower(), val(r), "google-tags")
    for name, r in s.get("occasion", {}).items():
        if val(r) >= 30: add("font", fam, "subject", name, val(r), "google-tags")
    if v.get("category") in CATS: add("font", fam, "style", CATS[v["category"]], 100, "google-metadata")
    for sc in v.get("scripts", []):
        if sc + " script" in KNOWN["style"]: add("font", fam, "style", sc + " script", 100, "google-metadata")
    if v.get("foreign_scripts") or NAMED.search(fam) or PRIM.get(fam, "") not in ("", "Latn"): add("font", fam, "style", "non-latin-first", 100, "google-metadata")
    if v.get("avg_w") is not None:
        if v["avg_w"] <= .42: add("font", fam, "look", "condensed", 100, "measured")
        if v["avg_w"] >= .605: add("font", fam, "look", "wide", 100, "measured")
    if v.get("ink") is not None:
        if v["ink"] >= .50: add("font", fam, "look", "heavy strokes", 100, "measured")
        if v["ink"] <= .33: add("font", fam, "look", "thin strokes", 100, "measured")
    if v.get("contrast") is not None:
        if v["contrast"] >= 2: add("font", fam, "look", "high stroke contrast", 100, "measured")
        if v["contrast"] <= 1: add("font", fam, "look", "low stroke contrast", 100, "measured")
    if v.get("role") == "hook": add("font", fam, "use", "heading", 100, v.get("role_src") or "measured")
    if v.get("role") == "body": add("font", fam, "use", "body", 100, v.get("role_src") or "measured")

# ---------- clips
db = sqlite3.connect(DB); db.row_factory = sqlite3.Row
STYLE = {"burn": "film burn", "leak": "light leak", "flash": "flash", "glitch": "glitch", "dust_grain": "dust grain", "ambient_light": "ambient light"}
scores = {}
for r in db.execute("select asset_id, trait, score from asset_scores"): scores.setdefault(r[0], {})[r[1]] = r[2]
for r in db.execute("select * from video_analysis"):
    a, s = r["asset_id"], scores.get(r["asset_id"], {})
    if r["style"] in STYLE: add("clip", a, "style", STYLE[r["style"]], 100, "measured-analysis")
    if r["role"]: add("clip", a, "use", r["role"], 100, "measured-analysis")
    if r["mood"] == "warm": add("clip", a, "look", "warm colours", 100, "measured")
    if r["mood"] == "cool": add("clip", a, "look", "cool colours", 100, "measured")
    if r["intensity"] == "soft": add("clip", a, "look", "subtle effect", 100, "measured")
    if r["intensity"] == "strong": add("clip", a, "look", "strong effect", 100, "measured")
    if r["coverage"] is not None and r["coverage"] >= .75: add("clip", a, "look", "full screen", 100, "measured")
    if r["coverage"] is not None and r["coverage"] <= .1: add("clip", a, "look", "small area", 100, "measured")
    if s.get("Active", 50) >= 75: add("clip", a, "look", "fast flicker", s["Active"], "measured")
    if s.get("Active", 50) <= 25: add("clip", a, "look", "slow movement", 100 - s["Active"], "measured")
    if s.get("Loud", 50) >= 75: add("clip", a, "look", "bright", s["Loud"], "measured")
    if s.get("Loud", 50) <= 25: add("clip", a, "look", "dark", 100 - s["Loud"], "measured")
    if s.get("Vintage", 0) >= 51: add("clip", a, "look", "vintage look", s["Vintage"], "clip-model")
    if s.get("Futuristic", 0) >= 69: add("clip", a, "look", "futuristic look", s["Futuristic"], "clip-model")

# ---------- LUTs
for r in db.execute("select * from lut_analysis"):
    a = r["asset_id"]; add("lut", a, "use", "colour grade", 100, "measured")
    if r["warmth"] >= .12: add("lut", a, "look", "warm grade", 100, "measured")
    if r["warmth"] <= -.21: add("lut", a, "look", "cool grade", 100, "measured")
    if r["contrast"] >= 1.2: add("lut", a, "look", "high contrast grade", 100, "measured")
    if r["contrast"] <= .96: add("lut", a, "look", "low contrast grade", 100, "measured")
    if r["black_lift"] >= .06: add("lut", a, "look", "faded blacks", 100, "measured")
    L = {"teal_orange": "teal and orange", "punchy": "punchy colour", "muted_film": "muted colour"}.get(r["look"])
    if L: add("lut", a, "look", L, 100, "measured")

# ---------- sound effects
SFX = {"ui_click": "ui click", "ui_pop": "ui pop", "glitch": "digital glitch", "burn": "burn sound", "piano": "piano note", "mouse": "mouse click", "wood_tool": "wood tool"}
for r in db.execute("select x.* from audio_analysis x join assets a using(asset_id) where a.status='active'"):
    a, t = r["asset_id"], r["top_type"]; add("sound", a, "style", SFX.get(t, t), 100 * (r["type_score"] or 1), "clap-analysis"); add("sound", a, "use", "sound effect", 100, "measured")
    if t in ("ui_click", "ui_pop", "mouse", "notification", "keyboard"): add("sound", a, "use", "ui sound", 100, "clap-analysis")
    if t in ("riser", "reverse"): add("sound", a, "use", "build-up", 100, "clap-analysis")
    if t in ("whoosh", "swipe"): add("sound", a, "use", "transition", 100, "clap-analysis")
    if r["centroid_hz"] <= 1360: add("sound", a, "look", "deep sound", 100, "measured")
    if r["centroid_hz"] >= 5060: add("sound", a, "look", "bright sound", 100, "measured")
    if r["dur_s"] <= 1.2: add("sound", a, "look", "short sound", 100, "measured")
    if r["dur_s"] >= 5.3: add("sound", a, "look", "long sound", 100, "measured")
    if r["attack_ms"] <= 94: add("sound", a, "look", "sharp start", 100, "measured")
    if r["attack_ms"] >= 558: add("sound", a, "look", "slow start", 100, "measured")

# ---------- music
music = db.execute("select * from music_analysis").fetchall()
for r in music:
    a = r["asset_id"]; add("music", a, "use", "background music", 100, "measured"); t = r["tempo"] or 0
    add("music", a, "look", "fast tempo" if t >= 129 else "slow tempo" if t <= 99 else "mid tempo", 100, "measured")
    if (r["vocals"] or 0) >= .5: add("music", a, "look", "vocals", 100 * r["vocals"], "clap-analysis")
    if (r["vocals"] or 1) <= .2: add("music", a, "look", "instrumental", 100 * (1 - r["vocals"]), "clap-analysis")
if CLAP:
    import numpy as np, torch
    from transformers import ClapModel, ClapProcessor
    N = "laion/clap-htsat-unfused"; model = ClapModel.from_pretrained(N).eval(); proc = ClapProcessor.from_pretrained(N)
    def text(d):
        with torch.no_grad():
            e = model.get_text_features(**proc(text=list(d.values()), return_tensors="pt", padding=True)); e = e.pooler_output if hasattr(e, "pooler_output") else e
        return torch.nn.functional.normalize(e, dim=-1)
    OTHER = {"not music": "rain, nature or noise sound effects, not music", "speech": "a person talking"}
    GENRE = {"orchestral": "orchestral film score music", "electronic": "electronic dance music", "hip hop": "hip hop beat", "lo-fi": "lo-fi chill beat", "rock": "rock music with electric guitars", "pop": "pop song", "ambient music": "slow ambient atmospheric music", "indian classical": "indian classical or bollywood music", "folk": "folk music", "corporate music": "light corporate background music", "acoustic": "soft acoustic music"}
    INST = {"piano": "solo piano music", "strings": "string section music", "guitar": "guitar music", "drums": "heavy drums and percussion", "flute": "flute music", "sitar or tabla": "sitar and tabla music", "synth": "synthesizer music", "choir": "choir singing"}
    E = torch.tensor(np.stack([np.frombuffer(r["emb"], dtype=np.float32) for r in music])); E = torch.nn.functional.normalize(E, dim=-1)
    for d, floor in (({**GENRE, **OTHER}, .50), ({**INST, **OTHER}, .50)):
        P = torch.softmax(100 * E @ text(d).T, dim=-1); names = list(d)
        for i, r in enumerate(music):
            for j in torch.topk(P[i], 2).indices.tolist():
                if float(P[i, j]) >= floor and names[j] not in OTHER: add("music", r["asset_id"], "style", names[j], 100 * float(P[i, j]), "clap-model")

if unknown: sys.exit("UNKNOWN TAGS, build stopped: " + str(sorted(unknown)))
db.row_factory = None
db.execute("drop table if exists asset_tags")
db.execute("create table asset_tags(kind text, asset_id text, grp text, tag text, score real, source text, primary key(kind, asset_id, grp, tag))")
db.executemany("insert into asset_tags values(?,?,?,?,?,?)", [(*k, *v) for k, v in rows.items()]); db.commit()
for r in db.execute("select kind, count(distinct asset_id), count(*) from asset_tags group by 1"): print(r)
