"""Brand -> edit asset profile, deterministic (no Claude tokens). Reads a brand's _brand_context.json, applies references/brand-edit-rules.json to the
content-analysed SFX library, writes {slug}-edit-asset-profile.json and {slug}-sfx-library.json (the builder's --library file) into <--out>/_system/.
Usage: python profile_from_brand.py --context <_brand_context.json> --out <client folder> [--cuts 4] [--duration 30] [--dont "neon,glow"] [--rights cleared]
Works for any brand that has personality_axes (energy/register/tone/time 0-10); a palette adds colour warmth; guidelines/--dont add exclusions."""
import argparse, colorsys, json, re, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); from assetlib import connect, access_sql, brand_modes, OLD_MODES
RULES = json.load(open(HERE.parent / "references" / "brand-edit-rules.json", encoding="utf-8"))
ap = argparse.ArgumentParser()
ap.add_argument("--context", required=True); ap.add_argument("--out", required=True); ap.add_argument("--cuts", type=int, default=4); ap.add_argument("--duration", type=float, default=30)
ap.add_argument("--dont", default=""); ap.add_argument("--rights"); ap.add_argument("--guidelines")
ap.add_argument("--mode", help="one reel mode (new name or old 1.1-2.2); default: the modes the brand's content strategy locks, or all when none")
a = ap.parse_args()
ctx = json.load(open(a.context, encoding="utf-8")); slug = ctx["brand"]["slug"]; ax = ctx["personality_axes"]
modes = [OLD_MODES.get(a.mode, a.mode)] if a.mode else brand_modes(a.out, slug)
ACC, ACCP = access_sql(slug, modes)   # built-in + this brand's own competitor assets, for the modes it uses (mode layout 2026-11-23)
sc = {k: (float(ax[k]) - 5) / 5 for k in ("energy", "register", "tone", "time")}                      # -1..1
def w(spec): return spec["base"] + spec["e"] * sc["energy"] + spec["r"] * sc["register"] + spec["t"] * sc["tone"] + spec["m"] * sc["time"]
# palette warmth: share of warm vs cool among clearly coloured swatches
hexes = re.findall(r"#[0-9A-Fa-f]{6}", json.dumps(ctx.get("palette", {})))
warm = cool = 0
for h in set(hexes):
    r, g, b = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]; hue, s, v = colorsys.rgb_to_hsv(r, g, b)
    if s < .25 or v < .15: continue
    if hue < 70 / 360 or hue > 330 / 360: warm += 1
    elif 170 / 360 < hue < 280 / 360: cool += 1
warmth = "warm" if warm > cool else "cool" if cool > warm else "neutral"
# exclusions from the DON'Ts (guidelines file if present, plus --dont)
dont = a.dont.lower()
gl = Path(a.guidelines) if a.guidelines else Path(a.out) / "01-brand" / f"{slug}-brand-guidelines.md"
if gl.exists():
    m = re.search(r"\*\*DON'T\*\*(.*?)(\*\*Open items|\Z)", gl.read_text(encoding="utf-8"), re.S | re.I)
    dont += " " + (m.group(1).lower() if m else "")
avoid_types = sorted({t for kw, ts in RULES["avoid_keywords"].items() if re.search(r"\b" + kw, dont) for t in ts})
glow_cap = bool(re.search(r"\bglow", dont))
tw = {t: w(s) for t, s in RULES["sfx_types"].items()}; mw = {m: w(s) for m, s in RULES["sfx_moods"].items()}
E = float(ax["energy"]); n_events = round(a.duration / 30 * (RULES["density_per_30s"]["base"] + RULES["density_per_30s"]["per_energy_point"] * E))
gain = RULES["gain_db"]["base"] + RULES["gain_db"]["per_energy_point"] * (E - 5)
db = connect(); pool = db.execute("""select x.asset_id, a.name, a.path, a.rights_status, x.top_type, x.type_score, x.mood, x.mood2, x.dur_s, x.emb, x.content_hash, x.peak_db, m.category
   from audio_analysis x join assets a using(asset_id) left join sfx_kit_meta m on m.asset_id=a.asset_id
   where a.status='active' and x.emb is not null""" + ACC + (" and a.rights_status = ?" if a.rights else ""), ACCP + ([a.rights] if a.rights else [])).fetchall()
