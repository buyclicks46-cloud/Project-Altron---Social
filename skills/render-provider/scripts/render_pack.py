"""Validate a render spec and turn it into a provider-neutral render pack + manifest.

Shared by reel-render, story-render, carousel-render, poster-render.

Usage: python render_pack.py <spec.json> <_system/providers.json | old render-provider.json> [--brand-suffix "<text>"]

SPEC (written by the calling skill — by a parser or by Claude reading the storyboard):
{
  "kind": "reel | story | carousel | poster",
  "stem": "reel_reel-03_20260919",          # deliverable base name, matches the designer's file stem
  "source": "03-creatives/reel/reel_reel-03_20260919.md",
  "aspect": "9:16", "size": [1080, 1920],
  "prompt_tail": "...",                     # appended to every image prompt (kind-specific negatives)
  "append_brand": true,                     # false when the prompt is already brand-immersed (poster)
  "items": [
    {"id": "scene1", "duration": 4, "vo_en": "", "vo_ta": "",
     "images": [{"name": "start", "op": "t2i", "prompt": "..."},
                {"name": "end",   "op": "t2i", "prompt": "..."}],
     "clip": {"motion": "...", "start": "start", "end": "end"}},       # clip only for reel/story
    {"id": "slide2",
     "images": [{"name": "slide", "op": "i2i", "prompt": "...",
                 "refs": ["01-brand/style-references/ref.png", "00-client-files/logo.png", "@slide1/slide"]}]}  # "@item/name" = an earlier output
  ]
}

Logo zone (owner 2026-11-23: composition-derived, not fixed per brand): "logo_zone": {"x_pct":..,"y_pct":..,"w_pct":..} in the spec, or, when the spec has none,
the designer's `LOGO ZONE (for compositing): x_pct 0.70, y_pct 0.88, w_pct 0.20` line read from "source". It is validated (fractions of the canvas, inside
it) and stored in render.json as "logo_zone" (+ "logo_zone_from"); routine-runner's finishers stamp there and QA checks there. None found = null: the
finishers then fall back to the brand's _brand_context.json logo_zones.

Real products (2026-12-03): a prompt of any kind may carry one of these marks. They are resolved here, so every designer only writes the mark:
  {product:P01}    draw this scene around the brand's REAL product. The approved master photo is added as the last reference image,
                   a t2i image becomes i2i, and the product's own rules are added to the prompt.
  {shot:P01-S02}   use this approved picture as the image, exactly as it is. Nothing is generated or paid for it.
  {hold}           (reel end frame) no end frame: the clip starts from the start frame and only the camera moves.
A clip whose frames show a product gets a keep-the-product rule in its motion prompt. The marks read
01-brand/style-references/product/products.json (approved by /product-shoot); the product-shoot itself (kind "product") reads its draft.

Writes _system/render/{stem}/ (render.json manifest, renderpack.md, and every provider output under a fixed
filename {id}_{name}.png / {id}.mp4). Work files live under _system/render/ on purpose: client-handoff globs 03-creatives/{kind}/,
so only finished deliverables may sit there.
"""
import json
import re
import sys
from pathlib import Path

OPS = {"t2i", "i2i"}
# Storyboard *document* layout language. If it reaches a model, you get a picture of a storyboard sheet.
LAYOUT_LEAKS = ["storyboard planning", "planning document", "planning doc", "footer bar", "row headers",
                "layout structure", "row separator", "column 1", "column 2", "thumbnail row", "copy column"]


def out_base(spec):
    """03-creatives/<kind>/<stem>; a reel gets its own folder: 03-creatives/reel/<post_id>/<stem> (stem = reel_<post_id>_<date>)."""
    base = Path("03-creatives") / spec["kind"]
    if spec["kind"] == "reel":
        base = base / re.match(r"reel_(.+?)(?:_\d{8})?$", spec["stem"]).group(1)
    return base / spec["stem"]


