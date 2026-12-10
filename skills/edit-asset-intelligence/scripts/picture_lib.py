"""Per-brand reference-picture library (owner, 2026-12-10: each brand keeps its own pictures; was one shared library 2026-12-09).
Every picture is deep-read by Claude ONCE and stored as a row; poster, carousel, story and reel designers pick from the rows and never open
the pictures at render time. Pictures stay where the brand keeps them: <brand>/01-brand/style-references/layers/{layer}/ (never copied).
Rows live in <brand>/01-brand/style-references/pictures.db (table `pictures`; picture_id = first 12 of the file's sha1).
<style-refs> below = <brand>/01-brand/style-references.

  add    --folder <style-refs>/layers --brand <slug> [--src pinterest|cosmos|own] [--tags <layer_tags.json>]
         list new pictures (sub-folder name = layer), measure colours, keep the old one-line tags as a seed
  todo   --style-refs <dir> [--layer L] [--limit 6] [--sheet out.jpg]   pictures with no deep read yet; --sheet draws them numbered, for Claude to read
  save   --style-refs <dir> <reads.json>   store deep reads: [{"id": ..., "read": {...}}]; every field in READ_KEYS is checked
  embed  --style-refs <dir>   (vision Python) CLIP fingerprints for every picture that has none
  sheet  --style-refs <dir> --layer L [--out file]   contact sheet: all thumbnails of a layer on one image
  query  --brand-context <style-refs>/_brand_context.json [--layer L] [--want "words"] [--space left|right|top|bottom] [--format poster|carousel|story|reel] [--limit 3]
         ranked rows, brand lock applied; prints the same JSON shape query_layers.py always printed, plus the deep-read fields
  embed-text "<words>"  (vision Python) prints one CLIP text vector; query calls it, nobody else needs to
  --selftest

Licence of a fetched picture is the owner's job (feedback_licence_is_users_job)."""
import argparse, hashlib, json, os, re, shutil, sqlite3, subprocess, sys, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); from assetlib import CFG  # resolved paths (repo-relative and ~)
DBNAME = "pictures.db"  # sits in the brand's style-references folder
LAYERS = ["background", "lighting", "hero", "typography", "ui-elements", "texture", "world-architecture", "atmosphere", "ground"]
FORMATS = {"poster", "carousel", "story", "reel"}
PEOPLE = {"real photo", "3D character", "illustration", "none"}
READ_KEYS = {"formats": list, "shows": str, "composition": dict, "light": dict, "type": (dict, type(None)), "mood": list,
             "people": str, "render": str, "quality": int, "take": str, "never_copy": str, "tags": list}
CLIP_ID = "openai/clip-vit-base-patch32"

def db(path):
    c = sqlite3.connect(path); c.row_factory = sqlite3.Row
    c.execute("""create table if not exists pictures(picture_id text primary key, layer text, path text, src text, src_url text, brands text,
        width int, height int, shape text, colours text, seed text, read text, read_at text, emb blob, added text)""")
    return c

def sha12(p): return hashlib.sha1(Path(p).read_bytes()).hexdigest()[:12]

def measure(p):
    from PIL import Image
    im = Image.open(p).convert("RGB"); w, h = im.size
    q = im.resize((64, 64)).quantize(4); pal = q.getpalette()
    cols = [f"#{pal[i*3]:02X}{pal[i*3+1]:02X}{pal[i*3+2]:02X}" for n, i in sorted(q.getcolors(), reverse=True)[:3]]
    shape = "square" if abs(w - h) < 0.08 * max(w, h) else ("portrait" if h > w else "landscape")
    return w, h, shape, cols

def add(a, c=None):
    c = c or db(Path(a.folder).parent / DBNAME); seeds = {}
    if a.tags and Path(a.tags).exists():
        seeds = {e["file"]: e for e in json.loads(Path(a.tags).read_text(encoding="utf-8"))["images"]}
    new = old = 0
    for lay in sorted(Path(a.folder).iterdir()):
        if not lay.is_dir() or lay.name not in LAYERS: continue
        for f in sorted(lay.iterdir()):
            if f.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"): continue
            pid = sha12(f); row = c.execute("select brands from pictures where picture_id=?", (pid,)).fetchone()
            if row: old += 1; continue  # already in (same picture under another name counts once)
            w, h, shape, cols = measure(f); s = seeds.get(f"{lay.name}/{f.name}")
            c.execute("insert into pictures(picture_id,layer,path,src,src_url,brands,width,height,shape,colours,seed,added) values(?,?,?,?,?,?,?,?,?,?,?,?)",
                      (pid, lay.name, str(f), a.src, json.dumps({"from_file": str(f)}), a.brand, w, h, shape,
                       json.dumps(s["colours"] if s else cols), json.dumps(s) if s else None, datetime.date.today().isoformat())); new += 1
    c.commit(); print(json.dumps({"added": new, "already_in": old}))

