# Scrape Provider — Plan

*2026-09-21 · status: **Phase 0 built** (fixture-tested, no live Apify run yet) · Phases 1–4 planned*

Replace Eligoo's hard-wired Apify dependency with a **provider-agnostic scrape layer** on our own server, using four open-source tools, and use it to fix the pipeline steps that currently guess or stay generic.

Tools: [Scrapling](https://github.com/D4Vinci/Scrapling) · [Agent Reach](https://github.com/Panniantong/Agent-Reach) · [Crawlee](https://github.com/apify/crawlee) (use **crawlee-python** — the rest of our stack is Python) · [ScrapeGraphAI](https://github.com/ScrapeGraphAI/Scrapegraph-ai). All MIT / Apache-2.0.

---

## 1. Why — findings from the 3-track analysis

| Where | Today | Problem | Needs scraper? |
|---|---|---|---|
| **R0 Brand Foundation** — `brand-discovery` | ~12 hard-named Apify actors (Step 2.6, Phases A + B) | Every competitor fact in the system comes from here; locked to one vendor, per-run Apify cost | **Yes — the hub** |
| **I1** `content-strategy` | Reads Discovery's competitor profiles | "Outlier-first benchmarking" needs **per-post** reach/engagement; Discovery only has profile-level IG data | **Yes** |
| **I7** `meta-competitor` | "Research each competitor's active ads in the Meta Ad Library" | **No fetch tool at all** — the model is guessing | **Yes — biggest gap** |
| **I6** `google-ads-copy` | Discovery's data | Could use competitor RSA copy from Google Ads Transparency | Helpful (reuse Discovery) |
| **I4** `linkedin-skills` | Apify `fetch_post` | Vendor lock only | Swap adapter |
| **I5** SEO | Free APIs + optional DataForSEO | Covered | No |
| **O1** `b2b-lead-research-and-outreach` | Apify | The lead list *is* the track's input | **Yes — essential** |
| **O2/O4** cold-email, find-gap | No prospect research | Personalisation stays generic | **Yes** |
| **G1 Goal & Task** | Orchestration only | `new_market` re-runs Discovery for a new geo | **No** — reuses R0 |

---

## 2. Architecture

```
crm.eligoo.in
  Settings → Integrations        client connects IG / FB / X / Reddit (own login)
  Business & Brand               shows competitor intel + freshness
  Approvals                      consent card for logged-in scraping
  Reports → Usage & cost         scrape runs, proxy + LLM spend per client
        │
        ▼
scrape-provider  (new skill — same pattern as render-provider)
  _system/providers.json (scrape section)  per brand: which adapter serves which job, access state
  references/jobs.md    the job contract (below)
  references/adapters.md
        │
        ▼  job queue on our server (Celery + Redis) — retries, caps, per-client isolation
  ┌──────────────┬──────────────┬───────────────┬────────────────┬──────────────┐
  Crawlee        Scrapling      Agent Reach     ScrapeGraphAI     Apify (fallback,
  bulk/public    anti-bot pages logged-in social LLM extraction    kept until parity)
  Ad Library,    competitor     IG/FB/X/Reddit  small batches:
  Ads Transp.,   sites, direc-  per-post stats, prospect & about-
  Google Maps    tories         YouTube, RSS    page field extraction
        │
  Residential proxy pool — one sticky proxy per client for logged-in jobs
  Encrypted cookie vault — per client, never a shared ~/.agent-reach/config.yaml
```

**Rule (same as render-provider):** no pipeline skill names a scraping tool or actor. Skills request a **job type**; `scrape-provider` routes it. Tools are swappable per job, per client.

### Job contract

The full contract (13 built job types + 5 planned, inputs, and what each caller extracts) lives in `../scrape-provider/references/jobs.md`; the tool behind each job, in `../scrape-provider/references/adapters.md`. Target default adapters after all phases: Meta/Google Ad Library + Google Maps → Crawlee · per-post social + comments → Agent Reach · known URLs → Scrapling · field extraction → ScrapeGraphAI · SERP → DataForSEO · SimilarWeb channel mix → Apify (only adapter).

Every result carries `source_url`, `adapter`, `fetched_at`, `evidence: live | fixture` — Discovery's CPL calibration must keep stating which numbers were live.

---

## 3. Phases (highest return first)

Each phase = **skill change + UI change together** (docking rule). Done-when is a parity test on one real client vs. the current Apify output.

### Phase 0 — Foundation: `scrape-provider` skill + Apify adapter (no behaviour change)
- **Skill:** build `scrape-provider` (SKILL.md, `references/jobs.md`, `references/adapters.md`, `scripts/`). First adapter = **Apify**, wrapping today's actors exactly. Rewrite Discovery Step 2.6 to call job types instead of actor names.
- **Server:** job queue, per-client workspace, `.env` credentials, fixture mode for Claude Code testing.
- **UI:** none yet (Reports → Usage & cost row per scrape run, optional).
- **Done when:** Discovery output for one client is identical before/after the rewire.

### Phase 1 — Meta Ad Library (Crawlee) → R0 + I7
- **Skill:** Crawlee + Playwright adapter for `ad_library.meta` (public, no login, no account risk). Dock `meta-competitor` to it — it finally gets real ads. Discovery A2/A6 switch from Apify.
- **UI:** Business & Brand → Competitors panel shows active-ad count + last-fetched date; "Refresh competitor ads" button (Boost/Maven).
- **Done when:** ≥ 90% of the ads Apify returns for 3 competitors are also returned; `meta-competitor` report cites real ad text.

### Phase 2 — Per-post social stats (Agent Reach, client login) → R0 + I1
- **Skill:** Agent Reach adapter for `social.profile_posts`. Discovery B2 gains per-post data; `content-strategy` outlier step reads it. If the client hasn't connected an account → falls back to profile-level data and says so.
- **Server:** encrypted per-client cookie vault, sticky residential proxy per client, daily cap (e.g. ≤ 10 profiles/day), "reconnect" state on cookie expiry.
- **UI:** Settings → Integrations → "Connect Instagram / Facebook / X / Reddit for research" (remote browser login). Approvals → one-time consent card via `harness-gate` ("uses your account; may breach platform terms; you can disconnect any time").
- **Done when:** content-strategy flags outliers from real per-post numbers for one client; disconnect/expire path tested.
- **Hard rule:** never the Eligoo operator's own Meta login, never an account that holds ad accounts.

### Phase 3 — Outbound: lead lists + personalisation → O1, O2, O4
- **Skill:** Crawlee `places.search` (Google Maps) + Scrapling for directories → `b2b-lead-research-and-outreach`. ScrapeGraphAI `web.extract` on each prospect's site (offer, recent news, pain signals) → `sales-cold-email`, `-find-gap`.
- **Guardrails:** business contacts only (skill's existing rule), E.164, unverified facts marked, ScrapeGraphAI capped per run (LLM cost).
- **UI:** CRM → Leads shows source + fetched date per lead; Outreach draft shows "why this line" evidence.
- **Done when:** 100-lead list for one ICP matches Apify quality; 10 cold emails each cite a real prospect fact.

### Phase 4 — Remaining Discovery actors
- `ad_library.google`, `ad_library.linkedin`, `web.page` (replace `apify/rag-web-browser`), `serp.search` (paid API), `traffic.estimate` (decision).
- `linkedin-skills` `fetch_post` → Agent Reach adapter.
- **Done when:** Discovery runs end-to-end with Apify set to fallback-only; Apify spend for a full onboarding → ~₹0.

### Not in scope
- Goal & Task skills (sat-01, orchestration, delivery) — no change; they reuse R0's data.
- SEO stage — stays on free APIs / DataForSEO.
- Any posting/commenting — every adapter is read-only.

---

## 4. Server requirements
- Python 3.10+, Playwright + Chromium, crawlee-python, scrapling, scrapegraphai, Agent Reach (+ Node.js, yt-dlp, feedparser).
- Job queue (Celery + Redis, or BullMQ) with per-client concurrency caps.
- Residential proxy account (pay-per-GB).
- Encrypted secret store for per-client cookies (not `.env`, not config.yaml).
- LLM key for ScrapeGraphAI (Claude or a cheap model — decide in §6).

## 5. Risks
| Risk | Mitigation |
|---|---|
| Logged-in scraping breaches Meta / X terms | Client's own account, explicit consent, low caps, Phase 2 is opt-in; public jobs (Phase 1, 3, 4) carry no account risk |
| Legal letter lands on Eligoo as provider | Consent record, read-only, no personal data stored beyond business contacts |
| Platform layout changes break scrapers | Apify stays as fallback per job; `evidence` field makes failures visible, never silent |
| Proxy / LLM cost creep | Reports → Usage & cost per client; per-run caps |
| DPDP / GDPR | Store aggregates and business data only; comments stored without names/handles |

## 6. Decisions (made 2026-09-21 — the owner: "do your best")

| # | Question | Decision | Why |
|---|---|---|---|
| 1 | SimilarWeb traffic | **Keep the one Apify actor** for `traffic.channel_mix`, as its only adapter | No open-source tool gets this reliably; Discovery already degrades cleanly (`similarweb_unavailable: true`) |
| 2 | SERP API | **DataForSEO** | `/seo` already supports it — one vendor, one key. Serper is cheaper per call, but a second vendor isn't worth it at our volume |
| 3 | ScrapeGraphAI model | **Claude Haiku 4.5** | Reliable structured extraction, same Anthropic account; capped per run so cost stays small |
| 4 | Proxy vendor | **IPRoyal** residential, pay-as-you-go | Traffic never expires, lowest entry cost at low volume; move to Bright Data only if block rates demand it |
| 5 | Job queue | **Celery + Redis** | Every adapter (crawlee-python, Scrapling, ScrapeGraphAI, Agent Reach's Python deps) is Python |

Any of these can be reversed per job by editing `_system/providers.json` (`scrape` section) — that's the point of the adapter layer.

## 6b. Phase 0 — what was built (2026-09-21)

- `scrape-provider/` skill: `SKILL.md`, `references/jobs.md` (13 built + 5 planned job types), `references/adapters.md` (Apify actor map = exactly the actors Discovery used before), `fixtures/` (13 labelled fixture files), `scripts/scrape_job.py` (stdlib runner: `init` / `check` / `run`, ordered fallback, input validation, envelope with `evidence`).
- `brand-discovery` Step 2.6 rewired: every `Actor:` → `Job:`; new hard rule 7d (never name a tool); `cpl_source` records live vs fixture + adapter. Backup: `SKILL.md.bak-2026-09-21`.
- `meta-competitor` docked: new "Fetching the ads" step (reuse Discovery's A6 if < 14 days old, else `ad_library.meta.page`). It no longer describes ads it hasn't fetched. Backup kept.
- `brand-strategy` gap-fill now names `/scrape-provider` jobs.
- **Tested (fixtures, scratchpad):** init/check/refuse-overwrite; Apify-missing-token → fixture fallback; forced fixture; planned job → loud failure; bad JSON; unknown job; missing input field caught before any spend; a fake token reached the real Apify API and got the expected 401 (HTTP path works); all 10 Discovery Step 2.6 jobs run in parallel and every value Discovery extracts (A1 domains + SERP ads flag, A2 count/format/handles, A3 advertisers/avg age, A6 hooks, B1 channel mix, B2 followers/ER, B3 market text) comes out of the envelopes.
- **Not yet done:** one live small run per Apify actor (needs `APIFY_TOKEN` + `/harness-gate`); a full Discovery run end-to-end through the new job path; `b2b-lead-research-and-outreach` still says "an approved provider such as Apify" — dock it in Phase 3.

## 7. Checklist hook
When approved, add `scrape-provider` to `Project bigbang/system/production-tracks.json` under Brand Foundation (owner Maven, eligible Boost / Radar / Sage) and a Part row in `Project bigbang/checklist/bigbang-checklist.md` per phase, then run `python tools/sync_map.py` (from the `Project bigbang` folder).
