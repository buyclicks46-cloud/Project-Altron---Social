# Reel modes, home shots and what modes share

*Read in Step 5, before `catalog_sheet.py` runs, and whenever a group is short. `W`, `S` and `V` mean the same as in SKILL.md.*

## What the modes share

**What the modes share** (so one set can help another, but never replaces it): the motion-graphic scene types (headline card, name card, big number, line diagram, screen proof, end card, cast grid) fit all four modes as a layer, so cards learned from talking reels serve a brand-video-render reel too, and their rules and sound on card changes carry over. brand-video-render and brand-video-footage share the voiced-over, no-speaker rhythm; talking-head-render and talking-head-footage share the speaker rhythm (how often the face comes back). What each mode gains from its own reels: its base layer (the mascot or screen in brand-video-render, the footage cutting in brand-video-footage, the face, full or split, in talking-head-footage, the presenter in talking-head-render), its pacing, its sound density and its home shot. In Eligoo's first set, split-screen reels cut about twice as often as full-face ones.

**How the sharing is used (built 2026-11-19):** `catalog_sheet.py` writes, per mode, a `use` block next to the mode's own measured fields: `use.pacing` and `use.sound` come from the mode's own group when it has 4 or more (the two talking modes are one group, owner 2026-12-03), else, for the two brand-video modes, from the other one when that has 4 or more, else from both pooled, else from every reel; `use.from` and `use.why` say which. *Changed 2026-11-20 (owner: each group learns from its own reels so it does not drift):* `use.cards` (the card layer) and `use.refs` (per scene type, the example animations the board may show) come from the same reels as pacing and sound, never from every reel; a mode that borrows carries a `use.caution` line. `/brand-edit`'s `plan_page.py` refuses a board example from another group and names the right ones. The edit plan (`/brand-edit` pro-edit), `/brand-sound-effect` (sound lengths and how many sounds a minute) and the plan page read `use`, and say where the numbers came from when it is not the mode's own. The sort from step 3d (`_breakdown/reel_modes.json`) decides each reel's mode; the measured guess is kept beside it and `sort_disagreements` lists any reel where the two differ. Borrowing fills a gap; the notice in step 3d says what would close it. *Fixed 2026-12-03:* a scene type that fits talking-head-footage now also fits talking-head-render (`reel_modes.py` `norm_list`); before, the AI presenter mode borrowed the numbers but got no scene types or example shots. A style approved before that date needs one `--refresh --only talking-head-render`; a full `--refresh` also re-measures the other modes with any reel studied since the approval, so show the owner what changed.

### Reel modes and the home shot (added 2026-11-19)

The same style serves all four reel modes. `catalog_sheet.py` tags every reference reel with its mode from what was measured (the share of its animations with a speaker, a speaker under a card, or real footage, read from each scene type's `fits_modes` and `build_with`), and writes `modes` into the style: per mode the reels, `evidence` (`thin` when its group has under 4), pacing, its own sound map (`sound`: effects per 10 s, and per role how often, on cuts or moves, how long it rings) and the scene types used, and the **home shot**, the picture the reel keeps returning to between graphics:

| Mode | Home shot |
|---|---|
| talking-head-footage, full or split screen | the speaker on camera (a full-face type first, else the split) |
| talking-head-render, AI avatar | the AI presenter |
| brand-video-footage, the client's footage + voiceover | the client's own footage |
| brand-video-render, made by computer, no person | from the brand's files: its mascot when `00-client-files/characters/` holds images; else one recurring scene of the brand world (`aesthetic_dna.world_concept` from /brand-visual); else a plain card in the brand colours. Never a mascot the brand does not have. |

Show the modes and their home shots in the catalogue (step 6); the owner can change a home shot (`home_override` in the draft). A short group is said in one line, not hidden. `python S/catalog_sheet.py W --refresh` re-measures an approved style (counts, sound, modes) and keeps the approval.

**When a group is short** *(owner, 2026-12-03; replaces "When a mode is thin", which asked again at every step)*: step 3d tells the user once and the work goes on with borrowed numbers (`use.from` says from where). To add videos later: drop them in the same folder or paste links, then Step 0 option A; only the new ones are fetched, sorted and studied.
