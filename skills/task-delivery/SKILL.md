---
name: task-delivery
description: Use when delivering concise, verified Eligoo task results.
version: 1.0.0
author: Eligoo AI Labs
license: MIT
metadata:
  hermes:
    tags: [task-delivery, concise-communication, execution, verification, eligoo]
    related_skills: [commercial-orchestration, agent-system-lifecycle, intent-audit]
---

# operations platform Task Delivery

## Overview

This class-level skill governs how operations platform work is executed and reported across architecture, skill building, orchestration, audits, and production operations. It preserves the user's preference for direct, concise, tool-verified communication without weakening the requirement for complete work.

## When to Use

- Any substantive operations platform task with an execution result.
- Architecture, skill, orchestration, audit, deployment, or production-readiness work.
- Requests for lists, short answers, status updates, or decision summaries.
- Tasks where the user expects action rather than a plan.

## Delivery Protocol

1. Resolve the requested outcome and scope.
2. Identify protected ownership and approval boundaries.
3. Use the smallest appropriate workflow and avoid unrelated architecture churn.
4. Execute the requested action when tools can perform it.
5. Verify the artifact, state, or result with real tool output.
6. Report only the level of detail requested.
7. State blockers plainly; never replace missing evidence with plausible output.
8. End substantive work with one concise, task-grounded High-self advice note.

Each step is complete only when its result or blocker is evidenced.

## Brevity Rules

- If the user asks for a short answer, provide only the requested result.
- If the user asks for a list, use a list and avoid explanatory essays.
- If the user asks for names and short descriptions, give only names and short descriptions under a clear header.
- Do not repeat context the user already supplied.
- Do not narrate intentions without immediately acting.
- Do not describe unexecuted work as completed.
- Use tables only when they reduce reading effort.
- Expand detail only when needed for safety, an approval decision, a blocker, or verification.

## operations platform Reporting Shape

For completed work, prefer:

```text
Completed: <what changed>
Verified: <tool-confirmed result>
Path/state: <artifact or live state>
Blocked: <only if applicable>
```

For an audit, distinguish:

```text
Static result
Runtime result
Production readiness
Required next action
```

For architecture decisions, distinguish:

```text
Recommendation
Why
Boundary
Next action
```

## High-Self Advice

At the end of substantive work, add one brief note:

> **High-self advice:** <one respectful, actionable improvement grounded in this task>.

Advice must improve sequencing, scope, verification, communication, or risk control. It must not override an explicit user decision, invent spirituality, or become generic praise. When the user asks for a short answer, keep the advice to one sentence.

See `references/high-self-advice.md` for reusable examples and selection rules *(not bundled yet — if absent, choose from this SKILL.md and never invent the file's contents)*.

## Ownership and Safety

- Preserve user-authored skill logic unless the user explicitly requests a change.
- Do not modify protected or user-owned skills through autonomous maintenance.
- Keep management decisions with management.
- Treat client context as input, not permission to redesign employees or workflows.
- Report mock, draft, blocked, approved, and production states separately.
- External actions require the applicable durable approval and deterministic execution controls.

## Common Pitfalls

1. Giving a long explanation after the user requested a short list.
2. Listing broad related capabilities when the user asked for the exact current set.
3. Claiming a file, command, deployment, or audit succeeded without verification.
4. Continuing a stale task after the user corrected the scope.
5. Applying a global style preference by rewriting a protected domain workflow.
6. Giving high-self advice that is generic, judgmental, or longer than the requested result.
7. Hiding an unresolved dependency behind an optimistic completion statement.
8. Treating a validator rejection as permission to omit required body guidance; move detail into the body instead.

## Verification Checklist

- [ ] The response format matches the user's requested format and length.
- [ ] The requested action was executed when tooling allowed it.
- [ ] Completion claims are backed by actual tool output.
- [ ] Protected ownership and approval boundaries were preserved.
- [ ] No stale task was resumed after a scope correction.
- [ ] Blockers are explicit and not disguised as success.
- [ ] High-self advice is present when the task is substantive and remains concise.
