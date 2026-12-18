"""Colour harmony for brand-visual Step 3 (owner, 2026-12-18): one logo is not enough to choose a palette.

  python harmony.py options <workspace>            rank palette options, write _palette_options.json + .html, write nothing else
  python harmony.py apply   <workspace> [--option N] put option N (default 1) into _brand_context.json palette
  python harmony.py test                           self-check

How it works, in plain words:
- Every colour measured from the logo is kept exactly (its palette `source` starts with 'measured from' or 'logo').
  Only the other slots are filled.
- The logo's brand colour is placed on the painter's colour wheel (red opposite green, blue opposite orange: the wheel
  colour-harmony books use), not the screen wheel.
- Ten schemes are built from it: monochromatic, analogous, complementary, split complementary, clash, triad, primary,
  secondary, neutral, achromatic (the partner colour each scheme gives goes in the complement slot).
- The brand's personality (brand-dna core energy + style layer from the onboarding intake, and the 4 personality axes)
  picks the moods it fits from 22 moods (Powerful ... Professional). Each mood sets how light, dark, pale or bright the
  added colours are.
- Every option is checked: dark/light text contrast, the brand colour on the dark and light colours, and that no two
  colours look nearly the same. Options that fail are dropped. The top 3 are written for the owner to compare.
Run scripts/colour_choice.py apply after `apply`: it decides the palette model and writes the colour jobs.
"""
import html
import json
import math
import re
import sys
from pathlib import Path

SLOTS = ("primary", "tint", "shade", "complement", "temperature_neutral", "deep_foundation")

# ---------- colour maths (OKLab: equal steps look equal) ----------

def hex_rgb(h):
    return [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]


def rgb_hex(rgb):
    return "#" + "".join(f"{round(max(0, min(1, c)) * 255):02X}" for c in rgb)


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _gam(c):
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def to_oklch(h):
    r, g, b = (_lin(c) for c in hex_rgb(h))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    A = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    B = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return L, math.hypot(A, B), math.degrees(math.atan2(B, A)) % 360


def _oklch_rgb(L, C, H):
    A, B = C * math.cos(math.radians(H)), C * math.sin(math.radians(H))
    l = (L + 0.3963377774 * A + 0.2158037573 * B) ** 3
    m = (L - 0.1055613458 * A - 0.0638541728 * B) ** 3
    s = (L - 0.0894841775 * A - 1.2914855480 * B) ** 3
    return [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s]


def from_oklch(L, C, H):
    """Nearest colour the screen can show: keep lightness and hue, lower the colourfulness until it fits."""
    lo, hi = 0.0, C
    rgb = _oklch_rgb(L, 0, H)
    for _ in range(24):
        mid = (lo + hi) / 2
        t = _oklch_rgb(L, mid, H)
        if all(-1e-4 <= c <= 1 + 1e-4 for c in t):
            lo, rgb = mid, t
        else:
            hi = mid
    return rgb_hex([_gam(max(0, c)) for c in rgb])


def distance(a, b):
    (l1, c1, h1), (l2, c2, h2) = to_oklch(a), to_oklch(b)
    a1, b1 = c1 * math.cos(math.radians(h1)), c1 * math.sin(math.radians(h1))
    a2, b2 = c2 * math.cos(math.radians(h2)), c2 * math.sin(math.radians(h2))
    return math.dist((l1, a1, b1), (l2, a2, b2))


def contrast(a, b):
    lum = lambda h: sum(w * _lin(c) for w, c in zip((0.2126, 0.7152, 0.0722), hex_rgb(h)))
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


# ---------- the painter's wheel ----------
# 12 painter's-wheel colours, red first, every 30 degrees. Their screen hues map the wheel both ways.
WHEEL = ["#FE2712", "#FC600A", "#FB9902", "#FCCC1A", "#FEFE33", "#B2D732",
         "#66B032", "#347C98", "#0247FE", "#4424D6", "#8601AF", "#C21460"]
WHEEL_NAMES = ["red", "red-orange", "orange", "amber", "yellow", "lime",
               "green", "teal", "blue", "indigo", "violet", "magenta"]
_HUES = [to_oklch(h)[2] for h in WHEEL]


