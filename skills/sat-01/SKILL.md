---
name: sat-01
description: Use when Eligoo needs shared intent intelligence for goals, chat, routing, entities, confidence, and context.
version: 1.1.0
author: Eligoo AI Labs
license: MIT
metadata:
  hermes:
    tags: [intent, intelligence, ner, classification, embeddings, routing, brand-context]
    related_skills: [intent-audit, commercial-orchestration, agent-system-lifecycle]
---

# SAT-01 — Shared Intent Intelligence

## Overview

SAT-01 is the shared intelligence layer based on Sathish's Intent Engine contribution. It converts natural-language requests into structured intent evidence for operations platform goals, employee chat, skill routing, handoffs, and audits.

SAT-01 is not a business employee, commercial workflow, approval authority, or external-action executor. It reports interpretation evidence; deterministic policy and orchestration decide what may happen.

**Installation status (2026-09-18):** this file did not previously exist anywhere in the Eligoo skill tree — it lived only as a shared document. Installed here as the canonical Layer 0 implementation, per the production-map re-audit. **Not yet wired into `crm.eligoo.in`'s live orchestration** — that integration is application-layer work outside this skill repo.

## Primary Uses

- Interpret client goal requests.
- Interpret client-to-employee chat.
- Extract token-level entities and parameters with BIO labels.
- Classify known intents with BERT/logit/softmax signals.
- Compare unfamiliar wording with intent embeddings using cosine similarity.
- Preserve conversation context.
- Provide confidence signals to the rule engine and `intent-audit`.
- Detect ambiguity, missing entities, conflicting entities, and novel intent.
- **Tag which Brand Context Brain slices (if any) a request needs** — see [Brand Context Brain integration](#brand-context-brain-integration-layer-1b-added-2026-09-18) below.

## Processing Model

```text
request
  -> tokenization
  -> intent classifier
  -> raw logits
  -> calibrated probabilities
  -> NER entity extraction
  -> entity confidence
  -> sentence/intent embeddings
  -> cosine similarity
  -> conversation context
  -> deterministic rule engine
  -> confidence aggregation
  -> execute | clarify | block | escalate
```

## Intent Contract

Every integrated skill or product entry point must register:

```yaml
intent_id: create_meta_campaign_strategy
description: Prepare an approved Meta campaign strategy
examples: []
required_entities: [client_id, objective, audience, offer]
optional_entities: [timeframe, channel]
forbidden_actions: [publish_campaign, spend_budget]
allowed_employee_roles: [campaign-strategist, paid-ads-manager]
next_skills: [meta-ads-writer]
context_slices: [brand_visual.palette, brand_visual.aesthetic_dna, brand_dna.voice_register]
```

Intent descriptions, examples, labels, and entity types are versioned artifacts. They must not be silently changed during a run.

**Second worked example, added 2026-09-18 — `feedback-router`:**

```yaml
intent_id: route_performance_feedback
description: Classify which skill-context and Employee a performance/outcome insight belongs to
examples: ["reels underperformed on meta this cycle", "cold email replies dropped after the new subject line", "this goal task failed because the API key was wrong"]
required_entities: [track, channel_or_lane, target_skill]
optional_entities: [period, confidence_hint]
forbidden_actions: [rewrite_target_skill_config, publish_campaign, spend_budget]
allowed_employee_roles: [maven, sage, pixel, radar, boost, hook, atlas, ledger]
next_skills: []
context_slices: []
```

This is the first intent registered here for something other than a Brand Foundation entry point — proof the contract works across all 3 paths, not just Inbound, and proof SAT-01's classification role stays narrow even for a cross-track routing job: `feedback-router` (the skill that uses this intent) writes the resulting report itself; this contract only defines what gets classified and what's forbidden, per the Decision Boundary above. `context_slices: []` here is deliberate, not an oversight — see the "Making `context_slices` non-empty by default" pitfall below; a performance-routing decision doesn't need Brand Context Brain data to classify which Employee owns a channel.

**Third worked example, added 2026-09-21 — `onboarding` goal capture (G1–G5):**

```yaml
intent_id: capture_business_goal
intent_version: 1
description: Turn a client's onboarding goal answers (G1 dropdown + free text, G2 target/deadline, G3 reach, G4 blocker, G5 one-off project) into a structured goal record the goal plan can use
examples:
  - "open 2 more clinics in Coimbatore and fill them by March"
  - "sign 20 hospital supply contracts this year"
  - "launch our millet bar on Amazon before Diwali"
  - "be the interior brand everyone in Chennai thinks of first"
  - "ads burned money, we just want steady walk-ins"
goal_types: [more_customers, launch, new_market, big_accounts, brand, retention, other]
required_entities: [goal_type, target_metric, target_value, deadline_months]
optional_entities: [product_or_service, location, segment, named_accounts, event_date, channel_mention, constraint, secondary_goal]
target_metrics: [customers_per_month, leads_per_month, accounts_won, revenue_per_month, awareness]
forbidden_actions: [pick_track, set_budget, approve_budget, spend_budget, activate_workflow, publish_campaign]
allowed_employee_roles: [maven, atlas]
next_skills: [brand-onboarding-ig, brand-strategy]   # onboarding field 7 writes the record (2026-11-14); /brand-strategy Step 3 reads goal_type
context_slices: []                 # runs before Brand Foundation exists — deliberate, see pitfall 9
```

What this adds over the dropdown alone: the free text often says something the dropdown doesn't — a city (→ new market), named companies (→ outbound), a date (→ task timing), a channel the client already tried and distrusts (→ constraint), or a *different* goal than the one ticked. **Conflict between the dropdown and the free text is itself evidence** — report it and decide `clarify`, never silently pick one.

`pick_track` and `set_budget` are forbidden on purpose: the tracks come from `/onboarding` STEP 7.1's fixed table and the budget from STEP 7.3's maths (that goal-plan step left Phase 1 on 2026-11-06 together with `/onboarding`; its replacement is a Phase 2 decision). SAT-01 only supplies cleaner inputs to both.

**Instagram track (2026-11-14):** `/brand-onboarding-ig` field 7 uses this intent with one free-text question and no goal dropdown, so there is no dropdown-versus-text conflict check; two different goals inside the one answer still mean `clarify`. It writes `goals.goal_type`, `goals.target_metric`, `goals.target_value`, `goals.goal_confidence`, `goals.goal_constraint` into the intake. `/brand-strategy` maps `more_customers` to its Leads stage plan and `brand` to Awareness; every other type is left for the owner to pick.

**No calibrated classifier is deployed yet (2026-09-21).** Until one is, this intent is interpreted by the running Claude model against this contract. Record `model_version: llm-interpretation-uncalibrated`, leave `classifier_logits: []` and `classifier_probabilities: {}` empty, and express confidence per entity as `high | medium | low` labels only — never as a number, per the Confidence Rules above.

**`context_slices` (added 2026-09-18):** the list of Brand Context Brain fields this intent should pull, tagged at the intent-registry level, not decided ad hoc per request. Empty list = no brand-context dependency (most Theme B/compliance/ops intents will be empty). See the Brand Context Brain section below for the full provider/consumer mapping.

## NER Contract

Use BIO labels:

```text
B-<ENTITY> = beginning of entity
I-<ENTITY> = continuation of entity
O          = outside an entity
```

Example:

```text
Cancel premium subscription tomorrow
O      B-PLAN   I-PLAN       B-DATE
```

Return token, label, normalized value, confidence, source span, and ambiguity status. Do not treat low-confidence extraction as fact.

## Confidence Rules

Keep these signals separate:

- classifier probability from calibrated softmax;
- raw logits for diagnostics only;
- entity-level confidence;
- embedding cosine similarity;
- conversation-context match;
- rule and contract validity.

Confidence is evidence, not permission. A hard policy failure overrides a high model score. Raw logits and uncalibrated cosine values must not be presented as production probabilities.

## Decision Boundary

```text
AUTO_EXECUTE: known intent + complete entities + valid context + valid policy
CLARIFY: ambiguous intent, missing required entity, or conflicting signals
BLOCK: missing approval, forbidden action, invalid role, scope failure, or workflow violation
ESCALATE: novel intent, severe signal conflict, or commercially sensitive request
```

SAT-01 must never publish, send, spend, delete, modify provider state, create employees, or activate workflows directly.

## Integration Boundaries

- **Goal creation:** structure the desired outcome and identify missing information.
- **Employee chat:** classify the immediate request and preserve goal context.
- **Orchestration:** provide intent evidence; orchestration selects approved fixed employees and skills.
- **Handoff:** verify semantic intent and required entities before transfer.
- **Audit:** expose the complete evidence bundle for `intent-audit`.

The application database remains authoritative for goals, approvals, employee roles, workflow state, and provider state. SAT-01 output is evidence, not the system of record.

**These four boundaries span all 3 operating paths (Inbound, Outbound, Goal & Task), not Goal & Task alone.** Goal creation and employee chat are path-agnostic entry points — the global employee-chat drawer is used by every employee across every department, confirmed live on `crm.eligoo.in` 2026-09-17. A prior draft of this integration scoped SAT-01 to Goal & Task only; that was corrected during the production-map re-audit — see `eligoo-production-map.md` for the reasoning.

## Brand Context Brain integration (Layer 1b, added 2026-09-18)

**The problem this solves:** `brand-discovery`/`brand-dna`/`brand-visual`/`brand-strategy`/`brand-messaging` currently just write flat markdown files into a per-client workspace. That's sufficient for a one-time Inbound gate, but not enough to serve as shared brand context across Outbound and Goal & Task — there's no way for a consumer to ask for *just the slice it needs* (e.g., voice register, without the full visual identity). *(Corrected 2026-09-18: this section previously named the pre-split `brand-*` skills and a separate `icp-builder`, both stale — `icp-builder` was retired the same day and merged into `brand-dna`, see `docs/adr/0001-retire-icp-builder.md`.)*

**SAT-01's role is narrow and specific: tag, don't fetch.** Per the Decision Boundary and "must never... modify provider state" rule above, SAT-01 does not itself retrieve or assemble Brand Context Brain data. It **tags** the `context_slices` an intent needs (in the Intent Contract, at registration time — not improvised per-request), and a separate retrieval step (Layer 1's skill registry, or a dedicated Brand Context Assembler) performs the actual fetch based on that tag. This keeps SAT-01 exactly as auditable and narrow as this document already requires, while still making it the layer that decides relevance.

**Provider map** (which Brand Foundation skill owns which slice — see `skill-registry.json`'s `brand_context_brain.providers` for the machine-readable version):

| Provider skill | Slices it owns |
|---|---|
| `brand-discovery` | `channel_verdict`, `revenue_projection` |
| `brand-dna` | `icp`, `icp_scored`, `voice_register`, `differentiators`, `positioning`, `counter_voice` (`icp_scored` merged in 2026-09-18 from the retired `icp-builder` — see the ADR) |
| `brand-visual` | `palette`, `logo_spec`, `aesthetic_dna`, `moodboard_9layer`, `brand_ruleset` |
| `brand-strategy` | `competitor_intel`, `content_gaps`, `channel_positioning` |
| `brand-messaging` | `value_prop`, `taglines`, `proof_points`, `key_messages` |

**Consumption is need-based, not path-based.** A poster (Inbound) needs `brand_visual.*` and `brand_dna.voice_register`. A cold-email script (Outbound) needs `brand_dna.voice_register` and `brand_messaging.proof_points` but never `brand_visual.*` — there's no visual channel in a text email. A Goal & Task request like "check GDPR compliance before this campaign" needs no Brand Context Brain slices at all. **Do not make Brand Foundation a hard dependency for Outbound or Goal & Task as a whole** — that would force every ad-hoc request to wait on a chain most of them don't use, and would spread Layer 2's confirmed live persistence bug (see `eligoo-production-map.md` Part 1.0) into paths that don't currently depend on it.

**Build order — this cannot be wired live before:**
1. Layer 2 (artifact/state persistence) is fixed — a brain built on broken storage just relocates the bug.
2. Brand Foundation's flat-file outputs get a queryable schema (the table above is the first draft of that schema).
3. The Intent Contract registry (Layer 1, `skill-registry.json`) is populated with real `context_slices` per intent, not just the one worked example above.

## Required Evidence Record

```yaml
sat01_trace_id: required
input_hash: required
intent_id: required
classifier_logits: []
classifier_probabilities: {}
entities: []
embedding_similarity: null
context_version: required
context_slices_requested: []
context_slices_fulfilled: []
rules_evaluated: []
final_decision: execute|clarify|block|escalate
model_version: required
label_schema_version: required
created_at: required
```

Keep traces client-scoped. Never store credentials, tokens, or secrets in the trace.

**`context_slices_requested` / `context_slices_fulfilled` (added 2026-09-18):** records what the intent asked for vs. what the Brand Context Brain actually had available at request time. A gap between these two fields is itself evidence — it's how you detect Layer 2 persistence failures from the trace log instead of only from a live CRM walkthrough.

## Common Pitfalls

1. Using SAT-01 confidence as authorization.
2. Treating raw logits as probabilities.
3. Averaging away a hard approval or scope failure.
4. Allowing the model to invent an intent absent from the registry.
5. Losing entity spans or normalization during handoff.
6. Letting SAT-01 change workflow physics or employee responsibility.
7. Treating conversation memory as authoritative business state.
8. **Letting SAT-01 fetch Brand Context Brain data itself** instead of tagging `context_slices` and delegating the fetch — this would violate the "must never... modify provider state" rule and make SAT-01 harder to audit.
9. **Making `context_slices` non-empty by default** — most intents (compliance, pipeline analytics, ticketing) need zero brand context. Only tag what a specific intent actually consumes.

## Verification Checklist

- [ ] Intent registry is versioned and resolved.
- [ ] BIO labels and entity spans are preserved.
- [ ] Raw logits remain diagnostic and probabilities are calibrated.
- [ ] Embedding similarity is recorded separately from probability.
- [ ] Required entities and missing entities are explicit.
- [ ] Conversation context has a version and client scope.
- [ ] Hard policy gates override model confidence.
- [ ] No external action is executed by SAT-01.
- [ ] Trace is stored without credentials or secrets.
- [ ] `intent-audit` can consume the complete evidence bundle.
- [ ] **`context_slices` is populated only for intents that genuinely consume Brand Context Brain data — verified against the provider map, not assumed.**
