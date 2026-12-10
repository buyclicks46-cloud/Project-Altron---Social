"""Build the SFX Intelligence Master (EditAssetLibrary/_system/edit-asset-intelligence/edit-asset-sfx-intelligence.docx; moved from 06-docs 2026-11-23, owner) from the library database and
references/brand-edit-rules.json. The master tables list exactly the sounds /brand-sound-effect can pick (its engine/pool.py
pickable_pool), one table per sound type, in the layout of the 2026-11-06 edition (landscape A4, navy header rows, striped rows).
The previous file is kept in 06-docs/_old/. Re-run after any library change.
Usage: python build_sfx_master.py [--out <file.docx>]      (system Python: needs python-docx + numpy)"""
import argparse, datetime, json, shutil, sqlite3, sys
from collections import Counter
from pathlib import Path
import numpy as np
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Twips, Inches

HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import assetlib
sys.path.insert(0, str(HERE.parents[1] / "brand-sound-effect" / "engine"))   # sibling skill, same folder on D: and C:
import pool

NAVY, GREY, INK, BLUE, ZEBRA = "1F2A44", "5A6275", "1B1F2A", "2F6FDE", "F3F5F9"
DOT = "  ·  "
ORDER = ["whoosh", "swipe", "impact", "stinger", "riser", "reverse", "notification", "bell", "piano", "sparkle",
         "ui_pop", "ui_click", "mouse", "keyboard", "shutter", "burn", "glitch", "laser"]
SHOW = {"ui_pop": "UI POP", "ui_click": "UI CLICK", "burn": "FILM BURN"}
TRAIT = {"e": ("High-energy", "Calm"), "r": ("Premium", "Casual"), "t": ("Formal", "Playful"), "m": ("Timeless", "Trendy")}
MOOD_FOR = {"soft": "Calm, gentle brands", "aggressive": "High-energy, bold brands", "dark": "Serious, moody brands",
            "bright": "Fresh, young brands", "warm": "Friendly, timeless brands", "cinematic": "Premium, story-led brands",
            "playful": "Casual, fun brands", "clean": "Formal, minimal brands", "gritty": "Raw, street, high-energy brands",
            "premium": "Luxury, high-register brands"}
MASTER_COLS = ["Sound ID", "Sound Name / file", "Sub-Class", "Feel Tags", "Energy", "Best Role", "Avoid With", "Score", "Dur (s)", "Licence", "Notes / Use Cases"]
MASTER_W = [1150, 2500, 1650, 1700, 750, 800, 1750, 560, 620, 880, 3038]          # sums to the 15398 twips between margins


def show(t): return SHOW.get(t, t.upper())
def num(w): return f"{w:+.1f}" if w else "0.0"
def suits(s): return [TRAIT[k][0 if s[k] > 0 else 1] for k in "ertm" if abs(s[k]) >= 0.3]       # brands that pick the type more
def weighs_down(s): return [TRAIT[k][1 if s[k] > 0 else 0] for k in "ertm" if abs(s[k]) >= 0.5]  # brands that pick it clearly less
def listing(xs, none): return ", ".join([xs[0]] + [x.lower() for x in xs[1:]]) if xs else none
def jlist(s):
    try: return json.loads(s) if s else []
    except ValueError: return []


# ---------- docx helpers
def run(p, text, size=9, color=INK, bold=False, italic=False):
    r = p.add_run(text); r.font.name = "Arial"; r._element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
    r.font.size = Pt(size); r.font.color.rgb = RGBColor.from_string(color); r.font.bold = bold; r.font.italic = italic
    return r


def para(doc, text="", size=9, color=INK, bold=False, after=6, style=None):
    p = doc.add_paragraph(style=style); p.paragraph_format.space_after = Pt(after)
    if text: run(p, text, size, color, bold)
    return p


def heading(doc, text, level):
    p = doc.add_heading(level=level); p.paragraph_format.space_after = Pt(6)
    if level == 2: p.paragraph_format.page_break_before = True
    run(p, text, 18 if level == 1 else 15, NAVY if level == 1 else BLUE, bold=True)
    return p


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr(); s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), fill); tcPr.append(s)


