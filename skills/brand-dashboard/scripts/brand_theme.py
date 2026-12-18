"""Turn a client's brand rules into the colours, fonts and logo of their live view.

Reads 01-brand/style-references/_brand_context.json (written by /brand-visual): palette with named roles and hex codes,
brand_ruleset.typography, asset_paths.logo. Falls back to the hex codes in {slug}-brand-guidelines.md.
Every colour pair on the page is checked for contrast and nudged until it is readable, so a brand's palette can be used
as given without producing unreadable text.

Fonts: only Google Fonts can load in a published page. A brand font that is not on Google Fonts (a Canva font, say) is
replaced by the closest match and reported; a font file placed in 00-client-files/fonts/ is embedded instead.
"""
import base64
import colorsys
import io
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / "assets" / "font-cache.json"
DEFAULT_FONTS = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500'
                 '&family=Manrope:wght@400;500;700;800&display=swap">')
SUBSTITUTES = [  # (words in the brand's own description of the face, Google Font that is closest)
    (("slab",), "Zilla Slab"), (("script", "handwritten", "brush"), "Caveat"), (("condensed", "narrow"), "Barlow Condensed"),
    (("serif", "editorial"), "Fraunces"), (("mono",), "IBM Plex Mono"), (("rounded",), "Nunito"),
    (("grotesque", "grotesk", "sans", "geometric", "humanist"), "Manrope"),
]


# ------------------------------------------------------------------ colour maths
def rgb(h):
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hexs(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c)


def lum(c):
    f = lambda v: (v / 255 / 12.92) if v / 255 <= 0.03928 else (((v / 255) + 0.055) / 1.055) ** 2.4
    r, g, b = (f(v) for v in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def mix(a, b, t):
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3))


def ensure(fg, bg, need, toward):
    """Move fg toward `toward` until it has `need`:1 contrast on bg."""
    c = fg
    for i in range(40):
        if contrast(c, bg) >= need:
            return c
        c = mix(c, toward, 0.08)
    return toward


BLACK, WHITE = (0, 0, 0), (255, 255, 255)


# ------------------------------------------------------------------ reading the brand
def load_context(brand_dir):
    brand_dir = Path(brand_dir)
    for rel in ("01-brand/style-references/_brand_context.json", "style-references/_brand_context.json"):
        f = brand_dir / rel
        if f.exists():
            try:
                return json.loads(f.read_text(encoding="utf-8")), f
            except ValueError:
                return {}, None
    return {}, None


def palette_colors(ctx, brand_dir):
    """[(role, name, (r,g,b))] from the palette, else every hex code in the guidelines text."""
    out = []
    pal = ctx.get("palette")
    if isinstance(pal, dict):
        for role, v in pal.items():
            if isinstance(v, dict) and re.fullmatch(r"#?[0-9a-fA-F]{3,6}", str(v.get("hex", ""))):
                out.append((role, v.get("name", role), rgb(v["hex"])))
    if not out:
        for md in sorted(Path(brand_dir).rglob("*-brand-guidelines.md")):
            for h in dict.fromkeys(re.findall(r"#[0-9a-fA-F]{6}\b", md.read_text(encoding="utf-8", errors="ignore"))):
                out.append(("hex", h, rgb(h)))
            break
    return out


def derive_tokens(colors, theme="auto"):
    if not colors:
        return None, None
    by_role = {r: c for r, _, c in colors}
    cs = [c for _, _, c in colors]
    light = [c for c in cs if lum(c) > 0.72]
    dark = min(cs, key=lum)
    sat = lambda c: colorsys.rgb_to_hsv(*(v / 255 for v in c))[1]
    chroma = sorted([c for c in cs if 0.2 < lum(c) < 0.8], key=lambda c: -sat(c)) or cs
    primary = by_role.get("primary") or chroma[0]
    second = by_role.get("complement") or (chroma[1] if len(chroma) > 1 else primary)
    neutral = by_role.get("temperature_neutral") if by_role.get("temperature_neutral") and lum(by_role["temperature_neutral"]) > 0.6 else (max(light, key=lum) if light else None)
    mode = theme if theme in ("light", "dark") else ("light" if neutral else "dark")
    if mode == "light":
        bg = neutral or (245, 242, 235)
        fg = ensure(by_role.get("deep_foundation") or dark, bg, 9, BLACK)
        panel = mix(bg, WHITE, 0.55)
        accent = ensure(primary, bg, 4.5, BLACK)
        t = {"bg": bg, "panel": panel, "panel-2": mix(bg, fg, 0.05), "line": mix(bg, fg, 0.17), "fg": fg,
             "muted": ensure(mix(fg, bg, 0.4), bg, 4.8, fg), "accent": accent,
             "on-accent": WHITE if contrast(WHITE, accent) >= 4.5 else (16, 16, 16),
             "ok": ensure((31, 122, 77), bg, 4.5, BLACK), "warn": ensure(second if lum(second) < 0.5 and sat(second) > 0.35 else (176, 118, 0), bg, 4.5, BLACK),  # a near-black complement is not a warning colour
             "info": ensure((47, 95, 179), bg, 4.5, BLACK)}
    else:
        base = by_role.get("deep_foundation") or by_role.get("shade") or dark
        bg = mix(base, BLACK, 0.62 if lum(base) > 0.03 else 0.2)
        fg = neutral or (240, 238, 232)
        pick = [c for c in (primary, second) if contrast(c, bg) >= 4.5] or [ensure(second, bg, 4.5, WHITE)]
        accent = pick[0]
        t = {"bg": bg, "panel": mix(bg, WHITE, 0.07), "panel-2": mix(bg, WHITE, 0.11), "line": mix(bg, WHITE, 0.17), "fg": fg,
             "muted": ensure(mix(fg, bg, 0.42), bg, 4.8, fg), "accent": accent,
             "on-accent": (12, 12, 12) if contrast((12, 12, 12), accent) >= 4.5 else WHITE,
             "ok": ensure((74, 222, 128), bg, 4.5, WHITE), "warn": ensure((251, 191, 36), bg, 4.5, WHITE),
             "info": ensure((122, 162, 255), bg, 4.5, WHITE)}
    return {k: hexs(v) for k, v in t.items()}, mode


