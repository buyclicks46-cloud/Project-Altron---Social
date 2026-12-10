"""Pick the core SFX set from analysed audio: drop unusable files (silent, unsure, voice/music, long compilations >20 s), dedupe by content, then choose a DIVERSE set per type (farthest-point on the CLAP embedding).
Writes audio_analysis.core=1 and assets.mood/tags/kind_content for the picks. Usage: python curate_audio.py [--target 120] [--dry-run]
Rules: usable = peak_db > -30 in the first second (not silent) AND type_score >= --min-score (default 0.45) AND not voice/crowd/music; near-duplicates (cosine > 0.97 or same content hash) keep one."""
import argparse, sqlite3, sys, collections
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); from assetlib import LIB
ap = argparse.ArgumentParser(); ap.add_argument("--target", type=int, default=120); ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--min-score", type=float, default=0.45); a = ap.parse_args()
# share of the core set per sound type (sums to ~1); reels lean on cuts, hits and UI sounds
SHARE = {"whoosh": .20, "swipe": .05, "impact": .12, "stinger": .06, "riser": .06, "reverse": .05, "ui_click": .08, "ui_pop": .05, "notification": .05, "bell": .02,
         "shutter": .05, "glitch": .04, "keyboard": .02, "mouse": .02, "laser": .02, "metal": .02, "wood_tool": .02, "machine": .01, "ambience": .02,
         "nature": .01, "sparkle": .03, "burn": .02, "piano": .02}
db = sqlite3.connect(LIB / "edit_assets.db")
rows = db.execute("""select x.asset_id, x.content_hash, x.top_type, x.type_score, x.mood, x.mood2, x.peak_db, x.attack_ms, x.emb, a.name, x.dur_s from audio_analysis x join assets a using(asset_id)
                     where a.status='active' and x.emb is not null""").fetchall()
good, seen, why = [], set(), collections.Counter()
for aid, h, ty, sc, mood, mood2, peak, att, emb, name, dur in rows:
    if peak < -30: why["silent first second"] += 1; continue
    if sc < a.min_score: why["label not confident"] += 1; continue
    if ty in ("voice", "crowd", "music"): why["voice/crowd/music"] += 1; continue
    if dur and dur > 20 and ty not in ("riser", "reverse", "ambience", "nature"): why["long, music-like or compilation"] += 1; continue
    if h in seen: why["same content"] += 1; continue
    seen.add(h); good.append((aid, ty, sc, mood, mood2, np.frombuffer(emb, dtype=np.float32), name, att))
print(len(rows), "analysed ->", len(good), "usable;", dict(why))
by = collections.defaultdict(list)
for g in good: by[g[1]].append(g)
core = []
for ty, items in by.items():
    n = max(1, round(SHARE.get(ty, .01) * a.target)); E = np.stack([i[5] for i in items]); picked = [int(np.argmax([i[2] for i in items]))]   # start from the most confident
    while len(picked) < min(n, len(items)):
        d = 1 - (E @ E[picked].T).max(axis=1); d[picked] = -1
        if d.max() < 0.03: break                     # the rest are near-duplicates
        picked.append(int(d.argmax()))
    core += [items[i] for i in picked]
print("core set:", len(core), dict(collections.Counter(c[1] for c in core)))
if not a.dry_run:
    db.execute("update audio_analysis set core=0"); ids = [c[0] for c in core]
    db.executemany("update audio_analysis set core=1 where asset_id=?", [(i,) for i in ids])
    for aid, ty, sc, mood, mood2, _, name, att in core:
        db.execute("update assets set mood=?, tags=trim(tags||' '||?), tagged_by='content' where asset_id=?", (f"{mood} {mood2}", f"{ty} {mood} {mood2}", aid))
    db.commit(); print("saved")
