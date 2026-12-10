---
name: routine-runner
description: "Runs a client's recurring monthly content production (Instagram organic: poster, carousel, reel, story) safely without a person watching, and stops at the right human gates. Preflight (keys accepted, tools, brand files), spend gate (caps and approvals from _system/routine.json), automatic QA (locked sizes, logo zone, OCR text vs copy, audio and loudness), deterministic finish scripts, then a review folder + run report. Never publishes. Use for 'run the monthly routine for {brand}', 'schedule this client', 'set up a routine', 'is this brand ready to be scheduled', '/routine-runner'. NOT for a brand's first-time setup (run /altron-agent interactively first), nor for publishing (/ig-fb-publish after human approval)."
---

# Routine Runner

*One brand, one month, no one watching: prepare everything, prove it is clean, then stop and hand a review folder to a human.*

The pipeline skills (`/altron-agent`) build a brand and make content when a person is in the chat. This skill is the layer around them that makes a **scheduled** run safe for any client: the same steps every month, with checks a person would otherwise do by eye, and hard stops where only a human may decide (spend over a cap, publishing, brand changes).

## What a routine will and will not do

| Does | Never does |
|---|---|
| Plan next month, write copy, design, render, finish | Publish or post anything |
| Spend only inside the owner's recorded cap | Raise its own cap, or edit _system/routine.json |
| Stop and notify when a key is rejected or a file is missing | Guess a key, skip a missing file, or "make do" |
| Fix a failed asset up to `max_rerolls_per_asset` times | Ship an asset that failed QA |

## Files per client

All inside the brand workspace (the folder named after the brand):

| File | Purpose |
|---|---|
| `_system/routine.json` | the contract: counts per month, spend caps, approval modes, which findings block. Template: `references/routine.example.json`. Owner-edited only. |
| `.env` | `FAL_KEY`, `APIFY_TOKEN`, and `SARVAM_API_KEY` if the brand uses Sarvam voices. Never in chat, never committed. |
| `01-brand/style-references/_brand_context.json` | must hold `logo_zones` (fixed logo position per format) |
| `_system/logs/{slug}-routine-log.jsonl` | append-only log written by the scripts (preflight, gate, approvals, checks) |

The list of scheduled clients lives outside the skills tree: `~/.eligoo-routines/clients.json` (`references/clients.example.json`).

## The runbook (a scheduled session follows this exactly)

`S` = this skill's `scripts/` folder, `W` = the brand workspace.

1. **Preflight** `python S/preflight.py W`. Exit 2 = BLOCKED: write the reason to `W/04-delivery/REVIEW/STATUS.json`, notify the owner, stop. Do not continue "partially".
2. **Foundation check.** The brand must already be set up (`/altron-agent` status shows Brand Foundation done). A brand that is not set up is **not** a routine job: stop and tell the owner to run `references/new-brand-checklist.md` interactively first.
3. **Plan the month.** First run `/brand-research` (it stops by itself when the last run is under 30 days old; a paid refresh needs `"monthly": true` in its plan, else note it as skipped and carry on). Use `_system/routine.json` `counts`; run `/hook-writer` (bank mode: it stops by itself when its sources have not changed) and then `/content-writer` (and `/content-strategy` first, only if the owner flagged a refresh). Then register the month: `python Q init --workspace W` (`Q` = `/approval-queue`'s `scripts/approval_queue.py`; it reads the content calendar and adds every post as `draft`).
4. **Design.** Run the four designers for the planned posts (`/poster`, `/carousel`, `/reel`, `/story`). **Reels by kind** *(2026-12-03)*: `/reel` and steps 6-7's `finish_video.py W reel` are for Full AI video only. Code, Code + AI scenes and AI presenter are built by `/brand-edit` (pro-edit), then voice and sound, after the spend gate covers their paid scenes or clip. A Real reel with no client footage on file is left out of the month's render and named in the hand-over with its `filming_note`. *An unattended month with Code reels has not been run yet: say so in the hand-over the first time.*
5. **Spend gate** `python S/gate.py W render`. Exit 4 = NEEDS_APPROVAL: write the request (the job counts it printed) into the review folder, notify, **stop**. Resume only after the owner replies; then call `gate.py W render --approved-by "<owner name, how>"`, which records the approval for exactly those jobs.
6. **Render.** When `visual-checker` is in `_system/harness.json` `checks_on`, first send each post's design plan (the render pack's `source`) to the `visual-checker` agent with `look: plan` (and, for AI video, its stills with `look: stills` after `--images-only`): the paid door refuses a job without that PASS slip. Then render. On the brand's provider (`render-provider/references/providers.md`):
   - stills first: `fal_run.py <manifest> --images-only`; look at them (contact sheet) before any video is paid for;
   - then clips: `fal_run.py <manifest> --parallel`.
   - To re-render an asset, **move its old file aside first**: the runner skips any file that exists (this once shipped an old clip).
