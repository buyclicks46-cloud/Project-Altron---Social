"""Palettes for brand-visual Step 3 (owner, 2026-12-29): six fixed seats, five named schemes, the owner picks one.

  python harmony.py options <workspace>             build 5 palettes, write _palette_options.json + .html, change nothing else
  python harmony.py apply   <workspace> --option N  put the palette the owner picked into _brand_context.json (N is required)
  python harmony.py test                            self-check

How it works, in plain words:
- Every palette has six seats: main, second, third, soft surface, light base, dark base. They live in the six palette slots
  other skills already read (SEAT_SLOT below).
- Logo colours (palette `source` starts with 'measured from' or 'logo') sit first and never change. The scheme fills the rest.
- The schemes are the owner's sheet, on the painter's colour wheel (red opposite green, blue opposite orange).
- The brand personality ranks the schemes. `_palette_brief.json` names real things from the customer's world: their colour
  wins, then a designer-made shade, then the plain wheel colour.
- Supporting colours are kept about equally strong, except in Clash. Every palette is checked for text and look-alikes.
- Each colour also gets a `family`: highlight, soft, base, shadow, deep. These are for light and shadow, not extra colours.
Run scripts/colour_choice.py apply after `apply`: it writes the colour jobs, shares and text pairs.
"""
import functools
import html
import itertools
import json
import math
import random
import re
import sys
import tempfile
from pathlib import Path

SLOTS = ("primary", "tint", "shade", "complement", "temperature_neutral", "deep_foundation")
SEATS = ("main", "second", "third", "surface", "light", "dark")
SEAT_SLOT = dict(main="primary", second="complement", third="shade", surface="tint", light="temperature_neutral", dark="deep_foundation")
LABEL = dict(main="Main", second="Second", third="Third", surface="Soft surface", light="Light base", dark="Dark base")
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


@functools.lru_cache(None)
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


# ---------- schemes ----------
# hue offsets from the main colour on the painter's wheel (owner's scheme sheet)
OFFS = {"analogous": (30, 330), "clash": (150,), "complementary": (180,), "split complementary": (150, 210), "triad": (120, 240)}
PLAIN = {
    "monochromatic": "One colour in lighter and darker steps. Calm, and very easy to recognise.",
    "achromatic": "Black, white and greys around the logo colour. Clean and serious.",
    "neutral": "Soft, greyed-down colours. Quiet, almost invisible.",
    "analogous": "Neighbours on the colour wheel. Easy on the eye.",
    "clash": "A colour from beside the opposite, kept bright. Loud and surprising.",
    "complementary": "The direct opposite. Each colour makes the other look stronger.",
    "split complementary": "The two colours either side of the opposite. Strong, but softer than a true opposite.",
    "triad": "Three colours evenly spaced on the wheel. Lively and balanced."}
def scheme_fit(scheme, ax):
    """How well a scheme suits the 4 personality axes (higher is better)."""
    e, r, t, tm = ax
    s = 0.0
    if scheme in ("complementary", "clash", "triad", "split complementary"):
        s += (e - 5) * 0.35
    if scheme in ("analogous", "monochromatic", "neutral", "achromatic"):
        s += (5 - e) * 0.35
    if scheme in ("monochromatic", "neutral", "achromatic"):
        s += (r - 5) * 0.4
    if scheme in ("triad", "analogous"):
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


# figma.com/resource-library/color-combinations, read 2026-12-29: single shades are borrowed, never a whole palette
IDEAS = {
 "calm": "6A89A7 BDDDFC 88BDF2 636B2F BAC095 D4DE95 505081 8686AC 68BA7F A2574F BF7587 BDB96A E491A6 845763 A8DCAB 519755 DBAAA7 BE91BE 808034 A47DAB 82AB7D FFD3AC FFB5AB E39A7B DBB06B D47E30 8D5A2B DCA1A1 996666 8E4585 C75F71 F0B8B8 A2AE9D 9988A1 174D38 245F73 733E24 E8D59E D9BBB0 CBBD93 80775C 5C8DC5 AD9E90 878672 D6B588 705E46 895129 AD7A32 A5A58D C2B280 98A869 A35E47 6F4E37 B3EBF2 85D1DB B6F2D1 90D5FF 57B9FF 77B1D4 517891 6E632E ABBEED A3A3CC 5C5C99 B5C7EB A4A5F5 8E70CF 7FCFA8 558B71 81D8D0 D99E82 D7D982 AE82D9 CCA25A 00674F 73E6CB 3EBB9E 00ADAD FFDBBB BADDFF 496580 01796F ADD8E6 93C572 89CFF0 B2AC88 4B6E48 6395EE 90B8D6 88CFA8 93B1B5 4F7C82 D4AF37 BDB76B CE8946 E35336 F4A460 A0522D",
 "lively": "4CBB17 48872B CD1C18 FFA896 9B1313 C05800 713600 9400D3 ED80E9 E673AC 469110 E68057 993A8B FF8DA1 FF9CE9 AD56C4 92E4BA 90C67F FF857A 692475 FFBF00 CFB53B D47E30 FFE566 B3B347 FFC067 66C4FF F2CF7E FF7900 80EF80 BADBA2 42D674 F2B949 EDD377 F27430 FF8559 FFB578 E65447 CF5376 FFB343 4272FF FF7E42 007EFF 2400FF BE5103 FFCE1B 069494 B7410E FF69B4 B298E7 B8E3E9 F5B8D5 FC6C85 DE811D 5B8040 FF6B00 5200FF 00AEFF 00DE94 38A711 F23598 A835F2 FF4D4D 4DFFBC FFA900 ED2100 E88A38 960016 BF00AC FD3DB5 FFB8DC FB6A2C 8C1946 FF46A2 EE4B2B FF8243 FCE883 0047AB 82C8E5 50C878 0F52BA 9966CC FFC107 F9E076 228B22 85DECB DB9A39 B37E2E 4FE0CB 00BF33 FFFC30 DAA520 2E6F40 71AA34 4F7942 FDB813 A52A2A 8E0A1E FFEB3B F88379 E35336"}
