"""Build the picture-layer cookbooks (owner, 2026-11-23): one document per layer, like the SFX master, from the library database,
references/brand-edit-rules.json and references/layers-by-mode.json. Re-run after any library change.
  layer 2 Grade      -> _system/edit-asset-intelligence/edit-asset-grade-intelligence.docx      (shared-footage/grade, lut_analysis)
  layer 3 Transition -> _system/edit-asset-intelligence/edit-asset-transition-intelligence.docx (shared-footage/transition, video_analysis)
  layer 4 Overlay    -> _system/edit-asset-intelligence/edit-asset-overlay-intelligence.docx    (shared-footage/overlay, video_analysis)
Each: which modes may use the layer, one row per family (what it does, brands it suits, brands it fits less, how code can make it), then one table
per family with every asset, its measured numbers, use-when / avoid notes and whether the brand picker can pick it (the same filters as
profile_from_brand.py). Earlier editions go to _old/. Notes are written from measurements, not from watching the clips.
Usage: python build_visual_master.py [--layer grade|transition|overlay|all] [--selftest]   (system Python: python-docx + numpy)"""
import argparse, datetime, json, shutil, sqlite3, sys
from pathlib import Path
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Inches, Pt, Twips

HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import assetlib
from build_sfx_master import heading, para, table, page_break, footer, suits, weighs_down, listing, GREY, BLUE

REF = HERE.parent / "references"
OUTDIR = assetlib.LIB / "edit-asset-intelligence"
MODES = ["brand-video-render", "brand-video-footage", "talking-head-render", "talking-head-footage"]
LAYER = {
    "grade": {"n": 2, "title": "Grade (LUT)", "folder": "shared-footage\\grade", "fam_key": "lut_looks",
              "what": "A colour look laid over real footage: one .cube file per look. It changes warmth, contrast and colour, never the content."},
    "transition": {"n": 3, "title": "Transition", "folder": "shared-footage\\transition", "fam_key": "transition_styles",
                   "what": "A short clip laid over a cut (screen blend) so one shot flows into the next: flash, light leak, film burn, glitch."},
    "overlay": {"n": 4, "title": "Overlay", "folder": "shared-footage\\overlay", "fam_key": "overlay_styles",
                "what": "A long, faint clip laid over a whole shot (screen blend, 30% or less) for texture or light: dust, grain, ambient glow."},
}
FAMILY = {   # what each family does + how code/AI can make it (the recipe). Written 2026-11-23; recipes are not built as tools yet.
    "warm_cinematic": ("Warms skin and light, gentle contrast: the 'golden hour' film look.",
                       "Code: write a .cube from five numbers (warmth up, contrast slightly up, saturation flat, small black lift, soft highlights)."),
    "cool_clean": ("Cools and cleans the picture: crisp whites, blue-leaning shadows.", "Code: .cube with warmth down, contrast flat or slightly up, saturation flat."),
    "teal_orange": ("Pushes shadows to teal and skin/highlights to orange: the blockbuster look.", "Code: .cube that splits shadows (teal) from highlights (orange) by luminance."),
    "punchy": ("Strong contrast and saturation: bold, loud colour.", "Code: .cube with contrast and saturation clearly up."),
    "muted_film": ("Lowers saturation and lifts blacks: soft, faded film.", "Code: .cube with saturation down and black lift up."),
    "vintage_fade": ("Faded, warm, low-contrast old-photo look.", "Code: .cube with black lift up, contrast down, warmth slightly up."),
    "neutral_clean": ("Small, clean correction; barely visible.", "Code: .cube close to identity with a small contrast fix."),
    "flash": ("A burst of light that hides the cut: fast, energetic.", "Code (ffmpeg): white or brand-colour frame, 2-4 frames up, 6-10 frames fade, screen blend."),
    "leak": ("A soft warm light sweeping across the frame: dreamy, filmic.", "Code (ffmpeg): blurred warm gradient blob moving across the frame, screen blend, 0.5-2 s."),
    "burn": ("Hot orange film-burn blooming over the cut: retro, raw.", "Code (ffmpeg): animated orange/white noise with heavy blur and high contrast, screen blend."),
    "glitch": ("Digital break-up: RGB split, blocks, flicker. Techy, edgy.", "Code (ffmpeg): RGB channel offset + block displacement + flicker for 2-6 frames."),
    "dust_grain": ("Fine grain and specks: analogue film texture.", "Code (ffmpeg): noise filter + sparse specks, loops forever, 10-25% opacity."),
    "ambient_light": ("A slow soft glow drifting over the shot: warmth and mood.", "Code (ffmpeg): large blurred light shapes drifting slowly, screen blend, 15-30% opacity."),
}


