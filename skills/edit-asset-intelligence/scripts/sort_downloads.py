"""Copy a manual download (default: the 'Edit presets' folder) into the edit-asset library and sort every file into 3 groups by format. Stdlib only.
  python sort_downloads.py                         dry run: prints the plan, writes nothing
  python sort_downloads.py --apply                 copy + verify (size and sha1 of every file), write manifest.json. Originals are kept.
  python sort_downloads.py --apply --originals trash    after every copy is verified, MOVE the originals into <src parent>\\_to_delete\\<batch>\\ (recoverable)
  python sort_downloads.py --apply --originals delete --confirm-delete   permanent delete, only after verification
With layers on (default, edit_config.json layer_folders; --no-layers to turn off) each file lands in <Now|Later>\<group>\<reel layer>\<original sub-path>, rules in layers.py.
Groups: 1 Usable on this PC (media, LUTs, fonts that ffmpeg/PIL/the pipeline read as they are) | 2 Not usable (Adobe/NLE project and preset files, no Adobe app here)
        | 3 Processable (LUT/vector/layered formats to convert, unknown formats to identify). Every file keeps its original sub-path.
ARCHIVES (.zip .rar .7z .tar .gz) are LEFT IN THE SOURCE: listed, never copied, never removed, so you can unpack and screen them yourself (user decision 2026-11-05).
--copy-archives copies them into group 3 too.
NO DUPLICATES: a file whose content (sha1) is already in the batch folder, or already in the library database with its file present, is NOT copied again (listed under duplicates_skipped in manifest.json). Running into an existing batch name ADDS to it and merges the manifest; nothing is overwritten. After you unpack one, run the script on the unpacked folder and its files sort into groups 1 and 2.
Skipped, never copied: macOS junk (._*, .DS_Store), Thumbs.db, and unfinished downloads (.crdownload/.part/.tmp), which stay in the source and are listed.
Paths default from ../edit_config.json (downloads_inbox, intake_root). Edit the extension sets below to change a rule."""
import argparse, datetime, hashlib, json, os, shutil, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from layers import layer_of, phase_of

G1, G2, G3 = "1 Usable on this PC", "2 Not usable (needs Adobe)", "3 Processable"
USABLE = {".wav", ".mp3", ".aac", ".flac", ".ogg", ".m4a", ".aif", ".aiff", ".mp4", ".mov", ".webm", ".mkv", ".avi", ".wmv", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".cube", ".ttf", ".otf"}
NOT_USABLE = {".mogrt", ".prproj", ".prfpset", ".prtl", ".aep", ".aet", ".ffx", ".aegraphic", ".drfx", ".drp", ".fcpxml", ".mogrt2"}
PROCESSABLE = {".zip", ".rar", ".7z", ".tar", ".gz", ".3dl", ".look", ".psd", ".ai", ".eps", ".svg", ".woff", ".woff2"}
JUNK_NAMES = {".ds_store", "thumbs.db", "desktop.ini"}
INCOMPLETE = {".crdownload", ".part", ".tmp", ".download"}
ARCHIVES = {".zip", ".rar", ".7z", ".tar", ".gz"}

def classify(p):
    n, e = p.name.lower(), p.suffix.lower()
    if n.startswith("._") or n in JUNK_NAMES: return "junk", "macOS/Windows junk"
    if e in INCOMPLETE: return "incomplete", "unfinished download"
    if e in USABLE: return G1, e
    if e in NOT_USABLE: return G2, e
    if e in PROCESSABLE: return G3, e + (" (extract)" if e in {".zip", ".rar", ".7z", ".tar", ".gz"} else " (convert)")
    return G3, (e or "no extension") + " (unknown format, identify first)"

def sha1_of(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""): h.update(c)
    return h.hexdigest()

def known_hashes(dest, library_db):
    """sha1 -> where that content already lives: this batch's manifest + the library database (only if the library file is still on disk)."""
    k, prev = {}, {"files": [], "duplicates_skipped": [], "sources": []}
    if (dest / "manifest.json").exists():
        prev = json.loads((dest / "manifest.json").read_text(encoding="utf-8")); prev.setdefault("duplicates_skipped", []); prev.setdefault("sources", [])
        for f in prev["files"]:
            if Path(f["dest"]).exists(): k[f["sha1"]] = f["dest"]
    if library_db and Path(library_db).exists():
        import sqlite3
        c = sqlite3.connect(f"file:{library_db}?mode=ro", uri=True)
        for t in ("audio_analysis", "music_analysis"):
            for h, path in c.execute(f"select x.content_hash, a.path from {t} x join assets a using(asset_id)"):
                if path and Path(path).exists(): k.setdefault(h, path)
        c.close()
    return k, prev

