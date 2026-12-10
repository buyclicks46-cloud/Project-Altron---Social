"""Put a folder of music files into the library with a beat map for each (2026-12-03, from the study of reel Dgck4G3OVVi).

Usage: python import_music.py --backfill [--apply]   (beat map for every music asset already in the library that has none)
       python import_music.py <folder> --pack NAME [--source URL] [--titles titles.json] [--rights STATUS] [--apply]
       dry run unless --apply. Run with the sfx venv python (librosa, scipy):
       ~\\.claude-video-skills-data\\soundeffects-venv\\Scripts\\python.exe

For every audio file in <folder> (not in subfolders): copies it to shared\\music\\built-in\\<clean-name>_<asset_id>.<ext> with a size check,
inserts the assets row (type audio, kind music, source built-in, all four reel modes, usable by every brand), and writes its beat map
(bpm, steady, beat times, bar starts) to table music_beats. titles.json = {"<file stem>": "Original title"} (optional, becomes the name).
The database is backed up first. Mood, vocals and best start come from analyze_music.py afterwards (it reads the new rows).
Files already in the library (same size and beat-map song) are skipped. The originals in <folder> are never touched.
Table music_beats: asset_id, bpm, period_s, offset_s, downbeat_phase, steady, residual_p90_ms, dur_s, beats_json. beat_map.py fit --asset <id> reads it.
"""
import argparse, hashlib, json, re, shutil, sqlite3, sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "brand-edit" / "engine"))   # sibling skill folder, same place in the D: tree and in the flat C: tree
from assetlib import LIB                                              # noqa: E402
import beat_map                                                       # noqa: E402

MODES = ["brand-video-render", "brand-video-footage", "talking-head-render", "talking-head-footage"]
AUDIO = {".wav", ".mp3", ".m4a", ".flac", ".ogg"}


def ensure_table(db):
    db.execute("""create table if not exists music_beats(asset_id text primary key, bpm real, period_s real, offset_s real, downbeat_phase int,
        steady int, residual_p90_ms real, dur_s real, beats_json text, use_start_s real)""")
    if "use_start_s" not in [r[1] for r in db.execute("pragma table_info(music_beats)")]:
        db.execute("alter table music_beats add column use_start_s real")     # where the music starts in the reel it came from (reel_music.py)


def save_beats(db, aid, bm, use_start_s=None):
    db.execute("insert or replace into music_beats(asset_id,bpm,period_s,offset_s,downbeat_phase,steady,residual_p90_ms,dur_s,beats_json,use_start_s) values(?,?,?,?,?,?,?,?,?,?)",
               (aid, bm["bpm"], bm["period_s"], bm["offset_s"], bm["downbeat_phase"], int(bm["steady"]), bm["residual_p90_ms"], bm["dur_s"], json.dumps(bm["beats"]), use_start_s))


def backup(db_label):
    bk = LIB / "backups" / f"edit_assets_{datetime.now():%Y-%m-%d-%H%M%S}-before-{db_label}.db"
    shutil.copy2(LIB / "edit_assets.db", bk)
    return bk


def file_song(db, f, name, pack, source, rights, bm, brand="", use_start_s=None):
    """Copy one song into the library and write its rows. brand: only that brand may use it (shared/music/competitor/<brand>). Returns the asset id."""
    clean = re.sub(r"[^a-z0-9]+", "-", re.sub(r"^[0-9]+[_-]", "", f.stem.lower())).strip("-")[:60]
    size, src = f.stat().st_size, "competitor" if brand else "built-in"
    where = f"competitor/{brand}" if brand else "built-in"
    aid = hashlib.sha1(f"{where}/{clean}{f.suffix.lower()}|{size}".encode()).hexdigest()[:12]
    if db.execute("select 1 from assets where asset_id=?", (aid,)).fetchone():
        return aid
    dest = LIB.parent / "shared" / "music" / where
    dest.mkdir(parents=True, exist_ok=True)
    out = dest / f"{clean}_{aid}{f.suffix.lower()}"
    shutil.copy2(f, out)
    if out.stat().st_size != size:
        out.unlink(); sys.exit(f"copy check failed for {f}")
    db.execute("""insert into assets(asset_id,type,kind,pack,name,tags,duration_s,size_mb,path,source_hint,rights_status,tagged_by,status,modes,source,brand)
                  values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
               (aid, "audio", "music", pack, name, f"music {pack}", bm["dur_s"], round(size / 1e6, 2), str(out), source, rights, "import_music", "active", json.dumps(MODES), src, brand))
    save_beats(db, aid, bm, use_start_s)
    return aid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", nargs="?"); ap.add_argument("--pack"); ap.add_argument("--backfill", action="store_true"); ap.add_argument("--source", default="")
    ap.add_argument("--titles"); ap.add_argument("--rights", default="owner-upload"); ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    if a.backfill:
        ensure_table(db_ := sqlite3.connect(LIB / "edit_assets.db"))
        for aid, path in db_.execute("select asset_id, path from assets where kind='music' and status='active' and asset_id not in (select asset_id from music_beats)").fetchall():
            bm = beat_map.beat_map(path)
            print(f"{'ADD ' if a.apply else 'would add'} {Path(path).name}: {bm['bpm']} BPM, {'steady' if bm['steady'] else 'NOT steady'} ({bm['residual_p90_ms']} ms)")
            if a.apply:
                save_beats(db_, aid, bm)
        db_.commit()
        return
    if not (a.folder and a.pack):
        ap.error("give <folder> and --pack, or --backfill")
    titles = json.loads(Path(a.titles).read_text(encoding="utf-8")) if a.titles else {}
    files = sorted(f for f in Path(a.folder).iterdir() if f.is_file() and f.suffix.lower() in AUDIO)
    db = sqlite3.connect(LIB / "edit_assets.db")
    ensure_table(db)
    have = {r[0] for r in db.execute("select asset_id from assets")}
    if a.apply:
        print("backup", backup(f"import-music-{a.pack}"))
    n = 0
    for f in files:
        clean = re.sub(r"[^a-z0-9]+", "-", re.sub(r"^[0-9]+[_-]", "", f.stem.lower())).strip("-")[:60]
        size = f.stat().st_size
        aid = hashlib.sha1(f"built-in/{clean}{f.suffix.lower()}|{size}".encode()).hexdigest()[:12]
        if aid in have:
            print("skip (already in the library):", f.name); continue
        bm = beat_map.beat_map(f)
        print(f"{'ADD ' if a.apply else 'would add'} {f.name}: {bm['bpm']} BPM, {'steady' if bm['steady'] else 'NOT steady'} ({bm['residual_p90_ms']} ms), {bm['dur_s']} s")
        if not a.apply:
            continue
        file_song(db, f, titles.get(f.stem, f.stem), a.pack, a.source, a.rights, bm)
        n += 1
    db.commit()
    print(f"{'added' if a.apply else 'dry run, nothing written;'} {n if a.apply else len(files)} file(s). Next: analyze_music.py (mood, vocals, best start).")


if __name__ == "__main__":
    main()