def table(doc, header, rows, widths, first_bold=False, body=INK):
    t = doc.add_table(rows=1, cols=len(header)); t.autofit = False
    tblPr = t._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b = OxmlElement(f"w:{side}"); b.set(qn("w:val"), "single"); b.set(qn("w:sz"), "4"); b.set(qn("w:color"), "auto"); borders.append(b)
    mar = OxmlElement("w:tblCellMar")
    for side, w in (("top", 40), ("left", 70), ("bottom", 40), ("right", 70)):
        m = OxmlElement(f"w:{side}"); m.set(qn("w:w"), str(w)); m.set(qn("w:type"), "dxa"); mar.append(m)
    def place(el, before):                                                   # tblPr children have a fixed schema order
        nxt = next((x for x in (tblPr.find(qn(b)) for b in before) if x is not None), None)
        nxt.addprevious(el) if nxt is not None else tblPr.append(el)
    place(borders, ["w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook", "w:tblCaption", "w:tblDescription"])
    place(mar, ["w:tblLook", "w:tblCaption", "w:tblDescription"])
    for i, w in enumerate(widths): t.columns[i].width = Twips(w)
    def fill(cells, values, head, zebra):
        for i, (c, v) in enumerate(zip(cells, values)):
            c.width = Twips(widths[i]); lines = v if isinstance(v, list) else [v]
            p = c.paragraphs[0]; p.paragraph_format.space_after = Pt(0)
            run(p, str(lines[0]), 7.5, "FFFFFF" if head else body, bold=head or (first_bold and i == 0))
            for extra in lines[1:]:                                                  # second line: small grey (file path)
                q = c.add_paragraph(); q.paragraph_format.space_after = Pt(0); run(q, str(extra), 6.5, GREY)
            if head: shade(c, NAVY)
            elif zebra: shade(c, ZEBRA)
    fill(t.rows[0].cells, header, True, False)
    trPr = t.rows[0]._tr.get_or_add_trPr(); h = OxmlElement("w:tblHeader"); h.set(qn("w:val"), "true"); trPr.append(h)   # header repeats on every page
    for n, r in enumerate(rows):
        fill(t.add_row().cells, r, False, n % 2 == 1)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return t


def footer(section):
    p = section.footer.paragraphs[0]; run(p, f"BUY CLICKS{DOT}SFX INTELLIGENCE MASTER FILE{DOT}page ", 8, GREY)
    r = run(p, "", 8, GREY)
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if kind:
            f = OxmlElement("w:fldChar"); f.set(qn("w:fldCharType"), kind); r._r.append(f)
        else:
            it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = text; r._r.append(it)


# ---------- data
def gather():
    R = pool.rules(); P = pool.pickable_pool(R)
    db = sqlite3.connect(f"file:{assetlib.DB_PATH}?mode=ro", uri=True); db.row_factory = sqlite3.Row
    extra = {r["asset_id"]: r for r in db.execute("""select a.asset_id, a.kind, a.path, x.top_type, x.type_score, x.rms_db, m.category, m.use_for, m.avoid_for, m.tags,
        (select role from audio_earshot e where e.asset_id=a.asset_id order by rowid limit 1) as earshot
        from assets a join audio_analysis x using(asset_id) left join sfx_kit_meta m on m.asset_id=a.asset_id""")}
    active = db.execute("""select a.asset_id, a.name, x.top_type, x.type_score, x.peak_db, x.dur_s, m.category from assets a join audio_analysis x using(asset_id)
        left join sfx_kit_meta m on m.asset_id=a.asset_id where a.status='active' and a.kind!='music'""").fetchall()
    return R, P, extra, active


def held_back(R, active, picked):
    why = Counter()
    for r in active:
        if r["asset_id"] in picked: continue
        typ = r["top_type"] if r["type_score"] >= R["min_confidence"] and r["top_type"] in R["sfx_types"] else R["author_category_types"].get(r["category"] or "")
        if r["category"] and typ not in R["sfx_types"]: why["wyzowl sound whose category reels do not use (writing, money, clocks, mechanical props)"] += 1
        elif typ not in R["sfx_types"] and r["type_score"] >= R["min_confidence"]: why[f"a type the brand rules do not use (metal, wood, music-like, crowd ...)"] += 1
        elif typ not in R["sfx_types"]: why["the sound checker is unsure what it is and no pack author labelled it (shared\\sfx\\built-in\\_check-by-ear)"] += 1
        elif r["peak_db"] <= -30: why["too quiet in its first second (peak -30 dB or lower)"] += 1
        else: why["longer than 20 seconds for a short-sound type"] += 1
    return why