def copy_verified(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True); h = hashlib.sha1()
    with open(src, "rb") as a, open(dst, "wb") as b:
        for c in iter(lambda: a.read(1 << 20), b""): h.update(c); b.write(c)
    shutil.copystat(src, dst)
    if dst.stat().st_size != src.stat().st_size or sha1_of(dst) != h.hexdigest(): raise RuntimeError(f"verify failed: {src}")
    return h.hexdigest()

def run(src, root, apply=False, originals="keep", confirm_delete=False, batch=None, copy_archives=False, library_db="auto", layers=False):
    src, root = Path(src).resolve(), Path(root).resolve()
    if not src.is_dir(): sys.exit(f"blocked: source folder not found: {src}")
    if root == src or root in src.parents or src in root.parents: sys.exit("blocked: source and library folders overlap")
    if originals == "delete" and not confirm_delete: sys.exit("blocked: --originals delete also needs --confirm-delete")
    batch = batch or f"{src.name} {datetime.date.today().isoformat()} (manual)"; dest = root / batch
    files = [p for p in sorted(src.rglob("*")) if p.is_file()]
    plan = {G1: [], G2: [], G3: [], "junk": [], "incomplete": [], "left": []}
    for p in files:
        g, why = classify(p)
        if g == G3 and p.suffix.lower() in ARCHIVES and not copy_archives: g = "left"        # archives stay put for manual screening
        plan[g].append((p, why))
    need = sum(p.stat().st_size for g in (G1, G2, G3) for p, _ in plan[g]); free = shutil.disk_usage(root if root.exists() else root.parent).free
    print(f"source: {src}\nbatch : {dest}")
    for g in (G1, G2, G3, "junk", "incomplete", "left"):
        print(f"  {g if g != 'left' else 'left in source (archives)':28} {len(plan[g]):5} files  {sum(p.stat().st_size for p, _ in plan[g]) / 1048576:9.1f} MB")
    for key, label in ((G3, "3 Processable"), ("left", "LEFT in source, you unpack")):
        kinds = {}
        for p, why in plan[key]: kinds.setdefault(why, []).append(p)
        for why, ps in sorted(kinds.items()): print(f"     {label}: {len(ps):3} x {why}   e.g. {ps[0].relative_to(src)}")   # every type is listed; nothing is unpacked here
    for p, _ in plan["incomplete"][:6]: print(f"     UNFINISHED, left in source: {p.relative_to(src)}")
    if need + (1 << 30) > free: sys.exit(f"blocked: needs {need / 2**30:.1f} GB, only {free / 2**30:.1f} GB free")
    if library_db == "auto":
        try: from assetlib import DB_PATH as library_db
        except Exception: library_db = None
    known, prev = known_hashes(dest, library_db)
    gone = [f for f in prev["files"] if not Path(f["dest"]).exists()]                       # in the manifest, no longer in the library: the user deleted them
    deleted_hashes = {f["sha1"] for f in prev.get("deleted_by_user", [])} | {f["sha1"] for f in gone}
    if gone: print(f"NOTICE: {len(gone)} file(s) you deleted from the library since the last run, e.g. {Path(gone[0]['dest']).name}. Recorded as deleted by you; they will not be copied back.")
    if not apply:
        dup = sum(1 for g in (G1, G2, G3) for p, _ in plan[g] if sha1_of(p) in known and not (dest / g / p.relative_to(src)).exists())
        skipdel = sum(1 for g in (G1, G2, G3) for p, _ in plan[g] if sha1_of(p) in deleted_hashes and sha1_of(p) not in known)
        print(f"already in the batch or the library (would be skipped, not copied again): {dup}"); print(f"deleted by you earlier (would NOT be copied back): {skipdel}"); print("dry run: nothing written. Add --apply to copy."); return plan
    manifest = []; dupes = []; skipped_deleted = []; bad = 0
    for g in (G1, G2, G3):
        for p, why in plan[g]:
            t = (dest / g / phase_of(layer_of(p.relative_to(src))) / layer_of(p.relative_to(src)) / p.relative_to(src) if layers and g == G1 else dest / g / p.relative_to(src)); h = sha1_of(p)     # layers: <group>\<reel layer>\<original sub-path>
            if t.exists() and t.stat().st_size == p.stat().st_size and sha1_of(t) == h: digest = h                           # rerun: already copied
            elif t.exists(): print("CONFLICT (different file already there):", t); bad += 1; continue
            elif h in deleted_hashes and h not in known: skipped_deleted.append(p); continue                                  # you deleted this from the library on purpose: not copied back
            elif h in known: dupes.append({"source": str(p), "same_as": known[h], "sha1": h, "bytes": p.stat().st_size}); continue   # identical content already stored
            else: digest = copy_verified(p, t)
            known[digest] = str(t); manifest.append({"source": str(p), "dest": str(t), "group": g, "why": why, "bytes": p.stat().st_size, "sha1": digest})
    gone_dests = {f["dest"] for f in gone}; merged = {f["dest"]: f for f in prev["files"] if f["dest"] not in gone_dests}; merged.update({f["dest"]: f for f in manifest}); seen = {d["source"] for d in prev["duplicates_skipped"]}
    out = dict(prev)                                                                                      # keep every other manifest key (layout, notes, ...)
    out.update({"made": datetime.datetime.now().isoformat(timespec="seconds"), "sources": sorted(set(prev["sources"]) | {str(src)}), "files": list(merged.values()),
                "duplicates_skipped": prev["duplicates_skipped"] + [d for d in dupes if d["source"] not in seen],
                "deleted_by_user": prev.get("deleted_by_user", []) + [dict(f, deleted_noticed=datetime.date.today().isoformat()) for f in gone]})
    dest.mkdir(parents=True, exist_ok=True); (dest / "manifest.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"copied and verified: {len(manifest)} files -> {dest}   (manifest.json merged: {len(merged)} files in the batch)")
    print(f"duplicates skipped (identical content already stored, not copied again): {len(dupes)}")
    print(f"deleted by you earlier, NOT copied back: {len(skipped_deleted)}   (their originals stay in the source)")
    for d in dupes[:5]: print(f"     same content: {Path(d['source']).name}  ==  {d['same_as']}")
    if bad: sys.exit(f"{bad} conflicts: originals NOT touched")
    if originals == "keep": print("originals kept."); return plan
    removable = [p for g in (G1, G2, G3, "junk") for p, _ in plan[g] if p not in skipped_deleted]      # never touch an original that was not stored
    if originals == "trash":
        tr = src.parent / "_to_delete" / batch
        for p in removable:
            t = tr / p.relative_to(src); t.parent.mkdir(parents=True, exist_ok=True); os.replace(p, t)
        print(f"originals MOVED to {tr}  (restore by moving them back)")
    else:
        for p in removable: p.unlink()
        print(f"originals DELETED: {len(removable)} files")
    for d in sorted((x for x in src.rglob("*") if x.is_dir()), reverse=True):
        try: d.rmdir()
        except OSError: pass
    left = [p for p in src.rglob("*") if p.is_file()]
    print(f"left in source: {len(left)} files" + (" (archives you unpack yourself, unfinished downloads)" if left else ""))
    return plan

def selftest():
    tmp = Path(tempfile.mkdtemp(prefix="sortdl_")); src, lib = tmp / "dl" / "Pack", tmp / "lib"
    for rel, data in {"a/x.wav": b"RIFFxxxx", "b/y.mogrt": b"PK", "c.zip": b"PK3", "lut.cube": b"TITLE", "odd.xyz": b"?", "a/x_copy.wav": b"RIFFxxxx", "._junk": b"j", ".DS_Store": b"j", "big.crdownload": b"p"}.items():
        (src / rel).parent.mkdir(parents=True, exist_ok=True); (src / rel).write_bytes(data)
    p = run(src, lib, library_db=None); assert not (lib / f"{src.name} {datetime.date.today().isoformat()} (manual)").exists(), "dry run must write nothing"
    assert [len(p[g]) for g in (G1, G2, G3)] == [3, 1, 1] and len(p["junk"]) == 2 and len(p["incomplete"]) == 1 and len(p["left"]) == 1
    run(src, lib, apply=True, library_db=None); b = lib / f"{src.name} {datetime.date.today().isoformat()} (manual)"
    assert (b / G1 / "a" / "x.wav").exists() and (b / G2 / "b" / "y.mogrt").exists() and (b / G3 / "odd.xyz").exists() and (src / "a" / "x.wav").exists(), "keep mode"
    mf = json.loads((b / "manifest.json").read_text()); assert len(mf["files"]) == 4 and len(mf["duplicates_skipped"]) == 1 and not (b / G1 / "a" / "x_copy.wav").exists() and not (b / G3 / "c.zip").exists(), "dedupe"
    run(src, lib, apply=True, library_db=None)                                                                        # idempotent rerun
    src2 = tmp / "dl2" / "Pack"; (src2 / "n").mkdir(parents=True); (src2 / "n" / "new.wav").write_bytes(b"RIFFnew!"); (src2 / "n" / "same.wav").write_bytes(b"RIFFxxxx")   # second download into the SAME batch
    run(src2, lib, apply=True, batch=b.name, library_db=None); mf = json.loads((b / "manifest.json").read_text())
    assert len(mf["files"]) == 5 and (b / G1 / "n" / "new.wav").exists() and not (b / G1 / "n" / "same.wav").exists() and len(mf["duplicates_skipped"]) == 2 and len(mf["sources"]) == 2, "merge into existing batch"
    run(src, lib, apply=True, originals="trash", library_db=None); tr = src.parent / "_to_delete" / b.name
    assert (tr / "a" / "x.wav").exists() and not (src / "a" / "x.wav").exists() and (src / "big.crdownload").exists() and (src / "c.zip").exists() and (b / G1 / "a" / "x.wav").exists(), "trash mode"
    try: run(src, lib, apply=True, originals="delete", library_db=None); raise AssertionError("delete without confirm must block")
    except SystemExit as e: assert "confirm-delete" in str(e)
    s3, l3 = tmp / "dl3" / "P", tmp / "lib3"; (s3 / "a").mkdir(parents=True); (s3 / "a" / "x.wav").write_bytes(b"RIFFyyyy"); (s3 / "f.otf").write_bytes(b"OTTO")
    run(s3, l3, apply=True, library_db=None, layers=True, batch="B"); assert (l3 / "B" / G1 / "Now" / "11 SFX" / "a" / "x.wav").exists() and (l3 / "B" / G1 / "Now" / "7 Captions (fonts)" / "f.otf").exists(), "layer folders"
    run(src2, lib, apply=True, batch=b.name, library_db=None)                                                         # you delete a stored file from the library...
    (b / G1 / "n" / "new.wav").unlink(); run(src2, lib, apply=True, batch=b.name, library_db=None, originals="trash")   # ...it is noticed, recorded, NOT copied back, and its original is left alone
    mf = json.loads((b / "manifest.json").read_text()); assert any(f["dest"].endswith("new.wav") for f in mf["deleted_by_user"]) and not (b / G1 / "n" / "new.wav").exists() and (src2 / "n" / "new.wav").exists(), "deleted by user"
    assert not any(f["dest"].endswith("new.wav") for f in mf["files"]), "deleted entry removed from files"
    shutil.rmtree(tmp); print("selftest OK")

if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]: selftest(); sys.exit()
    from assetlib import CFG
    ap = argparse.ArgumentParser(); ap.add_argument("--src", default=CFG.get("downloads_inbox")); ap.add_argument("--root", default=CFG.get("intake_root")); ap.add_argument("--batch")
    ap.add_argument("--apply", action="store_true"); ap.add_argument("--originals", choices=["keep", "trash", "delete"], default="keep"); ap.add_argument("--confirm-delete", action="store_true"); ap.add_argument("--copy-archives", action="store_true"); ap.add_argument("--no-layers", action="store_true"); a = ap.parse_args()
    if not a.src or not a.root: sys.exit("set downloads_inbox and intake_root in edit_config.json or pass --src / --root")
    run(a.src, a.root, a.apply, a.originals, a.confirm_delete, a.batch or CFG.get("intake_batch"), a.copy_archives, layers=CFG.get("layer_folders", True) and not a.no_layers)   # default: keep adding into the ONE sorted folder (edit_config.json intake_batch)
