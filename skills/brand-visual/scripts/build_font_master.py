"""Build the Google Fonts master (FontLibrary/font-master.json + font-master.xlsx): one row per Latin Google Fonts family, Google data only.
Sources: the local Google Fonts repo (METADATA.pb, font files, licences), Google's tag scores (tags/all/families.csv), and measurements of the real font files
(re-used from references/fonts/google-fonts-index.json when that family was already measured, else measured here from the local file at weight 400).
Every rating is a written rule on a measurement or a Google tag (see RULES); a missing input gives 'not rated', never a guess. No Canva data is read.
Usage: python build_font_master.py [--repo <fonts-main dir>] [--out <FontLibrary dir>] [--workers 8]"""
import argparse, io, json, os, re
from bisect import bisect_right
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import build_font_scores as bfs

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ.get("GOOGLE_FONTS_REPO", str(Path.home() / ".claude-video-skills-data" / "google-fonts")))
OUT = Path(os.environ.get("FONT_LIBRARY", str(Path(__file__).resolve().parents[3] / "Master Assets" / "Font Assets")))
INDEX = HERE.parent / "references" / "fonts" / "google-fonts-index.json"
NAMED_SCRIPT = re.compile(r"\b(Tamil|Telugu|Kannada|Malayalam|Oriya|Odia|Bengali|Bangla|Gujarati|Gurmukhi|Devanagari|Sinhala|Arabic|Hebrew|Thai|Lao|Khmer|Myanmar|Tibetan|Armenian|Georgian|Ethiopic|Cherokee|Japanese|Korean)\b")   # fonts named for another script
CJK = {"Jpan", "Kore", "Hans", "Hant", "Hani"}   # Latin there is incidental to a CJK design
MEASURED = ("ink", "xh", "cap", "avg_w", "italic_angle", "contrast", "square", "lean")
DECOR = ("Theme/Wacky", "Theme/Blobby", "Theme/Distressed", "Theme/Pixel", "Theme/Blackletter", "Theme/Stencil", "Theme/Inline", "Theme/Medieval", "Theme/Woodtype", "Theme/Art", "Theme/Brush")
JOBS = {"poster_headline": "Poster: headline", "poster_support": "Poster: short support line", "poster_price": "Poster: price / offer", "poster_cta": "Poster: CTA",
        "carousel_title": "Carousel: slide title", "carousel_body": "Carousel: body paragraph (phone size)", "carousel_steps": "Carousel: step numbers",
        "story_big_words": "Story: 2-6 big words", "story_sticker": "Story: sticker labels", "reel_captions": "Reel: on-screen captions at speed", "reel_hook": "Reel: hook text, first 2 s"}
RULES = [
    ("Latin only", "Kept: families with the 'latin' subset (METADATA.pb), except fonts named for another script (e.g. Noto Sans Tamil), CJK-first fonts and SYMBOLS fonts. Multi-script fonts with full Latin (Poppins, Hind, Baloo 2) are kept."),
    ("Measurements", "From the real font file at weight 400 (variable fonts pinned to wght 400): x-height ratio = x height / H height, width = mean lowercase advance / em, stroke weight (ink) = ink per unit width x x-height, contrast = vertical stem / horizontal stroke of 'o', lean = slant of 'l'."),
    ("Hard fails for small text", "script (Google Script/* tag >= 50 or category Handwriting), slanted (|italic angle| > 1 or lean > .08), decorative (Google Theme tag >= 50: Wacky, Blobby, Distressed, Pixel, Blackletter, Stencil, Inline, Medieval, Woodtype, Art, Brush), caps-only (x-height ratio >= .95)."),
    ("Small text (body paragraph)", "poor if any hard fail. Else the worst of: x-height ratio good >= .68 / OK >= .62; stroke weight good .33-.50 / OK .28-.60; width good .45-.60 / OK .42-.66; contrast good <= 3.0 / OK <= 4.0; category Display caps it at OK."),
    ("Big text (headline, 2-6 big words, price)", "good if a 700+ weight exists or stroke weight at 400 >= .50, and not script. poor if thin only (no 500+ weight and stroke weight < .33). Else OK. Price and step numbers are poor without digits 0-9."),
    ("Hook in first 2 s", "good if big text is good and not decorative, not slanted, contrast <= 4.0. poor if script or big text poor. Else OK."),
    ("Slide title", "good if big text good and not script/slanted/decorative; OK if big text OK and not script; else poor."),
    ("Support line", "good if small text good, or OK with a 500+ weight; OK if small text OK or only failed on soft limits; poor on a hard fail."),
    ("CTA / sticker label", "poor if script, slanted or decorative (caps-only is fine). good if small text is not poor and a 600+ weight exists. Else OK."),
    ("Reel captions", "good if small text good and a 600+ weight exists; OK if small text OK; else poor."),
    ("Personality", "Google Expressive tags scoring >= 65 at weight 400, highest first (max 4)."),
    ("Era", "Google 'Vintage' score: >= 60 Vintage, <= 20 Contemporary, else Neutral; no score = not rated."),
    ("Quality score (1-5)", "Mean of Google's four Quality tags (Concept, Drawing, Spacing, Wordspace) / 20."),
    ("Avoid pairing (hard)", "script with script or decorative display; decorative display with decorative display or script; heavy (stroke >= .60) with heavy; high-contrast serif (contrast >= 3.5) with high-contrast serif; slab with slab."),
    ("Avoid pairing (soft)", "same Google build class (e.g. Sans/Rounded + Sans/Rounded) from two different families: too alike to read as a deliberate pair."),
    ("Not rated", "Any job whose inputs are missing (family could not be measured)."),
]