cands = []
for aid, name, path, rights, ty, conf, m1, m2, dur, emb, h, peak, cat in pool:      # same filter as brand-sound-effect engine/pool.py
    if conf < RULES["min_confidence"] or ty not in tw:                               # checker unsure: the pack author's own label decides, when there is one
        ty, conf = RULES["author_category_types"].get(cat or ""), RULES["author_label_conf"]
        if ty not in tw: continue
    if peak <= -30 and ty not in RULES["quiet_start_ok"]: continue                   # risers and reverse swells start quiet on purpose
    if dur > 20 and ty not in ("riser", "reverse", "ambience", "nature"): continue
    if ty in avoid_types or ty not in tw or tw[ty] < RULES["min_type_weight"]: continue     # a type the brand does not suit is never picked, whatever its mood
    cands.append(dict(id=aid, name=name, path=path, rights=rights, type=ty, conf=conf, mood=m1, mood2=m2, dur=dur, emb=np.frombuffer(emb, dtype=np.float32), hash=h,
                      score=tw[ty] * conf + 0.5 * (mw.get(m1, 0) + 0.5 * mw.get(m2, 0))))
roles, lib, used = {}, {}, set()
for role, spec in RULES["roles"].items():
    if E < spec.get("min_energy", 0): continue
    n = a.cuts if spec["count"] == "cuts" else spec["count"]
    pool_r = sorted([c for c in cands if c["type"] in spec["types"] and c["score"] >= RULES["min_role_score"] and c["dur"] <= spec.get("max_dur_s", 99)], key=lambda c: -c["score"]); picked = []
    for c in pool_r:
        if c["id"] in used or c["hash"] in {p["hash"] for p in picked}: continue
        if picked and max(float(c["emb"] @ p["emb"]) for p in picked) > 0.93: continue          # keep picks audibly different
        picked.append(c)
        if len(picked) == n: break
    for i, c in enumerate(picked, 1):
        key = f"{role}_{i}"; used.add(c["id"])
        g = gain + (RULES["gain_db"]["whoosh_base"] - RULES["gain_db"]["base"] if c["type"] in ("whoosh", "swipe") else 0)
        lib[key] = {"file": c["path"], "gain_db": round(g, 2), "use": f"{role}: {c['type']} / {c['mood']}", "rights": c["rights"], "asset_id": c["id"]}
    roles[role] = [{"key": f"{role}_{i}", "asset_id": c["id"], "name": c["name"][:60], "type": c["type"], "mood": f"{c['mood']} {c['mood2']}", "conf": round(c["conf"], 2), "dur_s": round(c["dur"], 1)} for i, c in enumerate(picked, 1)]
trans = ("whip / flash cuts" if E >= 7 and "glitch" not in avoid_types else "soft light leak or film burn" if sc["register"] > .3 else "light flash")
prefs = {"energy": E, "register": ax["register"], "tone": ax["tone"], "time": ax["time"], "palette_warmth": warmth, "avoid_sfx_types": avoid_types,
         "sfx_events_target": n_events, "sfx_gain_db": round(gain, 1), "transition_style": trans,
         "overlay_opacity_cap": round(min(0.35 + 0.05 * E, 0.5 if glow_cap else 1.0), 2), "overlay_kind": "light leak / dust" if warmth != "cool" else "flare / clean light",
         "lut_look": {"warm": "warm cinematic", "cool": "cool clean / teal-leaning", "neutral": "neutral filmic"}[warmth] + (", timeless filmic" if sc["time"] > .3 else ", contemporary punch" if sc["time"] < -.3 else ""),
         "bgm_tempo_bpm": [int(60 + E * 8 - 20), int(60 + E * 8 + 20)], "bgm_mood": "calm, elegant" if E < 4 else "uplifting, steady" if E < 7 else "driving, high energy"}
# ---- video + LUT layers (content-analysed: video_analysis, lut_analysis) ----
def feat_pick(cs, n, vec, thr):
    cs = sorted([c for c in cs if c["score"] > 0.15], key=lambda c: -c["score"]); out = []
    for c in cs:
        if any(c["hash"] == p["hash"] for p in out): continue
        if out and min(float(np.linalg.norm(c["v"] - p["v"])) for p in out) < thr: continue
        out.append(c)
        if len(out) == n: break
    return out