IDEAS = {k: ["#" + x for x in v.split()] for k, v in IDEAS.items()}


# ---------- light and shadow ----------
FAMILY = ("highlight", "soft", "base", "shadow", "deep")


def kind(h):
    L, C, _ = to_oklch(h)
    if L < 0.3 and C < 0.06: return "dark"
    if L > 0.92 and C < 0.05: return "light"
    return "grey" if C < 0.03 else "hue"


def family(h):
    """highlight, soft light, the colour, shadow, deep shadow. Lights lean to sunlight, shadows to the cool side
    (yellow and orange shadows lean to red-brown, because leaning to blue turns them olive)."""
    L, C, H = to_oklch(h)
    turn = lambda to, by: H + max(-by, min(by, (to - H + 180) % 360 - 180))
    dusk = 35 if 45 < H < 120 else 265
    grey = C < 0.03
    up = lambda k: L + max(0, 0.975 - L) * k
    return [from_oklch(up(.72), C * (1 if grey else .5), turn(100, 14)), from_oklch(up(.36), C * (1 if grey else .85), turn(100, 8)), h,
            from_oklch(L * .74, C * .92, turn(dusk, 12)), from_oklch(L * .48, C * .72, turn(dusk, 22))]


def text_on(bg, pal):
    best = max(pal, key=lambda h: contrast(h, bg))
    return best if contrast(best, bg) >= 4.5 else max(("#FFFFFF", "#000000"), key=lambda h: contrast(h, bg))


# ---------- building one palette ----------
def thing_w(x):
    return to_wheel(to_oklch(x["hex"])[2])


def triad_name(w):
    # Primary means real red, yellow and blue; Secondary real orange, green and violet; anything between is a tertiary triad
    d = w % 120
    return "Primary" if min(d, 120 - d) <= 10 else "Secondary" if abs(d - 60) <= 10 else "Tertiary triad"


def far(h, have):
    return min((distance(h, x) for x in have), default=9)


def shade(w, have, ax, familiar, strength=1.0):
    """A good shade of the hue at wheel position w. The customer's real things first, then a designer-made shade, then the wheel."""
    for f in familiar:
        if wheel_gap(thing_w(f), w) <= 20 and far(f["hex"], have) >= 0.11:
            return f["hex"].upper(), f"real thing: {f['thing']}"
    aimC, aimL = strength * (0.075 + 0.0125 * ax[0]), 0.66 - 0.014 * (ax[1] - 5)
    pool = [h for h in IDEAS["lively" if ax[0] >= 5 else "calm"] if to_oklch(h)[1] >= 0.045 and wheel_gap(to_wheel(to_oklch(h)[2]), w) <= 9 and far(h, have) >= 0.12]
    miss = lambda h: 3 * abs(to_oklch(h)[1] - aimC) + abs(to_oklch(h)[0] - aimL) + 0.015 * wheel_gap(to_wheel(to_oklch(h)[2]), w)
    if pool and miss(min(pool, key=miss)) < 0.35:
        return min(pool, key=miss), "a designer-made shade of this colour"
    H = from_wheel(w); low = 0.66 if 60 < H < 130 else 0.38  # yellow and lime turn to mud when dark
    ls = [low + i * (0.9 - low) / 9 for i in range(10)]
    L = max(ls, key=lambda l: min(0.12, far(from_oklch(l, aimC, H), have)) - 0.05 * abs(l - aimL))
    return from_oklch(L, aimC, H), "from the colour wheel"


