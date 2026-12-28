"""Palettes for brand-visual Step 3 (owner, 2026-12-28): the owner's workbook gives the palettes, the customer decides which are
shown, the owner picks one.

  python harmony.py options <workspace>             build 5 palettes, write _palette_options.json + .html, change nothing else
  python harmony.py apply   <workspace> --option N  put the palette the owner picked into _brand_context.json (N is required)
  python harmony.py test                            self-check

How it works, in plain words:
- Every colour measured from the logo is kept exactly (its palette `source` starts with 'measured from' or 'logo').
- The workbook gives the colours: ten schemes on the painter's colour wheel (red opposite green, blue opposite orange) from the
  logo's main colour, and 22 moods (Powerful ... Professional), each with a key colour and how light, dark or bright it sits.
- `_palette_brief.json` (written from Brand DNA) says what the customer already connects with this business, what to avoid,
  which moods fit them and which jobs need a colour of their own. Extra colours are familiar ones plus at most one twist.
- A palette has 3 to 6 real colours: main, dark, light, and one more per job. All six slots are always written, because other
  skills read six; a slot without a colour of its own holds a lighter or darker step of a real one.
- Palettes that fail a contrast check, or look nearly the same as another, are dropped.
Run scripts/colour_choice.py apply after `apply`: it writes the colour jobs and shares.
"""
import html
import itertools
import json
import math
import re
import sys
from pathlib import Path

SLOTS = ("primary", "tint", "shade", "complement", "temperature_neutral", "deep_foundation")
WANT = 5  # palettes shown to the owner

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
    mod = ("pale" if C < 0.12 else "bright") if L > 0.88 else "light" if L > 0.75 else "deep" if L < 0.35 else "dark" if L < 0.5 else ""
    if C < 0.07 and mod != "pale":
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
    if scheme == "achromatic":
        s -= max(0, 7 - t)  # black, white and grey only suits formal brands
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


# ---------- the customer brief (written by the session from Brand DNA; decides which workbook palettes are shown) ----------

def check_brief(b):
    """Problems in _palette_brief.json, in plain words (empty list = fine)."""
    bad = []
    if not isinstance(b, dict):
        return ["the brief must be a JSON object"]
    moods = b.get("moods") or []
    if len(moods) < 5:
        bad.append("moods: give 5 to 8, best fit for the customer first")
    for m in moods:
        if m.get("mood") not in MOODS:
            bad.append(f"moods: {m.get('mood')!r} is not one of {', '.join(MOODS)}")
        if not m.get("why"):
            bad.append(f"moods: {m.get('mood')!r} needs a 'why' about the customer")
    if len({m.get("mood") for m in moods}) != len(moods):
        bad.append("moods: the same mood is listed twice")
    if not b.get("familiar"):
        bad.append("familiar: give at least one colour the customer already connects with this business")
    for x in b.get("avoid") or []:
        if x.get("hue") not in WHEEL_NAMES or not x.get("why"):
            bad.append(f"avoid: {x!r} needs a 'why' and a hue from {', '.join(WHEEL_NAMES)}")
    for key in ("familiar", "dark", "light"):
        for x in b.get(key) or []:
            if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(x.get("hex"))) or not x.get("name") or not x.get("thing"):
                bad.append(f"{key}: {x!r} needs a name, the real thing, and that thing's real colour as #RRGGBB")
            elif key == "familiar" and to_oklch(x["hex"])[1] < 0.03:
                bad.append(f"familiar: {x['name']!r} is a grey, black or white; put it under dark or light")
            elif key == "familiar" and any(wheel_gap(thing_w(x), hue_w(a["hue"])) < 20 for a in b.get("avoid") or [] if a.get("hue") in WHEEL_NAMES):
                bad.append(f"familiar: {x['name']!r} is in a colour family listed under avoid")
    if not isinstance(b.get("jobs"), list) or len(b["jobs"]) > 3:
        bad.append("jobs: a list of 0 to 3 jobs that need a colour of their own, most important first")
    return bad


def hue_w(name):
    return WHEEL_NAMES.index(name) * 30


def thing_w(x):
    return to_wheel(to_oklch(x["hex"])[2])


