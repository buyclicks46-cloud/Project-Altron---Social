# Style Lock Reference

The Style Lock is the single rendering authority for all 5 slides. It governs how every slide looks regardless of Color Mode. Color Mode controls palette distribution only — it cannot override the rendering type, line quality, lighting, or texture established here.

## 7-Dimension Framework

Analyze the reference image across all 7 dimensions. Build a Style Description Block. Embed it in every slide generation prompt.

| Dimension | What to Extract | Example Values |
|---|---|---|
| **1. Rendering type** | Core visual medium / style family | anime, 2D illustration, Y2K graphic, retro mascot, cinematic 3D, photography, halftone print, pixel art, mixed media |
| **2. Line quality** | How edges and outlines behave | hard ink outlines, soft painterly, geometric, no outlines, variable stroke weight, hand-drawn loose |
| **3. Lighting model** | How light is applied | flat (no shading), cel-shaded, dramatic chiaroscuro, soft diffuse, rim-lit, single atmospheric color cast |
| **4. Texture layer** | Surface quality | clean digital (no texture), ISO grain, paper texture, film grain, halftone dots, none |
| **5. Composition language** | How elements are arranged | character-centered, typographic hero, environmental depth, flat layout, mascot + bold type, product-focused |
| **6. Color world** | Palette system of the reference | dominant tone, shadow color, highlight color, atmospheric cast, saturation level, warm / cool / neutral |
| **7. Mood** | Emotional register | dramatic, playful, minimal, aggressive, nostalgic, energetic, serene, rebellious |

## Style Family Profiles

These are quick-reference archetypes — the reference image may blend families. Always analyze from the actual image, not from this table alone.

| Style Family | Rendering Type | Line Quality | Lighting | Texture | Mood |
|---|---|---|---|---|---|
| **Anime** | 2D anime illustration | Hard ink, variable stroke | Cel-shaded, dramatic rim, atmospheric cast | Clean digital | Dramatic / kinetic |
| **Y2K Graphic** | Flat graphic design | Type-dominant, no outlines | Flat / no depth shading | Clean digital | Playful / irreverent |
| **Retro Mascot** | 2D illustration | Hard ink outlines | Flat / minimal shading | Paper grain | Nostalgic / energetic |
| **Cinematic 2D** | Painterly illustration | Soft painterly | Dramatic chiaroscuro, deep shadows | Subtle film grain | Dramatic / atmospheric |
| **Film Photography** | Analogue photography | No outlines | Soft diffuse / golden hour | ISO grain, light leaks | Nostalgic / warm |
| **Editorial Clean** | Photography | No outlines | Soft studio diffuse | Minimal / none | Minimal / refined |
| **Pixel Art / 8-bit** | Pixel graphic | Hard pixel edges | Flat | None (hard pixels) | Playful / retro |
| **Halftone / Risograph** | Print graphic | Bold outlines | Flat | Halftone dot grain | Bold / retro |
| **Cinematic 3D** | 3D render | No outlines | Studio / dramatic motivated key | None / clean | Epic / premium |
| **Collage / Mixed Media** | Mixed-media | Torn edges, raw | Varies per layer | Paper, scan, noise | Expressive / raw |

## Rendering Treatment Lock Rules

Every rendering treatment carries textures and behaviors that define its identity. Substituting a clean digital render for a halftone print destroys the reference DNA. These locks exist because image generators default toward clean photorealism unless explicitly constrained.

| Rendering Treatment | What Must Be Preserved |
|---|---|
| Halftone / Risograph / Screen-print | Dot grain, color separation, print texture. Never clean-render. |
| Flat / Cel-shaded Illustration | Hard outlines, flat fills. No gradient or photorealistic depth. |
| Anime / Cel-shaded | Hard ink outlines, cel-shading, high saturation. No 3D render substitute. |
| Film / Analogue Photography | ISO grain, light leaks, analogue grade. Never clean up grain. |
| 3D Render / Digital | Smooth surfaces, studio lighting. Photorealistic defaults apply. |
| Pixel / 8-bit | Hard pixel edges. Never smooth or upscale the aesthetic. |
| Mixed-media / Collage | Layered textures, torn edges, scale inconsistency. |
| Painterly / Expressive | Brushstroke texture. Never flatten into clean vector. |
| Sketch / Hand-drawn | Linework and imperfect edges. Never digitally clean up. |

## Logo Handling

Use the pre-extracted Logo Spec from the brand profile. Derive LOGO PLACEMENT from the reference image composition: identify the whitespace zone with no overlap with hero subject, text zones, or overlay elements. Document as a canvas-relative position (e.g., "bottom-left, 8% from left edge, 5% from bottom, ~180x60px") for the Carousel Brief and slide descriptions.
