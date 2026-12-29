#!/usr/bin/env python3
"""Build a client's branded 3D live dashboard: one self-contained HTML page plus data.json.

    python build_dashboard.py --workspace <client folder> [--slug S] [--brand-name "Name"] [--scene travel-agency|generic-office]
                              [--theme light|dark] [--out-dir DIR] [--sample] [--sync-only] [--no-gallery] [--setup]

Reads the client brand files (01-brand/style-references/_brand_context.json: palette, fonts, logo), the business type, and the client
folder (via sync_workflow.py). Writes <workspace>/04-delivery/<slug>-dashboard.html (six-folder layout) or <workspace>/dashboard/
(flat layout), and data.json beside the sync. With --out-dir it writes DIR/index.html and DIR/data.json (what live_server.py expects).

Never publishes anything. Exits 2 and writes no page when the privacy scan fails.
Build tools (node, three, esbuild) live outside the skills tree in ~/.claude-dashboard-data; --setup installs them once.
"""
import argparse
import base64
import datetime
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True   # keep __pycache__ out of the synced skills tree
HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))
import brand_theme  # noqa: E402
import privacy_scan  # noqa: E402
import sync_workflow as sw  # noqa: E402

DATA_DIR = Path(os.environ.get("BRAND_DASHBOARD_DATA", Path.home() / ".claude-dashboard-data"))


def die(msg, code=1):
    print("ERROR:", msg, file=sys.stderr)
    sys.exit(code)


# ------------------------------------------------------------------ build tools
def setup():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "package.json").write_text(json.dumps({"name": "brand-dashboard-build", "private": True, "dependencies": {"three": "0.169.0", "esbuild": "0.24.0"}}, indent=1))
    r = subprocess.run(["npm", "install", "--no-audit", "--no-fund"], cwd=DATA_DIR, shell=os.name == "nt", capture_output=True, text=True)
    print((r.stdout + r.stderr).strip()[-300:])
    return r.returncode == 0


def have_tools():
    return (DATA_DIR / "node_modules" / "esbuild" / "bin" / "esbuild").exists() and (DATA_DIR / "node_modules" / "three").exists()


# ------------------------------------------------------------------ brand and scene
def category_of(ws, slug, ctx):
    S = sw.Source(ws, slug)
    f = S.find(["%s-channel-audit.*" % slug, "*channel-audit*.md"])
    audit = ""
    if f:
        m = re.search(r"business_category\W+([^\n|]+)", Path(f).read_text(encoding="utf-8", errors="ignore"))
        if m:
            audit = m.group(1).strip().strip("*`\"'")
    # the audit's category can be broad ("Local Services B2C"); the brand file's own category often names the trade. Match on both.
    return " | ".join(x for x in (audit, (ctx.get("brand") or {}).get("category"), (ctx.get("brand") or {}).get("name")) if x)


def pick_scene(category, forced):
    cfg = json.loads((SKILL / "assets" / "scenes" / "scenes.json").read_text(encoding="utf-8"))
    pool = {s["id"]: s for s in cfg["scenes"]}
    pool[cfg["fallback"]["id"]] = cfg["fallback"]
    if forced:
        if forced not in pool:
            die("unknown scene %r (have: %s)" % (forced, ", ".join(pool)))
        return pool[forced], False
    low = category.lower()
    for s in cfg["scenes"]:
        if any(k in low for k in s["keywords"]):
            return s, False
    return cfg["fallback"], True


def hex_of(rgb):
    return brand_theme.hexs(rgb)


def dark_step(ctx, role):
    """The main colour's darker step: from its family on six-seat brands (2026-12-29; their shade slot is a third colour), else the shade slot."""
    h = (((((ctx or {}).get("palette") or {}).get("primary")) or {}).get("family") or {}).get("shadow")
    return brand_theme.rgb(h) if h else role.get("shade")


