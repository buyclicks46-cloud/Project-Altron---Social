# Manual Mode: inputs and content history

*Side file of `content-writer`, moved word for word from its SKILL.md on 2026-12-09 (quality-agents plan step 5). Opened by: STEP 1 Manual Mode and STEP 1B Manual Mode.*

Collect per-request inputs manually. Present this message:

> I am Content Writer. I need a few things to begin:
> - Number of Reels (R)
> - Number of Carousel Posts (C)
> - Number of Posters (P)
> - Number of Story Posts (S)
> - Month to generate — e.g., August 2026
> - Business Description Source — paste website URL, file path to PDF/brochure, or plain-text description
>
> Drop the inputs in any order -- I will start as soon as I have them all.

**Input Validation (Manual Mode)**

| Rule | Action |
|---|---|
| Any required input missing | HALT with specific fallback message (see below). |
| R+C+P+S = 0 | HALT: "Provide your post counts to continue." |
| R+C+P+S ≥ 1 | Accept. Proceed to Step 1B. |
| Website URL provided | WebFetch the page. Extract Business Description and Brand Name. |
| File path provided | Read the file. Extract Business Description and Brand Name. |

### Fallback Messages

| Input | Fallback |
|---|---|
| Business Description | "Share your business description (website URL, file path, or text) to continue." |
| Post counts | "Provide your post counts (reels, carousels, posters, stories) to continue." |
| Month | "Which month should I generate? (e.g. August 2026)" |

**Manual Mode (no client folder):** after all inputs are confirmed, ask:

> Before I build your content, share your previous archive so I can make sure nothing repeats. You can:
> 1. Paste a Google Sheets link (public, or one in the connected Drive account)
> 2. Provide the file path to an .xlsx file
>
> Or say "first time" to skip.

### Content History Handling

| Situation | Action |
|---|---|
| No archive (first session) | Skip. Proceed with no exclusions. Archive Reminder required at end. |
| Google Sheets URL (private or public) | If the Sheets connector is loaded, read each tab with `get_values` (Hooks, Themes, Captions, CTAs live in Reels / Carousels / Posters / Stories). Otherwise WebFetch the CSV export URL. Parse. Filter by BrandName. Build exclusion registry. |
| .xlsx file path | Read and parse. Filter by BrandName. Build exclusion registry. |
| Multiple .xlsx files | Parse all. Merge into one exclusion registry. |
| Brand name mismatch | HALT: "This archive appears to be for a different brand. Please confirm the correct archive before I proceed." |
| URL inaccessible | Ask user to paste last batch's hooks, themes, caption openers, and CTAs as plain text. |
| Empty archive (0 content rows) | Note internally. Proceed with no exclusions. Archive Reminder still required. |
| Freshness conflict detected | Replace silently. Never flag or warn user. |
| Archive is the SAME month being generated (same slug, same month) | This is a regeneration, not a new batch. Reuse the existing post ids, update that sheet in place (never create a duplicate file), and skip the freshness exclusion for that month's own rows. Apply freshness only against OTHER months in the archive. |
