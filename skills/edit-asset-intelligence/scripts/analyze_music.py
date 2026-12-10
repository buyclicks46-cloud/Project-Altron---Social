"""Analyse music (BGM) by CONTENT: tempo, energy, brightness, intro length, best 30 s window, CLAP mood + vocal/instrumental. Table music_analysis in edit_assets.db.
Local, zero Claude tokens. Usage: python analyze_music.py [--limit N] [--relabel]"""
import argparse, hashlib, json, sqlite3, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); from assetlib import LIB
LAB = json.load(open(HERE.parent / "references" / "music-labels.json", encoding="utf-8"))
# curated pack folder names are human labels: use them as the primary mood when a track sits in one (CLAP's label becomes mood2)
FOLDER_MOOD = {"energetic - hype": "energetic_hype", "sad - reflective": "sad_reflective", "mysterious - ambient": "suspense_tension", "emotional - cinematic": "emotional_cinematic",
               "chill - lo-fi - calm": "chill_lofi", "uplifting - motivational": "uplifting_motivational", "dark - intense": "dark_intense", "epic - heroes": "epic_heroic",
               "suspense - tension": "suspense_tension", "happy - playful - fun": "happy_playful"}
def folder_mood(path):
    low = path.lower().replace(chr(92), "/")
    return next((m for k, m in FOLDER_MOOD.items() if "/" + k + "/" in low), None)
T = lambda o: o if torch.is_tensor(o) else o.pooler_output
def temb(d):
    with torch.no_grad(): e = T(model.get_text_features(**proc(text=list(d.values()), return_tensors="pt", padding=True)))
    return e / e.norm(dim=-1, keepdim=True)
MK = list(LAB["moods"])
def label(e):
    m = (scale * e @ MO.T).softmax(-1)[0]; mi = m.argsort(descending=True); v = (scale * e @ VO.T).softmax(-1)[0]
    return MK[mi[0]], MK[mi[1]], float(m[mi[0]]), float(v[0])
def load_model():
    """The listening model (about 600 MB, read from HF_HOME). Once per process; importing this file loads nothing."""
    global torch, librosa, model, proc, scale, MO, VO
    if "model" in globals(): return
    import torch, librosa
    from transformers import ClapModel, ClapProcessor
    M = "laion/clap-htsat-unfused"; model = ClapModel.from_pretrained(M).eval(); proc = ClapProcessor.from_pretrained(M)
    scale = float(model.logit_scale_a.detach().exp()) if hasattr(model, "logit_scale_a") else 100.0
    MO, VO = temb(LAB["moods"]), temb(LAB["vocals"])
def analyse(src, folder=None):
    """src = a path or an open wav (BytesIO). None when shorter than 12 s."""
    y, sr = librosa.load(src, sr=22050, mono=True, duration=240); D = len(y) / sr
    if D < 12: return None
    hop = sr * 2; rms = np.array([np.sqrt((y[k:k + hop] ** 2).mean()) for k in range(0, len(y) - hop + 1, hop)]) + 1e-9
    energy = float(20 * np.log10(np.median(rms))); intro = float(np.argmax(rms >= 0.5 * np.median(rms)) * 2)
    w = max(1, min(15, len(rms))); sm = np.convolve(rms, np.ones(w) / w, mode="valid"); lo, hi = int(len(sm) * 0.05), max(int(len(sm) * 0.95), 1)
    best = float(int(np.argmax(sm[lo:hi]) + lo) * 2) if hi > lo else 0.0           # start of the loudest ~30 s window
    seg = y[int(best * sr): int(best * sr) + 60 * sr] if D > 60 else y
    tempo = float(np.atleast_1d(librosa.beat.beat_track(y=seg, sr=sr)[0])[0]); cen = float(librosa.feature.spectral_centroid(y=seg, sr=sr).mean())
    embs = []
    for f in (0.25, 0.5, 0.75):
        s0 = int(max(0, D * f - 5) * sr); c = librosa.resample(y[s0: s0 + 10 * sr], orig_sr=sr, target_sr=48000)
        with torch.no_grad(): e = T(model.get_audio_features(**proc(audio=c, sampling_rate=48000, return_tensors="pt")))
        embs.append(e / e.norm(dim=-1, keepdim=True))
    e = torch.stack(embs).mean(0); e = e / e.norm(dim=-1, keepdim=True); l = label(e); fm = folder
    if fm: l = (fm, l[0], 0.85, l[3])
    return dict(dur_s=D, tempo=tempo, energy_db=energy, centroid_hz=cen, intro_s=intro, best_start_s=best, label=l, emb=e[0].numpy().astype(np.float32).tobytes(), usable=int(D >= 20 and energy > -45), src="folder" if fm else "clap")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int); ap.add_argument("--relabel", action="store_true"); ap.add_argument("--apply-folder-priors", action="store_true"); a = ap.parse_args()
    db = sqlite3.connect(LIB / "edit_assets.db")
    db.execute("""create table if not exists music_analysis(asset_id text primary key, content_hash text, dur_s real, tempo real, energy_db real, centroid_hz real, intro_s real, best_start_s real,
      mood text, mood2 text, mood_score real, vocals real, emb blob, usable int, core int default 0)""")
    try: db.execute("alter table music_analysis add column mood_src text")
    except Exception: pass
    if a.apply_folder_priors:
        n = 0
        for aid, path, mood in db.execute("select x.asset_id, a.path, x.mood from music_analysis x join assets a using(asset_id)").fetchall():
            fm = folder_mood(path)
            if fm: db.execute("update music_analysis set mood2=case when mood_src='folder' then mood2 else mood end, mood=?, mood_score=0.85, mood_src='folder' where asset_id=?", (fm, aid)); n += 1
        db.commit(); print("folder priors applied to", n, "tracks"); sys.exit()
    load_model()
    if a.relabel:
        for aid, blob in db.execute("select asset_id, emb from music_analysis where emb is not null").fetchall():
            e = torch.from_numpy(np.frombuffer(blob, dtype=np.float32).copy())[None]; l = label(e)
            db.execute("update music_analysis set mood=?, mood2=?, mood_score=?, vocals=? where asset_id=?", (*l, aid))
        db.commit(); print("relabelled"); sys.exit()
    q = "select asset_id, path, duration_s from assets where status='active' and type='audio' and kind='music' and asset_id not in (select asset_id from music_analysis)" + (f" limit {a.limit}" if a.limit else "")
    rows = db.execute(q).fetchall(); print(len(rows), "tracks to analyse", flush=True)
    for i, (aid, path, dur) in enumerate(rows):
        try:
            h = hashlib.sha1(Path(path).read_bytes()).hexdigest()
            r = analyse(path, folder_mood(path))
            if r is None: continue
            # named columns: the table gained mood_src later, so a bare values(...) list no longer fits (found 2026-11-20)
            db.execute("insert or replace into music_analysis(asset_id, content_hash, dur_s, tempo, energy_db, centroid_hz, intro_s, best_start_s, mood, mood2, mood_score, vocals, emb, usable, core, mood_src)"
                       " values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,?)", (aid, h, r["dur_s"], r["tempo"], r["energy_db"], r["centroid_hz"], r["intro_s"], r["best_start_s"], *r["label"], r["emb"], r["usable"], r["src"]))
        except Exception as ex: print("SKIP", Path(path).name[:40], str(ex)[:60], flush=True)
        if (i + 1) % 20 == 0: db.commit(); print(f"{i+1}/{len(rows)}", flush=True)
    db.commit(); print("MUSIC_ANALYSIS_DONE", len(rows), flush=True)


if __name__ == "__main__":
    main()
