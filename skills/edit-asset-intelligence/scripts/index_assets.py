"""Index every edit asset under ROOTS into one SQLite table (edit_assets.db). Idempotent: re-run after new extractions.
Assets stay where they are; the table only stores id, type, kind, tags and path. asset_id = sha1(relpath|size)[:12] (stable, no content hashing).
Usage: python index_assets.py [--no-probe]"""
import hashlib, json, re, sqlite3, subprocess, sys
from pathlib import Path
from assetlib import LIB as HERE, ROOTS  # DB lives with the library, not the skill
import os
SKIP_DIRS = {"_system", "_library", "_incoming", "_pilot", "_quarantine", "drive-test", "__MACOSX"}
EXT = {  # ext -> type
 **dict.fromkeys([".wav", ".mp3", ".aac", ".flac", ".m4a", ".ogg"], "audio"),
 **dict.fromkeys([".mov", ".mp4", ".wmv", ".webm", ".avi", ".mkv"], "video"),
 **dict.fromkeys([".cube", ".3dl", ".look"], "lut"), ".mogrt": "mogrt", ".prfpset": "preset", ".ffx": "preset", ".prproj": "project",
 **dict.fromkeys([".png", ".jpg", ".jpeg", ".gif", ".webp"], "image"), **dict.fromkeys([".ttf", ".otf"], "font"),
}
# canonical kind <- path/name keywords (first match wins, order matters)
KINDS = [("whoosh", "whoosh woosh swipe swoosh"), ("riser", "riser build"), ("impact", "impact hit boom stinger slam"), ("ui_click", "click beep pop interface notification"),
 ("camera_shutter", "shutter"), ("glitch", "glitch datamosh"), ("music", "bgm music song track"), ("light_leak", "leak flare lens"), ("overlay", "overlay dust grain bokeh film"),
 ("transition", "transition transitions"), ("text_preset", "text title lower third"), ("lut", "lut"), ("sfx", "sfx sound")]
STOP = set("the and for pack bundle free pro mp4 mov wav mp3 copy final new vol 001 002 003 hd 4k 1080p 2k epidemic sound es".split())
def tokens(p):  # lowercase words from folder + file names
    return [t for t in re.findall(r"[a-z]{3,}", " ".join(p).lower()) if t not in STOP]
def kind_of(tok, typ):
    if typ in ("lut", "mogrt", "preset", "project"): return typ if typ != "mogrt" or not any(w in tok for w in ("text", "title")) else "text_preset"
    s = " ".join(tok)
    for k, kw in KINDS:
        if any(w in s for w in kw.split()): return k
    return {"audio": "sfx", "video": "footage"}.get(typ, typ)
def probe(f):
    try:
        o = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height,codec_type", "-of", "json", str(f)], capture_output=True, text=True, timeout=20)
        j = json.loads(o.stdout or "{}"); d = float(j.get("format", {}).get("duration", 0) or 0)
        v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), {})
        return d, v.get("width"), v.get("height")
    except Exception: return 0, None, None
def main():
    do_probe = "--no-probe" not in sys.argv
    db = sqlite3.connect(HERE / "edit_assets.db")
    db.execute("""CREATE TABLE IF NOT EXISTS assets(asset_id TEXT PRIMARY KEY, type TEXT, kind TEXT, pack TEXT, name TEXT, tags TEXT, duration_s REAL, width INT, height INT,
        size_mb REAL, path TEXT, source_hint TEXT, rights_status TEXT DEFAULT 'unverified', mood TEXT DEFAULT '', brand_fit TEXT DEFAULT '', tagged_by TEXT DEFAULT 'path')""")
    known = {r[0] for r in db.execute("select asset_id from assets")}; known_paths = {r[0] for r in db.execute("select path from assets")}; n = 0
    for root in ROOTS:
        if not root.exists(): continue
        for f in root.rglob("*"):
            typ = EXT.get(f.suffix.lower())
            if not typ or not f.is_file() or SKIP_DIRS & set(f.parts) or typ == "font": continue
            if str(f) in known_paths: continue                       # already indexed under its ID-based name
            rel = f.relative_to(root); sz = f.stat().st_size
            aid = hashlib.sha1(f"{rel}|{sz}".encode()).hexdigest()[:12]
            if aid in known: continue
            tok = tokens(rel.parts[:-1] + (f.stem,)); kind = kind_of(tok, typ)
            dur, w, h = probe(f) if do_probe and typ in ("audio", "video") else (0, None, None)
            if typ == "audio" and kind == "sfx" and dur > 25: kind = "music"
            pack = rel.parts[1] if len(rel.parts) > 2 else rel.parts[0]
            hint = "Epidemic Sound" if "epidemic" in f.stem.lower() else ""
            db.execute("insert into assets(asset_id,type,kind,pack,name,tags,duration_s,width,height,size_mb,path,source_hint) values(?,?,?,?,?,?,?,?,?,?,?,?)",
                (aid, typ, kind, pack, f.stem, " ".join(dict.fromkeys(tok)), round(dur, 2), w, h, round(sz / 1e6, 2), str(f), hint)); n += 1
            if n % 200 == 0: db.commit(); print(n, "indexed...")
    db.commit()
    print(f"+{n} new. total {db.execute('select count(*) from assets').fetchone()[0]}")
    for r in db.execute("select type, kind, count(*) from assets group by 1,2 order by 3 desc limit 25"): print(r)
if __name__ == "__main__": main()