ZONE_NUM = r"{k}\s*[:=]?\s*(0?\.\d+|[01](?:\.0+)?)(?![\d.])"     # a real number: the template's "[0-1]" placeholder never matches


def check_zone(z):
    """A logo zone is three fractions; the logo must fit inside the canvas. Returns the zone as floats or raises ValueError."""
    z = {k: float(z[k]) for k in ("x_pct", "y_pct", "w_pct")}
    if not (0 <= z["x_pct"] < 1 and 0 <= z["y_pct"] < 1 and 0.03 <= z["w_pct"] <= 0.6 and z["x_pct"] + z["w_pct"] <= 1.0001):
        raise ValueError(f"logo zone does not fit the canvas: {z}")
    return z


def logo_zone_from_text(text):
    """The first 'LOGO ZONE' line of a designer file that carries real numbers for x_pct, y_pct and w_pct, else None."""
    for line in text.splitlines():
        if "LOGO ZONE" not in line.upper():
            continue
        got = {}
        for k in ("x_pct", "y_pct", "w_pct"):
            m = re.search(ZONE_NUM.format(k=k), line)
            if not m:
                break
            got[k] = float(m.group(1))
        else:
            return check_zone(got)
    return None


def find_logo_zone(spec):
    """(zone or None, where it came from). Spec value first, then the designer's source file."""
    if spec.get("logo_zone"):
        return check_zone(spec["logo_zone"]), "spec"
    src = spec.get("source")
    if src and Path(src).is_file():
        z = logo_zone_from_text(Path(src).read_text(encoding="utf-8", errors="ignore"))
        if z:
            return z, "storyboard"
    return None, None


def fail(msg):
    sys.exit(f"SPEC INVALID: {msg}")


PRODUCTS = Path("01-brand/style-references/product")
MARK = re.compile(r"\{(product|shot):\s*([\w-]+)\s*\}")
KEEP = ("Reference image {n} is the real product: {what}. Show that exact object. Its shape, proportions, materials, colours and every "
        "printed word, symbol and line stay as they are in that photo: same spelling, same lettering, same size and position on the "
        "product. Only the light, the shadows and the viewing angle follow this scene, so it sits in the picture with real contact "
        "shadows and does not look pasted on. The only lettering on the product is what is printed on the real one; add none and remove none")
KEEP_CLIP = ("The product is a solid real object: its shape, label, lettering and colours stay the same in every frame. It does not bend, "
             "melt, change size or turn to show a side that is not visible in the first frame; only the camera, the light and things around it move")


def max_refs(prov):
    """How many reference images the brand's image-to-image model takes. Manual platform: a person does it, no limit."""
    c = prov.get("image_to_image") or {}
    if prov.get("provider", "manual") == "manual" or prov.get("access") == "manual":
        return 99
    if not c.get("model"):
        fail("a product picture needs an image_to_image model in _system/providers.json (render section)")
    return c.get("max_refs") or (16 if c.get("image_field_is_list") else 1)


def pad_to(src, aspect, out):
    """The master photo on a canvas of the wanted shape: some models copy the first reference's shape instead of taking one."""
    from PIL import Image
    im = Image.open(src).convert("RGB")
    aw, ah = (int(x) for x in aspect.split(":"))
    w, h = max(im.width, round(im.height * aw / ah)), max(im.height, round(im.width * ah / aw))
    canvas = Image.new("RGB", (w, h), im.getpixel((2, 2)))
    canvas.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    return out.as_posix()


