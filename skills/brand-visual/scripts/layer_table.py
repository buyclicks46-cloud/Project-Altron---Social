"""The one image table: Claude reads each layer image ONCE, then every creative agent reads rows instead of opening images.
  sheets  python layer_table.py sheets --style-refs <dir>                    -> labelled 16-up sheets in <dir>/_layer_sheets (384px cells, about 3,100 tokens a sheet)
  load    python layer_table.py load --style-refs <dir> --rows <rows.txt>    -> checks every tag against references/master-tags.json, measures colours, shape and text space, writes <dir>/layer_tags.json, deletes the sheets
  profile python layer_table.py profile --style-refs <dir>                   -> checks <dir>/_brand_tags.json against the master list
  check   python layer_table.py check                                        -> self-check
Row format, one image per line: layer/ref_01|subject;subject|style;style|look;look|what it shows, about 15 words|the technique worth copying, or blank for a plain texture"""
import argparse, json, shutil, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.dont_write_bytecode = True
from layer_refs import features
MASTER = json.loads((Path(__file__).resolve().parent.parent / "references" / "master-tags.json").read_text(encoding="utf-8"))
EXT = {".jpg", ".jpeg", ".png", ".webp"}; CELL = 384; PER = 16

def images(root):
    return [f for d in sorted(p for p in (root / "layers").iterdir() if p.is_dir()) for f in sorted(d.iterdir()) if f.suffix.lower() in EXT]

def sheets(root):
    out = root / "_layer_sheets"; out.mkdir(exist_ok=True); files = images(root)
    try: font = ImageFont.truetype("arialbd.ttf", 17)
    except OSError: font = ImageFont.load_default()
    for i in range(0, len(files), PER):
        batch = files[i:i + PER]; s = Image.new("RGB", (CELL * 4, CELL * ((len(batch) - 1) // 4 + 1)), (40, 40, 40)); d = ImageDraw.Draw(s)
        for c, f in enumerate(batch):
            im = Image.open(f).convert("RGB"); im.thumbnail((CELL - 4, CELL - 4)); x, y = (c % 4) * CELL, (c // 4) * CELL; s.paste(im, (x + 2, y + 2)); name = f"{f.parent.name}/{f.stem}"
            d.rectangle((x + 2, y + 2, x + 8 + d.textlength(name, font=font), y + 24), fill=(0, 0, 0)); d.text((x + 5, y + 4), name, font=font, fill=(255, 235, 0))
        s.save(out / f"sheet_{i // PER + 1:02}.png")
    print(f"{len(files)} images on {(len(files) - 1) // PER + 1 if files else 0} sheets in {out}. Read each sheet once, then write the rows.")

def parse_row(line, known=MASTER):
    """-> (name, tags, desc, copy, problems)"""
    parts = line.rstrip("\n").split("|");
    if len(parts) != 6: return None, {}, "", "", [f"needs 6 fields, has {len(parts)}: {line[:50]}"]
    name, sub, sty, look, desc, copy = parts; tags = {"subject": sub.split(";"), "style": sty.split(";"), "look": look.split(";")}
    return name, tags, desc, copy, [f"{name}: unknown {g} tag '{t}'" for g, ts in tags.items() for t in ts if t not in known[g]]

def load(root, rows_path):
    files = {f"{f.parent.name}/{f.stem}": f for f in images(root)}; out = []; bad = []; seen = set()
    for line in open(rows_path, encoding="utf-8"):
        if not line.strip(): continue
        name, tags, desc, copy, prob = parse_row(line); bad += prob
        if name is None: continue
        if name not in files: bad.append(f"{name}: no such image"); continue
        seen.add(name); layer = name.split("/")[0]; f = features(files[name]); tags["use"] = [layer] + ([f"text space {f['empty_space']}"] if f["empty_space"] != "none" else [])
        out.append(dict(file=f"{layer}/{files[name].name}", layer=layer, desc=desc, copy=copy, tags=tags, colours=[p["hex"] for p in f["palette"]], shape=f["orientation"], source="claude-read-once"))
    bad += [f"{n}: no row" for n in files if n not in seen]
    if bad: sys.exit("NOT WRITTEN, fix these:\n" + "\n".join(bad))
    (root / "layer_tags.json").write_text(json.dumps(dict(source="Claude read each image once; colours, shape and text space measured", images=out), ensure_ascii=False, indent=0), encoding="utf-8")
    shutil.rmtree(root / "_layer_sheets", ignore_errors=True); print(f"layer_tags.json: {len(out)} rows, about {(root / 'layer_tags.json').stat().st_size // 4} tokens in full")

def profile(root):
    p = json.loads((root / "_brand_tags.json").read_text(encoding="utf-8")); bad = [f"want {g}: {t}" for g, ts in p["want"].items() for t in ts if t not in MASTER[g]] + [f"avoid {g}: {t}" for g, ts in p["avoid"].items() for t in ts if t not in MASTER[g]]
    bad += [f"fonts {r} {g}: {t}" for r, d in p.get("fonts", {}).items() for g, ts in d.items() for t in ts if t not in MASTER[g]]
    if bad: sys.exit("Tags not in the master list (add them there, or pick a listed tag):\n" + "\n".join(bad))
    print("_brand_tags.json OK")

def check():
    known = {"subject": {"house"}, "style": {"photo"}, "look": {"minimal"}}
    assert parse_row("hero/ref_01|house|photo|minimal|A house|Floating steps\n", known)[4] == []
    assert parse_row("hero/ref_01|house|photo|minimal|A house|\n", known)[3] == ""          # blank copy note is allowed
    assert parse_row("hero/ref_01|tree|photo|minimal|A tree|x", known)[4]                    # unknown tag is caught
    assert parse_row("hero/ref_01|house|photo", known)[0] is None                            # wrong field count is caught
    print("check OK")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["sheets", "load", "profile", "check"]); ap.add_argument("--style-refs"); ap.add_argument("--rows"); a = ap.parse_args()
    if a.cmd == "check": check(); sys.exit()
    if not a.style_refs: sys.exit("--style-refs is required")
    root = Path(a.style_refs)
    if a.cmd == "sheets": sheets(root)
    elif a.cmd == "load": load(root, a.rows or sys.exit("--rows is required"))
    else: profile(root)
