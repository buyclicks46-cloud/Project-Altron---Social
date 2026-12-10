# Adapters

- [_system/providers.json (scrape section) (per brand)](#config)
- [Apify](#apify) — built, Phase 0 default
- [Fixture](#fixture) — built, tests only
- [Crawlee](#crawlee) — Phase 1 / 3
- [Agent Reach](#agent-reach) — Phase 2
- [Scrapling](#scrapling) — Phase 3 / 4
- [ScrapeGraphAI](#scrapegraphai) — Phase 3
- [Paid SERP API — DataForSEO](#serp) — Phase 4
- [Adding an adapter](#adding)

An adapter = "how to do each job type on tool X". The runner (`scripts/scrape_job.py`) tries a job's adapters in the order `_system/providers.json` (`scrape` section) lists them and stops at the first one that returns without error. A planned adapter that isn't built yet raises `not built (Phase N)`, which is logged in the envelope's `errors` and the next adapter is tried.

---

<a id="config"></a>
## _system/providers.json (scrape section) (brand workspace root)

Written once per brand by `/scrape-provider` (or `python scripts/scrape_job.py init --workspace <dir>`), then read by every caller.

```json
{
  "version": 1,
  "adapters": {
    "apify":   { "access": "api",   "credentials_env": "APIFY_TOKEN" },
    "fixture": { "access": "local" }
  },
  "jobs": {
    "ad_library.meta.search": { "adapters": ["apify"] },
    "ad_library.meta.page":   { "adapters": ["apify"] }
  }
}
```

- `jobs` not listed fall back to the runner's defaults (today every built job → `["apify"]`).
- Test workspaces append `"fixture"` to each list, or run with `--fixture`. **Never** list `fixture` in a real client's config.
- `access: "missing"` = credential not found at setup; the runner still checks at run time.
- Once an adapter passes parity, move it first in that job's list; leave `apify` after it as the fallback.

---

<a id="apify"></a>
## Apify

**Status:** built 2026-09-21. **Not yet run live** (no `APIFY_TOKEN` in this environment) — the first live job on each actor must be small (`max_items` ≤ 5) and behind `/harness-gate` (it spends Apify credit). Write the date here after it works.

- Auth: `APIFY_TOKEN` in env or the workspace `.env`, sent as `Authorization: Bearer`.
- **Apify MCP path (preferred when connected):** same actors and inputs, called by Claude through the MCP, no token handled by us — `scrape_job.py plan` gives the call, `scrape_job.py ingest` writes the envelope (`adapter: apify-mcp`). See `SKILL.md` → *Apify via the Apify MCP*.
- Flow (stdlib, in the runner): `POST /v2/acts/{owner}~{name}/runs` with the actor input → poll `GET /v2/actor-runs/{id}?waitForFinish=60` until `SUCCEEDED` / `FAILED` / `ABORTED` / `TIMED-OUT` → `GET /v2/datasets/{defaultDatasetId}/items?clean=true&limit=N`.
- Jobs that take a list (several queries, several domains) run one actor call per entry where the actor only accepts one; every item gets `_request` = the entry it came from.

These are the exact actors and inputs `/brand-discovery` used before the rewire. They stay identical so Phase 0 output doesn't change.

`social.instagram.reels` was added 2026-09-23 for `/ig-viral` (parked 2026-11-19; the job stays for any skill that needs reel stats) (decision: the owner — automate reel collection instead of manual browsing, ToS risk accepted; see `ig-viral/SKILL.md`). Its field names (`videoPlayCount`, `videoViewCount`, `likesCount`, `commentsCount`, `ownerUsername`, `caption`, `timestamp`, `hashtags`) are **confirmed**, not guessed — pulled from Apify's own published sample output on the actor's Store page, not yet from a live run through this runner.

| Job type | Actor (in order) | Actor input built from the job input |
|---|---|---|
| `serp.search` | `automation-lab/google-search-scraper` | `queries`, `country`, `language`, `maxResultsPerQuery` |
| `web.search` | `apify/rag-web-browser` (one call per query) | `query` — callers may use the built-in WebSearch tool instead; that is still the preferred path in Discovery A5 |
| `ad_library.meta.search` | `igolaizola/facebook-ad-library-scraper` | `query`, `country`, `activeStatus`, `maxItems` |
| `ad_library.meta.page` | `apify/facebook-ads-scraper` | `startUrls: [{url}]`, `resultsLimit` ← `max_items` *(`resultsLimit` field name unverified — check the actor's input schema on the first live run)* |
| `ad_library.google.domain` | one domain: `solidcode/ads-transparency-scraper` then `scrapesage/google-ads-transparency-scraper` · several domains: `scrapesage/...` | solidcode: `searchQuery` = domain, `region` · scrapesage: `domains`, `region`, `maxAdsPerSearch`. **Domain search only** — keyword search returns 0 on scrapesage |
| `ad_library.linkedin.search` | `dz_omar/linkedin-ads-scraper` | `searches: [{keywords, country}]`, `maxResults`, `fetchAdDetail: false` |
| `ad_library.linkedin.company` | `apify/rag-web-browser` (one call per company) | `query` = `site:linkedin.com/ad-library "{name}"` |
| `traffic.domain_overview` | `santhej/website-traffic-intel` then `apify/rag-web-browser` | `mode: "domain_overview"`, `domains` · fallback query `"{domain}" monthly traffic OR organic keywords OR SEMrush OR Ahrefs` |
| `traffic.channel_mix` | `trev0n/similarweb-scraper` | `domains` |
| `social.instagram.discover` | `afanasenko/instagram-profile-scraper` | `operationMode: "analyzeSpecificAccounts"`, `specificUsernamesList`, `maxCountList` |
| `social.instagram.profile` | `apify/instagram-profile-scraper` | `usernames` |
| `social.instagram.reels` | `apify/instagram-reel-scraper` | `username` ← `usernames`, `resultsLimit` ← `results_limit` (default 12), `onlyPostsNewerThan` ← `only_posts_newer_than`, `skipPinnedPosts` ← `skip_pinned` |
| `social.profile_posts` | `apify/instagram-post-scraper` (Instagram only; other platforms raise "covers instagram only") | `username` ← `[handle]` (leading @ removed), `resultsLimit` ← `n` (default 30, clamped 1-60), `dataDetailLevel: "detailedData"`. Detailed data includes `latestComments` per post. Built 2026-11-14 from a real test run on one public account (field names `likesCount`, `commentsCount`, `timestamp`, `type`, `productType`, `caption`, `hashtags`, `videoDuration`, `isPinned`, `videoPlayCount`, `latestComments.text`; `videoViewCount` was null on all 30 posts). Estimated about USD 0.08 for 30 posts; the billed cost was not confirmed. |
| `web.browse` | `apify/rag-web-browser` | `query` |
| `places.search` | `compass/crawler-google-places` | `searchStringsArray: ["{category} in {geo}"]`, `maxCrawledPlacesPerSearch` ← `limit` *(interim until Crawlee — Phase 3)* |

---

<a id="fixture"></a>
## Fixture

**Status:** built 2026-09-21. Reads `fixtures/<job_type>.json` (an envelope-shaped file or a bare item list) and returns it with `evidence: "fixture"`. Used by `--fixture` and by test workspaces. Fixture files are invented sample data — never real competitors — and must stay obviously labelled (brand names start with `Fixture`).

---

<a id="crawlee"></a>
## Crawlee (crawlee-python + Playwright)

**Status:** planned. Phase 1 = `ad_library.meta.search` + `ad_library.meta.page` (public Ad Library pages, no login). Phase 3 = `places.search`. Phase 4 = `ad_library.google.domain`.
Why here: queue, retries, proxy rotation and headless browsing for high-volume public pages. Runs on our server; proxy = IPRoyal residential (decision 2026-09-21).

<a id="agent-reach"></a>
## Agent Reach

**Status:** planned. Phase 2 = `social.profile_posts`, `social.comments`, `social.instagram.*`. Phase 4 = `social.linkedin.post`.
Runs with the **client's own** connected account only (cookies from crm.eligoo.in → Settings → Integrations, stored encrypted per client — never a shared `~/.agent-reach/config.yaml`), one sticky residential proxy per client, ≤ 10 profiles per client per day. Consent card via `/harness-gate` before first use. Cookie expiry → job error `reconnect_required`, caller falls back.

<a id="scrapling"></a>
## Scrapling

**Status:** planned. Phase 3 = `web.page` (replaces `apify/rag-web-browser` for known URLs; stealth fetch for Cloudflare-protected sites) and directory crawls for lead lists. Phase 4 = `ad_library.linkedin.company`.

<a id="scrapegraphai"></a>
## ScrapeGraphAI

**Status:** planned. Phase 3 = `web.extract` (prospect personalisation facts, competitor about-pages). Model: **Claude Haiku 4.5** (decision 2026-09-21). Capped per run — it spends LLM tokens on every page; never used for bulk crawls. Every field must return its source sentence or `null`.

<a id="serp"></a>
## Paid SERP API — DataForSEO

**Status:** planned. Phase 4 = `serp.search`. Chosen over Serper (decision 2026-09-21) because `/seo` already supports DataForSEO — one vendor, one key (`DATAFORSEO_LOGIN` / `DATAFORSEO_PASSWORD`).

`traffic.channel_mix` (SimilarWeb) stays on Apify as its only adapter (decision 2026-09-21). No open-source tool gets this data reliably. If it fails, Discovery already handles `similarweb_unavailable: true`.

---

<a id="adding"></a>
## Adding an adapter

1. Add a section here: status, auth variable, which job types it serves, how each job input maps to the tool.
2. Add a `run_<adapter>(job, inp)` function in `scripts/scrape_job.py` and register it in `ADAPTERS`. It returns `(items, adapter_detail)` in the fields the job contract's **Caller extracts** column needs, or raises.
3. Run parity on one real client against the current adapter (see SKILL.md). Record the date here. Only then move it first in real clients' configs.

## Buyer research actors (Apify, added 2026-11-28)

| Job | Actor | Price seen 2026-11-28 | Live check |
|---|---|---|---|
| `places.search` | `compass/crawler-google-places` | USD 0.004 a place (free tier) | 2026-11-28, direct call: 50 places, USD 0.20 |
| `places.reviews` | `compass/google-maps-reviews-scraper` | USD 0.0006 a review (free tier), `personalData: false` | 2026-11-28, direct call: 982 reviews, USD 0.59 |
| `forum.search` | `fatihtahta/reddit-scraper-search-fast` | about USD 0.0015 an item | 2026-11-26/27, direct calls (about 1,500 items) |

The live checks called the actors directly; this runner's mapping of `places.reviews` and `forum.search` has not made a paid call yet.