# ---------- building one palette ----------
EXTRA_SLOTS = ("complement", "tint", "shade")  # where a 4th, 5th and 6th colour can sit


def measured(slot):
    return bool(re.match(r"(measured from|logo\b)", str((slot or {}).get("source", "")).strip().lower()))


def scheme_hues(scheme, anchor_w, mood):
    """Wheel positions the workbook gives for this scheme and mood: the scheme's partners, then the mood's key colour."""
    offs = SCHEMES[scheme]
    if isinstance(offs, str):
        fixed = [int(x) for x in offs.split(":")[1].split(",")]
        partners = [f for f in fixed if wheel_gap(anchor_w, f) > 20]
        if len(partners) == len(fixed):
            return []  # the brand colour is not in this family
    else:
        partners = [(anchor_w + o) % 360 for o in offs]
    key = MOODS[mood]["key"]
    if partners and scheme != "neutral" and key is not None:
        partners.append(key)
    return partners


def extras_for(scheme, anchor_w, mood, brief, taken):
    """Hues allowed as extra colours: [{w, familiar, name, thing}]. A hue near a familiar one becomes that familiar colour;
    any other is the unexpected one ('twist'). Avoided hues and hues the logo already has are dropped."""
    out = []
    for w in scheme_hues(scheme, anchor_w, mood):
        near = min(brief["familiar"], key=lambda f: wheel_gap(w, thing_w(f)))
        gap = wheel_gap(w, thing_w(near))
        fam = gap <= 30
        if fam:
            w = thing_w(near)
        elif gap < 40 or any(wheel_gap(w, t) < 40 for t in taken) or scheme == "neutral":
            continue  # a twist must be a real surprise: not a neighbour of a familiar or logo colour, not a greyed one
        if any(wheel_gap(w, hue_w(a["hue"])) < 20 for a in brief.get("avoid") or []) or any(wheel_gap(w, t) < 25 for t in taken) \
                or any(wheel_gap(w, x["w"]) < 25 for x in out):
            continue
        out.append(real_thing(near) if fam else dict(w=w, familiar=False))
    return out


def real_thing(f):
    return dict(w=thing_w(f), familiar=True, name=f["name"], thing=f["thing"], hex=f["hex"])


def extra_colour(x, slot, mood, quiet):
    """The colour of an extra: the real thing's own colour (or the workbook hue's own, for a twist), nudged toward the mood."""
    lp, cp, _, _ = MOODS[mood]["facet"]
    own = x.get("hex") or WHEEL[round(x["w"] / 30) % 12]
    L, C, H = to_oklch(own)
    # a familiar thing keeps most of its own colour; a twist takes more of the mood, so an earthy brand gets no neon
    L, C = 0.7 * L + 0.3 * lp, C * ((0.6 + 0.4 * cp) if x["familiar"] else (0.3 + 0.7 * cp)) * quiet
    if 60 <= x["w"] <= 150:
        L = max(L, to_oklch(own)[0] - 0.08)  # yellows and limes look sour when darkened
    if slot == "tint":
        L, C = max(0.80, L), C * 0.75
    if slot == "shade":
        L = min(0.42, L)
    return from_oklch(L, C, H if x["familiar"] else from_wheel(x["w"]))


