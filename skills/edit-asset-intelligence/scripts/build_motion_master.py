"""Build the motion-graphics cookbook (layer 6; owner, 2026-11-23): _system/edit-asset-intelligence/edit-asset-motion-graphics-intelligence.docx.
Motion graphics are made by code, not stored as files, so this cookbook lists the TOOLS and TEMPLATES we have, and, per brand, the graphic
scene types its approved video style learned from reference reels, which template builds each one, and which have no template yet (the gaps).
Sources: /brand-edit engine/motion_cards.py (templates, default entrance times, measured entrance times), each client's
01-brand/style-references/video/video_style.json, references/layers-by-mode.json. Re-run after a new template or a new video style.
Usage: python build_motion_master.py [--workspace <client folder> ...] [--selftest]
       (default: every client folder under ALTRON_CLIENTS that has an approved video style; system Python: python-docx, numpy, Pillow)"""
import argparse, datetime, json, os, re, shutil, sys
from pathlib import Path
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Inches, Pt, Twips

HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import assetlib
from build_sfx_master import heading, para, table, page_break, footer, GREY
for _p in (HERE.parents[1] / "brand-edit" / "engine",):            # sibling skill: same level on D: (phase folder) and C: (flat)
    sys.path.insert(0, str(_p))
import motion_cards as MC

OUT = assetlib.LIB / "edit-asset-intelligence" / "edit-asset-motion-graphics-intelligence.docx"
CLIENTS = Path(os.environ["ALTRON_CLIENTS"]) if os.environ.get("ALTRON_CLIENTS") else None  # folder holding the client folders
MODES = ["brand-video-render", "brand-video-footage", "talking-head-render", "talking-head-footage"]
TPL = {   # template -> (what it shows, how it moves, content fields). Motion as built and checked on 2026-11-19 (pro-edit SKILL).
    "headline": ("Two-line headline with an accent box", "line 1 blurs in, line 2 wipes in its accent box", "line1, line2, sub"),
    "card": ("Text panel over the speaker or footage", "panel slides in, words build one by one", "title, body"),
    "name_card": ("List item marker: #n + label", "#n pops, label slides", "number, label"),
    "big_number": ("One big number with its unit", "counts up, unit rises", "value, unit, prefix, suffix"),
    "line_diagram": ("Nodes joined by lines into a key node", "nodes pop, lines draw into the key node", "nodes [label, icon], key"),
    "cast_grid": ("Grid of characters (the brand's own pose images)", "characters pop one by one", "images, label"),
    "screen_card": ("Real screenshot with a highlighted part", "screenshot slides up, highlight wipes", "image, label, highlight box"),
    "signpost": ("Small lead-in line + very big words", "the biggest words pop one by one", "small, big"),
    "mascot": ("The brand's mascot pose with a label", "character pops, label wipes", "image, label"),
    "end_card": ("Closing card: handle, line, button", "card slides up, button pops", "handle, line, button, avatar"),
    "paste_step": ("How-to step: source card, arrow, input card (added 2026-11-23)", "arrow draws down, head pops, input card fills", "action, source | source_image, fill"),
    "cross_out": ("Rejection beat: the old way struck through (added 2026-11-23)", "thick X draws in two fast strokes (~0.3 s, hit sound); mascot pose stays still", "text | image, label, mascot"),
}
MATCH = [("paste_step", r"paste|how-?to"), ("cross_out", r"cross|strike|reject"),("end_card", r"end"), ("big_number", r"number|stat"), ("line_diagram", r"diagram|flow"), ("cast_grid", r"cast|grid"),
         ("screen_card", r"^screen-proof$|screen-?card|screenshot"), ("name_card", r"name-?card|list"), ("headline", r"headline"),
         ("mascot", r"^mascot-world$"), ("card", r"graphic-over|over-speaker|^card")]   # first match wins; anything else = no template yet
