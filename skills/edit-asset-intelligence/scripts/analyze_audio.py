"""Analyse audio assets by CONTENT (not file name): sha1 content hash, what the first second sounds like (CLAP zero-shot type + mood),
loudness, brightness, attack, tail. Writes table audio_analysis in edit_assets.db and copies labels into assets.mood/tags. Local, zero Claude tokens.
Only the first 1.0 s is analysed because the SFX builder trims every sound to 1 s.
Run with the venv that has torch+transformers+librosa: python analyze_audio.py [--limit N] [--relabel] [--include-music]"""
import argparse, hashlib, json, sqlite3, sys, time
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); from assetlib import LIB
LAB = json.load(open(HERE.parent / "references" / "audio-labels.json", encoding="utf-8"))
ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int); ap.add_argument("--relabel", action="store_true"); ap.add_argument("--include-music", action="store_true")
a = ap.parse_args()
db = sqlite3.connect(LIB / "edit_assets.db")
db.execute("""create table if not exists audio_analysis(asset_id text primary key, content_hash text, dur_s real, peak_db real, rms_db real, centroid_hz real, attack_ms real,
  tail_ms real, top_type text, type_score real, type2 text, mood text, mood2 text, emb blob, near_dup_of text, core int default 0, analysed_at text)""")
import torch, librosa
from transformers import ClapModel, ClapProcessor
M = "laion/clap-htsat-unfused"; model = ClapModel.from_pretrained(M).eval(); proc = ClapProcessor.from_pretrained(M)
T = lambda o: o if torch.is_tensor(o) else o.pooler_output
scale = float(model.logit_scale_a.exp()) if hasattr(model, "logit_scale_a") else 100.0
def text_emb(d):
    with torch.no_grad(): e = T(model.get_text_features(**proc(text=list(d.values()), return_tensors="pt", padding=True)))
    return e / e.norm(dim=-1, keepdim=True)
TY, MO = text_emb(LAB["types"]), text_emb(LAB["moods"]); TK, MK = list(LAB["types"]), list(LAB["moods"])
def label(e):
    t = (scale * e @ TY.T).softmax(-1)[0]; m = (scale * e @ MO.T).softmax(-1)[0]; ti = t.argsort(descending=True); mi = m.argsort(descending=True)
    return TK[ti[0]], float(t[ti[0]]), TK[ti[1]], MK[mi[0]], MK[mi[1]]
if a.relabel:
    for aid, blob in db.execute("select asset_id, emb from audio_analysis where emb is not null").fetchall():
        e = torch.from_numpy(np.frombuffer(blob, dtype=np.float32).copy())[None]; l = label(e)
        db.execute("update audio_analysis set top_type=?, type_score=?, type2=?, mood=?, mood2=? where asset_id=?", (*l, aid))
    db.commit(); print("relabelled"); sys.exit()
q = "select asset_id, path, duration_s, kind from assets where status='active' and type='audio'" + ("" if a.include_music else " and kind != 'music'") + \
    " and asset_id not in (select asset_id from audio_analysis) order by asset_id" + (f" limit {a.limit}" if a.limit else "")
rows = db.execute(q).fetchall(); print(len(rows), "files to analyse", flush=True); t0 = time.time()
for i, (aid, path, dur, kind) in enumerate(rows):
    try:
        h = hashlib.sha1(Path(path).read_bytes()).hexdigest()
        y, sr = librosa.load(path, sr=48000, mono=True, duration=8.0)
        on = np.where(np.abs(y) > 10 ** (-45 / 20))[0]            # same onset rule as build_sfx_track.py
        y = y[max(0, int(on[0]) - 240):] if len(on) else y
        y1 = y[:48000]
        if len(y1) < 480: raise ValueError("too short")
        peak = float(20 * np.log10(np.abs(y1).max() + 1e-9)); rms = float(20 * np.log10(np.sqrt((y1 ** 2).mean()) + 1e-9))
        cen = float(librosa.feature.spectral_centroid(y=y1, sr=sr).mean()); env = np.abs(y1)
        att = float(np.argmax(env >= 0.9 * env.max()) / sr * 1000); loud = np.where(np.abs(y) > 0.01 * np.abs(y).max())[0]
        tail = float(loud[-1] / sr * 1000) if len(loud) else 0.0
        with torch.no_grad(): e = T(model.get_audio_features(**proc(audio=y1, sampling_rate=48000, return_tensors="pt")))
        e = e / e.norm(dim=-1, keepdim=True); l = label(e)
        db.execute("insert or replace into audio_analysis values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,datetime('now'))",
                   (aid, h, dur, peak, rms, cen, att, tail, *l, e[0].numpy().astype(np.float32).tobytes(), None, 0))
    except Exception as ex:
        print("SKIP", Path(path).name[:40], str(ex)[:60], flush=True)
    if (i + 1) % 100 == 0: db.commit(); print(f"{i+1}/{len(rows)}  {(time.time()-t0)/(i+1):.2f}s/file", flush=True)
db.commit(); print("ANALYSIS_DONE", len(rows), flush=True)
