"""Analyse .cube LUTs by what they DO to colour (not by name): apply each to synthetic reference patches (gray ramp, skin, sky, foliage, red, ...) and measure
the shift. Writes table lut_analysis in edit_assets.db. Local, numpy only, zero Claude tokens.
look = warm_cinematic | cool_clean | teal_orange | muted_film | punchy | vintage_fade | neutral_clean | technical_conversion
Usage: python analyze_lut.py [--limit N]"""
import argparse, colorsys, hashlib, re, sqlite3, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); from assetlib import LIB
ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int); a = ap.parse_args()
db = sqlite3.connect(LIB / "edit_assets.db")
db.execute("""create table if not exists lut_analysis(asset_id text primary key, content_hash text, size int, warmth real, contrast real, sat_shift real, black_lift real, highlight real,
  teal_orange real, strength real, look text, tech int, near_dup_of text, core int default 0)""")
ramp = np.linspace(0, 1, 11); GR = np.stack([ramp] * 3, 1)                           # gray ramp 0..1
PATCH = np.array([[.76, .58, .48], [.55, .38, .30], [.35, .55, .85], [.30, .55, .25], [.80, .15, .12], [.95, .85, .20], [.20, .30, .60], [.9, .9, .9]])  # skin x2, sky, foliage, red, yellow, blue, white
def parse(path):
    size = None; dmin = np.zeros(3); dmax = np.ones(3); rows = []
    for ln in Path(path).read_text(errors="ignore").splitlines():
        t = ln.strip()
        if not t or t.startswith("#") or t.startswith("TITLE"): continue
        u = t.split()
        if u[0] == "LUT_3D_SIZE": size = int(u[1])
        elif u[0] == "LUT_1D_SIZE": return None, "1d"
        elif u[0] == "DOMAIN_MIN": dmin = np.array(u[1:4], float)
        elif u[0] == "DOMAIN_MAX": dmax = np.array(u[1:4], float)
        elif re.match(r"^[-\d.eE+]+$", u[0]) and len(u) >= 3: rows.append([float(x) for x in u[:3]])
    if not size or len(rows) != size ** 3: return None, "bad"
    return (np.array(rows).reshape(size, size, size, 3), dmin, dmax), size       # index order [b][g][r] (R fastest)
def apply(lut, x):
    t, dmin, dmax = lut; n = t.shape[0]; p = np.clip((x - dmin) / (dmax - dmin), 0, 1) * (n - 1)
    i0 = np.floor(p).astype(int).clip(0, n - 2); f = p - i0; out = np.zeros_like(x)
    for dr in (0, 1):
        for dg in (0, 1):
            for db_ in (0, 1):
                wgt = (f[:, 0] if dr else 1 - f[:, 0]) * (f[:, 1] if dg else 1 - f[:, 1]) * (f[:, 2] if db_ else 1 - f[:, 2])
                out += wgt[:, None] * t[i0[:, 2] + db_, i0[:, 1] + dg, i0[:, 0] + dr]
    return out
luma = lambda c: 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]
chroma = lambda c: c.max(-1) - c.min(-1)
q = "select asset_id, path, name from assets where status='active' and type='lut' and asset_id not in (select asset_id from lut_analysis)" + (f" limit {a.limit}" if a.limit else "")
rows = db.execute(q).fetchall(); print(len(rows), "LUTs to analyse", flush=True); skipped = 0
for i, (aid, path, name) in enumerate(rows):
    try:
        lut, size = parse(path)
        if lut is None: skipped += 1; continue
        h = hashlib.sha1(Path(path).read_bytes()).hexdigest()
        g = apply(lut, GR); P = apply(lut, PATCH)
        warmth = float(((g[:, 0] - g[:, 2])[2:9]).mean())                     # R-B over midtones of the gray ramp (+ = warm)
        contrast = float((luma(g)[8] - luma(g)[2]) / (ramp[8] - ramp[2]))      # slope between 20% and 80%
        sat = float(chroma(P).mean() / (chroma(PATCH).mean() + 1e-6))
        black = float(luma(g)[0]); high = float(luma(g)[10])
        to = float(((g[8, 0] - g[8, 2]) - (g[2, 0] - g[2, 2])))                # highlights warmer than shadows (+ = teal/orange split)
        strength = float(np.abs(g - GR).mean() + np.abs(P - PATCH).mean())
        tech = int(bool(re.search(r"\blog\b|slog|clog|vlog|rec ?709|to rec|conversion|s-?log|v-log|rec2020|aces", (path + name).lower())) or high < 0.8 or contrast > 1.9)
        if tech: look = "technical_conversion"
        elif strength < 0.03: look = "neutral_clean"
        elif to > 0.12 and abs(warmth) < 0.25: look = "teal_orange"
        elif warmth > 0.04: look = "warm_cinematic"
        elif warmth < -0.04: look = "cool_clean"
        elif black > 0.04 and contrast < 0.95: look = "vintage_fade"
        elif sat < 0.88 and contrast < 1.12: look = "muted_film"
        elif contrast > 1.12 or sat > 1.12: look = "punchy"
        else: look = "neutral_clean"
        db.execute("insert or replace into lut_analysis values(?,?,?,?,?,?,?,?,?,?,?,?,?,0)", (aid, h, size, warmth, contrast, sat, black, high, to, strength, look, tech, None))
    except Exception as ex: print("SKIP", name[:40], str(ex)[:60], flush=True)
    if (i + 1) % 200 == 0: db.commit(); print(f"{i+1}/{len(rows)}", flush=True)
db.commit(); print("LUT_ANALYSIS_DONE", len(rows), "skipped(1d/bad):", skipped, flush=True)
