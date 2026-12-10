"""One-off: cut each AI employee's main pose out of its character sheet into conductor/assets/team/<name>.jpg.

    python prepare_team_art.py "<characters folder>"

The client live view embeds these (small JPEGs) so building a page never needs the original sheets.
Atlas has no sheet of its own: the lead robot (the 'Eligoo' sheet) stands in for it.
"""
import sys
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "assets" / "team"
SHEETS = {  # employee -> (character sheet file, box as fractions of the sheet: the large pose on the left, clear of caption text)
    "Atlas": ("WhatsApp Image 2026-08-25 at 11.21.23 PM.jpeg", (0.03, 0.215, 0.395, 0.835)),
    "Maven": ("WhatsApp Image 2026-08-26 at 9.55.42 AM.jpeg", (0.03, 0.215, 0.39, 0.84)),
    "Sage": ("WhatsApp Image 2026-08-26 at 9.55.58 AM.jpeg", (0.03, 0.228, 0.39, 0.836)),
    "Pixel": ("WhatsApp Image 2026-08-26 at 9.56.29 AM.jpeg", (0.03, 0.228, 0.375, 0.836)),
    "Radar": ("WhatsApp Image 2026-08-26 at 9.56.40 AM.jpeg", (0.03, 0.238, 0.375, 0.85)),
    "Ledger": ("WhatsApp Image 2026-08-26 at 9.57.35 AM.jpeg", (0.15, 0.215, 0.35, 0.768)),
    "Hook": ("WhatsApp Image 2026-08-26 at 9.58.40 AM.jpeg", (0.03, 0.215, 0.40, 0.835)),
}
ASPECT = 0.56   # width / height of every portrait
H = 330


def main():
    src = Path(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (f, box) in SHEETS.items():
        im = Image.open(src / f).convert("RGB")
        w, h = im.size
        c = im.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)))
        bg = c.getpixel((2, 2))                         # the sheet's own light grey, above the head
        want = round(c.height * ASPECT)
        if c.width < want:                              # pad narrow poses to the common shape
            canvas = Image.new("RGB", (want, c.height), bg)
            canvas.paste(c, ((want - c.width) // 2, 0))
            c = canvas
        else:                                           # trim wide ones evenly
            cut = (c.width - want) // 2
            c = c.crop((cut, 0, cut + want, c.height))
        c = c.resize((round(want * H / c.height), H), Image.LANCZOS)
        from PIL import ImageDraw                          # blank the thin strips where caption text and the next pose bleed in
        dr = ImageDraw.Draw(c)
        dr.rectangle((0, int(c.height * 0.972), c.width, c.height), fill=bg)
        dr.rectangle((int(c.width * 0.985), 0, c.width, c.height), fill=bg)
        c.save(OUT / (name.lower() + ".jpg"), "JPEG", quality=82, optimize=True)
        print(name, c.size, (OUT / (name.lower() + ".jpg")).stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
