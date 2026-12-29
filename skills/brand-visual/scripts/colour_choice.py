"""Colour option A/B/C and colour strength for a brand, plus the six colour jobs (owner-approved 2026-11-28).

  python colour_choice.py choose <workspace> [--real-thing yes|no] [--model M] [--logo-accents N]   print the choice, write nothing
  python colour_choice.py apply  <workspace> [--real-thing yes|no] [--model M] [--logo-accents N]   write it into _brand_context.json
  python colour_choice.py check  <workspace>                         verify the file matches (exit 1 if not)
  python colour_choice.py test                                       self-check

A = brand world (designed scene lit in brand colours) · B = photo kept true · C = painted (drawing).
Palette model six_seats (owner, 2026-12-29; every palette picked since then): main, second, third, soft surface, light and dark
base. harmony.py apply sets it; there the shade slot is the third colour, and shadows come from each colour's `family`.
Older brands (owner, 2026-11-30): core_and_shades = 3 core colours (brand colour, dark, light) plus lighter and darker
steps of the brand colour, no fourth hue · full_six = 3 core + 3 highlights all in use.
--model is the owner's or client's pick (saved as an override); without it the logo decides: one accent colour in the
logo -> core_and_shades, two or more -> full_six. Under core_and_shades the complement slot becomes a step of the base
colour (no fourth hue; its own colour is kept and comes back under full_six). Also writes each colour's share of the canvas and brand_ruleset.text_on
(which text colours read on each colour and gradient, measured contrast).
The same job words are in every designer's references/color-control.md; change them together.
"""
import colorsys
import json
import re
import sys
from pathlib import Path

SLOTS = ("primary", "tint", "shade", "complement", "temperature_neutral", "deep_foundation")
JOBS = {  # slot: (A, B, C). Column A is the owner's table, word for word.
    "primary": ("Subject rim lighting, typography, overlays", "Headline band, call-to-action shape", "Main shapes of the drawing, headline"),
    "tint": ("Highlight zones, secondary glow elements", "Rings, chips and label shapes", "Light areas of the drawing"),
    "shade": ("Background neutral wash, deep shadow zones", "Footer bar, shadows of primary shapes", "Shadows in the drawing"),
    "complement": ("Atmospheric accent, secondary lighting", "Accent shape, labels, highlight word", "Accent shapes, highlight word"),
    "temperature_neutral": ("Environment mid-tones, negative space fills", "Paper ground, text on dark fills", "Paper and highlights"),
    "deep_foundation": ("Canvas background base, environmental shadow depth", "Rule lines, text on light fills", "Outlines and darkest areas"),
}
SEAT_JOBS = {  # six_seats: two slots hold another kind of colour, so their jobs differ
    "tint": ("Soft backdrop, haze and quiet panels", "Cards, panels and calm areas behind text", "Large quiet areas of the drawing"),
    "shade": ("One small accent: an object, a light or a tag", "Small accent shape, tag or icon", "Small accent shapes"),
}
# shortcut: category words are the fallback when the onboarding answer is missing; add words when a brand lands on "ask".
REAL = ("travel", "food", "restaurant", "real estate", "health", "clinic", "fitness", "apparel", "fashion", "luxury", "beauty",
        "jewel", "commerce", "education", "hospitality", "hotel", "salon", "construction", "manufactur")
NOT_REAL = ("saas", "software", "tech", "consult", "agency", "finance", "legal")
DRAWN = {"illustration", "line drawing", "flat vector", "blueprint drawing", "vintage print"}


def brand_option(real_thing, category, picture_styles):
    """(option or None, reason). real_thing: True/False from the owner, else None. picture_styles: one tag set per reference."""
    if real_thing is None:
        c = (category or "").lower()
        if any(w in c for w in REAL):
            real_thing, why = True, f"category '{category}'"
        elif any(w in c for w in NOT_REAL):
            real_thing, why = False, f"category '{category}'"
        else:
            return None, f"category '{category}' not recognised: ask the owner whether customers must see the real thing"
    else:
        why = "owner's answer"
    if real_thing:
        return "B", f"customers must see the real thing ({why})"
    drawn = sum(bool(s & DRAWN) for s in picture_styles)
    note = f"{drawn} of {len(picture_styles)} references are drawings" if picture_styles else "no picture table, drawings not counted"
    return ("C" if drawn * 2 > len(picture_styles) else "A"), f"no real thing to show ({why}); {note}"


