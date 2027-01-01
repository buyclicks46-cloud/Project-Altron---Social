# Channel-audit template — copied from `/brand-discovery` Step 6 (2026-10-13)

`/brand-dna` parses the audit literally: it looks for the `## Downstream Data` and `## Brand DNA Handoff` headings and the key names below. Do not rename, reorder-by-meaning, or "improve" any key. If `/brand-discovery`'s Step 6 changes, re-copy this file.

Source of truth: `_claude-workflow/brand-discovery/SKILL.md`, lines ~801–889 (Step 6) and ~36–58 of `brand-dna/SKILL.md` (the parser).

## File skeleton (headings in this order)

```
# Channel Audit — {Brand Name}
## Business & Buyer                 (Slide 1)
## Market Intelligence              (Slide 2 — here: Competitor Landscape + Market Signal only)
## Channel Signal                   (Slide 3 — here: locked Instagram organic, one paragraph)
## Brand DNA Handoff                (parsed by /brand-dna)
## Downstream Data                  (parsed by /brand-dna, /content-strategy)
```
Slides 4–5 (Revenue Opportunity, Three-Scenario ROI) are **not written** in Booster Phase 1 — no ad spend exists.

## `## Brand DNA Handoff` — field labels (exact)

- Brand Name, Slug, Website, Location, Industry Category, Services, Business Type, Description
- Monthly Capacity, Current Clients, Avg Sale, Repeat Business, LTV, Revenue Gap
- Leading / Secondary / Weak channel signal, and `lead_source`
- Named competitor deep profiles — one block per competitor: handle/domain, bio, audience size, active ads/posts-per-week, top content types, top hooks, messaging tone, primary CTA, topics owned, weakness
- Market signal: market size, growth %, cited stats
- Persona / Offer / Differentiator / Positioning hypotheses (A/B/C each)

brand-dna reads these four groups: **Business Context** (brand name, location, industry, services, description) · **Client Snapshot** (capacity, avg sale, LTV, revenue gap) · **Channel Signal** · **Pre-filled Brand DNA Inputs** (persona, offer, differentiator, positioning hypotheses).

Fields the Booster form does not collect (Revenue Gap, Meta/Google/LinkedIn CPL, scrape raw signals, Organic Social Opportunity Score, SEO Lead Estimate, Email Viability) are written as `Not collected in Booster Phase 1` in prose — never as `0` and never estimated.

## `## Downstream Data` — YAML keys (exact names, this order)

```yaml
primary_channel:
secondary_channel:
lead_source:
do_not_use:
channel_decision_status:
is_subscription:
business_category:
currency:
avg_sale:
ltv:
current_clients_per_month:
monthly_capacity:
revenue_gap_monthly:
target_market_scope:
target_country:
target_country_iso:
adjacent_signals:
named_competitors:
market_signal:
competitor_intel_status:
content_format:
```

### Value rules for Booster

| Key | Discovery's rule | Booster value |
|---|---|---|
| `primary_channel` | `{platform}` from the 6-platform universe | `Organic Social` — literal. Other skills (brand-strategy's lead-source re-derivation) match this exact name. Instagram-ness lives in `channel.locked` in the intake JSON and in `adjacent_signals`. |
| `secondary_channel` | `{platform}` | `none` — Phase 1 evaluates no other channel. (Verify in live test that brand-dna's prose tolerates it.) |
| `lead_source` | Organic Social / Email → `Community / Content` | `Community / Content` — must match brand-dna's Lead Source Adaptation table exactly |
| `do_not_use` | `{platform}` | `none` |
| `channel_decision_status` | `directional_only` | `locked` |
| `is_subscription` | true/false | from form |
| `business_category` | category label | closest of: Fitness / Yoga / Wellness · Education / Coaching · B2B SaaS / Consulting · Legal Services · Real Estate · E-commerce / D2C · Local Services B2C · Healthcare / Clinic · Manufacturing / Industrial B2B; otherwise the plain-language category |
| `currency` | `INR` | `INR` |
| `avg_sale` | INR | from form |
| `ltv` | A → ×2.5 · B → ×1.5 · C → ×1.1 of avg_sale | same multipliers |
| `current_clients_per_month` | count | from form |
| `monthly_capacity` | count | from form; `null` when the client is not sure (prose: `Not known by the client`) |
| `revenue_gap_monthly` | INR | `null` |
| `target_market_scope` / `target_country` / `target_country_iso` | from intake | from form (scope + main country + 2-letter ISO) |
| `adjacent_signals` | list | `[]` unless the business input makes one obvious |
| `named_competitors` | `[{name1}, …]` | the 3–5 confirmed handles, `@`-prefixed |
| `market_signal` | one-line summary | one line, or `unverified — no public figure found` |
| `competitor_intel_status` | `complete` | `complete` if every competitor profile was read; `partial` otherwise |
| `content_format` | derived from leading signal | derived from competitors' dominant format mix (e.g. `Reels-led, carousel secondary`); `unverified` if no profile was readable |

### Keys added by Booster (extra keys are safe — parsers read by name)

```yaml
source: brand-onboarding-ig        # label only; downstream gates check the audit's contents, not this
organic_platform: instagram
```

### Keys deliberately NOT written (paid-channel maths; forbidden in Phase 1)

`monthly_ad_budget`, `gross_margin_pct`, `max_affordable_cac`, `paid_affordable`, `price_tier`, `market_profile`, `fx_rate_used`, `growth_motion`, `lead_urgency`, `contact_list_size`, all `*_cpl_*`, `cpl_source`, `meta_active_ads`, `google_*`, `linkedin_*`, `paid_*_pct`, `organic_search_pct`, `direct_email_pct`, `competitor_avg_*`, `competitor_urls`, `organic_social_opportunity_score`, `seo_monthly_lead_estimate`, `email_viability`.