def meta(path):
    t = path.read_text(encoding="utf-8")
    one = lambda k: (re.search(rf'^{k}: "?([^"\n]*)"?$', t, re.M) or [None, None])[1]
    fonts = [dict(style=re.search(r'style: "(\w+)"', b).group(1), weight=int(re.search(r"weight: (\d+)", b).group(1)), file=re.search(r'filename: "([^"]+)"', b).group(1))
             for b in re.findall(r"^fonts \{(.*?)^\}", t, re.M | re.S)]
    axes = {m[0]: (float(m[1]), float(m[2])) for m in re.findall(r'axes \{\s*tag: "(\w+)"\s*min_value: ([\d.]+)\s*max_value: ([\d.]+)', t)}
    return dict(family=one("name"), designer=one("designer"), license=one("license"), category=(one("category") or "").replace("_", " ").title(), date_added=one("date_added"),
                classifications=re.findall(r'^classifications: "(\w+)"', t, re.M), stroke=one("stroke"), subsets=re.findall(r'^subsets: "([\w-]+)"', t, re.M),
                primary_script=one("primary_script"), fonts=fonts, axes=axes)

def weights_of(m):
    w = {f["weight"] for f in m["fonts"] if f["style"] == "normal"}
    if "wght" in m["axes"]: lo, hi = m["axes"]["wght"]; w |= {x for x in range(100, 1001, 100) if lo <= x <= hi}
    return sorted(w)

def regular_file(d, m):
    normal = [f for f in m["fonts"] if f["style"] == "normal"] or m["fonts"]
    return d / min(normal, key=lambda f: abs(f["weight"] - 400))["file"]

def local_measure(args):
    """measure one family from its local file (weight 400) and read its glyph coverage; returns (folder, dict)"""
    folder, fpath, axes = args
    from fontTools.ttLib import TTFont
    import build_font_index as bfi
    out = {}
    try:
        f = TTFont(fpath); cm = f.getBestCmap()
        out["glyphs"] = {"digits": all(ord(c) in cm for c in "0123456789"), "rupee": 0x20B9 in cm, "dollar": ord("$") in cm, "percent": ord("%") in cm}
        if axes is not None:
            if "fvar" in f:
                from fontTools.varLib import instancer
                lo, hi = axes.get("wght", (400, 400))
                f = instancer.instantiateVariableFont(f, {t: (min(max(400, lo), hi) if t == "wght" else None) for t in axes})
            b = io.BytesIO(); f.save(b); out.update(bfi.metrics(b.getvalue()))
    except Exception as e: out["measure_error"] = str(e)[:80]
    return folder, out

def tag400(v, group): return {k: bfs.at(r, 400) for k, r in v["google"].get(group, {}).items()}   # Google tag score at weight 400

def worst(*r): return max(r, key=["good", "OK", "poor"].index)

