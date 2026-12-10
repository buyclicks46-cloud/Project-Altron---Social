"""Set the exact copy on a rendered image in the brand's REAL font files, deterministically (sibling of stamp_logo.py).

Why: image models draw letterforms imprecisely (wrong font, wrong spelling, wrong glyphs). The designer skills reserve clean zones and
describe each text block in a layout file; this script sets the text afterwards, so the brand font and the copy are always exact.

Usage:
  python stamp_text.py <image> --layout <layout.json> --context <_brand_context.json> [--fonts-dir <00-client-files/fonts>] [--out <path>] [--slide N]

layout.json (written by the designer):  {"text_zones": [ {"id":"hook","role":"heading|body|caption","job":"poster_headline (optional, see font master)","text":"...","x_pct":0.08,"y_pct":0.10,"w_pct":0.84,"h_pct":0.22,
   "align":"left|center|right","valign":"top|middle|bottom","color":"#RRGGBB","uppercase":true,"weight":"bold|regular","max_lines":3,"max_size_pct":0.09,"slide":1} ]}
  * x/y = top-left of the box as a fraction of canvas width/height; w/h = box size as a fraction. `slide` (optional) limits a block to one carousel slide / story frame (use --slide).
  * The text is NEVER changed except by `uppercase`. It is wrapped and the font size shrinks to fit the box.
  * Stacked headline (owner, 2026-12-09): a zone with "lines": [{"text":"THEY DO","color":"#F4F1EE"}, {"text":"YES.","color":"#F94D19","max_size_pct":0.15}]
    instead of "text". Each line gets the biggest size of the real font that fills the box width (capped by its max_size_pct, default the
    zone's, default 0.15), so short lines grow and the size comes from the font's own letter widths. Lines stack on their ink with "gap_pct"
    (default 0.012 of the height); if the stack is taller than h_pct every size shrinks by the same factor. The report gives each line's size
    and "ends_y_pct", where the next block can start.
  * "box": {"fill":"#F94D19","radius":"full"|px,"glow":true,"pad_x":0.25,"pad_y":0.12} draws a filled rounded box (a CTA pill) on the zone
    before its text; the text is set inside it, padded by pad_x / pad_y times the box height.
  * Type treatments (owner, 2026-12-09; taken from the brand's typography reference pictures, never their font):
      per stack line: "weight": 300-900 (that weight of the same family), "outline": {"color":"#F4F1EE","width_pct":0.07} (sticker outline),
      "highlight": {"fill":"#F94D19","pad_pct":0.12,"cursor":true} (the line looks selected, optional mouse cursor at its end);
      per stack zone: "rule": {"color":"#F94D19","width_pct":0.004,"length_pct":0.14,"gap_pct":0.022} (a short separator line under the stack);
      any zone: "opacity": 0.12 (a faint giant word or letter behind the design).
  * Type rules (GraphiqVibe 'Pro Typography Tips', owner 2026-12-09): the report ends with "type_checks": headline at least 4x the body size
    (5x for layouts, up to 15x on posters), heading and body weights at least 300 apart (skip a weight), all left-aligned blocks on one edge,
    two font families at most. A single word left alone on a last line is fixed by re-wrapping narrower; flagged only if that fails.
  python stamp_text.py --selftest
Fonts: a zone's `job` (e.g. poster_headline, carousel_body, reel_captions) -> family + weight from brand_ruleset.typography.picks.job_fonts (set from the Google font master);
  without a job, role heading/body/caption -> family from picks (font files from picks.font_files, or --fonts-dir).
Exit codes: 0 ok | 3 a block did not fit even at the minimum size (still drawn, flagged) | 4 a block was NOT drawn: font file missing or the font lacks a character in the copy (for example the rupee sign).
Prints a JSON report per block: font file, size, lines, overflow, contrast ratio, warnings. Contrast below 3:1 against the pixels under the box is flagged, not silently drawn."""
import argparse, json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

try: from fontTools.ttLib import TTFont
except Exception: TTFont = None

def lum(rgb):
    f = lambda c: (c / 255 / 12.92) if c / 255 <= .03928 else (((c / 255 + .055) / 1.055) ** 2.4)
    return .2126 * f(rgb[0]) + .7152 * f(rgb[1]) + .0722 * f(rgb[2])