def scene_palette(ctx, ws):
    """Brand roles -> the scene's colour keys. Anything the brand does not define keeps the scene default."""
    cols = brand_theme.palette_colors(ctx, ws)
    role = {r: c for r, _, c in cols}
    mix, W, K = brand_theme.mix, (255, 255, 255), (0, 0, 0)
    out = {}
    primary = role.get("primary") or (cols[0][2] if cols else None)
    if not primary:
        return out
    neutral = role.get("temperature_neutral") or max((c for _, _, c in cols), key=brand_theme.lum)
    deep = role.get("deep_foundation") or min((c for _, _, c in cols), key=brand_theme.lum)
    accent = role.get("complement") or role.get("tint") or primary
    out.update({"primary": primary, "accent": accent, "coral": role.get("tint") or mix(primary, W, 0.25), "maroon": dark_step(ctx, role) or mix(primary, K, 0.35),
                "ink": deep, "white": neutral, "floor": mix(neutral, (150, 120, 80), 0.18), "wood": mix(neutral, (120, 80, 40), 0.3),
                "wall": mix(deep, W, 0.1), "wall2": deep, "sky": mix(deep, neutral, 0.22), "screen": deep, "glow": mix(accent, W, 0.6),
                "pot": role.get("tint") or primary, "metal": mix(neutral, K, 0.25), "metalDark": mix(deep, K, 0.4)})
    return {k: hex_of(v) for k, v in out.items()}


def highlight(role, cols, accent):
    """The second highlight colour (chips, the OK bar, the 3D sun): a real colour from the palette, never a near-black or near-white.
    The complement wins when it is a colour; else the tint, else a lighter accent."""
    import colorsys
    sat = lambda c: colorsys.rgb_to_hsv(*(v / 255 for v in c))[1]
    usable = lambda c: c and sat(c) > 0.3 and 0.12 < brand_theme.lum(c) < 0.85
    for c in (role.get("complement"), role.get("tint"), *(c for _, _, c in cols if c != accent)):
        if usable(c):
            return c
    return brand_theme.mix(accent, (255, 255, 255), 0.45)


def page_tokens(ctx, ws, block):
    """Both looks, so the page can switch: light (brand neutral as the page) and dark glass (brand deep colour as the page).
    The auto look (the one the brand file suggests) is what the page opens with."""
    cols = brand_theme.palette_colors(ctx, ws)
    role = {r: c for r, _, c in cols}
    _, mode = brand_theme.derive_tokens(cols, "auto")
    allc = [c for _, _, c in cols] or [(15, 59, 68), (246, 235, 217)]
    paper = role.get("temperature_neutral") or max(allc, key=brand_theme.lum)
    css = [re.sub(r"</?style[^>]*>", "", block["css"]).strip()]
    for m in ("light", "dark"):
        tokens, _ = brand_theme.derive_tokens(cols, m)
        if not tokens:
            continue
        accent = brand_theme.rgb(tokens["accent"])
        gold = highlight(role, cols, accent)
        ink = max((brand_theme.BLACK, brand_theme.WHITE), key=lambda c: brand_theme.contrast(c, gold))  # text on the gold chips
        sky_a = (role.get("tint") or role.get("primary") or gold) if m == "light" else (dark_step(ctx, role) or role.get("deep_foundation") or brand_theme.rgb(tokens["bg"]))
        vs = {("--" + k): v for k, v in tokens.items()}
        vs.update({"--brand": hex_of(role.get("primary") or accent), "--deep": hex_of(role.get("deep_foundation") or min(allc, key=brand_theme.lum)),  # raw brand colours: fills and the neutral scale
                   "--red": "var(--accent)", "--on-red": "var(--on-accent)", "--red-2": "color-mix(in srgb, var(--accent) 62%, black)", "--gold": hex_of(gold), "--sun": "var(--gold)",
                   "--ink": hex_of(ink), "--paper": hex_of(paper), "--sky-a": hex_of(sky_a), "--sky-b": "var(--bg)", "color-scheme": m})
        css.append(":root[data-theme=%s] { %s }" % (m, " ".join("%s: %s;" % kv for kv in vs.items())))
    return "\n".join(css), mode or "light"