# ------------------------------------------------------------------ fonts
def _cache():
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(c):
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(c, indent=1, sort_keys=True), encoding="utf-8")
    except OSError:
        pass


def google_spec(name, weights):
    """The css2 family spec that works for this font ('Name:wght@400;700'), or None. Cached; None when it is not on Google Fonts."""
    c = _cache()
    for w in weights + [None]:
        spec = urllib.parse.quote_plus(name) + (":wght@" + w if w else "")
        key = name + "|" + (w or "any")
        if key in c:
            if c[key]:
                return spec
            continue
        try:
            req = urllib.request.Request("https://fonts.googleapis.com/css2?family=" + spec, headers={"User-Agent": "Mozilla/5.0"})
            ok = urllib.request.urlopen(req, timeout=6).status == 200
        except urllib.error.HTTPError as e:
            ok = False if e.code in (400, 404) else None
        except Exception:
            ok = None
        if ok is None:
            return None                                  # network down and nothing cached: caller falls back
        c[key] = ok
        _save(c)
        if ok:
            return spec
    return None


def font_of(text):
    """('Loubag', 'display slab dominant sturdy warm') from 'Loubag (Display Slab: Dominant, Sturdy, Warm), Canva ...'."""
    if not text:
        return None, ""
    name = re.split(r"\s*[(,:]", text, maxsplit=1)[0].strip()
    desc = " ".join(re.findall(r"\(([^)]*)\)", text)).lower() or text.lower()
    return name, desc


def pick_fonts(ctx):
    """(link tag, css variable overrides, notes)."""
    typ = (ctx.get("brand_ruleset") or {}).get("typography") or {}
    if not isinstance(typ, dict) or not (typ.get("heading") or typ.get("body")):
        return DEFAULT_FONTS, {}, []
    notes, fams, css = [], [], {}

    def resolve(text, weights, fallback_desc):
        name, desc = font_of(text)
        if name:
            spec = google_spec(name, weights)
            if spec:
                return name, spec, False
        for words, sub in SUBSTITUTES:
            if any(w in (desc or fallback_desc) for w in words):
                s = google_spec(sub, weights)
                if s:
                    return sub, s, True
        s = google_spec("Manrope", weights)
        return "Manrope", s or "Manrope", True

    body, bspec, bsub = resolve(typ.get("body"), ["400;500;700;800"], "sans")
    head, hspec, hsub = resolve(typ.get("heading") or typ.get("body"), ["700", "400;700"], "sans")
    if bsub and typ.get("body"):
        notes.append("body font %s -> %s" % (font_of(typ.get("body"))[0], body))
    if hsub and typ.get("heading"):
        notes.append("heading font %s -> %s" % (font_of(typ.get("heading"))[0], head))
    fams = [bspec] + ([hspec] if head != body else [])
    css["--font-body"] = '"%s", system-ui, sans-serif' % body
    generic = "serif" if any(w in head.lower() for w in ("slab", "serif", "fraunces", "georgia")) else "system-ui, sans-serif"
    css["--font-display"] = '"%s", %s' % (head, generic)
    css["--display-weight"] = "700" if ("wght@" in hspec and "700" in hspec) or head == body else "400"
    css["--font-label"] = css["--font-body"]
    css["--label-space"] = "0.08em"
    link = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?%s&display=swap">' % "&".join("family=" + f for f in fams)
    return link, css, notes


# ------------------------------------------------------------------ logo
def logo_uri(ctx, brand_dir):
    rel = ((ctx.get("asset_paths") or {}).get("logo") or "").replace("\\", "/")
    if not rel:
        return None
    d = Path(brand_dir)
    for cand in (d / rel, d / "00-client-files" / rel, *(d / "00-client-files" / "logo").glob(Path(rel).name)):
        if cand.is_file():
            try:
                from PIL import Image
                im = Image.open(cand).convert("RGBA")
                im.thumbnail((240, 104))
                buf = io.BytesIO()
                im.save(buf, "PNG", optimize=True)
                return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
            except Exception:
                return None
    return None


# ------------------------------------------------------------------ entry point
def brand_block(brand_dir, theme="auto", want_logo=True):
    """{'fonts': <link tag>, 'css': <style tag or ''>, 'logo': data URI or None, 'mode', 'notes': [..]}"""
    ctx, src = load_context(brand_dir)
    colors = palette_colors(ctx, brand_dir)
    swatches = [hexs(c) for _, _, c in colors][:6]
    tokens, mode = derive_tokens(colors, theme)
    link, fcss, notes = pick_fonts(ctx)
    if not tokens and not fcss:
        return {"fonts": DEFAULT_FONTS, "css": "", "logo": None, "mode": "default", "palette": [], "notes": ["no brand data found: default look"]}
    vars_ = {("--" + k): v for k, v in (tokens or {}).items()}
    vars_.update(fcss)
    if mode:
        vars_["color-scheme"] = mode
    css = "<style id=\"brand-theme\">\n:root {\n" + "\n".join("  %s: %s;" % (k, v) for k, v in vars_.items()) + "\n}\n</style>"
    if not fcss:
        link = DEFAULT_FONTS
    return {"fonts": link, "css": css, "logo": logo_uri(ctx, brand_dir) if want_logo else None, "mode": mode or "default", "palette": swatches, "notes": notes}