def build(pal, scheme, mood, placed, brief, turn):
    """placed: {slot: extra}. Returns all six slots; a slot with no colour of its own holds a step of a real colour."""
    p = pal["primary"]["hex"]
    pL, pC, pH = to_oklch(p)
    lp, cp, lift, deep = MOODS[mood]["facet"]
    grey = scheme == "achromatic"
    out = {"primary": p}
    out["tint"] = from_oklch(min(0.95, pL + (1 - pL) * lift), pC * 0.75, pH) if pL > 0.3 else from_oklch(0.55, pC, pH)
    out["shade"] = from_oklch(max(0.18, pL * (1 - deep * 0.6)), pC * 0.85, pH)
    out["complement"] = from_oklch(0.62 if lp > 0.6 else 0.42, 0.012, pH) if grey \
        else from_oklch(0.5 * (pL + (0.85 if lp > 0.6 else 0.3)), pC * 0.6, pH)
    quiet = 0.25 if scheme == "neutral" else 1.15 if scheme == "clash" else 1
    for slot, x in placed.items():
        out[slot] = extra_colour(x, slot, mood, quiet)
    def world(key, fallback):
        things = brief.get(key) or []
        return to_oklch(things[turn % len(things)]["hex"])[2] if things else fallback
    first = next(iter(placed.values()), None)
    out["temperature_neutral"] = from_oklch(0.965, 0.003 if grey else 0.008 + 0.02 * cp, world("light", from_wheel(first["w"]) if first else pH))
    # the dark base must not look like a black logo (go lighter) or like the darker step of a navy-type logo (go deeper)
    dark_L = 0.27 if pL < 0.2 else 0.12 if pL < 0.35 else 0.26 - 0.12 * deep
    out["deep_foundation"] = from_oklch(dark_L, 0.006 if grey else 0.035, world("dark", from_wheel(first["w"]) if first else pH))
    for s in SLOTS:
        if measured(pal.get(s)):
            out[s] = pal[s]["hex"]
    return out


def readable(a, *grounds):
    return max(contrast(a, g) for g in grounds)


def checks(hexes, own):
    """List of (passed, plain words). own = the extra slots that hold a real colour. Text pairs use the WCAG contrast numbers."""
    d, n, p = hexes["deep_foundation"], hexes["temperature_neutral"], hexes["primary"]
    out = [
        (contrast(d, n) >= 7, f"dark and light text colours read on each other ({contrast(d, n):.1f}:1, needs 7)"),
        (readable(p, d, n) >= 3, f"brand colour stands out on the dark or the light colour ({readable(p, d, n):.1f}:1, needs 3)"),
    ]
    for s in own:
        h = hexes[s]
        got, need = {"tint": (contrast(h, d), 4.5), "shade": (contrast(h, n), 4.5)}.get(s, (readable(h, d, n), 3))
        out.append((got >= need, f"{colour_name(h)} can be read ({got:.1f}:1, needs {need})"))
        out.append((distance(p, h) >= 0.12, f"{colour_name(h)} is clearly different from the brand colour"))
    if "shade" in own and to_oklch(p)[1] >= 0.05:  # reel pages blend primary into shade
        mid = rgb_hex([(a + b) / 2 for a, b in zip(hex_rgb(p), hex_rgb(hexes["shade"]))])
        out.append((to_oklch(mid)[1] >= 0.06, "the brand colour blends into the deep colour without turning muddy"))
    close = [f"{a}/{b}" for i, a in enumerate(SLOTS) for b in SLOTS[i + 1:] if distance(hexes[a], hexes[b]) < 0.04]
    out.append((not close, "no two colours look nearly the same" if not close else f"nearly the same: {', '.join(close)}"))
    return out


def differs(a, b):
    """True when two palettes are clearly different at a glance, not one colour nudged."""
    if a["hue_set"] == b["hue_set"]:
        return False
    gaps = sorted((distance(a["hexes"][s], b["hexes"][s]) for s in SLOTS if s != "primary"), reverse=True)
    return gaps[0] + gaps[1] >= 0.2