def pick_file(paths, weight):
    num = weight if isinstance(weight, int) else 700 if weight == "bold" else 400
    want = {100: "Thin", 200: "ExtraLight", 300: "Light", 400: "Regular", 500: "Medium", 600: "SemiBold", 700: "Bold", 800: "ExtraBold", 900: "Black"}[min(900, max(100, round(num / 100) * 100))]
    for p in paths:
        if p.endswith(f"-{want}.ttf"): return p, None
    for p in paths:
        if ("VariableFont" in p or "[" in Path(p).name) and "Italic" not in p: return p, num   # Google download names and local-repo names (Fredoka[wdth,wght].ttf)
    return (paths[0], None) if paths else (None, None)

def load(path, var, size):
    f = ImageFont.truetype(path, size)
    if var:
        try: f.set_variation_by_axes([max(a["minimum"], min(a["maximum"], var)) if a["name"] in (b"Weight", "Weight") else a["default"] for a in f.get_variation_axes()])
        except Exception: pass
    return f

def missing_glyphs(path, text):
    if TTFont is None: return []
    cm = TTFont(path).getBestCmap()
    return sorted({c for c in text if not c.isspace() and ord(c) not in cm})

def wrap(text, font, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if font.getlength(t) <= width or not cur: cur = t
        else: lines.append(cur); cur = w
    return lines + ([cur] if cur else [])

def draw_box(im, box, x, y, w, h):
    from PIL import ImageFilter
    W, H = im.size; rad = h / 2 if box.get("radius", "full") == "full" else float(box["radius"])
    col = box.get("fill", "#000000").lstrip("#"); rgb = tuple(int(col[i:i + 2], 16) for i in (0, 2, 4))
    if box.get("glow"):
        m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).rounded_rectangle((x - 6, y - 6, x + w + 6, y + h + 6), rad + 6, fill=170)
        im.paste(Image.new("RGBA", (W, H), rgb + (255,)), (0, 0), m.filter(ImageFilter.GaussianBlur(22)))
    Q = 4; m = Image.new("L", (W * Q, H * Q), 0); ImageDraw.Draw(m).rounded_rectangle((x * Q, y * Q, (x + w) * Q, (y + h) * Q), rad * Q, fill=255)
    im.paste(Image.new("RGBA", (W, H), rgb + (255,)), (0, 0), m.resize((W, H), Image.LANCZOS))   # drawn 4x then scaled: smooth edge

def wnum(wt): return wt if isinstance(wt, int) else 700 if wt == "bold" else 400

def rgb_of(hexs): c = hexs.lstrip("#"); return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))

