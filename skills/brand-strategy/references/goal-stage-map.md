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

For this client the inputs come from files, plus one market lookup for the customer count:

| Number | Where it may come from |
|---|---|
| Customers in the market | `discovery_intake.target_market`, `target_market_scope`, `target_country`, a figure the audit's Market Intelligence quotes, a figure the owner supplies, or the market lookup below |
| Average revenue per customer | `discovery_intake.avg_order_value`, audit `avg_sale`, `ltv` |
| Share that fits | price tier, service area and segments in Brand DNA, as sourced shares or labelled assumptions |
| Delivery limit | `discovery_intake.monthly_capacity` x `goals.deadline_months` |
| Realistic share | `current_clients_per_month`, the client's own Instagram baseline in the audit, `competitor_avg_followers`, `competitor_avg_engagement_rate` |
| The goal | `goals.target_metric`, `goals.target_value`, `goals.deadline_months`, `goals.goal_detail` (older intake without `target_metric`: `goals.target_customers_per_month`, read as customers) |

Market lookup *(owner, 2027-01-01)*, only when no file holds the customer count:
1. Search the web for a published count of the people or businesses in the client's customer group and area. Official sources first (for India: Udyam/MSME figures, census and survey releases). At most 4 searches, free tools only. Never put the client's name or private details in a search.
2. Read the number on a page, not in a search summary. Record the page address, its date, and what the count leaves out. A page that only republishes an official figure is allowed when the official page cannot be opened; say so. No readable page: `not available`.
3. Cut the count down with 2 or 3 filters taken from Brand DNA (who is excluded, who can afford it, who is ready). Use a published share where one exists. Otherwise give a low-to-high range labelled `assumption, not yet approved by the owner`, with one line of reasoning. Never give a guess as a single number.
4. Do not stop for approval. List the assumptions in the completion message. When the owner approves or changes one, write `approved by the owner, {date}`; a re-run keeps it.
5. SOM = the smallest of: SAM in customers; the delivery limit; SAM x a realistic share, only when that share has a source or the owner gave it. No delivery limit and no such share: SOM is `not available`, and the owner must supply the monthly capacity. Say which one is the limit (market or capacity).

Rules:
1. Every number carries its source (a file and key, or `owner-confirmed`). A number with no source is written `not available`, with the exact thing the owner must supply. Never estimate from memory; only SAM shares may be labelled assumptions. A gap does not stop the rest of the strategy.
2. Compare the goal with the SOM in the same unit, chosen by `goals.target_metric`. SOM in customers = SOM money / average revenue per customer. Say `inside`, `outside` or `cannot check`, with the reason:
   - `customers_per_month`: `target_value x deadline_months` against SOM in customers.
   - `leads_per_month`: a lead is not a customer. `target_value x deadline_months x lead-to-customer rate` against SOM in customers; the rate must come from a file or the owner. No rate: if the total leads already fit inside SOM in customers, say `inside`; otherwise `cannot check` and list the rate under Owner must supply. Never use `target_customers_per_month` here: for this metric it holds leads.
   - `accounts_won`: `target_value` is the total by the deadline, so do not multiply by months (unless the client said per month). Against SOM in customers.
   - `revenue_per_month`: `target_value x deadline_months` against SOM money.
   - `awareness`: `cannot check`. Followers and reach are not customers.
   - Target, SOM or a needed deadline missing: `cannot check`, naming what is missing.
3. Sanity flags from the guide (investor guidance, not Instagram data): SOM under 1% of TAM suggests the market is too competitive; SOM over 25% of SAM in 3-5 years suggests the plan is not realistic about competition and resources. For goal windows shorter than 3 years these are flags only. When capacity sets the SOM, say a low SOM comes from capacity, not from competition. Never block on them.
4. TAM and SAM describe the client's whole market. SOM is what Instagram can realistically deliver in the goal window. Do not present TAM as the goal.
