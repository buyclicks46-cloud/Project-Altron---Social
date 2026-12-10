"""Shared by moments / pick_sounds / qa: the sound pool (every pickable sound in the edit-asset library), the brand's type weights, role maps.
Needs only numpy + sqlite3. Nothing here writes to the library database (opened read-only)."""
import json
import os
import re
import sqlite3
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SKILL_DIR = HERE.parent
DEFAULT_LIB = Path(__file__).resolve().parents[3] / "Master Assets" / "Edit Assets" / "_system"
LONG_OK = ("riser", "reverse", "ambience", "nature")      # long files are fine for these types only (same filter as profile_from_brand.py)

ROLE_TEXT = {  # what each role should sound like: the query for the semantic match
    "cut": "a short whoosh or swish for a fast cut",
    "hit": "a punchy impact hit",
    "accent": "a bright chime or notification ding",
    "ui": "a soft clean UI pop or click",
    "build": "a rising tension riser that builds up",
    "shutter": "a camera shutter click",
}
# duration window (seconds) where a sound of this role feels right; outside it the score drops
ROLE_DUR = {"cut": (0.15, 1.6), "hit": (0.3, 3.0), "accent": (0.2, 2.5), "ui": (0.04, 0.8), "build": (0.8, 5.0), "shutter": (0.1, 1.5)}
OPENVERSE_TERMS = {
    "cut": ["whoosh short", "swish transition", "swipe whoosh"], "hit": ["impact hit short", "cinematic hit", "thud impact"],
    "accent": ["notification chime", "ding bell", "sparkle"], "ui": ["soft pop", "ui click", "mouse click"],
    "build": ["riser", "tension riser", "reverse swell"], "shutter": ["camera shutter"],
}
GENERATE_HINT = {  # earshot bank: words to look for in a bank sound id, per role (code-made last resort)
    "cut": ["whoosh", "swish"], "hit": ["cut_hit", "impact", "boom"], "accent": ["chime", "ding", "notify", "bell"], "ui": ["click", "pop"],
    "build": ["riser", "rise"], "shutter": ["shutter"],
}


def lib_dir():
    return Path(os.environ.get("EDIT_ASSET_LIBRARY") or DEFAULT_LIB)


def rules_path():
    env = os.environ.get("EDIT_ASSET_RULES")
    cands = [Path(env)] if env else []
    cands += [SKILL_DIR.parent / "edit-asset-intelligence" / "references" / "brand-edit-rules.json",
              Path.home() / ".claude" / "skills" / "edit-asset-intelligence" / "references" / "brand-edit-rules.json",
              Path(__file__).resolve().parents[2] / "edit-asset-intelligence" / "references" / "brand-edit-rules.json"]
    for p in cands:
        if p.exists():
            return p
    raise SystemExit("blocked_missing_dependency: brand-edit-rules.json not found (install /edit-asset-intelligence or set EDIT_ASSET_RULES)")


def rules():
    return json.loads(rules_path().read_text(encoding="utf-8"))


def connect():
    p = lib_dir() / "edit_assets.db"
    if not p.exists():
        raise SystemExit(f"blocked_missing_dependency: library database not found at {p} (set EDIT_ASSET_LIBRARY)")
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    return c


def pickable_pool(R=None, rights=None, brand=None, mode=None):
    """Every analysed sound effect the brand rules can use (the 'pickable' set). Returns list of dicts incl. numpy embedding.
    brand/mode (mode layout 2026-11-23): only built-in sounds and this brand's own competitor sounds, that this reel mode may use."""
    R = R or rules()
    db = connect()
    has_meta = db.execute("select 1 from sqlite_master where name='sfx_kit_meta'").fetchone() is not None
    meta_cols = ("m.sync_at as wz_sync, m.under_vo_db as wz_under_vo, m.description as wz_desc, m.category as wz_cat" if has_meta
                 else "null as wz_sync, null as wz_under_vo, null as wz_desc, null as wz_cat")
    join = "left join sfx_kit_meta m on m.asset_id=a.asset_id" if has_meta else ""
    acc, accp, src_col = "", [], "'built-in'"
    if {"source", "brand", "modes"} <= {c[1] for c in db.execute("pragma table_info(assets)")}:   # older library copies have no mode columns
        src_col = "coalesce(a.source,'built-in')"
        acc, accp = " and (coalesce(a.source,'built-in')='built-in' or a.brand=?)", [(brand or "").lower()]
        if mode: acc += " and a.modes like ?"; accp.append(f'%"{mode}"%')
    rows = db.execute(f"""select a.asset_id,a.name,a.pack,a.rights_status,a.path,x.top_type,x.type_score,x.mood,x.mood2,x.peak_db,x.rms_db,x.dur_s,x.emb,{src_col} as source,{meta_cols}
        from audio_analysis x join assets a using(asset_id) {join}
        where a.status='active' and a.kind!='music' and x.emb is not null{acc}""", accp).fetchall()
    out = []
    for r in rows:
        typ, conf = r["top_type"], float(r["type_score"])
        if conf < R["min_confidence"] or typ not in R["sfx_types"]:     # checker unsure: the pack author's own label decides, when there is one
            typ = R.get("author_category_types", {}).get(r["wz_cat"] or "")
            m = re.match(r"ref-(\w+?)_", r["name"] or "") if r["pack"] == "reel-harvest" else None
            if typ not in R["sfx_types"] and m and m.group(1) in R["roles"]:
                typ = R["roles"][m.group(1)]["types"][0]   # a clip harvested by /video-style: the role earshot heard it as in the reference reel (2026-11-20)
            if typ not in R["sfx_types"]:
                continue
            conf = R["author_label_conf"]
        if r["peak_db"] <= -30 and typ not in R.get("quiet_start_ok", ()):   # risers and reverse swells start quiet on purpose
            continue
        if r["dur_s"] > 20 and typ not in LONG_OK:
            continue
        if rights and r["rights_status"] != rights:
            continue
        if not os.path.isfile(r["path"]):
            continue
        out.append(dict(id=r["asset_id"], name=r["name"], pack=r["pack"], source=r["source"], rights=r["rights_status"], path=r["path"], type=typ, conf=conf,
                        mood=r["mood"], mood2=r["mood2"], peak_db=float(r["peak_db"]), rms_db=float(r["rms_db"]), dur=float(r["dur_s"]),
                        emb=np.frombuffer(r["emb"], dtype=np.float32), sync_ms=int(round(r["wz_sync"] * 1000)) if r["wz_sync"] is not None else None,
                        under_vo_db=r["wz_under_vo"], desc=r["wz_desc"]))
    return out


