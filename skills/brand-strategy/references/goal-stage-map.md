# Goal to stage map, and how to size a goal

## Part A: the three stages

| Stage | Audience state (IG-1) | Job of the stage | Signal that someone moved on (IG-9, inferred) |
|---|---|---|---|
| S1 Awareness | does not know the problem, or knows it but not the brand | be seen by the right strangers | a non-follower reached; a profile visit; a follow |
| S2 Consideration and trust | knows the problem, is weighing "why you" | prove why this brand, with real evidence | saves, shares, replies, story replies, repeat views |
| S3 Conversion | ready, needs a low-friction next step | make the action easy and safe | an enquiry: DM, WhatsApp click, form, booking |

Every stage must be possible before the next one pays off. A goal decides which stage carries the weight, not which stages exist.

## Part B: goal type to stage emphasis

The goal type comes from the intake's `goals.goal_type`, written by `/brand-onboarding-ig` through `/sat-01` (`more_customers` = Leads row, `brand` = Awareness row). Only an older intake without it is classified from `goals.primary_goal`. Emphasis is `primary` (the stage most likely to decide the result), `supporting` (must work, but is not the bottleneck) or `light` (keep alive, do not invest).

| Goal type | S1 Awareness | S2 Consideration and trust | S3 Conversion | Note |
|---|---|---|---|---|
| Leads (enquiries, DMs, WhatsApp, bookings asked for) | supporting | primary | supporting | Leads only come after trust. Strangers do not enquire. |
| Awareness (reach, followers, being known) | primary | supporting | light | Keep S2 alive so the new audience stays. |

Goal types not in this table (sales, retention, authority, others) are not defined yet. They will be added when the owner's intent-engine skill arrives. Until then: show the two closest rows in one line, let the owner pick, and record the choice as `goal_type_source: owner-picked`. Never invent a row.

## Part C: sizing the goal (TAM, SAM, SOM)

Method from the owner's TAM/SAM/SOM guide (2026-11-14):
- TAM = total number of potential customers in the market x average revenue per customer.
- SAM = TAM x the share that fits the client's offer and reach (area, price tier, customer segment, channel, capacity).
- SOM = SAM x a realistic market share in the goal's time window, based on competitors, the client's advantages, capacity and growth rate.

For this client the inputs come only from files:

| Number | Where it may come from |
|---|---|
| Customers in the market | `discovery_intake.target_market`, `target_market_scope`, `target_country`, a figure the audit's Market Intelligence quotes, or a figure the owner supplies |
| Average revenue per customer | `discovery_intake.avg_order_value`, audit `avg_sale`, `ltv` |
| Share that fits | price tier, service area and segments in Brand DNA; `discovery_intake.monthly_capacity` |
| Realistic share | `current_clients_per_month`, the client's own Instagram baseline in the audit, `competitor_avg_followers`, `competitor_avg_engagement_rate` |
| The goal | `goals.target_customers_per_month`, `goals.deadline_months`, `goals.goal_detail` |

Rules:
1. Every number carries its source (a file and key, or `owner-confirmed`). A number with no source is written `not available`, with the exact thing the owner must supply. Never estimate from memory. A gap does not stop the rest of the strategy.
2. Compare the goal with the SOM: is `target_customers_per_month x deadline_months` inside the SOM? Say `inside`, `outside` or `cannot check`.
3. Sanity flags from the guide (investor guidance, not Instagram data): SOM under 1% of TAM suggests the market is too competitive; SOM over 25% of SAM in 3-5 years suggests the plan is not realistic about competition and resources. For goal windows shorter than 3 years these are flags only. Never block on them.
4. TAM and SAM describe the client's whole market. SOM is what Instagram can realistically deliver in the goal window. Do not present TAM as the goal.