def _unwrapped():
    out, prev = [], None
    for h in _HUES:
        while prev is not None and h < prev:
            h += 360
        out.append(h)
        prev = h
    return out + [out[0] + 360]


_UH = _unwrapped()


def to_wheel(screen_hue):
    """Screen hue (OKLCH degrees) -> painter's wheel degrees."""
    h = screen_hue
    while h < _UH[0]:
        h += 360
    while h >= _UH[-1]:
        h -= 360
    for i in range(12):
        if _UH[i] <= h < _UH[i + 1]:
            return (i + (h - _UH[i]) / (_UH[i + 1] - _UH[i])) * 30 % 360
    return 0.0


def from_wheel(w):
    w %= 360
    i, f = int(w // 30), (w % 30) / 30
    return (_UH[i] + f * (_UH[i + 1] - _UH[i])) % 360


def wheel_gap(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


# names by screen hue (OKLCH degrees), so a sky blue is never called teal
NAME_BANDS = [(15, "pink"), (33, "red"), (50, "red-orange"), (68, "orange"), (90, "amber"), (112, "yellow"), (130, "lime"), (160, "green"),
              (190, "teal"), (220, "cyan"), (245, "sky blue"), (270, "blue"), (290, "indigo"), (315, "violet"),
              (345, "magenta"), (361, "pink")]


def colour_name(h):
    L, C, H = to_oklch(h)
    if C < 0.03:
        base = "white" if L > 0.93 else "grey" if L > 0.3 else "black"
        tone = "warm" if 20 < H < 110 else "cool"
        return f"{tone} {base}" if C > 0.008 else base
    base = next(n for top, n in NAME_BANDS if H < top)
    mod = "pale" if L > 0.88 else "light" if L > 0.75 else "deep" if L < 0.35 else "dark" if L < 0.5 else ""
    if C < 0.07 and mod not in ("pale",):
        mod = (mod + " muted").strip()
    return f"{mod} {base}".strip()


# ---------- moods (owner's workbook: 22 moods, each one key colour) ----------
# key: painter's-wheel degrees (None = no hue). facet: how the added colours sit:
# (lightness of the partner colour, colourfulness 0-1, how far the tint lifts, how deep the shade goes).
# axes: the brand personality the mood suits (energy, register, tone, time; 0-10, brand-visual Step 1F).
MOODS = {
    "Powerful":     dict(key=0,   facet=(0.55, 0.95, 0.30, 0.55), axes=(9, 5, 6, 5)),
    "Rich":         dict(key=345, facet=(0.38, 0.70, 0.22, 0.65), axes=(5, 9, 7, 8)),
    "Romantic":     dict(key=0,   facet=(0.85, 0.35, 0.45, 0.25), axes=(3, 6, 4, 6)),
    "Vital":        dict(key=20,  facet=(0.62, 0.95, 0.30, 0.45), axes=(9, 4, 3, 4)),
    "Earthy":       dict(key=35,  facet=(0.45, 0.45, 0.25, 0.55), axes=(4, 5, 5, 8)),
    "Friendly":     dict(key=60,  facet=(0.70, 0.80, 0.38, 0.40), axes=(6, 3, 2, 5)),
    "Soft":         dict(key=60,  facet=(0.86, 0.35, 0.45, 0.22), axes=(2, 5, 4, 6)),
    "Welcoming":    dict(key=90,  facet=(0.78, 0.65, 0.40, 0.35), axes=(5, 4, 3, 6)),
    "Moving":       dict(key=120, facet=(0.85, 0.90, 0.40, 0.40), axes=(8, 3, 3, 3)),
    "Elegant":      dict(key=120, facet=(0.90, 0.25, 0.48, 0.30), axes=(3, 8, 7, 8)),
    "Fresh":        dict(key=180, facet=(0.68, 0.75, 0.38, 0.40), axes=(7, 4, 3, 3)),
    "Traditional":  dict(key=190, facet=(0.40, 0.45, 0.25, 0.60), axes=(3, 6, 8, 9)),
    "Refreshing":   dict(key=210, facet=(0.68, 0.70, 0.40, 0.40), axes=(6, 4, 4, 4)),
    "Tropical":     dict(key=215, facet=(0.78, 0.80, 0.42, 0.35), axes=(8, 3, 2, 2)),
    "Classic":      dict(key=240, facet=(0.48, 0.70, 0.32, 0.55), axes=(4, 6, 7, 9)),
    "Dependable":   dict(key=245, facet=(0.35, 0.55, 0.28, 0.65), axes=(3, 6, 8, 8)),
    "Calm":         dict(key=255, facet=(0.80, 0.35, 0.45, 0.30), axes=(1, 5, 5, 6)),
    "Regal":        dict(key=270, facet=(0.35, 0.65, 0.25, 0.65), axes=(4, 9, 8, 8)),
    "Magical":      dict(key=295, facet=(0.48, 0.75, 0.35, 0.55), axes=(6, 6, 4, 4)),
    "Energetic":    dict(key=320, facet=(0.58, 0.95, 0.32, 0.45), axes=(9, 3, 2, 2)),
    "Subdued":      dict(key=320, facet=(0.78, 0.25, 0.42, 0.35), axes=(2, 6, 6, 7)),
    "Professional": dict(key=None, facet=(0.45, 0.15, 0.35, 0.60), axes=(3, 7, 9, 8)),
}
# brand-dna Q3 core energy and Q4 style layer -> moods, best first
ENERGY_MOODS = {
    "A": ["Friendly", "Welcoming", "Soft"],
    "B": ["Powerful", "Vital", "Rich"],
    "C": ["Professional", "Dependable", "Classic"],
    "D": ["Energetic", "Vital", "Moving"],
}
STYLE_MOODS = {
    "playful warmth": ["Friendly", "Tropical", "Vital"],
    "grounded warmth": ["Earthy", "Welcoming", "Traditional"],
    "blunt & unapologetic": ["Powerful", "Energetic"],
    "confident & premium": ["Rich", "Regal", "Elegant"],
    "data-first": ["Professional", "Dependable", "Refreshing"],
    "plain-spoken authority": ["Dependable", "Calm", "Fresh"],
    "hype & high-energy": ["Energetic", "Powerful", "Moving"],
    "inspirational": ["Moving", "Fresh", "Magical"],
}

# ---------- schemes ----------
# name -> partner offsets on the painter's wheel (degrees from the brand colour); the first fitting one is used.
SCHEMES = {
    "monochromatic": [],
    "analogous": [30, -30],
    "complementary": [180],
    "split complementary": [150, 210],
    "clash": [150, 210],
    "triad": [120, 240],
    "primary": "fixed:0,120,240",
    "secondary": "fixed:60,180,300",
    "neutral": [180],
    "achromatic": [],
}
PLAIN = {
    "monochromatic": "only lighter and darker steps of the brand colour: calm and very recognisable",
    "analogous": "the brand colour plus its neighbour on the colour wheel: easy on the eye",
    "complementary": "the brand colour plus its opposite: strong contrast, each colour makes the other look brighter",
    "split complementary": "the brand colour plus a colour next to its opposite: contrast that is softer than a true opposite",
    "clash": "the brand colour plus a colour beside its opposite, kept bright: brash and surprising",
    "triad": "the brand colour plus a colour a third of the way round the wheel: lively and balanced",
    "primary": "red, yellow and blue family: simple and bold",
    "secondary": "orange, green and violet family: fresh and uplifting",
    "neutral": "the partner colour greyed down: so soft it feels almost invisible",
    "achromatic": "the brand colour on black, white and greys only: clean and serious",
}


def scheme_fit(scheme, ax):
    """How well a scheme suits the 4 personality axes (higher is better)."""
    e, r, t, tm = ax
    s = 0.0
    if scheme in ("complementary", "clash", "triad", "primary", "secondary", "split complementary"):
        s += (e - 5) * 0.35
    if scheme in ("analogous", "monochromatic", "neutral", "achromatic"):
        s += (5 - e) * 0.35
    if scheme in ("monochromatic", "neutral", "achromatic"):
        s += (r - 5) * 0.4
    if scheme in ("triad", "analogous", "secondary", "primary"):
        s += (5 - t) * 0.25
    if scheme in ("complementary", "neutral", "achromatic"):
        s += (t - 5) * 0.2 + (tm - 5) * 0.2
    if scheme in ("split complementary", "clash"):
        s += (5 - tm) * 0.25
    if scheme == "clash":
        s -= max(0, r - 4) * 0.4  # brash: never for premium brands
    if scheme == "split complementary":
        s += 0.6  # the workbook: often more pleasing than a true complement
    return s


def moods_for(energy, style_layer, ax, primary_w):
    """Rank all 22 moods for this brand. Returns [(score, mood, why)]."""
    picked = {}
    for rank, letter in enumerate(energy or []):
        for i, m in enumerate(ENERGY_MOODS.get(letter.upper(), [])):
            picked[m] = picked.get(m, 0) + (3 - i) * (1 if rank == 0 else 0.6)
    for label in (style_layer or {}).values():
        for i, m in enumerate(STYLE_MOODS.get(str(label).strip().lower(), [])):
            picked[m] = picked.get(m, 0) + (3 - i)
    out = []
    for m, d in MOODS.items():
        why = []
        s = picked.get(m, 0)
        if s:
            why.append("fits the brand personality from brand-dna")
        near = 9 - sum(abs(a - b) for a, b in zip(ax, d["axes"])) / 4
        s += near * 0.5
        if d["key"] is not None:
            gap = wheel_gap(primary_w, d["key"])
            s += 2 if gap <= 30 else 1 if gap <= 60 else 0
            if gap <= 30:
                why.append("its key colour is the logo's colour family")
        out.append((round(s, 2), m, why))
    return sorted(out, reverse=True)


# ---------- building one option ----------

def measured(slot):
    return bool(re.match(r"(measured from|logo\b)", str((slot or {}).get("source", "")).strip().lower()))


def partner_hue(scheme, primary_w, mood_key, anchor_w):
    """Painter's-wheel position of the partner colour, or None for schemes without one."""
    offs = SCHEMES[scheme]
    if isinstance(offs, str):
        fixed = [int(x) for x in offs.split(":")[1].split(",")]
        if min(wheel_gap(primary_w, f) for f in fixed) > 20:
            return None  # the brand colour is not in this family
        rest = [f for f in fixed if wheel_gap(primary_w, f) > 20]
    else:
        rest = [(primary_w + o) % 360 for o in offs]
    if not rest:
        return None
    # pick the side closest to the logo's own dark colour (it is already in the brand), else to the mood's colour
    # when that colour is not the brand colour's own family
    target = anchor_w if anchor_w is not None else mood_key if mood_key is not None and wheel_gap(mood_key, primary_w) > 60 else None
    if target is None:
        return rest[0]
    return min(rest, key=lambda w: wheel_gap(w, target))


def build(palette, scheme, mood):
    p = palette["primary"]["hex"]
    pL, pC, pH = to_oklch(p)
    pw = to_wheel(pH)
    lp, cp, lift, deep = MOODS[mood]["facet"]
    df = palette.get("deep_foundation", {})
    anchor = to_wheel(to_oklch(df["hex"])[2]) if measured(df) and to_oklch(df["hex"])[1] > 0.012 else None
    out = {"primary": p}
    out["tint"] = palette["tint"]["hex"] if measured(palette.get("tint")) else from_oklch(min(0.95, pL + (1 - pL) * lift), pC * 0.75, pH)
    out["shade"] = palette["shade"]["hex"] if measured(palette.get("shade")) else from_oklch(max(0.18, pL * (1 - deep * 0.6)), pC * 0.85, pH)
    pw2 = partner_hue(scheme, pw, MOODS[mood]["key"], anchor)
    if measured(palette.get("complement")):
        out["complement"] = palette["complement"]["hex"]
    elif scheme == "monochromatic":
        out["complement"] = from_oklch(0.5 * (pL + (0.85 if lp > 0.6 else 0.3)), pC * 0.6, pH)
    elif scheme == "achromatic":
        out["complement"] = from_oklch(0.62 if lp > 0.6 else 0.42, 0.012, pH)
    elif pw2 is None:
        return None
    else:
        chroma = 0.26 * cp * (0.25 if scheme == "neutral" else 1.15 if scheme == "clash" else 1)
        out["complement"] = from_oklch(lp, chroma, from_wheel(pw2))
    warm = 20 < pH < 110
    tint_h = pH if warm else from_wheel(pw2) if pw2 is not None else pH
    out["temperature_neutral"] = palette["temperature_neutral"]["hex"] if measured(palette.get("temperature_neutral")) \
        else from_oklch(0.965, 0.012, tint_h)
    dark_h = from_wheel(pw2) if pw2 is not None and scheme not in ("achromatic",) else pH
    out["deep_foundation"] = df["hex"] if measured(df) else from_oklch(0.19, 0.035 if scheme != "achromatic" else 0.008, dark_h)
    return out, pw2


def checks(hexes, scheme):
    """List of (passed, plain words). Text pairs use the WCAG contrast numbers."""
    d, n, p, c = hexes["deep_foundation"], hexes["temperature_neutral"], hexes["primary"], hexes["complement"]
    out = [
        (contrast(d, n) >= 7, f"dark and light text colours read on each other ({contrast(d, n):.1f}:1, needs 7)"),
        (max(contrast(p, d), contrast(p, n)) >= 3, f"brand colour stands out on the dark or the light colour ({max(contrast(p, d), contrast(p, n)):.1f}:1, needs 3)"),
    ]
    if scheme not in ("monochromatic", "achromatic"):
        out.append((distance(p, c) >= 0.12, f"partner colour is clearly different from the brand colour (gap {distance(p, c):.2f}, needs 0.12)"))
        out.append((max(contrast(c, d), contrast(c, n)) >= 3, f"partner colour stands out on the dark or the light colour ({max(contrast(c, d), contrast(c, n)):.1f}:1, needs 3)"))
    close = [f"{a}/{b}" for i, a in enumerate(SLOTS) for b in SLOTS[i + 1:] if distance(hexes[a], hexes[b]) < 0.04]
    out.append((not close, "no two colours look nearly the same" if not close else f"nearly the same: {', '.join(close)}"))
    return out


def options(ctx, intake):
    pal = ctx["palette"]
    ax = tuple(ctx.get("personality_axes", {}).get(k, 5) for k in ("energy", "register", "tone", "time"))
    bp = (intake or {}).get("brand_personality", {})
    pw = to_wheel(to_oklch(pal["primary"]["hex"])[2])
    mood_rank = moods_for(bp.get("core_energy"), bp.get("style_layer"), ax, pw)
    logo_partner = measured(pal.get("complement"))
    cands = []
    for ms, mood, mwhy in mood_rank[:4]:
        for scheme in SCHEMES:
            if logo_partner and scheme not in ("complementary",):
                continue  # the logo already sets the partner colour: only neutrals and steps vary
            built = build(pal, scheme, mood)
            if not built:
                continue
            hexes, pw2 = built
            res = checks(hexes, scheme)
            if not all(ok for ok, _ in res):
                continue
            score = ms + scheme_fit(scheme, ax)
            if pw2 is not None and MOODS[mood]["key"] is not None:
                score += 1 if wheel_gap(pw2, MOODS[mood]["key"]) <= 30 else 0
            cands.append(dict(score=round(score, 2), mood=mood, scheme=scheme, hexes=hexes, mood_why=mwhy, checks=[w for _, w in res]))
    cands.sort(key=lambda c: -c["score"])
    top = []
    for c in cands:  # 3 options that really differ: no repeated scheme, partner colours clearly apart
        if any(c["scheme"] == t["scheme"] or distance(c["hexes"]["complement"], t["hexes"]["complement"]) < 0.08 for t in top):
            continue
        top.append(c)
        if len(top) == 3:
            break
    for i, c in enumerate(top, 1):
        c["option"] = i
        c["names"] = {s: colour_name(h) for s, h in c["hexes"].items()}
        c["reason"] = (f"{c['mood']} mood ({'; '.join(c['mood_why']) or 'closest to the personality scores'}), "
                       f"{c['scheme']} scheme: {PLAIN[c['scheme']]}.")
    return dict(moods=[m for _, m, _ in mood_rank[:4]], axes=ax, logo_partner=logo_partner, options=top)


# ---------- files ----------

def paths(ws):
    ws = Path(ws)
    sr = ws / "01-brand" / "style-references"
    return ws, sr / "_brand_context.json", sr / "_palette_options.json", sr / "_palette_options.html"


def read_intake(ws):
    for f in sorted((ws / "01-brand").glob("*-onboarding-intake.json")):
        return json.loads(f.read_text(encoding="utf-8"))
    return {}


def page(result, brand):
    rows = []
    for o in result["options"]:
        h = o["hexes"]
        sw = "".join(f'<div class="sw" style="background:{h[s]}"><b>{s.replace("_", " ")}</b><span>{o["names"][s]}<br>{h[s]}</span></div>' for s in SLOTS)
        mock = (f'<div class="mock" style="background:{h["deep_foundation"]};color:{h["temperature_neutral"]}">'
                f'<div class="bar" style="background:{h["primary"]}"></div><h3>Big idea, <span style="color:{h["primary"]}">said simply</span></h3>'
                f'<p>One line of body text in the light colour.</p><i style="background:{h["complement"]};color:{h["deep_foundation"]}">highlight</i>'
                f'<em style="background:{h["primary"]};color:{h["deep_foundation"] if contrast(h["primary"], h["deep_foundation"]) > contrast(h["primary"], h["temperature_neutral"]) else h["temperature_neutral"]}">Call to action</em></div>'
                f'<div class="mock" style="background:{h["temperature_neutral"]};color:{h["deep_foundation"]}">'
                f'<div class="bar" style="background:{h["complement"]}"></div><h3>Light version</h3><p>Same colours on the light base.</p>'
                f'<em style="background:{h["primary"]};color:{h["deep_foundation"] if contrast(h["primary"], h["deep_foundation"]) > contrast(h["primary"], h["temperature_neutral"]) else h["temperature_neutral"]}">Call to action</em></div>')
        ck = "".join(f"<li>{html.escape(c)}</li>" for c in o["checks"])
        rows.append(f'<section><h2>Option {o["option"]}{" (picked for now)" if o["option"] == 1 else ""}: {o["mood"]} + {o["scheme"]}</h2>'
                    f'<p>{html.escape(o["reason"])}</p><div class="sws">{sw}</div><div class="mocks">{mock}</div><ul>{ck}</ul></section>')
    note = ("The logo already has its own partner colour, so only the light, dark and step colours change between options."
            if result["logo_partner"] else "Only the logo's own colours are kept exactly; the other colours are worked out from them.")
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(brand)} palette options</title><style>
body{{font:15px/1.5 system-ui,sans-serif;margin:32px auto;max-width:1100px;padding:0 20px;color:#1e2633}}
section{{border:1px solid #e6e7eb;border-radius:14px;padding:20px;margin:18px 0}} h2{{margin:0 0 6px;font-size:19px}}
.sws{{display:grid;grid-template-columns:repeat(6,1fr);gap:8px;margin:12px 0}}
.sw{{border-radius:10px;height:110px;padding:8px;display:flex;flex-direction:column;justify-content:flex-end;font-size:12px;box-shadow:inset 0 0 0 1px #0001}}
.sw b,.sw span{{background:#fffd;border-radius:6px;padding:2px 6px;margin-top:3px;width:fit-content}}
.mocks{{display:grid;grid-template-columns:1fr 1fr;gap:12px}} .mock{{border-radius:12px;padding:22px;position:relative;min-height:150px}}
.mock h3{{margin:10px 0 4px;font-size:22px}} .mock .bar{{width:44px;height:6px;border-radius:3px}}
.mock i,.mock em{{display:inline-block;font-style:normal;padding:4px 10px;border-radius:999px;margin:8px 8px 0 0;font-weight:600}}
ul{{color:#626d7d;font-size:13px;margin:10px 0 0}}</style></head><body>
<h1>{html.escape(brand)}: palette options</h1><p>Moods that fit this brand: {", ".join(result["moods"])}. {note}
Option 1 is in use for now. To switch: <code>python scripts/harmony.py apply &lt;workspace&gt; --option 2</code>, then <code>python scripts/colour_choice.py apply &lt;workspace&gt;</code>.</p>
{"".join(rows) or "<p>No option passed every check.</p>"}</body></html>"""


def cmd_options(ws):
    ws, ctxf, optf, pagef = paths(ws)
    ctx = json.loads(ctxf.read_text(encoding="utf-8"))
    res = options(ctx, read_intake(ws))
    if not res["options"]:
        print("FAIL: no palette option passed every check; keep the current palette and tell the owner")
        return 1
    optf.write_text(json.dumps(res, indent=2), encoding="utf-8")
    pagef.write_text(page(res, ctx.get("brand", {}).get("name", ws.name)), encoding="utf-8")
    for o in res["options"]:
        print(f"Option {o['option']}: {o['mood']} + {o['scheme']} (score {o['score']}) " + " ".join(o["hexes"][s] for s in SLOTS))
    print(f"wrote {optf} and {pagef}")
    return 0


def cmd_apply(ws, n):
    ws, ctxf, optf, _ = paths(ws)
    ctx = json.loads(ctxf.read_text(encoding="utf-8"))
    res = json.loads(optf.read_text(encoding="utf-8"))
    o = next((x for x in res["options"] if x["option"] == n), None)
    if not o:
        print(f"FAIL: no option {n} in {optf}")
        return 1
    for s in SLOTS:
        slot = ctx["palette"].setdefault(s, {})
        if measured(slot):
            continue
        h = o["hexes"][s]
        slot.update(hex=h, rgb=[int(h[i:i + 2], 16) for i in (1, 3, 5)], name=o["names"][s].title(),
                    source=f"harmony: {o['scheme']} scheme, {o['mood']} mood (option {n})")
        slot.pop("full_six_hex", None)
        slot.pop("full_six_name", None)
    vd = ctx.setdefault("visual_defaults", {})
    vd.update(palette_harmony={"option": n, "mood": o["mood"], "scheme": o["scheme"], "reason": o["reason"]},
              palette_harmony_override=n != 1)
    ctxf.write_text(json.dumps(ctx, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"applied option {n}: {o['mood']} + {o['scheme']}. Now run: python scripts/colour_choice.py apply {ws}")
    return 0


def test():
    for h in WHEEL:  # the wheel maps both ways
        L, C, H = to_oklch(h)
        assert abs(from_wheel(to_wheel(H)) - H) % 360 < 0.5 or abs(from_wheel(to_wheel(H)) - H) % 360 > 359.5
    assert wheel_gap(to_wheel(to_oklch("#FE2712")[2]), to_wheel(to_oklch("#66B032")[2])) > 170  # red opposite green
    assert from_oklch(*to_oklch("#F94D19")).upper() == "#F94D19"
    pal = {s: {"hex": "#000000", "source": "derived"} for s in SLOTS}
    pal["primary"] = {"hex": "#F94D19", "source": "measured from logo"}
    pal["deep_foundation"] = {"hex": "#081414", "source": "measured from logo"}
    res = options({"palette": pal, "personality_axes": {"energy": 6, "register": 3, "tone": 3, "time": 4}},
                  {"brand_personality": {"core_energy": ["A"], "style_layer": {"A": "Playful warmth"}}})
    assert len(res["options"]) == 3, res
    for o in res["options"]:
        assert o["hexes"]["primary"] == "#F94D19" and o["hexes"]["deep_foundation"] == "#081414"  # logo kept
        assert all(re.fullmatch(r"#[0-9A-F]{6}", h) for h in o["hexes"].values())
    assert len({o["scheme"] for o in res["options"]}) == 3
    assert res["moods"][0] in ("Friendly", "Vital", "Tropical"), res["moods"]
    prem = options({"palette": pal, "personality_axes": {"energy": 2, "register": 9, "tone": 8, "time": 9}},
                   {"brand_personality": {"core_energy": ["B"], "style_layer": {"B": "Confident & premium"}}})
    assert prem["options"][0]["scheme"] in ("monochromatic", "neutral", "achromatic", "complementary"), prem["options"][0]
    assert "clash" not in [o["scheme"] for o in prem["options"]]
    print("PASS harmony self-check")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["test"]:
        sys.exit(test())
    if len(a) >= 2 and a[0] == "options":
        sys.exit(cmd_options(a[1]))
    if len(a) >= 2 and a[0] == "apply":
        n = int(a[a.index("--option") + 1]) if "--option" in a else 1
        sys.exit(cmd_apply(a[1], n))
    print(__doc__)
    sys.exit(2)
