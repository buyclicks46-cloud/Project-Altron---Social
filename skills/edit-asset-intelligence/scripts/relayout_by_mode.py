"""Sort EditAssetLibrary by reel mode (owner, 2026-11-23; plan: docs/edit-asset-by-mode-plan.md).
  columns  step 1: add assets.modes (JSON list), assets.source (built-in|competitor), assets.brand; fill them from the folder a file
           sits in (old or new layout) + references/layers-by-mode.json. No file moves. Idempotent.
  move     step 2: move the files to the mode layout (one file lives once; the database says which modes may use it):
             01-sfx\X                   -> shared\sfx\built-in\X
             03-transitions\X           -> shared-footage\transition\built-in\X
             04-overlays\X              -> shared-footage\overlay\built-in\X
             05-luts\X                  -> shared-footage\grade\built-in\X
             07-reel-collected\music\X  -> shared\music\competitor\eligoo\X
             07-reel-collected\broll\X  -> brand-video-render\competitor\eligoo\broll\X   (fl-03, a brand-video-render reel)
             07-reel-collected\sources.json -> _system\collected-sources.json (file paths rewritten), README.md -> 06-docs\
           Database backup first, undo list row by row, size check after each move, all-or-nothing, edit_config.json roots updated
           (old copy kept as edit_config.before-mode-layout.json).
Dry run unless --apply.  Usage: python relayout_by_mode.py columns|move [--apply]  |  python relayout_by_mode.py --undo <csv> [--apply]
Self-check: python relayout_by_mode.py --selftest"""
import argparse, csv, datetime, json, os, shutil, sqlite3, sys
from pathlib import Path, PureWindowsPath
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import assetlib

ROOT = assetlib.LIB.parent
SYS = assetlib.LIB
CFG_FILE = HERE.parent / "edit_config.json"
RULES = json.loads((HERE.parent / "references" / "layers-by-mode.json").read_text(encoding="utf-8"))
MODES = list(RULES["table"])
STAMP = datetime.datetime.now().strftime("%Y-%m-%d-%H%M%S")   # seconds: two runs in one minute must not overwrite each other's undo list or backup
MOVES = [("01-sfx", "shared/sfx/built-in"), ("03-transitions", "shared-footage/transition/built-in"),
         ("04-overlays", "shared-footage/overlay/built-in"), ("05-luts", "shared-footage/grade/built-in"),
         ("07-reel-collected/music", "shared/music/competitor/eligoo"), ("07-reel-collected/broll", "brand-video-render/competitor/eligoo/broll"),
         ("07-reel-collected/sources.json", "_system/collected-sources.json"), ("07-reel-collected/README.md", "06-docs/reel-collected-README.md")]
# folder (old or new) -> layer; the layer decides the modes through layers-by-mode.json
LAYER_OF = {"01-sfx": "sfx", "shared/sfx": "sfx", "02-music": "music", "07-reel-collected/music": "music", "shared/music": "music",
            "03-transitions": "transition", "shared-footage/transition": "transition", "04-overlays": "overlay",
            "shared-footage/overlay": "overlay", "05-luts": "grade", "shared-footage/grade": "grade", "shared-footage/vfx": "vfx"}
ROOTS_NEW = ["shared/sfx", "shared/music", "shared-footage/grade", "shared-footage/transition", "shared-footage/overlay", "shared-footage/vfx"]
SKELETON = ["00-inbox", "shared/music/built-in", "shared-footage/vfx/built-in"] + [f"{m}/{s}" for m in MODES for s in ("built-in", "competitor")]


def rel(p):
    try: return PureWindowsPath(p).relative_to(PureWindowsPath(ROOT)).as_posix()
    except ValueError: return None


def classify(path):
    """(modes, source, brand) for a file path, or None when the folder is not a known layer folder."""
    r = rel(path)
    if r is None: return None
    pre = max((k for k in LAYER_OF if r.startswith(k + "/")), key=len, default=None)
    if pre is None: return None
    layer = LAYER_OF[pre]
    modes = [m for m in MODES if RULES["table"][m].get(layer)]   # 'may use'; group_b_live is the separate on/off switch
    parts = r.split("/")
    if r.startswith("07-reel-collected/"): return modes, "competitor", "eligoo"   # collected for Eligoo (sources.json)
    if "competitor" in parts: return modes, "competitor", parts[parts.index("competitor") + 1].lower()
    return modes, "built-in", ""