def resolve_products(spec, prov, work):
    """Replace the {product:..}, {shot:..} and {hold} marks in place. Returns the ready-made pictures to copy: [(image, source file)]."""
    marked = [im for it in spec["items"] for im in it.get("images", []) if MARK.search(im.get("prompt") or "")]
    sheet = {}
    if marked:
        f = PRODUCTS / ("products.draft.json" if spec["kind"] == "product" else "products.json")
        if not f.is_file():
            fail(f"a prompt names a product, but {f.as_posix()} does not exist: run /product-shoot first")
        sheet = json.loads(f.read_text(encoding="utf-8"))
        if spec["kind"] != "product" and not sheet.get("approved"):
            fail(f"{f.as_posix()} is not approved by the owner yet")
    prods = {p["id"]: p for p in sheet.get("products", [])}
    shots = {s["id"]: (s, p) for p in prods.values() for s in p.get("shots", [])}
    ready = []
    for it in spec["items"]:
        clip, shows = it.get("clip"), False
        for im in list(it.get("images", [])):
            where = f"{it['id']}/{im['name']}"
            if (im.get("prompt") or "").find("{hold}") >= 0:
                if not clip or clip.get("end") != im["name"]:
                    fail(f"{where}: {{hold}} is only for a clip's end frame")
                it["images"].remove(im)
                clip["end"] = None
                continue
            found = MARK.findall(im.get("prompt") or "")
            if not found:
                continue
            shows = True
            if any(kind == "shot" for kind, _ in found):
                if len(found) > 1:
                    fail(f"{where}: a {{shot:..}} picture is used as it is, so it cannot be combined with another mark")
                s, _p = shots.get(found[0][1]) or fail(f"{where}: no approved picture {found[0][1]} (have: {sorted(shots) or 'none'})")
                if s["aspect"] != spec["aspect"]:
                    fail(f"{where}: {s['id']} is {s['aspect']}, this creative is {spec['aspect']}: pick another picture or shoot it in {spec['aspect']}")
                if not Path(s["file"]).is_file():
                    fail(f"{where}: file not found: {s['file']}")
                ready.append((im, s["file"]))
                im.update(op="t2i", prompt=f"approved product picture {s['id']}, used as it is")
                im.pop("refs", None)
                im["ready"] = True
                continue
            refs, keep = list(im.get("refs") or []), []
            if refs and not refs[0].startswith("@") and Path(refs[0]).is_file():     # a style picture first: cut to the wanted shape, same reason as pad_to
                from PIL import Image, ImageOps
                pic = Image.open(refs[0]).convert("RGB")
                aw, ah = (int(x) for x in spec["aspect"].split(":"))
                if abs(pic.width / pic.height - aw / ah) > 0.02:
                    k = min(pic.width / aw, pic.height / ah)
                    work.mkdir(parents=True, exist_ok=True)
                    refs[0] = (work / f"style_{it['id']}_{im['name']}.png").as_posix()
                    ImageOps.fit(pic, (round(aw * k), round(ah * k))).save(refs[0])
            for pid in dict.fromkeys(i for _, i in found):
                p = prods.get(pid) or fail(f"{where}: no product {pid} (have: {sorted(prods) or 'none'})")
                src = p.get("master") if p.get("master") and Path(p["master"]).is_file() else (p.get("source") or [""])[0]
                if not Path(src).is_file():
                    fail(f"{where}: no photo on file for {pid}: {src}")
                if len(refs) >= max_refs(prov):
                    if any(r.startswith(f"@{it['id']}/") for r in refs):      # an edit of this item's own frame, which already shows the product
                        keep.append("The product in the reference image is real: keep its shape, colours and every printed word exactly as they are")
                        continue
                    fail(f"{where}: needs {len(refs) + 1} reference images, but the model takes {max_refs(prov)}: pick one that takes several")
                refs.append(src if refs else pad_to(src, spec["aspect"], work / f"ref_{pid}.png"))
                keep.append(". ".join([KEEP.format(n=len(refs), what=p["what"])] + [x.rstrip(". ") for x in p.get("always_say", [])]))
            im.update(op="i2i", refs=refs, keep=". ".join(keep), prompt=re.sub(r"\s+", " ", MARK.sub(
                lambda m: "the real product" if len(prods) == 1 or len(found) == 1 else f"the real product ({prods[m[2]]['name']})", im["prompt"])).strip())
        if clip and shows:
            clip["motion"] = f"{clip['motion'].rstrip('. ')}. {KEEP_CLIP}"
    return ready


