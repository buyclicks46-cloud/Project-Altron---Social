# Data contract (data.json)

Written by `scripts/sync_workflow.py`, read by the page. Read-only against the client folder. Every number is `{ value, period, source, note? }`. A source that is missing or cannot give a trustworthy number has `value: null` and a `note` saying why; the page prints "no data". Never fill a gap with an estimate, a sample, or a number from another client.

```
{ synced_at, mode: "real" | "sample", layout: "six-folder" | "flat", groups: { <group>: { <key>: {value, period, source, note?} } } }
```

| Group | Keys | From |
|---|---|---|
| foundation | files_present, files_expected, missing[], last_updated | brand files in 01-brand (or flat root / {slug}_brain) |
| plan | month, generated, planned_total, planned_by_format{}, schedule[{date, type, title}] (title cut to 60 chars, sorted by date; feeds the calendar card) | content calendar json |
| production | stages_by_format{reel,carousel,poster,story: {prompt,render,edit,final}}, newest_output | file names in 03-creatives (or outputs/) and the review pack |
| approvals | waiting_for_owner, pack_state, modes{render,publish,brand_changes}, blocked | review pack STATUS.json, routine.json |
| caps | max_jobs{}, jobs_used{}, voice_lines, max_runtime_minutes | routine.json, review pack STATUS.json |
| runs | log_events, last_run_at, last_state | routine log (counts and latest state only) |
| reviews | count, average_rating, newest | reviews xlsx; rating/date only when the sheet has such a column |
| finance | month_totals | only a clean csv ledger (date,type,amount); a free-form sheet stays null |
| health | overall (red/amber/green), checked, green_count, problems[{level, area, message, fix}] (red and amber only, max 12, each text capped at 200 chars, file paths replaced by "a file") | `_system/health.json` written by `/harness` (the doctor). Null with a note until the doctor has run. Shown as the "Health" chip and one line in the status ticker when red; the privacy scan lets these messages run to 200 chars (everything else stays at 60). |
| plan.schedule | each entry also has id and status (Idea, Being made, Waiting for your OK, Ready to post, Posted); fast-lane posts are added on their posted date | calendar, fast-lane jsons, publish log |
| agents | stages[{name, today, week, failed_week, last_at}] (Research, Writing, Pictures, Voice, Listen, Posting, Other; last_at is local time without an offset) | `_system/logs/{slug}-runs.jsonl` (the gateway's AI job log), counts and times only |
| work | posts[{id, type, title, steps[{name, state: done/skipped/todo}], next, last_change, posted}] (the 10 most recently changed), queue[{id, type, title, since}] (finished, not approved, not posted) | calendar + `02-content-plan/fastlane/fl-NN.json`, the post's files in 03-creatives (folders starting with _ ignored), `04-delivery/fastlane/{id}-approval.md`, the publish log, `{slug}-post-results.csv`. A step with no file before a later finished step is `skipped` (a music-only reel has no voice). |
| factory (2026-12-18) | rooms[{name, count}] (Planned, Being made, Your OK, Ready to post, Posted, Learned = posted and in the post results); checks[{id, type, title, qa, qa_pass, rounds, fixed, last, history[{date, verdict, notes, blocking}], room}] (copy score total from the post's `qa_gate`, rounds from `04-delivery/fastlane/{id}-verifier*.md`, verdict words and counts only, never the report's text); gates[{id, type, title, room, ready, gates[5]{name, ok true/false/null, why}}] for posts waiting (or the last post when none waits), gates_for; paused (`_system/harness.json` "paused", the switch ig-fb-publish obeys); activity[12]{at, id, type, what, kind}; spend{month_usd, week_usd, calls_month, stopped_month, by_kind{}}; qa{batch, reviewed, first_time, revised, blocked, top_fail} (newest batch in the QA gate log); hooks[{pattern, won, lost, planned}] (won = views at or above the usual); lessons[{id, rule, state}] (calibration rules not removed, rule cut at a word under 60 chars); trends[8]{topic, score, stories, speed, sites, story}, trends_checked | calendar + fast-lane jsons, creatives, approvals, verifier reports, publish log, post results, runs.jsonl, QA gate log, calibration file, `_system/logs/{slug}-trends-*.json` from `scripts/trend_radar.py` |
| brand (2026-12-18) | palette[{slot, name, hex}], model, harmony[up to 5]{option, mood, scheme, hexes[6]}, harmony_in_use | `_brand_context.json`, `_palette_options.json` (brand-visual `harmony.py`) |
| results | pulled, followers, followers_per_day (needs two pulls), usual_views (the median, so one viral reel does not move it), strong (≥1.5×), weak (≤0.5×), posts_last_7_days, reels, top[5]{title, views, times, date, saves, shares}, best_hour{hour, times, posts} (only with 10+ reels and 3 at that hour; the PC's time zone), recent[12]{date, views, times} (the views chart, oldest first) | the newest `_system/logs/*ig-insights-*.json` |

## What the client page shows

Job caps and approval modes are shown by decision of the owner (2026-11-04). The client page also shows creatives (thumbnail, title, date, status, caption) and a short "since yesterday" summary. It never shows the channel audit, brand DNA, ICP, strategy, competitors, budgets other than the job caps, or any file path.

## Never in data.json or the page

Customer names, phone numbers, emails, review text, file paths, free text longer than a short note, credentials. `scripts/privacy_scan.py` enforces this on data.json (strict) and on the finished page (emails, paths, secrets fail; a phone-like number only warns, because a client's own public contact number can appear in their captions). The `approvals.modes` object keeps only render, publish and brand_changes; the long note in routine.json is dropped.

## Layouts

- Six-folder: files found through the folders in the conductor's `client-layout.json` (01-brand, 02-content-plan, 03-creatives/<format>, 04-delivery, _system, _system/logs, 00-client-files). Dashboard files go in `_system/dashboard/`; the page goes to `04-delivery/<slug>-dashboard.html`.
- Flat (not yet migrated): files at the workspace root, `{slug}_brain/`, `outputs/`, `exports/`. Dashboard files go in `<workspace>/dashboard/`. Read-only; suggest the conductor's migration but do not run it.

## Daily summary

`_system/dashboard/history.json` keeps one flat set of totals per day (30 days). On a build, differences against the latest earlier day become up to three plain lines ("Waiting for your OK: 3 to 4"). Sample mode never writes history.

## The owner's check step

Before wiring numbers into a client page for the first time, print the table (`python scripts/sync_workflow.py --workspace <client>`) and let the owner confirm it against their real files. The first client B run found that the folder had no visa or enquiry data, so a page built on invented office metrics would have been wrong.
