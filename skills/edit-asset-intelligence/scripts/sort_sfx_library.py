"""Combine, sort and rename the sound-effect library so a person can browse it, without breaking the pipeline.
The pipeline finds every sound through edit_assets.db (assets.path), so sound files are only ever moved by this script, which updates the
database in the same step. Every --apply backs the database up first and writes an undo list (_system/logs/sfx_moves_<time>_<step>.csv).
Steps (each is a dry run unless --apply):
  import  copy the intake batch's sound files that are not in the library yet (same bytes = already in; piano notes skipped) into
          shared/sfx/built-in/_incoming with new assets rows, then run analyze_audio.py so they get type, mood, loudness and embedding
  sort    move every sound to shared/sfx/built-in/<type>/<clean-name>_<asset_id>.<ext> (wyzowl sounds by the author's category, others by the
          analysed type, unsure ones to _check-by-ear), update assets.path and audio_earshot, add type/mood words to new rows, mark near copies
  all     import, then sort
  remove  move the intake batch's sound folders (only when every file is in the library) and the piano notes / too-quiet sounds to
          EditAssetLibrary/_quarantine/<date>; their rows get status='removed'. Ask the owner before running it.
  check   every active sound row points to a file that exists, no two rows share a file, every sound file under shared/sfx/built-in has a row
  undo    put files back from an undo list and restore the database backup it names
Run with the sfx Python (has numpy, torch, librosa):  python sort_sfx_library.py all --apply   |   python sort_sfx_library.py undo <list.csv> --apply"""
import argparse, csv, datetime, hashlib, os, re, shutil, sqlite3, subprocess, sys, json
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import assetlib
from index_assets import tokens, kind_of, probe

CFG = assetlib.CFG
ROOT = Path(CFG["intake_root"])                                       # 00-inbox: downloads not in the library yet
LIBROOT = assetlib.LIB.parent                                          # EditAssetLibrary
SFX = assetlib.LIB.parent / "shared" / "sfx" / "built-in"   # mode layout 2026-11-23 (relayout_by_mode.py)
BATCH = ROOT / CFG["intake_batch"] / "1 Usable on this PC" / "Now"      # layer folders 11 SFX and 12 Ambience hold the sound packs
INTAKE = [d for d in BATCH.iterdir() if d.is_dir() and d.name.split()[0] in ("11", "12")] if BATCH.exists() else []
AUDIO = {".wav", ".mp3", ".aac", ".flac", ".m4a", ".ogg"}
RULES = json.loads((HERE.parent / "references" / "brand-edit-rules.json").read_text(encoding="utf-8"))
MIN_CONF = RULES["min_confidence"]
WYZ = RULES["author_category_types"]                                   # wyzowl's own category -> the library's type words (folder choice)
ROLE_WORDS = {"cut": ["whoosh"], "hit": ["impact"], "accent": ["ding", "chime"], "ui": ["click", "ui"], "build": ["riser"], "shutter": ["camera", "shutter"]}
QUIET_DB = -30                                                         # same 'silent first second' line as curate_audio.py and the picker
NEAR_COPY = 0.97                                                       # same near-duplicate line as curate_audio.py
STAMP = datetime.datetime.now().strftime("%Y-%m-%d-%H%M%S")   # seconds: two runs in one minute must not overwrite each other's undo list or backup


def sha1(data): return hashlib.sha1(data).hexdigest()
def file_sha1(p): return sha1(Path(p).read_bytes())


def connect():
    db = sqlite3.connect(assetlib.DB_PATH); db.row_factory = sqlite3.Row; return db


def backup(tag):
    b = assetlib.LIB / "backups" / f"edit_assets.backup-{STAMP}-before-sfx-{tag}.db"; b.parent.mkdir(exist_ok=True)
    src, dst = sqlite3.connect(assetlib.DB_PATH), sqlite3.connect(b)
    src.backup(dst); dst.close(); src.close(); print("database backup:", b); return b


