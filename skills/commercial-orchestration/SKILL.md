---
name: commercial-orchestration
description: Use to route client work to fixed employees and task skills.
version: 1.0.3
author: Eligoo AI Labs
license: MIT
metadata:
  hermes:
    tags: [commercial-orchestration, employee-roles, skill-routing, handoffs, control-loop]
    related_skills: [brand-discovery, feedback-router, agent-system-lifecycle, agentic-business-control-planes]
---

# operations platform Commercial Orchestration 1.0

## Purpose

This layer sits above the original skills and below the business goal. It selects an approved commercial workflow from a management-defined menu of fixed operations platform employees and original skills.

## Ownership Boundary

This protocol governs the skill and internal-stage lifecycle only:

- create original skills and stage contracts;
- run skills in isolation;
- test full workflows and declared fast paths;
- validate inputs, outputs, evidence, handoffs, and gates;
- version, document, and maintain the skill library.

AI employee identity, role, responsibility, commercial ownership, and team composition are management-owned decisions. `@sksatz` and `@adhithyan_c_m` design and approve those employee definitions. This skill must not invent, rename, re-scope, or activate an employee role.

The employee roster shown below is a reference to the management-owned catalog, not an instruction for this skill to create or redesign employees.

```text
onboarding context
    ↓
fixed employee roster
    ↓
commercial orchestration
    ↓
selected skill for the current task
    ↓
validated artifact and handoff
```

An employee is a reusable workforce identity with a role, responsibilities, and configurable participation across approved skills and workflows. Management defines the global employee menu and safety boundaries. A client may create or configure a client-scoped employee profile from approved skills, recipes, tools, and permissions; it may not rewrite workflow physics, remove approvals, or grant unrestricted access.

New employees, new responsibilities, and new menu workflows are management-controlled product changes. They require design review, versioning, deterministic fixtures, approval, and activation; they are never generated from a client request during execution.

## Boundary with conductor

Both skills sit with Atlas and both hand work on, so keep them apart:

- **This skill decides who does an ad-hoc goal task.** It picks the fixed employee and the smallest approved skill, enforces the handoff contract and approvals, and owns the client-context package.
- **`/altron-agent` walks the fixed production map for one brand.** It checks the brand's files on disk, starts the skill the map names in map order, and stops at checkpoints. It never picks an employee or invents a route.
- **When the task is "run / continue the pipeline" or "what's next for this brand"**, hand it to `/altron-agent` and do not run the stages here. **When a goal-plan task needs an employee or skill chosen**, that choice is made here, never by the conductor.
- Neither skill reorders the other's work: this one never changes the map order, and the conductor never changes an employee's allowed skills.

## Non-Negotiable Distinction

```text
Employee identity = who the employee is
Employee responsibility = what the employee owns
Skill = how one task is performed
Client context = which facts and objectives apply
Task route = what this employee does now
```

Do not encode a client name into an employee identity. A client-specific employee name is invalid.

Valid example:

```yaml
employee_role: hook
client_id: client-example
objective: improve qualified follow-up
active_skill: sales-follow-up
```

## Fixed Employee Catalog

**Corrected 2026-09-18 (the owner, on restoring this skill from `retired/`):** this catalog originally listed 18 generic role titles (`growth-manager`, `brand-strategist`, etc.) that predate and conflict with the named-persona roster used everywhere else in the current architecture (`Project bigbang/visual/eligoo-production-map.md`, `Project bigbang/system/CONTEXT.md`, `feedback-router`). The named roster is authoritative. The table below folds the old generic titles into it so nothing in this file's examples silently drifts back to the wrong names.

Use the existing global employee roster and its management-approved responsibilities. This orchestration layer does not add, rename, clone, or reconfigure employees per client.