def columns(apply):
    db = sqlite3.connect(assetlib.DB_PATH)
    have = {r[1] for r in db.execute("pragma table_info(assets)")}
    rows = db.execute("select asset_id, path from assets where status='active'").fetchall()
    out, unknown, count = [], [], {}
    for aid, p in rows:
        c = classify(p)
        if c is None: unknown.append(p); continue
        out.append((json.dumps(c[0]), c[1], c[2], aid))
        k = (c[1], c[2] or "-", len(c[0])); count[k] = count.get(k, 0) + 1
    print(f"{len(out)} rows to fill (source, brand, number of modes): {count}")
    if unknown: raise SystemExit(f"{len(unknown)} active rows sit in no known layer folder, fix first: {unknown[:3]}")
    if not apply: return
    backup(db, "before-mode-columns")
    for col, d in (("modes", "'[]'"), ("source", "'built-in'"), ("brand", "''")):
        if col not in have: db.execute(f"alter table assets add column {col} text default {d}")
    db.executemany("update assets set modes=?, source=?, brand=? where asset_id=?", out); db.commit(); db.close()
    print("columns filled")


def backup(db, tag):
    bk = SYS / "backups" / f"edit_assets.backup-{STAMP}-{tag}.db"; bk.parent.mkdir(exist_ok=True)
    dst = sqlite3.connect(bk); db.backup(dst); dst.close(); print("database backup:", bk); return bk


def new_of(old):
    r = rel(old)
    for o, n in MOVES:
        if r == o or r.startswith(o + "/"): return ROOT / (n + r[len(o):])
    return None


def plan():
    files = []
    for o, _ in MOVES:
        src = ROOT / o
        for f in ([src] if src.is_file() else sorted(p for p in src.rglob("*") if p.is_file())):
            files.append((f, new_of(f)))
    clash = [n for _, n in files if n.exists()]
    if clash: raise SystemExit(f"targets already exist: {clash[:3]}")
    if len({n for _, n in files}) != len(files): raise SystemExit("two files would get the same new path")
    db = sqlite3.connect(assetlib.DB_PATH)
    missing = [p for (p,) in db.execute("select path from assets where status='active'") if not Path(p).is_file()]
    if missing: raise SystemExit(f"{len(missing)} active asset files are missing, fix first: {missing[:3]}")
    path_cols = [(t, c[1]) for (t,) in db.execute("select name from sqlite_master where type='table'")
                 for c in db.execute(f"pragma table_info({t})") if c[1] == "path"]
    return db, files, path_cols


def move(apply):
    db, files, path_cols = plan()
    count = {}
    for _, n in files: k = "/".join(rel(n).split("/")[:2]); count[k] = count.get(k, 0) + 1
    print(f"{len(files)} files ->", dict(sorted(count.items())), "| path columns:", path_cols)
    if not apply:
        for o, n in files[::120]: print(f"   {rel(o)}  ->  {rel(n)}")
        return
    bk = backup(db, "before-mode-layout")
    shutil.copy2(CFG_FILE, CFG_FILE.with_name("edit_config.before-mode-layout.json"))
    uf = SYS / "logs" / f"mode_layout_undo_{STAMP}.csv"; fh = open(uf, "w", newline="", encoding="utf-8"); undo = csv.writer(fh)
    undo.writerow(["action", "old", "new"]); undo.writerow(["db_backup", "", bk]); fh.flush()
    done = []
    try:
        for t, c in path_cols:
            for rid, p in db.execute(f"select rowid, {c} from {t}").fetchall():
                n = new_of(p) if p else None
                if n: db.execute(f"update {t} set {c}=? where rowid=?", (str(n), rid))
        for o, n in files:
            size = o.stat().st_size; n.parent.mkdir(parents=True, exist_ok=True); os.replace(o, n); done.append((o, n))
            undo.writerow(["move", o, n]); fh.flush()
            if n.stat().st_size != size: raise RuntimeError(f"size changed after move: {n}")
        db.commit(); db.close()
    except BaseException:
        db.rollback(); db.close()
        for o, n in reversed(done): os.replace(n, o)
        fh.close(); uf.unlink(); print("stopped: everything put back, database unchanged"); raise
    fh.close()
    sj = ROOT / "_system" / "collected-sources.json"                 # its 'file' entries were relative to 07-reel-collected
    if sj.is_file():
        rows = json.loads(sj.read_text(encoding="utf-8"))
        for r in rows:
            n = new_of(ROOT / "07-reel-collected" / r["file"])
            if n: r["file"] = rel(n).replace("/", "\\")
        sj.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for o in ["01-sfx", "02-music", "03-transitions", "04-overlays", "05-luts", "07-reel-collected"]:   # only folders the moves emptied
        d = ROOT / o
        for x in sorted(d.rglob("*"), key=lambda p: -len(p.parts)) + [d]:
            if x.is_dir() and not any(x.iterdir()): x.rmdir()
    for s in SKELETON: (ROOT / s).mkdir(parents=True, exist_ok=True)
    cfg = json.loads(CFG_FILE.read_text(encoding="utf-8"))
    cfg["asset_roots"] = [str(ROOT / Path(r)) for r in ROOTS_NEW]; cfg["intake_root"] = str(ROOT / "00-inbox")
    CFG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    left = [str(p) for p in ROOT.glob("0[1-57]-*")]
    print("done. undo list:", uf, "| config updated | old folders left (not empty, check):", left or "none")


