# Scheduled-task prompt (one per client)

Create one scheduled task per client, monthly, on the client's `cadence.run_day`, in the Claude Code desktop app's scheduled tasks. The task prompt is exactly the text below with `{brand}` and `{workspace}` filled in. It contains no secret: keys are read from the workspace `.env` by the scripts.

```
Run the monthly content routine for {brand}. Workspace: {workspace}

Use the routine-runner skill and follow its runbook exactly, steps 1-9.
- Start with preflight. If it is BLOCKED, write the reason to 04-delivery/REVIEW/STATUS.json, notify me, and stop.
- If the spend gate says NEEDS_APPROVAL, write the request into the review folder, notify me, and stop. Do not render until I reply.
- Never publish or post anything. Never edit _system/routine.json. Never print a key.
- Finish with review_pack.py, then send me a push notification with the state and the review folder path.
- If anything unexpected happens, stop and tell me what happened instead of working around it.
```

## Which model to pick for the task (added 2026-11-13)

The scheduled task has its own model setting; the session model does not carry over.

| Work in the run | Who does it | Model |
|---|---|---|
| Preflight, spend gate, finish scripts, QA checks, review pack, notification | Scripts; Claude only starts them and reads the result | Sonnet 5.5 is enough |
| Steps 3 and 4: the month's copy and the designers' briefs | Claude, creative judgment | Sonnet 5.5 to start; switch the task to Opus 5.5 if the first run's copy or briefs read weaker than an interactive Opus run |
| Content-verifier and visual-checker checks (step 8) | Separate agents, each with its own `model: sonnet` line | Fixed by the agent file; not affected by the task's model |
| Rendering itself (images, clips, voice) | fal.ai models and ffmpeg, not Claude | The task's model changes nothing here |

Not in this run: building motion graphics (Remotion or Hyperframes code, the per-reel edit plan, scene picks) and the brand foundation. Both are interactive and judgment-heavy: run them in an Opus 5.5 session (`/model opus`), not from this task.

Compare, do not assume: after the first scheduled run, read RUN-REPORT.md and the copy next to an Opus run of the same month before settling on Sonnet.

Rules for whoever creates the task:
- Set the task's model as above before saving it.
- The computer must be on and Claude Code running at the scheduled time (it is a local task).
- Pre-approve the tools the runbook uses (Bash for the scripts, Read/Write for files, Agent for the content-verifier and visual-checker checks in step 8). An unattended run stops at any permission prompt.
- Do not put keys, tokens or client passwords in the prompt.
- Run the first one manually ("run now") and read RUN-REPORT.md before trusting the schedule.