def options(ctx, intake, brief):
    pal = ctx["palette"]
    ax = tuple(ctx.get("personality_axes", {}).get(k, 5) for k in ("energy", "register", "tone", "time"))
    bp = (intake or {}).get("brand_personality", {})
    _, pC, pH = to_oklch(pal["primary"]["hex"])
    colourful = pC >= 0.03
    # a black, grey or white logo has no hue: the workbook's schemes are then built from the first familiar colour
    anchor = to_wheel(pH) if colourful else thing_w(brief["familiar"][0])
    logo_own = [s for s in EXTRA_SLOTS if measured(pal.get(s))]
    free = [s for s in EXTRA_SLOTS if s not in logo_own]
    taken = [to_wheel(to_oklch(pal[s]["hex"])[2]) for s in ["primary"] + logo_own if to_oklch(pal[s]["hex"])[1] >= 0.03]
    jobs = brief["jobs"]
    personality = {m: s for s, m, _ in moods_for(bp.get("core_energy"), bp.get("style_layer"), ax, anchor)}
    # the customer's moods lead; the personality's best moods only fill in when fewer than 5 of those give a usable palette
    asked = [(m["mood"], m["why"], 4 - 0.4 * i) for i, m in enumerate(brief["moods"])]
    spare = [(m, "close to the brand's personality", 0) for m in sorted(personality, key=lambda m: -personality[m]) if m not in {a[0] for a in asked}]
    cands = []
    for turn, (mood, why, pts) in enumerate(asked + spare[:4]):
        for scheme in SCHEMES:
            hues = extras_for(scheme, anchor, mood, brief, taken)
            if not colourful and SCHEMES[scheme]:
                hues = [real_thing(brief["familiar"][0])] + \
                       [h for h in hues if wheel_gap(h["w"], anchor) >= 25]
            for k in range(0, min(3, len(jobs), len(free), len(hues)) + 1):
                if k == 0 and scheme not in ("monochromatic", "achromatic"):
                    continue  # no extra colour is only honest for the two schemes that have none
                for combo in itertools.combinations(hues, k):
                    twists = sum(not x["familiar"] for x in combo)
                    if twists > 1:
                        continue  # familiar with ONE twist
                    for slots in itertools.permutations(free, k):
                        placed = dict(zip(slots, combo))
                        if k and "complement" in free and "complement" not in placed:
                            continue  # the first extra colour always takes the accent place
                        if "shade" in placed and 45 < placed["shade"]["w"] < 165:
                            continue  # orange, amber, yellow and lime turn to mud when they are made this dark
                        if k == 2 and "shade" in slots and "tint" in slots:
                            continue
                        hexes = build(pal, scheme, mood, placed, brief, turn)
                        res = checks(hexes, logo_own + list(placed))
                        if not all(ok for ok, _ in res):
                            continue
                        first = placed.get("complement")
                        score = pts + 0.15 * scheme_fit(scheme, ax) + 0.1 * personality[mood] + 0.3 * (k - twists) \
                            + 1.2 * twists + (0.4 if first and not first["familiar"] else 0)
                        cands.append(dict(score=round(score, 2), mood=mood, mood_why=why, scheme=scheme, hexes=hexes, placed=placed, turn=turn, asked=turn < len(asked),
                                          size=3 + len(logo_own) + k, hue_set=sorted(x["w"] for x in combo), checks=[w for _, w in res]))
    cands.sort(key=lambda c: -c["score"])
    top = []
    # varied first, then looser, and the customer's moods before the fill-ins; 'clearly different' is never relaxed
    accent = lambda c: colour_name(c["hexes"]["complement"]).split()[-1] if c["size"] > 3 else None
    for own_mood, per_scheme, per_size, per_accent in ((True, 1, 2, 1), (True, 2, 3, 1), (True, 9, 9, 1), (False, 9, 9, 1), (True, 9, 9, 9), (False, 9, 9, 9)):
        for c in [c for c in cands if c["asked"] or not own_mood]:
            if len(top) == WANT:
                break
            if any(c["mood"] == t["mood"] or not differs(c, t) for t in top) or sum(c["scheme"] == t["scheme"] for t in top) >= per_scheme \
                    or sum(c["size"] == t["size"] for t in top) >= per_size or sum(accent(c) == accent(t) for t in top) >= per_accent:
                continue
            top.append(c)
    top.sort(key=lambda c: -c["score"])
    return dict(moods=[c["mood"] for c in top], axes=ax, options=[finish(c, i, pal, brief, logo_own) for i, c in enumerate(top, 1)])


