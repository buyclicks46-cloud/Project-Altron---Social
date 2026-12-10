"""Study helpers for /video-style (the file keeps its old name; the sorting board page was removed 2026-11-19, owner decision).

Usage:
  python board.py <workspace> --sheets             # step 4: one strip sheet per reel in _sheets/ (all of a reel's strips in one image)
  python board.py <workspace> --notes <file.json>  # step 4: writes titles + recipes into many notes.md at once
                                                   #   {"V03-A07": {"title": "...", "category": "...", "recipe": "..."}}

--vdir DIR (any script): work in DIR instead of 01-brand/style-references/video, for a one-off study of one reel
(fastlane "another reel's style"). DIR must be inside the workspace; the brand's approved style is never touched.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def main():
    a = sys.argv[1:]
    if not a or not ({"--sheets", "--notes"} & set(a)):
        sys.exit(__doc__)
    ws = Path(a[0])
    vdir = Path(sys.argv[sys.argv.index("--vdir") + 1]) if "--vdir" in sys.argv else ws / "01-brand" / "style-references" / "video"  # --vdir: a one-off style study (fastlane), outside the brand style
    lib = vdir / "animations"

    if "--notes" in a:
        recipes = json.loads(Path(a[a.index("--notes") + 1]).read_text(encoding="utf-8"))
        done, missing = 0, []
        for aid, r in recipes.items():
            nf = lib / aid / "notes.md"
            if not nf.exists():
                missing.append(aid)
                continue
            text = nf.read_text(encoding="utf-8")
            head, _, _ = text.partition("## Recipe")
            lines = head.splitlines()
            lines[0] = f"# {aid} {r.get('title', '').strip()}".rstrip()
            nf.write_text("\n".join(lines).rstrip() + "\n\n## Recipe (session, step 4)\n\n"
                          f"Category: {r.get('category', '')}\nWhat happens, measured: {r.get('recipe', '')}\n", encoding="utf-8")
            done += 1
        print(f"{done} notes.md written" + (f"; not in the library: {missing[:10]}" if missing else ""))
        return

    sdir = vdir / "_sheets"
    sdir.mkdir(parents=True, exist_ok=True)
    f = font(15)
    for rdir in sorted((vdir / "_breakdown").glob("[0-9][0-9]")):
        sf = rdir / "shots.json"
        if not sf.exists():
            continue
        shots = json.loads(sf.read_text(encoding="utf-8"))["shots"]
        rows = []
        for s in shots:
            p = lib / s["id"] / "strip.jpg"
            if not p.exists():
                continue
            im = Image.open(p).convert("RGB")
            im = im.resize((960, int(im.height * 960 / im.width)))
            snd = [x.get("role") for x in [s.get("sound")] + [m.get("sound") for m in s.get("moves", [])] if (x or {}).get("role")]
            lab = (f"{s['id']}  {s['start']:.1f}-{s['end']:.1f}s ({s['dur']}s)  moves {len(s.get('moves', []))}"
                   f"  halves {', '.join(f'{k} {v}' for k, v in (s.get('halves') or {}).items())}  sound {', '.join(snd) or '-'}"
                   f"  \"{(s.get('text') or '')[:70]}\"")
            row = Image.new("RGB", (960, im.height + 22), (20, 20, 24))
            ImageDraw.Draw(row).text((4, 3), lab, fill=(240, 240, 120), font=f)
            row.paste(im, (0, 22))
            rows.append(row)
        if not rows:
            continue
        per = 10   # rows per sheet, so each image stays readable
        for k in range(0, len(rows), per):
            part = rows[k:k + per]
            sheet = Image.new("RGB", (960, sum(r.height for r in part)), (0, 0, 0))
            y = 0
            for r in part:
                sheet.paste(r, (0, y))
                y += r.height
            sheet.save(sdir / f"reel{rdir.name}_{k // per + 1}.jpg", quality=82)
    print(f"strip sheets -> {sdir} ({len(list(sdir.glob('*.jpg')))} images)")


if __name__ == "__main__":
    main()