def missing(folder, c=None):
    """How many pictures in a brand's layer folders are not in the library yet."""
    c = c or db(Path(folder).parent / DBNAME); have = {r[0] for r in c.execute("select picture_id from pictures")}
    return sum(1 for lay in Path(folder).glob("*") if lay.is_dir() and lay.name in LAYERS
               for f in lay.iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp") and sha12(f) not in have) if Path(folder).exists() else 0

def todo(a, c=None):
    c = c or db(Path(a.style_refs) / DBNAME); q = "select picture_id,layer,path,seed from pictures where read is null" + (" and layer=?" if a.layer else "") + " order by layer, picture_id limit ?"
    rows = c.execute(q, ((a.layer,) if a.layer else ()) + (a.limit,)).fetchall()
    left = c.execute("select count(*) from pictures where read is null").fetchone()[0]
    if a.sheet and rows: draw([r["path"] for r in rows], [f"{i+1} {r['picture_id']}" for i, r in enumerate(rows)], a.sheet, cell=520, cols=3)
    print(json.dumps({"left": left, "batch": [{"n": i + 1, "id": r["picture_id"], "layer": r["layer"],
                     "seed": (json.loads(r["seed"]) or {}).get("desc", "") if r["seed"] else ""} for i, r in enumerate(rows)]}, ensure_ascii=False, indent=0))

def check_read(r):
    bad = [k for k, t in READ_KEYS.items() if k not in r or not isinstance(r[k], t)]
    if not bad:
        if not set(r["formats"]) <= FORMATS: bad.append("formats")
        if r["people"] not in PEOPLE: bad.append("people")
        if not 1 <= r["quality"] <= 5: bad.append("quality")
        if not {"subject", "text_space"} <= set(r["composition"]): bad.append("composition")
        if not {"direction", "sources", "temp", "rim"} <= set(r["light"]): bad.append("light")
    return bad

def save(a, c=None):
    c = c or db(Path(a.style_refs) / DBNAME); done, errs = 0, []
    for e in json.loads(Path(a.file).read_text(encoding="utf-8")):
        bad = check_read(e["read"])
        if bad or not c.execute("select 1 from pictures where picture_id=?", (e["id"],)).fetchone(): errs.append({e["id"]: bad or "unknown id"}); continue
        c.execute("update pictures set read=?, read_at=? where picture_id=?", (json.dumps(e["read"], ensure_ascii=False), datetime.date.today().isoformat(), e["id"])); done += 1
    c.commit(); print(json.dumps({"saved": done, "rejected": errs})); return errs

def clip():
    os.environ.setdefault("HF_HOME", CFG["vision_hf_home"])
    from transformers import CLIPModel, CLIPProcessor
    return CLIPModel.from_pretrained(CLIP_ID, use_safetensors=True).eval(), CLIPProcessor.from_pretrained(CLIP_ID)

def feats(v):  # newer transformers wrap the projected vector in .pooler_output
    return v if hasattr(v, "norm") else v.pooler_output

def embed(a, c=None):
    import numpy as np, torch
    from PIL import Image
    c = c or db(Path(a.style_refs) / DBNAME); rows = c.execute("select picture_id,path from pictures where emb is null").fetchall()
    if not rows: print(json.dumps({"embedded": 0})); return
    m, p = clip()
    for i in range(0, len(rows), 16):
        chunk = rows[i:i + 16]
        with torch.no_grad():
            v = m.get_image_features(**p(images=[Image.open(r["path"]).convert("RGB") for r in chunk], return_tensors="pt"))
        v = feats(v)
        v = torch.nn.functional.normalize(v, dim=-1).numpy().astype(np.float32)
        for r, e in zip(chunk, v): c.execute("update pictures set emb=? where picture_id=?", (e.tobytes(), r["picture_id"]))
        c.commit()
    print(json.dumps({"embedded": len(rows)}))

def embed_text(words):
    import torch
    m, p = clip()
    with torch.no_grad(): v = m.get_text_features(**p(text=[words], return_tensors="pt", padding=True, truncation=True))
    v = feats(v)
    print(json.dumps(torch.nn.functional.normalize(v, dim=-1)[0].tolist()))

def draw(paths, labels, out, cell=220, cols=6):
    from PIL import Image, ImageDraw
    rows = -(-len(paths) // cols); sheet = Image.new("RGB", (cols * cell, rows * (cell + 24)), (24, 24, 24)); d = ImageDraw.Draw(sheet)
    for i, (p, lab) in enumerate(zip(paths, labels)):
        im = Image.open(p).convert("RGB"); im.thumbnail((cell - 8, cell - 8)); x, y = (i % cols) * cell, (i // cols) * (cell + 24)
        sheet.paste(im, (x + (cell - im.width) // 2, y + (cell - im.height) // 2)); d.text((x + 6, y + cell + 4), lab, fill=(240, 240, 240))
    Path(out).parent.mkdir(parents=True, exist_ok=True); sheet.save(out, quality=88); return out

def sheet(a, c=None):
    c = c or db(Path(a.style_refs) / DBNAME); rows = c.execute("select picture_id,path,read from pictures where layer=? order by picture_id", (a.layer,)).fetchall()
    if not rows: raise SystemExit(f"no pictures in layer {a.layer}")
    lab = [f"{r['picture_id'][:6]} q{json.loads(r['read'])['quality']}" if r["read"] else f"{r['picture_id'][:6]} unread" for r in rows]
    print(draw([r["path"] for r in rows], lab, a.out or Path(a.style_refs) / "_sheets" / f"{a.layer}.jpg"))

def hexrgb(h): h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def brand_rules(ctx_path):
    """Lock + avoid words + palette from the brand's _brand_context.json."""
    if not ctx_path or not Path(ctx_path).exists(): return {"no_people": set(), "avoid": {}, "palette": [], "tags": None}
    d = json.loads(Path(ctx_path).read_text(encoding="utf-8")); lock = (d.get("aesthetic_dna") or {}).get("rendering_lock", "")
    # shortcut: reads only the people rule of the lock ("people are real photos"); add more patterns when a brand's lock needs them
    no_people = {"3D character", "illustration"} if re.search(r"people (are|as) real photo", lock, re.I) else set()
    avoid = {}
    for cat in (d.get("permitted_image_categories") or {}).values():
        for f in cat.get("folders", []): avoid.setdefault(f.split("/")[-1], []).extend(w.lower() for w in cat.get("avoid", []))
    pal = [v["hex"] for v in (d.get("palette") or {}).values() if isinstance(v, dict) and v.get("hex")]
    prof = Path(ctx_path).parent / "_brand_tags.json"
    return {"no_people": no_people, "avoid": avoid, "palette": pal, "tags": json.loads(prof.read_text(encoding="utf-8")) if prof.exists() else None}

def flags(rd):
    """The stored type and light fields as searchable words."""
    t, l = rd.get("type") or {}, rd.get("light") or {}
    return " ".join([t.get("weight", "") if t else "", "condensed" if t.get("condensed") else "", "stacked" if t.get("stacked") else "",
                     "accent word" if t.get("accent_word") else "", rd.get("treatment", ""), "rim light rim-lit" if l.get("rim") else "", l.get("temp", ""), l.get("direction", "")])

def text_vec(words):
    vp = CFG.get("vision_python")
    if not words or not vp or not Path(vp).exists(): return None
    r = subprocess.run([vp, str(Path(__file__)), "embed-text", words], capture_output=True, text=True, encoding="utf-8")
    return json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else None

def query(a, c=None, vec=None):
    import numpy as np
    if c is None:  # no picture list for this brand yet: return None so query_layers falls back to layer_tags.json
        p = Path(a.brand_context).parent / DBNAME if a.brand_context else None
        if not p or not p.exists(): return None
        c = db(p)
    B = brand_rules(a.brand_context); notes = []
    rows = [dict(r) for r in c.execute("select * from pictures" + (" where layer=?" if a.layer else ""), ((a.layer,) if a.layer else ()))]
    if not rows: return None
    vec = vec if vec is not None else text_vec(a.want)
    if a.want and vec is None: notes.append("picture fingerprints not used (vision Python or CLIP model missing): ranked by words only")
    stop = {"the", "and", "for", "with", "one", "two", "its", "his", "her", "a", "of", "on", "in", "at"}
    words = [w.strip().lower() for w in re.findall(r"[a-zA-Z-]{3,}", a.want or "") if w.strip() and w.strip().lower() not in stop]
    stem = lambda w: w[:max(4, len(w) - 2)] if len(w) > 5 else w  # wooden->wood, condensed->condens
    out, dropped = {}, 0
    for layer in ([a.layer] if a.layer else sorted({r["layer"] for r in rows})):
        cand = []
        for r in (r for r in rows if r["layer"] == layer):
            rd = json.loads(r["read"]) if r["read"] else {}; sd = json.loads(r["seed"]) if r["seed"] else {}
            if rd.get("people") in B["no_people"]: dropped += 1; continue  # brand rendering lock
            hay = " ".join([rd.get("shows", ""), rd.get("take", ""), " ".join(rd.get("tags", [])), " ".join(rd.get("mood", [])), sd.get("desc", ""),
                            " ".join(t for ts in (sd.get("tags") or {}).values() for t in ts), rd.get("render", ""), flags(rd)]).lower()
            s = 1.5 * sum(stem(w) in hay for w in words)  # the asked words lead; the fingerprint only breaks ties - 2 * sum(w in hay for w in B["avoid"].get(layer, []))
            if B["tags"] and sd.get("tags"):
                for g, ts in sd["tags"].items():
                    s += sum((2 if g == "subject" else 1) for t in ts if t in B["tags"]["want"].get(g, [])) * 0.3 - sum(0.6 for t in ts if t in B["tags"]["avoid"].get(g, []))
            space = (rd.get("composition") or {}).get("text_space") or [u[11:] for u in (sd.get("tags") or {}).get("use", []) if u.startswith("text space")]
            if a.space and a.space in space: s += 1
            if a.format and rd and a.format not in rd.get("formats", []): s -= 2
            s += (rd.get("quality", 3) - 3) * 0.5
            cols = json.loads(r["colours"] or "[]")
            if B["palette"] and any(sum((x - y) ** 2 for x, y in zip(hexrgb(h), hexrgb(p))) ** 0.5 < 60 for h in cols for p in B["palette"]): s += 0.5
            cand.append([s, r, rd, sd, space, cols])
        if vec is not None:
            sims = [float(np.frombuffer(x[1]["emb"], np.float32) @ np.array(vec, np.float32)) if x[1]["emb"] else None for x in cand]
            ok = [v for v in sims if v is not None]
            if len(ok) > 1:
                mu, sd_ = float(np.mean(ok)), float(np.std(ok)) or 1.0
                for x, v in zip(cand, sims): x[0] += 1.0 * (v - mu) / sd_ if v is not None else 0
        cand.sort(key=lambda x: (-x[0], x[1]["picture_id"]))
        out[layer] = [{"file": x[1]["path"], "id": x[1]["picture_id"], "score": round(x[0], 2),
                       "shows": x[2].get("shows") or x[3].get("desc", ""), "worth_copying": x[2].get("take") or x[3].get("copy", ""),
                       "never_copy": x[2].get("never_copy", ""), "composition": x[2].get("composition"), "light": x[2].get("light"),
                       "type": x[2].get("type"), "treatment": x[2].get("treatment"), "mood": x[2].get("mood"), "quality": x[2].get("quality"), "formats": x[2].get("formats"),
                       "look": (x[3].get("tags") or {}).get("look", []), "style": [x[2]["render"]] if x[2].get("render") else (x[3].get("tags") or {}).get("style", []),
                       "colours": x[5][:2], "text_space": x[4], "deep_read": bool(x[2])} for x in cand[: a.limit]]
        if not out[layer]: notes.append(f"{layer}: no rows; derive this zone from the brand docs")
    if dropped: notes.append(f"{dropped} pictures left out by the brand's rendering lock")
    unread = sum(1 for r in rows if not r["read"])
    if unread: notes.append(f"{unread} pictures not deep-read yet: run picture_lib.py todo and read them in first")
    return {"layers": out, "notes": notes}

def selftest():
    import tempfile, numpy as np
    from PIL import Image
    t = Path(tempfile.mkdtemp()); L = t / "layers"  # t plays the brand's style-references folder
    for lay, col in (("hero", (200, 80, 30)), ("hero", (20, 20, 20)), ("lighting", (250, 250, 250))):
        (L / lay).mkdir(parents=True, exist_ok=True); Image.new("RGB", (40, 60), col).save(L / lay / f"ref_{col[0]}.jpg")
    ns = argparse.Namespace(folder=L, brand="demo", src="own", tags=None)
    add(ns); c = db(t / DBNAME); add(ns, c)  # first call finds the brand's own pictures.db; second adds nothing
    assert c.execute("select count(*) from pictures").fetchone()[0] == 3
    assert all(Path(r[0]).parent.parent == L for r in c.execute("select path from pictures"))  # rows point at the brand's own files, no copies
    assert missing(L) == 0
    Image.new("RGB", (10, 10), (1, 2, 3)).save(L / "hero" / "new.jpg"); assert missing(L, c) == 1
    ids = [r[0] for r in c.execute("select picture_id from pictures where layer='hero' order by picture_id")]
    good = {"formats": ["poster"], "shows": "warm shop owner", "composition": {"subject": "right", "text_space": ["left"]}, "light": {"direction": "left",
            "sources": 1, "temp": "warm", "rim": True}, "type": None, "mood": ["warm"], "people": "real photo", "render": "photo", "quality": 5, "take": "rim light", "never_copy": "face", "tags": ["owner"]}
    f = t / "r.json"; f.write_text(json.dumps([{"id": ids[0], "read": good}, {"id": ids[1], "read": {**good, "people": "3D character"}}, {"id": ids[1], "read": {"shows": "x"}}]))
    assert len(save(argparse.Namespace(file=f), c)) == 1  # the incomplete read is rejected
    ctx = t / "_brand_context.json"; ctx.write_text(json.dumps({"aesthetic_dna": {"rendering_lock": "people are real photos, never 3D characters"}, "palette": {"p": {"hex": "#C8501E"}}}))
    for i in ids: c.execute("update pictures set emb=? where picture_id=?", ((np.ones(4, np.float32) / 2).tobytes(), i))
    r = query(argparse.Namespace(brand_context=str(ctx), layer="hero", want="warm owner", space="left", format="poster", limit=3), c, vec=[0.5] * 4)
    assert [x["id"] for x in r["layers"]["hero"]] == [ids[0]] and "rendering lock" in " ".join(r["notes"]), r
    assert query(argparse.Namespace(brand_context=str(t / "none" / "_brand_context.json"))) is None  # brand with no picture list: fall back
    c.close(); r2 = query(argparse.Namespace(brand_context=str(ctx), layer="hero", want="", space=None, format=None, limit=1))  # finds pictures.db next to the context
    assert r2 and r2["layers"]["hero"], r2
    assert Path(draw([r2["layers"]["hero"][0]["file"]], ["a"], t / "s.jpg")).exists()
    shutil.rmtree(t, ignore_errors=True); print("selftest ok")

if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest(); sys.exit()
    if len(sys.argv) > 2 and sys.argv[1] == "embed-text": embed_text(sys.argv[2]); sys.exit()
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("add"); s.add_argument("--folder", required=True); s.add_argument("--brand", required=True); s.add_argument("--src", default="pinterest"); s.add_argument("--tags")
    s = sp.add_parser("todo"); s.add_argument("--style-refs", required=True); s.add_argument("--layer"); s.add_argument("--limit", type=int, default=6); s.add_argument("--sheet")
    s = sp.add_parser("save"); s.add_argument("--style-refs", required=True); s.add_argument("file")
    s = sp.add_parser("embed"); s.add_argument("--style-refs", required=True)
    s = sp.add_parser("sheet"); s.add_argument("--style-refs", required=True); s.add_argument("--layer", required=True); s.add_argument("--out")
    s = sp.add_parser("query"); s.add_argument("--brand-context"); s.add_argument("--layer"); s.add_argument("--want", default=""); s.add_argument("--space", choices=["left", "right", "top", "bottom"])
    s.add_argument("--format", choices=sorted(FORMATS)); s.add_argument("--limit", type=int, default=3)
    a = ap.parse_args()
    if a.cmd == "query": print(json.dumps(query(a) or {"layers": {}, "notes": ["the picture library is empty"]}, ensure_ascii=False, indent=0))
    else: {"add": add, "todo": todo, "save": save, "embed": embed, "sheet": sheet}[a.cmd](a)
