# Protocols P1-P3 and Rendering Defaults

These protocols apply to every option.

**Sequencing rule:** Run P1, P2, P3 in sequence. Lock composition first. Apply the colour jobs ONLY after all three protocols complete. Applying color before protocols are done is a rebuild condition.

---

## Protocol 1 — Nested Subject Canvas

Scan the reference for any hero subject carrying a face, screen, surface, or panel with its own internal design layer (monitor, phone, billboard, signage, packaging, whiteboard, frame).

**If detected — render that surface as a canvas-within-canvas on every slide:**
- Internal brand logo at position inherited from reference
- Multi-weight, multi-color type system matching reference internal layout
- Supporting badges, icons, tool marks as they appear in reference
- Internal glow, gradient, or depth layer giving the surface dimensional separation from the physical frame
- Physical object frame rendered with full material detail: aged plastic, brushed metal, matte surface
- Screen or surface content is NEVER a flat color fill — must read as a layered design system viewed through a physical object

**Colour after composition is locked:** apply the option's jobs from `color-control.md`. In B, a real photo inside this element keeps its natural colour.

---

## Protocol 2 — Prop Element Fidelity

Scan the reference for all supporting prop elements (sticky notes, paper clips, torn edges, handwritten tags, stacked objects, scattered items, fabric, tools).

**If detected — replicate each prop with full fidelity across all slides:**

| Rule | Requirement |
|------|-------------|
| Color variety | Each prop category in exact number of color variants present in reference. Never reduce to single color. Never add colors not in reference. |
| Tilt and placement | Each prop has its own unique tilt angle and spatial position matching reference. No two props share the same angle. |
| Shadow depth | Each prop casts a distinct drop shadow with depth, softness, and direction consistent with reference lighting. Flat props = critical failure. |
| Surface texture | Props carry material specificity — paper grain, adhesive edge, ink bleed, dog-eared corners. Not smooth vector fills. |
| Prop typography | Any text on props uses casual, handwritten, or script font only. Never sans-serif or geometric. |
| Spatial density | Total prop count must match reference on every slide. Never reduce count. |

**Colour after composition is locked:** apply the option's jobs from `color-control.md`. In B, a real photo inside this element keeps its natural colour.

---

## Protocol 3 — Structural Zone Completeness

Before writing any prompts, map every distinct structural zone in the reference:

| Zone Type | Examples | Rule |
|-----------|---------|------|
| Hero zone | Monitor, product, person, object | Must be present. Cannot be repositioned. |
| Prop zone | Sticky notes, objects, decorative elements | Must match reference count, position, variety. |
| Background layer | Bokeh, environment, atmosphere, film grain | Replicated with matching depth and quality. |
| Bottom anchor band | CTA strip, contact bar, price band, footer | Must be present if visible. Cannot be omitted. |
| Overlay elements | Glow rings, neon outlines, frames, light beams | Must be present if visible. Omission = critical failure. |

Every zone identified must appear in every slide's generation prompt with explicit placement, dimension, and color instructions.

**Bottom anchor band rule:** If reference contains a solid footer band with CTA, contact info, logo, or pricing — describe in generation prompt with: band height, background color, type content, type weight, icon/logo placement, and alignment.

**Option B only:** a frame, headline band and footer may be added when the reference has none.

**Colour after composition is locked:** apply the option's jobs from `color-control.md`. In B, a real photo inside this element keeps its natural colour.

---

## Visual Core Defaults

These defaults ensure subject, lighting, lens, color temperature, and atmosphere stay faithful to the reference across all modes.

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
| Canvas | 1080x1440px, 3:4, safe zones per Ad Intent, right-edge reserve 120px | Same | Same |
| Composition | Replicated from the reference | Replicated; frame, headline band and footer may be added | Replicated |
| Texture | Replicated exactly | Same | Same |
| Typography | Reference style, weight and size; colour from the jobs table | Same | Same |
| Resolution | Ultra-high, print-ready, zero artifacts | Same | Same |
