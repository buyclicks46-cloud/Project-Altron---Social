"""Write the shared feel words (references/feel-words.json) into edit_assets.db from the labels the analyse_* scripts already wrote.
No Claude tokens, no re-analysis, no file moves. Adds columns `feel` + `feel_src` if missing; leaves every other column alone.
Clips also earn words from their asset_scores rows (score_clips.py), by score_rules in feel-words.json; a clearly high or low measured energy score overrides the opposite guess from the style label, and a middle score changes nothing.
Usage: python feel_tags.py [--db <edit_assets.db>] [--dry] [--check]   (default db: $EDIT_ASSET_LIBRARY\\edit_assets.db or the skill's library folder)"""
import argparse, json, os, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); import assetlib

here = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--db", default=str(assetlib.DB_PATH))
ap.add_argument("--dry", action="store_true"); ap.add_argument("--check", action="store_true")
a = ap.parse_args()
R = json.loads((here.parent / "references" / "feel-words.json").read_text(encoding="utf-8"))
pole_of = {w: p for p, ws in R["pairs"].items() for w in ws}

def resolve(words):
    """one word per pair; both poles present -> neutral (drop the pair)"""
    got = {}
    for w in words: got.setdefault(pole_of[w], set()).add(w)
    return sorted(w for ws in got.values() if len(ws) == 1 for w in ws)

def with_scores(words, scores, rules):
    """Label words + words earned from scores. A missing or middle score changes nothing. Measured energy overrides the opposite label; other disagreements cancel to neutral."""
    words = set(words); opp = {x: y for ws in R["pairs"].values() for x, y in (ws, ws[::-1])}
    for w, (t, cut, side) in rules["video"].items():
        if t in scores and (scores[t] - cut) * side >= 0:
            if t in rules["overrides_labels"]: words.discard(opp[w])
            words.add(w)
    return resolve(words)

if a.check:
    S = R["score_rules"]
    assert with_scores(["energetic", "retro"], {}, S) == ["energetic", "retro"]        # no scores: labels stand
    assert with_scores(["energetic"], {"Calm": 50}, S) == ["energetic"]                # a middle score says little: the label stands
    assert with_scores(["energetic"], {"Calm": 90}, S) == ["calm"]                     # clear measurement overrides the opposite label
    assert with_scores([], {"Calm": 10}, S) == ["energetic"]
    assert with_scores(["retro"], {"Futuristic": 80}, S) == []                         # the two sources disagree: neutral
    assert with_scores([], {"Vintage": 51}, S) == ["retro"] and with_scores([], {"Vintage": 50}, S) == []
    raise SystemExit("check OK")

# (table, label columns, rule key per column)
SOURCES = [("audio_analysis", [("mood", "audio_mood")]),
           ("music_analysis", [("mood", "music_mood")]),
           ("video_analysis", [("mood", "video_mood"), ("intensity", "video_intensity"), ("style", "video_style")]),
           ("lut_analysis", [("look", "lut_look")])]

db = sqlite3.connect(a.db)
cols = [r[1] for r in db.execute("pragma table_info(assets)")]
if not a.dry:
    for c in ("feel", "feel_src"):
        if c not in cols: db.execute(f"alter table assets add column {c} text default ''")
unknown, out = {}, {}
for table, cmap in SOURCES:
    for row in db.execute(f"select asset_id, {', '.join(c for c, _ in cmap)} from {table}"):
        words = []
        for (col, key), val in zip(cmap, row[1:]):
            if val is None or val == "": continue
            if val in R[key]: words += R[key][val]
            else: unknown.setdefault(key, set()).add(val)
        out[row[0]] = resolve(words)
scores = {}
if db.execute("select 1 from sqlite_master where name='asset_scores'").fetchone():
    for aid, t, v in db.execute("select asset_id, trait, score from asset_scores"): scores.setdefault(aid, {})[t] = v
n = 0
for aid, ws in out.items():
    if aid in scores: ws = with_scores(ws, scores[aid], R["score_rules"])
    if not a.dry: db.execute("update assets set feel=?, feel_src=? where asset_id=?", (" ".join(ws), "analysis-table+scores" if aid in scores else "measured-by-analysis-table", aid))
    n += 1
if not a.dry: db.commit()
total = db.execute("select count(*) from assets").fetchone()[0]
print(f"{'DRY RUN: ' if a.dry else ''}{n} of {total} assets mapped; {total - n} have no analysis row (left blank, not guessed)")
if unknown: print("labels with no mapping (add to feel-words.json):", {k: sorted(v) for k, v in unknown.items()})