def finish(c, number, pal, brief, logo_own):
    """Names, one-line reasons and jobs for every colour of a chosen palette."""
    h, placed = c["hexes"], c["placed"]
    names, why, jobs = {}, {}, {}
    order = [s for s in EXTRA_SLOTS if s in placed]
    for s in SLOTS:
        names[s] = colour_name(h[s]).capitalize()
        if measured(pal.get(s)):
            names[s], why[s] = pal[s].get("name") or names[s], "from the logo, kept exactly"
        elif s in placed:
            x, L = placed[s], to_oklch(h[s])[0]
            jobs[s] = brief["jobs"][order.index(s)]
            if x["familiar"]:
                names[s] = ("Pale " if L > 0.85 else "Deep " if L < 0.42 else "") + x["name"]
                why[s] = f"familiar: {x['thing']}"
            else:
                why[s] = "the twist: unexpected here, so people remember it"
        elif s in ("temperature_neutral", "deep_foundation"):
            things = brief.get("light" if s == "temperature_neutral" else "dark") or []
            if things and c["scheme"] != "achromatic":
                x = things[c["turn"] % len(things)]
                names[s], why[s] = x["name"], x["thing"]
            else:
                why[s] = "a quiet light base" if s == "temperature_neutral" else "a quiet dark base"
        else:
            why[s] = "a step of another colour, not a colour of its own"
    real = ["primary", "deep_foundation", "temperature_neutral"] + [s for s in EXTRA_SLOTS if s in placed or s in logo_own]
    return dict(option=number, mood=c["mood"], scheme=c["scheme"], score=c["score"], hexes=h, names=names, why=why, jobs=jobs, real=real,
                has_twist=any(not x["familiar"] for x in placed.values()), mood_why=[c["mood_why"]], checks=c["checks"],
                reason=f"{c['mood']}: {c['mood_why']}. {c['scheme'].capitalize()} scheme: {PLAIN[c['scheme']]}.")


# ---------- files ----------

def paths(ws):
    ws = Path(ws)
    sr = ws / "01-brand" / "style-references"
    return ws, sr / "_brand_context.json", sr / "_palette_options.json", sr / "_palette_options.html"


def read_intake(ws):
    for f in sorted((ws / "01-brand").glob("*-onboarding-intake.json")):
        return json.loads(f.read_text(encoding="utf-8"))
    return {}


def logo_file(ws, ctx, intake):
    named = [(ctx.get("asset_paths") or {}).get("logo"), (intake.get("visual_assets") or {}).get("logo_path")]
    found = [ws / n for n in named if n and (ws / n).is_file()]
    for d in ("00-client-files/logo", "00-client-files", "logo"):
        found += sorted(f for f in (ws / d).glob("*") if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".svg"))
    return found[0].resolve().as_uri() if found else None


