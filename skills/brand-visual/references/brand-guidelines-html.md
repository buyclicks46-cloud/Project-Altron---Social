# 6B — Visual Brand Book HTML spec

Moved verbatim from SKILL.md. Used by Step 6B.

Single-file self-contained HTML. Dark brand-native theme. All `<img>` relative paths. `onerror` fallbacks on every image. Google Fonts import. CSS variables for all 6 palette colors.

**12 sections — implement all:**

**HEADER** — Logo image + Brand name + "BRAND GUIDELINES" + tagline + category pill badges. Bottom border in primary color.

**TABLE OF CONTENTS** — numbered 01–12, brand tagline as pull quote, dark background.

**01 — COMPETITOR LANDSCAPE** *(only if the channel audit's Competitor Landscape was read)*
Per competitor: name, brand tags as pills, About (2 sentences), visual position (how they look), brand promise, styled dark placeholder panel. Omit entirely if the channel audit has no Competitor Landscape.

**02 — BRAND STRATEGY**
- Who We Are · Brand Mission · Brand Promise — each on dark card with primary color left border
- **Brand Personality Sliders** — 4 CSS slider bars (disabled input or pure CSS div):
  - Calm ←●→ High-Energy (scored from personality_axes.energy)
  - Accessible ←●→ Premium (scored from personality_axes.register)
  - Casual ←●→ Formal (scored from personality_axes.tone)
  - Trendy ←●→ Timeless (scored from personality_axes.time)
  - Dot positioned at derived score. Primary color active track.
- Target Audience — ICP summary card

**03 — ART DIRECTION**
- **Brand Semantic Map** — SVG radial diagram. Center: brand name. 5 pillars radiating out (ICP Territory, Differentiator, Channel, Counter-Voice, Aesthetic), each with 3–4 keyword nodes. Primary color lines, white text.
- **Best Practices** — 3 columns: Verbal Identity / Visual DOs / Visual DON'Ts
- **Mood Board** — Row 1 labelled "Full Composition References" — all `auto_ref_*.jpg` images from `01-brand/style-references/` root with hover-reveal source query (from `auto_refs_index.json`). Row 2 labelled "User References" — any user-uploaded images (non-`auto_ref_*`), **only when the user uploaded at least one**; with no uploads leave Row 2 out entirely: no heading, no placeholder, no "none" note (owner, 2026-11-30). Show actual `<img>` tags with relative paths.

**04 — LOGO SYSTEM**
- One-sentence logo description
- 5 individual logo variation CARDS (not a compact row) — each card: large dark panel with rendered logo, variation name, Placements (where to use), When NOT to use
- Logo Mark & Favicon — dedicated panel with usage rule
- Clear Space Diagram — CSS with X corner markers, formula note naming the logo part used as the measure
- Minimum Sizes — 3:4 poster reference · px on a 1080 canvas · mm for print
- **Logo on Backgrounds** — 5 panels (dark, light, brand colour, gradient, busy photo with the plate), each showing the real file from `brand_ruleset.logo_on`
- **Misuse** — a grid of the `logo_never` rules, each a small panel with a red ✕ and one line (built in CSS from the real logo image: stretched, rotated, shadowed and so on)

**05 — COLOR PALETTE**
- **Colors in Context** — for Primary, Complement, Foundation: show 1 scraped ref image from `lighting/` or `hero/` bucket as color-mood panel. Caption: "{Color Name} — {emotional register}". Fallback: full-bleed colored div.
- **Palette Grid** — 6 swatches: large colored block, slot name, descriptive name, hex, RGB, use zones A, B and C, emotional register
- **Gradient Recipes** — 3 full-width CSS gradient preview bars with name, CSS value, use cases
- **Colour harmony: 3 options** — from `style-references/_palette_options.json`: one row per option with its six swatches (name + hex), the mood + scheme in one plain line (the `reason`), and a small dark and light sample card; the option in use marked "in use". Below: "To switch, tell us which one" and `python scripts/harmony.py apply {workspace} --option N`, then `python scripts/colour_choice.py apply {workspace}`.
- **Palette Model: choose one** — two columns side by side, `core_and_shades` and `full_six`, the brand's current model marked "chosen" or "suggested". Each column: one 3:4 poster frame and one 9:16 reel frame in CSS with the same headline, highlight bar, card and CTA, painted with that model's `color_shares` (base, light, brand colour; under `full_six` the three highlights also appear); a stacked bar showing the shares; one line on when it suits. Below: "To switch, tell us which one" and the exact command `python scripts/colour_choice.py apply {workspace} --model ...`.
- **Text on Colour** — a grid from `brand_ruleset.text_on`: each background swatch (six colours and three gradients) with "Aa" samples of the text colours allowed for headline and body; an empty gradient row says "text only over one end"
- **Pantone Callout** — print production note

**06 — TYPOGRAPHY**
- Type specimens: H1, H2, H3, Body — live rendered via Google Fonts, font name + weight alongside
- Full character set on dark gradient background panel
- **Typography in Context** — 3 HTML/CSS content cards: portrait dark card (H1+body+CTA), landscape card (H2+tags+body), product card (H1+accent word+price)
- Typography Hierarchy diagram — H1→H2→H3→Body stepping down with accent color shown
- **Type Scale** — table from `brand_ruleset.type_scale` (role, px for 3:4 and 9:16, weight, line height, letter spacing, case, max lines) with each role rendered live at its size scaled to the page
- Headline Colour Rule — 2 live examples: a designed scene with the headline in the primary colour; a photo layout with neutral or deep text on a brand band and one highlight word

**07 — BRAND ELEMENTS**
- Iconography — 8–10 brand-relevant inline SVG icons, line style, 2px stroke, 3px radius, primary color, label + use context
- **Brand Pattern** — SVG `<pattern>` derived from logo mark, 2 colorways (dark bg + light bg), usage note: "≤20% opacity for backgrounds"
- **Brand Devices** — one card per `brand_ruleset.devices` entry: a CSS/SVG drawing of the device, the logo part it comes from, use when, never

**08 — IMAGERY — PERMITTED STYLES**
Four sub-sections:
- Abstract Backgrounds — grid from `background/` + `texture/` layers, usage rule, avoid list
- Talent Photography — grid from `hero/` + `lighting/` layers, ICP description, lighting rule, avoid list
- Product UI Renders — grid from `ui-elements/` + `atmosphere/` layers, style spec
- Environmental — grid from `world-architecture/` + `ground/` layers, world description, avoid list
Up to 6 `<img>` tags per category. Placeholder boxes if empty.

**09 — PRODUCT UI COMPONENTS**
3 brand UI widget HTML/CSS mock-ups (Primary, Secondary, Tertiary). Actual brand colors. Widget name, role, component spec, atmosphere injection note. CTA button rendered.

**10 — BRAND APPLICATIONS**
All CSS/HTML, no external images required:
- Social Media Post Frame — 9:16 mobile frame (CSS) showing branded 9:16 layout: dark bg, logo top-left, headline with accent word, floating product card, CTA pill
- Business Card — front + back, dark bg, logo, contact placeholder
- Product Packaging / Label — (E-commerce/D2C) or Letterhead (B2B/Service)
- Social Media Profile Card — avatar circle, name, handle, bio, follower placeholders

**11 — SAMPLE CREATIVE OUTPUTS**
Glob `posters/` + root for `*.jpg`, `*.png`, `*.webp` excluding logo.
Each as labeled `<img>` card with filename, format, canvas size (3:4 or 9:16).
Placeholder if none: "Poster samples appear here after /poster runs"

**12 — BRAND RULESET — QUICK REFERENCE**
2-column DO ✓ / DON'T ✕. Green header / Red header. 8–10 specific rules per column. No generic rules — every rule names a specific element (hex, font weight, canvas format, etc.).

**FOOTER** — Brand name in brand colors (left) · "Brand Guidelines · Eligoo · {year}" (center) · "Internal use only" (right). Top border in primary color.

**Also write `01-brand/{brand_slug}-brand-guidelines.md`** — lightweight text companion for agent consumption.
