# 3B-5 — `_brand_context.json` contract

Moved verbatim from SKILL.md. Used by Step 3B-5.

Full agent contract. Write to `01-brand/style-references/_brand_context.json`. Include ALL of the following:

```json
{
  "brand": { "name", "slug", "tagline", "category", "location" },
  "palette": { "6 slots with hex, RGB, source, seat + why + family {highlight, soft, base, shadow, deep} (written by harmony.py apply; older brands may have job instead), use_zone_a/b/c and model_role (both written by colour_choice.py), emotional register" },
  "gradients": { "3 named recipes with CSS values and use cases" },
  "aesthetic_dna": { "7 dimensions + style_family + rendering_lock + world_concept" },
  "visual_intelligence_chain": { "channel, urgency, source" },
  "personality_axes": {
    "energy": 0-10,
    "register": 0-10,
    "tone": 0-10,
    "time": 0-10
  },
  "brand_ruleset": { "logo, typography, color, iconography, CTA",
    "logo_on": "per background: dark, light, brand_colour, gradient, photo -> real logo file + rule (references/brand-rules.md §1)",
    "logo_never": ["named misuse list"],
    "devices": ["2-4 devices from the logo's own shapes, one is the highlight bar (brand-rules.md §2)"],
    "type_scale": "size/weight/line height/tracking/case/max lines per text role, 3:4 and 9:16 (brand-rules.md §3)",
    "text_on": "written by colour_choice.py: background slot or gradient -> text slots for headline / body" },
  "product_ui": { "3 widgets + card style + atmosphere injection + architecture surface" },
  "permitted_image_categories": {
    "abstract_backgrounds": { "folders": [...], "usage_rule": "...", "avoid": [...] },
    "talent_photography": { "folders": [...], "usage_rule": "...", "avoid": [...] },
    "product_ui_renders": { "folders": [...], "usage_rule": "...", "avoid": [...] },
    "environmental": { "folders": [...], "usage_rule": "...", "avoid": [...] }
  },
  "layer_refs": { "9 entries with folder, count, purpose" },
  "canvas_formats": {
    "poster": "3:4",
    "carousel": "3:4",
    "reel": "9:16",
    "story": "9:16"
  },
  "logo_zones": {
    "poster":   { "x_pct": 0.705, "y_pct": 0.884, "w_pct": 0.20 },
    "carousel": { "x_pct": 0.124, "y_pct": 0.857, "w_pct": 0.24 },
    "reel":     { "x_pct": 0.79,  "y_pct": 0.125, "w_pct": 0.16 },
    "story":    { "x_pct": 0.05,  "y_pct": 0.135, "w_pct": 0.15 }
  },
  "visual_defaults": {
    "color_control": "Option A/B/C",
    "color_control_reason": "written by colour_choice.py",
    "color_strength": {"bright_share": 0.25, "mood": "open and friendly", "shapes": "curves", "fill": "flat"},
    "real_thing": "true | false, when the owner answered",
    "palette_model": "six_seats (set by harmony.py apply) | core_and_shades | full_six (older brands, written by colour_choice.py; palette_model_override: true when the owner or client picked)",
    "palette_harmony": {"option": "the number the owner picked", "scheme": "Complementary, Analogous, ...", "reason": "...", "colours": 6},
    "palette_model_reason": "written by colour_choice.py",
    "color_shares": {"deep_foundation": 0.62, "temperature_neutral": 0.22, "primary": 0.12, "tint": 0.02, "shade": 0.02, "complement": 0.0},
    "primary_canvas": "3:4 (poster/carousel) · 9:16 (reel/story)",
    "hashtag_count": "5 (Posters/Reels/Carousels) / 0 (Stories)",
    "caption_structure": "Hook ≤8 words / Body 1 sentence / CTA 3–5 words",
    "best_posting_days": "...",
    "best_posting_hours": "...",
    "video_length": "15–30 seconds",
    "background_color": "#hex",
    "headline_color": "#hex",
    "accent_color": "#hex"
  },
  "competitor_landscape": { "competitors or note: not available" },
  "asset_paths": {
    "logo": "logo/{filename}",
    "style_reference_images": {
      "auto_scraped": ["01-brand/style-references/auto_ref_01.jpg", ...],
      "auto_refs_index": "01-brand/style-references/auto_refs_index.json",
      "user_uploaded": ["01-brand/style-references/{filename}", ...],
      "behance": ["01-brand/style-references/beh_01.jpg", ...]
    },
    "poster_samples": ["posters/{filename}", ...],
    "layer_refs": { "background": [...], "lighting": [...], ... },
    "layer_refs_index": "01-brand/style-references/layer_refs_index.json"
  }
}
```

**`logo_zones`** (added 2026-10-19): one STARTING logo position per format (a first candidate and a fallback, not a rule: the designer skills choose the real zone per creative from its composition, owner 2026-11-23), as fractions of the canvas (`x_pct`/`y_pct` = top-left corner, `w_pct` = logo width). The values above are starting defaults. After the brand's first renders, adjust each to a spot that is empty in that brand's real output and write it here. The routine-runner's `finish_images.py`, `finish_video.py` and `qa_check.py` use a creative's own `logo_zone` (its render manifest) when it has one, and these brand defaults only when it has none.