def validate(spec):
    for k in ("kind", "stem", "aspect", "items"):
        if not spec.get(k):
            fail(f"missing '{k}'")
    ids = set()
    for it in spec["items"]:
        iid = it.get("id") or fail("item without id")
        if iid in ids:
            fail(f"duplicate item id {iid}")
        names = set()
        for im in it.get("images", []):
            if im.get("op") not in OPS:
                fail(f"{iid}: image op must be t2i or i2i, got {im.get('op')}")
            if not (im.get("prompt") or "").strip():
                fail(f"{iid}/{im.get('name')}: empty prompt")
            low = im["prompt"].lower()
            leaks = [w for w in LAYOUT_LEAKS if w in low]
            if leaks:
                fail(f"{iid}/{im['name']}: storyboard-layout text leaked into the prompt {leaks} - "
                     "use only the per-slide/frame content, not S2-S5/S7-S15")
            if im["op"] == "i2i":
                refs = im.get("refs") or fail(f"{iid}/{im['name']}: i2i needs refs")
                for r in refs:
                    if r.startswith("@"):
                        src_item, _, src_name = r[1:].partition("/")
                        if src_item not in ids and src_item != iid:
                            fail(f"{iid}: ref {r} points at an item that isn't rendered earlier")
                    elif not Path(r).exists():
                        fail(f"{iid}: ref file not found: {r}")
            names.add(im["name"])
        clip = it.get("clip")
        if clip:
            if not it.get("duration"):
                fail(f"{iid}: clip item needs duration")
            for side in ("start", "end"):
                if clip.get(side) and clip[side] not in names:
                    fail(f"{iid}: clip.{side}='{clip[side]}' is not one of this item's images {sorted(names)}")
            if not clip.get("start"):
                fail(f"{iid}: clip needs a start image")
        if not it.get("images") and not clip:
            fail(f"{iid}: nothing to render")
        ids.add(iid)


def _selftest():
    assert logo_zone_from_text("**LOGO ZONE (for compositing):** x_pct 0.70, y_pct 0.88, w_pct 0.20 — reserved empty") == {"x_pct": 0.7, "y_pct": 0.88, "w_pct": 0.2}
    assert logo_zone_from_text("**LOGO ZONE (for compositing):** x_pct [0-1], y_pct [0-1], w_pct [0-1]") is None       # the unfilled template
    assert logo_zone_from_text("no zone here") is None
    assert logo_zone_from_text("LOGO ZONE: x_pct=.8, y_pct=0.1, w_pct=0.16")["x_pct"] == 0.8
    for bad in ({"x_pct": 0.95, "y_pct": 0.1, "w_pct": 0.2}, {"x_pct": 0.1, "y_pct": 0.1, "w_pct": 0.9}):
        try:
            check_zone(bad); raise AssertionError(bad)
        except ValueError:
            pass
    assert find_logo_zone({"logo_zone": {"x_pct": 0.1, "y_pct": 0.2, "w_pct": 0.2}})[1] == "spec" and find_logo_zone({"source": "nope.md"}) == (None, None)
    print("render_pack logo zone selftest OK")
    _selftest_products()


