# Brand mapping

Source: `01-brand/style-references/_brand_context.json` (written by the visual-identity step): `palette` (named roles with hex), `brand_ruleset.typography`, `asset_paths.logo`, `brand.name/slug/tagline/category`. The mapping is done by `build_dashboard.py` using the copied `brand_theme.py`.

## Page theme

`brand_theme.derive_tokens` picks light or dark from the brand's neutral and produces `--bg --panel --fg --muted --line --accent --on-accent --ok --warn --info`, every text/ground pair nudged to at least 4.5:1 contrast. `build_dashboard.py` adds aliases the template uses: `--red` (accent), `--red-2` (darker accent), `--gold` (complement), `--sun`, `--ink` (deep foundation, nudged to read on the gold chips), `--paper` (neutral), `--sky-a` (tint; the shade on dark brands), `--sky-b` (bg). The brand decides the mode; the page does not follow the viewer's system theme. The body has an explicit background token.

## Scene palette

| Brand role | Scene keys |
|---|---|
| primary | `primary` (rug, chairs, counter body, red accents) |
| complement | `accent` (counter top, gauge fill, ring and pin), `glow` (lightened) |
| tint | `coral` (sofa, pots) |
| shade | `maroon` |
| deep_foundation | `ink`, `wall2` (north wall), `screen`, `wall`/`sky` (lighter mixes), `metalDark` |
| temperature_neutral | `white` (desks, shelf), `floor`/`wood` (warmed mixes), `metal` |

Roles a brand does not define keep the scene defaults. If the palette has no `primary`, the scene keeps its default colours and the build says so.

## Fonts

Only Google Fonts load in a published page. `brand_theme.pick_fonts` uses the brand's heading and body faces when they are on Google Fonts and otherwise substitutes the closest match by the brand's own description (slab to Zilla Slab, serif to Fraunces, and so on) and reports it ("heading font Loubag -> Zilla Slab"). Always repeat that line in the hand-over so the owner knows. A font file in `00-client-files/fonts/` is not embedded yet.

## Logo

The real logo file is used twice, never redrawn or recoloured: a small PNG in the page header, and a larger PNG (max 640 px) as the texture of the sign on the office wall (`tex: 'logo'`, unlit). No logo file found: the header shows no image and the wall sign shows a blank plate; say so.

## Check

Open `desktop-day.png`: heading font, accent colour, logo, sign, and text on every card readable. Open `desktop-night.png` and `phone.png` for contrast on the dark sky and the stacked layout.
