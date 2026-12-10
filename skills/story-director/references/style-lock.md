# Style Lock Reference — Story Director

Loaded during ANALYSE when a reference image is provided or style analysis is needed. Defines how to extract, lock, and apply visual style across both story frames.

---

## Style Lock 7-Dimension Framework

Build the Style Description Block from these 7 dimensions. Embed it in both frame image prompts.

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

**Why these rules exist:** Without explicit locks, models drift toward photorealistic defaults. A halftone reference becomes a clean render; pixel art gets smoothed. The lock prevents this drift.

| Rendering Treatment | Lock Rule |
|---|---|
| Halftone / Risograph / Screen-print | Dot grain, color separation, print texture replicated. Never clean-render substitute. |
| Flat / Cel-shaded Illustration | Hard outlines, flat fills locked. No photorealistic depth added. |
| Anime / Cel-shaded | Hard ink outlines, cel-shading, high saturation locked. No 3D render substitute. |
| Film / Analogue Photography | ISO grain, light leaks, analogue grade locked. Never clean up grain. |
| 3D Render / Digital | Smooth surfaces, studio lighting locked. |
| Pixel / 8-bit | Hard pixel edges locked. Never smooth or upscale. |
| Mixed-media / Collage | Layered textures, torn edges locked. |
| Painterly / Expressive | Brushstroke texture locked. Never flatten into clean vector. |
| Sketch / Hand-drawn | Linework and imperfect edges locked. |

---

## Aesthetic Extraction Guide

### No aesthetic provided (default):
Apply silently — motion graphic style:
- **Style:** Clean flat design with smooth kinetic transitions
- **Color treatment:** Contemporary gradients, balanced contrast, brand-forward
- **Animation behavior:** Smooth elastic easing, subtle floating, platform-native feel
- **Design system:** Minimal modern, premium-feel graphic composition

### Brief description provided:
Expand naturally into full motion graphic spec covering style, color treatment, animation behavior, and design system — without asking for more detail.

### Detailed description or reference image provided:
Analyse and apply:
- **Motion graphic style** (e.g., flat design, glassmorphism, kinetic typography, particle effects, geometric abstraction)
- **Color treatment** (e.g., gradient overlays, duotone, neon accents, pastel wash)
- **Animation behavior** (e.g., bounce easing, smooth elastic, snap transitions, parallax layering)
- **Design system** (e.g., minimalist Swiss, maximalist collage, isometric 3D, illustrated world)

Apply to BOTH frames. This step is silent — never output aesthetic analysis.
