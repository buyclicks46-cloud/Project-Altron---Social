"""Brand -> Remotion template brand.json (Talking head, text behind the speaker). No interview: the brand is already on file.

Usage: python brand_to_remotion.py --context <_brand_context.json> --out <work>/src/brand.json
         [--impact FONT --sans FONT --script FONT --serif FONT] [--secondary #FFFFFF] [--no-glow]
Colours : palette.primary.hex -> accent, palette.shade.hex -> card fill (dark), secondary defaults to white.
Fonts   : brand_ruleset.typography.picks heading -> impact, body -> sans (written by /brand-visual's font picker).
          Google Fonts only. No picks and no --impact/--sans = exit 2: never guess a brand font.
Exit 0 ok, 2 missing input.
"""
import argparse
import json
import re
import sys

HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--context", required=True)
    ap.add_argument("--out", required=True)
    for k in ("impact", "sans", "script", "serif"):
        ap.add_argument(f"--{k}")
    ap.add_argument("--impact-weight", type=int, help="400 for single-weight condensed fonts (Anton), 800 for bold sans")
    ap.add_argument("--secondary", default="#FFFFFF")
    ap.add_argument("--no-glow", action="store_true", help="use when the brand's rules say no glow/neon")
    a = ap.parse_args()

    ctx = json.load(open(a.context, encoding="utf-8"))
    pal = ctx.get("palette") or {}
    prim = pal.get("primary") or {}
    if not HEX.match(str(prim.get("hex", ""))):
        sys.exit("blocked_missing_input: palette.primary.hex not found in _brand_context.json")
    # card fill must be dark: darkest of shade / deep_foundation (some brands' "shade" is a mid tone)
    dark = [h for h in ((pal.get(k) or {}).get("hex") if isinstance(pal.get(k), dict) else pal.get(k) for k in ("deep_foundation", "shade"))
            if isinstance(h, str) and HEX.match(h)]
    shade = min(dark, key=lambda h: sum(int(h[i:i + 2], 16) for i in (1, 3, 5))) if dark else None
    typ = (ctx.get("brand_ruleset") or {}).get("typography")
    picks = (typ.get("picks") if isinstance(typ, dict) else None) or {}
    impact = a.impact or (picks.get("heading") or {}).get("family")
    sans = a.sans or (picks.get("body") or {}).get("family")
    if not (impact and sans):
        print("blocked_missing_input: no brand_ruleset.typography.picks (heading/body). Pass --impact and --sans "
              "with the brand's Google Font names, or run /brand-visual's font picker. Not guessing a font.", file=sys.stderr)
        sys.exit(2)
    b = ctx.get("brand")
    name = b.get("name") if isinstance(b, dict) else b
    out = {
        "name": name or "brand", "accentName": prim.get("name", "accent"), "accent": prim["hex"],
        "secondary": a.secondary, "glow": not a.no_glow,
        "cardFill": shade if shade and HEX.match(shade) else "#0B0B0C",
        # script/serif are occasional accents: default to the body font rather than invent a second brand font
        "fonts": {"impact": impact, "script": a.script or sans, "sans": sans, "serif": a.serif or sans},
        "impactWeight": a.impact_weight or int((picks.get("heading") or {}).get("weight") or 400),
        "localFonts": [],
    }
    json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1)
    print(f"brand.json -> {a.out}: accent {out['accent']}, impact {impact}, sans {sans}, glow {out['glow']}")


if __name__ == "__main__":
    main()