def gather(layer):
    db = sqlite3.connect(assetlib.LIB / "edit_assets.db"); db.row_factory = sqlite3.Row
    like = f"%\\{LAYER[layer]['folder']}\\%"
    if layer == "grade":
        q = """select a.asset_id, a.name, a.pack, a.rights_status, x.look fam, x.warmth, x.contrast, x.sat_shift, x.black_lift, x.strength, x.tech
               from assets a join lut_analysis x using(asset_id) where a.status='active' and a.path like ?"""
    else:
        q = """select a.asset_id, a.name, a.pack, a.rights_status, x.style fam, x.role, x.dur_s, x.intensity, x.mood, x.coverage, x.peak_pos, x.usable, x.hires
               from assets a join video_analysis x using(asset_id) where a.status='active' and a.path like ?"""
    return [dict(r) for r in db.execute(q, (like,)).fetchall()]


def pickable(layer, r, R):
    """Same filters as profile_from_brand.py. Returns (yes/no, why)."""
    if layer == "grade":
        if r["tech"]:
            return "no", "technical conversion LUT"
        if not 0.04 <= (r["strength"] or 0) <= 0.5:
            return "no", f"strength {r['strength']:.2f} outside 0.04-0.50"
        return ("yes", "") if r["fam"] in R["lut_looks"] else ("no", "look not in the rules")
    if not r["usable"]:
        return "no", "analyser: not usable"
    lo, hi = R["transition_len_s" if r["role"] == "transition" else "overlay_len_s"]
    if not lo <= (r["dur_s"] or 0) <= hi:
        return "no", f"{r['dur_s']:.1f}s outside {lo}-{hi}s for a {r['role']}"
    key = "transition_styles" if r["role"] == "transition" else "overlay_styles"
    return ("yes", "") if r["fam"] in R[key] else ("no", f"style not in {key}")


def notes(layer, r):
    """Use-when / avoid, from the measured numbers only."""
    out = []
    if layer == "grade":
        w, c, s = r["warmth"] or 0, r["contrast"] or 0, r["sat_shift"] or 0
        out.append("warms the picture" if w > 0.05 else "cools the picture" if w < -0.05 else "neutral colour")
        if c > 0.1: out.append("adds contrast")
        if s > 0.1: out.append("boosts colour")
        elif s < -0.1: out.append("mutes colour")
        st = r["strength"] or 0
        out.append("very light: barely visible" if st < 0.08 else "strong: mix at 50-70%" if st > 0.35 else "medium strength")
        out.append("avoid on cool-palette brands" if w > 0.1 else "avoid on warm-palette brands" if w < -0.1 else "")
    else:
        if r["role"] == "transition" and r["peak_pos"] is not None:
            out.append(f"put its brightest moment ({r['peak_pos'] * (r['dur_s'] or 0):.1f}s in) on the cut")
        elif r["role"] == "overlay":
            out.append("lay over a whole shot at 30% or less")
        it = r["intensity"]
        out.append("strong: energetic moments; avoid calm or premium brands" if it == "strong" else "soft: calm, premium moments" if it == "soft" else "medium strength")
        if r["mood"] in ("warm", "cool"): out.append(f"{r['mood']} colour: match the brand palette")
        if not r["hires"]: out.append("below 1080p: may look soft")
    return "; ".join(x for x in out if x)


