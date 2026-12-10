# Visual Protocols (every option)

These three protocols ensure the poster replicates the structural richness of the reference image, not just its general vibe. A reference with a monitor, sticky notes, and glow effects should produce a poster with the same monitor, sticky notes, and glow effects — at the same fidelity.

Run P1 → P2 → P3 in sequence. Apply color mode only AFTER all three protocols complete.

---

## Protocol 1 — Nested Subject Canvas

Scan reference for any hero subject carrying an internal design surface (monitor, phone, billboard, signage, packaging, whiteboard, frame, etc.).

**If detected — render as a canvas-within-canvas:**
- Internal brand logo at position inherited from reference
- Multi-weight, multi-color type system matching reference internal layout
- Supporting badges, icons, tool marks as they appear
- Internal glow/gradient/depth giving dimensional separation from physical frame
- Physical frame rendered with full material detail (bezel, chassis, edge — aged plastic, brushed metal, matte surface)
- Screen content is NEVER a flat color fill — must read as a layered design system

**Colour after composition is locked:** apply the option's jobs from `color-control.md`. In B, a real photo inside this element keeps its natural colour.

---

## Protocol 2 — Prop Element Fidelity

Scan reference for supporting props (sticky notes, paper clips, torn edges, handwritten tags, stacked objects, scattered items, fabric, tools, etc.).

**If detected — replicate each prop with full fidelity:**

| Rule | Requirement |
|---|---|
| Color variety | Exact number of color variants per category. Never reduce. Never add. |
| Tilt & placement | Unique tilt angle and position per prop. No duplicates. |
| Shadow depth | Distinct drop shadow per prop, consistent with reference lighting. Flat = failure. |
| Surface texture | Material specificity — paper grain, adhesive edge, ink bleed, dog-ears. Not smooth vectors. |
| Prop typography | Casual, handwritten, or script font only on props. Never sans-serif. |
| Spatial density | Total count matches reference. Never reduce. |

**Colour after composition is locked:** apply the option's jobs from `color-control.md`. In B, a real photo inside this element keeps its natural colour.

---

## Protocol 3 — Structural Zone Completeness

Map every distinct structural zone in the reference before writing the prompt:

| Zone Type | Examples | Rule |
|---|---|---|
| Hero zone | Monitor, product, person, object | Must be present. Cannot be repositioned. |
| Prop zone | Sticky notes, objects, decoratives | Count, position, variety must match. |
| Background layer | Bokeh, environment, atmosphere, grain | Replicated with matching depth and quality. |
| Bottom anchor band | CTA strip, contact bar, price band | Must be present if visible. Cannot be omitted. |
| Overlay elements | Glow rings, neon outlines, frames, beams | Must be present if visible. Omission = failure. |

Every zone must appear in the prompt with explicit placement, dimensions, and color instructions.

**Bottom anchor band:** If reference has a solid footer band — describe band height, background color, type content, weight, icon/logo placement, and alignment.

**Option B only:** a frame, headline band and footer may be added when the reference has none.

**Colour after composition is locked:** apply the option's jobs from `color-control.md`. In B, a real photo inside this element keeps its natural colour.

---

## Visual Core Defaults

| Element | A Brand world | B Photo kept true | C Painted |
|---|---|---|---|
| Subject | Reference form and rendering kept; brand light on it | Natural colour, never tinted | Reference drawing style, brand palette |
| Lighting | Replicate; brand rim and second light | Replicate as photographed; no brand light on the photo | Drawn light in palette shades |
| Lens / Rendering | Match the reference rendering exactly; never substitute photorealistic | Same | Same |
| Colour temperature | Brand grounds with bright accents by strength | The photo's own | Palette |
| Atmosphere | Grain, texture, bokeh, grading replicated; never a clean-studio substitute | Same, without brand grading on the photo | Same |

## Design Layer Defaults

| Element | A Brand world | B Photo kept true | C Painted |
|---|---|---|---|
| Canvas | Platform dimensions and safe zones | Same | Same |
| Composition | Replicated from the reference | Replicated; frame, headline band and footer may be added | Replicated |
| Texture | Replicated exactly | Same | Same |
| Typography | Reference style, weight and size; colour from the jobs table | Same | Same |
| Resolution | Ultra-high, print-ready, zero artifacts | Same | Same |
