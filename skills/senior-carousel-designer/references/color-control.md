# Colour Control — Carousel

Colour rule approved by the owner on 2026-11-28. It replaces the older Option A / B / C meanings, including the old zero-brand-colour option.
**All six brand colours work in every option**, within the brand's palette model (section below). The options differ only in how far the colour goes into the picture.

## The three options

| Option | The picture | Where the colour goes |
|---|---|---|
| **A Brand world** | A designed scene, lit and washed in brand colours | Into the scene and the design |
| **B Photo kept true** | A real photograph in its own natural colours | Into the design around the photo |
| **C Painted** | A drawing or illustration in the brand palette | Into the drawing and the design |

## Which option for this piece

1. The brand's default is `_brand_context.json` → `visual_defaults.color_control` (set by `/brand-visual`; never re-derive it).
2. The main picture of this piece overrides the default:

| Main picture | Option used |
|---|---|
| Real photo (place, person, product, food, property, document) | **B**, for every brand |
| Drawing or illustration | **C** |
| Designed scene (UI cards, flat graphics, mascot on a built backdrop) | The brand's default; a B brand uses **A** |

3. An option the owner names for this piece wins over the default, but a real photo is still never washed, tinted or painted.

State the option used and why in one line of the brief or metadata header (COLOR MODE).

## Colour jobs

| Colour | A Brand world | B Photo kept true | C Painted |
|---|---|---|---|
| **Primary** | Subject rim lighting, typography, overlays | Headline band, call-to-action shape | Main shapes of the drawing, headline |
| **Tint** | Highlight zones, secondary glow elements | Rings, chips and label shapes | Light areas of the drawing |
| **Shade** | Background neutral wash, deep shadow zones | Footer bar, shadows of primary shapes | Shadows in the drawing |
| **Complement** | Atmospheric accent, secondary lighting | Accent shape, labels, highlight word | Accent shapes, highlight word |
| **Temperature Neutral** | Environment mid-tones, negative space fills | Paper ground, text on dark fills | Paper and highlights |
| **Deep Foundation** | Canvas background base, environmental shadow depth | Rule lines, text on light fills | Outlines and darkest areas |

Write each colour's actual name into the prompt at its job. Under `six_seats`, `full_six`, or with no `palette_model` (older brand), all six must appear; a colour with no job in the piece is a failure. Under `core_and_shades` the three core colours must appear and the rest follow the palette model section below.
If the brand file still carries older jobs or a rule such as one accent only, this table wins; tell the user to run
`python <brand-visual>/scripts/colour_choice.py apply <client folder>`.

## Palette model and brand rules (owner, 2026-11-30)

`/brand-visual` writes these into `_brand_context.json`. Each one is used only when present; a brand without it (older brand) keeps the rules above unchanged.

- **`visual_defaults.palette_model`**: how this brand uses its colours. The owner or client chose it (or it is the logo-based suggestion).
  - `six_seats` (every palette picked since 2026-12-29): primary = main, complement = second colour (the main accent), shade = **third colour, a small accent**, tint = **soft surface** (cards, panels, backdrops), temperature neutral = light base, deep foundation = dark base. For the tint and shade rows the brand file's own `use_zone_a/b/c` win over the job table above. Never use the shade slot as a shadow here.
  - `full_six`: the six jobs above, all in use. The brand colour covers about 40% of the base colour's area, each of tint, shade and complement about 10%.
  - `core_and_shades`: the three core colours carry the piece: deep foundation, temperature neutral and primary. Tint and shade appear only as lighter and darker steps of the primary (a lit edge, a shadow, a pressed card). The complement slot holds a step of the base colour (card and panel surfaces), never a new hue: there is no fourth colour. Do not add any other hue to fill a job.
- **`palette.<slot>.family`** (2026-12-29): `highlight`, `soft`, `base`, `shadow`, `deep` of that same colour. This is what keeps a piece from looking flat and strict. When something is painted or lit in a brand colour, name its lit side with `highlight` or `soft` and its dark side and cast shadow with `shadow` or `deep` of the same colour, never plain grey or black. Large backgrounds may run from `soft` to `base` or `base` to `shadow`. They are light and shade of one colour, not extra colours: flat text, icons, tags and buttons use `base` only. A real photo (option B) keeps its own light: there the family is only for designed shapes around it.
- **`palette.<slot>.job`** (older brands, 2026-12-28): the one job an extra colour was added for (an offer tag, a price). When the piece has that thing, paint it in this colour; the colour must not take another slot's job. A tint or shade without a `job` is only a lighter or darker step of the brand colour.
- **`visual_defaults.color_shares`**: rough share of the frame for each colour. Keep within about 10 points of it; it refines `color_strength.bright_share`.
- **`palette.<slot>.model_role`**: one line per colour saying what it may do under the model. It wins over the job table when they differ.
- **`brand_ruleset.text_on`**: which text colours read on each background (a colour slot or `gradient:<name>`): `headline` list for large text, `body` list for small text. Pick text colours only from the list for what is really behind the text. An empty gradient list = place text over one end of the gradient only and use that end colour's list.
- **`brand_ruleset.type_scale`**: px sizes on the 1080 px canvas per text role (headline, subhead, body, label, caption, CTA, stat), with weight, line height, letter spacing, case and line limit. In a layout file set each zone's `max_size_pct` = the role's top px / canvas height (1440 for 3:4, 1920 for 9:16) and `max_lines` from the role; never set text under `minimum_px`. In a prompt, describe the size relation (headline about 3 times the body).
- **`brand_ruleset.devices`**: the brand's recurring graphic elements, each taken from the logo's own shapes (always a highlight bar). Use at most two per piece, as each entry's `use_when` and `never` say; they never cover a face, a product or the logo. Name the device in the prompt as a flat graphic.
- **`brand_ruleset.logo_on`** / **`logo_never`**: the logo file for the background in the chosen logo zone (dark, light, brand colour, gradient, photo with a plate when busy). Write that file in the render meta / manifest instead of guessing; never break a `logo_never` rule.