class UndoList:
    """Written row by row, so a crash halfway still leaves an exact list of what moved."""
    def __init__(self, step, db_backup):
        self.path = assetlib.LIB / "logs" / f"sfx_moves_{STAMP}_{step}.csv"; self.path.parent.mkdir(exist_ok=True)
        self.f = open(self.path, "w", newline="", encoding="utf-8"); self.w = csv.writer(self.f)
        self.w.writerow(["action", "asset_id", "old", "new"]); self.w.writerow(["db_backup", "", "", str(db_backup)]); self.rows = []
    def add(self, action, aid, old, new):
        self.w.writerow([action, aid, old, new]); self.f.flush(); self.rows.append((action, aid, old, new))
    def close(self): self.f.close(); print("undo list:", self.path)


def put_back(rows):
    for action, _, old, new in reversed(rows):
        if action == "import": Path(new).unlink(missing_ok=True)
        elif action == "move" and Path(new).exists(): Path(old).parent.mkdir(parents=True, exist_ok=True); os.replace(new, old)


def sounds(db, where=""):
    return db.execute(f"""select a.asset_id, a.name, a.pack, a.path, a.tagged_by, a.orig_path, a.source, a.brand, x.top_type, x.type_score, x.peak_db, x.mood, x.mood2, x.emb,
        x.near_dup_of, m.category from assets a left join audio_analysis x using(asset_id) left join sfx_kit_meta m on m.asset_id=a.asset_id
        where a.type='audio' and a.kind!='music' and a.status='active' {where}""").fetchall()


def is_piano(name): return "piano" in name.lower()


