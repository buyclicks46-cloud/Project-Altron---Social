"""One-time move of EditAssetLibrary to the numbered layout the owner approved on 2026-11-19 (same idea as the six-folder client workspace):
  00-inbox\        downloads and packs not in the library yet (the 'Edit presets 2026-11-05 (sorted v2)' batch moves in here)
  01-sfx\<type>\   sound effects (already sorted by type, folder just moves from assets\sfx)
  02-music\<mood>\, 03-transitions\<style>\, 04-overlays\<style>\, 05-luts\<look>\   <clean-name>_<asset_id>.<ext>
  06-docs\         master docx, asset list; to-check\ = hand-check CSVs for the owner
  _system\         edit_assets.db (was _library); backups\ = database backups; logs\ = undo and near-copy lists
Every asset file moves together with its assets.path (and audio_earshot.path). Database backup first, undo list written row by row,
edit_config.json saved as edit_config.before-relayout.json. Dry run unless --apply.
Usage: python relayout_library.py [--apply]   |   python relayout_library.py --undo <undo.csv> [--apply]"""
import argparse, csv, datetime, json, os, re, shutil, sqlite3, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import assetlib
from sort_sfx_library import clean

ROOT = assetlib.LIB.parent                                    # EditAssetLibrary (LIB is _library before, _system after)
OLD_LIB, NEW_LIB = ROOT / "_library", ROOT / "_system"
OLD_SFX, NEW_SFX = ROOT / "assets" / "sfx", ROOT / "01-sfx"
LAYER = {"music": "02-music", "transition": "03-transitions", "overlay": "04-overlays", "lut": "05-luts"}
CFG_FILE = HERE.parent / "edit_config.json"
STAMP = datetime.datetime.now().strftime("%Y-%m-%d-%H%M")


def new_path(r):
    old = Path(r["path"])
    if r["type"] == "audio" and r["kind"] != "music":
        return NEW_SFX / old.relative_to(OLD_SFX)
    if r["type"] == "audio":
        layer, sub = LAYER["music"], r["mood"]
    elif r["type"] == "video":
        layer, sub = LAYER[r["role"]], r["style"]
    else:
        layer, sub = LAYER["lut"], r["look"]
    sub = re.sub(r"[^\w\-]+", "_", sub or "_unsorted")
    return ROOT / layer / sub / f"{clean(r['name'], sub)}_{r['asset_id']}{old.suffix.lower()}"


def plan():
    db = sqlite3.connect(OLD_LIB / "edit_assets.db"); db.row_factory = sqlite3.Row
    rows = db.execute("""select a.asset_id, a.type, a.kind, a.name, a.path, m.mood, v.role, v.style, l.look from assets a
        left join music_analysis m using(asset_id) left join video_analysis v using(asset_id) left join lut_analysis l using(asset_id)
        where a.status='active'""").fetchall()
    files = [(r["asset_id"], Path(r["path"]), new_path(r)) for r in rows]
    missing = [str(o) for _, o, _ in files if not o.is_file()]
    if missing: raise SystemExit(f"{len(missing)} asset files are missing, fix first: {missing[:3]}")
    if len({n for _, _, n in files}) != len(files): raise SystemExit("two assets would get the same new file name")
    folders = [(OLD_SFX / "_pack-docs", NEW_SFX / "_pack-docs")]
    folders += [(d, ROOT / "00-inbox" / d.name) for d in ROOT.glob("Edit presets*") if d.is_dir()]
    folders += [(ROOT / "edit-asset-sfx-intelligence.docx", ROOT / "06-docs" / "edit-asset-sfx-intelligence.docx"),
                (OLD_LIB / "asset_list_by_group.md", ROOT / "06-docs" / "asset_list_by_group.md")]
    folders += [(p, ROOT / "06-docs" / "to-check" / p.name) for p in OLD_LIB.glob("hand_check_*.csv")]
    inside = [(p, NEW_LIB / "backups" / p.name) for p in OLD_LIB.glob("edit_assets.backup-*.db")]
    inside += [(p, NEW_LIB / "logs" / p.name) for p in list(OLD_LIB.glob("sfx_moves_*.csv")) + list(OLD_LIB.glob("sfx_near_copies_*.csv"))]
    return db, files, [(o, n) for o, n in folders if o.exists()], inside


