"""Composite a brand's real logo file onto a rendered image, deterministically.

Why this exists (2026-09-22): image models render a logo from a text description
imprecisely — wrong letterforms, wrong glyph shape, invented details. The designer
skills now describe a RESERVED ZONE (leave this area flat and empty) instead of
asking the model to draw the logo. This script stamps the actual logo PNG into
that zone after the model has run, so the logo pixels are always exactly correct.

Usage:
  python stamp_logo.py <image> <logo_png> --x-pct <x> --y-pct <y> --w-pct <w> [--out <path>]

<image>    the rendered deliverable (poster or one carousel slide), any size.
<logo_png> the brand's real logo file (must have alpha transparency for a clean edge;
           an opaque logo will paste as a hard rectangle — use the RGBA variant).
--x-pct / --y-pct   top-left corner of the reserved zone, as a fraction of canvas
                    width/height (0-1). Must match the zone the designer skill wrote
                    into the prompt, or the logo won't land where the composition
                    left room for it.
--w-pct             logo width as a fraction of canvas width (0-1). Height follows
                    the logo's own aspect ratio.
--out               defaults to overwriting <image> in place.

Exits non-zero if either file is missing or the logo has no alpha channel at all
(a fully opaque logo would paste as a visible rectangle, which defeats the point).
"""
import argparse
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import logo_alpha  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("image")
    p.add_argument("logo_png")
    p.add_argument("--x-pct", type=float, required=True)
    p.add_argument("--y-pct", type=float, required=True)
    p.add_argument("--w-pct", type=float, required=True)
    p.add_argument("--out", default=None)
    p.add_argument("--logo-mode", default="auto", choices=logo_alpha.MODES,
                   help="auto: transparent as-is, solid-background logo as a badge tile; badge; knockout (see logo_alpha.py)")
    a = p.parse_args()

    image_path = Path(a.image)
    logo_path = Path(a.logo_png)
    if not image_path.exists():
        sys.exit(f"image not found: {image_path}")
    if not logo_path.exists():
        sys.exit(f"logo not found: {logo_path}")

    base = Image.open(image_path).convert("RGBA")
    logo, note = logo_alpha.prepare(logo_path, a.logo_mode)
    print(f"logo: {note}", file=sys.stderr)

    canvas_w, canvas_h = base.size
    target_w = max(1, round(canvas_w * a.w_pct))
    scale = target_w / logo.width
    target_h = max(1, round(logo.height * scale))
    logo_resized = logo.resize((target_w, target_h), Image.LANCZOS)

    x = round(canvas_w * a.x_pct)
    y = round(canvas_h * a.y_pct)
    base.alpha_composite(logo_resized, dest=(x, y))

    out_path = Path(a.out) if a.out else image_path
    base.convert("RGB").save(out_path, "PNG") if out_path.suffix.lower() in (".jpg", ".jpeg") else base.save(out_path)
    print(str(out_path))


if __name__ == "__main__":
    main()