# ---------- import
def do_import(apply, src=None, pack=None, rights="unverified", brand=None):
    """src: a folder of new sounds (e.g. /video-style's harvest, 2026-11-20) instead of the intake batch; its harvest.json,
    when present, gives each file's source (the reel link) for source_hint."""
    intake, batch = ([src], src.parent) if src else (INTAKE, BATCH)
    meta = {}
    if src and (src / "harvest.json").exists():
        meta = {c["file"]: c for c in json.loads((src / "harvest.json").read_text(encoding="utf-8"))["clips"]}
    db = connect()
    have = {r[0] for r in db.execute("select x.content_hash from audio_analysis x join assets a using(asset_id) where a.status='active'")}
    todo, skipped = [], {"already in library (same bytes)": 0, "piano note (not a sound effect)": 0, "same file twice in the batch": 0}
    for d in intake:
        for f in sorted(d.rglob("*")):
            if f.suffix.lower() not in AUDIO or not f.is_file(): continue
            h = file_sha1(f)
            if h in have: skipped["already in library (same bytes)" if h not in {t[1] for t in todo} else "same file twice in the batch"] += 1; continue
            if is_piano(f.stem): skipped["piano note (not a sound effect)"] += 1; continue
            have.add(h); todo.append((f, h))
    print(f"import: {len(todo)} new sound files;", skipped)
    if not apply:
        for f, _ in todo[:8]: print("  ", f.relative_to(batch))
        return
    if not todo: return
    undo = UndoList("import", backup("import")); inc = SFX / "_incoming"; inc.mkdir(parents=True, exist_ok=True); ids = []
    try:
        for f, h in todo:
            rel = f.relative_to(batch); sz = f.stat().st_size
            aid = sha1(f"{rel}|{sz}".encode())[:12]                      # same id rule as index_assets.py
            if db.execute("select 1 from assets where asset_id=?", (aid,)).fetchone(): raise SystemExit(f"id clash {aid} for {rel}")
            safe = re.sub(r"[^\w\-. ]", "_", f.stem)[:60].strip()
            dst = inc / f"{aid}_{safe}{f.suffix.lower()}"
            shutil.copy2(f, dst); undo.add("import", aid, str(f), str(dst))
            if file_sha1(dst) != h: raise SystemExit(f"copy check failed for {rel}")
            tok = tokens(rel.parts[:-1] + (f.stem,)); dur = probe(f)[0]
            role = meta.get(f.name, {}).get("role")
            if role:   # a harvested clip: its kind comes from the role it was heard as, never from the reel code in its name ('DdoGDSdBgMQ' read as bgm)
                tok = tokens(rel.parts[:-1]) + ROLE_WORDS.get(role, ["sfx"]) + ["reference", "reel"]
            db.execute("""insert into assets(asset_id,type,kind,pack,name,tags,duration_s,size_mb,path,source_hint,rights_status,tagged_by,status,orig_path)
                values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (aid, "audio", kind_of(tok, "audio"), pack or (rel.parts[1] if len(rel.parts) > 2 else rel.parts[0]), f.stem,
                " ".join(dict.fromkeys(tok)), round(dur, 2), round(sz / 1e6, 2), str(dst),
                meta.get(f.name, {}).get("source") or ("Epidemic Sound" if "epidemic" in f.stem.lower() else ""),
                rights, "path", "active", str(f)))
            ids.append(aid)
        assetlib.tag_rows(db, ids)                                             # modes from the layer rules
        if brand:   # a competitor harvest for one brand: only that brand sees it; sort puts it in shared/sfx/competitor/<brand>/<type>/
            db.execute(f"update assets set source='competitor', brand=? where asset_id in ({','.join('?' * len(ids))})", [brand.lower(), *ids])
        db.commit()
    except BaseException:
        db.rollback(); put_back(undo.rows); undo.close(); print("import stopped: copies removed, database unchanged"); raise
    undo.close(); db.close()
    print("analysing the new sounds (type, mood, loudness, embedding)...", flush=True)
    subprocess.run([sys.executable, str(HERE / "analyze_audio.py")], env={**os.environ, "HF_HOME": CFG["vision_hf_home"]}, check=True)


# ---------- sort
def folder_for(r):
    if r["category"]: return WYZ.get(r["category"], "foley")
    if r["top_type"] and r["type_score"] >= MIN_CONF: return r["top_type"]
    return "_check-by-ear"


def clean(name, folder):
    s = re.sub(r"(?i)^es_|^(designed|communications)[,_ ]+|\s*-\s*epidemic so.*$|\s*-\s*sfx producer$", "", name.strip())
    s = re.sub(r"(?i)^(es_)?(designed|communications)[,_ ]+", "", s)       # Epidemic names start 'ES_Designed, ...'
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48].strip("-")
    return s if len(re.findall("[a-z]", s)) >= 3 else f"{folder}-{s}".strip("-")   # '03' says nothing; 'glitch-03' does


def do_sort(apply):
    import numpy as np
    db = connect(); rows = sounds(db)
    unanalysed = [r["name"] for r in rows if r["emb"] is None]           # analyze_audio.py skipped them (too short / unreadable): they go to _check-by-ear
    if unanalysed: print(f"  {len(unanalysed)} sounds have no analysis: {unanalysed[:5]}")
    plan = []
    for r in rows:
        old = Path(r["path"]); folder = folder_for(r)
        base = SFX.parent / "competitor" / r["brand"] if r["source"] == "competitor" and r["brand"] else SFX
        new = base / folder / f"{clean(r['name'], folder)}_{r['asset_id']}{old.suffix.lower()}"
        if old.resolve() != new.resolve(): plan.append((r["asset_id"], old, new))
    news = [n for _, _, n in plan]
    if len(set(news)) != len(news): raise SystemExit("two sounds would get the same file name")
    # near copies: a later sound almost identical to one already kept (embedding cosine > 0.97)
    ar = [r for r in rows if r["emb"] is not None]
    E = np.stack([np.frombuffer(r["emb"], dtype=np.float32) for r in ar]); E = E / np.linalg.norm(E, axis=1, keepdims=True); S = E @ E.T
    order = sorted(range(len(ar)), key=lambda i: (ar[i]["tagged_by"] == "path", ar[i]["asset_id"]))   # sounds already in the library win
    near, kept = [], []
    for i in order:
        j = next((k for k in kept if S[i, k] > NEAR_COPY), None)
        if j is None: kept.append(i)
        elif not ar[i]["near_dup_of"]: near.append((ar[i]["asset_id"], ar[j]["asset_id"], ar[i]["name"], ar[j]["name"]))
    src_docs = SFX / "wyzowl-sfx-kit" / "_source"
    count = {}
    for _, _, n in plan: count[n.parent.name] = count.get(n.parent.name, 0) + 1
    print(f"sort: {len(plan)} of {len(rows)} sounds move; near copies found: {len(near)}")
    print("  files per folder (moving):", dict(sorted(count.items(), key=lambda kv: -kv[1])))
    if not apply:
        for aid, o, n in plan[:8]: print(f"   {o.name}  ->  {n.relative_to(SFX.parent)}")
        for a, b, na, nb in near[:8]: print(f"   near copy: {na}  ~  {nb}")
        return
    undo = UndoList("sort", backup("sort")); done = []
    try:
        # earshot rows that only know the intake path learn their asset id from the imported row's orig_path
        db.execute("""update audio_earshot set asset_id=(select a.asset_id from assets a where a.orig_path=audio_earshot.path)
            where (asset_id is null or asset_id='') and exists(select 1 from assets a where a.orig_path=audio_earshot.path)""")
        for aid, old, new in plan:
            db.execute("update assets set path=? where asset_id=?", (str(new), aid))
        moved = {a: n for a, _, n in plan}
        for r in rows:                                                       # earshot rows follow the library file, not the intake copy
            p = Path(moved.get(r["asset_id"], r["path"]))
            # one row per sound: a sound found twice in the intake batch has two identical earshot rows, path is unique
            db.execute("update audio_earshot set path=?, rel_path=? where rowid=(select min(rowid) from audio_earshot where asset_id=?)",
                       (str(p), str(p.relative_to(SFX if p.is_relative_to(SFX) else SFX.parent)), r["asset_id"]))
        db.execute("""update assets set tags=trim(tags||' '||(select top_type||' '||mood||' '||mood2 from audio_analysis x where x.asset_id=assets.asset_id)),
            mood=(select mood||' '||mood2 from audio_analysis x where x.asset_id=assets.asset_id), tagged_by='content'
            where tagged_by='path' and type='audio' and kind!='music' and asset_id in (select asset_id from audio_analysis)""")
        db.executemany("update audio_analysis set near_dup_of=? where asset_id=?", [(b, a) for a, b, _, _ in near])
        assetlib.tag_rows(db, [a for a, _, _ in plan])                          # modes/source/brand follow the new folder
        for aid, old, new in plan:
            new.parent.mkdir(parents=True, exist_ok=True)
            if new.exists(): raise SystemExit(f"target already exists: {new}")
            os.replace(old, new); done.append(("move", aid, str(old), str(new))); undo.add("move", aid, str(old), str(new))
        if src_docs.exists():
            dst = SFX / "_pack-docs" / "wyzowl-sfx-kit"; dst.parent.mkdir(parents=True, exist_ok=True)
            os.replace(src_docs, dst); done.append(("move", "", str(src_docs), str(dst))); undo.add("move", "", str(src_docs), str(dst))
        db.commit()
    except BaseException:
        db.rollback(); put_back(done); undo.close(); print("sort stopped: files put back, database unchanged"); raise
    undo.close()
    for d in sorted(SFX.rglob("*"), key=lambda p: -len(p.parts)):           # drop the folders the moves emptied
        if d.is_dir() and not any(d.iterdir()): d.rmdir()
    with open(assetlib.LIB / "logs" / f"sfx_near_copies_{STAMP}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["near_copy_id", "kept_id", "near_copy_name", "kept_name"]); w.writerows(near)
    print("near-copy list:", assetlib.LIB / "logs" / f"sfx_near_copies_{STAMP}.csv")


# ---------- remove (owner-approved only)
def do_remove(apply):
    db = connect(); have = {r[0] for r in db.execute("select x.content_hash from audio_analysis x join assets a using(asset_id) where a.status='active'")}
    q = LIBROOT / "_quarantine" / STAMP[:10]
    missing, other = [], []
    for d in INTAKE:
        for f in d.rglob("*"):
            if not f.is_file(): continue
            if f.suffix.lower() not in AUDIO: other.append(f)
            elif not is_piano(f.stem) and file_sha1(f) not in have: missing.append(f)
    if missing: raise SystemExit(f"{len(missing)} intake sounds are not in the library yet, run import first: {[m.name for m in missing[:5]]}")
    builds = re.compile(r"(?i)riser|swell|reverse")                         # these start quiet on purpose: a quiet first second is not a fault
    drop = [r for r in sounds(db) if is_piano(r["name"]) or (r["peak_db"] is not None and r["peak_db"] <= QUIET_DB
                                                             and not builds.search(f"{r['name']} {r['top_type']}"))]
    print(f"remove: intake sound folders {[d.name for d in INTAKE]} (every sound in them is in the library; {len(other)} non-sound files go with them)")
    print(f"  {len(drop)} library sounds that are not sound effects or too quiet:")
    for r in drop: print(f"   {r['name'][:60]}  (peak {r['peak_db']:.0f} dB)")
    if not apply: return
    undo = UndoList("remove", backup("remove")); done = []
    try:
        for r in drop: db.execute("update assets set status='removed' where asset_id=?", (r["asset_id"],))
        for r in drop:
            new = q / "library-sfx" / Path(r["path"]).name; new.parent.mkdir(parents=True, exist_ok=True)
            os.replace(r["path"], new); done.append(("move", r["asset_id"], r["path"], str(new))); undo.add(*done[-1])
        for d in INTAKE:
            new = q / d.relative_to(ROOT); new.parent.mkdir(parents=True, exist_ok=True)
            os.replace(d, new); done.append(("move", "", str(d), str(new))); undo.add(*done[-1])
        db.commit()
    except BaseException:
        db.rollback(); put_back(done); undo.close(); print("remove stopped: files put back, database unchanged"); raise
    undo.close(); print("moved to", q, "(delete that folder yourself once you are happy)")


# ---------- check / undo
def do_check():
    db = connect(); rows = sounds(db); paths = [os.path.normcase(r["path"]) for r in rows]
    gone = [r["path"] for r in rows if not os.path.isfile(r["path"])]
    files = {os.path.normcase(str(p)) for p in SFX.parent.rglob("*") if p.suffix.lower() in AUDIO}   # built-in and competitor/<brand>
    orphans = files - set(paths); dupes = len(paths) - len(set(paths))
    print(f"check: {len(rows)} active sounds | missing files {len(gone)} | rows sharing a file {dupes} | files with no row {len(orphans)}")
    for p in (gone + sorted(orphans))[:10]: print("  ", p)
    return not (gone or orphans or dupes)


def do_undo(listfile, apply):
    rows = list(csv.reader(open(listfile, encoding="utf-8")))[1:]
    bk = next(r[3] for r in rows if r[0] == "db_backup"); acts = [tuple(r) for r in rows if r[0] != "db_backup"]
    print(f"undo: {len(acts)} file actions, then restore {bk}")
    if not apply: return
    put_back(acts)
    src, dst = sqlite3.connect(bk), sqlite3.connect(assetlib.DB_PATH); src.backup(dst); dst.close(); src.close()
    print("undone")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("step", choices=["import", "sort", "all", "remove", "check", "undo"]); ap.add_argument("undo_list", nargs="?")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--from", dest="src", help="import: a folder of new sounds instead of the intake batch (e.g. /video-style harvest_sfx.py output)")
    ap.add_argument("--pack", help="import --from: pack name for the new rows (e.g. reel-harvest)")
    ap.add_argument("--rights", default="unverified", help="import --from: rights_status for the new rows")
    ap.add_argument("--brand", help="import --from: the brand slug a competitor harvest belongs to (source=competitor; sorted into shared/sfx/competitor/<brand>/)")
    a = ap.parse_args()
    if a.step in ("import", "all"): do_import(a.apply, Path(a.src) if a.src else None, a.pack, a.rights, a.brand)
    if a.step in ("sort", "all"): do_sort(a.apply)
    if a.step == "remove": do_remove(a.apply)
    if a.step == "undo": do_undo(a.undo_list, a.apply)
    if a.step == "check" or a.apply: sys.exit(0 if do_check() else 1)