TOOLS = [
    ("motion_cards.py (/brand-edit engine)", "every mode", "The 12 templates below, in Python, brand fonts and colours, 1080x1920 30 fps. Entrance times measured from the brand's style.", "built; 10 checked 2026-11-19, paste_step + cross_out checked 2026-11-23"),
    ("Remotion premium template (/brand-edit engine/premium)", "talking-head-footage, brand-video-footage", "Big words behind the speaker (head-tracked), word-by-word captions, glass cards, camera moves.", "run end to end once (2026-11-08, 2026-11-09)"),
    ("Hyperframes (HTML to video)", "talking-head-footage (split beats)", "Split-screen layout, animated CTA bar.", "installed, not smoke-tested"),
    ("presenter_reel.py (/brand-edit engine)", "brand-video-render", "Code-built reels: brand cards, real screens, photos, b-roll, pose cut-outs, AI scenes as clips.", "first reel built 2026-11-19 (reel-04)"),
]


PRESENTER = {   # presenter_reel.py background kinds (brand-video-render only), from its docstring 2026-11-20
    "headline": "headline lines with an accent word", "portrait": "photo + name + role", "checklist": "title + ticked items",
    "calendar": "calendar page + label", "diagram": "title + nodes", "icon": "icon + lines", "end": "closing card",
    "window": "a real screen capture framed as an app window", "screen": "a real screen capture as a rounded card",
    "grid": "up to 4 real screens as a 2x2 board", "full": "a real screen capture filling the frame",
    "clip": "any video, muted, full / in a window / split", "beat": "plain page, caption drawn large (a mascot beat)",
    "world": "a 3D shot behind the pose (old reels only; 3D removed 2026-12-03)"}
PMATCH = [("window", r"window"), ("clip", r"inset"), ("screen", r"screen-over"), ("beat", r"beat"), ("checklist", r"check"),
          ("calendar", r"calendar"), ("portrait", r"portrait|profile"), ("world", r"world-shot|3d")]


def template_for(type_id):
    for tpl, rx in MATCH:
        if re.search(rx, type_id):
            return tpl
    return None


def built_by(t):
    """motion_cards template (any mode), else a presenter_reel background kind (brand-video-render types only), else None."""
    tpl = template_for(t["id"])
    if tpl:
        return f"motion_cards: {tpl}"
    if "brand-video-render" in (t.get("fits_modes") or []):
        for kind, rx in PMATCH:
            if re.search(rx, t["id"]):
                return f"presenter_reel: {kind} (brand-video-render only)"
    return None


def styles(workspaces):
    out = []
    for ws in workspaces:
        f = ws / "01-brand" / "style-references" / "video" / "video_style.json"
        if f.is_file():
            st = json.loads(f.read_text(encoding="utf-8"))
            if st.get("approved"):
                out.append((ws, st))
    return out


def is_graphic(t):
    b = (t.get("build_with") or "").lower()
    return "motion graphics" in b and "client footage" not in b