def page(result, brand, logo):
    e, rows = html.escape, []
    label = {"primary": "Main", "deep_foundation": "Dark", "temperature_neutral": "Light"}
    for o in result["options"]:
        h, real = o["hexes"], o["real"]
        d, n, p = h["deep_foundation"], h["temperature_neutral"], h["primary"]
        on = lambda bg: d if contrast(bg, d) > contrast(bg, n) else n
        sw = "".join(f'<div class="sw"><i style="background:{h[s]}"></i><b>{e(o["names"][s])}</b><small>{label.get(s, "Extra")} · {h[s]}</small>'
                     f'<p>{e(o["why"][s])}{"<br><u>Job:</u> " + e(o["jobs"][s]) if s in o["jobs"] else ""}</p></div>' for s in real)
        acc = h["complement"] if "complement" in real else None
        def frame(bg, ink, word, shape):
            pills = "".join(f'<span style="background:{h[s]};color:{on(h[s])}">{e(o["jobs"].get(s, "Label"))}</span>' for s in ("complement", "tint") if s in real and h[s] != bg)
            foot = h["shade"] if "shade" in real else p if bg != p else d
            blob = f'<i class="blob" style="background:{shape}"></i>' if shape else ""
            return (f'<div class="fr" style="background:{bg};color:{ink}">{blob}<div class="pills">{pills}</div>'
                    f'<h3>One big idea, <em style="color:{word if contrast(word, bg) >= 3 else ink}">said simply</em></h3><p>A short line that explains it.</p>'
                    f'<div class="foot" style="background:{foot};color:{on(foot)}">{e(o["jobs"].get("shade", "Message us today"))}</div></div>')
        light = frame(n, d, p, h["tint"] if "tint" in real else acc)
        dark = frame(d, n, acc or p, p)
        third = frame(acc, on(acc), on(acc), n) if acc else frame(p, on(p), on(p), n)
        rows.append(f'<section><h2><span class="no">{o["option"]}</span>{o["mood"]} <small>{len(real)} colours</small></h2><p class="why">{e(o["reason"])}</p>'
                    f'<div class="row"><div class="sws">{sw}</div><div class="frs">{light}{dark}{third}</div></div></section>')
    head = f'<img src="{e(logo)}" alt="logo">' if logo else ""
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(brand)}: choose a palette</title><style>
*{{box-sizing:border-box}} body{{font:15px/1.45 system-ui,sans-serif;margin:0 auto;max-width:1240px;padding:28px 20px;color:#1c1f24;background:#fff}}
header{{display:flex;gap:18px;align-items:center}} header img{{height:72px;max-width:220px;object-fit:contain}} h1{{font-size:26px;margin:0}} header p{{margin:4px 0 0;color:#555}}
section{{border-top:1px solid #ddd;padding:22px 0}} h2{{margin:0;font-size:22px;display:flex;gap:10px;align-items:center}} h2 small{{font-weight:400;font-size:14px;color:#666}}
.no{{background:#1c1f24;color:#fff;border-radius:8px;min-width:34px;height:34px;display:grid;place-items:center;font-size:18px}} .why{{margin:6px 0 14px;color:#444}}
.row{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.25fr);gap:24px}} .sws{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;align-content:start}}
.sw i{{display:block;height:74px;border-radius:10px;border:1px solid #0002}} .sw b{{display:block;margin-top:6px;line-height:1.2}} .sw small{{color:#666;font-size:12px}} .sw p{{margin:3px 0 0;font-size:12.5px;color:#444}} .sw u{{text-decoration:none;font-weight:600}}
.frs{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}} .fr>*{{position:relative}} .fr .blob{{position:absolute;width:54%;aspect-ratio:1;border-radius:50%;right:-14%;top:7%}} .fr{{position:relative;aspect-ratio:3/4;border-radius:12px;padding:16px;display:flex;flex-direction:column;border:1px solid #0002;overflow:hidden}}
.fr h3{{font-size:23px;line-height:1.1;margin:auto 0 4px}} .fr em{{font-style:normal}} .fr p{{margin:0;font-size:13px}} .pills{{display:flex;flex-wrap:wrap;gap:5px}} .pills span{{font-size:11px;font-weight:600;border-radius:99px;padding:3px 9px}}
.foot{{margin:12px -16px -16px;padding:11px 16px;font-weight:600;font-size:13px}} @media(max-width:820px){{.row{{grid-template-columns:1fr}}}}</style></head><body>
<header>{head}<div><h1>{e(brand)}: choose a palette</h1><p>Reply with a number. The logo colours are the same in every palette and never change.</p></div></header>
{"".join(rows)}</body></html>"""


def cmd_options(ws):
    ws, ctxf, optf, pagef = paths(ws)
    ctx = json.loads(ctxf.read_text(encoding="utf-8"))
    brieff = ctxf.parent / "_palette_brief.json"
    if not brieff.exists():
        print(f"FAIL: {brieff} is missing. Write it first from Brand DNA (references/logo-palette.md, 'Customer brief')")
        return 2
    brief = json.loads(brieff.read_text(encoding="utf-8"))
    bad = check_brief(brief)
    if bad:
        print("FAIL: _palette_brief.json\n  " + "\n  ".join(bad))
        return 2
    intake = read_intake(ws)
    res = options(ctx, intake, brief)
    if not res["options"]:
        print("FAIL: no palette passed every check; widen 'familiar' or shorten 'avoid' in the brief and run again")
        return 1
    optf.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    pagef.write_text(page(res, ctx.get("brand", {}).get("name", ws.name), logo_file(ws, ctx, intake)), encoding="utf-8")
    for o in res["options"]:
        print(f"Palette {o['option']}: {o['mood']} ({len(o['real'])} colours, {o['scheme']}) " + " ".join(f"{o['names'][s]} {o['hexes'][s]};" for s in o["real"]))
    if len(res["options"]) < WANT:
        print(f"NOTE: only {len(res['options'])} clearly different palettes; add moods or familiar colours to the brief for more")
    print(f"wrote {optf} and {pagef}\nSTOP: show the page and wait for the owner's number")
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
        for k in ("job", "why", "full_six_hex", "full_six_name"):
            slot.pop(k, None)
        if s in o.get("why", {}):
            slot["why"] = o["why"][s]
        if s in o.get("jobs", {}):
            slot["job"] = o["jobs"][s]
        if measured(slot):
            continue
        h = o["hexes"][s]
        slot.update(hex=h, rgb=[int(h[i:i + 2], 16) for i in (1, 3, 5)], name=o["names"][s],
                    source=f"harmony: {o['scheme']} scheme, {o['mood']} mood (option {n})")
    vd = ctx.setdefault("visual_defaults", {})
    vd.update(palette_harmony={"option": n, "mood": o["mood"], "scheme": o["scheme"], "reason": o["reason"]}, palette_harmony_override=True)
    if "real" in o:  # the picked palette also settles how many colours the brand uses
        vd["palette_harmony"]["colours"] = len(o["real"])
        vd.update(palette_model="core_and_shades" if len(o["real"]) == 3 else "full_six", palette_model_override=True)
    ctxf.write_text(json.dumps(ctx, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"applied option {n}: {o['mood']} + {o['scheme']}. Now run: python scripts/colour_choice.py apply {ws}")
    return 0


def test():
    for h in WHEEL:  # the wheel maps both ways
        L, C, H = to_oklch(h)
        assert abs(from_wheel(to_wheel(H)) - H) % 360 < 0.5 or abs(from_wheel(to_wheel(H)) - H) % 360 > 359.5
    assert wheel_gap(to_wheel(to_oklch("#FE2712")[2]), to_wheel(to_oklch("#66B032")[2])) > 170  # red opposite green
    assert from_oklch(*to_oklch("#F94D19")).upper() == "#F94D19"
    brief = {"moods": [{"mood": m, "why": "x"} for m in ("Calm", "Fresh", "Dependable", "Welcoming", "Professional", "Refreshing")],
             "familiar": [{"hex": "#6FBF73", "name": "Mint", "thing": "mint"}, {"hex": "#2F8F9D", "name": "Scrubs", "thing": "scrubs"}],
             "avoid": [{"hue": "red", "why": "blood"}], "jobs": ["offer tag", "tip label", "footer"]}
    assert check_brief(brief) == []
    assert check_brief({"moods": [], "familiar": [], "jobs": []}) and check_brief(dict(brief, avoid=[{"hue": "teal", "why": "x"}]))
    ax = {"energy": 3, "register": 6, "tone": 6, "time": 6}
    # every kind of logo: one colour, dark + light also measured, two accents, black, dark navy, yellow
    logos = [{"primary": "#1E6FD9"}, {"primary": "#F94D19", "deep_foundation": "#081414", "temperature_neutral": "#F4F1EE"},
             {"primary": "#1E6FD9", "complement": "#F5A300"}, {"primary": "#000000"}, {"primary": "#14213D"}, {"primary": "#FFC800"}]
    for logo in logos:
        for jobs in ([], brief["jobs"][:1], brief["jobs"]):
            pal = {s: {"hex": logo.get(s, "#000000"), "source": "measured from logo" if s in logo else "derived"} for s in SLOTS}
            os_ = options({"palette": pal, "personality_axes": ax}, {}, dict(brief, jobs=jobs))["options"]
            assert os_, (logo, jobs)
            if jobs:
                assert len(os_) == WANT, (logo, jobs, len(os_))
            for o in os_:
                assert all(o["hexes"][s] == h for s, h in logo.items()), "a logo colour changed"
                assert 3 <= len(o["real"]) <= 6 and len(o["jobs"]) <= len(jobs)
                assert sum("twist" in w for w in o["why"].values()) <= 1
                for s in o["jobs"]:
                    assert wheel_gap(to_wheel(to_oklch(o["hexes"][s])[2]), 0) > 15, "an avoided colour was used"
    print("PASS harmony self-check")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["test"]:
        sys.exit(test())
    if len(a) >= 2 and a[0] == "options":
        sys.exit(cmd_options(a[1]))
    if len(a) >= 4 and a[0] == "apply" and "--option" in a:
        sys.exit(cmd_apply(a[1], int(a[a.index("--option") + 1])))
    print(__doc__)
    sys.exit(2)