def step(base, have, C_mul, ls):
    """A lighter or darker step of base that differs from every colour already seated."""
    _, C, H = to_oklch(base)
    opts = [from_oklch(l, C * C_mul, H) for l in ls]
    return next((h for h in opts if far(h, have) >= 0.10), max(opts, key=lambda h: far(h, have)))


def third_from_pair(scheme, w1, w2):
    """Both logo hues must be in the scheme. Returns (how far off they are, wheel position of the missing hue or None)."""
    members, best = (0,) + OFFS[scheme], (999, None)
    for a, b in itertools.permutations(members, 2):
        diff = ((w2 - w1) - (b - a) + 180) % 360 - 180
        left = [m for m in members if m not in (a, b)]
        if abs(diff) < best[0]:
            best = (abs(diff), (w1 + diff / 2 - a + left[0]) % 360 if left else None)
    return best


def even(h, ref, have):
    """Bring a supporting colour's strength near its partner's (within 1.4 times), so one never shouts while the other is dull."""
    L, C, H = to_oklch(h)
    r = max(0.06, to_oklch(ref)[1])
    new = from_oklch(L, max(r / 1.4, min(r * 1.4, C)), H)
    return new if far(new, have) >= 0.08 else h


def build(logo, ax, scheme, familiar=(), lead=0, dark=(), light=()):
    """Six seats. The logo sits first and is never changed; the scheme fills the seats it leaves empty."""
    s, why, off = dict.fromkeys(SEATS), {}, 0
    extra = []
    for h in map(str.upper, logo):
        k = kind(h)
        if k in ("dark", "light") and not s[k]: s[k] = h
        else: extra.append(h)
    extra.sort(key=lambda h: kind(h) != "hue")  # real colours take the first seats; greys come after
    calm = lambda h: to_oklch(h)[0] >= 0.65 and to_oklch(h)[1] < 0.06
    left_out = [h for h in extra[3:] if not calm(h)] + [h for h in extra[3:] if calm(h)][1:]  # six seats hold 3 logo colours + its black and white
    extra = extra[:3] + [h for h in extra[3:] if h not in left_out]
    hues = [h for h in extra if kind(h) == "hue"]
    if lead:  # another logo colour leads: same colours, different one in the main seat
        lead %= len(hues); hues = hues[lead:] + hues[:lead]; extra[:len(hues)] = hues
    if not hues: extra = [None] + extra  # a black, white or grey logo: seat 1 is chosen, not measured
    for seat, h in zip(SEATS[:4], extra): s[seat] = h
    for seat in SEATS:
        if s[seat]: why[seat] = "from the logo, never changed"
    seated = lambda: [h for h in s.values() if h]
    def put(seat, h, reason):
        if not s[seat]: s[seat], why[seat] = h, reason
    grey = scheme == "achromatic"
    if not hues:
        if grey: put("main", step("#808080", seated(), 0, (.55, .45, .65, .75)), "a grey: this scheme has no colour")
        else: put("main", familiar[0]["hex"].upper(), f"real thing: {familiar[0]['thing']}")
    main = s["main"]; L, C, H = to_oklch(main); w = to_wheel(H)
    # bases before the extra colours, so those are chosen to stand apart from them
    warm = H < 115 or H > 330
    hue = 85 if warm else H
    c = 0.0 if grey else 1.0
    def base(seat, things, ls, chroma, h0, gap, plain):
        x = things[0] if things and not grey else None  # a real thing gives the base its warmth and its name
        put(seat, max([from_oklch(l, c * chroma, to_oklch(x["hex"])[2] if x else h0) for l in ls], key=lambda h: min(gap, far(h, seated()))),
            f"real thing: {x['thing']}" if x else plain)
    base("light", light, (.97, .985, .93, .88), .014, hue, .07, "paper, space, text on dark")
    base("dark", dark, (.2, .13, .26), .032, H, .10, "night background, main text")
    need = [x for x in ("second", "third") if not s[x]]
    full = not need  # the logo (colours or greys) already fills seats 1 to 3
    if scheme in OFFS:
        if len(hues) == 1 or not hues: targets = [(w + o) % 360 for o in OFFS[scheme]]
        elif len(hues) == 2:
            off, t = third_from_pair(scheme, to_wheel(to_oklch(hues[0])[2]), to_wheel(to_oklch(hues[1])[2]))
            if off > 30:  # the pair is not in this pattern: count from the main colour, on the side away from the second one
                w2 = to_wheel(to_oklch(hues[1])[2]); t = max(((w + o) % 360 for o in OFFS[scheme]), key=lambda x: wheel_gap(x, w2))
            targets = [t] if t is not None else []
        else: targets = []
        for seat, t in zip(need, targets):
            h, r = shade(t, seated(), ax, familiar, 1.25 if scheme == "clash" else 1.0); put(seat, h, r)
        for seat in need: put(seat, step(main, seated(), .7, (.80, .42, .88, .55, .7, .34)), "a step of the main colour, so no extra hue")
        if scheme != "clash" and "third" in need and "second" in need:  # clash is meant to be uneven
            s["third"] = even(s["third"], s["second"], [h for k, h in s.items() if h and k != "third"])
    elif scheme == "monochromatic":
        put("second", step(main, seated(), .85, (.40, .78, .5, .32, .88, .62)), "a deep step of the main colour")
        put("third", step(main, seated(), .7, (.80, .55, .88, .42, .7, .34)), "a light step of the main colour")
    elif grey:
        put("second", step("#808080", seated(), 0, (.42, .5, .34, .6, .7)), "a dark grey"); put("third", step("#808080", seated(), 0, (.70, .62, .78, .54, .46)), "a light grey")
    elif scheme == "neutral":
        a = from_oklch(.5, max(.03, min(.055, C * .35)), H); b = from_oklch(.6, .05, from_wheel(w + 180))
        put("second", step(a, seated(), 1, (.52, .42, .62, .72, .34)), "the main colour, greyed with its opposite")
        put("third", step(b, seated(), 1, (.74, .64, .54, .82, .44)), "the opposite, greyed with the main colour")
    # surface: pale version of what the scheme added; with a full logo the scheme shows itself here
    if full and scheme in OFFS: src = from_oklch(.7, .12, from_wheel(w + OFFS[scheme][-1]))
    else: src = main if scheme == "monochromatic" else s["third"] if scheme in ("split complementary", "triad") else s["second"]
    if scheme in OFFS and len(hues) == 2 and not full: src = s["third"]
    _, sc, sh = to_oklch(src); sc = 0 if grey else max(.02, min(.055, sc * .4))
    opts = [from_oklch(l, sc, sh) for l in ((.79, .73, .84, .88, .65) if full and scheme in ("analogous", "clash", "neutral") else (.88, .84, .91, .79, .73, .65))]
    put("surface", next((h for h in opts if far(h, seated()) >= .06), max(opts, key=lambda h: far(h, seated()))), "calm areas: cards, panels, backdrops")
    return dict(scheme=scheme, name=triad_name(w) if scheme == "triad" and len(hues) < 2 else "Triad" if scheme == "triad" else scheme.capitalize(), seats=s, why=why, off=off, hues=len(hues), full=full, left_out=left_out)