def _selftest_products():
    import os
    import tempfile
    from PIL import Image
    here = os.getcwd()
    many, one = {"provider": "x", "image_to_image": {"model": "m", "max_refs": 4}}, {"provider": "x", "image_to_image": {"model": "m", "max_refs": 1}}

    def spec(start, end="calm {hold}", aspect="9:16"):
        return {"kind": "reel", "stem": "reel_t", "aspect": aspect, "items": [{"id": "scene1", "duration": 4, "clip": {"motion": "slow push in.", "start": "start", "end": "end"},
                "images": [{"name": "start", "op": "t2i", "prompt": start}, {"name": "end", "op": "i2i", "refs": ["@scene1/start"], "prompt": end}]}]}

    def refused(sp, prov=many):
        try:
            resolve_products(sp, prov, Path("w"))
        except SystemExit:
            return True
        return False

    with tempfile.TemporaryDirectory() as t:
        os.chdir(t)
        try:
            plain = spec("a desk", "a tidy desk"); before = json.dumps(plain)
            assert resolve_products(plain, {}, Path("w")) == [] and json.dumps(plain) == before          # no mark = nothing changes, no model needed
            assert refused(spec("{product:P01} on a desk"))                                              # no product sheet
            PRODUCTS.mkdir(parents=True)
            Image.new("RGB", (100, 100), "red").save("m.png"); Image.new("RGB", (90, 160), "red").save("s.png")
            d = {"products": [{"id": "P01", "name": "Jar", "what": "black jar", "always_say": ["matte label."], "master": "m.png", "source": ["m.png"],
                               "shots": [{"id": "P01-S01", "aspect": "9:16", "file": "s.png"}]}]}
            (PRODUCTS / "products.json").write_text(json.dumps(d))
            assert refused(spec("{product:P01} on a desk"))                                              # not approved
            (PRODUCTS / "products.json").write_text(json.dumps({**d, "approved": {"by": "t"}}))
            s = spec("{product:P01} on a desk"); resolve_products(s, many, Path("w")); im = s["items"][0]["images"]
            assert len(im) == 1 and im[0]["op"] == "i2i" and im[0]["refs"] == ["w/ref_P01.png"] and "matte label" in im[0]["keep"] and "{" not in im[0]["prompt"]
            w, h = Image.open("w/ref_P01.png").size
            assert abs(w / h - 9 / 16) < 0.02 and s["items"][0]["clip"]["end"] is None and "solid real object" in s["items"][0]["clip"]["motion"]
            s = spec("{product:P01}", "{product:P01} now wet"); resolve_products(s, many, Path("w"))
            assert s["items"][0]["images"][1]["refs"] == ["@scene1/start", "m.png"] and "image 2" in s["items"][0]["images"][1]["keep"]
            s = spec("{product:P01}", "{product:P01} now wet"); resolve_products(s, one, Path("w"))
            assert s["items"][0]["images"][1]["refs"] == ["@scene1/start"]                               # one-reference model: the frame already shows it
            s = spec("{product:P01}"); s["items"][0]["images"][0].update(op="i2i", refs=["m.png"]); resolve_products(s, many, Path("w"))
            assert s["items"][0]["images"][0]["refs"] == ["w/style_scene1_start.png", "m.png"] and Image.open("w/style_scene1_start.png").size == (56, 100)
            s = spec("{shot:P01-S01}"); got = resolve_products(s, many, Path("w"))
            assert got[0][1] == "s.png" and s["items"][0]["images"][0]["ready"]
            assert refused(spec("{shot:P01-S01}", aspect="3:4")) and refused(spec("{shot:P01-S09}")) and refused(spec("{product:P09}"))
            assert refused(spec("{hold}")) and refused(spec("{product:P01}"), {"provider": "x"})
        finally:
            os.chdir(here)
    print("render_pack product selftest OK")


