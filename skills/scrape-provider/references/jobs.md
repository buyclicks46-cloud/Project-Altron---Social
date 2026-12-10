# Job contract

Every scraping request in the Eligoo pipeline is one of these job types. Callers pass the **input** fields; adapters translate them to their own tool. `items` in the envelope stay in the adapter's native shape during Phase 0 (so Discovery's extraction rules keep working unchanged); the **caller extracts** column says which fields the caller reads, and every new adapter must provide them.

`{iso}` = `target_country_iso` (2-letter). `{geo}` = `target_geo`. `{kw}` = industry keyword.

## Discovery / competitor jobs (Brand Foundation)

| Job type | Discovery step | Input | Caller extracts |
|---|---|---|---|
| `serp.search` | A1 | `queries[]`, `country` (lowercase iso), `language`, `max_results_per_query` | organic result domains → `competitor_urls[]`; whether ads appeared in the SERP → `google_ads_in_serp` |
| `web.search` | A5 | `queries[]` | brand names, URLs, social handles, positioning language from snippets |
| `ad_library.meta.search` | A2 | `query`, `country` (uppercase iso), `active_status: "active"`, `max_items` | total active ads → `meta_active_ads`; most common format → `meta_dominant_format`; page names → `meta_advertiser_handles[]` |
| `ad_library.meta.page` | A6 Meta, `/meta-competitor` | `page_urls[]`, `country`, `max_items` | per page: active ad count, primary text (hooks), headline, CTA, format, offer language, start date, landing URL |
| `ad_library.google.domain` | A3, A6 Google | `domains[]`, `region` (iso), `max_ads_per_domain` | unique active advertisers → `google_active_advertisers`; mean `shownForDays` → `google_avg_ad_age_days`; per domain: headlines, descriptions, landing patterns |
| `ad_library.linkedin.search` | A4 | `keywords`, `country`, `max_results` | India-relevant ad count → `linkedin_active_ads`; dominant format |
| `ad_library.linkedin.company` | A6 LinkedIn | `company_names[]` | per company: ad formats, hook language, CTA, targeting hints |
| `traffic.domain_overview` | A6 SEO | `domains[]` | monthly traffic estimate, top keywords, content types, authority proxy |
| `traffic.channel_mix` | B1 | `domains[]` | per domain: paid social %, paid search %, organic search %, social %, LinkedIn referral %, direct+email %, monthly visits, bounce rate |
| `social.instagram.discover` | B2 | `usernames[]` (from A2 handles), `max_posts` | followers, median engagement rate, median reel views, posts per month |
| `social.instagram.profile` | A6 Organic Social | `usernames[]` | followers, posts/week, content-type mix, caption hooks, CTA |
| `web.browse` | A6 LinkedIn fallback, A6 Email, B3, SEO fallback | `query` | page text for the caller to read (market size, growth %, newsletter topics…) |

## Organic content research jobs

| Job type | Caller | Input | Caller extracts |
|---|---|---|---|
| `social.instagram.reels` | `/ig-viral` (parked 2026-11-19; job kept) | `usernames[]`, `results_limit` (default 12), `only_posts_newer_than`, `skip_pinned` | per reel: owner username, views (`videoPlayCount`, falls back to `videoViewCount`), likes, comments, caption, timestamp, hashtags |

| `social.profile_posts` | `/content-strategy` (client's own profile history) | `handle`, `platform` (**instagram only** is built; facebook / x stay planned), `n` (default 30, max 60) | per post: `timestamp`, `type` / `productType`, `caption`, `hashtags`, `likesCount`, `commentsCount`, `videoPlayCount` (video only), `isPinned`, `latestComments[].text`. No `followers_at_fetch`: take followers from `social.instagram.profile` |

## Buyer research jobs (built 2026-11-28)

| Job type | Caller | Input | Caller extracts |
|---|---|---|---|
| `places.search` | `/brand-research`, `/b2b-lead-research-and-outreach` | `category`, `geo` (text or list of cities), `limit` per city, optional `country`, `max_usd` | per business: title, categoryName, placeId, totalScore, reviewsCount, reviewsDistribution |
| `places.reviews` | `/brand-research` | `place_ids[]`, `max_per_place` (40), `sort` (`lowestRanking`), optional `max_usd` | per review: placeId, title, stars, text, textTranslated, publishedAtDate (reviewer fields are never kept) |
| `forum.search` | `/brand-research` | `queries[]` and/or `subreddits[]` + `keywords[]`, `max_posts`, `max_comments`, optional `max_usd` | per post or comment: kind, subreddit, title, body, score, permalink (authors are never kept) |

`max_usd` is a hard cap for the one run. The places search actor refuses a cap under USD 0.50; the real cost is bounded by `limit`.

## Planned jobs (adapter not built yet — see the plan's phases)

| Job type | Phase | Input | Output fields required |
|---|---|---|---|
| `social.comments` | 2 | `url`, `n` | text, date only (no names/handles) |
| `web.page` | 3 | `url` | clean text + title + meta description |
| `web.extract` | 3 | `url`, `schema` (field → description) | filled fields + the source sentence for each (unsupported → null, never guessed) |
| `social.linkedin.post` | 4 | `url` | post body, author, reshare parent URN |

## Envelope (every job, every adapter)

```json
{
  "job": "ad_library.meta.search",
  "adapter": "apify",
  "adapter_detail": "igolaizola/facebook-ad-library-scraper",
  "input": { "query": "cold brew coffee Bengaluru", "country": "IN", "active_status": "active", "max_items": 50 },
  "fetched_at": "2026-09-21T10:15:02Z",
  "evidence": "live",
  "item_count": 37,
  "items": [ ... ],
  "errors": [ { "adapter": "crawlee", "error": "not built" } ]
}
```
