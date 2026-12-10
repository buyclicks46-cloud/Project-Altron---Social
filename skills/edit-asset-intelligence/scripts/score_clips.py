"""Give every video clip in edit_assets.db 0-100 feel scores, stored in the asset_scores table. No Claude tokens. Then run feel_tags.py to refresh the feel words.
Runs in the vision environment:  ~\\.claude-vision-data\\venv\\Scripts\\python.exe scripts\\score_clips.py [--db <edit_assets.db>]
Energy is MEASURED, ranked across the clips: Active = flicker, Loud = brightest frame x screen coverage, Calm = the inverse of both.
Vintage and Futuristic come from CLIP on each clip's 3 brightest frames. A clip whose brightest frame is under 5% brightness gets neither: CLIP cannot read near-black frames, so those clips are not rated, not low.
Checked by eye on 88 clips (2026-11-04): energy is right at both ends; high Vintage and Futuristic are right; low Vintage and Futuristic say little, so they earn no word. Rank within clips only: scores do not compare with fonts, images or sounds."""
import argparse, os, sqlite3, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); import assetlib
os.environ.setdefault("HF_HOME", assetlib.HF_HOME)
import numpy as np, torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

ap = argparse.ArgumentParser(); ap.add_argument("--db", default=str(assetlib.DB_PATH)); a = ap.parse_args()
FLOOR = 0.05
P = {"Vintage": ("a vintage, retro, old-fashioned design", "a contemporary, brand new, current design"), "Futuristic": ("a futuristic, high-tech, sci-fi design", "a traditional, historic, classic design")}
T = list(P)
model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32").eval(); proc = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
def feat(o): return o.pooler_output if hasattr(o, "pooler_output") else o
def norm(t): return t / t.norm(dim=-1, keepdim=True)
with torch.no_grad():
    TP = norm(feat(model.get_text_features(**proc(text=[P[t][0] for t in T], return_tensors="pt", padding=True)))); TN = norm(feat(model.get_text_features(**proc(text=[P[t][1] for t in T], return_tensors="pt", padding=True))))
def frame(path, t):
    o = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1", "-vf", "scale=224:224", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return Image.frombytes("RGB", (224, 224), o) if len(o) == 224 * 224 * 3 else None
def pct(values):
    """0-100 rank; ties share a rank. None stays None (not rated)."""
    known = sorted(v for v in values if v is not None); n = len(known)
    return [None if v is None else round((np.searchsorted(known, v, "left") + np.searchsorted(known, v, "right")) / 2 / n * 100, 1) for v in values]

db = sqlite3.connect(a.db)
db.execute("create table if not exists asset_scores(asset_id text, grp text, trait text, score real, source text, primary key(asset_id, trait))")
rows = db.execute("select a.asset_id, a.path, a.duration_s, v.flicker, v.coverage from assets a join video_analysis v using(asset_id)").fetchall()
ids, flick, loud, clip = [], [], [], []
for aid, path, dur, fl, cov in rows:
    fr = [f for f in (frame(path, (dur or 0) * k) for k in (.1, .2, .3, .4, .5, .6, .7, .8, .9)) if f is not None] if Path(path).exists() else []
    fr.sort(key=lambda f: -np.asarray(f, np.float32).mean()); peak = float(np.asarray(fr[0], np.float32).mean() / 255) if fr else None
    s = None
    if peak is not None and peak >= FLOOR:
        with torch.no_grad(): e = norm(norm(feat(model.get_image_features(**proc(images=fr[:3], return_tensors="pt")))).mean(0, keepdim=True))
        s = (torch.sigmoid(30 * (e @ TP.T - e @ TN.T)) * 100)[0]
    ids.append(aid); flick.append(fl); loud.append(None if peak is None or cov is None else peak * cov); clip.append(s)
A, L = pct(flick), pct(loud)
db.execute("delete from asset_scores where asset_id in (select asset_id from video_analysis)")
n = 0
for aid, ac, lo, s in zip(ids, A, L, clip):
    vals = [("Active", ac, "measured-flicker"), ("Loud", lo, "measured-brightness")]
    if ac is not None and lo is not None: vals.append(("Calm", round(100 - (ac + lo) / 2, 1), "measured-flicker+brightness"))
    if s is not None: vals += [(t, round(float(s[j]), 1), "clip-brightest-frames") for j, t in enumerate(T)]
    for t, v, src in vals:
        if v is not None: db.execute("insert into asset_scores values(?,?,?,?,?)", (aid, "feel", t, v, src)); n += 1
db.commit()
print(f"{n} scores for {len(ids)} clips; {sum(s is not None for s in clip)} rated on Vintage and Futuristic, {sum(s is None for s in clip)} too dark to rate. Now run feel_tags.py.")