def rate(v):
    """job ratings + flags from measurements and Google tags; see RULES"""
    phys, theme = tag400(v, "physical"), tag400(v, "subject")
    flags = []
    script = v["category"] == "Handwriting" or any(k.startswith("Script") and s >= 50 for k, s in phys.items())
    if script: flags.append("script")
    if v.get("ink") is None: return {j: "not rated" for j in JOBS}, flags + ["not measured"]
    xr, ink, w, con = v["xh"] / v["cap"], v["ink"], v["avg_w"], v["contrast"]
    slanted = abs(v["italic_angle"]) > 1 or abs(v["lean"]) > .08
    decor = [k.split("/")[1] for k in DECOR if theme.get(k, 0) >= 50]
    caps = xr >= .95
    flags += ["slanted"] * slanted + [f"decorative ({', '.join(decor)})"] * bool(decor) + ["caps-only"] * caps
    hard = script or slanted or bool(decor) or caps
    soft = [("x-height", "good" if xr >= .68 else "OK" if xr >= .62 else "poor"), ("stroke", "good" if .33 <= ink <= .50 else "OK" if .28 <= ink <= .60 else "poor"),
            ("width", "good" if .45 <= w <= .60 else "OK" if .42 <= w <= .66 else "poor"), ("contrast", "good" if con <= 3.0 else "OK" if con <= 4.0 else "poor"),
            ("display", "OK" if v["category"] == "Display" else "good")]
    small = "poor" if hard else worst(*(r for _, r in soft))
    flags += [f"{n} {r}" for n, r in soft if r != "good" and n != "display"]
    top = max(v["weights"]) if v["weights"] else 400
    big = "poor" if top < 500 and ink < .33 else "good" if (top >= 700 or ink >= .50) and not script else "OK"
    digits = v["glyphs"].get("digits")
    label_bad = script or slanted or bool(decor)
    r = dict(carousel_body=small, poster_headline=big, story_big_words=big,
             reel_hook="poor" if script or big == "poor" else "good" if big == "good" and not decor and not slanted and con <= 4.0 else "OK",
             carousel_title="good" if big == "good" and not label_bad else "OK" if big != "poor" and not script else "poor",
             poster_support="poor" if hard else "good" if small == "good" or (small == "OK" and top >= 500) else "OK",
             poster_cta="poor" if label_bad else "good" if small != "poor" and top >= 600 else "OK",
             reel_captions="good" if small == "good" and top >= 600 else "OK" if small == "OK" else "poor")
    r["story_sticker"] = r["poster_cta"]
    r["poster_price"] = "poor" if not digits or big == "poor" else "OK" if script else big
    r["carousel_steps"] = "poor" if not digits or big == "poor" else "OK" if script else big
    if digits is None: r["poster_price"] = r["carousel_steps"] = "not rated"
    return {j: r[j] for j in JOBS}, flags

def pairing(v):
    """pair_class = what this font is; avoid = classes it should not be paired with (hard) + its build class (soft)"""
    phys = tag400(v, "physical"); cls = set()
    if "script" in v["flags"]: cls.add("script")
    elif v["category"] == "Display" or any(f.startswith("decorative") for f in v["flags"]): cls.add("decorative display")
    if (v.get("ink") or 0) >= .60: cls.add("heavy")
    if v["category"] == "Serif" and (v.get("contrast") or 0) >= 3.5: cls.add("high-contrast serif")
    if v.get("stroke") == "SLAB_SERIF" or any(k.startswith("Slab") and s >= 50 for k, s in phys.items()): cls.add("slab")
    hard = {"script": {"script", "decorative display"}, "decorative display": {"decorative display", "script"}, "heavy": {"heavy"}, "high-contrast serif": {"high-contrast serif"}, "slab": {"slab"}}
    build = sorted(k for k, s in phys.items() if s >= 70 and k.split("/")[0] in ("Sans", "Serif", "Slab", "Script", "Monospace"))
    return sorted(cls), sorted(set().union(*(hard[c] for c in cls))), build

