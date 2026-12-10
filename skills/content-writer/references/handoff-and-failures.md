# Agent handoff guide and failure modes

*Side file of `content-writer`, moved word for word from its SKILL.md on 2026-12-09 (quality-agents plan step 5). Opened by: AGENT HANDOFF GUIDE and FAILURE MODE REFERENCE, when checking a batch.*

| Content Type | Output | Feeds Into | User Provides to Agent |
|---|---|---|---|
| Poster | Group A: Post Copy cell | Senior Poster Designer | Ad Intent + Color Control + Brand Logo + Reference Image + Aspect Ratio |
| Carousel | Group C: all 5 Slide Copy cells | Senior Carousel Designer | Ad Intent + Color Control + Brand Logo + Reference Image |
| Reel | Group B: Unified Script cell | AI Reel Director | Color Control + Brand Logo + Style/Aesthetic |
| Story | Group D: Post Copy cell | AI Story Director | Color Control + Brand Logo + Style/Aesthetic |
| Any (automatic) | Any drafted Hook/Body/CTA, script, or caption text | `/ig-human` (HUMANIZE PASS section) | Nothing — done on the bare field values |

**Automatic, never skipped:** the HUMANIZE PASS section above governs how `/ig-human` is used (bare field values only, every deletion checked, structural flags rewritten by hand, scored with `detect.py`). `/ig-human` never reads or writes `02-content-plan/{slug}-content-calendar.json` itself. If the tool is unavailable, the section says what to do and what to tell the user.

| Failure | Correct Behavior |
|---|---|
| Four-Blocker skipped | Run all 4 gates silently before writing content. |
| Emotional target not declared | Declare ONE target emotion before writing body copy. |
| Reel script not 5 beats | Must use Hook / Context / Escalation / Turn / Resolution (or Per-Post Framework from content-strategy). |
| Reel script has label prefixes | Unified Script cell is flowing prose only — zero `Hook:`, `Educate:`, `Challenge:`, `Comment:`, or any beat-name prefix inside the cell. |
| Carousel slides not exactly 5 | Always 5 slides. Slide 5 = CTA only. |
| Carousel uses sequential prefixes | Each slide is standalone. No Step N / Tip N / Point N in Slide Copy. |
| Carousel Slide Copy missing `Copy:` prefix | Every Slide Copy cell starts with `Copy: ` — no exceptions. |
| Carousel metadata on non-first rows | Post #, Theme, Caption, Hashtags filled only on Slide 1 row. Slides 2–5 leave those columns empty string `''`. |
| Story uses Frame 1/Frame 2 labels | Use `Hook: [...] \| Body: [...] \| CTA: [...]` pipe-separated in one cell. |
| "And then" transitions | Replace with "but", "so" or a spoken signpost. |
| All sentences same length | Mix short, medium, long. Jagged edge test. |
| Broadcast register in captions | Singular "you", one-on-one tone. |
| Generic hook (naked beam) | Apply Story Lens. Rewrite with Contrarian or Investigator. |
| Poster CTA label says "CTA:" | Posters use `Soft CTA:`. Stories use `CTA:`. |
| Hashtags in Long Caption column | Dedicated Hashtags column only. No hashtags on Stories. |
| Emojis anywhere | Remove all. No emojis. |
| Calendar dates wrong | Derive real dates from month + posting day pattern. Verify day-of-week is correct. |
| Calendar rows not equal to T | Total rows must equal R+C+P+S exactly. |
| Calendar spans multiple months | Calendar covers one calendar month only. Never spill into next month. |
| Calendar Post # column wrong | Use `Reel 1`, `Carousel 1` etc. — not a Post ID like `EOS-R1`. |
| Wrong column schemas | Use exact schemas from APPS SCRIPT TEMPLATE section. Never add columns for Post ID, Pillar, Employee, Task Type, Hook (separate), Video Length, or Video Framework. |
| buildSheet() pattern used | Use setupSheet() only. Never delete and recreate sheets. |
| Empty arrays left in script | If type count = 0, remove that tab's variable declarations entirely. No empty `var posData = []` lines. |
| Apps Script has placeholder comments | Every array must be fully populated. |
| Continuation splits mid-array | Only split after a complete data array. |
| How to Use block missing | Always output after closing code fence. |
| Archive Reminder missing | Always append. Every session. No exceptions. |
| Completion marker missing (Pipeline Mode) | Always write `02-content-plan/{slug}-content-calendar.md` after Archive Reminder — `/client-handoff` detects Planning completion by globbing for this file; without it they can never see Planning as done. |
| Section order wrong | Fixed: Apps Script then How to Use then Archive Reminder then Completion Marker. |
| Pipeline files missing | HALT. State which file is missing. Direct user to run the correct pipeline skill. |
| Content violates funnel phasing | If funnel = awareness only, zero product mentions or conversion CTAs in organic cards. |
| Per-Post Framework ignored | Apply it to every post. No deviation. |
| Format Lock violated | If Track B (Carousels only), do not generate Reels. |
| R/C/P/S asked in Pipeline Mode | Never ask for post counts when all 4 pipeline files are loaded. Derive from content-strategy. |
| Month asked as weeks or series | Batch unit is always 1 calendar month. Never ask "how many weeks" or "which series." |
