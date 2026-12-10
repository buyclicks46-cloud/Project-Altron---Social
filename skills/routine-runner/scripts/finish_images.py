"""Finish rendered poster / carousel images: verify, resize to the locked canvas, stamp the real logo at its fixed zone.

Usage: python finish_images.py <workspace>

For every _system/render/poster_*/ and carousel_*/ manifest this runs render-provider's finalize_images.py (resamples to the
brand-locked size, never touches the raw render) and then stamps the logo at `_brand_context.json -> logo_zones[kind]`.
Re-running is safe: finalize rebuilds the deliverable from the raw render, so the logo is never stamped twice.
"""
import json
import subprocess
import sys
from pathlib import Path

from rr_common import SYSTEM, brand_context, load_routine, log, logo_zone_for, workspace, write_zone_sidecar

SKILLS = Path(__file__).resolve().parents[2]
RP = SKILLS / "render-provider" / "scripts"


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    ws = workspace(a[0])
    r = load_routine(ws)
    ctx = brand_context(ws)
    zones = ctx.get("logo_zones") or {}
    logo = (ctx.get("asset_paths") or {}).get("logo")
    done = []
    for mp in sorted((ws / SYSTEM / "render").glob("*/render.json")):
        m = json.loads(mp.read_text(encoding="utf-8"))
        kind = m["kind"]
        if kind not in ("poster", "carousel"):
            continue
        p = subprocess.run([sys.executable, str(RP / "finalize_images.py"), str(mp.relative_to(ws))], cwd=ws, capture_output=True, text=True)
        if p.returncode:
            sys.exit(f"finalize failed for {m['stem']}:\n{p.stdout}\n{p.stderr}")
        fin = json.loads(mp.read_text(encoding="utf-8"))["finalized"]["images"]
        z, z_src = logo_zone_for(m, ctx, kind)                          # the creative's own zone, else the brand default
        for img in fin:
            if z and logo:
                s = subprocess.run([sys.executable, str(RP / "stamp_logo.py"), img["file"], logo, "--x-pct", str(z["x_pct"]),
                                    "--y-pct", str(z["y_pct"]), "--w-pct", str(z["w_pct"])], cwd=ws, capture_output=True, text=True)
                if s.returncode:
                    sys.exit(f"logo stamp failed for {img['file']}:\n{s.stderr}")
                # stamp_logo saves RGBA; deliverables are plain RGB PNG
                from PIL import Image
                fp = ws / img["file"]
                Image.open(fp).convert("RGB").save(fp, "PNG")
                write_zone_sidecar(fp, z, z_src)
            done.append(img["file"])
    log(ws, r["slug"], "finish_images", files=done)
    print(f"finished {len(done)} image(s) at the locked size with the logo stamped:")
    for f in done:
        print("  " + f)
    if not done:
        sys.exit("no poster/carousel render manifests found under _system/render/")


if __name__ == "__main__":
    main()