def five(logo, ax, familiar=(), avoid=(), dark=(), light=()):
    """The five schemes that suit the logo and the personality best, best first, all clearly different; and the names left out."""
    make = lambda scheme, k=0: dict(build(logo, ax, scheme, familiar, k, dark, light), lead=k)
    logo_w = [to_wheel(to_oklch(h)[2]) for h in logo if kind(h) == "hue"]
    def unwanted(p):
        """A colour family this customer dislikes was added (the logo's own colours are never blamed)."""
        for x, strong in (("second", .06), ("third", .06), ("surface", .03)):
            _, C, H = to_oklch(p["seats"][x]); w = to_wheel(H)
            if C > strong and "logo" not in p["why"][x] and not any(wheel_gap(w, l) < 15 for l in logo_w) \
                    and any(wheel_gap(w, hue_w(a["hue"])) < 30 for a in avoid):  # the whole family: avoiding blue also drops cyan
                return True
        return False
    diff = lambda a, b: max(distance(a["seats"][x], b["seats"][x]) for x in SEATS)
    every, out = [], []
    for scheme in PLAIN:
        p = make(scheme)
        score = scheme_fit(scheme, ax) - min(p["off"], 60) / 20
        if scheme == "achromatic" and not p["hues"]:
            score -= 3  # a black logo with only greys leaves the brand no colour at all
        score += 0.7 * sum(p["why"][x].startswith("real thing") for x in ("second", "third"))  # colours from the customer's own world rank higher
        every += [dict(q, score=score) for q in (make(scheme, k) for k in range(max(1, p["hues"]))) if not unwanted(q)]
    every.sort(key=lambda p: (-p["score"], p["lead"]))
    names = list(dict.fromkeys(p["scheme"] for p in every))
    # clearly different first; only when that gives fewer than 5, accept a smaller (still visible) difference
    for need in (.08, .05):
        for scheme in names:
            if len(out) == WANT or scheme in {o["scheme"] for o in out}:
                continue
            mine = [p for p in every if p["scheme"] == scheme]
            if mine[0]["full"]:  # with 3 logo colours the lead colour takes turns
                mine.sort(key=lambda p: (sum(o["lead"] == p["lead"] for o in out), p["lead"]))
            out += [p for p in mine if all(diff(p, o) >= need for o in out)][:1]
    if len(out) < WANT:  # an early choice can block a fifth: try every mix, best scores first
        def pick(chosen, start):
            if len(chosen) == WANT:
                return chosen
            for i in range(start, len(every)):
                e = every[i]
                if all(e["scheme"] != c["scheme"] and diff(e, c) >= .05 for c in chosen):
                    got = pick(chosen + [e], i + 1)
                    if got:
                        return got
        out = pick([], 0) or out
    return out, [s.capitalize() for s in PLAIN if s not in {o["scheme"] for o in out}]