bonus = RULES["colour_match_bonus"]
def colour_bonus(mood): return bonus["neutral"] if mood == "neutral" else bonus["match"] if mood == warmth else bonus["mismatch"] if warmth != "neutral" else 0.0
vrows = db.execute("""select x.asset_id, a.name, a.path, a.rights_status, x.style, x.mood, x.intensity, x.role, x.dur_s, x.peak_luma, x.coverage, x.warmth, x.saturation, x.content_hash from video_analysis x join assets a using(asset_id)
   where a.status='active' and x.usable=1""" + ACC + (" and a.rights_status = ?" if a.rights else ""), ACCP + ([a.rights] if a.rights else [])).fetchall()
vc = {"transition": [], "overlay": []}
for aid, name, path, rights, style, mood, inten, role, dur, pk, cov, wm, sat, h in vrows:
    if role not in vc: continue
    if role == "transition" and not (RULES["transition_len_s"][0] <= dur <= RULES["transition_len_s"][1]): continue     # a cut transition must be short
    if role == "overlay" and not (RULES["overlay_len_s"][0] <= dur <= RULES["overlay_len_s"][1]): continue         # an ambient overlay must last
    sw = RULES["transition_styles" if role == "transition" else "overlay_styles"].get(style)
    if not sw or (role == "transition" and style in avoid_types) or (style == "glitch" and "glitch" in avoid_types): continue
    sc_ = w(sw) + 0.5 * w(RULES["intensity"][inten]) + colour_bonus(mood) - (0.3 if glow_cap and inten == "strong" else 0)
    vc[role].append(dict(id=aid, name=name, path=path, rights=rights, style=style, mood=mood, inten=inten, dur=dur, score=sc_, hash=h, v=np.array([pk, cov, wm * 3, sat, min(dur, 3) / 3])))
transitions = feat_pick(vc["transition"], a.cuts, None, 0.18); overlays = feat_pick(vc["overlay"], 2, None, 0.18)
cap = prefs["overlay_opacity_cap"]
lrows = db.execute("""select x.asset_id, a.name, a.path, a.rights_status, x.look, x.warmth, x.contrast, x.sat_shift, x.black_lift, x.highlight, x.teal_orange, x.strength, x.content_hash from lut_analysis x join assets a using(asset_id)
   where a.status='active' and x.tech=0 and x.strength between 0.04 and 0.5""" + ACC + (" and a.rights_status = ?" if a.rights else ""), ACCP + ([a.rights] if a.rights else [])).fetchall()
lc = []
for aid, name, path, rights, look, wm, ct, st, bl, hi, to, strg, h in lrows:
    lw = RULES["lut_looks"].get(look)
    if not lw: continue
    pal = 0.3 if (look == "warm_cinematic" and warmth == "warm") or (look == "cool_clean" and warmth == "cool") else -0.2 if (look == "warm_cinematic" and warmth == "cool") or (look == "cool_clean" and warmth == "warm") else 0
    lc.append(dict(id=aid, name=name, path=path, rights=rights, look=look, score=w(lw) + pal - abs(strg - 0.15), hash=h, v=np.array([wm * 2, ct, st, bl * 4, hi, to * 2, strg * 3])))
grade = feat_pick(lc, 3, None, 0.12)
vid = {"transitions": [{"asset_id": c["id"], "name": c["name"], "style": c["style"], "mood": c["mood"], "intensity": c["inten"], "dur_s": round(c["dur"], 2), "blend": "screen", "opacity": min(0.55, cap), "path": c["path"], "rights": c["rights"]} for c in transitions],
       "overlays": [{"asset_id": c["id"], "name": c["name"], "style": c["style"], "mood": c["mood"], "dur_s": round(c["dur"], 2), "blend": "screen", "opacity": min(0.3, cap), "path": c["path"], "rights": c["rights"]} for c in overlays],
       "grade": [{"asset_id": c["id"], "name": c["name"], "look": c["look"], "strength": "primary" if i == 0 else "alternate", "path": c["path"], "rights": c["rights"]} for i, c in enumerate(grade)]}

# ---- music (BGM): mood weights + tempo fit (octave tolerant) + vocal penalty ----
MU = RULES["music"]; lo_bpm, hi_bpm = prefs["bgm_tempo_bpm"]
def tempo_fit(t):
    best = min(abs(t * k - min(max(t * k, lo_bpm), hi_bpm)) for k in (0.5, 1, 2)); return MU["tempo_fit_bonus"] if best == 0 else -MU["tempo_miss_penalty"] * min(best / 40, 1)
