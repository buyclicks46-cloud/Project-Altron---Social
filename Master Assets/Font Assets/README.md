# Font Library — Google Fonts master

The shared font library for every creative format (poster, carousel, story, reel). Google Fonts only; no Canva data.

| File | What it is |
|---|---|
| `font-master.xlsx` | For the owner to read. Tab **Fonts**: one row per English (Latin) Google Fonts family (~1,680) with category, build class, weights, personality / era / quality from Google's tags, measured legibility (x-height ratio, width, stroke weight, contrast), digits and ₹ sign, a good / OK / poor rating for 11 text jobs, best role, pairing class and avoid-pairing list. Tab **Google feel scores**: Google's 0-100 Expressive scores. Tab **Rules**: how every column and rating is worked out. |
| `font-master.json` | The same data for scripts (`families`, plus `jobs`, `rules`, `repo`). |

**Text jobs rated:** Poster — headline, short support line, price / offer, CTA. Carousel — slide title, body paragraph at phone size, step numbers. Story — 2-6 big words, sticker labels. Reel — on-screen captions at speed, hook text in the first 2 seconds.

**Where the data comes from:** the local Google Fonts repo `~/.claude-video-skills-data/google-fonts` (a clone of github.com/google/fonts; not copied here; `METADATA.pb`, font files, licences, `tags/all/families.csv`). Measurements were taken from the real font files at weight 400. Every rating is a written rule on a measurement or a Google tag; anything without an input is "not rated".

**Who reads it:** `/brand-visual`'s `scripts/pick_fonts.py` (picks or locks the brand's heading + body and writes `job_fonts` into `_brand_context.json`), `render_pairings.py` (the five options the owner picks from in `/brand-onboarding-ig`), `render-provider/scripts/stamp_text.py` (sets each text zone in the font its job maps to), `/edit-asset-intelligence` (reel caption and hook fonts).

**Rebuild** (after the repo is updated): `python "1 Booster Phase 1 - Organic Social\brand-visual\scripts\build_font_master.py"`. It stops if its check on known fonts fails. Override paths with `GOOGLE_FONTS_REPO` and `FONT_LIBRARY`.