def move(old, new, undo):
    new.parent.mkdir(parents=True, exist_ok=True)
    if new.exists(): raise SystemExit(f"target already exists: {new}")
    os.replace(old, new); undo.writerow(["move", old, new])


def run(apply):
    db, files, folders, inside = plan()
    count = {}
    for _, _, n in files: count[n.relative_to(ROOT).parts[0]] = count.get(n.relative_to(ROOT).parts[0], 0) + 1
    print(f"assets: {len(files)} files ->", dict(sorted(count.items())))
    for o, n in folders: print(f"  {o.relative_to(ROOT)}  ->  {n.relative_to(ROOT)}")
    print(f"  _library -> _system ({len(inside)} backups/logs into backups\\ and logs\\)")
    if not apply:
        for _, o, n in files[::90]: print(f"   {o.relative_to(ROOT)}  ->  {n.relative_to(ROOT)}")
        return
    bk = OLD_LIB / f"edit_assets.backup-{STAMP}-before-relayout.db"
    src = sqlite3.connect(OLD_LIB / "edit_assets.db"); dst = sqlite3.connect(bk); src.backup(dst); dst.close(); src.close()
    shutil.copy2(CFG_FILE, CFG_FILE.with_name("edit_config.before-relayout.json"))
    uf = ROOT / f"relayout_undo_{STAMP}.csv"; fh = open(uf, "w", newline="", encoding="utf-8"); undo = csv.writer(fh)
    undo.writerow(["action", "old", "new"]); undo.writerow(["db_backup", "", NEW_LIB / "backups" / bk.name]); fh.flush()
    done = []
    try:
        for aid, o, n in files:
            db.execute("update assets set path=? where asset_id=?", (str(n), aid))
        db.execute("update audio_earshot set path=replace(path, ?, ?)", (str(OLD_SFX) + os.sep, str(NEW_SFX) + os.sep))
        for _, o, n in files: move(o, n, undo); done.append((o, n)); fh.flush()
        for o, n in folders: move(o, n, undo); done.append((o, n)); fh.flush()
        db.commit(); db.close()
    except BaseException:
        db.rollback(); db.close()
        for o, n in reversed(done): os.replace(n, o)
        fh.close(); uf.unlink(); print("stopped: everything put back, database unchanged"); raise
    move(OLD_LIB, NEW_LIB, undo)                                                  # the database folder itself, after the database is closed
    for o, n in inside + [(bk, NEW_LIB / "backups" / bk.name)]: move(NEW_LIB / o.name, n, undo)
    for d in sorted((ROOT / "assets").rglob("*"), key=lambda p: -len(p.parts)) + [ROOT / "assets"]:
        if d.is_dir() and not any(d.iterdir()): d.rmdir()
    cfg = json.loads(CFG_FILE.read_text(encoding="utf-8"))
    cfg["library"] = str(NEW_LIB); cfg["intake_root"] = str(ROOT / "00-inbox")
    cfg["asset_roots"] = [str(NEW_SFX)] + [str(ROOT / v) for v in LAYER.values()]
    CFG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    fh.close(); final = NEW_LIB / "logs" / uf.name; os.replace(uf, final)
    print("done. undo list:", final, "| config updated:", CFG_FILE)


def undo(listfile, apply):
    rows = list(csv.reader(open(listfile, encoding="utf-8")))[1:]
    bk = Path(next(r[2] for r in rows if r[0] == "db_backup")); moves = [(Path(o), Path(n)) for a, o, n in rows if a == "move"]
    print(f"undo: {len(moves)} moves back, restore database from {bk.name}, restore edit_config.json")
    if not apply: return
    keep = Path(listfile).read_bytes(); bkb = bk.read_bytes()
    for o, n in reversed(moves):
        if n.exists(): o.parent.mkdir(parents=True, exist_ok=True); os.replace(n, o)
    (OLD_LIB / "edit_assets.db").write_bytes(bkb)
    (ROOT / Path(listfile).name).write_bytes(keep)
    shutil.copy2(CFG_FILE.with_name("edit_config.before-relayout.json"), CFG_FILE)
    print("undone; undo list kept at", ROOT / Path(listfile).name)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--apply", action="store_true"); ap.add_argument("--undo"); a = ap.parse_args()
    undo(a.undo, a.apply) if a.undo else run(a.apply)