def logo_big(ctx, ws):
    rel = ((ctx.get("asset_paths") or {}).get("logo") or "").replace("\\", "/")
    d = Path(ws)
    cands = [d / rel, d / "01-brand" / rel, d / "00-client-files" / rel, *(d / "00-client-files" / "logo").glob("*.png"), *(d / "logo").glob("*.png")] if rel else [*(d / "00-client-files" / "logo").glob("*.png"), *(d / "logo").glob("*.png")]
    for c in cands:
        if c.is_file():
            try:
                from PIL import Image
                im = Image.open(c).convert("RGBA")
                im.thumbnail((640, 640))
                buf = io.BytesIO()
                im.save(buf, "PNG", optimize=True)
                return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
            except Exception:
                return None
    return None


# ------------------------------------------------------------------ gallery and daily summary
def thumb(path):
    try:
        from PIL import Image
        p = str(path)
        if p.lower().endswith(".mp4"):
            import subprocess as sp
            import tempfile
            ff = shutil.which("ffmpeg")
            if not ff:
                return None
            tmp = tempfile.mktemp(suffix=".jpg")
            sp.run([ff, "-y", "-loglevel", "error", "-ss", "1", "-i", p, "-frames:v", "1", tmp], capture_output=True, timeout=60)
            if not os.path.exists(tmp):
                return None
            with open(tmp, "rb") as fh:        # read it fully first: Windows will not delete a file PIL still holds open
                im = Image.open(io.BytesIO(fh.read()))
            os.remove(tmp)
        else:
            im = Image.open(p)
        im = im.convert("RGB")
        im.thumbnail((360, 450))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=68, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return None


def gallery(ws, slug):
    S = sw.Source(ws, slug)
    cal = sw.jload(S.find(["%s-content-calendar.json" % slug, "*content-calendar*.json"]) or "") or {}
    posts = cal.get("posts", [])
    files = sw.creative_files(S)
    import glob
    pk = sorted(glob.glob(S.P("**/REVIEW*/STATUS.json"), recursive=True))
    pdir = os.path.dirname(pk[-1]) if pk else None
    awaiting = bool(pk and (sw.jload(pk[-1]) or {}).get("state") == "awaiting_review")
    pfiles = os.listdir(pdir) if pdir else []
    out = []
    for p in posts:
        fmt = p.get("type", "")
        cand = sorted(f for f in pfiles if re.match(r"\d+ %s " % fmt.capitalize(), f) and f.lower().endswith((".png", ".jpg", ".mp4")) and "tamil" not in f.lower() and "slide" not in f.lower() or (fmt == "carousel" and re.match(r"\d+ Carousel .*slide 1", f)))
        path = os.path.join(pdir, cand[0]) if cand else None
        if not path:
            # only a file named for this post's own id counts (poster-01 -> poster_poster-01_*); a same-format file with another id (e.g. reel_manual-02) is not this post
            pid = re.escape(p.get("id") or "no-id")
            mine = [f for f in files if re.search(r"(^|[_-])%s([_.-]|$)" % pid, os.path.basename(f)) and f.lower().endswith((".png", ".jpg", ".mp4")) and "_ta" not in f]
            mine.sort(key=lambda f: (0 if "_final" in f else 1 if "_edit" in f else 2, 0 if "slide1" in f else 1, f))
            path = mine[0] if mine else None
        status = "Waiting for your OK" if (path and awaiting and pdir and path.startswith(pdir)) else ("Made" if path else "Planned")
        out.append({"format": fmt.capitalize(), "title": p.get("title") or fmt.capitalize(), "date": p.get("scheduled_date"), "status": status,
                    "caption": (p.get("caption") or "")[:420], "thumb": thumb(path) if path else None})
    return out


def flat_numbers(d):
    g = d.get("groups", {})
    v = lambda a, b: (g.get(a, {}).get(b, {}) or {}).get("value")
    st = v("production", "stages_by_format") or {}
    ju = v("caps", "jobs_used") or {}
    n = {"Waiting for your OK": v("approvals", "waiting_for_owner"), "Posts planned": v("plan", "planned_total"), "Brand files in place": v("foundation", "files_present"),
         "Google reviews": v("reviews", "count"), "Jobs used": sum(ju.values()) if ju else None, "Stages done": sum(1 for f in st.values() for k in f.values() if k) if st else None}
    return {k: x for k, x in n.items() if isinstance(x, (int, float))}