def problems(p, logo):
    """Everything wrong with a palette, in plain words (empty = fine)."""
    s, bad = p["seats"], []
    if any(h.upper() not in s.values() and h.upper() not in p["left_out"] for h in logo):
        bad.append("a logo colour is missing or changed")
    ours = [x for x in SEATS if "logo" not in p["why"][x]]
    if any(distance(s[a], s[b]) < .05 for a, b in itertools.combinations(SEATS, 2) if a in ours or b in ours):
        bad.append("two seats look nearly the same")
    if contrast(s["light"], s["dark"]) < 7:
        bad.append("light and dark text do not read on each other")
    if any(contrast(h, text_on(h, list(s.values()))) < 4.5 for h in s.values()):
        bad.append("a colour has no readable text")
    return bad


# ---------- the customer brief (written by the session from Brand DNA) ----------

def hue_w(name):
    return WHEEL_NAMES.index(name) * 30


def check_brief(b):
    """Problems in _palette_brief.json, in plain words (empty list = fine)."""
    if not isinstance(b, dict):
        return ["the brief must be a JSON object"]
    bad = []
    if len(b.get("familiar") or []) < 3:
        bad.append("familiar: give at least 3 real things the customer connects with this business, in different colour families")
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
    return bad


def measured(slot):
    return bool(re.match(r"(measured from|logo\b)", str((slot or {}).get("source", "")).strip().lower()))


def logo_colours(pal):
    """{hex: name} of every colour measured from the logo, main colour first."""
    order = ("primary", "complement", "shade", "tint", "temperature_neutral", "deep_foundation")
    return {pal[s]["hex"].upper(): pal[s].get("name") for s in order if measured(pal.get(s))}


def options(ctx, brief):
    logo = logo_colours(ctx["palette"])
    ax = tuple(ctx.get("personality_axes", {}).get(k, 5) for k in ("energy", "register", "tone", "time"))
    pals, dropped = five(list(logo), ax, brief["familiar"], brief.get("avoid") or [], brief.get("dark") or [], brief.get("light") or [])
    things = {f"real thing: {x['thing']}": x["name"] for k in ("familiar", "dark", "light") for x in brief.get(k) or []}
    out = []
    for i, p in enumerate((p for p in pals if not problems(p, list(logo))), 1):
        s, by = p["seats"], {SEAT_SLOT[x]: x for x in SEATS}
        notes = [PLAIN[p["scheme"]]]
        if p["full"]:
            notes.append("The logo already fills the three colour seats, so the scheme sets only the soft surface.")
        elif p["hues"] == 2:
            notes.append("The logo has two colours, so the scheme name describes what is added.")
        if p["lead"]:
            notes.append("Here another logo colour leads.")
        # `mood` repeats the scheme name: the dashboard sync reads that key
        out.append(dict(option=i, scheme=p["name"], mood=p["name"], reason=" ".join(notes),
                        hexes={k: s[by[k]] for k in SLOTS}, seats={k: by[k] for k in SLOTS},
                        names={k: logo.get(s[by[k]]) or things.get(p["why"][by[k]]) or colour_name(s[by[k]]).capitalize() for k in SLOTS},
                        why={k: p["why"][by[k]] for k in SLOTS}))
    return dict(axes=ax, options=out, not_shown=dropped, left_out=pals[0]["left_out"] if pals else [])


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