def undo(listfile, apply):
    rows = list(csv.reader(open(listfile, encoding="utf-8")))[1:]
    bk = Path(next(r[2] for r in rows if r[0] == "db_backup")); moves = [(Path(o), Path(n)) for a, o, n in rows if a == "move"]
    print(f"undo: {len(moves)} moves back, restore database from {bk.name}, restore edit_config.json")
    if not apply: return
    for o, n in reversed(moves):
        if n.exists(): o.parent.mkdir(parents=True, exist_ok=True); os.replace(n, o)
    if (ROOT / "07-reel-collected" / "sources.json").exists():   # rewritten copy moved back; put the original paths back too
        rows_ = json.loads((ROOT / "07-reel-collected" / "sources.json").read_text(encoding="utf-8"))
        for r in rows_:
            if "\\" in r["file"] and r["file"].split("\\")[0] in ("shared", "brand-video-render"):
                r["file"] = "\\".join(["music" if "music" in r["file"] else "broll", r["file"].split("\\")[-1]])
        (ROOT / "07-reel-collected" / "sources.json").write_text(json.dumps(rows_, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.copy2(bk, assetlib.DB_PATH)
    shutil.copy2(CFG_FILE.with_name("edit_config.before-mode-layout.json"), CFG_FILE)
    print("undone")


def selftest():
    L = str(ROOT)
    assert classify(L + r"\01-sfx\whoosh\a_1.wav") == (MODES, "built-in", "")
    assert classify(L + r"\05-luts\warm\a.cube")[0] == ["brand-video-footage", "talking-head-footage"]
    assert classify(L + r"\shared-footage\overlay\built-in\x\a.mp4")[0] == ["brand-video-footage", "talking-head-footage"]
    assert classify(L + r"\07-reel-collected\music\a.wav") == (MODES, "competitor", "eligoo")
    assert classify(L + r"\shared\music\competitor\Eligoo\a.wav") == (MODES, "competitor", "eligoo")
    assert classify(L + r"\06-docs\a.docx") is None
    assert new_of(L + r"\01-sfx\_check-by-ear\a.wav") == ROOT / "shared/sfx/built-in/_check-by-ear/a.wav"
    assert new_of(L + r"\07-reel-collected\broll\p.mp4") == ROOT / "brand-video-render/competitor/eligoo/broll/p.mp4"
    assert new_of(L + r"\06-docs\a.docx") is None
    print("relayout_by_mode selftest OK")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", nargs="?", choices=["columns", "move"]); ap.add_argument("--apply", action="store_true")
    ap.add_argument("--undo"); ap.add_argument("--selftest", action="store_true"); a = ap.parse_args()
    if a.selftest: selftest()
    elif a.undo: undo(a.undo, a.apply)
    elif a.cmd == "columns": columns(a.apply)
    elif a.cmd == "move": move(a.apply)
    else: ap.print_help()
