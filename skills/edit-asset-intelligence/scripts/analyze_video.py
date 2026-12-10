"""Analyse transition / overlay / light-leak / glitch clips by CONTENT: samples frames with ffmpeg and measures brightness, black background (screen-blend safe),
colour warmth, saturation, screen coverage, flicker, when the peak happens. Classifies style = flash | leak | burn | dust_grain | glitch | texture | other.
Writes table video_analysis in edit_assets.db. Local, zero Claude tokens. Usage: python analyze_video.py [--limit N] [--workers 6]"""
import argparse, hashlib, sqlite3, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); from assetlib import LIB
ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int); ap.add_argument("--workers", type=int, default=6)
ap.add_argument("--restyle", action="store_true", help="re-run only the glitch/grain check on clips already analysed and update `style`; prints every change"); a = ap.parse_args()
db = sqlite3.connect(LIB / "edit_assets.db")
db.execute("""create table if not exists video_analysis(asset_id text primary key, content_hash text, dur_s real, hires int, bg_black real, brightness real, peak_luma real, coverage real,
  warmth real, saturation real, flicker real, peak_pos real, style text, mood text, intensity text, usable int, near_dup_of text, core int default 0, role text, bookends int)""")
try: db.execute("alter table video_analysis add column role text")
except Exception: pass
try: db.execute("alter table video_analysis add column bookends int")
except Exception: pass
NF, W, H = 7, 96, 54
def frame(path, t):
    o = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1", "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return np.frombuffer(o, np.uint8).reshape(H, W, 3).astype(np.float32) / 255 if len(o) == W * H * 3 else None
def fast_hash(path):
    p = Path(path); h = hashlib.sha1(str(p.stat().st_size).encode())
    with open(p, "rb") as f: h.update(f.read(2 << 20)); f.seek(max(0, p.stat().st_size - (2 << 20))); h.update(f.read())
    return h.hexdigest()
def extras(path, dur):
    """10 spots x 2 consecutive 320x180 frames (the 96x54 samples above wash out grain and slice tears). tear = biggest jump between neighbouring row-averages (glitch slices);
    lum/p99/lit = overall brightness, top highlights, share of lit pixels; tc = how alike two consecutive frames are (grain re-randomises each frame)."""
    tear = p99 = fringe = hp = 0.0; lum, lit, tc = [], [], []
    def blur(x, r=2): p = np.pad(x, r, mode="edge"); c = np.pad(p.cumsum(0).cumsum(1), ((1, 0), (1, 0))); s = 2 * r + 1; return (c[s:, s:] - c[:-s, s:] - c[s:, :-s] + c[:-s, :-s]) / (s * s)
    for k in range(10):
        o = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, dur * (0.05 + 0.09 * k) - 0.04):.3f}", "-i", path, "-frames:v", "2", "-vf", "scale=320:180", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        if len(o) < 2 * 320 * 180 * 3: continue
        F = np.frombuffer(o[:2 * 320 * 180 * 3], np.uint8).reshape(2, 180, 320, 3).astype(np.float32) / 255; L = F @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        mx, mn = F[0].max(-1), F[0].min(-1); fringe = max(fringe, float(((mx > 0.7) & ((mx - mn) / (mx + 1e-6) > 0.8)).mean())); hp = max(hp, float(np.abs(L[0] - blur(L[0])).mean()))   # saturated red/cyan/yellow edges; fine-detail energy
        tear = max(tear, float(np.abs(np.diff(L[0].mean(1))).max())); p99 = max(p99, float(np.percentile(L, 99))); lum.append(float(L.mean())); lit.append(float((L > 0.15).mean()))
        if L.mean() > 0.003 and L[0].std() > 0 and L[1].std() > 0: tc.append(float(np.corrcoef(L[0].ravel(), L[1].ravel())[0, 1]))
    return dict(tear=tear, fringe=fringe, hp=hp, p99=p99, lum=float(np.mean(lum)) if lum else 0.0, lit=float(np.mean(lit)) if lit else 0.0, tc=float(np.mean(tc)) if tc else 1.0)
def restyle(style, x):
    """Thresholds set on the 88-clip library (2026-11-04). Cautious on purpose: a clip these rules cannot place keeps its old style rather than getting a wrong one.
    Known misses: very short glitch bursts that are blank at every sample, and grain that is static between frames."""
    if x["tear"] >= 0.40 and x["fringe"] >= 0.05: return "glitch"                                              # bright slice bars with saturated red/cyan fringes (checked by eye on frames); grey grunge bands and warm flashes fail the fringe test
    if x["lum"] < 0.08 and x["p99"] < 0.5 and x["lit"] < 0.1 and x["tc"] < 0.95 and x["hp"] < 0.015: return "dust_grain"   # dark, sparse, fine specks that change every frame (hp limit keeps out digital-character fields)
    return style
