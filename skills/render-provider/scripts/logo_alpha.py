"""Turn whatever logo file a client gave us into something safe to composite. Shared by stamp_logo.py
and stamp_logo_video.py.

Why (2026-10-18 mock run): most small-business clients only have an opaque PNG/JPG logo, often a
solid-colour badge (white letters on a red tile). The stamp scripts used to refuse every opaque logo,
which blocked every poster, carousel, reel and story for those brands.

Modes:
  auto      (default) transparent logo -> as is. Opaque logo on a uniform background (all four corners
            the same colour) -> pasted as a badge tile, which reads as intentional. Opaque logo with an
            uneven background (a photo crop, a noisy JPG) -> refused: a ragged rectangle looks broken.
  badge     paste any opaque logo as-is.
  knockout  cut a uniform background colour out (soft edge). Use only when the mark still reads on the
            creative without its tile, e.g. a dark logo on a white box.
"""
from PIL import Image

MODES = ("auto", "badge", "knockout")
CORNER_TOL = 12      # max per-channel spread across the 4 corners to call the background uniform
KEY_TOL, KEY_SOFT = 40, 40   # colour distance fully keyed out / ramp width for the soft edge


def _uniform_bg(rgb):
    w, h = rgb.size
    px = [rgb.getpixel(p) for p in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))]
    spread = max(max(c[i] for c in px) - min(c[i] for c in px) for i in range(3))
    return tuple(sum(c[i] for c in px) // 4 for i in range(3)) if spread <= CORNER_TOL else None


def _knockout(logo, bg):
    alpha = []
    for r, g, b, a in logo.getdata():
        d = max(abs(r - bg[0]), abs(g - bg[1]), abs(b - bg[2]))
        alpha.append(0 if d <= KEY_TOL else a if d >= KEY_TOL + KEY_SOFT else a * (d - KEY_TOL) // KEY_SOFT)
    band = Image.new("L", logo.size)
    band.putdata(alpha)
    out = logo.copy()
    out.putalpha(band)
    return out


def prepare(path, mode="auto"):
    """Return (RGBA logo, note). Raises SystemExit with a reason when the logo can't be used cleanly."""
    if mode not in MODES:
        raise SystemExit(f"--logo-mode must be one of {MODES}")
    logo = Image.open(path).convert("RGBA")
    if logo.getchannel("A").getextrema() != (255, 255):
        return logo, "transparent logo"
    if mode == "badge":
        return logo, "opaque logo pasted as a badge (--logo-mode badge)"
    bg = _uniform_bg(logo.convert("RGB"))
    if mode == "knockout":
        if not bg:
            raise SystemExit(f"{path}: background isn't one uniform colour, so it can't be keyed out cleanly. "
                             "Use the brand's transparent logo file, or --logo-mode badge.")
        return _knockout(logo, bg), f"background rgb{bg} keyed out (--logo-mode knockout)"
    if bg:
        return logo, f"opaque logo on a solid rgb{bg} background pasted as a badge tile"
    raise SystemExit(f"{path} is opaque with an uneven background: pasting it would leave a ragged rectangle. "
                     "Use the brand's transparent logo file, or force it with --logo-mode badge.")


if __name__ == "__main__":
    import sys
    lg, note = prepare(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "auto")
    print(note, lg.size)
