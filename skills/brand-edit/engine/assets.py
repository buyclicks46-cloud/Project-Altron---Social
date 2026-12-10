#!/usr/bin/env python3
"""Find files in the user's editing-asset library (LUTs, overlays, music, SFX, fonts, Premiere templates).

  python assets.py summary
  python assets.py find lut [-q cinematic] [--limit 20]
  python assets.py find overlay|texture|bgm|sfx|transition-sfx|transition-clip|font|premiere [-q text] [--brand slug] [--mode reel-mode]
If <root>/_system/edit_assets.db exists (built by /edit-asset-intelligence), find/summary use it: tags + rights + duration,
and `-q` matches tags/name/mood/brand_fit, not just the path. Otherwise a path-keyword scan is used.
Library root: env EDIT_ASSETS_DIR, else the path inside ~/.claude-video-skills-data/assets-root.txt.
Prints absolute paths, one per line (pass them to finish.py / build_sfx_track.py). Nothing is copied.
"""
import argparse
import os
import sqlite3
import sys
from collections import Counter
from pathlib import Path

VIDEO, AUDIO = {".mov", ".mp4", ".wmv", ".mkv"}, {".mp3", ".wav", ".m4a", ".aac"}


def root() -> Path:
    r = os.environ.get("EDIT_ASSETS_DIR")
    if not r:
        cfg = Path.home() / ".claude-video-skills-data" / "assets-root.txt"
        r = cfg.read_text(encoding="utf-8").strip() if cfg.exists() else str(Path(__file__).resolve().parents[3] / "Master Assets" / "Edit Assets")
    if not r or not Path(r).is_dir():
        sys.exit("blocked_missing_assets: set EDIT_ASSETS_DIR or write the library folder into "
                 "~/.claude-video-skills-data/assets-root.txt")
    return Path(r)


def kind(p: Path):
    ext, path = p.suffix.lower(), str(p).lower()
    if ext == ".cube":
        return "lut"
    if ext in (".otf", ".ttf"):
        return "font"
    if ext in (".mogrt", ".prproj", ".prfpset"):
        return "premiere"
    if ext in AUDIO:
        if "bgm" in path:
            return "bgm"
        return "transition-sfx" if "transitions" in path else "sfx"
    if ext in VIDEO:
        if "transition" in path:                                     # shared-footage	ransition\ since 2026-11-23
            return "transition-clip"
        if "texturas" in path or "grain" in path:
            return "texture"
        if "overlay" in path or "light leaks" in path or "tiny tapes" in path:
            return "overlay"
    return None


def scan():
    for p in root().rglob("*"):
        if p.is_file():
            k = kind(p)
            if k:
                yield k, p


# kind -> SQL condition on the edit_assets table
DB_KINDS = {
    "lut": "type='lut'",
    "overlay": "type='video' and kind in ('overlay','light_leak','glitch')",
    "texture": "type='video' and kind='overlay' and (tags like '%grain%' or tags like '%texture%' or tags like '%dust%')",
    "bgm": "type='audio' and kind='music'",
    "sfx": "type='audio' and kind not in ('music','transition')",
    "transition-sfx": "type='audio' and kind='transition'",
    "transition-clip": "type='video' and kind='transition'",
    "premiere": "type in ('mogrt','project','preset')",
}


def db_path():
    try:
        d = root() / "_system" / "edit_assets.db"
    except SystemExit:
        return None
    return d if d.exists() else None


def db_find(db, kind, q, limit, brand=None, mode=None):
    if kind not in DB_KINDS:
        sys.exit(f"unknown kind '{kind}' (valid: {', '.join(DB_KINDS)})")
    con = sqlite3.connect(db)
    where = f"status='active' and {DB_KINDS[kind]}"
    args = []
    if brand is not None or mode:   # mode layout 2026-11-23: built-in + this brand's own competitor assets, that this reel mode may use
        if brand is not None:
            where += " and (coalesce(source,'built-in')='built-in' or brand=?)"; args.append(brand.lower())
        if mode:
            where += " and modes like ?"; args.append(f'%"{mode}"%')
    for w in q.lower().split():
        where += " and (tags||' '||name||' '||mood||' '||brand_fit) like ?"
        args.append(f"%{w}%")
    rows = con.execute(f"select asset_id, duration_s, rights_status, path from assets where {where} order by name limit ?", args + [limit]).fetchall()
    total = con.execute(f"select count(*) from assets where {where}", args).fetchone()[0]
    for aid, dur, rights, path in rows:
        print(f"{path}	# id={aid} dur={dur}s rights={rights}")
    print(f"# {total} match(es){' (truncated)' if total > limit else ''}", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("summary")
    f = sub.add_parser("find")
    f.add_argument("kind")
    f.add_argument("-q", default="")
    f.add_argument("--limit", type=int, default=50)
    f.add_argument("--brand", help="brand slug: only built-in assets and this brand's own competitor assets")
    f.add_argument("--mode", help="reel mode (brand-video-render, brand-video-footage, talking-head-render, talking-head-footage): only assets it may use")
    a = ap.parse_args()
    db = db_path()
    if db and a.cmd == "find":
        return db_find(db, a.kind, a.q, a.limit, a.brand, a.mode)
    items = list(scan())
    if a.cmd == "summary":
        print("root:", root())
        for k, n in sorted(Counter(k for k, _ in items).items()):
            print(f"{k:16s} {n}")
        return
    hits = [p for k, p in items if k == a.kind and a.q.lower() in str(p).lower()]
    for p in sorted(hits)[: a.limit]:
        print(p)
    print(f"# {len(hits)} match(es){' (truncated)' if len(hits) > a.limit else ''}", file=sys.stderr)


if __name__ == "__main__":
    main()
