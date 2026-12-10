"""product-shoot: check, show and record a brand's real product pictures.

  product.py check    W P01 shot.png [more.png]   reads the label off each picture and compares it with the product sheet;
                                                  writes {shot}_compare.jpg (real product left, new picture right) to look at
  product.py sheet    W                           catalogue of every picture in the draft (product/catalog.jpg)
  product.py finalize W --approved-by "name, how" checks the draft and writes product/products.json
  product.py rows     W [--layer lighting]        the brand's picture-layer rows (layer_tags.json), no images opened
  product.py selftest

W = the brand workspace. Files live in W/01-brand/style-references/product/ (products.draft.json, products.json, shots/).
Run `check` with the text-reader Python: ~/.claude-video-skills-data/ocr-venv/Scripts/python.exe
PASS = every label line was read and is right. LOOK = a line was too small to read, or there are words the real product does not have:
compare by eye. FAIL = a line changed or the name is gone. LOOK and FAIL pictures are only saved with an "eye_ok" note in the sheet.
Exit 0 = pass, 1 = look, 2 = fail, 3 = the text reader is not installed.

The check reads WORDS only. A moved line, a wrong colour or a changed shape passes it: that is what the compare picture is for.
"""
import hashlib
import json
import re
import sys
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

OCR_PY = str(Path.home() / ".claude-video-skills-data" / "ocr-venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python"))
KINDS = {"clean", "styled", "floating", "scene", "hand", "detail"}
NEED = ("id", "name", "what", "label_text", "always_say", "master", "shots")
SHOT_NEED = ("id", "kind", "file", "aspect", "what", "use_when", "text_space")


def root(ws):
    return Path(ws) / "01-brand" / "style-references" / "product"


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def sha(p):
    return hashlib.sha1(Path(p).read_bytes()).hexdigest()


def load(ws, name="products.draft.json"):
    p = root(ws) / name
    if not p.exists():
        sys.exit(f"FAIL: {p.as_posix()} not found")
    return json.loads(p.read_text(encoding="utf-8"))


def product(d, pid):
    return next((p for p in d["products"] if p["id"] == pid), None) or sys.exit(f"FAIL: no product {pid} in the sheet")


def best(line, seen):
    """(how alike 0-1, the words read) for a label line against everything read, also when the reader splits or joins a line."""
    n = norm(line)
    texts = [norm(t) for t in seen]
    cands = [(t, t) for t in texts] + [("".join(texts[i:j]), "".join(texts[i:j])) for i in range(len(texts)) for j in range(i + 2, min(i + 7, len(texts)) + 1)]
    top = max(((SequenceMatcher(None, n, c).ratio(), raw) for c, raw in cands), default=(0.0, ""))
    if n and any(n in c for c, _ in cands):
        return 1.0, n
    return top


def judge(label, seen_real, seen_shot):
    """(result, report lines). The first label line is the brand or product name: it must be readable.
    A line counts as right when it matches the sheet, or matches what the reader makes of the same line on the real photo
    (a decorative font is often misread the same way twice)."""
    out, bad, look = [], False, False
    for k, line in enumerate(label):
        r, got = best(line, seen_shot)
        r_real, read_real = best(line, seen_real)
        if r_real >= 0.5 and read_real:
            r = max(r, best(read_real, seen_shot)[0])
        if r >= 0.9:
            out.append(f"ok       {line}")
        elif r >= 0.6:
            bad = True
            out.append(f"CHANGED  {line}  -> read as '{got}'")
        else:
            bad, look = bad or k == 0, True
            out.append(f"{'MISSING ' if k == 0 else 'too small'} {line}" + ("" if k == 0 else "  (look at it yourself)"))
    known = norm("".join(label)) + "|" + "|".join(norm(t) for t in seen_real)
    for t in seen_shot:
        n = norm(t)
        if len(n) >= 4 and n not in known and best(t, list(label) + list(seen_real))[0] < 0.75:
            look = True
            out.append(f"EXTRA    '{t}'  (not on the real product: invented, or part of the scene?)")
    return ("FAIL" if bad else "LOOK" if look else "PASS"), out


def read(ocr, img):
    """Words on a picture, top to bottom. Small pictures are enlarged first: a label is often a few pixels high."""
    from PIL import Image
    import numpy as np
    im = Image.open(img).convert("RGB")
    s = max(1.0, 1800 / max(im.size))
    if s > 1:
        im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    res, _ = ocr(np.array(im)[:, :, ::-1])
    rows = [(min(p[1] for p in b), min(p[0] for p in b), t) for b, t, sc in res or [] if float(sc) >= 0.6]
    return [t for _, _, t in sorted(rows, key=lambda r: (round(r[0] / 25), r[1]))]


