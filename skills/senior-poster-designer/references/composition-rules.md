# Composition rules (poster and every carousel slide)

*(Owner, 2026-12-09: "implement in the poster and carousel workflow". Source: GraphiqVibe, "5 Composition Rules Every Designer Should Know", https://www.youtube.com/watch?v=AdXf8sigq2A; transcript in `docs/composition-rules-source-transcript-2026-12-09.txt`. The same file sits in senior-poster-designer and senior-carousel-designer: keep the two identical.)*

The video's point: an AI-made design and a designer's design differ mostly in composition. Plan these eight before writing the prompt, write them into the Brief as one **COMPOSITION** block, and make the prompt and the text zones follow them.

Order of authority: the real logo file, the copy, `RULE` lines from taste.py, the brand's rendering lock and the platform safe zones win over these rules. These rules win over this skill's own layout habits.

## 1. Three bands: 20 / 50 / 30

Split the canvas top to bottom before placing anything:

| Band | Share of height | Holds |
|---|---|---|
| Top | 20% | branding and small information (the logo, a short label or kicker) |
| Middle | 50% | the main picture and the headline |
| Bottom | 30% | the product or proof, and the supporting text and the ask |

- Write the band edges as y_pct in the Brief (top 0-0.20, middle 0.20-0.70, bottom 0.70-1.00 on a plain canvas) and put every text zone and the logo zone in the band whose job it is.
- The brand's own locked layout, or a taste line about layout, may move the edges (e.g. a headline band of 0.10-0.38). Then keep each band's **job** and say in the Brief which edges moved and why.
- Instagram safe zones still apply inside every band.
- Carousel: the same three bands on every slide, so swiping does not jump; the right-edge reserve stays empty.

## 2. One focal point

Before the layout, name the **one thing** the viewer must see first (in an offer post the price; in a social post the product or the person's face; in a tip post often the hook's key word or the main picture). Write it in the Brief as `focal point: ...`.

- Everything else is quieter: smaller, softer, blurred or lower contrast, and leads the eye to it.
- If the main picture already has a strong focal point (a face, a product in focus), add no second one.
- Carousel: one focal point per slide, named per slide.

## 3. Balance on a centre cross

Draw a vertical and a horizontal line through the centre and weigh the four quarters:

- A big picture on one side is answered by text on the opposite side (picture bottom-right, text top-left), or a centred picture has the text centred right above it, with small information filling the sides.
- Pairs of small elements (stickers, labels, icons) go one each side of the vertical line.
- Centre-aligned blocks sit on the vertical line exactly; use equal margins.
- Write in the Brief which quarter holds what, and check that no quarter is crowded while its opposite is empty.

## 4. Depth: foreground, middle ground, background

Give the design three planes so it does not look flat:

| Plane | Example | 9-zone mapping |
|---|---|---|
| Foreground | a hand, a frame, an object or text that overlaps the subject | hero props, UI elements, atmosphere |
| Middle ground | the person or main subject | hero |
| Background | a softly blurred place behind | world-architecture, background |

- Say all three in the prompt. An overlap is the strongest depth cue: with model-drawn text (the default since 2026-12-09) the headline may sit partly behind the hero's shoulder or arm, never hiding a whole letter; with composite text plan an overlap only when the render step can cut the subject out after the render.
- Light makes the planes read (the look recipe, 2026-12-09): a rim light separates the hero from the background, a light shaft or haze sits between middle and back, the ground catches the light under the hero.
- Carousel: the same three planes on every slide.

## 5. Colour echo

Every colour used for text appears again in at least one small element (a strip, a sticker, an icon, a bar), and the logo's colour is repeated in a small element, so all parts look like one family.

- Use colours already chosen by the Color Control step and the brand's A/B/C colour rule; this rule adds none.
- No element in a colour or size that belongs to nothing else on the canvas.
- Write in the Brief: `echo: {text colour} -> {element}; logo colour -> {element}`.

## 6. Same family across posts (the profile grid)

*(Added 2026-12-09 from GraphiqVibe, "Design Better Social Media Posts (Full Process)", https://www.youtube.com/watch?v=LEEiSUlfgIo.)* Posts sit side by side on the profile, so they are designed as a set.

- Before the layout, open the brand's last 3 finished posters and carousel covers in `03-creatives/` (when there are any).
- Headline size and weight match theirs, so titles read as one series.
- Reuse the brand's devices (`brand_ruleset` devices, textures), but each time in a new place or variation, never the same layout three times in a row.
- Image treatment stays the same across posts (e.g. a photo kept true on every post, or one rule for people vs products).
- Balance colour across neighbours: if the last post was mostly dark, a light or brand-colour ground may answer it, within the colour step's choices.
- Write in the Brief: `series: matched {headline size} to {post ids}; device {name} used as {variation}`.

## 7. Few elements, each with a job

From the same video: a clean post with a few elements used in different variations beats a decorated one. Count the elements outside the main picture (labels, stickers, shapes, lines); each must have a job (lead the eye, echo a colour, hold a word). Drop any that are only decoration.

## 8. Colour hierarchy (a check, not a new palette)

*(Added 2026-12-09 from GraphiqVibe, "Color Theory for Designers", https://www.youtube.com/watch?v=x3CAA1Ykh-c.)* The colour step (`references/color-control.md`, palette model, focus colour, readability) chooses the colours and wins. This only checks that the result has a clear order the eye can feel, roughly 60 / 30 / 10:

- one colour clearly dominates (usually the ground),
- one is second (main shapes and text),
- one small highlight carries the focal point or the ask.

Close is fine; the order matters, not the exact shares. If two colours fight for first place, or the highlight is spread everywhere, fix the layout, never by adding a colour.

## Brief block

```
**COMPOSITION:** bands top {y-y} {jobs} · middle {y-y} {jobs} · bottom {y-y} {jobs} (moved: {why or none})
  focal point: {one thing} · balance: {what is in which quarter} · depth: fg {..} / mid {..} / bg {..}
  echo: {text colour} -> {element}; logo colour -> {element}
  series: {matched to which posts} · elements: {count, each with its job} · colour order: {1st} > {2nd} > {highlight}
```