def stack(d, z, path, var, x, y, w, h, W, H, ff=()):
    """Stacked headline: every line as big as the real font allows inside the width; sizes come from the font's letter widths."""
    up = z.get("uppercase"); gap = z.get("gap_pct", .012) * H; lines = [dict(l, text=l["text"].upper() if up else l["text"]) for l in z["lines"]]
    pv = [pick_file(list(ff), l["weight"]) if l.get("weight") and ff else (path, var) for l in lines]   # a line may use another weight of the family
    sw = lambda l, s: int(s * (l.get("outline") or {}).get("width_pct", .07)) if l.get("outline") else 0
    def fit(cap, l, pp):
        s = int(cap)
        while s > 8 and load(*pp, s).getlength(l["text"]) + 2 * sw(l, s) > w: s -= 1
        return s
    sizes = [fit(l.get("max_size_pct", z.get("max_size_pct", .15)) * H, l, pp) for l, pp in zip(lines, pv)]
    def inks(sz): return [load(*pp, s).getbbox(l["text"], stroke_width=sw(l, s)) for s, l, pp in zip(sz, lines, pv)]
    total = lambda sz: sum(b[3] - b[1] for b in inks(sz)) + gap * (len(lines) - 1)
    if total(sizes) > h: k = h / total(sizes); sizes = [max(9, int(s * k)) for s in sizes]
    cur, out = y, []
    for s, l, b, pp in zip(sizes, lines, inks(sizes), pv):
        f = load(*pp, s); rgb = rgb_of(l.get("color", z.get("color", "#FFFFFF"))); k = sw(l, s)
        lw = f.getlength(l["text"]) + 2 * k; lx = x + k + {"left": 0, "center": (w - lw) / 2, "right": w - lw}.get(z.get("align", "left"), 0)
        hl = l.get("highlight")
        if hl:   # the line looks selected: a box behind its ink, optional cursor at the end
            pad = s * hl.get("pad_pct", .12); bx = (lx + b[0] - pad, cur - pad * .6, lx + b[2] + pad, cur + (b[3] - b[1]) + pad * .6)
            d.rectangle(bx, fill=rgb_of(hl.get("fill", "#F94D19")) + (255,))
            if hl.get("cursor"):
                cx, cy, u = bx[2] - pad * .2, bx[3] - pad * .2, s * .18
                d.polygon([(cx, cy), (cx, cy + 1.6 * u), (cx + .45 * u, cy + 1.2 * u), (cx + .8 * u, cy + 1.9 * u), (cx + 1.05 * u, cy + 1.75 * u), (cx + .7 * u, cy + 1.08 * u), (cx + 1.25 * u, cy + 1.05 * u)], fill=(255, 255, 255, 255), outline=(0, 0, 0, 255))
        o = l.get("outline")
        d.text((lx, cur - b[1]), l["text"], font=f, fill=rgb + (255,), stroke_width=k, stroke_fill=(rgb_of(o.get("color", "#F4F1EE")) + (255,)) if o else None)
        out.append({"text": l["text"], "size_px": s, "weight": l.get("weight") or pp[1]}); cur += (b[3] - b[1]) + gap
    cur -= gap
    ru = z.get("rule")
    if ru:   # short separator line under the stack (grouping)
        cur += ru.get("gap_pct", .022) * H; d.rectangle((x, cur, x + ru.get("length_pct", .14) * W, cur + max(2, ru.get("width_pct", .004) * H)), fill=rgb_of(ru.get("color", "#F94D19")) + (255,))
        cur += max(2, ru.get("width_pct", .004) * H)
    return dict(drawn=True, font=Path(path).name + (f" (variable, wght {var})" if var else ""), stack=out, ends_y_pct=round(cur / H, 4), overflow=False)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("image"); ap.add_argument("--layout", required=True); ap.add_argument("--context"); ap.add_argument("--fonts-dir")
    ap.add_argument("--out"); ap.add_argument("--slide", type=int)
    ap.add_argument("--blank", help="WxH: ignore <image>, draw on a transparent canvas of this size and save it to --out (a text layer to overlay on video); contrast is not checked"); a = ap.parse_args()
    zones = json.loads(Path(a.layout).read_text(encoding="utf-8")).get("text_zones", [])
    zones = [z for z in zones if a.slide is None or z.get("slide") in (None, a.slide)]
    ctx = json.loads(Path(a.context).read_text(encoding="utf-8")) if a.context else {}
    picks = ((ctx.get("brand_ruleset") or {}).get("typography") or {}).get("picks") or {}
    files = dict(picks.get("font_files") or {})
    if a.fonts_dir:
        for d in Path(a.fonts_dir).glob("*"):
            if d.is_dir(): files.setdefault(d.name, [str(p) for p in d.glob("*.ttf")])
    jobs = picks.get("job_fonts") or {}                                         # per-format text job -> brand font, from the Google font master (pick_fonts.py --write / --roles)
    def family_of(z): return (jobs.get(z.get("job")) or {}).get("family") or (picks.get(z.get("role", "body")) or picks.get("body") or {}).get("family", "")
    def family_files(fam): return files.get(fam) or files.get(fam.replace(" ", "")) or []
    im = Image.new("RGBA", tuple(int(v) for v in a.blank.lower().split("x")), (0, 0, 0, 0)) if a.blank else Image.open(a.image).convert("RGBA"); W, H = im.size; d = ImageDraw.Draw(im); report = []; code = 0
    for z in zones:
        role = z.get("role", "body"); fam = family_of(z); weight = z.get("weight") or (jobs.get(z.get("job")) or {}).get("weight") or ("bold" if role in ("heading", "caption") else "regular")
        raw = " ".join(l["text"] for l in z["lines"]) if z.get("lines") else z["text"]
        text = raw.upper() if z.get("uppercase") else raw; r = dict(id=z.get("id"), role=role, warnings=[])
        path, var = pick_file(family_files(fam), weight)
        if not path or not Path(path).exists(): r.update(drawn=False, error=f"no font file for role '{role}' (family {fam}); run /brand-visual's picker with --fetch"); report.append(r); code = 4; continue
        miss = missing_glyphs(path, text)
        if miss: r.update(drawn=False, error=f"font {Path(path).name} has no glyph for {miss}; pick another font or set those characters separately"); report.append(r); code = 4; continue
        x, y, w, h = z["x_pct"] * W, z["y_pct"] * H, z["w_pct"] * W, z["h_pct"] * H
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)) if z.get("opacity") is not None else None; d0 = d
        if layer: d = ImageDraw.Draw(layer)
        r["_chk"] = dict(fam=fam, w=wnum(weight), x=x, align=z.get("align", "left"), plain=not z.get("box") and layer is None)
        if z.get("box"):
            draw_box(im, z["box"], x, y, w, h); d = ImageDraw.Draw(im)
            px, py = h * z["box"].get("pad_x", .25), h * z["box"].get("pad_y", .12); x, y, w, h = x + px, y + py, w - 2 * px, h - 2 * py   # text sits inside the pill
        if z.get("lines"):
            r.update(stack(d, z, path, var, x, y, w, h, W, H, family_files(fam))); r["_chk"].update(size=max(s["size_px"] for s in r["stack"]), w=max(wnum(s["weight"] or weight) for s in r["stack"]))
            if layer: layer.putalpha(layer.getchannel("A").point(lambda v: int(v * z["opacity"]))); im.alpha_composite(layer); d = d0
            report.append(r); continue
        max_lines = z.get("max_lines", 3 if role == "heading" else 6); size = int(z.get("max_size_pct", .09 if role == "heading" else .035) * H); lo = max(14, int(.014 * W))
        best = None
        while size >= lo:
            f = load(path, var, size); ls = wrap(text, f, w); lh = size * 1.18
            if len(ls) <= max_lines and len(ls) * lh <= h and all(f.getlength(l) <= w for l in ls): best = (f, ls, size, lh, False); break
            size -= 1
        if best is None:
            f = load(path, var, lo); ls = wrap(text, f, w); best = (f, ls, lo, lo * 1.18, True); code = code or 3
        f, ls, size, lh, over = best
        if len(ls) > 1 and len(ls[-1].split()) == 1:   # never leave one word alone on the last line: re-wrap narrower
            for k in (.95, .9, .85, .8, .75):
                l2 = wrap(text, f, w * k)
                if len(l2) <= max_lines and len(l2) * lh <= h and len(l2[-1].split()) > 1: ls = l2; break
            else: r["warnings"].append(f"one word alone on the last line ('{ls[-1]}'); reword or widen the box")
        top = y + {"top": 0, "middle": (h - len(ls) * lh) / 2, "bottom": h - len(ls) * lh}.get(z.get("valign", "top"), 0)
        col = z.get("color", "#FFFFFF").lstrip("#"); rgb = tuple(int(col[i:i + 2], 16) for i in (0, 2, 4))
        bg = im.crop((int(x), int(y), int(x + w), int(y + h))).convert("RGB").resize((1, 1), Image.BOX).getpixel((0, 0))     # average colour under the box
        L1, L2 = sorted((lum(rgb), lum(bg)), reverse=True); ratio = round((L1 + .05) / (L2 + .05), 2)
        if ratio < 3 and not a.blank: r["warnings"].append(f"low contrast {ratio}:1 against the pixels under this box; use a darker/lighter palette colour or a backing panel")
        for i, line in enumerate(ls):
            lw = f.getlength(line); lx = x + {"left": 0, "center": (w - lw) / 2, "right": w - lw}.get(z.get("align", "left"), 0)
            d.text((lx, top + i * lh), line, font=f, fill=rgb + (255,))
        if over: r["warnings"].append("text did not fit the box even at the minimum size; shorten the copy or enlarge the zone")
        r.update(drawn=True, font=Path(path).name + (f" (variable, wght {var})" if var else ""), size_px=size, lines=len(ls), overflow=over, contrast=ratio); r["_chk"]["size"] = size
        if layer: layer.putalpha(layer.getchannel("A").point(lambda v: int(v * z["opacity"]))); im.alpha_composite(layer); d = ImageDraw.Draw(im)
        report.append(r)
    chk = [b.pop("_chk") for b in report if "_chk" in b and b.get("drawn")]; tc = []
    bodies = [c for c, b in zip(chk, [b for b in report if b.get("drawn")]) if b["role"] == "body"]
    hs = max((c["size"] for c, b in zip(chk, [b for b in report if b.get("drawn")]) if b["role"] == "heading" and c["plain"]), default=0)
    if hs and bodies:
        rat = hs / min(c["size"] for c in bodies); hw = max(c["w"] for c, b in zip(chk, [b for b in report if b.get("drawn")]) if b["role"] == "heading")
        if rat < 4: tc.append(f"headline is only {rat:.1f}x the body size; aim for 5x (layouts) up to 15x (posters): bigger headline or smaller body")
        if hw - max(c["w"] for c in bodies) < 300: tc.append(f"heading weight {hw} and body weight {max(c['w'] for c in bodies)} are too close: skip a weight (e.g. body 300 with heading 700)")
    lefts = sorted({round(c["x"] / W, 3) for c in chk if c["align"] == "left" and c["plain"]})
    if lefts and lefts[-1] - lefts[0] > .01: tc.append(f"left-aligned blocks start at {lefts}: put them on one edge")
    if len({c["fam"] for c in chk}) > 2: tc.append(f"{len({c['fam'] for c in chk})} font families; use one, two at most")
    for b in report: b.pop("_chk", None)
    out = a.out or a.image; im.convert("RGB").save(out) if str(out).lower().endswith((".jpg", ".jpeg")) else im.save(out)
    getattr(sys.stdout, "reconfigure", lambda **k: None)(encoding="utf-8")   # the report quotes the copy (e.g. the rupee sign); the Windows console default cp1252 would crash
    print(json.dumps(dict(image=out, canvas=[W, H], blocks=report, type_checks=tc or ["ok"]), ensure_ascii=False, indent=1)); sys.exit(code)