def compare(real, shot, out, h=1100):
    from PIL import Image
    ims = [Image.open(p).convert("RGB") for p in (real, shot)]
    ims = [i.resize((int(i.width * h / i.height), h), Image.LANCZOS) for i in ims]
    c = Image.new("RGB", (ims[0].width + ims[1].width + 20, h), "white")
    c.paste(ims[0], (0, 0)); c.paste(ims[1], (ims[0].width + 20, 0)); c.save(out, quality=92)


def cmd_check(ws, pid, shots):
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError:
        print(f"BLOCKED: the text reader is not installed in this Python. Run with {OCR_PY}")
        return 3
    p = product(load(ws), pid)
    real = Path(ws) / (p.get("source") or [p["master"]])[0]      # always the owner's photo, never an earlier AI picture
    ocr = RapidOCR()
    seen_real = read(ocr, real)
    log = root(ws) / "checks.json"
    checks = json.loads(log.read_text(encoding="utf-8")) if log.exists() else {}
    worst = 0
    for s in map(Path, shots):
        result, lines = judge(p["label_text"], seen_real, read(ocr, s)) if p["label_text"] else ("LOOK", ["no label on this product: judge by eye"])
        compare(real, s, s.with_name(s.stem + "_compare.jpg"))
        checks[sha(s)] = {"product": pid, "file": s.name, "result": result, "lines": lines, "date": date.today().isoformat()}
        print(f"{result}  {s.name}\n  " + "\n  ".join(lines) + f"\n  look: {s.stem}_compare.jpg")
        worst = max(worst, {"PASS": 0, "LOOK": 1, "FAIL": 2}[result])
    log.write_text(json.dumps(checks, indent=1, ensure_ascii=False), encoding="utf-8")
    return worst


def cmd_sheet(ws):
    from PIL import Image, ImageDraw, ImageFont
    d, H, pad, rows = load(ws), 420, 16, []
    try:
        f = ImageFont.truetype("arial.ttf", 20)
    except OSError:
        f = ImageFont.load_default()
    for p in d["products"]:
        cells = [(f"{p['id']} real photo", (p.get("source") or [p["master"]])[0]), (f"{p['id']} master", p["master"])]
        cells += [(f"{s['id']} {s['kind']} {s['aspect']}", s["file"]) for s in p["shots"]]
        ims = []
        for cap, file in cells:
            i = Image.open(Path(ws) / file).convert("RGB")
            ims.append((cap, i.resize((max(150, int(i.width * H / i.height)), H), Image.LANCZOS)))
        for k in range(0, len(ims), 6):
            rows.append(ims[k:k + 6])
    W = max(sum(i.width + pad for _, i in r) for r in rows) + pad
    sheet = Image.new("RGB", (W, len(rows) * (H + 50) + pad), "white")
    dr = ImageDraw.Draw(sheet)
    for y, r in enumerate(rows):
        x = pad
        for cap, i in r:
            sheet.paste(i, (x, pad + y * (H + 50) + 26)); dr.text((x, pad + y * (H + 50)), cap, fill="black", font=f); x += i.width + pad
    out = root(ws) / "catalog.jpg"
    sheet.save(out, quality=90)
    print(out.as_posix())
    return 0


def problems(ws, d, checks):
    bad = []
    for p in d.get("products", []):
        pid = p.get("id", "?")
        bad += [f"{pid}: '{k}' is missing" for k in NEED if k not in p]
        if any(k not in p for k in NEED):
            continue
        if not p.get("source"):
            bad.append(f"{pid}: no source photo from the client (source)")
        for f in (p.get("source") or []) + [p["master"]]:
            if not (Path(ws) / f).is_file():
                bad.append(f"{pid}: file not found: {f}")
        items = [{"id": f"{pid} master", "file": p["master"], "eye_ok": p.get("master_eye_ok")}] + p["shots"]
        for s in items:
            if s in p["shots"]:
                miss = [k for k in SHOT_NEED if not s.get(k)]
                if miss:
                    bad.append(f"{s.get('id', pid)}: missing {miss}"); continue
                if s["kind"] not in KINDS:
                    bad.append(f"{s['id']}: kind '{s['kind']}' is not one of {sorted(KINDS)}")
            f = Path(ws) / s["file"]
            if not f.is_file():
                bad.append(f"{s['id']}: file not found: {s['file']}"); continue
            if s["file"] in (p.get("source") or []):
                continue                                          # the client's own photo is the truth, nothing to check
            c = checks.get(sha(f))
            if not c:
                bad.append(f"{s['id']}: not checked yet (product.py check)")
            elif c["result"] != "PASS" and not s.get("eye_ok"):
                bad.append(f"{s['id']}: the label check says {c['result']}; fix the picture, or write in eye_ok who looked and why it is right")
    ids = [x["id"] for p in d.get("products", []) for x in [p] + p.get("shots", []) if x.get("id")]
    bad += [f"id used twice: {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
    return bad if d.get("products") else ["the draft has no products"]


def cmd_finalize(ws, who):
    d = load(ws)
    log = root(ws) / "checks.json"
    bad = problems(ws, d, json.loads(log.read_text(encoding="utf-8")) if log.exists() else {})
    if bad:
        print("NOT SAVED:\n  " + "\n  ".join(bad))
        return 2
    for p in d["products"]:
        for s in p["shots"]:
            s["sha1"] = sha(Path(ws) / s["file"])
    d["approved"] = {"by": who, "date": date.today().isoformat()}
    out = root(ws) / "products.json"
    out.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"saved {out.as_posix()}: {len(d['products'])} product(s), {sum(len(p['shots']) for p in d['products'])} picture(s)")
    return 0