def modes_block(doc, layer):
    rules = json.loads((REF / "layers-by-mode.json").read_text(encoding="utf-8"))
    row = [("yes" if rules["table"][m].get(layer) else "no") for m in MODES]
    live = rules.get("group_b_live")
    table(doc, ["Brand video render", "Brand video footage", "Talking head render", "Talking head footage", "Switched on now?"],
          [row + ["yes" if live else "no: off in every mode until the owner's four-mode tests (group_b_live)"]], [2400, 2400, 2400, 2400, 5798])
    para(doc, "Render modes never use this layer: their shots are made by computer and already clean. The final render step "
              "(/brand-edit finish.py compose) refuses it where the mode does not allow it.", size=8, color=GREY)


def build(layer, out):
    R = json.loads((REF / "brand-edit-rules.json").read_text(encoding="utf-8"))
    L, rows = LAYER[layer], gather(layer)
    fam_w = R[L["fam_key"]] if layer == "grade" else {**R["overlay_styles"], **R["transition_styles"]}   # a clip family can sit in either folder
    fams = sorted({r["fam"] or "_unsorted" for r in rows}, key=lambda f: (-sum(1 for r in rows if r["fam"] == f), f))
    doc = Document(); sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE; sec.page_width, sec.page_height = Twips(16838), Twips(11906)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"): setattr(sec, side, Inches(0.5))
    doc.styles["Normal"].font.name = "Arial"; doc.styles["Normal"].font.size = Pt(9)
    footer(sec)
    today = datetime.date.today().strftime("%d %b %Y").lstrip("0")
    heading(doc, f"Edit Asset Intelligence: Layer {L['n']} {L['title']}", 0)
    picks = sum(1 for r in rows if pickable(layer, r, R)[0] == "yes")
    para(doc, f"{L['what']} {len(rows)} assets in EditAssetLibrary\\{L['folder']}, {len(fams)} families, {picks} pickable by the brand picker. "
              f"Built {today} from edit_assets.db by build_visual_master.py; notes come from measurements, not from watching the clips.", color=GREY)
    heading(doc, "1. Which reel modes may use it", 1)
    modes_block(doc, layer)
    heading(doc, "2. Families", 1)
    frows = []
    for f in fams:
        w = fam_w.get(f)
        what, recipe = FAMILY.get(f, ("(no description yet)", "(no recipe yet)"))
        frows.append([f, str(sum(1 for r in rows if r["fam"] == f)), what,
                      listing(suits(w), "any brand") if w else "not in the rules", listing(weighs_down(w), "none") if w else "-", recipe])
    table(doc, ["Family", "Assets", "What it does", "Suits brands that are", "Fits less with", "How code can make it (recipe)"],
          frows, [1500, 700, 3600, 2300, 2100, 5198], first_bold=True)
    para(doc, "Brand fit comes from brand-edit-rules.json (energy, register, tone, time axes): the same weights the brand picker uses.", size=8, color=GREY)
    heading(doc, "3. Every asset, by family", 1)
    for f in fams:
        page_break(doc)
        heading(doc, f"{f.replace('_', ' ').upper()}  ({sum(1 for r in rows if r['fam'] == f)})", 2)
        body = []
        for r in sorted((r for r in rows if (r["fam"] or "_unsorted") == f), key=lambda r: r["name"].lower()):
            ok, why = pickable(layer, r, R)
            if layer == "grade":
                body.append([r["asset_id"], r["name"][:40], f"{r['warmth']:+.2f}", f"{r['contrast']:+.2f}", f"{r['sat_shift']:+.2f}", f"{r['strength']:.2f}",
                             ok + (f" ({why})" if why else ""), notes(layer, r), (r["pack"] or "")[:28], r["rights_status"] or ""])
            else:
                body.append([r["asset_id"], r["name"][:40], r["role"] or "", f"{r['dur_s']:.1f}", r["intensity"] or "", r["mood"] or "",
                             ok + (f" ({why})" if why else ""), notes(layer, r), (r["pack"] or "")[:28], r["rights_status"] or ""])
        if layer == "grade":
            table(doc, ["ID", "Name", "Warmth", "Contrast", "Colour", "Strength", "Pickable", "Use when / avoid", "Source pack", "Licence"],
                  body, [1150, 2600, 750, 800, 750, 800, 1700, 4248, 1500, 1100])
        else:
            table(doc, ["ID", "Name", "Role", "Dur (s)", "Intensity", "Colour", "Pickable", "Use when / avoid", "Source pack", "Licence"],
                  body, [1150, 2600, 950, 700, 850, 750, 1900, 3898, 1500, 1100])
    page_break(doc)
    heading(doc, "4. How the brand picker uses this layer", 1)
    if layer == "grade":
        para(doc, "profile_from_brand.py scores every pickable LUT by its look's brand-fit weights, adds +0.3 when a warm look meets a warm palette "
                  "(or cool with cool) and -0.2 on a clash, prefers strength near 0.15, and keeps 3 different looks (1 primary, 2 alternates).")
    else:
        lo, hi = R["transition_len_s" if layer == "transition" else "overlay_len_s"]
        para(doc, f"profile_from_brand.py takes usable {layer}s of {lo}-{hi}s, scores them by style weight + half the intensity weight + a colour match "
                  f"bonus (+{R['colour_match_bonus']['match']} same warmth as the palette, {R['colour_match_bonus']['mismatch']} on a clash), "
                  "and keeps a varied set (no two near-identical clips).")
    para(doc, "Recipes in section 2 describe how to make a new asset of each family in the brand's own colours; the generator tools are not built yet.", size=8, color=GREY)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        made = datetime.date.fromtimestamp(out.stat().st_mtime)
        old = out.parent / "_old" / f"{out.stem}-{made.isoformat()}{out.suffix}"
        old.parent.mkdir(exist_ok=True)
        if not old.exists(): shutil.move(str(out), str(old))
    doc.save(out)
    return len(rows), len(fams), picks