def work(row):
    aid, path, dur, w = row
    try:
        d = max(dur, 0.2); ts = [min(0.02, d / 10)] + [d * (k + .5) / (NF - 2) for k in range(NF - 2)] + [max(d - 0.05, d * .9)]; fr = [frame(path, t) for t in ts]; fr = [f for f in fr if f is not None]
        if len(fr) < 3: return aid, None
        L = np.array([(0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]) for f in fr]); m = L.mean((1, 2)); pk = int(m.argmax())
        edge = np.concatenate([L[:, :6].ravel(), L[:, -6:].ravel(), L[:, :, :6].ravel(), L[:, :, -6:].ravel()])
        bg_black = float((edge < 0.08).mean()); allf = np.stack(fr); bright = allf[pk]
        mask = L > 0.2; lit_all = allf[mask]; warm = float((lit_all[:, 0] - lit_all[:, 2]).mean()) if len(lit_all) else 0.0           # warmth over every lit pixel of every sampled frame
        mx, mn = allf.max(-1), allf.min(-1); sat = float(((mx - mn) / (mx + 1e-6))[mask].mean()) if mask.any() else 0.0
        cov = float((L.max(0) > 0.30).mean()); flick = float(np.abs(np.diff(m)).mean() / (m.mean() + 1e-4)); peakpos = pk / (len(fr) - 1)
        hf = float(np.abs(np.diff(L[pk], axis=1)).mean()); peak_luma = float(L.max()); bri = float(m.mean())
        bookends = int(m[0] < 0.12 and m[-1] < 0.12)                                  # starts and ends dark: can sit on a cut
        if bookends and peak_luma > 0.6:
            role = "transition"
            style = "glitch" if (flick > 0.9 and sat > 0.5 and hf > 0.05) else "burn" if (warm > 0.12 and sat > 0.35) else "flash" if dur < 1.0 else "leak"
        elif bookends or bg_black > 0.75:
            role = "overlay"; style = "dust_grain" if (bri < 0.2 and hf > 0.03) else "ambient_light"
        else:
            role = "none"; style = "opaque_texture"                                    # paper, felt, chalkboard, scenes: not screen-blend material
        style = restyle(style, extras(path, d))
        mood = "warm" if warm > 0.08 else "cool" if warm < -0.08 else "neutral"
        inten = "strong" if (peak_luma > 0.85 and cov > 0.5) else "soft" if (peak_luma < 0.55 or cov < 0.25) else "medium"
        usable = int(role != "none" and bool(w and w >= 1280))
        return aid, (fast_hash(path), dur, int(bool(w and w >= 1280)), bg_black, bri, peak_luma, cov, warm, sat, flick, peakpos, style, mood, inten, usable, role, bookends)
    except Exception as ex: return aid, None
if a.restyle:
    old = db.execute("select a.asset_id, a.name, a.path, a.duration_s, v.style from assets a join video_analysis v using(asset_id)").fetchall()
    def one(r):
        try: return r, restyle(r[4], extras(r[2], max(r[3], 0.2)))
        except Exception: return r, r[4]
    n = 0
    with ThreadPoolExecutor(a.workers) as ex:
        for r, new in ex.map(one, old):
            if new != r[4]: db.execute("update video_analysis set style=? where asset_id=?", (new, r[0])); n += 1; print(f"  {r[1][:44]:44} {r[4]} -> {new}")
    db.commit(); print("RESTYLE_DONE", n, "changed of", len(old)); sys.exit()
q = ("select asset_id, path, duration_s, width from assets where status='active' and type='video' and kind in ('overlay','light_leak','glitch','transition','camera_shutter') "
     "and asset_id not in (select asset_id from video_analysis) and duration_s <= 12" + (f" limit {a.limit}" if a.limit else ""))
rows = db.execute(q).fetchall(); print(len(rows), "clips to analyse", flush=True); done = 0
with ThreadPoolExecutor(a.workers) as ex:
    for aid, r in ex.map(work, rows):
        done += 1
        if r: db.execute("insert or replace into video_analysis(asset_id,content_hash,dur_s,hires,bg_black,brightness,peak_luma,coverage,warmth,saturation,flicker,peak_pos,style,mood,intensity,usable,role,bookends,core) values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)", (aid, *r))
        if done % 100 == 0: db.commit(); print(f"{done}/{len(rows)}", flush=True)
db.commit(); print("VIDEO_ANALYSIS_DONE", len(rows), flush=True)
