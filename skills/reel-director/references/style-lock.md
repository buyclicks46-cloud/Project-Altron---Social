# Style Lock Reference — Reel Director

**Why Style Lock exists:** Without it, each scene drifts toward the model's default aesthetic. Style Lock extracts the visual DNA from a reference image once, then enforces it identically across all 10 frames (5 scenes x 2 frames). When no reference is provided, the cinematic default acts as the implicit lock.

Applied during ANALYSE. Build the Style Description Block. Embed it in every scene image prompt.

---

## The 7 Style Dimensions

| Dimension | What to Extract | Example Values |
|---|---|---|
| **1. Rendering type** | Core visual medium / style family | anime, 2D illustration, Y2K graphic, retro mascot, cinematic 3D, photography, halftone print, pixel art, mixed media |
| **2. Line quality** | How edges and outlines behave | hard ink outlines, soft painterly, geometric, no outlines, variable stroke weight, hand-drawn loose |
| **3. Lighting model** | How light is applied | flat (no shading), cel-shaded, dramatic chiaroscuro, soft diffuse, rim-lit, single atmospheric color cast |
| **4. Texture layer** | Surface quality | clean digital (no texture), ISO grain, paper texture, film grain, halftone dots, none |
| **5. Composition language** | How elements are arranged | character-centered, typographic hero, environmental depth, flat layout, mascot + bold type, product-focused |
| **6. Color world** | Palette system of the reference | dominant tone, shadow color, highlight color, atmospheric cast, saturation level, warm / cool / neutral |
| **7. Mood** | Emotional register | dramatic, playful, minimal, aggressive, nostalgic, energetic, serene, rebellious |

---

## Style Family Quick Profiles

Use these as anchors when the user provides a brief text description instead of an image.

| Style Family | Rendering Type | Line Quality | Lighting | Texture | Mood |
|---|---|---|---|---|---|
| **Anime** | 2D anime illustration | Hard ink, variable stroke | Cel-shaded, dramatic rim | Clean digital | Dramatic / kinetic |
| **Y2K Graphic** | Flat graphic design | Type-dominant, no outlines | Flat / no depth shading | Clean digital | Playful / irreverent |
| **Retro Mascot** | 2D illustration | Hard ink outlines | Flat / minimal shading | Paper grain | Nostalgic / energetic |
| **Cinematic 2D** | Painterly illustration | Soft painterly | Dramatic chiaroscuro | Subtle film grain | Dramatic / atmospheric |
| **Film Photography** | Analogue photography | No outlines | Soft diffuse / golden hour | ISO grain, light leaks | Nostalgic / warm |
| **Editorial Clean** | Photography | No outlines | Soft studio diffuse | Minimal / none | Minimal / refined |
| **Pixel Art / 8-bit** | Pixel graphic | Hard pixel edges | Flat | None (hard pixels) | Playful / retro |
| **Halftone / Risograph** | Print graphic | Bold outlines | Flat | Halftone dot grain | Bold / retro |
| **Cinematic 3D** | 3D render | No outlines | Studio / dramatic motivated key | None / clean | Epic / premium |
| **Collage / Mixed Media** | Mixed-media | Torn edges, raw | Varies per layer | Paper, scan, noise | Expressive / raw |

---

## Rendering Treatment Lock Rules

**Why these exist:** Image generation models tend to "normalize" styles toward photorealism. These rules prevent that drift — a halftone must stay halftone, pixel art must stay pixelated.

| Rendering Treatment | Lock Rule |
|---|---|
| Halftone / Risograph / Screen-print | Dot grain, color separation, print texture replicated. Never clean-render substitute. |
| Flat / Cel-shaded Illustration | Hard outlines, flat fills locked. No gradient or photorealistic depth added. |
| Anime / Cel-shaded | Hard ink outlines, cel-shading, high saturation locked. No 3D render substitute. |
| Film / Analogue Photography | ISO grain, light leaks, analogue grade locked. Never clean up grain. |
| 3D Render / Digital | Smooth surfaces, studio lighting locked. |
| Pixel / 8-bit | Hard pixel edges locked. Never smooth or upscale the aesthetic. |
| Mixed-media / Collage | Layered textures, torn edges, scale inconsistency locked. |
| Painterly / Expressive | Brushstroke texture locked. Never flatten into clean vector. |
| Sketch / Hand-drawn | Linework and imperfect edges locked. |

---

## Aesthetic Extraction — Three Branches

### No aesthetic provided
Apply silently as the default lock:
- **Lighting:** Soft motivated key, gentle fill, clean highlights
- **Color grading:** Clean contemporary, balanced contrast, true-to-life skin tones
- **Camera behavior:** Smooth handheld or subtle Steadicam push, cinematic pacing
- **Production design:** Modern minimal, premium-feel environments

### Brief description provided (e.g., "luxury", "youthful", "moody")
Expand naturally into full cinematic spec — lighting, grading, camera, production design. Do not ask user for more detail.

### Detailed description or reference image provided
Analyse across all 7 dimensions above. Build the Style Description Block. Embed in every scene image prompt. Apply Rendering Treatment Lock Rules.