def summary(base, data):
    hist = base / "history.json"
    h = {}
    try:
        h = json.loads(hist.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    today = datetime.date.today().isoformat()
    now = flat_numbers(data)
    prev_days = sorted(d for d in h if d < today)
    lines = []
    if prev_days and data.get("mode") == "real":
        old = h[prev_days[-1]]
        for k, v in now.items():
            if k in old and old[k] != v:
                lines.append("%s: %s to %s" % (k, old[k], v))
    if data.get("mode") == "real":
        h[today] = now
        for d in sorted(h)[:-30]:
            del h[d]
        hist.write_text(json.dumps(h, indent=1), encoding="utf-8")
    return lines[:3]


# ------------------------------------------------------------------ bundle and page
def bundle(build, scene_file, palette):
    if build.exists():
        shutil.rmtree(build)
    shutil.copytree(SKILL / "assets" / "engine", build)
    shutil.copytree(SKILL / "assets" / "scenes", build / "scenes")
    (build / "palette.json").write_text(json.dumps(palette), encoding="utf-8")
    (build / "main.js").write_text(
        "import { createWorld } from './world.js';\nimport * as scene from './scenes/%s';\nimport palette from './palette.json';\n"
        "const spec = scene.spec; Object.assign(spec.palette, palette); spec.people = scene.people;\n"
        "window.createWorld = (host, cb, assets) => createWorld(host, spec, cb, assets);\n" % scene_file, encoding="utf-8")
    env = dict(os.environ, NODE_PATH=str(DATA_DIR / "node_modules"))
    r = subprocess.run(["node", str(DATA_DIR / "node_modules" / "esbuild" / "bin" / "esbuild"), "main.js", "--bundle", "--minify", "--format=iife", "--loader:.glb=binary",
                        "--outfile=world.bundle.js", "--log-level=warning"], cwd=build, env=env, capture_output=True, text=True)
    if r.returncode:
        die("esbuild failed: " + (r.stderr or r.stdout)[-400:])
    return (build / "world.bundle.js").read_text(encoding="utf-8")


def js(o):
    return json.dumps(o, ensure_ascii=False).replace("</", "<\\/")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workspace")
    ap.add_argument("--slug")
    ap.add_argument("--brand-name")
    ap.add_argument("--scene")
    ap.add_argument("--theme", choices=["light", "dark", "auto"], default="auto")
    ap.add_argument("--out-dir")
    ap.add_argument("--sample", "--demo", action="store_true", dest="sample")
    ap.add_argument("--sync-only", action="store_true")
    ap.add_argument("--no-gallery", action="store_true")
    ap.add_argument("--workflow-url")           # accepted for live_server.py compatibility; not used
    ap.add_argument("--setup", action="store_true")
    a = ap.parse_args()
    if a.setup:
        sys.exit(0 if setup() else 1)
    if not a.workspace:
        die("--workspace is required")
    ws = Path(a.workspace).resolve()
    if not ws.is_dir():
        die("workspace not found: %s" % ws)
    # 1. gate: the brand files this skill cannot invent
    ctx, ctx_file = brand_theme.load_context(ws)
    if not ctx:
        die("no visual identity found (01-brand/style-references/_brand_context.json). Run /altron-agent: it works out which step produces it.", 3)
    slug = a.slug or (ctx.get("brand") or {}).get("slug") or sw.slug_of(ws)
    six = (ws / "01-brand").is_dir()
    base = ws / "_system" / "dashboard" if six else ws / "dashboard"
    base.mkdir(parents=True, exist_ok=True)
    brand = a.brand_name or (ctx.get("brand") or {}).get("name") or ws.name
    tagline = (ctx.get("brand") or {}).get("tagline") or ""

    # 2. data (real, or a labelled sample on request)
    data = sw.sample() if a.sample else sw.collect(ws, slug)
    bad = privacy_scan.scan_data(data)
    if bad:
        die("privacy scan failed on data.json: %s" % bad[:3], 2)
    (base / "data.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    nulls = [(g, k, v.get("note")) for g, kv in data["groups"].items() for k, v in kv.items() if v["value"] is None]
    real_any = any(v["value"] not in (None, 0, [], {}) for g in ("plan", "production", "approvals", "reviews") for v in data["groups"].get(g, {}).values()) if not a.sample else True
    if a.sync_only:
        print("data.json written (%d groups, %d no-data keys): %s" % (len(data["groups"]), len(nulls), base / "data.json"))
        return

    # 3. scene, theme, bundle
    category = category_of(ws, slug, ctx)
    scene, fallback = pick_scene(category, a.scene)
    if not have_tools():
        die("build tools missing. Run: python %s --setup  (installs three + esbuild into %s)" % (Path(__file__).name, DATA_DIR))
    block = brand_theme.brand_block(ws, a.theme)
    tokens_css, mode = page_tokens(ctx, ws, block)
    mode = a.theme if a.theme != "auto" else mode  # the look the page opens with; the reader can switch
    bundle_js = bundle(base / "build", scene["file"], scene_palette(ctx, ws))

    # 4. page
    tpl = (SKILL / "assets" / "page" / "template.html").read_text(encoding="utf-8")
    page_js = (SKILL / "assets" / "page" / "page.js").read_text(encoding="utf-8")
    big = logo_big(ctx, ws) or block.get("logo") or ""
    small = block.get("logo") or big  # the context may name a logo file that is not on disk; reuse the one that was found
    gal = [] if a.no_gallery else gallery(ws, slug)
    lines = summary(base, data)
    page = (tpl.replace("__THEME__", mode).replace("__TITLE__", "%s Dashboard" % brand).replace("__TAGLINE__", tagline).replace("__BRAND__", brand)
            .replace("<!--FONTS-->", block["fonts"]).replace("/*TOKENS*/", tokens_css)
            .replace("/*DATA_JSON*/", js(data)).replace("/*GALLERY_JSON*/", js(gal)).replace("/*SUMMARY_JSON*/", js(lines))
            .replace("/*PAGE_JS*/", page_js.replace("LOGO_BIG", big)).replace("LOGO_DATA", small)
            .replace("/*WORLD_JS*/", bundle_js.replace("</script", "<\\/script")))

    # 5. privacy scan on the page, then write
    bad, warn = privacy_scan.scan_page(page)
    if bad:
        die("privacy scan failed on the page: %s" % bad[:3], 2)
    if a.out_dir:
        out = Path(a.out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "data.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
        target = out / "index.html"
    elif six:
        (ws / "04-delivery").mkdir(exist_ok=True)
        target = ws / "04-delivery" / ("%s-dashboard.html" % slug)
    else:
        target = base / ("%s-dashboard.html" % slug)
    target.write_text(page, encoding="utf-8")

    print("brand        : %s (%s, theme %s)" % (brand, ctx_file.name if ctx_file else "?", mode))
    print("business type: %s -> scene %s%s" % (category or "(none found)", scene["id"], "  [FALLBACK: no bespoke scene for this type yet]" if fallback else ""))
    print("data         : %s, %d keys with no data%s" % (data["mode"], len(nulls), "" if real_any else "  [WARNING: no real data found, the page will say 'no data' everywhere; re-run with --sample for a labelled preview]"))
    for g, k, n in nulls:
        print("   no data   : %s.%s  %s" % (g, k, ("(" + n[:70] + ")") if n else ""))
    for n in block.get("notes", []):
        print("font note    :", n)
    print("gallery      : %d item(s); daily summary lines: %d" % (len(gal), len(lines)))
    for w in warn:
        print("privacy warn :", w[1])
    print("privacy scan : clean")
    print("page         : %s  (%.1f MB)" % (target, target.stat().st_size / 1e6))


if __name__ == "__main__":
    main()