def ab_stats(brand, mode):
    """The A/B record (table asset_ab, built by /edit-asset-intelligence asset_ab.py) for this brand and mode:
    {'asset': {id: (shown, picked, kept, perf)}, 'trials': {(slot, source): times picked}}. Empty when there is no record yet."""
    db = connect()
    if not db.execute("select 1 from sqlite_master where name='asset_ab'").fetchone():
        return {"asset": {}, "trials": {}}
    rows = db.execute("""select b.asset_id, b.slot, coalesce(a.source,'built-in'), b.shown, b.picked, b.kept_after_edit, b.perf_score
        from asset_ab b join assets a using(asset_id) where b.brand=? and b.mode in (?, 'any')""", ((brand or "").lower(), mode or "any")).fetchall()
    out = {"asset": {}, "trials": {}}
    for aid, slot, src, sh, pk, kp, pf in rows:
        o = out["asset"].get(aid, (0, 0, 0, None)); out["asset"][aid] = (o[0] + sh, o[1] + pk, o[2] + kp, pf if pf is not None else o[3])
        out["trials"][(slot, src)] = out["trials"].get((slot, src), 0) + pk
    return out


def ab_bonus(ab, slot, c, sources_here):
    """Built-in vs competitor (docs/edit-asset-by-mode-plan.md part 3). Start: the side with fewer than 3 trials in this slot gets a push,
    so both get tested. Then: kept-after-edit rate and performance score, weighted by how much data there is."""
    if not ab or not ab["asset"] and not ab["trials"]:
        return 0.0
    b = 0.0
    if len(sources_here) > 1:
        mine, other = ab["trials"].get((slot, c["source"]), 0), min(ab["trials"].get((slot, s), 0) for s in sources_here if s != c["source"])
        if mine < 3 and mine <= other: b += 0.3
    sh, pk, kp, pf = ab["asset"].get(c["id"], (0, 0, 0, None))
    if sh: b += 0.4 * min(1.0, sh / 10) * (kp / sh)                       # the owner kept it after editing, out of the times it was offered
    if pf is not None: b += 0.4 * pf                                       # performance-feedback score 0-1 (step 6)
    return b


def brand_profile(ctx, dont="", guidelines=None):
    """Same maths as /edit-asset-intelligence's profile_from_brand.py: 4 personality scores -> weight per sound type and mood, DON'Ts -> blocked types."""
    R = rules()
    ax = ctx["personality_axes"]
    sc = {k: (float(ax[k]) - 5) / 5 for k in ("energy", "register", "tone", "time")}
    w = lambda s: s["base"] + s["e"] * sc["energy"] + s["r"] * sc["register"] + s["t"] * sc["tone"] + s["m"] * sc["time"]
    d = (dont or "").lower()
    if guidelines and Path(guidelines).exists():
        m = re.search(r"\*\*DON'T\*\*(.*?)(\*\*Open items|\Z)", Path(guidelines).read_text(encoding="utf-8"), re.S | re.I)
        d += " " + (m.group(1).lower() if m else "")
    avoid = sorted({t for kw, ts in R["avoid_keywords"].items() if re.search(r"\b" + kw, d) for t in ts})
    E = float(ax["energy"])
    gain = R["gain_db"]["base"] + R["gain_db"]["per_energy_point"] * (E - 5)
    return dict(R=R, sc=sc, tw={t: w(s) for t, s in R["sfx_types"].items()}, mw={m: w(s) for m, s in R["sfx_moods"].items()},
                avoid=avoid, energy=E, gain_db=gain, slug=(ctx.get("brand") or {}).get("slug", ""))


def gain_for(bp, typ):
    R = bp["R"]["gain_db"]
    return round(bp["gain_db"] + (R["whoosh_base"] - R["base"] if typ in ("whoosh", "swipe") else 0), 2)


def role_types(R, role):
    return set(R["roles"][role]["types"]) if role in R["roles"] else set()


def mmss(ms):
    ms = int(ms)
    return f"{ms // 60000}:{(ms % 60000) // 1000:02d}.{ms % 1000:03d}"