## Strength

`visual_defaults.color_strength` sets how loud the colour is (missing: bright share 25%, open and friendly, curves, gradients allowed).

- `bright_share`: how much of the frame primary, tint and complement cover together, roughly.
- `mood`: **open and friendly** = lighter grounds and visible colour; **dark and neutral** = mostly deep foundation and neutral, bright colour used sparingly.
- `shapes`: **curves** (arches, pills, rounded cards) or **straight** (bands, square edges).
- `fill`: **flat** colour only, or **gradients allowed** (the brand's named gradients).

## Focus colour (every option, 2026-12-03)

A bright colour is an arrow: the eye goes to the largest strong patch first. So, before writing the prompt or layout:

1. Name the **one thing the viewer must see first** (the headline word, the product, the number, the face) in one line of the brief: `FOCUS: ...`.
2. The **largest primary patch in the piece sits on that thing or directly behind it**. When the focus is a photo that must stay natural (B), it is the headline word or shape touching the photo.
3. Every other use of primary is clearly smaller: a call to action, one label, a thin line. Never an empty band, bar or footer that is bigger than the focus patch; a footer bar takes shade or deep foundation.
4. On a cool or dark ground the call to action is warm or light, so it stands out without being large.
5. **Squint test** on the finished image: blur it in your mind (or shrink it to a thumbnail). If the first thing left is not the FOCUS, move the colour and re-render or re-composite.

A piece whose ground is primary (a full brand-colour page) turns this round: the focus is then the largest light or dark patch.
This decides *where* the colour goes; the amounts stay as in `color_shares` and `color_strength`.

## Option rules

**A Brand world.** Apply the A jobs as light and surface colour over the reference structure. Keep lights and washes away from text areas.
Failures: a real photo washed or tinted; a colour with no job; text unreadable over a wash or light.

**B Photo kept true.** The photograph keeps its natural colours: write "natural true-to-life colour, no colour wash, no duotone, no tint,
no brand-coloured lighting" for it. Colour lives in the frame, bands, shapes, labels, footer and text. When the reference layout has no
frame, headline band or footer, **you may add them** (this is the one allowed exception to the layout lock). A generated photo can still
shift colour, so look at the render and reject one that is tinted; a client's own photo is composited unchanged.
Failures: any brand colour on the photo itself; a place, person or product changed; a colour with no job.

**C Painted.** The drawing uses the brand palette (deep and shade for darks, primary for main shapes, tint and neutral for lights,
complement for accents). Keep the reference's drawing style.
Failures: a photograph repainted; colours outside the palette dominating; a colour with no job.

## Readability (every option)

- When `brand_ruleset.text_on` exists, take text colours from it instead of judging contrast by eye; the lines below are the fallback.

- Large headline: contrast at least 3 to 1 against what is really behind it. Small text: at least 4.5 to 1.
- If the job colour cannot reach that on its ground, use temperature neutral or deep foundation for that text, whichever reads better.
- Known weak pairs: bright text on shade or tint grounds. Check before writing them.

## Building the palette (fewer than 3 logo colours): Color Harmony Expansion

Normally `/brand-visual` has already built the six slots; read them, never rebuild them. Only for a thin palette:

| Slot | How to derive |
|---|---|
| Primary | Brand colour as-is, full saturation |
| Tint | Lightened 50-65% |
| Shade | Darkened 60-75% |
| Complement | Hue rotated 150-180 degrees, 40-60% saturation (warm brand gets a cool complement and the reverse) |
| Temperature Neutral | Warm brand: cream, sand or ochre. Cool brand: slate, silver or ash |
| Deep Foundation | Near-black tinted toward the brand temperature |

## Carousel notes

- Use one option across all 5 slides unless a slide's main picture is a different kind; then that slide follows the picture table.
- Frames, bands and footers added in B repeat consistently on every slide. Keep the 120 px right-edge reserve.
- Name all 6 colours in the Carousel Brief PALETTE field.

## Visual DNA Deconstruction

Analyze the reference image for aesthetics (texture, lighting, grain, atmosphere), composition (grid, focal point, whitespace, layering,
depth) and existing text zones. Map the text zones (headline, sub-line, footer, CTA strip) as copy slots and every structural zone (hero,
props, background, bottom band, overlays). Capture atmosphere and lighting. Plan continuity across slides and the logo position before
the Protocol Gate. In B, treat the lighting analysis as a description of the photo, to be kept, not recoloured.

## Typography

Keep the reference's type category, weight, terminals, posture and hierarchy in every option (a pipeline brand uses its own fonts first).
Colour comes from the jobs table, then the readability rules.