7. **Finish.** `python S/finish_images.py W` (locked size + logo zone), `python S/finish_video.py W reel`, `python S/finish_video.py W story`. For each finished reel, then run `/brand-edit`'s `engine/reel_cover.py` (its "Reel cover and caption file" section): it makes the cover and caption and puts the cover in as the first 0.3 s of `_final.mp4`, so it comes before `set-asset`. For each finished file that passes, record it: `python Q set-asset --workspace W --batch B --post ID --path REL` (the queue fingerprints the file, so a later edit voids any approval).
8. **Prove it.** `python S/qa_check.py W`. A blocking finding means: fix the asset or copy and re-run (re-roll only the failing asset, at most `max_rerolls_per_asset`), else leave it flagged. Then **look at `04-delivery/REVIEW/contact-sheet.jpg` yourself**: the checks cannot see an invented object, a wrong colour or an odd pose. Last, two read-only checkers, each starting fresh so they do not just agree with this session *(split 2026-12-07)*: send the month's words (W, slug, the calendar JSON) to the **`content-verifier`** agent (Agent tool, `subagent_type: content-verifier`), then each finished asset, one post at a time, to the **`visual-checker`** agent (`subagent_type: visual-checker`) with `client: W`, `post`, `format`, `look: final`, the sound facts and `files:` the asset(s), its cover and, for a reel or story, the `_check` sheets that `"~/.claude-video-skills-data/ocr-venv/Scripts/python.exe" "<skills>/content-qa-gate/scripts/measure_video.py" W <file> --post {post_id}` writes (run it first; free). A content-verifier `blocking` flag is handled like a blocking finding above (fix, re-run that checker once). The visual-checker advises only *(owner, 2026-12-08: it failed its test against the owner's marks)*: fix only a clear mistake (a wrong or redrawn logo, misspelled or cut-off words, missing audio, words dropped from the voice), never with a new paid render; the rest goes to the owner as notes. Save the content-verifier's final report as `04-delivery/REVIEW/verifier-report.md`, word for word, and append each visual-checker report under it: `review_pack.py` copies it into the pack and sets the state to `blocked_verifier` for any `FLAG | yes` row; a visual-checker FAIL slip is listed for the owner and does not block. If the agent cannot be started, save nothing; the pack then says the verifier did not run (`"verifier": "not_run"`). Never write or change the report's content yourself.
9. **Hand over.** `python S/review_pack.py W` builds `04-delivery/REVIEW - {Month}/` (numbered assets, captions, reports, STATUS.json). Notify the owner with the state, the folder path and the output of `python Q status --workspace W`. Stop. Approving the month (`calendar`), sending to the client (`send-review`), recording the client's answers and publishing are separate, human steps. End the message with **"Anything to change?"** (empty is fine). Whatever the owner says about the pack, now or later, is sorted and saved by `<skills>/calibrate/references/taste-box.md` *(owner, 2026-12-08)*.

## Voice providers

