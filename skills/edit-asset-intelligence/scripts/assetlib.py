"""Shared helpers for the edit-asset library. All machine paths come from ../edit_config.json (env EDIT_ASSET_LIBRARY / EDIT_ASSET_ROOTS override)."""
import json, os, sqlite3
from pathlib import Path
_CFG_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((_CFG_DIR / "edit_config.json").read_text(encoding="utf-8"))
def _resolve(v):  # config paths: "~/..." = home folder, relative = from this skill folder; venv pythons follow the OS
    if not v: return v
    if os.name != "nt": v = v.replace("Scripts/python.exe", "bin/python")
    return os.path.abspath(_CFG_DIR / Path(v).expanduser())  # abspath, not resolve: resolve follows a Linux venv's python symlink out of the venv
for _k in ("library", "reserve_root", "downloads_inbox", "intake_root", "vision_python", "vision_hf_home", "sfx_python", "produce_python", "font_primary_script"):
    CFG[_k] = _resolve(CFG.get(_k, ""))
CFG["asset_roots"] = [_resolve(p) for p in CFG["asset_roots"]]
LIB = Path(os.environ.get("EDIT_ASSET_LIBRARY", CFG["library"]))
DB_PATH = LIB / "edit_assets.db"
ROOTS = [Path(p) for p in os.environ.get("EDIT_ASSET_ROOTS", ";".join(CFG["asset_roots"])).split(";") if p]
HF_HOME = CFG["vision_hf_home"]
FONT_PRIMARY = Path(CFG["font_primary_script"])
def connect():
    db = sqlite3.connect(DB_PATH); db.row_factory = sqlite3.Row; return db
def search(db, id=None, type=None, kind=None, pack=None, any=(), all=(), min_dur=None, max_dur=None, rights=None, limit=20):
    q, p = [], []
    def add(c, v): q.append(c); p.append(v)
    if id: add("asset_id=?", id)
    if type: add("type=?", type)
    if kind: add("kind=?", kind)
    if pack: add("pack like ?", f"%{pack}%")
    hay = "(tags||' '||name||' '||mood||' '||brand_fit)"
    if any: q.append("(" + " or ".join(f"{hay} like ?" for _ in any) + ")"); p += [f"%{w.lower()}%" for w in any]
    for w in all: add(f"{hay} like ?", f"%{w.lower()}%")
    if min_dur is not None: add("duration_s>=?", min_dur)
    if max_dur is not None: add("duration_s<=?", max_dur)
    if rights: add("rights_status=?", rights)
    return [dict(r) for r in db.execute(f"select * from assets {'where ' + ' and '.join(q) if q else ''} order by length(name), name limit ?", p + [limit])]


# ---- mode layout (2026-11-23, docs/edit-asset-by-mode-plan.md): who may use an asset ----
_RULES_BM = json.loads((Path(__file__).resolve().parent.parent / "references" / "layers-by-mode.json").read_text(encoding="utf-8"))
MODES = list(_RULES_BM["table"])
OLD_MODES = {"1.1": "brand-video-render", "1.2": "brand-video-footage", "2.1": "talking-head-footage", "2.2": "talking-head-footage"}  # same as conductor reel_modes.py
# folder (old or new layout) -> layer; the layer decides the modes through layers-by-mode.json
LAYER_OF = {"01-sfx": "sfx", "shared/sfx": "sfx", "02-music": "music", "07-reel-collected/music": "music", "shared/music": "music",
            "03-transitions": "transition", "shared-footage/transition": "transition", "04-overlays": "overlay",
            "shared-footage/overlay": "overlay", "05-luts": "grade", "shared-footage/grade": "grade", "shared-footage/vfx": "vfx"}


def classify(path):
    """(modes, source, brand) for a library file path, from its folder; None when the folder is no known layer folder."""
    from pathlib import PureWindowsPath
    try: r = PureWindowsPath(path).relative_to(PureWindowsPath(LIB.parent)).as_posix()
    except ValueError: return None
    pre = max((k for k in LAYER_OF if r.startswith(k + "/")), key=len, default=None)
    if pre is None: return None
    modes = [m for m in MODES if _RULES_BM["table"][m].get(LAYER_OF[pre])]   # 'may use'; group_b_live is the separate on/off switch
    parts = r.split("/")
    if r.startswith("07-reel-collected/"): return modes, "competitor", "eligoo"
    if "competitor" in parts and len(parts) > parts.index("competitor") + 2: return modes, "competitor", parts[parts.index("competitor") + 1].lower()
    return modes, "built-in", ""


def tag_rows(db, ids=None):
    """Fill assets.modes/source/brand from the file's folder, for the given ids (default: rows not filled yet). Caller commits."""
    q = "select asset_id, path from assets where " + (f"asset_id in ({','.join('?' * len(ids))})" if ids else "(modes is null or modes='[]')")
    n = 0
    for aid, p in db.execute(q, list(ids or [])).fetchall():
        c = classify(p)
        if c: db.execute("update assets set modes=?, source=?, brand=? where asset_id=?", (json.dumps(c[0]), c[1], c[2], aid)); n += 1
    return n


def access_sql(slug, modes=()):
    """SQL filter for table alias a, plus params: a brand sees built-in assets and only its own competitor assets;
    with modes, only assets that at least one of those modes may use."""
    q, p = " and (coalesce(a.source,'built-in')='built-in' or a.brand=?)", [(slug or "").lower()]
    if modes:
        q += " and (" + " or ".join("a.modes like ?" for _ in modes) + ")"; p += [f'%"{m}"%' for m in modes]
    return q, p


def brand_modes(workspace, slug):
    """The reel modes a brand uses (count > 0), from the 'Reel modes (locked)' line of its content strategy. [] when unknown."""
    import re
    f = Path(workspace) / "02-content-plan" / f"{slug}-content-strategy.md"
    if not f.exists(): return []
    line = next((l for l in f.read_text(encoding="utf-8").splitlines() if "Reel modes (locked)" in l), "")
    pat = r"(\d\.\d|" + "|".join(MODES) + r")\b(?:\s+(\d+)\b|[^·]*·[^·\d]*(\d+))"   # 'brand-video-render 2' or old '1.1 Full screen · AI scenes 4'
    return list(dict.fromkeys(OLD_MODES.get(m, m) for m, n1, n2 in re.findall(pat, line.split(":**", 1)[-1]) if int(n1 or n2) > 0))