def build(out):
    R, P, X, active = gather()
    role_of = {t: role for role, spec in R["roles"].items() for t in spec["types"]}
    rms = np.array([X[s["id"]]["rms_db"] for s in P]); lo, hi = (round(float(v), 1) for v in np.percentile(rms, [33.3, 66.7]))
    by = {t: [] for t in ORDER}
    for s in P: by.setdefault(s["type"], []).append(s)
    types = [t for t in ORDER if by.get(t)] + sorted(t for t in by if t not in ORDER and by[t])
    author = {s["id"] for s in P if X[s["id"]]["type_score"] < R["min_confidence"] or X[s["id"]]["top_type"] not in R["sfx_types"]}
    wz = sum(1 for s in P if X[s["id"]]["category"]); n = len(P); held = held_back(R, active, {s["id"] for s in P})
    ear = sum(1 for s in P if X[s["id"]]["earshot"])
    today = datetime.date.today().strftime("%d %b %Y").lstrip("0")
    lib = assetlib.LIB.parent

    doc = Document(); sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE; sec.page_width, sec.page_height = Twips(16838), Twips(11906)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"): setattr(sec, side, Inches(0.5))
    doc.styles["Normal"].font.name = "Arial"; doc.styles["Normal"].font.size = Pt(9)
    footer(sec)

    # cover
    para(doc, "BUY CLICKS", 13, GREY, True, 6); para(doc, "SFX INTELLIGENCE MASTER FILE", 30, NAVY, True, 5)
    para(doc, "EDIT ASSET LIBRARY EDITION", 15, BLUE, True, 10)
    para(doc, f"{n} Pickable Sounds{DOT}{len(types)} Types{DOT}7 Reel Roles{DOT}Content-Analysed", 12, INK, False, 8)
    names = [show(t).title().replace("Ui ", "UI ") for t in types]
    for i in range(0, len(names), 7): para(doc, DOT.join(names[i:i + 7]), 10.5, GREY, False, 2)
    para(doc, "", after=6)
    para(doc, f"Built from the library database on {today}{DOT}{wz} sounds from the wyzowl CC0 pack{DOT}{n - wz} from older packs", 9.5, GREY, False, 2)
    para(doc, f"Files: EditAssetLibrary\\shared\\sfx\\built-in\\<type>\\{DOT}Built for NotebookLM{DOT}Buy Clicks Edit Asset Intelligence System", 9.5, GREY, False, 4)
    page_break(doc)

    # how a brand picks
    heading(doc, "HOW A BRAND PICKS ITS SOUNDS", 1)
    para(doc, "This file is the sound twin of the Font Intelligence Master. Fonts have a master table per category, and a brand picks the fonts that fit its "
              "personality. Sounds work the same way: one master table per sound type, and a brand picks the sounds that fit its personality and the role "
              "each sound has to play in the reel.")
    para(doc, "The 5 steps the pipeline follows for one brand", 11, NAVY, True, 3)
    for s in ["1. Read the brand. Four personality scores, each 0 to 10: Energy, Register (casual to premium), Tone (playful to formal) and Time (trendy to "
              "timeless). The palette adds warm or cool. The brand's DON'Ts add sound types to block.",
              "2. Weigh every type. Each type has a weight per score (see the Brand Fit Guide). A high-energy brand weighs impacts and risers up. A premium, "
              "formal brand weighs pops and glitches down.",
              "3. Fill the 7 reel roles. Cut (whoosh, swipe), Hit (impact, stinger), Accent (notification, bell, piano, sparkle), UI (pop, click, mouse, "
              "keyboard), Build (riser, reverse), Shutter, Texture (burn, glitch). Each role takes only its own types, so a whoosh is never offered where a hit is needed.",
              "4. Pick the best, then diversify. Inside a role, sounds are ranked by type weight × label confidence + mood fit, and /brand-sound-effect adds "
              "how well the sound matches the moment. A pick that sounds almost the same as one already chosen is skipped.",
              "5. Write the brand's sound kit. The result is {slug}-edit-asset-profile.json and {slug}-sfx-library.json, with a gain level per sound."]:
        para(doc, s, after=3, style="List Paragraph")
    para(doc, "How to read the master tables", 11, NAVY, True, 3)
    table(doc, ["Column", "Meaning"], [
        ["Sound ID", "12-character library ID. It is the key in the database and in every brand profile, and the end of the file name."],
        ["Sound Name / file", "Name (the pack author's name for wyzowl sounds). The grey line under it is the file inside EditAssetLibrary\\shared\\sfx\\built-in\\."],
        ["Sub-Class", "The library kind or the wyzowl author's category. 'earshot:' shows the job label earshot gave the sound where it has one."],
        ["Feel Tags", "Mood labels from content analysis (what it sounds like), plus the author's tags for wyzowl sounds."],
        ["Energy", f"Loudness class inside this library: Soft (RMS below {lo} dB), Medium (up to {hi} dB), Hard (above). A third of the sounds in each."],
        ["Best Role", "The reel role this sound fills, taken from its type: cut, hit, accent, ui, build or shutter."],
        ["Avoid With", "Brands or moments where it does not fit. For wyzowl sounds this is the author's own 'avoid for' note; for the rest it comes from the type's weights."],
        ["Score", "1 to 5: how sure the type label is. 5 = 0.90 or higher, 4 = 0.75 to 0.89, 3 = 0.60 to 0.74, 2 = 0.50 to 0.59, 1 = 0.45 to 0.49. "
                  "'Author' = the sound checker was unsure, so the type comes from the wyzowl author's own category (counted as 0.68, the middle of the checker's sure scores)."],
        ["Dur", "Length in seconds."],
        ["Licence", "CC0* = CC0 per the wyzowl pack author's claim. Unverified = source licence not checked here (licensing is handled by the owner)."],
        ["Notes / Use Cases", "Author's 'use for' notes for wyzowl sounds. For the others, the pack the sound came from."],
    ], [1900, 13498], first_bold=True)
    para(doc, "Which sounds are in this file", 11, NAVY, True, 3)
    for s in [f"Only sounds the pipeline can pick: {n} of the {len(active)} sound effects in the library (the same list /brand-sound-effect ranks).",
              f"{len(author)} of them are typed by the wyzowl author's own category because the sound checker was unsure; the rest by the checker (confidence 0.45 or higher).",
              "A sound must be louder than -30 dB in its first second, except risers and reverse swells, which start quiet on purpose.",
              f"{len(active) - n} sounds are held back (see the last page). {ear} of the {n} also carry an earshot job label; the pipeline picks by type today.",
              "Music is not part of this file. Reels use Instagram trending audio added at posting."]:
        para(doc, s, after=2, style="List Bullet")
    page_break(doc)

    # brand fit guide
    heading(doc, "BRAND FIT GUIDE", 1)
    para(doc, "Weights come straight from the brand rules file (brand-edit-rules.json). A weight is added to the type's base score for each personality point. "
              "Positive means a brand that is HIGH on that trait picks the type more. Negative means a brand that is LOW on it picks the type more. "
              f"A type whose weight is under {R['min_type_weight']} for a brand is never picked.")
    T = R["sfx_types"]
    table(doc, ["Type", "Role", "Base", "Energy", "Register", "Tone", "Time", "Suits brands that are", "Weighs down for brands that are"],
          [[show(t), role_of.get(t, "(none)"), f"{T[t]['base']:.1f}", *(num(T[t][k]) for k in "ertm"),
            listing(suits(T[t]), "Any brand"), listing(weighs_down(T[t]), "None in particular")] for t in ORDER if t in T],
          [1500, 900, 700, 800, 800, 800, 800, 4549, 4549], first_bold=True)
    if any(t not in role_of for t in types):
        para(doc, ", ".join(show(t).title() for t in types if t not in role_of) + " has no role slot, so the pipeline never places it. It stays here so it can be given one later.", 9, GREY)
    para(doc, "Mood weights", 11, NAVY, True, 3)
    para(doc, "Each sound has two mood labels. Their weights are added on top of the type weight (second mood counts half).")
    M = R["sfx_moods"]
    table(doc, ["Mood", "Base", "Energy", "Register", "Tone", "Time", "Best for"],
          [[m.title(), f"{M[m]['base']:.1f}", *(num(M[m][k]) for k in "ertm"), MOOD_FOR.get(m, "")] for m in M],
          [1500, 900, 900, 900, 900, 900, 9398], first_bold=True)
    para(doc, "Brand DON'T words that block sound types", 11, NAVY, True, 3)
    para(doc, "If a brand's guidelines or the --dont option contain one of these words, the listed types are never picked for that brand.")
    table(doc, ["DON'T word", "Types blocked"], [[w, ", ".join(show(t) for t in ts)] for w, ts in R["avoid_keywords"].items()], [2500, 12898], first_bold=True)
    page_break(doc)

    # contents
    heading(doc, "TABLE OF CONTENTS", 1)
    table(doc, ["Sound type", "Sounds", "Role", "Why a brand would pick it"],
          [[show(t), f"{len(by[t])} sounds", role_of.get(t, "(none)"), listing(suits(T[t]), "Any brand") if t in T else ""] for t in types],
          [2500, 1500, 1500, 9898], first_bold=True)
    para(doc, f"TOTAL: {n} sounds{DOT}{len(types)} types{DOT}{wz} from the wyzowl pack (CC0*){DOT}{n - wz} from older packs (Unverified)", 10, NAVY, True)

    # master tables
    def score(s):
        if s["id"] in author: return "Author"
        c = s["conf"]; return f"{5 if c >= .9 else 4 if c >= .75 else 3 if c >= .6 else 2 if c >= .5 else 1}/5"
    for t in types:
        heading(doc, f"{show(t)}{DOT}{len(by[t])} sounds", 2)
        p = para(doc, after=4); run(p, f"Role: {role_of.get(t, '(none)')}", 9, BLUE)
        run(p, f"   ·   Suits brands that are {listing(suits(T[t]), 'any brand').lower()}   ·   Weighs down for {listing(weighs_down(T[t]), 'none in particular').lower()}", 9, GREY)
        rows = []
        for s in sorted(by[t], key=lambda s: (s["id"] in author, -s["conf"], s["name"].lower())):
            x = X[s["id"]]; tags = [m for m in (s["mood"], s["mood2"]) if m]
            tags += [w for w in jlist(x["tags"]) if w not in tags and w not in t][:3]
            sub = x["category"].replace("-", " ").capitalize() if x["category"] else x["kind"]
            if x["earshot"]: sub += f" · earshot: {x['earshot']}"
            avoid = ", ".join(jlist(x["avoid_for"])) or (listing(weighs_down(T[t]), "") + " brands" if weighs_down(T[t]) else "—")
            e = "Soft" if x["rms_db"] < lo else "Medium" if x["rms_db"] <= hi else "Hard"
            rows.append([s["id"], [s["name"], str(Path(s["path"]).relative_to(lib / "shared" / "sfx" / "built-in"))], sub, ", ".join(tags), e, role_of.get(t, "(no role)"),
                         avoid, score(s), f"{s['dur']:.2f}", "CC0*" if (s["rights"] or "").startswith("cc0") else "Unverified",
                         "; ".join(jlist(x["use_for"])) or s["pack"]])
        table(doc, MASTER_COLS, rows, MASTER_W, body=GREY)

    # not in this file
    heading(doc, "NOT IN THIS FILE", 1)
    para(doc, f"{len(active) - n} of the {len(active)} sound effects are in the library but not in the master tables, because the pipeline would skip them today:")
    for reason, k in held.most_common(): para(doc, f"{k}: {reason}.", after=2, style="List Bullet")
    para(doc, "They are not deleted. They stay in EditAssetLibrary\\shared\\sfx\\built-in and join the master tables once they get a type the rules know "
              "(for example a by-ear label for the _check-by-ear sounds); then rebuild this file.", after=8)
    para(doc, "Sources of truth", 11, NAVY, True, 3)
    for s in ["Database: EditAssetLibrary\\_system\\edit_assets.db (tables assets, audio_analysis, audio_earshot, sfx_kit_meta).",
              "Brand rules: edit-asset-intelligence\\references\\brand-edit-rules.json. Pickable list: brand-sound-effect\\engine\\pool.py.",
              "wyzowl pack: github.com/wyzowl/sfx-kit (CC0 1.0, commit 92780e7); its notes are kept in EditAssetLibrary\\shared\\sfx\\built-in\\_pack-docs\\wyzowl-sfx-kit.",
              "This file: edit-asset-intelligence\\scripts\\build_sfx_master.py (re-run after any library change)."]:
        para(doc, s, after=2, style="List Bullet")

    doc.settings.element.find(qn("w:zoom")).set(qn("w:percent"), "100")   # python-docx's template leaves this out; the schema requires it
    out.parent.mkdir(parents=True, exist_ok=True)
    made = datetime.date.fromtimestamp(out.stat().st_mtime) if out.exists() else None
    if made and made != datetime.date.today():                               # keep one copy per earlier edition, not every same-day rebuild
        old = out.parent / "_old" / f"{out.stem}-{made.isoformat()}{out.suffix}"
        old.parent.mkdir(exist_ok=True)
        if not old.exists(): shutil.copy2(out, old); print("previous edition kept:", old)
    doc.save(out)
    print(f"written {out}: {n} sounds in {len(types)} type tables; held back {len(active) - n}; energy cut-offs {lo} / {hi} dB")
    return n, {t: len(by[t]) for t in types}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=str(assetlib.LIB / "edit-asset-intelligence" / "edit-asset-sfx-intelligence.docx")); a = ap.parse_args()
    n, per = build(Path(a.out))
    assert n == sum(per.values())                                       # every pickable sound lands in exactly one type table
    roles = {t for spec in pool.rules()["roles"].values() for t in spec["types"]}
    assert roles and set(per) - {"laser"} <= roles, "a sound type lost its role"   # laser is the one type with no role slot
