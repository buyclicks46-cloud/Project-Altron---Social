"""Task 1a: semantic labels + text search for sounds and music, from the CLAP vectors already stored (audio_analysis.emb, music_analysis.emb). No audio is decoded.
Run with the vision venv:  python semantic_audio.py build | search "warm film burn" [--kind music|sfx] [--limit 8] | sheet [N] [--seed S]
build : writes table audio_semantic (idempotent, existing columns untouched). Mood and texture scores are CENTRED per label across the library (z-score), so a label that
        fits everything ("premium", "playful") no longer wins by default. assets.mood is NOT changed; adopt the new labels only after the hand check.
search: ranks sounds + tracks by cosine between your words and the audio vector.
sheet : N random assets with their labels and path, for the by-ear check; also saved as 06-docs/to-check/hand_check_audio.csv."""
import argparse, csv, json, os, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); import assetlib as AL
os.environ.setdefault("HF_HOME", AL.HF_HOME)
import numpy as np, torch
from transformers import ClapModel, ClapProcessor

REF = Path(__file__).resolve().parent.parent / "references"
ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["build", "search", "sheet"]); ap.add_argument("arg", nargs="?")
ap.add_argument("--kind", choices=["music", "sfx"]); ap.add_argument("--limit", type=int, default=8); ap.add_argument("--seed", type=int, default=1); A = ap.parse_args()
db = sqlite3.connect(AL.DB_PATH)
M = "laion/clap-htsat-unfused"; model = ClapModel.from_pretrained(M).eval(); proc = ClapProcessor.from_pretrained(M)
def text_emb(texts):
    with torch.no_grad(): o = model.get_text_features(**proc(text=list(texts), return_tensors="pt", padding=True))
    o = o if torch.is_tensor(o) else o.pooler_output; return (o / o.norm(dim=-1, keepdim=True)).numpy()
def load(table):
    r = db.execute(f"select asset_id, emb from {table} where emb is not null").fetchall()
    return [a for a, _ in r], np.stack([np.frombuffer(b, dtype=np.float32) for _, b in r])
def z(L): return (L - L.mean(0)) / (L.std(0) + 1e-9)
def top2(Z, keys): idx = np.argsort(-Z, axis=1)[:, :2]; return [(keys[i[0]], float(Z[n, i[0]]), keys[i[1]]) for n, i in enumerate(idx)]

if A.cmd == "build":
    db.execute("""create table if not exists audio_semantic(asset_id text primary key, src text, mood1 text, mood1_z real, mood2 text, tex1 text, tex1_z real, tex2 text, built_at text)""")
    LA = json.loads((REF / "audio-labels.json").read_text(encoding="utf-8"))["moods"]; LM = json.loads((REF / "music-labels.json").read_text(encoding="utf-8"))["moods"]
    TX = json.loads((REF / "audio-textures.json").read_text(encoding="utf-8"))["textures"]; tk = list(TX); n = 0
    for src, table, moods in (("sfx", "audio_analysis", LA), ("music", "music_analysis", LM)):
        ids, E = load(table); mk = list(moods)
        m = top2(z(E @ text_emb(moods.values()).T), mk)
        t = top2(z(E @ text_emb(TX.values()).T), tk) if src == "sfx" else [(None, None, None)] * len(ids)
        for aid, (m1, mz, m2), (t1, tz, t2) in zip(ids, m, t):
            db.execute("insert or replace into audio_semantic values(?,?,?,?,?,?,?,?,datetime('now'))", (aid, src, m1, mz, m2, t1, tz, t2)); n += 1
    db.commit(); print("audio_semantic rows:", n)
    for src in ("sfx", "music"):
        print(src, "mood1 distribution:", db.execute("select mood1,count(*) from audio_semantic where src=? group by 1 order by 2 desc", (src,)).fetchall())
    print("sfx tex1 distribution:", db.execute("select tex1,count(*) from audio_semantic where src='sfx' group by 1 order by 2 desc").fetchall())
elif A.cmd == "search":
    if not A.arg: sys.exit("give search words")
    q = text_emb([A.arg])[0]; rows = []
    for src, table in (("sfx", "audio_analysis"), ("music", "music_analysis")):
        if A.kind and A.kind != src: continue
        ids, E = load(table)
        for aid, s in zip(ids, E @ q): rows.append((float(s), aid, src))
    rows.sort(reverse=True); print(f'"{A.arg}"  (cosine; typical CLAP range 0.1-0.4)')
    for s, aid, src in rows[:A.limit]:
        r = db.execute("select a.name,a.kind,s.mood1,s.tex1 from assets a left join audio_semantic s using(asset_id) where a.asset_id=?", (aid,)).fetchone()
        print(f"{s:.3f}  {src:5} {r[1]:<13} {r[0][:52]:<52} mood={r[2]} texture={r[3]}  [{aid}]")
else:
    n = int(A.arg or 20); rng = np.random.default_rng(A.seed)
    rows = db.execute("select a.asset_id,a.name,a.kind,a.mood,s.mood1,s.mood2,s.tex1,s.tex2,a.path from assets a join audio_semantic s using(asset_id)").fetchall()
    pick = [rows[i] for i in rng.choice(len(rows), min(n, len(rows)), replace=False)]
    out = AL.LIB.parent / "06-docs" / "to-check" / "hand_check_audio.csv"; out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["asset_id", "name", "kind", "old_mood", "new_mood1", "new_mood2", "texture1", "texture2", "path", "agree_Y/N"]); [w.writerow([*r, ""]) for r in pick]
    for r in pick: print(f"{r[0]}  {r[2]:<13} {r[1][:46]:<46} old={r[3]!s:<20} new={r[4]}/{r[5]}  tex={r[6]}/{r[7]}")
    print("saved", out)
