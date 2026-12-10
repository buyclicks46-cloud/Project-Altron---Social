---
name: employee-workforce-mapping
description: "Use when mapping AI employees to skills and workflows."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [employee-mapping, workforce, orchestration, eligibility, approvals]
    related_skills: [commercial-orchestration, intent-audit, sat-01, agent-system-lifecycle]
---

# Employee Workforce Mapping

## Overview

Create a verifiable employee registry and map employees to approved skills and workflow recipes without treating skills as exclusive possessions. The mapping distinguishes global workforce definitions from client-scoped employee profiles.

Management defines the global employee menu, approved capabilities, recipes, safety boundaries, and activation. A client may configure a client-scoped employee profile—name, approved responsibilities, eligible skills, and participation weights—within those boundaries.

## When to Use

Use when a workforce document is uploaded, a new employee roster must be mapped, a client needs configurable staff composition, or a workflow needs coverage analysis.

Do not activate employees, invent missing roles, or infer approval authority without an explicit management decision.

## Procedure

1. **Extract the source roster.** Read the authoritative workforce document. Normalize each employee to `employee_id`, `display_name`, `role`, `responsibility`, and phase. Record removed, absorbed, and ambiguous roles separately.
2. **Inventory capabilities.** Enumerate relevant approved skills, workflows, recipes, tools, and connectors. Do not assign the entire library automatically.
3. **Map eligibility.** For each employee, infer eligible workflows from the documented responsibility. Use `workflow_eligibility`; distinguish Phase 1 active routes from Phase 2 deferred routes.
4. **Map participation.** Use `participation_percentages` as workload/contribution weights. Percentages are not exclusive ownership and must be normalized by the orchestrator within each approved recipe.
5. **Map approvals.** Put side effects, sensitive changes, external communication, spending, publishing, deletion, and financial mutations under `requires_approval`. Do not silently execute them. `forbidden` means bypassing approval or policy, not asking the client/management for approval.
6. **Audit coverage.** Report missing owners, missing canonical skills, connector gaps, duplicate roles, stale names, unsupported workflows, and phase-boundary violations.
7. **Handover.** Mark the registry `draft_for_management_confirmation` until the source roster, ambiguous roles, and approval boundaries are confirmed. Activation is a separate state.

## Registry contract

```yaml
employee_id: simple_lowercase_name
client_scope: global|client_scoped
role: required
phase: phase_1|phase_2|phase_1_and_phase_2
workflow_eligibility: []
participation_percentages: {}
requires_approval: []
activation_status: draft|approved|active|paused|deferred
```

## Hotel architecture invariants

- Ingredients (skills) remain reusable and versioned.
- Recipes (workflow physics) remain fixed and ordered.
- Staff composition may be flexible within approved recipes.
- Client profiles may select approved capabilities and weights.
- No profile may add unapproved skills, reorder stages, remove approvals, or grant unrestricted permissions.
- Every handoff carries employee, skill, workflow, client, artifact, approval, and provenance versions.

## Verification checklist

- [ ] Source roster was extracted from the authoritative document.
- [ ] Simple IDs are unique and stable.
- [ ] Removed/absorbed roles are recorded.
- [ ] Every employee has responsibility and workflow eligibility.
- [ ] Participation weights are explicit and non-exclusive.
- [ ] Phase 1 and Phase 2 routes are separated.
- [ ] Approval actions are explicit.
- [ ] No employee or client profile bypasses policy or workflow physics.
- [ ] Coverage gaps and ambiguities are reported.
- [ ] Registry activation remains separate from mapping completion.

See `references/percentage-mapping-example.yaml` for a reusable example.
