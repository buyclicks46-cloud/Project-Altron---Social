# The calendar JSON and the completion marker

*Side file of `content-writer`, moved word for word from its SKILL.md on 2026-12-09 (quality-agents plan step 5). Opened by: Handoff Data and Completion Marker (Pipeline Mode).*

**Why this file exists (added 2026-09-13):** the Apps Script block is chat-delivered and the completion marker below holds no content, so for a long time *nothing on disk contained the actual post copy*. That silently broke the entire creative chain — `/poster`, `/carousel`, `/reel` and `/story` all need this post's Hook/Body/CTA and script, and with no file to read they had to stop and ask the user to paste copy that already existed in a Google Sheet. An app layer could never automate that. This file closes it.

Write one record per post, giving every post a **stable id** the format designers and the app layer can address it by:

**Write to:** `02-content-plan/{slug}-content-calendar.json` in the workspace folder.

```json
{
  "brand_name": "{Brand Name}",
  "slug": "{slug}",
  "month": "{month generated}",
  "generated": "{date}",
  "counts": { "reels": 0, "carousels": 0, "posters": 0, "stories": 0 },
  "posts": [
    {
      "id": "reel-01",
      "type": "reel",
      "scheduled_date": "YYYY-MM-DD",
      "title": "{working title}",
      "format_tag": "{from content-strategy — e.g. Pattern-interrupt Reel}",
      "framework": "PAS",
      "angle": "A1",
      "behaviour": "B2",
      "funnel_stage": "awareness",
      "hook_pattern": "warning-mistake",
      "hook_bank_id": "hk-03",
      "reel_mode": "brand-video-render",
      "reel_build": "code",
      "filming_note": "",
      "hook": "{verbatim}",
      "body": "{verbatim}",
      "cta": "{verbatim}",
      "script_beats": {
        "hook": "", "context": "", "escalation": "", "turn": "", "resolution": ""
      },
      "slides": [],
      "caption": "{verbatim}",
      "hashtags": [],
      "engagement_mechanic": "{Auto-DM / Save / Follow / Comment — from content-strategy}"
    }
  ]
}
```