mrows = db.execute("""select x.asset_id, a.name, a.path, a.rights_status, x.dur_s, x.tempo, x.energy_db, x.best_start_s, x.mood, x.mood2, x.mood_score, x.vocals, x.emb, x.content_hash, b.bpm, b.steady from music_analysis x join assets a using(asset_id) left join music_beats b using(asset_id)
   where a.status='active' and x.usable=1 and x.dur_s >= ? and lower(a.name) not like '%sound effect%' and lower(a.name) not like '%sfx%' and lower(a.name) not like '%effects%'""" + ACC + (" and a.rights_status = ?" if a.rights else ""), (MU["min_dur_s"], *ACCP, *([a.rights] if a.rights else []))).fetchall()
mc = []
for aid, name, path, rights, dur, tempo, en, bs, m1, m2, msc, voc, emb, h, bpm, steady in mrows:
    if bpm: tempo = bpm                       # the beat map (import_music.py) is more exact than the tempo guess, which can come out at half or double
    mwt = RULES["music_moods"].get(m1)
    if not mwt: continue
    sc_ = w(mwt) * (0.5 + 0.5 * msc) + 0.3 * w(RULES["music_moods"].get(m2, mwt)) + tempo_fit(tempo) - (MU["vocal_penalty"] if voc > MU["vocal_threshold"] else 0.1 * voc) + (0.3 if steady else -0.3 if bpm else 0)   # steady beat map = cuts can sync (beat_map.py fit)
    mc.append(dict(id=aid, name=name, path=path, rights=rights, dur=dur, tempo=tempo, steady=steady, beat_map=bool(bpm), bs=bs, mood=m1, mood2=m2, voc=voc, score=sc_, hash=h, emb=np.frombuffer(emb, dtype=np.float32)))
mc.sort(key=lambda c: -c["score"]); music = []
for c in mc:
    if any(c["hash"] == p_["hash"] or float(c["emb"] @ p_["emb"]) > 0.95 for p_ in music): continue
    music.append(c)
    if len(music) == MU["count"]: break
vid["music"] = [{"asset_id": c["id"], "name": c["name"], "mood": c["mood"], "tempo_bpm": round(c["tempo"]), "dur_s": round(c["dur"]), "vocals_prob": round(c["voc"], 2), "beat_map": c["beat_map"], "steady": bool(c["steady"]), "role": "primary" if i == 0 else "alternate",
                 "use": {"start_s": round(c["bs"]), "duration_s": a.duration, "fade_s": MU["fade_s"], "gain_db": MU["gain_db"]}, "path": c["path"], "rights": c["rights"]} for i, c in enumerate(music)]

def typography(ctx):
    """caption/heading/body font family + real file from brand_ruleset.typography.picks (written by /brand-visual's font picker); the edit steps read THIS, never guess a font"""
    p = ((ctx.get("brand_ruleset") or {}).get("typography") or {}).get("picks") or {}; ff = p.get("font_files") or {}
    if not p: return {"note": "no brand_ruleset.typography.picks (older brand): ask for the caption font file, or use a neutral clean font and say so"}
    res, jf = {}, p.get("job_fonts") or {}                                      # job_fonts: per-format text job -> font, from the Google font master
    for role, wt, job in (("heading", "bold", None), ("body", "regular", None), ("caption", None, "reel_captions"), ("hook", None, "reel_hook")):
        c = jf.get(job) or p.get(role) or {}; fam = c.get("family")
        if not fam: continue
        wt = wt or ("bold" if (c.get("weight") or 700) >= 600 else "regular"); files = ff.get(fam, [])
        res[role] = {"family": fam, "weight": wt, "file": next((f for f in files if f.endswith("-Bold.ttf" if wt == "bold" else "-Regular.ttf")), None) or next((f for f in files if ("VariableFont" in f or "[" in f) and "Italic" not in f), None), "files": files}
    return res