Set in `_system/routine.json` -> `voice`. `finish_video.py` reads it; nothing else changes.

| Provider | Use for | Needs | Notes |
|---|---|---|---|
| `minimax` (default) | English voiceover | `FAL_KEY` | MiniMax Speech 2.6 HD on fal; `voice_id`, `speed` |
| `sarvam` | Tamil, Hindi, Telugu and other Indian languages, or Indian-accent English | `SARVAM_API_KEY` | Bulbul v3 (`https://api.sarvam.ai/text-to-speech`): `language` (`ta-IN`, `en-IN`, `hi-IN`...), `model`, `speaker`, `pace`. 2,500 characters per line. |

**Two language versions (`_system/routine.json` `languages`: `["en","ta"]`).** `finish_video.py W reel` makes the English final; `finish_video.py W reel --variant ta` makes `..._final_ta.mp4` next to it and never touches the English one. The Tamil version speaks each scene's Tamil-script line (`vo_voice_ta` in the render manifest, else `vo_ta`) and burns **Tanglish** captions (`vo_ta`, English letters, so the brand font works); `--captions off` drops captions. Per-variant voice settings go in `voice.variants.ta` (e.g. `{"language": "ta-IN", "speaker": "kavitha"}`). Write the Tamil lines with the reel's other copy and have a Tamil speaker read them before posting: they are drafted by the model. The review pack labels the file "(Tamil)". Sarvam has no free key test: preflight only checks the key is present and the first voice call reports a rejected key.

## What the scripts check (so you know what is NOT covered)

- `preflight.py`: keys are present **and accepted** (fal: a free status lookup, 404 = ok / 401 = rejected), ffmpeg/Pillow/OCR, logo and zones, brand files, disk space.
- `gate.py`: pending job counts vs `caps.max_jobs`, approval mode, publish always manual.
- `qa_check.py`: exact locked size, real logo at its zone, OCR of baked-in text against the design prompt, story frames against the quoted copy, video audio/loudness, captions present on reels. OCR needs `pip install rapidocr-onnxruntime`.
- Not covered: whether an illustration is accurate or tasteful, whether sound-effect rights are cleared. Those stay with a human.

## Failure behaviour

| Situation | Action |
|---|---|
| Key rejected / missing file | stop at step 1, notify, no spend |
| Over cap, or brand set to `ask` | stop at step 5, notify, no spend |
| Render job fails | one retry on the same model, then the fallback model; then mark the asset failed in the report |
| QA blocking after the allowed re-rolls | still build the review pack, state `blocked_qa`, list every item, never hide it |
| Anything unexpected | stop, write what happened to STATUS.json, notify; do not improvise a fix that spends money |

## Scheduling a client

1. `references/new-brand-checklist.md` must be complete (interactive first run done, owner has seen the first set).
2. Copy `references/routine.example.json` to the workspace as `_system/routine.json`; set counts and caps; start with `approvals.render: "ask"`. Move to `"standing-cap"` only after two clean months, by the owner's decision.
3. Add the brand to `~/.eligoo-routines/clients.json`.
4. Create the schedule from `references/scheduled-task-prompt.md` (one scheduled task per client, monthly, on `cadence.run_day`). Set the task's model as that file says: Sonnet 5.5 to start, Opus 5.5 if the first run's copy reads weaker. Motion-graphics builds and the brand foundation are never run from the schedule.
5. After the first scheduled run, read `RUN-REPORT.md` with the owner and adjust caps or checks.

## Hard rules

1. Never publish, post, send or message anyone.
2. Never print, log, echo or write a secret anywhere but the workspace `.env`.
3. Never change `_system/routine.json`, a cap or an approval mode. Only the owner does.
4. Spend only after `gate.py` says ALLOW. An approval covers exactly the jobs counted at that moment.
5. Every run ends with a review folder and a state, including a failed one.
6. Never run the queue's `calendar`, `approve`, `changes` or `ingest` commands. Only a named human decides those.