**Field rules:**
- `id` — `{type}-{NN}`, zero-padded, sequential within type (`reel-01`, `carousel-03`, `poster-02`, `story-05`). Stable: regenerating the same month must reuse the same ids, never renumber.
- `reel_mode` — **reels only**, a string: `"brand-video-render"`, `"brand-video-footage"`, `"talking-head-render"` or `"talking-head-footage"` (see the Mode cell), from the strategy's locked split. `/reel-director` builds storyboards for Full AI video only; `/brand-edit` builds every other kind (for talking-head-render it makes the AI presenter clip first, from the finished voice file). Omit for other types and when no split is locked.
- `reel_build` — **brand-video-render reels only**: `"code"` (Code), `"code_ai"` (Code + AI scenes) or `"ai_footage"` (Full AI video), exactly one of these words. Omit it otherwise. `talking_look` is no longer written (Talking head Premium merged into Talking head, 2026-12-16).
- `framework` — every post: the code of the copy framework it was written in (the format's default or its alternate from the strategy's Per-Post Framework). Omit only when the strategy file has no coded framework (older files). A repurposed reel uses `"extracted: {name}"`.
- `funnel_stage` — every post *(2026-11-26)*: `awareness`, `consideration` or `conversion`, from the strategy's Funnel Phasing. It decides whether the Dumbbell rule applies (awareness and consideration) and lets the verifier check it.
- `repurpose_of` — **repurposed reels only**: the strategy's `rp-NN` it was written from. Omit for every other post.
- `music` — **repurposed reels only** *(owner, 2026-12-03)*: `{"asset_id", "name", "from": "source" | "reel", "link"}` copied from the Music line of that `rp-NN` block, or `null` when it says none. Omit when the block has no Music line (older strategies). The edit step puts it under the voice as it is.
- `fidelity` — **repurposed posts only** *(owner 2026-11-28)*: follow `fastlane` step 4 "Faithful repost". Faithful is the default: same topic, names, numbers and every point in order; the angle, behaviour, framework and length rules in this skill do not change a faithful post's content (record `angle` and `behaviour` as `none: faithful repost`; no `max_seconds`). Ask the owner once, before writing, to approve each clash; adapted only on their word.
- `factual` — **reels about something that can be looked up** (news, a tool, an update, a GitHub repo, a number) *(owner, 2026-12-02)*: `true`, with `live_numbers` when a page shows a newer number than the source. Before the script is final, do steps 1 to 3 of `<skills>/brand-edit/skills/pro-edit/references/factual-broll.md` (sources, live number, proof map). Omit for advice, opinion or story reels.
- `max_seconds` — own reels only, and only when owner-approved performance feedback in the content strategy sets a reel length. Omit otherwise (the base is 40).
- `hook_pattern` — every post when a hook bank exists: the pattern id its hook uses (one of the bank's `patterns`). `/performance-feedback` groups results by it, and the next bank weights patterns from that. Omit when there is no bank.
- `angle` and `funnel_stage` — **every post** when there is an Angle Map. **One post, one angle, one stage** *(2026-11-27)*: when the content strategy has an **Angle Map**, take the post's angle and stage from **This month's picks**, record `angle` (e.g. `A2`) and `funnel_stage` (`awareness` / `consideration` / `conversion`), and keep that row's chain: hook = its pain in their words, body = that stage's cell shown, CTA = from the CTA Policy for that stage. Never mix two angles' pains or answers in one post. The post's `behaviour` is the angle's behaviour (an objection angle: `none: objection angle`).
- `behaviour` — **every post** when the profile lists behaviours. **Show what they do** *(owner, 2026-11-27)*: when `01-brand/{slug}-icp.md` has **What owners actually do**, every post picks one row (strong rows first), opens on that row's moment (hook, cover and first picture), keeps its body on it, and records `behaviour` (the row ID, e.g. `B2`) on the post. A post whose subject fits no row records `none: why` and says so in the report. Never bend a source or a claim to force a fit. `formats_check.py copy` checks the field.
- `opening` — **every reel** (2026-11-27): the plan for the first 3 seconds, `{"picture", "motion", "on_screen", "sound", "verbal", "narrative", "lead"}` (2026-12-03: all five hook layers, visual, verbal, textual, audio, narrative, in every reel's first 3 s; `lead` = the one layer that carries the stop, never the same as the previous reel's `lead` and at most a third of the month, see `hook-checks.md` section 6). Pick each reel's hook by `../hook-writer/references/hook-checks.md` section 0 (3 options, scored, winner), then write this. Builders make the first shot from it.
- `hook_bank_id` — the bank entry (`hk-NN`) the hook was modelled on. `/reel-director` reads that entry's delivery note for scene 1. Omit when no entry was used.
- `product` — posts that show or sell one product, only when `01-brand/style-references/product/products.json` is approved: its id (`P01`). The designers then use the real product's pictures. Copy the product's name from that file. Omit on every other post; an awareness post does not need a product.
- `filming_note` — reels in every mode except brand-video-render: one or two lines on what the client supplies or films (for talking-head-render: which presenter). Empty for brand-video-render.
- `script_beats` — populate for **reels only** (the 5-beat structure `/reel` requires). Omit or leave empty for other types.
- `slides` — populate for **carousels only**: an array of `{ "n": 1, "headline": "", "body": "" }`, minimum 5 slides (what `/carousel` requires).
- `hook`/`body`/`cta` — always populate for **posters and stories**; these are what `/poster` reads as its "SMM Output" stage and `/story` reads for its Hook/Body/CTA frames.
- Every value must be the **same verbatim copy** written into the Apps Script block. Never paraphrase between the two outputs — if they diverge, the sheet and the creatives will disagree.

Skip this file in Manual Mode (no pipeline files, nothing downstream to serve).

```markdown
# {Brand Name} — Content Calendar (Pipeline Mode)

**Generated:** {date}
**Month:** {month generated}
**Posts:** {R} Reels · {C} Carousels · {P} Posters · {S} Stories

Content was delivered as a Google Sheet built through the Drive/Sheets connectors: {viewUrl} (or, in Apps Script fallback, as a script block in chat to paste into a blank Sheet). Tabs: Reels, Carousels, Posters, Stories, Calendar.

This file is a completion marker only — it does not duplicate the content. It exists so `/client-handoff` can detect that Planning is complete for this brand.
```