def _selftest():
    R = json.loads((REF / "brand-edit-rules.json").read_text(encoding="utf-8"))
    g = {"tech": 0, "strength": 0.2, "fam": "warm_cinematic", "warmth": 0.2, "contrast": 0.15, "sat_shift": 0.0}
    assert pickable("grade", g, R) == ("yes", "") and pickable("grade", dict(g, tech=1), R)[0] == "no" and pickable("grade", dict(g, strength=0.9), R)[0] == "no"
    assert "warms" in notes("grade", g) and "avoid on cool-palette" in notes("grade", g)
    t = {"usable": 1, "role": "transition", "dur_s": 1.0, "fam": "leak", "peak_pos": 0.5, "intensity": "soft", "mood": "warm", "hires": 1}
    assert pickable("transition", t, R) == ("yes", "") and "0.5s in" in notes("transition", t) and pickable("transition", dict(t, dur_s=9), R)[0] == "no"
    assert all(f in FAMILY for k in ("lut_looks", "transition_styles", "overlay_styles") for f in R[k]), "every family in the rules needs a description + recipe"
    print("build_visual_master selftest OK")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--layer", default="all", choices=["grade", "transition", "overlay", "all"])
    ap.add_argument("--selftest", action="store_true"); a = ap.parse_args()
    if a.selftest:
        _selftest(); sys.exit()
    for lay in (["grade", "transition", "overlay"] if a.layer == "all" else [a.layer]):
        out = OUTDIR / f"edit-asset-{lay}-intelligence.docx"
        n, f, p = build(lay, out)
        print(f"{lay}: {n} assets, {f} families, {p} pickable -> {out}")
