---
name: ytdescription
description: Use when generating a client-approved YouTube description and chapters from an approved transcript.
version: 1.1.0
author: Eligoo AI Labs
license: MIT
metadata:
  tags: [video, content-production, client-isolated]
---

# YouTube Description Generator

Generate a YouTube video description in your locked organic-video format. This skill is for HIS OWN long-form tutorials (not sponsored videos — see the old Cotera reference in git history if a sponsored format is needed).

## Hard Rules

1. **NEVER ASK CLARIFYING QUESTIONS.** you gives a file path or pastes a transcript — get to work immediately. Trust the input. If the file doesn't exist, only then report back.
2. **Transcribe first if needed.** If you provides a video/audio path, run Whisper to extract a word-level transcript before mapping chapters.
3. **Block order is LOCKED.** Do not reorder. See template below.
4. **Chapters are accurate and concise.** Maximum 6-8 chapters for a 10-20 min video. Do NOT create one chapter per tool — group by section/layer/topic. Each chapter title lists what's covered in parentheses if multiple sub-items.
5. **First chapter MUST be `0:00`** or YouTube won't render chapters.
6. **No email in socials.** Use the 5 social platforms plus the Community line only (Instagram, LinkedIn, Facebook, TikTok, YouTube, Community). Exact order locked.
7. **No em dashes (`—`)** or double hyphens in user-facing copy. Use commas/periods/parentheses. Two short sentences > one with a dash. (Exception: chapter titles may use `—` as a separator between section number and content, as it reads cleanly in YouTube's chapter UI. Locked.)
8. **No emojis in the body** (except inside chapter labels if you adds them). Plain text headers — no 🎓 🛠️ 📬 ⏱️ at section heads.
9. **Hashtags**: exactly 3, all lowercase, on one line, at the very bottom.
10. **Output as a single fenced code block** so you can copy-paste straight into YouTube Studio.

## Locked Template

```
Learn more {Skool Community}: {approved_community_url}

{TITLE — the actual YouTube video title, e.g. "Why Vibe Coding Fails Without the Full SaaS Stack"}

{One-paragraph description, 2-4 sentences. Plain English. Names the products built with the stack/method. NO em dashes. NO hype words.}

In this video you'll learn:
• {Benefit 1 — 5-10 words}
• {Benefit 2 — 5-10 words}
• {Benefit 3 — 5-10 words}
• {Benefit 4 — 5-10 words}

MY SAAS PRODUCTS (built with this exact stack)
{approved_product_1}: {approved_product_url_1} [3D animation software]
{approved_product_2}: {approved_product_url_2} [Annotator App]
{approved_product_3}: {approved_product_url_3} [English Speaking Coach, Impromptu Generator]

Comment "{KEYWORD}" and I'll DM you the full Notion checklist with {what the checklist contains — 5-10 words}.

If this saved you weeks of trial-and-error, hit subscribe — I drop one builder-to-builder tutorial every week.

CONNECT WITH ME
* Instagram: {approved_instagram_url}
* LinkedIn: {approved_linkedin_url}
* Facebook: {approved_facebook_url}
* TikTok: {approved_tiktok_url}
* YouTube: {approved_youtube_url}
* Community: {approved_community_url}

CHAPTERS
0:00 {Hook / Intro chapter title}
{MM:SS} {Section 1 — short label (tools/topics inside in parens if multiple)}
{MM:SS} {Section 2 — short label}
{MM:SS} {Section 3 — short label}
{MM:SS} {Section 4 — short label}
{MM:SS} {Section 5 — short label}
{MM:SS} {Final chapter — usually the CTA / payoff / outro}

#{hashtag1} #{hashtag2} #{hashtag3}
```

## Block Order (LOCKED — never deviate)

1. **Skool community link** — `Learn more {Skool Community}: {approved_community_url}`
2. **Title** — the actual YouTube title, no quotes around it, plain line
3. **One-paragraph description** — 2-4 sentences, plain English, names the products
4. **"In this video you'll learn:"** — 4 bullets, each 5-10 words, benefit-driven
5. **MY SAAS PRODUCTS** — the 3 products with bracketed descriptors (locked exact format)
6. **Comment bait CTA** — `Comment "KEYWORD" and I'll DM you...`
7. **Subscribe line** — `If this saved you weeks of trial-and-error, hit subscribe...`
8. **CONNECT WITH ME** — 5 socials + Community line, all with bullet asterisks. Community line is labeled `Community` (never `Skool`).
9. **CHAPTERS** — 6-8 chapters max, first one is `0:00`
10. **Hashtags** — 3, lowercase, single line

## Hard-Coded Lines (NEVER change these)

These lines are templated and do NOT vary between videos. Reuse verbatim:

```
Learn more {Skool Community}: {approved_community_url}
```

```
MY SAAS PRODUCTS (built with this exact stack)
{approved_product_1}: {approved_product_url_1} [3D animation software]
{approved_product_2}: {approved_product_url_2} [Annotator App]
{approved_product_3}: {approved_product_url_3} [English Speaking Coach, Impromptu Generator]
```

```
If this saved you weeks of trial-and-error, hit subscribe — I drop one builder-to-builder tutorial every week.
```

```
CONNECT WITH ME
* Instagram: {approved_instagram_url}
* LinkedIn: {approved_linkedin_url}
* Facebook: {approved_facebook_url}
* TikTok: {approved_tiktok_url}
* YouTube: {approved_youtube_url}
* Community: {approved_community_url}
```

## Variable Lines (write fresh per video)

- **Title** — pull from your stated title or derive from transcript topic
- **Description paragraph** — 2-4 sentences summarizing the video's promise
- **"In this video you'll learn"** — 4 benefit bullets
- **Comment keyword** — pick one strong keyword from the video (STACK, CLAUDE, AGENTS, etc.) + describe what the giveaway is
- **Chapters** — 6-8 max, mapped from transcript
- **Hashtags** — 3 lowercase tags, all relevant to the video topic

## Workflow

### Step 1 — Get the transcript
If you provides a video/audio file:
```bash
# from <SKILL_DIR>/engine (needs OPENAI_API_KEY; or use the local, free transcribe.py in brand-sound-effect/engine)
uv run python transcribe.py "<input>" --out "<workdir>/words.json" --lang auto
```
`words.json` has `duration_ms`, `language` and `words[{word,start,end}]`; group the words into lines/segments to place chapters. If no key is available, return `blocked_missing_secret` or ask the user for a transcript.
If transcript is in the conversation already (e.g. just generated for /soundeffects on same video), reuse it. Don't re-transcribe.

### Step 2 — Map chapters (max 6-8)
Read the transcript and find 6-8 natural section breaks. For tutorial videos, group by topic/layer/section, NOT by individual tool. Example for a 17-tool video → 6 chapters (intro + 5 layers + outro), not 19 chapters.

Format: `MM:SS Section name` or `MM:SS LAYER N — Section (tool1, tool2, tool3, tool4)`.

First chapter is always `0:00`. Chapter titles are 4-10 words, no clickbait punctuation.

### Step 3 — Write the variable lines
- Title (from your direction or transcript)
- 2-4 sentence description
- 4 benefit bullets
- Comment keyword + checklist promise
- 3 hashtags

### Step 4 — Assemble and ship
Print the entire description in ONE fenced code block. End the response with one short line like "Ship it." — no commentary on what changed unless you asks.

## Reference Example (locked golden output, 2026-05-14)

```
Learn more {Skool Community}: {approved_community_url}

Why Vibe Coding Fails Without the Full SaaS Stack

Vibe coding alone won't ship a real SaaS. Here's the full 17-tool stack I use to take a vibe coded app from idea to a production-ready SaaS handling thousands of paying users, the same stack behind {approved_product_1}, {approved_product_2}, and {approved_product_3}.

In this video you'll learn:
• The 5 layers of a production-ready vibe coding stack
• Why Cursor / Claude Code alone is not enough
• The exact tools for hosting, payments, monitoring, and growth
• How to ship 3 paid apps in 3 months as a solo founder

MY SAAS PRODUCTS (built with this exact stack)
{approved_product_1}: {approved_product_url_1} [3D animation software]
{approved_product_2}: {approved_product_url_2} [Annotator App]
{approved_product_3}: {approved_product_url_3} [English Speaking Coach, Impromptu Generator]

Comment "STACK" and I'll DM you the full Notion checklist with every tool, pricing tier, and setup order.

If this saved you weeks of trial-and-error, hit subscribe — I drop one builder-to-builder tutorial every week.

CONNECT WITH ME
* Instagram: {approved_instagram_url}
* LinkedIn: {approved_linkedin_url}
* Facebook: {approved_facebook_url}
* TikTok: {approved_tiktok_url}
* YouTube: {approved_youtube_url}
* Community: {approved_community_url}

CHAPTERS
0:00 Why most vibe coded apps die
1:06 LAYER 1 — Build (Claude Code, Cursor, Next.js, GitHub)
4:25 LAYER 2 — The Spine (Vercel, Supabase, Stripe, Cloudflare)
9:03 LAYER 3 — Monitoring (Sentry, BetterStack, PostHog, Upstash)
12:03 LAYER 4 — Communication (Resend, Loops, Intercom, Trigger.dev)
14:14 LAYER 5 — Growth (Headless WordPress, Google Search Console)
15:23 The real cheat sheet

{approved_hashtags}
```

## What this skill never does

- Never asks "which source?" or "what title?" — uses what you provided
- Never adds an Email line to CONNECT WITH ME
- Never adds X/Twitter (deleted account)
- Never creates more than 8 chapters
- Never creates one chapter per tool (group by section/layer)
- Never adds emoji section markers (🎓 🛠️ 📬 ⏱️)
- Never reorders the locked blocks
- Never changes the approved client product/social/subscribe lines
- Never invents product descriptors — {approved_product_1} = "3D animation software", {approved_product_2} = "Annotator App", {approved_product_3} = "English Speaking Coach, Impromptu Generator" (LOCKED)
- Always uses the full `{approved_product_url_3}` URL for {approved_product_3} (with the https:// prefix and trailing slash) so it links cleanly in YouTube
- Never labels the Skool entry as "Skool" in CONNECT WITH ME — always `* Community: {approved_community_url}`


## Eligoo Integration Contract

- Receive `client_id`, `brand_slug`, workspace, approved script/transcript, output path, and artifact registry from Brand Kit.
- Consume approved Brand DNA, Brand Visual, Brand Strategy, Content Strategy, or Meta Ads Strategy where relevant; never use the package author's identity, products, links, or social accounts as client defaults.
- Inputs may be collected during onboarding, monthly planning, campaign start, or production cycle. Reuse approved inputs until changed or expired.
- Record source artifact, version, evidence status, asset rights, confidence, approval status, and rollback/supersession reference.
- Keep client files and generated outputs isolated by `client_id` and `brand_slug`.
- Do not publish, upload, send, or clear an asset for publication without explicit approval.
- If a connector, transcript, asset, font, or renderer is unavailable, return a truthful `pending_*` or `blocked_*` status; never claim completion.
- External tools must use allowlists, timeouts, cost limits, redacted logs, and idempotency keys.