def build(workspaces):
    rules = json.loads((HERE.parent / "references" / "layers-by-mode.json").read_text(encoding="utf-8"))
    doc = Document(); sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE; sec.page_width, sec.page_height = Twips(16838), Twips(11906)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"): setattr(sec, side, Inches(0.5))
    doc.styles["Normal"].font.name = "Arial"; doc.styles["Normal"].font.size = Pt(9)
    footer(sec)
    today = datetime.date.today().strftime("%d %b %Y").lstrip("0")
    heading(doc, "Edit Asset Intelligence: Layer 6 Motion graphics", 0)
    para(doc, "Brand-styled cards, numbers, diagrams and end cards that move over the reel. They are made by code in the brand's own Google Fonts and "
              "palette (darkest = canvas, lightest = text, primary = the one accent), never stored as finished files, and never with a font or colour "
              f"the brand does not have. Built {today} by build_motion_master.py.", color=GREY)
    heading(doc, "1. Which reel modes may use it", 1)
    table(doc, ["Brand video render", "Brand video footage", "Talking head render", "Talking head footage"],
          [["yes" if rules["table"][m]["motion_graphics"] else "no" for m in MODES]], [3849, 3849, 3850, 3850])
    para(doc, "Motion graphics are on every reel in every mode (owner, 2026-11-13). Text sits below the top 21% of the frame (logo zone and platform bar).", size=8, color=GREY)
    heading(doc, "2. Tools that make it", 1)
    table(doc, ["Tool", "Modes", "What it makes", "Status"], [list(t) for t in TOOLS], [3600, 2600, 6198, 3000], first_bold=True)
    heading(doc, "3. Templates (motion_cards.py)", 1)
    trows = [[k, TPL[k][0], TPL[k][1], TPL[k][2], f"{MC.DEFAULT_IN_MS.get(k, 350)} ms"] for k in MC.TEMPLATES]
    table(doc, ["Template", "What it shows", "How it moves", "Content fields", "Default entrance"], trows, [1600, 3800, 4200, 3400, 2398], first_bold=True)
    para(doc, "Default entrance = used only when the brand's style has no measurement for that scene type; otherwise the measured median is used.", size=8, color=GREY)
    heading(doc, "3b. Shot backgrounds (presenter_reel.py, brand-video-render only)", 1)
    table(doc, ["Kind", "What it shows"], [[k, v] for k, v in PRESENTER.items()], [2400, 12998], first_bold=True)
    para(doc, "Every shot: a brand card behind with a slow push-in (the only movement), the mascot's own still pose, 1-3 word captions.", size=8, color=GREY)
    found = styles(workspaces)
    heading(doc, "4. Learned per brand (from each approved video style)", 1)
    if not found:
        para(doc, "No approved video style found in the given client folders.")
    gaps_all = []
    for ws, st in found:
        page_break(doc)
        heading(doc, f"{st.get('brand') or ws.name}: graphic scene types", 2)
        rows, gaps = [], []
        for t in st.get("scene_types", []):
            if not is_graphic(t):
                continue
            tpl, by = template_for(t["id"]), built_by(t)
            ms = MC.measured_in_ms(str(ws), t["id"], tpl or "card")
            row = [t["id"], str(t.get("seen_in") or t.get("count") or ""), ", ".join(t.get("fits_modes") or []), (t.get("use_when") or "")[:150],
                   f"{ms} ms", by or "NO TEMPLATE YET", (t.get("motion") or t.get("recipe") or "")[:160]]
            rows.append(row)
            if not by:
                gaps.append(row); gaps_all.append((st.get("brand") or ws.name, row))
        table(doc, ["Scene type", "Seen in reels", "Fits modes", "Use when", "Entrance", "Built by", "How it moves (learned)"],
              rows, [1700, 800, 2300, 3700, 900, 1500, 4498])
        para(doc, f"{len(rows)} graphic types; {len(rows) - len(gaps)} have a template, {len(gaps)} do not. 'Built by' is matched by the type's name; "
                  "check it when a brand names its types differently.", size=8, color=GREY)
    heading(doc, "5. Gaps: learned types with no template", 1)
    if gaps_all:
        table(doc, ["Brand", "Scene type", "Seen in reels", "How it moves (learned) = the recipe to build"],
              [[b, r[0], r[1], r[6]] for b, r in gaps_all], [2000, 2400, 1200, 9798])
        para(doc, "Until a template exists, pro-edit builds these by hand in compose / Remotion, or picks the closest template and says so.", size=8, color=GREY)
    else:
        para(doc, "None: every learned graphic type has a template.")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        made = datetime.date.fromtimestamp(OUT.stat().st_mtime)
        old = OUT.parent / "_old" / f"{OUT.stem}-{made.isoformat()}{OUT.suffix}"
        if made != datetime.date.today() and not old.exists():
            old.parent.mkdir(exist_ok=True); shutil.move(str(OUT), str(old))
    doc.save(OUT)
    return len(found), len(gaps_all)


def _selftest():
    assert set(TPL) == set(MC.TEMPLATES), "every motion_cards template needs a description"
    assert template_for("end-card") == "end_card" and template_for("big-number") == "big_number" and template_for("screen-proof") == "screen_card"
    assert template_for("graphic-over-speaker") == "card" and template_for("screen-over-mascot") is None and template_for("mascot-beat") is None
    assert template_for("paste-step") == "paste_step" and template_for("cross-out") == "cross_out"
    assert is_graphic({"build_with": "motion graphics in post"}) and not is_graphic({"build_with": "client footage + motion graphics in post"})
    print("build_motion_master selftest OK")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workspace", action="append"); ap.add_argument("--selftest", action="store_true"); a = ap.parse_args()
    if a.selftest:
        _selftest(); sys.exit()
    ws = [Path(w) for w in a.workspace] if a.workspace else ([p for p in CLIENTS.iterdir() if p.is_dir()] if CLIENTS and CLIENTS.exists() else [])
    n, g = build(ws)
    print(f"motion graphics: {len(MC.TEMPLATES)} templates, {n} brand style(s), {g} learned types without a template -> {OUT}")
