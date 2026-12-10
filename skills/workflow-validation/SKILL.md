---
name: workflow-validation
description: "Checks that an Eligoo workflow really works end to end, in three layers: (1) the contract checker confirms every skill's declared inputs and outputs match, (2) live test runs on synthetic brands with /skill-live-tester, (3) a coverage matrix scores every branch on seven boundaries (input, skill, output, handoff, review, execution, feedback). Fails closed: a branch is never called covered because its name is in a table, and nothing is called production-ready while posting or feedback is only hypothetical. Default scope is Phase 1 (Instagram organic). Use for 'validate the workflow', 'is Phase 1 ready', 'test the pipeline end to end', 'what is not connected yet', '/workflow-validation'. NOT for testing one skill alone (/skill-live-tester) or running a real client's pipeline (/altron-agent)."
---

# Workflow Validation

*Answers one question: if a brand went through this workflow today, where would it break or stay unproven?*

Replaces the old `brand-workflow-validation` and `growth-workflow-validation`. Run the layers in order; stop at the first layer that fails and report it, because later layers assume the earlier one holds.

## Scope

Default: **Phase 1, Instagram organic**: brand foundation, content plan, poster / carousel / reel / story render, video edit and sound, QA gate, client approval, publish, feedback. For another phase, take its skills from `0 Pillars/conductor/references/pipeline-map.json`. Say the scope in the first line of the report.

## Layer 1: Contracts (free, seconds)

This check's tool (`check_contracts.py`) is not included in this version: say so and skip to Layer 2 marked "unchecked".

- Any `E` line (broken contract, key drift, map out of date): **stop**. Report it, name the fix (`build_contracts.py` rebuilds the SKILL.md blocks), do not go on.
- `W` lines do not block. List them in the report.

## Layer 2: Live test on synthetic brands

1. Use at least three contrasting made-up brands (for example local service, D2C product, regulated service). Label each `synthetic_test_fixture`. Never present a synthetic result as a client result, and never test inside a real client's workspace unless the user names it.
2. For each skill in scope, run `/skill-live-tester`. It ticks the Project bigbang checklist only when it saw the skill run.
3. **Judge each run independently.** `/skill-live-tester` runs the skill and then grades it in the same session, so it mostly agrees with itself. After each case, send the skill's SKILL.md path, the case inputs, the list of files written in that run, and the Layer 1 output to the **`skill-eval-judge`** agent (read-only, starts fresh; source: `agents/skill-eval-judge.md` in this skill's folder).
   - Claude Code: Agent tool, `subagent_type: skill-eval-judge`. If it is not installed, use a `general-purpose` agent with the full text of that file as its instructions and the same read-only limits.
   - No way to start an agent: do not judge it yourself. Mark the case `unjudged` in the report.
   - A judge `FAIL` keeps that skill's matrix cells off `pass`, whatever `/skill-live-tester` wrote. `INCONCLUSIVE` is listed as a gap. Never overrule the judge by re-judging; only a fix the judge then passes, or a human, clears it. The judge's `Case note` on a FAIL goes in the report as a regression case to re-run after the fix.
   - **Check the judge before trusting it.** If `docs/evals/judge-calibration.md` exists, first send the judge each case in it (skill outputs with one planted defect, such as an invented number, a dropped section or a placeholder where an input was missing, plus clean copies of the same outputs) and compare with the known verdict. It must FAIL every planted defect and PASS every clean copy. One miss: stop, report "judge not trusted" with the case it missed, and do not use its verdicts this run. File missing: run anyway and list "judge uncalibrated" as a gap.
   - **Golden cases.** `docs/evals/{skill}.md` holds a skill's fixed test cases, one block each: `id`, `inputs`, `withheld` (the input removed or broken, or none), `expected` (the behaviour in the SKILL.md's own words), `rubric` (one rule you can check, like "stops and names /altron-agent", never "is helpful"). Every file has at least one case where the skill must stop or ask, and one look-alike (two inputs that differ in one detail that changes the right answer). New cases come from the judge's Case notes, `/skill-live-tester` defects and `/calibrate` corrections. Pass the case id to the judge.
   - **Score history.** Record each judged golden case with `python -I "0 Pillars/harness-layer/scripts/golden_gate.py" record --skill S --case ID --overall PASS|FAIL|INCONCLUSIVE`. It appends one row to `docs/evals/history.md` with the date, skill, case id, Overall, a fingerprint of the whole skill folder and of the judge file. Results from two different judge versions are not compared.
   - **Regression gate (enforced, built 2026-11-21).** `/sync-skills` runs `golden_gate.py check <skill>` before copying a skill from D: to C:. A skill whose golden file has any case without a PASS for its current fingerprint and the current judge is held back (not copied; `-AllowHeld` overrides and is logged). Say this in the report in those words: "the skill edit since then does not go live until a fix passes that case again".
4. Test the failure paths on every brand, not only the happy one (the judge's E2 checks each one):
   - an input file is missing: the skill HALTs and says `/altron-agent`, it does not guess
   - evidence is stale or a figure has no source: it is left out, not invented
   - a connector or key is absent: the state is `pending_connector` or `blocked_connector`, not a fake success
   - an asset is rejected or fails QA: the post goes back, not forward
   - an approved file is edited afterwards: `/approval-queue` `check-release` refuses it
   - the queue is paused, or the post is already published: `check-release` refuses it
   - metrics are missing: `/performance-feedback` writes nothing rather than inventing a learning
5. Every external action (publish, send, spend, call) must stop at the `/harness-gate` card. In a test, show the card and record "approval not given". Never complete the action.

## Layer 3: Coverage matrix

For each branch in scope (poster, carousel, reel, story, video edit, publish, feedback, plus any other the scope adds), mark all seven boundaries:

| Boundary | Passes when |
|---|---|
| Input | the approved upstream files exist and are read |
| Skill | the exact skill for the branch is named and ran |
| Output | the file it writes exists, with the contract's name and keys |
| Handoff | the next skill read that file without a manual fix |
| Review | brand fit and QA (`/content-qa-gate`, `routine-runner` checks) ran |
| Execution | an authorised executor is connected, or the state is truthfully blocked |
| Feedback | real metrics for a real period came back and changed the next cycle |

Status per cell: `pass`, `partial`, `pending_connector`, `blocked_connector`, `not_ready`, `not_tested`. A missing boundary is never `pass`.

## Result

Overall: `pass`, `partial` or `incomplete`.
- `pass` needs every boundary of every in-scope branch at `pass`, including live Execution and Feedback.
- Execution or Feedback only simulated: at best `partial`. Say "not production-ready" in those words.

Report in chat: scope, Layer 1 counts, the matrix, and the three most important gaps with the skill to fix each. Save the matrix to `docs/validation-{scope}-{YYYY-MM-DD}.md` (docs folder at the skills root, D: only).

## Hard rules

1. Never publish, send, spend or call anyone while testing.
2. Never invent traffic, rankings, engagement or connector results. Unknown is `not_tested`.
3. Keep client data out of fixtures, and fixtures out of client folders.
4. Do not edit the skills under test. Report the gap; fixing is a separate step the user asks for.