| Employee | Owns | Old generic title(s) this replaces |
|---|---|---|
| `maven` | Brand Foundation (`onboarding` → `brand-messaging` chain, incl. ICP since the 2026-09-18 `icp-builder` merge) | `brand-strategist`, `market-analyst`, `icp-strategist` |
| `sage` + `pixel` | Organic social (IG/FB Organic, LinkedIn Organic) | `content-strategist`, `social-media-manager` — and jointly with `boost` on cross-channel creative: `copywriter`, `creative-director`, `media-generator` |
| `radar` | Blog/SEO; also part of Outbound | `seo-agent` |
| `boost` | Google Ads, Meta Ads, LinkedIn Ads | `paid-ads-manager` — and jointly with `sage`/`pixel` on cross-channel creative (see above) |
| `hook` | Outbound (with `radar`); also owns the merged Email Marketing lane | `prospector`, `lead-researcher`, `outreach-writer`, `reply-agent`, and `lead-qualifier` (shared with the Track 1 back-half's own Qualified/Disqualified step, which has no single named owner today) |
| `atlas` | Goal & Task | `growth-manager`, `campaign-strategist` |
| `ledger` | Measure & Handoff | `revenue-analyst` — exact match already documented elsewhere (`eligoo-production-map.md` Theme B #9: "Ledger's revenue-analyst role has no methodology behind it yet") |

**Genuinely cross-cutting roles** (`copywriter`, `creative-director`, `media-generator`) don't collapse cleanly onto one Employee — allocate per the specific skill actually producing the artifact (e.g. a Meta creative brief is `boost`'s `meta-creative`; an Instagram carousel is `sage`+`pixel`'s `senior-carousel-designer`), not a standing role assignment.

## Skill Assignment Rules

Skills are management-defined ingredients. Their ownership, permitted employees, core workflow, and approved fast paths are controlled in the system catalog. The runtime may select among approved menu routes, but may not assign arbitrary skills to an employee.

## Workflow Physics Invariant

The original skill's core workflow is the causal structure of the capability. It is not a suggestion, a presentation order, or a client-configurable recipe.

Commercial orchestration and management may:

- select whether an approved skill workflow is needed;
- select an approved complete workflow variant;
- provide the onboarding-derived context;
- connect one skill's validated output to another skill's declared input;
- pause, resume, or re-enter at a declared recovery point;
- use a fast path only when the original skill explicitly defines it.

Commercial orchestration and management may not:

- reorder mandatory stages inside an original skill;
- remove a dependency because it appears commercially inconvenient;
- enter in the middle of a workflow without a declared entry contract;
- treat an intermediate artifact as a final approved output;
- replace a required validation or approval gate;
- silently merge two stages with different ownership or evidence requirements.

Example:

```text
Brand Foundation internal physics:
  brand-discovery → brand-dna → brand-visual → brand-strategy → brand-messaging
```

The commercial layer may decide to invoke Brand Foundation before SEO or lead generation. It may not run `brand-strategy` before `brand-dna`, skip `brand-visual` when it is a required stage, or ask SEO to consume an unapproved intermediate artifact.

The commercial layer composes complete dishes and connects their validated outputs. It does not rewrite the physics of an individual dish.

```yaml
employee_role: hook
allowed_skills:
  - sales-cold-email
  - sales-dm
  - sales-follow-up
  - sales-sis-pitch
current_task:
  skill: sales-follow-up
  load_mode: fast_path
```

The runtime loads:

```text
shared governance core
+ one task skill
+ required client-context artifacts
```

The `allowed_skills` list is a policy-bounded capability pool. It may be selected or weighted for a client-scoped employee profile only from the approved library; it must not load every skill automatically, add unapproved skills, or bypass stage dependencies.

## Task Routing

1. Resolve the authenticated workspace and client context.
2. Select an existing fixed employee role.
3. Identify the commercial task.
4. Select the smallest management-approved skill route that can complete it.
5. Check skill preconditions and approved context versions.
6. Run the skill in full mode or an explicitly declared fast path.
7. Validate the output contract.
8. Save the artifact with employee role, skill version, source versions, and approval state.
9. Create a typed handoff to the next fixed employee when required.

Completion criterion: every run identifies one fixed employee role, one current task, one selected skill, and one validated output.

## Full Mode and Fast Path

### Full mode

Use when required context is missing, stale, contradictory, or unapproved. The original skill's complete workflow runs.

### Fast path

Use only when the original skill declares the preconditions. A fast path may skip repeated discovery, but never skips governance, evidence checks, approvals, or validation.

```yaml
load_mode: fast_path
preconditions:
  - approved_client_context
  - approved_offer_context
  - valid_buyer_profile
  - source_conversation_present
skipped:
  - duplicate_onboarding
still_required:
  - claim_validation
  - client_scope_validation
  - approval_before_external_send
```

## Client Context Package

Onboarding is the source of the client context. Store it separately from employee identity:

```yaml
client_context_version: required
client_id: required
brand_slug: required
business_context: {}
offer_context: {}
buyer_profile: {}
marketing_goal: required
sales_motion: {}
approved_claims: []
pending_evidence: []
channel_context: {}
constraints: []
approval_status: draft|review|approved|superseded
```

Employees consume this package; they do not silently rewrite it. A proposed change creates a new context version and approval task.

## Example: Bizzoppo Interiors

Create a client-scoped employee profile only from the approved skill and workflow library. The client may choose the profile name, participation weights, and approved responsibilities; it may not compose a new recipe, reorder stages, grant forbidden permissions, or remove approval gates.

```text
Bizzoppo client context
    ↓
ledger: identifies proposal-stage leads and next actions
    ↓
hook: drafts the follow-up using the approved offer and proof
    ↓
hook: handles the prospect response or objection
    ↓
atlas: reviews the result and next commercial action
```

Global employees remain management-defined. Client-scoped employee profiles may be named and configured for that client, but they must reference approved skills, workflows, tools, and permissions. Client customization changes staffing composition and participation weights, not the underlying recipe physics or control boundaries.

## Open and Closed Loops

### Open commercial loop

The router may:

- select the employee best suited to the task;
- reuse approved artifacts;
- choose an allowed fast path;
- pause an incomplete branch;
- request missing evidence;
- route the output to another fixed employee.

The open loop selects a dish from the management-approved menu; it may not invent one.

### Closed control loop

The control plane must:

- validate workspace and client scope;
- verify skill preconditions;
- validate context and artifact versions;
- require approval before external action;
- record employee role and skill provenance;
- verify the result;
- record feedback and re-entry state;
- preserve rollback and supersession history.

```text
employee proposal
    → deterministic validation
    → human approval where required
    → approved executor
    → verification
    → recorded outcome
    → feedback to the next task
```

## Context-Drift Controls

- Never place the entire skill library in every employee prompt.
- Load only the shared core, selected skill, and required context slice.
- Keep client facts in versioned artifacts, not hidden conversation memory.
- Keep employee identity immutable.
- Keep skill instructions immutable during a run.
- Pass handoffs through typed contracts rather than prose-only summaries.
- Start a new task context for unrelated work.
- Mark missing or stale inputs as `pending`; never fill them with plausible guesses.

## Handoff Contract

```yaml
client_id: required
brand_slug: required
employee_role: required
employee_role_version: required
skill_name: required
skill_version: required
client_context_version: required
input_artifacts: []
output_artifacts: []
approval_status: draft|review|approved|blocked|superseded
external_action: none|proposed|approved|executed|blocked
next_employee_role: null
next_skill: null
provenance: {}
```

## Verification Checklist

- [ ] The employee is an existing fixed role.
- [ ] No client name appears in the employee identity.
- [ ] The client context came from onboarding or an approved versioned update.
- [ ] Only the required task skill was loaded.
- [ ] Fast-path use is explicitly permitted by the skill.
- [ ] Required approvals and evidence gates remain active.
- [ ] Handoff contains role, skill, client-context, and artifact versions.
- [ ] No external action occurred without approval.
- [ ] No original skill workflow was silently rewritten.
- [ ] Output is stored in the client-isolated profile.
