"""Verify rendered images and publish them under deliverable names. (poster + carousel)

Usage: python finalize_images.py <_system/render/{stem}/render.json> [--pick <image-name>]

For each manifest item, takes its image named --pick (default: the item's last image), checks it exists,
reads its real size with ffprobe, and publishes it (only if its aspect ratio is right) at the brand-locked
canvas size from the manifest: an image a model returned at another size (e.g. 1104x1472 for 1080x1440) is
resampled to it (LANCZOS, the raw render is never touched). It goes to:
  one item    -> 03-creatives/{kind}/{stem}.png            (poster)
  many items  -> 03-creatives/{kind}/{stem}_{item_id}.png   (carousel: _slide1 ... _slide5)
Those names match the 03-creatives/{kind}/ globs client-handoff uses, so only verified images
ever land there. Records the result in the manifest under "finalized".
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path


def size(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    w, h = r.stdout.strip().split(",")[:2]
    return int(w), int(h)


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    mpath = Path(a[0])
    m = json.loads(mpath.read_text(encoding="utf-8"))
    pick = a[a.index("--pick") + 1] if "--pick" in a else None
    aw, ah = (int(x) for x in m["aspect"].split(":"))

    chosen, missing = [], []
    for it in m["items"]:
        imgs = it.get("images") or []
        im = next((i for i in imgs if i["name"] == pick), None) if pick else (imgs[-1] if imgs else None)
        if not im or not Path(im["file"]).exists():
            missing.append(it["id"])
        else:
            chosen.append((it, im))
    if missing:
        sys.exit(f"images missing for {missing} - render them (or drop them in under the render-pack filenames) first")

    single = len(m["items"]) == 1
    out, bad_aspect, small = [], [], []
    for it, im in chosen:
        w, h = size(im["file"])
        dest = Path(m["out_base"]).parent / (f"{m['stem']}.png" if single else f"{m['stem']}_{it['id']}.png")
        dest.parent.mkdir(parents=True, exist_ok=True)
        if abs(w / h - aw / ah) > 0.02:
            # never publish a wrong-aspect image at deliverable level; drop any stale copy from an earlier run too
            bad_aspect.append({"item": it["id"], "got": f"{w}x{h}", "want": m["aspect"]})
            dest.unlink(missing_ok=True)
            continue
        if m.get("size") and (w < m["size"][0] * 0.9 or h < m["size"][1] * 0.9):
            small.append({"item": it["id"], "got": f"{w}x{h}", "want": f"{m['size'][0]}x{m['size'][1]}"})
        tw, th = (m["size"] if m.get("size") else (w, h))
        if (w, h) != (tw, th):
            if abs(w / h - tw / th) > 0.02:
                bad_aspect.append({"item": it["id"], "got": f"{w}x{h}", "want": f"{tw}x{th}"})
                continue
            from PIL import Image  # only needed when a resample is required
            Image.open(im["file"]).convert("RGB").resize((tw, th), Image.LANCZOS).save(dest, "PNG")
            w, h = tw, th
        else:
            shutil.copyfile(im["file"], dest)
        out.append({"item": it["id"], "file": dest.as_posix(), "size": f"{w}x{h}"})

    m["finalized"] = {"images": out, "wrong_aspect": bad_aspect, "undersized": small}
    mpath.write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(m["finalized"], indent=2))
    sys.exit(3 if bad_aspect else 0)


if __name__ == "__main__":
    main()