def selftest():
    import tempfile
    font = next((p for p in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf") if Path(p).exists()), None)
    if not font: print("selftest skipped: no system font"); return
    t = Path(tempfile.mkdtemp()); Image.new("RGB", (1080, 1440), (8, 20, 20)).save(t / "bg.png")
    lay = {"text_zones": [{"id": "hook", "role": "heading", "x_pct": .1, "y_pct": .1, "w_pct": .5, "h_pct": .4, "uppercase": True, "max_size_pct": .085,
            "lines": [{"text": "They do", "outline": {"color": "#F4F1EE"}}, {"text": "the work."}, {"text": "yes.", "max_size_pct": .15, "highlight": {"fill": "#F94D19", "cursor": True}}], "rule": {"color": "#F94D19"}},
           {"id": "ghost", "role": "heading", "text": "Y", "x_pct": .5, "y_pct": .3, "w_pct": .4, "h_pct": .4, "opacity": .12, "max_size_pct": .4},
           {"id": "body", "role": "body", "text": "Every action waits for your approval first today", "x_pct": .1, "y_pct": .55, "w_pct": .3, "h_pct": .12, "max_lines": 4, "max_size_pct": .03},
           {"id": "cta", "role": "heading", "text": "Save this", "x_pct": .1, "y_pct": .7, "w_pct": .4, "h_pct": .08, "box": {"fill": "#F94D19"}}]}
    (t / "l.json").write_text(json.dumps(lay)); (t / "c.json").write_text(json.dumps({"brand_ruleset": {"typography": {"picks": {"heading": {"family": "T"}, "body": {"family": "T"}, "font_files": {"T": [font]}}}}}))
    sys.argv = ["x", str(t / "bg.png"), "--layout", str(t / "l.json"), "--context", str(t / "c.json"), "--out", str(t / "o.png")]
    import io, contextlib; buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf): main()
    except SystemExit as e: assert e.code in (0, None), buf.getvalue()
    rep = json.loads(buf.getvalue()); st = rep["blocks"][0]["stack"]; sz = [s["size_px"] for s in st]
    assert sz[2] > sz[0] > sz[1], sz                 # short line biggest, long line smallest
    assert rep["blocks"][0]["ends_y_pct"] <= .55 and all(b["drawn"] for b in rep["blocks"]) and rep["type_checks"], rep
    assert Image.open(t / "o.png").convert("RGB").getpixel((int(.3 * 1080), int(.705 * 1440)))[0] > 200   # pill painted orange
    print("type_checks:", rep["type_checks"])
    print("selftest ok", sz)

if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest()
    else: main()