def poster(s, dark, uid):
    """Sample poster using all six seats."""
    f = {k: family(v) for k, v in s.items()}; defs = []
    def lin(k, i, a, b, c):
        defs.append(f'<linearGradient id="{uid}{i}" x1="0" x2="1" y1="0" y2="1"><stop offset="0" stop-color="{f[k][a]}"/><stop offset=".45" stop-color="{f[k][b]}"/><stop offset="1" stop-color="{f[k][c]}"/></linearGradient>'); return f"url(#{uid}{i})"
    def ball(k, i):
        defs.append(f'<radialGradient id="{uid}{i}" cx="34%" cy="28%" r="78%">' + "".join(f'<stop offset="{o}%" stop-color="{x}"/>' for o, x in zip((0, 28, 58, 84, 100), f[k])) + "</radialGradient>"); return f"url(#{uid}{i})"
    wall = s["dark"] if dark else s["light"]; ink = s["light"] if dark else s["dark"]
    arch = lin("second", "a", 3, 3, 4) if dark else lin("surface", "a", 1, 2, 2)
    defs.append(f'<filter id="{uid}s" x="-50%" y="-200%" width="200%" height="500%"><feGaussianBlur stdDeviation="5"/></filter>')
    floor = f'<ellipse cx="108" cy="216" rx="78" ry="8" fill="{s["dark"] if dark else f["main"][4]}" opacity=".45" filter="url(#{uid}s)"/>'
    under = f'<ellipse cx="104" cy="179" rx="36" ry="5" fill="{f["second"][4]}" opacity=".7" filter="url(#{uid}s)"/>'
    pod = "surface" if dark else "second"
    body = f'''<rect width="200" height="250" fill="{wall}"/>
<path d="M44 214V130a58 58 0 0 1 116 0v84z" fill="{arch}"/>{floor}<rect x="34" y="178" width="140" height="36" rx="5" fill="{lin(pod,'p',1,2,3)}"/>{under}
<circle cx="102" cy="138" r="41" fill="{ball('main','m')}"/><circle cx="152" cy="163" r="16" fill="{ball('third','t')}"/>
<text x="14" y="31" font-size="21" font-weight="800" fill="{ink}">One big idea</text><text x="14" y="48" font-size="11" fill="{ink}">A short line that explains it</text>
<rect x="14" y="222" width="76" height="20" rx="10" fill="{s['main']}"/><text x="52" y="236" font-size="10" font-weight="700" text-anchor="middle" fill="{text_on(s['main'], list(s.values()))}">Message us</text>'''
    return f'''<svg viewBox="0 0 200 250" role="img" aria-label="sample poster, {'dark' if dark else 'light'} version"><defs>{"".join(defs)}</defs>{body}</svg>'''


