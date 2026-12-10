# Brand rules for creatives: logo on backgrounds, brand devices, type scale

Added 2026-11-30 from a study of three professional brand guides (structure and rules only; no other brand's names, colours, fonts or text). Used by Steps 2C, 2E and 5B. Everything here lands in `_brand_context.json → brand_ruleset` so the creative skills read one place. Margins and Instagram safe zones are NOT set here: they live in `0 Pillars/conductor/references/formats.json`.

## 1. Logo on each background (Step 2C) → `brand_ruleset.logo_on`, `brand_ruleset.logo_never`

Pick the real logo file for each background. Only files that exist; a missing version is written `"missing: ask the owner for it"`, never drawn.

```json
"logo_on": {
  "dark":     {"file": "00-client-files/...", "rule": "full colour version"},
  "light":    {"file": "00-client-files/...", "rule": "full colour version for light grounds"},
  "brand_colour": {"file": "...", "rule": "one-colour light or dark version, whichever passes text_on for that colour"},
  "gradient": {"file": "...", "rule": "one-colour light version only, over the gradient's darker end; the logo's small accent detail must stay readable"},
  "photo":    {"file": "...", "rule": "over a calm, low-detail area; if the area is busy put a plate behind it: deep_foundation at 60-70% opacity, rounded like the brand's cards, logo clear space inside the plate"}
},
"logo_never": ["stretch or squash", "rotate", "recolour outside the brand's own versions", "add shadow, glow, outline or other effects",
               "rearrange or resize its parts", "retype the name in another font", "box or frame it (the photo plate above is the one exception)",
               "place it on low contrast or a busy area without the plate", "crop it", "go below the minimum size"]
```
Clear space: measure it with a part of the logo (the height of a letter, the width of the mark) and name that part. Minimum size: in px for a 1080 px canvas and in mm for print.

## 2. Brand devices (Step 2E) → `brand_ruleset.devices`

2 to 4 recurring graphic elements a viewer learns to recognise as the brand, each **taken from the logo's own shapes** (a stroke, a corner cut, a curve, a dot, a frame, the line weight), never from a named style, a category default or another brand. They are flat 2D shapes; a mascot is never a device (mascots appear only as the owner's pose cut-outs).

Always include the **highlight bar**: a solid bar behind one key word or line (colour from `text_on`: the bar is the background, the word the text), cut with the logo's corner shape, slightly offset from the text line. Then 1 to 3 from the logo, for example: a bullet or kicker mark cut from the logo mark; a repeat pattern of the mark at 20% opacity or less for backgrounds; a frame or divider line in the logo's stroke weight; type layered at two sizes in the brand fonts.

```json
"devices": [
  {"name": "highlight bar", "from_logo": "the logo's corner shape", "what": "...", "use_when": "one key word or line per piece",
   "never": "more than one per piece; behind body text"},
  {"name": "...", "from_logo": "which logo part it comes from", "what": "...", "use_when": "...", "never": "..."}
]
```
Rule for every device: at most two devices in one piece, and devices never cover a face, a product or the logo.

## 3. Type scale (Step 5B) → `brand_ruleset.type_scale`

Default sizes in px on the 1080 px wide canvas (measured against the reel engine and readable on a phone). Write the table into `brand_ruleset.type_scale`, then adjust only for the chosen fonts: a condensed heading may go one step bigger; a wide or rounded heading one step smaller; scripts and display faces only for the headline role. Never go under the minimum.

| Role | Poster / carousel 3:4 (1080×1440) | Reel / story 9:16 (1080×1920) | Weight | Line height | Letter spacing | Case | Max |
|---|---|---|---|---|---|---|---|
| headline | 96–120 | 96–110 | heading 700 | 1.05 | 0 | as written; all caps only if the heading font reads well in caps, then +2% | 3 lines, 8 words |
| subhead | 52–60 | 56–64 | heading 500–600 | 1.15 | 0 | sentence | 2 lines |
| body | 36–40 | 44–50 | body 400 | 1.3 | 0 | sentence | 3 lines (carousel 5) |
| label / kicker | 26–30 | 30–34 | body 600 | 1.2 | +4% | caps | 1 line, 4 words |
| caption (reel words on screen) | — | 64–70 | caption font + weight | 1.1 | 0 | as spoken | 2 lines |
| CTA | 34–40 | 40–46 | heading 700 | 1.0 | +1% | as written | 4 words |
| stat number | 140–200 | 160–300 | heading 700 | 1.0 | -2% | — | 1 number |
| minimum any text | 26 | 30 | | | | | |

```json
"type_scale": {"canvas_width_px": 1080, "roles": {"headline": {"poster_carousel": [96, 120], "reel_story": [96, 110], "font": "heading", "weight": 700,
  "line_height": 1.05, "tracking_pct": 0, "case": "as written", "max_lines": 3, "max_words": 8}, "...": {}}, "minimum_px": {"poster_carousel": 26, "reel_story": 30}}
```
Prices and symbols: if the heading font lacks a needed sign (₹, %, +), name the font that carries it (as the job fonts already do).