def main():
    a = sys.argv[1:]
    if a == ["--selftest"]:
        return _selftest()
    if len(a) < 2:
        sys.exit(__doc__)
    spec = json.loads(Path(a[0]).read_text(encoding="utf-8"))
    prov = json.loads(Path(a[1]).read_text(encoding="utf-8"))
    prov = prov.get("render", prov)  # providers.json keeps these settings under "render"
    brand = a[a.index("--brand-suffix") + 1] if "--brand-suffix" in a else ""
    work = Path("_system") / "render" / spec["stem"]
    mpath = work / "render.json"
    if mpath.exists():
        sys.exit(f"{mpath.as_posix()} already exists - this is a resume; do not overwrite recorded job ids")
    ready = resolve_products(spec, prov, work)
    validate(spec)
    try:
        zone, zone_from = find_logo_zone(spec)
    except (ValueError, KeyError) as e:
        fail(f"bad logo_zone: {e}")

    work.mkdir(parents=True, exist_ok=True)

    tail_parts = [spec.get("prompt_tail", "")]
    if spec.get("append_brand", True) and brand:
        tail_parts.insert(0, brand)
    tail = ". ".join(p for p in tail_parts if p)

    items, n_img, n_clip, n_i2i = [], 0, 0, 0
    for it in spec["items"]:
        imgs = []
        for im in it.get("images", []):
            file = work / f"{it['id']}_{im['name']}.png"
            src = next((f for i, f in ready if i is im), None)
            if src:                                              # an approved product picture: already made, nothing to pay for
                from PIL import Image
                Image.open(src).convert("RGB").save(file)
            else:
                n_img += 1
                n_i2i += im["op"] == "i2i"
            parts = [im["prompt"].rstrip(". "), tail, im.get("keep", "")]     # the product rule comes last, after "no text, no logo" tails
            imgs.append({**{k: v for k, v in im.items() if k != "keep"}, "prompt": ". ".join(p for p in parts if p) if tail or im.get("keep") else im["prompt"],
                         "file": file.as_posix(), "job": None, "url": None, "model": None, "status": "done" if src else "planned"})
        clip = None
        if it.get("clip"):
            n_clip += 1
            clip = {**it["clip"], "file": (work / f"{it['id']}.mp4").as_posix(), "job": None, "url": None,
                    "model": None, "end_frame_honoured": None, "status": "planned"}
        items.append({**{k: v for k, v in it.items() if k not in ("images", "clip")}, "images": imgs, "clip": clip})

    manifest = {
        "kind": spec["kind"], "stem": spec["stem"], "source": spec.get("source"),
        "aspect": spec["aspect"], "size": spec.get("size"),
        "logo_zone": zone, "logo_zone_from": zone_from,
        "work_dir": work.as_posix(), "out_base": out_base(spec).as_posix(),
        "provider": prov.get("provider", "manual"), "provider_config": prov,
        "spend": {"balance_before": None, "balance_after": None, "unit": prov.get("spend_unit")},
        "items": items,
    }
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    def model(op):
        return prov.get({"t2i": "text_to_image", "i2i": "image_to_image", "i2v": "image_to_video"}[op], {}).get("model") or f"(your {op} model)"

    L = [f"# Render pack — {spec['stem']}", "",
         f"Provider: **{manifest['provider']}** · aspect **{spec['aspect']}**"
         + (f" ({spec['size'][0]}x{spec['size'][1]})" if spec.get("size") else ""), "",
         "Any tool works. Render in order (later items may use earlier outputs as references) and save every",
         "output under the exact filename shown — the finishing scripts pick them up by name.", ""]
    for it in items:
        L += [f"## {it['id']}" + (f" — {it['duration']}s" if it.get("duration") else ""), ""]
        for im in it["images"]:
            if im.get("ready"):
                L += [f"**{im['name']}** · already made (approved product picture) -> `{im['file']}`", ""]
                continue
            L += [f"**{im['name']}** · {im['op']} · model `{model(im['op'])}` -> `{im['file']}`"]
            if im.get("refs"):
                L += ["Reference images: " + ", ".join(f"`{r}`" for r in im["refs"])]
            L += ["", f"> {im['prompt']}", ""]
        if it["clip"]:
            c = it["clip"]
            L += [f"**clip** · image-to-video · model `{model('i2v')}` · >= {it['duration']}s -> `{c['file']}`",
                  f"Start = `{it['id']}_{c['start']}.png`" + (f", End = `{it['id']}_{c['end']}.png`" if c.get("end") else ""),
                  "", f"> {c['motion']}", ""]
    (work / "renderpack.md").write_text("\n".join(L), encoding="utf-8")
    print(json.dumps({"manifest": mpath.as_posix(), "render_pack": (work / "renderpack.md").as_posix(),
                      "jobs": {"t2i": n_img - n_i2i, "i2i": n_i2i, "i2v": n_clip}}, indent=2))


if __name__ == "__main__":
    main()
