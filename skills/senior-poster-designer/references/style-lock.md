# Style Lock — 7-Dimension Framework

The Style Lock is the rendering authority for the entire poster. It captures the visual DNA of the reference image and embeds it into the prompt. Color Mode (A/B/C) controls brand palette distribution — it can never override the rendering type, line quality, lighting model, or texture layer established here.

---

## The 7 Dimensions

| # | Dimension | What to Extract | Example Values |
|---|---|---|---|
| 1 | Rendering type | Core visual medium | anime, 2D illustration, Y2K graphic, retro mascot, cinematic 3D, photography, halftone print, pixel art, mixed media |
| 2 | Line quality | Edge and outline behavior | hard ink outlines, soft painterly, geometric, no outlines, variable stroke weight, hand-drawn loose |
| 3 | Lighting model | How light is applied | flat, cel-shaded, dramatic chiaroscuro, soft diffuse, rim-lit, atmospheric color cast |
| 4 | Texture layer | Surface quality | clean digital, ISO grain, paper texture, film grain, halftone dots, none |
| 5 | Composition language | Element arrangement | character-centered, typographic hero, environmental depth, flat layout, mascot + bold type, product-focused |
| 6 | Color world | Palette system | dominant tone, shadow color, highlight color, atmospheric cast, saturation level, warm/cool/neutral |
| 7 | Mood | Emotional register | dramatic, playful, minimal, aggressive, nostalgic, energetic, serene, rebellious |

---

## Style Family Quick Profiles

| Family | Rendering | Lines | Lighting | Texture | Mood |
|---|---|---|---|---|---|
| Anime | 2D anime | Hard ink, variable | Cel-shaded, dramatic rim | Clean digital | Dramatic/kinetic |
| Y2K Graphic | Flat graphic design | Type-dominant, no outlines | Flat | Clean digital | Playful/irreverent |
| Retro Mascot | 2D illustration | Hard ink outlines | Flat/minimal | Paper grain | Nostalgic/energetic |
| Cinematic 2D | Painterly | Soft painterly | Dramatic chiaroscuro | Subtle film grain | Dramatic/atmospheric |
| Film Photography | Analogue photo | No outlines | Soft diffuse/golden hour | ISO grain, light leaks | Nostalgic/warm |
| Editorial Clean | Photography | No outlines | Soft studio | Minimal/none | Minimal/refined |
| Pixel Art | Pixel graphic | Hard pixel edges | Flat | None (hard pixels) | Playful/retro |
| Halftone | Print graphic | Bold outlines | Flat | Halftone dot grain | Bold/retro |
| Cinematic 3D | 3D render | No outlines | Studio/dramatic key | None/clean | Epic/premium |
| Mixed Media | Mixed-media | Torn edges, raw | Varies per layer | Paper, scan, noise | Expressive/raw |

---

## Rendering Treatment Lock Rules

Once identified, the rendering treatment is locked. These substitutions are all critical failures:

| Treatment | Lock Rule |
|---|---|
| Halftone / Risograph | Dot grain, color separation, print texture replicated. Never clean-render. |
| Flat / Cel-shaded | Hard outlines, flat fills locked. No gradient or photorealistic depth. |
| Anime / Cel-shaded | Hard ink, cel-shading, high saturation. No 3D render substitute. |
| Film / Analogue | ISO grain, light leaks, analogue grade. Never clean up grain. |
| 3D Render | Smooth surfaces, studio lighting. Photorealistic defaults apply. |
| Pixel / 8-bit | Hard pixel edges. Never smooth or upscale. |
| Mixed-media | Layered textures, torn edges, scale inconsistency. |
| Painterly | Brushstroke texture. Never flatten into clean vector. |
| Sketch / Hand-drawn | Linework and imperfect edges. Never digitally clean up. |
