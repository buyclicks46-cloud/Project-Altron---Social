# What to extract from the pipeline files

*Side file of `content-writer`, moved word for word from its SKILL.md on 2026-12-09 (quality-agents plan step 5). Opened by: STEP 0 (Brand context).*

**What to extract from pipeline files:**

From **channel audit**:
- Brand Name, slug, location, business category
- Primary channel, secondary channel
- Business type (subscription or not), pricing

From **brand-dna**:
- ICP Snapshot (persona, pain points, buying triggers)
- Voice Register (tone rules, what to never say)
- Key Differentiators
- Positioning Statement
- Counter-Voice (prohibited language)

From **brand-strategy** (or the audit's `## Market Intelligence` under the exception above):
- Confirmed channels
- Competitor positioning (to avoid echoing their language)
- Market signal (for grounding content claims)

From **content-strategy**:
- Format Lock (Track A = Reels + Carousels, Track B = Carousels only)
- **Script frameworks rotate; no house framework** *(owner, 2026-11-26: one fixed framework makes every post read the same)*. The brand's `02-content-plan/{slug}-script-frameworks.json` holds the competitors' own frameworks (one per creator, from their transcripts: beats, spoken signposts, what it needs, ranked by that creator's best outlier multiple) and a `used` log. For each post take the best-ranked framework not used by the last 2 posts whose `needs` the content meets; write its beats and signposts in the brand's own words (Counter-Voice still bans hype words), set `"framework": "rotation: {id} (@creator)"`, and append the post to `used`. Without the file, fall back to the Per-Post Framework below.
- Per-Post Framework: the copy framework per format (AIDA, PAS, HERO, BAB, 4P, 3W, SCH, 5SEC or PSP), its alternate, and its mapping onto the reel beats, carousel slides, story frames and poster hook/body/CTA. Write each post in its format's framework, using the mapping as written. Older strategy files may hold a free-form framework instead; use it as written.
- Engagement Mechanics (Auto-DM trigger, save-first, etc.)
- **Calendar Architecture** — posting days and format mix per day (e.g. Mon Reel / Wed Reel / Fri Carousel)
- **Posts per week + format mix** — derive R, C, P, S counts for the month from this
- **Reel kinds (locked)** and **Reel modes (locked)** — from Format Lock: the kinds (Real: Brand footage, Talking head (an older strategy's Talking head Premium counts as Talking head); Render: Code, Code + AI scenes, Full AI video, AI presenter) and the same split under the stored names brand-video-render · brand-video-footage · talking-head-render · talking-head-footage (an older strategy has only the second line, or says 1.1, 1.2, 2.1, 2.2 = brand-video-render, brand-video-footage, talking-head-footage, talking-head-footage), summing to R; each Reel visual format tag names its kind
- Funnel Phasing (awareness only, full funnel, etc.)
- Content Constraints (all non-negotiable production rules)
- Content Gaps (the 3 ownable angles to build content from)

From **brand messaging** (`01-brand/{slug}-brand-messaging.md`, optional, added 2026-11-25; it was written but no copy skill read it):
- Messaging Hierarchy: the key messages and their proof points. Every post carries one key message; use its proof point as the post's concrete detail. Write it on the post as `key_message` (the message in a few words; no messaging file: the Positioning Statement's promise), so the designers, the editor and the final communication check know what the finished creative must get across.
- Audience-Specific Messaging: the wording for the segment a post speaks to.
- Things Not to Say: treat like the Counter-Voice. Missing file: carry on with Brand DNA alone.

From **calibration** (`01-brand/{slug}-calibration.md`, optional, written by `/calibrate` and the "anything to change?" box):
- Every rule marked `active`. These are owner-approved corrections from past batches; follow them like Content Constraints. `/content-qa-gate` and the verifier check them too. Missing file = no rules yet; carry on.
- The owner's taste: `python <skills>/calibrate/scripts/taste.py read <brand folder> --area poster,carousel,reel,story,script,caption,hook,topics`. Follow its `TASTE` lines where they touch words or topics. Taste never fails a post.

From **hook bank** (`02-content-plan/{slug}-hook-bank.json`, optional, added 2026-11-19):
- Its `patterns` (with weights), `entries` (skeletons of hooks that outperformed in the niche) and `rules`. When the file exists, write every post's hook (reel spoken hook, carousel slide 1, poster and story hook) from an entry by its `rules`: keep the entry's pattern, clause order and number slot, change only the charged words and the topic, and record `hook_pattern` and `hook_bank_id` on the post. A repurposed reel keeps its source's hook mechanism; record the matching pattern and leave `hook_bank_id` out. `status: thin`, or no entry fits a post: use the Hooks rule below and record `hook_pattern` only. Missing file: carry on with the Hooks rule.