def strength(ax):
    bright = 0.12 if ax["energy"] <= 3 else 0.45 if ax["energy"] >= 8 else 0.25
    restrained = ax["register"] >= 7
    return {"bright_share": round(bright / 2, 3) if restrained else bright,
            "mood": "dark and neutral" if restrained else "open and friendly",
            "shapes": "straight" if ax["tone"] >= 6 else "curves",
            "fill": "flat" if ax["time"] >= 6 else "gradients allowed"}


MODELS = ("core_and_shades", "full_six", "six_seats")
# share of the canvas per colour, dark-base brand; a light-base brand swaps deep_foundation and temperature_neutral.
# full_six follows the 100 / 40 / 10 rule: accent about 40% of the base's area, each highlight about 10%.
SHARES = {
    "core_and_shades": {"deep_foundation": 0.62, "temperature_neutral": 0.22, "primary": 0.12, "tint": 0.02, "shade": 0.02, "complement": 0.0},
    "full_six": {"deep_foundation": 0.54, "primary": 0.22, "temperature_neutral": 0.08, "tint": 0.05, "shade": 0.05, "complement": 0.06},
    "six_seats": {"deep_foundation": 0.48, "tint": 0.14, "temperature_neutral": 0.10, "primary": 0.17, "complement": 0.08, "shade": 0.03},  # about 60 calm, 30 main and surface, 10 accents
}
ROLES = {
    "core_and_shades": {"primary": "core: the brand colour", "deep_foundation": "core: dark", "temperature_neutral": "core: light",
                        "tint": "lighter step of the brand colour only", "shade": "darker step of the brand colour only",
                        "complement": "a step of the base colour (card and panel surfaces), never a new hue"},
    "full_six": {"primary": "core: the brand colour", "deep_foundation": "core: dark", "temperature_neutral": "core: light",
                 "tint": "highlight", "shade": "highlight", "complement": "highlight"},
    "six_seats": {"primary": "main: the brand colour", "deep_foundation": "dark base", "temperature_neutral": "light base",
                  "tint": "soft surface: cards, panels, backdrops", "complement": "second colour: the main accent",
                  "shade": "third colour: small accents, never used as a shadow"},
}


def jobs(model, slot):
    return SEAT_JOBS.get(slot, JOBS[slot]) if model == "six_seats" else JOBS[slot]


def hexes(text):
    return re.findall(r"#[0-9A-Fa-f]{6}", text or "")


def logo_accents(palette):
    """Saturated colours taken from the logo (palette 'source' starts 'measured from' or 'logo'; a colour only
    derived from or pulled toward a logo colour does not count); near-black, grey and white don't count.
    shortcut: reads the source wording, --logo-accents from Step 2A is the reliable path."""
    n, marked = 0, False
    for s in SLOTS:
        slot = palette.get(s, {})
        if re.match(r"(measured from|logo\b)", str(slot.get("source", "")).strip().lower()):
            marked = True
            r, g, b = (int(slot["hex"][i:i + 2], 16) / 255 for i in (1, 3, 5))
            _, sat, val = colorsys.rgb_to_hsv(r, g, b)
            n += sat > 0.35 and val > 0.25
    return n if marked else None


def palette_model(accents):
    if accents is None:
        return "core_and_shades", "logo colours not marked in the palette: core default, change with --model"
    return ("full_six", f"logo has {accents} accent colours") if accents >= 2 else ("core_and_shades", f"logo has {accents} accent colour")