def coherence(ctx, vid):
    """One brand kit: do the picks (fonts, transitions, overlays, grade, music, layer images) pull the same way as each other and as the brand's scores?
    Words come from references/feel-words.json: DB `feel` column for edit assets, the font picker's tags for fonts, measured feel for layer images. A group 'leans' toward a word
    when at least half of its picks carry it; a clash is a lean toward one pole of a pair against another group's (or the brand's) lean toward the opposite pole."""
    FW = json.load(open(HERE.parent / "references" / "feel-words.json", encoding="utf-8"))["pairs"]; opp = {x: y for k, (lo, hi) in FW.items() if k != "weight" for x, y in ((lo, hi), (hi, lo))}      # weight (soft/bold) describes a look, not a mood, so it never counts as a clash
    want = {}
    for axis, hi_w, lo_w in (("energy", "energetic", "calm"), ("register", "premium", "casual"), ("tone", "formal", "playful")):
        if abs(sc[axis]) >= .2: want[hi_w if sc[axis] > 0 else lo_w] = round(abs(sc[axis]), 2)
    if sc["time"] <= -.2: want["modern"] = round(abs(sc["time"]), 2)                   # a timeless brand is not automatically retro: only the trendy side is a wish
    if warmth != "neutral": want[warmth] = 0.5
    feel_of = lambda ids: [(db.execute("select feel from assets where asset_id=?", (i,)).fetchone() or [""])[0].split() for i in ids]
    groups = {"transitions": feel_of([t["asset_id"] for t in vid["transitions"]]), "overlays": feel_of([t["asset_id"] for t in vid["overlays"]]),
              "grade": feel_of([t["asset_id"] for t in vid["grade"][:1]]), "music": feel_of([t["asset_id"] for t in vid["music"][:1]])}
    pk = ((ctx.get("brand_ruleset") or {}).get("typography") or {}).get("picks") or {}
    if pk.get("heading"): groups["fonts"] = [pk["heading"].get("feel", []), (pk.get("body") or {}).get("feel", [])]
    li = Path(a.context).parent / "layer_refs_index.json"
    if li.exists():
        imgs = [e.get("feel", []) for e in json.load(open(li, encoding="utf-8")).get("images", []) if "feel" in e]
        if imgs: groups["layer_images"] = imgs
    lean = {}
    for g, lists in groups.items():
        lists = [l for l in lists if l]
        if not lists: continue
        cnt = {}
        for l in lists:
            for x in set(l): cnt[x] = cnt.get(x, 0) + 1
        lean[g] = sorted(x for x, n in cnt.items() if x in opp and n >= max(1, len(lists) / 2) and opp[x] not in cnt)      # a word counts if half the picks have it and the opposite pole is absent
    clashes = []
    for g, ws in lean.items():
        for x in ws:
            if x in want or opp[x] not in want: continue
            clashes.append(f"{g} lean {x}, but the brand wants {opp[x]} (score weight {want[opp[x]]})")
    gl = list(lean.items())
    for i in range(len(gl)):
        for j in range(i + 1, len(gl)):
            for x in gl[i][1]:
                if opp[x] in gl[j][1]: clashes.append(f"{gl[i][0]} lean {x} but {gl[j][0]} lean {opp[x]}")
    return {"brand_wants": want, "lean": lean, "clashes": clashes, "coherent": not clashes,
            "note": "feel words only; check by eye before locking. Groups with no analysed/tagged picks are left out, not guessed."}
coh = coherence(ctx, vid)
print("coherence:", "OK, picks pull the same way" if coh["coherent"] else f"{len(coh['clashes'])} clash(es)", "| lean:", coh["lean"], "| brand wants:", coh["brand_wants"])
for c_ in coh["clashes"]: print("  CLASH:", c_)
out = Path(a.out) / "_system"; out.mkdir(parents=True, exist_ok=True)
json.dump({"slug": slug, "brand": ctx["brand"]["name"], "reel_modes": modes or "all", "preferences": prefs, "typography": typography(ctx), "coherence": coh, "sfx_roles": roles, "sfx_library_map": {k: v["file"] for k, v in lib.items()}, **vid,
           "note": "SFX picked by content analysis. Video/LUT/music picks follow the same rules once those layers are analysed; until then use the preferences above."},
          open(out / f"{slug}-edit-asset-profile.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
json.dump(lib, open(out / f"{slug}-sfx-library.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(f"{slug}: warmth={warmth} avoid={avoid_types} events={n_events} gain={prefs['sfx_gain_db']}dB transition={trans}")
for r, ps in roles.items(): print(f"  {r:8}", " | ".join(f"{p['type']}/{p['mood'].split()[0]} {p['conf']}" for p in ps))
print("  trans   ", " | ".join(f"{t['style']}/{t['mood']}/{t['intensity']} {t['name'][:18]}" for t in vid["transitions"]))
print("  overlay ", " | ".join(f"{t['style']}/{t['mood']} {t['name'][:18]}" for t in vid["overlays"]))
print("  music   ", " | ".join(f"{t['mood']}/{t['tempo_bpm']}bpm/voc{t['vocals_prob']} {t['name'][:20]}" for t in vid["music"]))
print("  grade   ", " | ".join(f"{t['look']} {t['name'][:18]}" for t in vid["grade"]))
