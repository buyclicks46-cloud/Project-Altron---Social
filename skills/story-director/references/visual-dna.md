# Visual DNA Deconstruction Protocol — Story Director

Loaded during ANALYSE when a reference image is provided. Defines how to deconstruct the reference into a structural blueprint for the 2-frame story ad.

**Why this exists:** Without structured deconstruction, models treat reference images as vague "inspiration." This protocol forces exact structural mapping — every text zone, rendering treatment, and animation transition is locked before any frame prompt is written.

---

## Three-Layer Analysis

Apply silently. No output to user.

**Layer 1 — Aesthetics:** Rendering treatment, lighting style, texture/grain, color treatment, atmosphere.

**Layer 2 — Composition:** Primary layout axis, focal point, whitespace distribution, layering order, depth cues, existing text zones.

**Layer 3 — Animation Potential:** Which elements are candidates for Frame 1 to Frame 2 transition vs. static anchors.

---

## Every option — Reference as Structure Blueprint

1. **Map all existing text zones** from reference and assign to frame roles:
   - Zone 1 (dominant zone, typically upper or center): **Hook text** — Frame 1
   - Zone 2 (secondary zone): **Body text** — Frame 1
   - Zone 3 (bottom or closing zone): **CTA / Closer text** — Frame 2
   - If reference has fewer than 3 text zones: generate minimum required zones at natural whitespace positions

2. **Lock every structural element:**
   - Focal subject position, form, and rendering treatment — unchanged across both frames
   - Background layer: atmosphere, depth, and texture replicated exactly
   - Typography letterform style, weight class, and size hierarchy — replicated; colour from the jobs table in `color-control.md`
   - Overlay elements (glow rings, shapes, badges, frames): retained if present

3. **Animation zone plan:**
   - Frame 1: primary scene fully composed. All Hook + Body text zones active.
   - Frame 2: one composition state change from Frame 1 — typography reveal, background color shift, or element entrance. CTA zone activates.
   - Identify the transition type: fade, slide, scale-in, color wash, element swap — consistent with reference's aesthetic energy

4. **Rendering treatment lock:**
   - Match the rendering lock rule from Style Lock reference
   - Never substitute photorealistic render when the reference is halftone, illustration, pixel-art, or film grain
   - Apply locked treatment to BOTH frame image prompts

---

## Safe Zone Enforcement — Mandatory for All Modes

Before writing any frame prompts, map all text zones against the Stories canvas safe zones (see SKILL.md Platform Canvas Spec). If a reference places key text in dead zones, reposition to nearest safe zone.

| Zone | Pixel Range | Rule |
|---|---|---|
| Dead Zone — Top | 0-250px | No text, logo, CTA, or key visual |
| Good Zone — Top | 251-500px | Secondary / decorative only |
| Safe Green Zone | 501-1420px | All Hook, Body, CTA, subject focus, brand elements |
| Good Zone — Bottom | 1421-1670px | Secondary / decorative only |
| Dead Zone — Bottom | 1671-1920px | No text, logo, CTA, or key visual |