def cmd_rows(ws, layer=None):
    p = Path(ws) / "01-brand" / "style-references" / "layer_tags.json"
    if not p.exists():
        sys.exit(f"no layer table: {p} (written by /brand-visual)")
    for r in json.loads(p.read_text(encoding="utf-8"))["images"]:
        if layer in (None, r["layer"]):
            t = r.get("tags", {})
            print(f'{r["file"]} | {r.get("desc", "")} | copy: {r.get("copy", "")} | {", ".join(t.get("style", []) + t.get("look", []))} | {" ".join(r.get("colours", []))}')
    return 0


def selftest():
    import tempfile
    label = ["PORTAL", "SUPERCHARGE YOUR SLEEP", "MIDNIGHT PASSIONFLOWER CHAMOMILE"]
    real = ["SUPERCHARGE YOUR SLEEP", "POKTAL", "MIDNIGHT PASSIONFLOWER CHAMOMILE"]          # the reader misreads the fancy R
    assert judge(label, real, real)[0] == "PASS"                                             # ... the same way twice = right
    assert judge(label, real, ["SUPERCHARGE YOUR SLEEP", "PORTAL"])[0] == "LOOK"             # tiny line unreadable: a person looks
    r, l = judge(label, real, ["SUPERCHARGE YOUR SLIP", "PORTAL", "MIDNIGHT PASSION CHAMOMILE"])
    assert r == "FAIL" and any("CHANGED" in x for x in l), l
    assert judge(label, real, ["SUPERCHARGE YOUR SLEEP"])[0] == "FAIL"                       # the name is gone
    assert judge(label, real, real + ["100% ORGANIC"])[0] == "LOOK"                          # invented words
    assert judge(label, real, ["SUPERCHARGE", "YOUR SLEEP"] + real[1:])[0] == "PASS"          # one line read as two
    with tempfile.TemporaryDirectory() as ws:
        (root(ws) / "shots").mkdir(parents=True); (Path(ws) / "a.png").write_bytes(b"a"); (Path(ws) / "b.png").write_bytes(b"b")
        s = {"id": "P01-S01", "kind": "clean", "file": "b.png", "aspect": "3:4", "what": "x", "use_when": "x", "text_space": "top"}
        d = {"products": [{"id": "P01", "name": "n", "what": "w", "label_text": [], "always_say": [], "source": ["a.png"], "master": "a.png", "shots": [s]}]}
        (root(ws) / "products.draft.json").write_text(json.dumps(d))
        assert cmd_finalize(ws, "t") == 2 and not (root(ws) / "products.json").exists()      # an unchecked picture is refused
        (root(ws) / "checks.json").write_text(json.dumps({sha(Path(ws) / "b.png"): {"result": "PASS"}}))
        assert cmd_finalize(ws, "t") == 0
        (root(ws) / "checks.json").write_text(json.dumps({sha(Path(ws) / "b.png"): {"result": "LOOK"}}))
        assert cmd_finalize(ws, "t") == 2
        s["eye_ok"] = "t: right"; (root(ws) / "products.draft.json").write_text(json.dumps(d))
        assert cmd_finalize(ws, "t") == 0
    print("selftest OK")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if a[:1] == ["selftest"]:
        sys.exit(selftest())
    if a[:1] == ["check"] and len(a) >= 4:
        sys.exit(cmd_check(a[1], a[2], a[3:]))
    if a[:1] == ["rows"] and (len(a) == 2 or len(a) == 4 and a[2] == "--layer"):
        sys.exit(cmd_rows(a[1], a[3] if len(a) == 4 else None))
    if a[:1] == ["sheet"] and len(a) == 2:
        sys.exit(cmd_sheet(a[1]))
    if a[:1] == ["finalize"] and len(a) == 4 and a[2] == "--approved-by" and a[3].strip():
        sys.exit(cmd_finalize(a[1], a[3]))
    sys.exit(__doc__)
