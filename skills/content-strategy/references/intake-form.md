# The intake form: Question 1 and the reel follow-ups

*Side file of `content-strategy`, moved word for word from its SKILL.md on 2026-12-09 (quality-agents plan step 5). Opened by: STEP 3 (Strategy intake).*

**Ask as a dialog form, with empty fields.** *Added 2026-11-17 (owner).* Show Question 1, and later each follow-up, as a dialog form with `show_widget` (call `mcp__visualize__read_me` first, modules `["interactive"]`), the same way the onboarding form is shown: one empty input per field, never pre-filled and never offered as preset choices, a few-word hint under each, validated on submit (inline error, never send an empty or invalid answer), and one Submit button that sends all answers in one message. A follow-up's fields come from the earlier answer (e.g. one link field per repurposed reel, each with a picker of the reel kinds in two groups, Real and Render; the split form shows the same two groups with a running total against the own-reel count, and under each group and each kind its one-line description, word for word from `python <skills>/conductor/scripts/reel_modes.py menu`, plus one example of where it suits this client's own business, taken from brand-dna and the channel audit, never a generic example). One line of text around the form at most. Only if `show_widget` is unavailable, ask the same fields in one plain-text message.

**Question 1 — Creatives per format**

> *"How many creatives per month for each format?*
>
> *Reels ? · Carousels ? · Posters ? · Stories ?*
>
> *Use 0 for any format you want to skip."*

**Follow-up A — Own content or repurposed (only when Reels > 0)**

*Added 2026-11-13.* A repurposed reel remakes one proven reel the owner picks, in the brand's own words, facts and editing style, on that reel's extracted framework. Own content is written fresh from the Per-Post Framework.

> *"Of your {N} reels, how many are your own content and how many are repurposed from reels you like? (e.g. 4 own · 2 repurposed). Skip for all own."*

- The two numbers must sum to N. Skipped = all own. Never invent a repurpose number above 0.

**Follow-up B — Repurpose links (only when repurposed k > 0)**

> *"Paste the {k} reel links to repurpose, one per line, each with the kind of reel you want it made as and its music (the reel's own music unless you paste another reel's link, or say no music):*
> *`https://www.instagram.com/reel/… — Talking head`*
>
> *Real (someone films): **Brand footage** · **Talking head** · **Talking head Premium***
> *Render (made by computer, nobody films): **Code** · **Code + AI scenes** · **Full AI video** · **AI presenter***"

- Exactly k links, each with one kind. Fewer links: ask for the rest once; still short, the missing ones become own reels (say so). A link with no kind: ask for it.
- Only the links the owner pastes. Never pick, search for or swap in a reel.
- **Music per link** *(owner, 2026-12-03)*: in the form, three choices with the first preselected: this reel's own music · another reel's music (a link field) · no music.

**Follow-up C — Kinds of reel for own reels (only when own reels > 0)**

*Added 2026-11-13. The kind decides how a reel is made, what the writer scripts and whether the client has to film, so it is locked here once per month instead of being asked at production time.*

**The two-kinds tip** *(owner, 2026-12-03)*: above the first question that asks for a kind (Follow-up B or C), show the suggestion from `<skills>/conductor/references/reel-kinds-tip.md`: at most two groups that suit this brand, each with its reason from the brand's files. Advice only: nothing is preselected, any split is accepted, and it is never repeated. Write it nowhere; only the user's own split is locked.

> *"Of your {N − k} own reels, how many are each kind? They must add up to {N − k}.*
>
> *Real (someone films): **Brand footage** · **Talking head** · **Talking head Premium***
> *Render (made by computer, nobody films): **Code** · **Code + AI scenes** · **Full AI video** · **AI presenter***"

**What a kind is stored as** *(two main kinds, owner 2026-12-03; people see only the names)*: Brand footage = `brand-video-footage` · Talking head and Talking head Premium = `talking-head-footage` (Premium + `talking_look: premium`) · Code, Code + AI scenes, Full AI video = `brand-video-render` + `reel_build` `code`, `code_ai`, `ai_footage` · AI presenter = `talking-head-render`. 3D is not offered.

- The numbers must sum to the own-reel count. If they do not, say so and ask again. Never invent the split.
- The locked split for the month = this split + the repurpose links' kinds; it sums to N.
- The Real kinds need footage from the client: say so in one line when any is above 0. Code + AI scenes and Full AI video cost money per scene: say so in one line. Example videos are asked for later, in `/video-style`, and a kind is never refused for missing them. AI presenter needs no filming but needs three things, so say them in one line when it is above 0: a presenter's face chosen once (`/render-provider`), the client's HeyGen account with enough plan left, and a yes before each paid clip. Its first reel is a test of the lips in that language: suggest 1 in the first month, the owner decides.
- One kind per reel. No hybrids beyond Code + AI scenes.
- Every reel, of every kind, gets a motion-graphics layer added in post by `/brand-edit`. This is not asked and not optional.