def shares(model, light_base):
    sh = dict(SHARES[model])
    if light_base:
        sh["deep_foundation"], sh["temperature_neutral"] = sh["temperature_neutral"], sh["deep_foundation"]
    return sh


def mix(a, b, k):
    """Hex a moved k of the way toward hex b."""
    x, y = ([int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in (a, b))
    return "#" + "".join(f"{round(p + (q - p) * k):02X}" for p, q in zip(x, y))


def set_complement(palette, model, light_base):
    """Option A (core_and_shades, owner 2026-11-30): no fourth hue. The complement slot becomes an 8% step of the base
    colour toward the other core neutral (a card surface); its own colour is kept in full_six_* and comes back under full_six."""
    c = palette["complement"]
    if model == "core_and_shades":
        if "full_six_hex" not in c:
            c["full_six_hex"], c["full_six_name"] = c["hex"], c.get("name")
        base, other = ("temperature_neutral", "deep_foundation") if light_base else ("deep_foundation", "temperature_neutral")
        h = mix(palette[base]["hex"], palette[other]["hex"], 0.08)
        c.update(hex=h, rgb=[int(h[i:i + 2], 16) for i in (1, 3, 5)],
                 name=f"{palette[base].get('name', base)} step", source=f"8% step of {base} (palette model core_and_shades)")
    elif "full_six_hex" in c:
        h = c.pop("full_six_hex")
        c.update(hex=h, rgb=[int(h[i:i + 2], 16) for i in (1, 3, 5)], name=c.pop("full_six_name", c.get("name")),
                 source="brand-visual Step 3 (restored for full_six)")


def contrast(a, b):
    def lum(h):
        f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        r, g, bb = (f(int(h[i:i + 2], 16) / 255) for i in (1, 3, 5))
        return 0.2126 * r + 0.7152 * g + 0.0722 * bb
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def text_on(palette, gradients, model):
    """Background (slot or gradient:name) -> text slots that read on it. A gradient counts its weakest end."""
    pal = {s: palette[s]["hex"] for s in SLOTS}
    texts = [s for s in SLOTS if model != "core_and_shades" or s != "complement"]
    bgs = {s: [h] for s, h in pal.items()}
    fam = palette["primary"].get("family") or {}
    if fam:  # the Power page runs from the main colour into its own shadow
        bgs["primary_shadow"] = [fam["shadow"]]
    bgs.update({f"gradient:{k}": hexes(g.get("css")) for k, g in (gradients or {}).items() if hexes(g.get("css"))})
    out = {"_rule": "headline = large text (48 px and up on a 1080 px canvas), contrast 3 or more; body = smaller text, contrast 4.5 or more; "
                    "a gradient counts its weakest end, so an empty list means no colour reads across the whole gradient: "
                    "put text only over one end and use that end colour's row"}
    for bg, ends in bgs.items():
        c = {t: min(contrast(pal[t], e) for e in ends) for t in texts}
        out[bg] = {"headline": [t for t in texts if c[t] >= 3], "body": [t for t in texts if c[t] >= 4.5]}
    return out


def context_path(ws):
    for p in ("01-brand/style-references/_brand_context.json", "style-references/_brand_context.json"):
        if (ws / p).exists():
            return ws / p
    sys.exit(f"no _brand_context.json under {ws}")


def decide(ws, flag=None):
    path = context_path(ws)
    ctx = json.loads(path.read_text(encoding="utf-8"))
    vd = ctx.get("visual_defaults", {})
    real = flag if flag is not None else vd.get("real_thing")
    if real is None:
        for f in sorted(ws.glob("01-brand/*-onboarding-intake.json")) + sorted(ws.glob("*-onboarding-intake.json")):
            ans = str(json.loads(f.read_text(encoding="utf-8")).get("discovery_intake", {}).get("must_see_real_thing", "")).lower()
            real = {"yes": True, "true": True, "no": False, "false": False}.get(ans, real)
    table = path.parent / "layer_tags.json"
    styles = []
    if table.exists():
        images = json.loads(table.read_text(encoding="utf-8"))["images"]
        styles = [set(i["tags"]["style"]) for i in (images.values() if isinstance(images, dict) else images)]
    option, why = brand_option(real, ctx.get("brand", {}).get("category"), styles)
    return path, ctx, option, why, strength(ctx["personality_axes"]), real


def main(argv):
    if argv[:1] == ["test"]:
        return self_check()
    if len(argv) < 2 or argv[0] not in ("choose", "apply", "check"):
        sys.exit(__doc__)
    flag = {"yes": True, "no": False}[argv[argv.index("--real-thing") + 1]] if "--real-thing" in argv else None
    path, ctx, option, why, st, real = decide(Path(argv[1]), flag)
    vd = ctx.get("visual_defaults", {})
    override = bool(vd.get("color_control_override"))
    if override:
        option, why = vd["color_control"].split()[-1], "owner override (color_control_override)"
    if option is None:
        print("ASK:", why)
        return 2
    picked = argv[argv.index("--model") + 1] if "--model" in argv else None
    if picked is not None and picked not in MODELS:
        sys.exit(f"--model must be one of {MODELS}")
    if picked and (picked == "six_seats") != (vd.get("palette_model") == "six_seats"):
        sys.exit("a six-seat palette comes only from scripts/harmony.py: pick another palette there (Monochromatic is the one-colour look)")
    if picked:
        model, model_why = picked, "owner's or client's pick"
    elif vd.get("palette_model_override") and vd.get("palette_model") in MODELS:
        model, model_why = vd["palette_model"], "owner's or client's pick (palette_model_override)"
    else:
        n = int(argv[argv.index("--logo-accents") + 1]) if "--logo-accents" in argv else logo_accents(ctx["palette"])
        model, model_why = palette_model(n)
    light = str(vd.get("background_color", "")).lower() == ctx["palette"]["temperature_neutral"]["hex"].lower()
    expect = json.loads(json.dumps(ctx["palette"]))   # the palette as this model wants it
    set_complement(expect, model, light)
    sh, pairs = shares(model, light), text_on(expect, ctx.get("gradients"), model)
    if argv[0] == "choose":
        print(json.dumps({"color_control": f"Option {option}", "reason": why, "color_strength": st,
                          "palette_model": model, "palette_model_reason": model_why, "color_shares": sh}, indent=2))
        return 0
    if argv[0] == "apply":
        ctx["palette"] = expect
        for slot in SLOTS:
            ctx["palette"][slot].update(zip(("use_zone_a", "use_zone_b", "use_zone_c"), jobs(model, slot)))
            ctx["palette"][slot]["model_role"] = ROLES[model][slot]
        vd = ctx.setdefault("visual_defaults", {})
        vd.update({"color_control": f"Option {option}", "color_control_reason": why, "color_strength": st,
                   "palette_model": model, "palette_model_reason": model_why, "color_shares": sh})
        if picked:
            vd["palette_model_override"] = True
        if real is not None:
            vd["real_thing"] = real
        ctx.setdefault("brand_ruleset", {})["text_on"] = pairs
        path.write_text(json.dumps(ctx, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"written: {path}\n  Option {option}: {why}\n  strength: {st}\n  palette model: {model} ({model_why})\n  shares: {sh}")
        return 0
    bad = [f"{s}.use_zone_{'abc'[i]} differs from the job table" for s in SLOTS for i in range(3)
           if ctx.get("palette", {}).get(s, {}).get(f"use_zone_{'abc'[i]}") != jobs(model, s)[i]]
    if vd.get("color_control") != f"Option {option}":
        bad.append(f"color_control is {vd.get('color_control')!r}, the rule gives 'Option {option}' ({why})")
    if vd.get("color_strength") != st:
        bad.append(f"color_strength differs from the personality scores: should be {st}")
    if vd.get("palette_model") != model:
        bad.append(f"palette_model is {vd.get('palette_model')!r}, should be {model!r} ({model_why})")
    if vd.get("color_shares") != sh or any(ctx["palette"][s].get("model_role") != ROLES[model][s] for s in SLOTS):
        bad.append("color_shares or palette model_role differ from the palette model: re-run apply")
    if ctx["palette"]["complement"].get("hex") != expect["complement"]["hex"]:
        bad.append(f"complement is {ctx['palette']['complement'].get('hex')}, the {model} model gives {expect['complement']['hex']}: re-run apply")
    if ctx.get("brand_ruleset", {}).get("text_on") != pairs:
        bad.append("brand_ruleset.text_on differs from the measured contrast: re-run apply")
    print("\n".join("FAIL " + b for b in bad) or f"PASS Option {option}, {model}: jobs, strength, shares and text pairs match")
    return 1 if bad else 0


def self_check():
    assert brand_option(None, "Travel agency (Local Services B2C)", [])[0] == "B"
    assert brand_option(None, "B2B SaaS / Consulting", [{"photo"}, {"UI design"}])[0] == "A"
    assert brand_option(None, "Design agency", [{"illustration"}, {"flat vector"}, {"photo"}])[0] == "C"
    assert brand_option(None, "Pet things", [])[0] is None
    assert brand_option(True, "B2B SaaS", [])[0] == "B" and brand_option(False, "Travel", [])[0] == "A"
    ax = {"energy": 5, "register": 5, "tone": 5, "time": 5}
    assert strength(ax) == {"bright_share": 0.25, "mood": "open and friendly", "shapes": "curves", "fill": "gradients allowed"}
    assert strength({"energy": 9, "register": 8, "tone": 6, "time": 6}) == {"bright_share": 0.225, "mood": "dark and neutral", "shapes": "straight", "fill": "flat"}
    assert set(JOBS) == set(SLOTS) and all(len(v) == 3 for v in JOBS.values())
    assert palette_model(1)[0] == "core_and_shades" and palette_model(2)[0] == "full_six" and palette_model(None)[0] == "core_and_shades"
    assert all(abs(sum(SHARES[m].values()) - 1) < 0.011 and set(SHARES[m]) == set(SLOTS) == set(ROLES[m]) for m in MODELS)
    assert shares("core_and_shades", True)["temperature_neutral"] == 0.62
    assert round(contrast("#000000", "#FFFFFF"), 1) == 21.0 and contrast("#777777", "#777777") == 1
    pal = {s: {"hex": h} for s, h in zip(SLOTS, ("#F94D19", "#FF8A5C", "#B8320C", "#1FB5C9", "#F4F1EE", "#081414"))}
    pal["primary"]["source"] = "measured from logo"
    pal["deep_foundation"]["source"] = "measured from logo"
    pal["complement"]["source"] = "complement of primary, pulled toward the logo's base"
    assert logo_accents(pal) == 1 and logo_accents({s: {"hex": "#000000"} for s in SLOTS}) is None
    t = text_on(pal, {"g": {"css": "linear-gradient(90deg, #FF8A5C 0%, #081414 100%)"}}, "core_and_shades")
    assert "temperature_neutral" in t["deep_foundation"]["body"] and "complement" not in t["deep_foundation"]["headline"]
    assert "deep_foundation" not in t["gradient:g"]["headline"]  # dark text fails on the gradient's dark end
    pal["complement"].update(hex="#1FB5C9", name="Cloud Cyan")
    pal["deep_foundation"]["name"] = "Night Teal"
    set_complement(pal, "core_and_shades", False)
    assert pal["complement"]["hex"] == mix("#081414", "#F4F1EE", 0.08) and pal["complement"]["full_six_hex"] == "#1FB5C9"
    set_complement(pal, "core_and_shades", False)   # twice: the saved colour must not be overwritten
    assert pal["complement"]["full_six_hex"] == "#1FB5C9"
    set_complement(pal, "full_six", False)
    assert pal["complement"]["hex"] == "#1FB5C9" and pal["complement"]["name"] == "Cloud Cyan" and "full_six_hex" not in pal["complement"]
    print("self-check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
