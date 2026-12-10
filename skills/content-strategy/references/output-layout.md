# The content strategy file layout and the completion message

*Side file of `content-strategy`, moved word for word from its SKILL.md on 2026-12-09 (quality-agents plan step 5). Opened by: STEP 4 (Write content strategy file) and STEP 5 (Completion).*

```markdown
# {Brand Name} — Content Strategy
*Content planning brief — Eligoo · {date}*

---

## Competitor Profiles

**Analysis mode:** {competitor / replacement-for-manual}
*Pasted by the owner on {date}. No other accounts were added.* {replacement-for-manual: mark each handle craft or tools}

| Handle | Link | Followers | Posts | Format mix | Topics they own | Outliers measured |
|---|---|---|---|---|---|---|
| @{handle} | {url} | {n or unverified} | {n} | {reels / carousels / static} | {topics} | {yes / unverified} |


---

## Content Gap Analysis

*Sources: Competitor profiles pasted by the owner{, client Instagram profile @{handle}} — {date}*
{drop the bracketed source if no readable profile was found; mark outliers "unverified" where engagement data was unavailable}

### What Dominates This Category
{2–3 bullet points summarising what competitors own, what visual format tags they run, what audience they speak to}

### What No Competitor Is Doing
{3 ownable gaps — each as a bolded gap name + 1-sentence description + outlier source if applicable}

**Gap 1 — {Name}:** {description} · *Source: @handle — [topic] — [visual format tag]*
**Gap 2 — {Name}:** {description} · *Source: @handle — [topic] — [visual format tag]*
**Gap 3 — {Name}:** {description} · *Source: @handle — [topic] — [visual format tag]*

---

## Outlier Reverse-Engineering Blueprints

{One block per flagged outlier processed in STEP 2B}

**Outlier 1 — @{handle}** · {reel link} · {x{multiple} or unverified}
- Topic: {exact topic}
- Visual Format Tag: {tag}
- Hook (verbatim): "{exact hook}"
- Why it worked: {trigger lever}
- Extracted framework: **{your name for it}** (from transcript / from caption only)

  | Beat | Time | What it does | Line (verbatim) | On-screen text |
  |---|---|---|---|---|
  | 1 | 0-3 s | {job} | "{line}" | {text} |

  Nearest reference: {code — how it differs} / no close reference
- Reskinned for {Brand}: {new topic angle using the same extracted framework and visual format}

{Repeat for each outlier}

### Human Voice Notes
*From the outliers' transcripts. Rhythm only; tone stays with brand-dna's Voice Register. No competitor line is reused.*
- {pattern} — e.g. {≤ 1 short quote}

*Transcripts: `02-content-plan/_research/{slug}-reel-transcripts.json` (Apify run {run_id}, {date}).*

---

## Answer Map

{Omit unless Analysis mode is replacement-for-manual. From STEP 2C.}

| Teacher topic | Craft / tools | What they teach (manual way) | Our built answer | How ours does it | Proof on file |
|---|---|---|---|---|---|
| {topic} | {craft / tools} | {one line} | {feature or skill} | {one line, from its own description} | {file, or none yet} |

**Not built yet:** {topic — mentioned by n teachers} (skipped for posts; ideas to build)

---

## Repurpose Sources

{Omit this section when no repurpose links were pasted.} *Pasted by the owner on {date}. Content structure only; the editing look comes from the brand's approved video style. `/content-writer` writes each one in the brand's voice on its framework.*

**rp-01** · {link} · @{handle} · Kind: {Real · … or Render · …} (`{reel_mode}`{, `reel_build` or `talking_look`})
- Extracted framework: **{your name for it}** (from transcript / from on-screen text only)

  | Beat | Time | What it does | Line (verbatim) | On-screen text |
  |---|---|---|---|---|
  | 1 | 0-3 s | {job} | "{line}" | {text} |

  Nearest reference: {code — how it differs} / no close reference
- Why it worked: {hook mechanism} · {retention device}
- Reskin for {Brand}: {topic} · serves {gap or differentiator}
- Content kept: {the points in order, in one line each; claims taken as given}
- Music: {song name} · asset_id {id} · {this reel's own / from {link}} / none

{Repeat per link}

---

## Format Lock

**Locked format: All formats** (Reels, Carousels, Posters, Stories)

| Format | Creatives / month |
|---|---|
| Reels | {N} |
| Carousels | {N} |
| Posters | {N} |
| Stories | {N} |
| **Total** | {N} |

{Omit this block when Reels = 0.}
**Reel kinds (locked):** Real: Brand footage {n} · Talking head {n} · Talking head Premium {n} | Render: Code {n} · Code + AI scenes {n} · Full AI video {n} · AI presenter {n} — total {N}
**Reel modes (locked):** brand-video-render {n} · brand-video-footage {n} · talking-head-render {n} · talking-head-footage {n} — total {N} *(the same split under the stored names; scripts read this line, keep both in step)*
*The Real kinds need footage from the client; the Render kinds need none. Every reel gets a motion-graphics layer in post.*
**Own vs repurposed (locked):** {N − k} own · {k} repurposed (rp-01…rp-{k}, see Repurpose Sources; their kinds are inside the split above).

**Visual Format Tags in use:**
- {format tag 1} — used for {content type / pillar} {for a Reel tag: — Kind: one from the list above}
- {format tag 2} — used for {content type / pillar} {for a Reel tag: — Kind: one from the list above}
{List all tags locked for this brand. Every downstream content piece must carry one of these tags.}

---

## Per-Post Framework

**Script frameworks rotate; no house framework** *(owner, 2026-11-26: one fixed framework makes every post read the same)*. The brand's `02-content-plan/{slug}-script-frameworks.json` holds the competitors' own frameworks (one per creator, from their transcripts: beats, spoken signposts, what it needs, ranked by that creator's best outlier multiple) and a `used` log. content-writer and fastlane use it; this skill writes it: one entry per competitor from the frameworks extracted in STEP 2B part 4 (the shape their outliers share, not one reel). For each post take the best-ranked framework not used by the last 2 posts whose `needs` the content meets; write its beats and signposts in the brand's own words (Counter-Voice still bans hype words), set `"framework": "rotation: {id} (@creator)"`, and append the post to `used`. The table below stays as the fallback for a brand with no frameworks file.

*Derived proposal — picked from the 9 copy frameworks against the ICP pain points, buying triggers and the proof on file. Not asked at intake; the user reviews it.*

| Format | Default framework | Alternate | Hits (ICP trigger / pain) | Proof it needs, and where it is on file |
|---|---|---|---|---|
| Reels | {code — name} | {code or none} | {trigger} | {file + line, or "none needed"} |
| Carousels | {code — name} | {code or none} | {trigger} | {…} |
| Stories | {code — name} | {code or none} | {trigger} | {…} |
| Posters | {code — name} | {code or none} | {trigger} | {…} |

**Mapping onto the fixed shapes** (copied from `references/copy-frameworks.md` for each framework in use):
- Reels, {code}: hook = {part} · context = {part} · escalation = {part} · turn = {part} · resolution = {part}
- Carousels, {code}: slide 1 = {part} · 2 = {part} · 3 = {part} · 4 = {part} · 5 = CTA
- Stories, {code}: frame 1 = {part} · frame 2 = {part}
- Posters, {code}: hook = {part} · body = {part} · CTA = {part}
{Repeat a line for each alternate in use. With 4 or more reels, at least two frameworks are used across the month's reels.}

---

## Engagement Mechanics

**Primary mechanic:** {mechanic name} *(from the brand strategy's CTA Policy; derived from ICP, client profile and differentiators only when the strategy has no policy; not asked at intake)*

**CTA per post:** one of Comment / Follow / Save / Share. Comment posts name their keyword and free resource (sent by ManyChat after a follow check); the brand's conversion ask sits inside the DM or the resource.

{Explain exactly how it works for this brand — trigger, what's delivered, what platform feature enables it, what behaviour it builds.}

**Engagement signals to build (priority order):**
1. {Signal 1 — e.g. 70% video completion} → {why it matters}
2. {Signal 2 — e.g. Comment} → {why it matters}
3. {Signal 3 — e.g. Save} → {why it matters}

{Any setup requirement — e.g. "Meta Business Account + Video Engagement Custom Audiences must be configured before first post."}

---

## Calendar Architecture

**Structure:** Flat — no pillars, each post standalone
**Batch unit:** 1 month (calendar month, not series)
**Volume:** {total creatives/month from Format Lock} · ≈{X}/week

Every post is standalone and spread across the month; the format mix follows the Format Lock counts. Each post carries one visual format tag and maps to one content gap or outlier blueprint.

---

## Funnel Phasing

*Built from two things: the goal (brand-strategy's Stage Plan, where the client must get to) and the client's current status (the Instagram profile @{handle}, where they are today). Not asked at intake.*

**Goal and Stage Plan (from brand-strategy):** {goal type · target and deadline · emphasis per stage (awareness / consideration and trust / conversion) · likely bottleneck} — or "No Stage Plan on file — derived from the profile read alone."

**Profile evidence (current status):** {followers · post count · format mix · topics · whether pricing / proof / objection / sales content exists · read {N} captions · watched {n} of {N} posts · heard {m} reels (a sample, see `client-media/study.md`)} — or "No readable profile — derived from brand-dna and channel audit."

**Gap per stage** (only with a Stage Plan):
| Stage | What the goal needs (emphasis) | What the profile shows today | Gap | Order this cycle |
|---|---|---|---|---|
| Awareness | {primary / supporting / light} | {evidence} | {none / weak / missing} | {1 / 2 / 3} |
| Consideration and trust | {...} | {...} | {...} | {...} |
| Conversion | {...} | {...} | {...} | {...} |

**Organic rule:** {awareness only / awareness + consideration / full funnel / custom}

{**The current stage drives the month** *(owner, 2026-11-27: a month cannot walk a stranger to a purchase)*. Take **Current stage** from the Stage Plan (none: the earliest stage the profile read shows no signal for) and write the line `**Current stage:** awareness|consideration|conversion`. **No post is planned for a later stage.** `awareness`: every post is awareness (show the buyer's moment; ask only Follow or Share, which here overrides the CTA Policy default). `consideration`: mostly how the problem gets solved, plus some awareness. `conversion`: add booking posts, keeping the two earlier stages fed. The goal type's emphasis says where the account is heading, not what to post now. Move up only when the stage's **move on when** signal is met and the owner agrees (performance feedback shows the numbers). Outside the monthly count, ask for one pinned post that says what the brand does, so a curious visitor finds it. Say plainly when the goal's target is unlikely from this stage inside the deadline, and name the direct route the strategy already has (outreach, referrals). Name the formats that serve the current stage (`references/organic-playbook.md`; every item there is `doc (paid)` or `inferred`, never proven organic behaviour). Never invent a stage or a number.}

---

## Angle Map
*An **angle** is one reason this buyer would care, kept consistent from the problem to the ask. This is the pool for the brand; each month picks from it.*

| ID | Angle | Who | What they do | Their pain, their words | Our answer | Proof on file | S1 awareness: the moment to show | S2 consideration: how it is solved | S3 conversion: the ask and what sits in the DM |
|---|---|---|---|---|---|---|---|---|---|
| A1 | {name} | {segment or persona} | {B-id, objection, or pain} | "{words}" [source tag] | {differentiator or offer} | {file + line, or none yet} | {…} | {…} | {…} |

### This month's picks
| Angle ID | Stage | Posts | Formats | Why this share |
|---|---|---|---|---|
| {A1} | {awareness / consideration / conversion} | {n} | {…} | {goal bottleneck, behaviour strength, last month's result} |

---

## Content Constraints

{List all non-negotiable rules for content production. Include constraints from: per-post framework, format lock, visual format tags, engagement mechanic, funnel phasing, and any brand-specific rules mentioned in intake. Constraint 1 is always the Dumbbell rule below (added 2026-11-26), filled in for this brand.}

1. **Dumbbell rule:** awareness and consideration posts teach {the skill, habit or way of thinking this brand's ICP needs, in one line}, never how to use {product / service name} or its features. Test: delete the brand and product names; the post still gives full value to someone using a rival or nothing. Only conversion posts show or demo the product. **In replacement-for-manual mode** the rule changes: every post first teaches the tip in full (it passes the delete test), then its last beat shows the brand's built answer from the Answer Map doing that job. About 70% teaching, 30% showing.
2. {Constraint 2}
[Continue]

---

*Handoff: brand-dna + brand-strategy + this file feed the monthly content plan (captions, formats, hooks, calendar) — `/altron-agent` runs it next.*

*Re-run /content-strategy if format lock, post structure, or funnel phasing changes.*
```

> ✅ **Content Strategy complete for {Brand Name}.**
>
> *Saved to `02-content-plan/{slug}-content-strategy.md`*
>
> **Signal sources used:** {N competitor profiles pasted by the owner · Client Instagram profile (if readable)}
>
> **What was built:**
> - Content gaps identified: {gap 1 name} · {gap 2 name} · {gap 3 name}
> - Outlier blueprints: {N} reverse-engineered ({verified / unverified})
> - Format: All formats — {Reels N (Real n: kinds with counts · Render n: kinds with counts) · Carousels N · Posters N · Stories N} per month · Visual format tags: {list tags}
> - Copy frameworks: Reels {code} · Carousels {code} · Stories {code} · Posters {code} (derived)
> - Transcripts read: {n} reels (Apify, ${cost}) · frameworks extracted: {n} · reels: {N − k} own · {k} repurposed
> - Engagement mechanic: {mechanic} (derived)
> - Calendar: Flat · {total}/month · monthly batches
> - Funnel phasing: {rule} (concluded from @{handle})
>
> **Next step:** `/altron-agent` continues the content lane — the monthly content plan reads all 4 files.
