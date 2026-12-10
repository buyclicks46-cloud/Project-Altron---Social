---
name: approval-queue
description: "Durable per-post approval state for a client's monthly Instagram/Facebook batch: draft, rendered, in_review, changes_requested, approved, scheduled, published. Records who approved what and fingerprints each asset, so an approval is voided if the file changes afterwards, a published post cannot be posted twice, and one pause switch stops all releases. Other skills call its script; nothing here posts, sends or spends. Use for 'where is this month's batch', 'what is waiting on the client', 'record the client's approvals', 'build the review message', 'pause the autopilot', '/approval-queue'. NOT for the pre-publish approval card (/harness-gate), publishing (/ig-fb-publish) or producing content (/routine-runner)."
---

# Approval Queue

One file per brand holds the state of every post in a monthly batch: `{workspace}/_system/{slug}-approval-queue.json`. The script is stdlib Python and never posts, sends or spends. Skills ask it before they act and tell it afterwards.

`Q` = this skill's `scripts/approval_queue.py`, `W` = the brand workspace. Every command takes `--workspace W`; most also take `--batch YYYY-MM`.

## Who calls what

| Step | Caller | Command |
|---|---|---|
| Month planned (calendar JSON written) | `/routine-runner`, `/content-writer` | `init` |
| A post's finished file exists | `/routine-runner` | `set-asset --post ID --path REL` |
| Owner approves the month | the owner, by name | `calendar --decision approve --by NAME` |
| Review message for the client | anyone | `send-review`, then `review-pack` |
| Client replies "approve 1,3; change 2: ..." | the operator pastes it | `ingest --by NAME --text "..."` |
| Before a post goes live | `/ig-fb-publish` | `check-release --post ID` |
| After a verified publish | `/ig-fb-publish` | `mark --post ID --to published --route ig-fb-publish --request-id X` |
| Hold everything | the owner | `pause --note T` / `resume` |

Run `python Q status --workspace W` any time to see counts and what the batch is waiting on (`owner:calendar`, `client`, `revision`, `render`, `release`).

## Rules

1. `calendar`, `approve`, `changes` and `ingest` are human decisions. Run them only on a named person's instruction, never to make a check pass.
2. `check-release` exits 1 when a post must not go out and prints the reason as JSON. Show that reason; do not work around it.
3. Replacing an approved file with `set-asset` voids its approval and puts the post back in review. That is intended.
4. A post marked `published` is final. A re-post needs the owner to reopen it by hand.
5. If no queue file exists for the brand, the brand has not opted in: callers skip the queue and keep their own checks.

Tests: `python -I scripts/test_approval_queue.py`.