def page(result, brand, logo):
    e, rows = html.escape, []
    for o in result["options"]:
        s = {o["seats"][k]: o["hexes"][k] for k in SLOTS}
        slot = {x: SEAT_SLOT[x] for x in SEATS}
        seats = "".join(f'<li><b style="background:{s[x]};color:{text_on(s[x], list(s.values()))}">{s[x]}</b><span class="fam">{"".join(f"<i style=background:{c}></i>" for c in family(s[x]))}</span>'
                        f'<strong>{LABEL[x]}</strong><em>{e(o["names"][slot[x]])}</em><small>{e(o["why"][slot[x]])}</small></li>' for x in SEATS)
        def cell(bg, ink):
            c = contrast(s[bg], s[ink])
            word = "Aa" if c >= 4.5 else "A" if c >= 3 else ""
            return f'<td style="background:{s[bg]};color:{s[ink]}">{f"<span class={chr(98) + chr(105) + chr(103)}>{word}</span>" if word == "A" else word}</td>'
        chart = "".join(f'<tr><th>{LABEL[bg]}</th>{"".join(cell(bg, ink) for ink in SEATS)}</tr>' for bg in SEATS)
        n = o["option"]
        rows.append(f'<article><h2><span class="no">{n}</span>{e(o["scheme"])}{" <mark>best fit</mark>" if n == 1 else ""}</h2><p>{e(o["reason"])}</p>'
                    f'<div class="row"><div class="posters">{poster(s, False, f"l{n}")}{poster(s, True, f"d{n}")}</div><ul>{seats}</ul></div>'
                    f'<details><summary>Which colours go together</summary><p>Rows are backgrounds, columns are text. Aa: fine for any text. Large A: big headlines only. Empty: do not use.</p>'
                    f'<div class="scroll"><table><tr><th></th>{"".join(f"<th>{LABEL[x]}</th>" for x in SEATS)}</tr>{chart}</table></div></details></article>')
    head = f'<img src="{e(logo)}" alt="logo">' if logo else ""
    hidden = f'<p><b>Not shown:</b> {e(", ".join(result["not_shown"]))}. They fit this logo and personality least, look too close to one above, or need a colour this customer dislikes.</p>' if result["not_shown"] else ""
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(brand)}: choose a palette</title><style>
*{{box-sizing:border-box}} body{{font:16px/1.5 system-ui,sans-serif;margin:0 auto;max-width:1140px;padding:28px 16px;color:#1b1b1b;background:#fff}}
header{{display:flex;gap:18px;align-items:center;margin-bottom:20px}} header img{{height:72px;max-width:220px;object-fit:contain}} h1{{font-size:28px;margin:0}} header p{{margin:4px 0 0}}
article{{border-top:1px solid #bbb;padding:18px 0 24px}} h2{{margin:0;font-size:22px;display:flex;gap:10px;align-items:center}} article p{{margin:4px 0 12px}}
.no{{background:#1b1b1b;color:#fff;border-radius:6px;min-width:34px;height:34px;display:grid;place-items:center;font-size:18px}} mark{{background:#1b1b1b;color:#fff;font-size:13px;padding:2px 8px;border-radius:4px}}
.row{{display:flex;gap:20px;flex-wrap:wrap}} .posters{{display:flex;gap:10px}} .posters svg{{width:176px;border:1px solid #ddd}} ul{{list-style:none;margin:0;padding:0;flex:1 1 560px;display:grid;grid-template-columns:repeat(6,minmax(88px,1fr));gap:8px}}
li{{font-size:13px;line-height:1.35}} li>b{{display:flex;align-items:end;height:92px;padding:6px;border:1px solid #ddd;font-weight:600}} .fam{{display:flex;height:16px;margin:3px 0 6px}} .fam i{{flex:1}} li strong,li em,li small{{display:block}} li em{{font-style:normal}} li small{{font-size:12px;color:#555}}
summary{{cursor:pointer;margin-top:14px;font-weight:600}} .scroll{{overflow-x:auto}} table{{border-collapse:collapse;font-size:13px}} th{{padding:4px 8px;text-align:left}} td{{width:84px;height:40px;text-align:center;font-weight:600;border:1px solid #ddd}} .big{{font-size:24px;font-weight:800}}
@media(max-width:640px){{ul{{grid-template-columns:repeat(3,1fr);flex-basis:100%}} .posters svg{{width:46%}}}}</style></head><body>
<header>{head}<div><h1>{e(brand)}: choose a palette</h1><p>Reply with a number. The logo colours never change. The strip under each colour is its light and shadow.</p></div></header>
{"".join(rows)}{hidden}</body></html>"""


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
    if not any(measured(x) for x in ctx["palette"].values()):
        print("FAIL: no palette slot is marked 'measured from logo'. Read the logo first (Step 2A) and mark its colours")
        return 2
    intake = read_intake(ws)
    res = options(ctx, brief)
    if not res["options"]:
        print("FAIL: no palette passed every check; shorten 'avoid' in the brief and run again")
        return 1
    optf.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    pagef.write_text(page(res, ctx.get("brand", {}).get("name", ws.name), logo_file(ws, ctx, intake)), encoding="utf-8")
    for o in res["options"]:
        print(f"Palette {o['option']}: {o['scheme']} " + " ".join(f"{LABEL[x]} {o['names'][SEAT_SLOT[x]]} {o['hexes'][SEAT_SLOT[x]]};" for x in SEATS))
    if len(res["options"]) < WANT:
        print(f"NOTE: only {len(res['options'])} clearly different palettes. Say so; shorten 'avoid' if it is long, else show what there is")
    if res["left_out"]:
        print(f"NOTE: the logo has more than three colours. These stay in the logo only: {', '.join(res['left_out'])}")
    print(f"wrote {optf} and {pagef}\nSTOP: show the page and wait for the owner's number")
    return 0


def cmd_apply(ws, n):
    ws, ctxf, optf, _ = paths(ws)
    ctx = json.loads(ctxf.read_text(encoding="utf-8"))
    res = json.loads(optf.read_text(encoding="utf-8"))
    o = next((x for x in res["options"] if x["option"] == n), None)
    if not o or "seats" not in o:
        print(f"FAIL: no option {n} in {optf}, or the file is from before the six seats: run options again")
        return 1
    if any(h not in o["hexes"].values() and h not in res["left_out"] for h in logo_colours(ctx["palette"])):
        print("FAIL: the logo colours changed since these palettes were made: run options again")
        return 1
    for s in SLOTS:
        slot, h = ctx["palette"].setdefault(s, {}), o["hexes"][s]
        for k in ("job", "full_six_hex", "full_six_name"):
            slot.pop(k, None)
        slot.update(hex=h, rgb=[int(h[i:i + 2], 16) for i in (1, 3, 5)], name=o["names"][s], seat=o["seats"][s], why=o["why"][s],
                    family=dict(zip(FAMILY, family(h))),
                    source="measured from logo" if "from the logo" in o["why"][s] else f"harmony: {o['scheme']} scheme (option {n})")
    ctx.setdefault("visual_defaults", {}).update(
        palette_harmony={"option": n, "scheme": o["scheme"], "reason": o["reason"], "colours": 6}, palette_harmony_override=True,
        palette_model="six_seats", palette_model_override=True)
    ctxf.write_text(json.dumps(ctx, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"applied option {n}: {o['scheme']}. Now run: python scripts/colour_choice.py apply {ws}")
    return 0


def test():
    for h in WHEEL:  # the wheel maps both ways
        H = to_oklch(h)[2]
        assert abs(from_wheel(to_wheel(H)) - H) % 360 < 0.5 or abs(from_wheel(to_wheel(H)) - H) % 360 > 359.5
    assert from_oklch(*to_oklch("#F94D19")) == "#F94D19"
    # the owner's scheme sheet: orange -> blue-green + blue-violet; red-orange -> yellow-green + blue-violet
    at = lambda name, k: [WHEEL_NAMES[(hue_w(name) + o) % 360 // 30] for o in OFFS[k]]
    assert at("orange", "split complementary") == ["teal", "indigo"] and at("red-orange", "triad") == ["lime", "indigo"]
    assert (triad_name(0), triad_name(60), triad_name(30)) == ("Primary", "Secondary", "Tertiary triad")
    thing = lambda h, n: {"hex": h, "name": n, "thing": n.lower()}
    brief = {"familiar": [thing("#8CCFB0", "Mint"), thing("#3E9AA3", "Scrubs"), thing("#E8B48A", "Warm Skin")],
             "avoid": [{"hue": "red", "why": "blood"}], "light": [thing("#F4F1EA", "Cotton")]}
    assert check_brief(brief) == [] and check_brief({"familiar": []}) and check_brief(dict(brief, avoid=[{"hue": "teal", "why": "x"}]))
    rnd, few = random.Random(5), 0
    for i in range(300):  # any logo: 1 to 3 colours, black, white, grey and navy included
        logo = ["#%06X" % rnd.randrange(1 << 24) for _ in range(1 + i % 3)]
        if i % 6 == 0:
            logo[0] = rnd.choice(("#000000", "#FFFFFF", "#808080", "#FFFF00", "#0A1A3F"))
        out, _ = five(logo, tuple(rnd.randint(0, 10) for _ in range(4)), brief["familiar"])
        few += len(out) < WANT
        assert len(out) >= 4, (logo, [p["name"] for p in out])
        for p in out:
            assert not problems(p, logo), (logo, p["name"], problems(p, logo))
            for h in p["seats"].values():  # families run from light to dark
                ls = [to_oklch(x)[0] for x in family(h)]
                assert all(b <= a + .004 for a, b in zip(ls, ls[1:])), h
    assert few <= 3, few
    assert "#00AA55" in build(["#D7261E", "#FFC21A", "#1F6FD0", "#00AA55"], (5,) * 4, "triad", brief["familiar"])["left_out"]
    for p in five(["#1F6FD0"], (2, 5, 6, 7), brief["familiar"], brief["avoid"])[0]:
        for x in ("second", "third"):
            _, C, H = to_oklch(p["seats"][x])
            assert C <= .06 or wheel_gap(to_wheel(H), 0) >= 30, "an avoided colour was used"
        c2, c3 = (to_oklch(p["seats"][x])[1] for x in ("second", "third"))
        if p["scheme"] in ("analogous", "complementary", "split complementary", "triad"):
            assert max(c2, c3) / min(c2, c3) < 1.5, ("supporting colours are not equally strong", p["name"], c2, c3)
    with tempfile.TemporaryDirectory() as d:  # options -> apply -> colour_choice, as the skill runs it
        import colour_choice
        ws, f, _, _ = paths(d)
        f.parent.mkdir(parents=True)
        pal = {s: {"hex": "#777777", "source": "guess"} for s in SLOTS}
        pal["primary"] = {"hex": "#F94D19", "name": "Flame", "source": "measured from logo"}
        pal["deep_foundation"] = {"hex": "#081414", "name": "Night", "source": "measured from logo"}
        f.write_text(json.dumps({"brand": {"name": "T", "category": "software"}, "palette": pal, "personality_axes": dict(energy=6, register=3, tone=3, time=4)}), encoding="utf-8")
        (f.parent / "_palette_brief.json").write_text(json.dumps(brief), encoding="utf-8")
        assert cmd_options(d) == 0 and cmd_apply(d, 2) == 0 and cmd_apply(d, 9) == 1
        assert colour_choice.main(["apply", d]) == 0 and colour_choice.main(["check", d]) == 0
        ctx = json.loads(f.read_text(encoding="utf-8"))
        assert ctx["palette"]["primary"]["hex"] == "#F94D19" and ctx["palette"]["primary"]["name"] == "Flame" and ctx["palette"]["deep_foundation"]["hex"] == "#081414"
        assert ctx["visual_defaults"]["palette_model"] == "six_seats" and ctx["palette"]["shade"]["seat"] == "third"
        assert cmd_options(d) == 0  # running it again finds the same logo colours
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
