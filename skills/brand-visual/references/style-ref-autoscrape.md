# 3B-0 — Auto-scrape style reference images

Moved verbatim from SKILL.md. Used by Step 3B-0.

**This step runs before layer scraping and is mandatory.**

**Purpose of auto_refs:** Full-composition moodboard — each image shows the complete target aesthetic (subject + lighting + floating UI + dark base combined in one scene). Distinct from layer images which isolate one element per folder.

**Build 10 compound cross-layer Pinterest queries** from the brand's world concept, aesthetic DNA, and ICP signals. Every query must cross at least 2 visual layers (e.g. subject + lighting, or environment + UI overlay). Format: 3–5 words only — longer queries return 0 results.

**No named style.** Build the queries from the brand's world concept, logo/reference-image visual words and ICP signals only. Never anchor them to a named style (Bauhaus, Scandinavian, Retro Boho and so on) or derive one from the brand's category.

**Compound keyword templates (adapt to brand):**
- `{lighting_type} dark {subject} {layer2}` → e.g. "orange rim light dark portrait UI"
- `cinematic dark {subject} {UI_element} glow` → e.g. "cinematic dark founder dashboard glow"
- `dark neon {subject} floating {element}` → e.g. "dark neon portrait floating dashboard"
- `dark {category} {subject} neon overlay` → e.g. "dark SaaS hero neon overlay"
- `neon glow dark {subject} {role}` → e.g. "neon glow dark business portrait"
- `{style} {color} glow dark {subject}` → e.g. "cinematic orange glow dark entrepreneur"
- `dark {setting} {subject} floating cards` → e.g. "dark studio founder floating cards"
- `dark {category} {subject} floating {widget}` → e.g. "dark tech portrait floating stats"
- `dark neon {setting} {subject} overlay` → e.g. "dark neon workspace portrait overlay"
- `dark ad creative {subject} {element}` → e.g. "dark ad creative portrait dashboard"

Run `fatihtahta/pinterest-scraper-search` with all 10 queries in a single call, `limit: 2`. Fetch `media.images.images_by_size.736x.url`. Deduplicate by URL before downloading. Download via bash curl as `auto_ref_01.jpg` … `auto_ref_N.jpg` (target 18–20 after dedup) into `01-brand/style-references/`.

**After downloading, write `01-brand/style-references/auto_refs_index.json`:**
```json
{
  "generated": "YYYY-MM-DD",
  "type": "auto_refs",
  "purpose": "Full-composition moodboard — complete scenes with all layers combined",
  "keywords": ["...10 compound queries used..."],
  "total": N,
  "images": [
    {
      "filename": "auto_ref_01.jpg",
      "source_query": "orange rim light dark portrait UI",
      "source_url": "https://...",
      "file_size": 32000,
      "downloaded": true
    }
  ]
}
```

If user-uploaded images exist in `01-brand/style-references/` root (not named `auto_ref_*`): keep them, treat as override. Auto-scraped refs supplement — do not overwrite.

**Behance (design/agency/luxury brands only):** Run `tri_angle/behance-scraper` with style family + category search. Save top 3 as `beh_01.jpg`, `beh_02.jpg`, `beh_03.jpg`. Skip for all other categories.