def clash(a, b):
    """pair check used by pick_fonts.py: ('hard'|'soft'|None, reason)"""
    h = [f"{a['family']} avoids {c}" for c in a["avoid"] if c in b["pair_class"]] + [f"{b['family']} avoids {c}" for c in b["avoid"] if c in a["pair_class"]]
    if h: return "hard", "; ".join(h)
    same = set(a["build"]) & set(b["build"])
    return ("soft", "same build: " + ", ".join(sorted(same))) if same and a["family"] != b["family"] else (None, "")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--repo", default=str(REPO)); ap.add_argument("--out", default=str(OUT)); ap.add_argument("--workers", type=int, default=8); a = ap.parse_args()
    repo, out = Path(a.repo), Path(a.out); out.mkdir(parents=True, exist_ok=True)
    idx = json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else {}
    tags = bfs.load(str(repo / "tags" / "all" / "families.csv"))
    rows, todo, skipped = {}, [], 0
    for lic in ("ofl", "apache", "ufl"):
        for d in sorted((repo / lic).iterdir()):
            if not (d / "METADATA.pb").exists(): continue
            m = meta(d / "METADATA.pb")
            if "latin" not in m["subsets"] or NAMED_SCRIPT.search(m["family"]) or (m["primary_script"] or "Latn") in CJK or "SYMBOLS" in m["classifications"]: skipped += 1; continue
            old = idx.get(m["family"], {}); have = all(old.get(k) is not None for k in MEASURED)
            v = dict(family=m["family"], category=m["category"], classifications=[c.title() for c in m["classifications"]], stroke=m["stroke"], weights=weights_of(m),
                     italic=any(f["style"] == "italic" for f in m["fonts"]), axes=sorted(m["axes"]), designer=m["designer"], main_script=m["primary_script"] or "Latn", license=m["license"], date_added=m["date_added"],
                     folder=f"{lic}/{d.name}", files=[f["file"] for f in m["fonts"]], popularity=old.get("popularity"), google=tags.get(m["family"], {}),
                     **({k: old[k] for k in MEASURED} if have else {}), measured_from="google-fonts-index" if have else "local file")
            rows[d.name] = v
            todo.append((d.name, str(regular_file(d, m)), None if have else m["axes"]))
    with ProcessPoolExecutor(a.workers) as ex:
        for folder, res in ex.map(local_measure, todo, chunksize=8): rows[folder].update(res)
    inks = sorted(v["ink"] for v in rows.values() if v.get("ink") is not None)
    for v in rows.values():
        v.setdefault("glyphs", {})
        v["jobs"], v["flags"] = rate(v)
        v["pair_class"], v["avoid"], v["build"] = pairing(v)
        feel = v["google"].get("feel", {})
        v["personality"] = [k for k, s in sorted(((k, bfs.at(r, 400)) for k, r in feel.items()), key=lambda x: -x[1]) if s >= 65][:4]
        vin = bfs.at(feel["Vintage"], 400) if "Vintage" in feel else None
        v["era"] = "not rated" if vin is None else "Vintage" if vin >= 60 else "Contemporary" if vin <= 20 else "Neutral"
        q = [r["score"] for r in v["google"].get("quality", {}).values() if "score" in r]
        v["quality"] = round(sum(q) / len(q) / 20, 1) if q else None
        v["use"] = [k.split("/")[-1] for k, s in tag400(v, "subject").items() if s >= 50] + [k for k, s in tag400(v, "occasion").items() if s >= 70]
        ws = {}
        for role, w in (("heading", 700), ("body", 400)):
            p = {k: bfs.word_value(feel, k, w) for k in bfs.WORDS} if feel else {}
            if "Vintage" in feel: p["modern"] = round(100 - bfs.at(feel["Vintage"], w), 1)
            if v.get("ink") is not None: p["bold"] = round(100 * bisect_right(inks, v["ink"]) / len(inks), 1); p["soft"] = round(100 - p["bold"], 1)
            ws[role] = {k: x for k, x in p.items() if x is not None}
        v["word_scores"] = ws
        v["best_role"] = [r for r, j in (("heading", "poster_headline"), ("body", "carousel_body"), ("caption", "reel_captions")) if v["jobs"][j] == "good"]
    fams = {v["family"]: v for v in sorted(rows.values(), key=lambda v: v["family"])}
    check(fams)
    doc = dict(source="Google Fonts only (local repo METADATA.pb + font files, Google tag scores, measurements). No Canva data.", repo=str(repo), jobs=JOBS, rules=dict(RULES), families=fams)
    (out / "font-master.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    write_xlsx(out / "font-master.xlsx", fams)
    bad = [k for k, v in fams.items() if v.get("ink") is None]
    print(f"FONT_MASTER_DONE {len(fams)} Latin families ({skipped} non-Latin skipped), {sum(v['measured_from'] == 'local file' for v in fams.values())} measured locally, {len(bad)} not measured {bad[:8]}")

def check(f):
    """known fonts must come out the way a designer would rate them; the build stops if a rule change breaks this"""
    J = lambda n, j: f[n]["jobs"][j]
    assert J("Inter", "carousel_body") == J("Nunito", "carousel_body") == J("Lora", "carousel_body") == "good"
    assert J("Oswald", "carousel_body") == J("Modak", "carousel_body") == J("Playfair Display", "carousel_body") == J("Caveat", "carousel_body") == "poor"
    assert J("Oswald", "poster_headline") == J("Modak", "poster_headline") == J("DynaPuff", "poster_headline") == J("Fredoka", "poster_headline") == "good"
    assert J("DynaPuff", "reel_captions") == "poor" and J("Caveat", "reel_hook") == "poor" and J("Inter", "reel_captions") == "good"
    assert clash(f["DynaPuff"], f["Modak"])[0] == "hard" and clash(f["Caveat"], f["Pacifico"])[0] == "hard"
    assert clash(f["Fredoka"], f["Nunito"])[0] == "soft" and clash(f["Fredoka"], f["Inter"])[0] is None

def write_xlsx(path, fams):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    fill = {"good": PatternFill("solid", fgColor="C6EFCE"), "OK": PatternFill("solid", fgColor="FFEB9C"), "poor": PatternFill("solid", fgColor="FFC7CE"), "not rated": PatternFill("solid", fgColor="E7E6E6")}
    wb = Workbook(); ws = wb.active; ws.title = "Fonts"
    head = ["Family", "Category", "Build (Google)", "Weights", "Variable axes", "Italic", "Personality (Google)", "Era (Google)", "Quality 1-5 (Google)", "Use / themes (Google)",
            "x-height ratio", "Width", "Stroke weight", "Contrast", "Digits", "Rupee sign"] + list(JOBS.values()) + ["Best role", "Is (pair class)", "Avoid pairing with", "Flags", "Popularity rank", "Licence", "Repo folder"]
    ws.append(head)
    for v in fams.values():
        g = v["glyphs"]; m = v.get("ink") is not None
        ws.append([v["family"], v["category"], ", ".join(v["build"]), ", ".join(map(str, v["weights"])), ", ".join(v["axes"]), "yes" if v["italic"] else "no", ", ".join(v["personality"]) or "not rated", v["era"],
                   v["quality"] if v["quality"] is not None else "not rated", ", ".join(v["use"]),
                   round(v["xh"] / v["cap"], 3) if m else "not measured", v.get("avg_w", "not measured"), v.get("ink", "not measured"), v.get("contrast", "not measured"),
                   {True: "yes", False: "no"}.get(g.get("digits"), "not checked"), {True: "yes", False: "no"}.get(g.get("rupee"), "not checked")]
                  + [v["jobs"][j] for j in JOBS] + [", ".join(v["best_role"]), ", ".join(v["pair_class"]), ", ".join(v["avoid"] + [f"(soft) {b}" for b in v["build"]]), "; ".join(v["flags"]), v["popularity"], v["license"], v["folder"]])
    j0 = 17
    for row in ws.iter_rows(min_row=2, min_col=j0, max_col=j0 + len(JOBS) - 1):
        for c in row: c.fill = fill.get(c.value, fill["not rated"])
    for c in ws[1]: c.font = Font(bold=True); c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "B2"; ws.auto_filter.ref = ws.dimensions; ws.row_dimensions[1].height = 48
    for i, h in enumerate(head, 1): ws.column_dimensions[get_column_letter(i)].width = 26 if i == 1 else 14 if i >= j0 and i < j0 + len(JOBS) else 18
    fs = wb.create_sheet("Google feel scores")
    names = sorted({k for v in fams.values() for k in v["google"].get("feel", {})})
    fs.append(["Family"] + [f"{n} (0-100, wght 400)" for n in names])
    for v in fams.values():
        feel = v["google"].get("feel", {}); fs.append([v["family"]] + [round(bfs.at(feel[n], 400)) if n in feel else "" for n in names])
    fs.freeze_panes = "B2"
    rs = wb.create_sheet("Rules"); rs.append(["Column / rating", "How it is worked out"])
    for r in RULES: rs.append(list(r))
    rs.append(["Source", "Google Fonts repo on disk (fonts-main), Google tag scores tags/all/families.csv. The Canva master was used only as a model for which columns to have; no Canva data is in this sheet."])
    rs.column_dimensions["A"].width = 36; rs.column_dimensions["B"].width = 140
    wb.save(path)

if __name__ == "__main__":
    main()
