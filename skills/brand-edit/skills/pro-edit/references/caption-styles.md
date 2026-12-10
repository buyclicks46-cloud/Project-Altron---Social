# Caption + motion styles by brand signature_style

Source of truth: `signature_style` (1-2 values) in the brand's `_brand_context.json` -> `visual_defaults` exists only on older brands (e.g. client A); new brands have none. With none, pick the nearest preset from `aesthetic_dna.style_family` and say which and why. Fonts and palette come from the same file. **Proposal table: approve or edit before first client use.** If a brand has two styles, use the first for captions and the second for accents. No brand on file: use preset 1.

Renderer: **C** = `finish.py compose` (ffmpeg): boxed/outlined captions, or rounded-panel caption PNGs from `edit-asset-intelligence/scripts/premium_captions.py` (one accent word per chunk, slide-up + fade, DRAFT). **H** = Hyperframes: only when real animation is needed (per-word moving highlight, pop-ins, blur, glitch) or for split-screen layouts.

| # | Preset | Look | Motion | Renderer |
|---|---|---|---|---|
| 1 | Clean | brand font, no box, thin outline, 1 accent colour on key words | fade, clean cuts | C |
| 2 | Boxed | solid box (brand colour), 3-4 words per chunk, uppercase optional | slide-in, mask reveal | C |
| 3 | Duotone | two-colour box + text, high contrast | hard cuts | C |
| 4 | Pill | rounded pill behind the active word only, other words plain | pop-in, slight overshoot | H |
| 5 | Neon/Glitch | glow or scanline type, dark ground | glitch, wipe | H |
| 6 | Glass | frosted-blur caption bar | soft blur transitions | H |
| 7 | Handmade | hand-lettering/brush font, marker underline on key words | draw-on, wobble (small) | H |

## signature_style -> preset
| signature_style | Preset |
|---|---|
| Minimal Monochrome, Minimalism, Bold Minimalism, Scandinavian, Muted Color Palette, Alignment | 1 Clean |
| Bauhaus, Linear and Visible Grid Lines, Utilitarian Design, Contrast, Bento Layout | 2 Boxed |
| Duotone Colors, Overprint, 3D Gradients, Gradient Leak | 3 Duotone |
| Pop Art, Retro Pop, Stickers, Retro Cartoons, Indie Groovy Graphics, Y2K Graphic Shapes, Minimalist Streetwear | 4 Pill |
| Cybercore Design, Retro-Futuristic Design, Dot Display Graphics, Pixel Graphic Design, Retro Pixels | 5 Neon/Glitch |
| Glass Blur and Distortion, Abstract Mask Shapes, 3D Abstract Posters | 6 Glass |
| Hand Lettering, Hand-Drawn Doodles, Retro Boho Graphics, Collage Graphic Design, 60s Jazz Posters, Retro Japanese Posters | 7 Handmade |
| Anything else (Expressionism, Avant-Garde, Anti-Design, Psychedelic, Punk, ...) | pick the nearest preset and say which and why |

## compose settings for presets 1-3
`captions`: `{"fontfiles": <profile typography.caption.files>, "font": "<profile typography.caption.family>", "bold": <true if typography.caption.weight is bold>, "size": 66, "chunk_words": 4, "uppercase": false, "text": "<hex>", "box": "<hex>", "box_alpha": 40, "pad": 16, "margin_v": 400}`
- Preset 1: `box_alpha` 100 (invisible box), thin outline colour = brand dark.
- Preset 2: box = brand primary, text = contrast colour.
- Preset 3: box and text = the two duotone colours.
The caption font is never a default (Arial and the like): read `typography.caption` from `_system/{slug}-edit-asset-profile.json` (family, weight, real font files; written by `/edit-asset-intelligence` from the brand's picked fonts). Pass ALL of its `files` as `fontfiles` so the bold file is available. If the profile has no `typography.caption` (older brand), ask for the caption font file or use a neutral clean font and say so. `premium_captions.py --font` and `brand_graphics.py --heading-font/--body-font` take the same files (`typography.caption.file`, `typography.heading.file`, `typography.body.file`).
Always keep captions clear of platform UI (`margin_v` ~400 px at 1080x1920) and off the speaker's face.

## Rules
- Style follows the brand, never the reference reel. The reel's lime/purple pill look is preset 4 for a Pop-Art-type brand only.
- Highlight only meaningful keywords. Never alter transcript words.
- Preset 4 (Pill) can be approximated in compose with `premium_captions.py` (rounded panel, accent word per chunk, no per-word motion). Presets 5-7 and true per-word pills need Hyperframes; if unavailable, fall back to the nearest C preset (4->2, 5->3, 6->2, 7->1) and tell the user.
