#!/usr/bin/env python3
"""Eligoo scrape-provider runner.

Routes a job type (see references/jobs.md) to the adapters listed for it in the
brand's _system/scrape-provider.json, tries them in order, and writes one envelope file.

  python scrape_job.py init  --workspace <dir> [--test]
  python scrape_job.py check --workspace <dir>
  python scrape_job.py run <job_type> '<input json>' --workspace <dir> [--fixture]

Stdlib only. Credentials come from the environment or <workspace>/.env and are never printed.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


def _load_finder():
    here = Path(__file__).resolve()
    for p in (here.parents[2] / "brand-connect" / "scripts", here.parents[3] / "0 Pillars" / "brand-connect" / "scripts"):
        if (p / "eligoo_secrets.py").exists():
            sys.path.insert(0, str(p))
            from eligoo_secrets import find_secret
            return find_secret
    sys.exit("blocked: the brand-connect skill (it holds the key finder) is not installed. Run /sync-skills.")


_find_secret = _load_finder()


def _load_gateway():
    here = Path(__file__).resolve()
    for p in (here.parents[2] / "harness-layer" / "scripts", here.parents[3] / "0 Pillars" / "harness-layer" / "scripts"):
        if (p / "gateway.py").exists():
            sys.path.insert(0, str(p))
            import gateway
            return gateway
    sys.exit("blocked: the harness-layer skill (it holds the gateway) is not installed. Run /sync-skills.")


gw = _load_gateway()
_WS = None          # the client folder of the running job, set by run_apify (shortcut: one job per process)
SCRAPE_REUSE_S = 24 * 3600   # the same scrape within a day is read from the saved result, not paid for again
from providers_config import load_section, save_section  # noqa: E402  (same brand-connect/scripts folder)

SKILL_DIR = Path(__file__).resolve().parent.parent
FIXTURE_DIR = SKILL_DIR / "fixtures"
CONFIG_NAME = "scrape-provider.json"
CONFIG_DIR = "_system"   # <workspace>/_system/scrape-provider.json ; results go to <workspace>/_system/scrape/

# Jobs with a built adapter today. Planned jobs are accepted but fail with "not built".
BUILT_JOBS = [
    "serp.search", "web.search", "web.browse",
    "ad_library.meta.search", "ad_library.meta.page",
    "ad_library.google.domain",
    "ad_library.linkedin.search", "ad_library.linkedin.company",
    "traffic.domain_overview", "traffic.channel_mix",
    "social.instagram.discover", "social.instagram.profile", "social.instagram.reels",
    "social.profile_posts",   # built 2026-11-14: Instagram only, via Apify (no login); other platforms stay planned
    "places.search",
    "places.reviews", "forum.search",   # built 2026-11-28 for buyer research (reviews, Reddit)
]
PLANNED_JOBS = ["social.comments", "web.page", "web.extract", "social.linkedin.post"]

# Required input fields per job (references/jobs.md). Checked before any adapter runs or spends.
REQUIRED = {
    "serp.search": ["queries"], "web.search": ["queries"], "web.browse": ["query"],
    "ad_library.meta.search": ["query", "country"], "ad_library.meta.page": ["page_urls"],
    "ad_library.google.domain": ["domains"], "ad_library.linkedin.search": ["keywords"],
    "ad_library.linkedin.company": ["company_names"], "traffic.domain_overview": ["domains"],
    "traffic.channel_mix": ["domains"], "social.instagram.discover": ["usernames"],
    "social.instagram.profile": ["usernames"], "social.instagram.reels": ["usernames"],
    "places.search": ["category", "geo"],
    "places.reviews": ["place_ids"], "forum.search": [],
    "social.profile_posts": ["handle", "platform"], "social.comments": ["url"],
    "web.page": ["url"], "web.extract": ["url", "schema"], "social.linkedin.post": ["url"],
}


class AdapterError(Exception):
    pass


# ---------------------------------------------------------------- credentials

def get_secret(name, workspace):
    return _find_secret(name, workspace)


# ---------------------------------------------------------------- apify

APIFY_BASE = os.environ.get("APIFY_BASE", "https://api.apify.com/v2")  # env override is for tests with a fake server


def _apify_call(method, path, token, body=None, timeout=90, paid=False, model=""):
    """paid=True is the run start: money cap, retries, black box. Everything else is free and only retried."""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hdr = {"Authorization": "Bearer " + token}
    if data is not None:
        hdr["Content-Type"] = "application/json"
    one = lambda: gw.http(method, APIFY_BASE + path, hdr, data, timeout)
    if paid and _WS:
        code, raw = gw.paid(_WS, "scrape_job/apify", "apify", model, "scrape", one, request=data or b"", use_cache=False)
    else:
        code, raw, _h, _n = gw.retry(one)
    if code == 0:
        raise AdapterError("Apify unreachable: %s" % raw.decode("utf-8", "replace"))
    if code >= 400:
        raise AdapterError("Apify HTTP %s on %s: %s" % (code, path.split("?")[0], raw.decode("utf-8", "replace")[:300]))
    return json.loads(raw.decode("utf-8"))


def apify_actor(actor, actor_input, token, limit=None, max_wait_s=900, max_usd=None, keep=None):
    """Start an actor run, wait for it, return its dataset items. The same request within a day is read from the saved
    result; a run still going at the time limit keeps its id, so the next call waits on it instead of paying again."""
    ck = gw.cache_key("apify", actor, {"in": actor_input, "limit": limit})
    if _WS:
        max_wait_s = gw.max_wait(_WS, "scrape", "apify", max_wait_s)   # providers.json scrape.apify.max_wait_s
    if _WS:
        hit = gw.cache_get(_WS, ck, SCRAPE_REUSE_S)
        if hit is not None:
            gw.log_call(_WS, "scrape_job/apify", "apify", actor, "scrape", "OK", reason="reused saved result", cached=True)
            return json.loads(hit.decode("utf-8"))
    actor_path = actor.replace("/", "~")
    saved = gw.cache_get(_WS, ck + "-run") if _WS else None
    if saved:
        run = _apify_call("GET", "/actor-runs/%s" % saved.decode(), token)["data"]
    else:
        capq = "?maxTotalChargeUsd=%s" % max_usd if max_usd else ""   # hard spend cap for this one run
        run = _apify_call("POST", "/acts/%s/runs%s" % (actor_path, capq), token, actor_input, paid=True, model=actor)["data"]
        if _WS:
            gw.cache_put(_WS, ck + "-run", run["id"].encode())
    run_id = run["id"]
    try:
        run = gw.wait_until(lambda: run if run.get("status") in ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT") else
                            _poll(run_id, token), max_wait_s, 0, run_id)
    except gw.Pending as e:
        raise AdapterError("%s run %s: %s" % (actor, run_id, e))
    if _WS:
        gw._cache_path(_WS, ck + "-run").unlink(missing_ok=True)
        gw.log_cost(_WS, "scrape_job/apify", "apify", actor, "scrape", run.get("usageTotalUsd"), f"run {run_id} {run['status']}")
    if run["status"] != "SUCCEEDED":
        raise AdapterError("%s run %s ended %s" % (actor, run_id, run["status"]))
    q = {"clean": "true", "format": "json"}
    if limit:
        q["limit"] = str(limit)
    items = _apify_call("GET", "/datasets/%s/items?%s" % (run["defaultDatasetId"], urllib.parse.urlencode(q)), token)
    items = items if isinstance(items, list) else []
    if keep:   # drop every other field (reviewer / author names) before anything is saved
        items = [{k: i.get(k) for k in keep} for i in items if isinstance(i, dict)]
    if _WS:
        gw.cache_put(_WS, ck, json.dumps(items, ensure_ascii=False).encode("utf-8"))
    return items


def _poll(run_id, token):
    r = _apify_call("GET", "/actor-runs/%s?waitForFinish=60" % run_id, token)["data"]
    return r if r.get("status") in ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT") else None


def _per_entry(actor, entries, build_input, token, limit=None):
    items = []
    for entry in entries:
        for it in apify_actor(actor, build_input(entry), token, limit):
            if isinstance(it, dict):
                it["_request"] = entry
            items.append(it)
    return items


def _first_working(attempts):
    """attempts: [(actor, fn)] — return (items, actor) from the first that doesn't raise."""
    errs = []
    for actor, fn in attempts:
        try:
            return fn(), actor
        except AdapterError as e:
            errs.append(str(e))
    raise AdapterError(" | ".join(errs))


# Account-level failures (bad key, out of credit, plan limit, rate limit): only these move to the backup key.
_ACCOUNT_ERR = ("HTTP 401", "HTTP 402", "HTTP 403", "HTTP 429", "usage", "credit", "limit exceeded", "quota")


def run_apify(job, inp, workspace):
    """Run with APIFY_TOKEN; on an account-level failure retry once with the backup APIFY_TOKEN_2 (a second,
    genuinely separate account). Actor errors (bad input, failed run) never fall back, so nothing is paid twice."""
    global _WS
    _WS = str(Path(workspace).resolve())
    keys = [(n, get_secret(n, workspace)) for n in ("APIFY_TOKEN", "APIFY_TOKEN_2")]
    keys = [(n, t) for n, t in keys if t]
    if not keys:
        raise AdapterError("APIFY_TOKEN not set (env or workspace .env)")
    for i, (name, token) in enumerate(keys):
        try:
            return _run_apify(job, inp, token)
        except AdapterError as e:
            if i + 1 < len(keys) and any(m.lower() in str(e).lower() for m in _ACCOUNT_ERR):
                print("%s failed at account level (%s); retrying once with %s" % (name, str(e)[:120], keys[i + 1][0]),
                      file=sys.stderr)
                continue
            raise


def _run_apify(job, inp, token):
    rag = "apify/rag-web-browser"
    rag_input = lambda q: {"query": q}

    if job == "serp.search":
        a = "automation-lab/google-search-scraper"
        return apify_actor(a, {"queries": inp["queries"], "country": inp.get("country", "in"),
                               "language": inp.get("language", "en"),
                               "maxResultsPerQuery": inp.get("max_results_per_query", 10)}, token), a
    if job in ("web.search",):
        return _per_entry(rag, inp["queries"], rag_input, token), rag
    if job == "web.browse":
        return apify_actor(rag, rag_input(inp["query"]), token), rag
    if job == "ad_library.meta.search":
        a = "igolaizola/facebook-ad-library-scraper"
        return apify_actor(a, {"query": inp["query"], "country": inp["country"].upper(),
                               "activeStatus": inp.get("active_status", "active"),
                               "maxItems": inp.get("max_items", 50)}, token), a
    if job == "ad_library.meta.page":
        a = "apify/facebook-ads-scraper"
        body = {"startUrls": [{"url": u} for u in inp["page_urls"]]}
        if inp.get("max_items"):
            body["resultsLimit"] = inp["max_items"]
        return apify_actor(a, body, token), a
    if job == "ad_library.google.domain":
        domains, region = inp["domains"], inp.get("region", "IN")
        scrapesage = ("scrapesage/google-ads-transparency-scraper",
                      lambda: apify_actor("scrapesage/google-ads-transparency-scraper",
                                          {"domains": domains, "region": region,
                                           "maxAdsPerSearch": inp.get("max_ads_per_domain", 30)}, token))
        if len(domains) == 1:  # Discovery A6: solidcode first, scrapesage fallback
            solid = ("solidcode/ads-transparency-scraper",
                     lambda: apify_actor("solidcode/ads-transparency-scraper",
                                         {"searchQuery": domains[0], "region": region}, token))
            return _first_working([solid, scrapesage])
        return _first_working([scrapesage])
    if job == "ad_library.linkedin.search":
        a = "dz_omar/linkedin-ads-scraper"
        return apify_actor(a, {"searches": [{"keywords": inp["keywords"], "country": inp.get("country", "IN")}],
                               "maxResults": inp.get("max_results", 30), "fetchAdDetail": False}, token), a
    if job == "ad_library.linkedin.company":
        return _per_entry(rag, inp["company_names"],
                          lambda n: rag_input('site:linkedin.com/ad-library "%s"' % n), token), rag
    if job == "traffic.domain_overview":
        domains = inp["domains"]
        return _first_working([
            ("santhej/website-traffic-intel",
             lambda: apify_actor("santhej/website-traffic-intel", {"mode": "domain_overview", "domains": domains}, token)),
            (rag, lambda: _per_entry(rag, domains, lambda d: rag_input(
                '"%s" monthly traffic OR organic keywords OR SEMrush OR Ahrefs' % d), token)),
        ])
    if job == "traffic.channel_mix":
        a = "trev0n/similarweb-scraper"
        return apify_actor(a, {"domains": inp["domains"]}, token), a
    if job == "social.instagram.discover":
        a = "afanasenko/instagram-profile-scraper"
        return apify_actor(a, {"operationMode": "analyzeSpecificAccounts",
                               "specificUsernamesList": inp["usernames"],
                               "maxCountList": inp.get("max_posts", 10)}, token), a
    if job == "social.instagram.profile":
        a = "apify/instagram-profile-scraper"
        return apify_actor(a, {"usernames": inp["usernames"]}, token), a
    if job == "social.instagram.reels":
        a = "apify/instagram-reel-scraper"
        body = {"username": inp["usernames"], "resultsLimit": inp.get("results_limit", 12)}
        if inp.get("only_posts_newer_than"):
            body["onlyPostsNewerThan"] = inp["only_posts_newer_than"]
        if inp.get("skip_pinned"):
            body["skipPinnedPosts"] = True
        return apify_actor(a, body, token), a
    if job == "social.profile_posts":
        if str(inp["platform"]).lower() != "instagram":
            raise AdapterError("social.profile_posts: the apify adapter covers instagram only (got %r)" % inp["platform"])
        a = "apify/instagram-post-scraper"
        # shortcut: no date window, a plain post count (owner choice 2026-11-14); n clamped to 1-60, upgrade if a window is wanted
        n = max(1, min(int(inp.get("n", 30)), 60))
        body = {"username": [str(inp["handle"]).lstrip("@")], "resultsLimit": n, "dataDetailLevel": "detailedData"}
        return apify_actor(a, body, token), a
    if job == "places.search":
        a = "compass/crawler-google-places"
        geos = inp["geo"] if isinstance(inp["geo"], list) else [inp["geo"]]   # several cities share one run and one cap
        body = {"searchStringsArray": ["%s in %s" % (inp["category"], g) for g in geos],
                "maxCrawledPlacesPerSearch": inp.get("limit", 50), "maxImages": 0, "maxReviews": 0}
        if inp.get("country"):
            body["countryCode"] = inp["country"].lower()
        return apify_actor(a, body, token, max_usd=inp.get("max_usd")), a
    if job == "places.reviews":
        a = "compass/google-maps-reviews-scraper"
        return apify_actor(a, {"placeIds": inp["place_ids"], "maxReviews": inp.get("max_per_place", 40),
                               "reviewsSort": inp.get("sort", "lowestRanking"), "language": inp.get("language", "en"),
                               "personalData": False}, token, max_usd=inp.get("max_usd"),
                           keep=("placeId", "title", "city", "stars", "text", "textTranslated", "publishedAtDate")), a
    if job == "forum.search":
        a = "fatihtahta/reddit-scraper-search-fast"
        urls = ["https://www.reddit.com/r/%s/search/?q=%s&restrict_sr=1&sort=relevance&t=all" % (s, urllib.parse.quote_plus(k))
                for s in inp.get("subreddits", []) for k in inp.get("keywords", [])]
        body = {"scrapeComments": True, "maxPosts": inp.get("max_posts", 4), "maxComments": inp.get("max_comments", 6)}
        if urls:
            body["urls"] = urls
        if inp.get("queries"):
            body["queries"] = inp["queries"]
        if not (urls or inp.get("queries")):
            raise AdapterError("forum.search needs queries, or subreddits with keywords")
        return apify_actor(a, body, token, max_usd=inp.get("max_usd"),
                           keep=("kind", "subreddit", "title", "body", "score", "permalink", "created_utc", "createdAt")), a
    raise AdapterError("apify adapter has no mapping for %s" % job)


# ---------------------------------------------------------------- fixture

def run_fixture(job, inp, workspace):
    # A test workspace's own fixtures/ wins over the generic ones, so each test brand can carry its own market.
    own = Path(workspace) / "fixtures" / (job + ".json")
    f = own if own.exists() else FIXTURE_DIR / (job + ".json")
    if not f.exists():
        raise AdapterError("no fixture file fixtures/%s.json" % job)
    data = json.loads(f.read_text(encoding="utf-8"))
    items = data.get("items", []) if isinstance(data, dict) else data
    return items, ("workspace " if f == own else "") + "fixtures/%s.json" % job


def not_built(phase):
    def _run(job, inp, workspace):
        raise AdapterError("not built (Phase %s)" % phase)
    return _run


ADAPTERS = {
    "apify": run_apify,
    "fixture": run_fixture,
    "crawlee": not_built("1/3/4"),
    "agent_reach": not_built("2/4"),
    "scrapling": not_built("3/4"),
    "scrapegraphai": not_built("3"),
    "dataforseo": not_built("4"),
}


# ---------------------------------------------------------------- config

def default_config(test=False):
    tail = ["fixture"] if test else []
    return {
        "version": 1,
        "adapters": {"apify": {"access": "api", "credentials_env": "APIFY_TOKEN"}, "fixture": {"access": "local"}},
        "jobs": {j: {"adapters": ["apify"] + tail} for j in BUILT_JOBS},
    }


def load_config(workspace):
    cfg, _ = load_section(workspace, "scrape")  # providers.json "scrape" section, else the old scrape-provider.json
    return (cfg, True) if cfg else (default_config(), False)


def adapters_for(cfg, job):
    entry = cfg.get("jobs", {}).get(job)
    if entry and entry.get("adapters"):
        return entry["adapters"]
    return ["apify"] if job in BUILT_JOBS else ["crawlee"]


# ---------------------------------------------------------------- commands

def cmd_run(args):
    job = args.job
    if job not in BUILT_JOBS + PLANNED_JOBS:
        sys.exit("unknown job type %r - see references/jobs.md" % job)
    try:
        inp = json.loads(args.input)
    except json.JSONDecodeError as e:
        sys.exit("input is not valid JSON: %s" % e)
    missing = [k for k in REQUIRED.get(job, []) if k not in inp]
    if missing:
        sys.exit("%s needs input field(s): %s - see references/jobs.md" % (job, ", ".join(missing)))
    cfg, found = load_config(args.workspace)
    if not found and not args.fixture:
        print("note: no scrape settings for this workspace (providers.json) - using defaults", file=sys.stderr)
    order = ["fixture"] if args.fixture else adapters_for(cfg, job)

    errors, items, used, detail = [], None, None, None
    for name in order:
        fn = ADAPTERS.get(name)
        if fn is None:
            errors.append({"adapter": name, "error": "unknown adapter"})
            continue
        try:
            items, detail = fn(job, inp, args.workspace)
            used = name
            break
        except (AdapterError, KeyError) as e:
            msg = "missing input field %s" % e if isinstance(e, KeyError) else str(e)
            errors.append({"adapter": name, "error": msg})

    now = datetime.now(timezone.utc)
    env = {
        "job": job,
        "adapter": used,
        "adapter_detail": detail,
        "input": inp,
        "fetched_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "evidence": None if used is None else ("fixture" if used == "fixture" else "live"),
        "item_count": 0 if items is None else len(items),
        "items": items or [],
        "errors": errors,
    }
    out_dir = Path(args.workspace) / CONFIG_DIR / "scrape" / job
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / ("%s-%d.json" % (now.strftime("%Y%m%dT%H%M%S%fZ"), os.getpid()))
    out.write_text(json.dumps(env, indent=2, ensure_ascii=False), encoding="utf-8")
    print(out)
    if used is None:
        print("FAILED: every adapter errored - %s" % "; ".join("%s: %s" % (e["adapter"], e["error"]) for e in errors),
              file=sys.stderr)
        sys.exit(2)


def _load_job_input(job, raw):
    if job not in BUILT_JOBS + PLANNED_JOBS:
        sys.exit("unknown job type %r - see references/jobs.md" % job)
    try:
        inp = json.loads(raw)
    except json.JSONDecodeError as e:
        sys.exit("input is not valid JSON: %s" % e)
    missing = [k for k in REQUIRED.get(job, []) if k not in inp]
    if missing:
        sys.exit("%s needs input field(s): %s - see references/jobs.md" % (job, ", ".join(missing)))
    return inp


def cmd_plan(args):
    """Print the Apify actor call(s) a job needs - exact actor ids + inputs - WITHOUT a token or any network call.
    Used when Apify is reached through the Apify MCP (Claude calls the actor itself, then `ingest`)."""
    inp = _load_job_input(args.job, args.input)
    calls = []
    global apify_actor, get_secret
    real_actor, real_secret = apify_actor, get_secret
    def record(actor, body, token, limit=None, **_):
        calls.append({"actor": actor, "input": body, "limit": limit})
        return []
    apify_actor, get_secret = record, (lambda *a, **k: "mcp")
    try:
        run_apify(args.job, inp, args.workspace)
    except AdapterError as e:
        sys.exit(str(e))
    finally:
        apify_actor, get_secret = real_actor, real_secret
    print(json.dumps({"job": args.job, "calls": calls,
                      "note": "google single-domain: solidcode first, scrapesage is the fallback; "
                              "traffic.domain_overview: santhej first, rag-web-browser fallback"}, indent=2, ensure_ascii=False))


def cmd_ingest(args):
    """Wrap items fetched through the Apify MCP into the standard envelope (adapter 'apify-mcp', evidence 'live')."""
    inp = _load_job_input(args.job, args.input)
    try:
        data = json.loads(Path(args.items_file).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        sys.exit("cannot read items file: %s" % e)
    items = data.get("items", data) if isinstance(data, dict) else data
    if not isinstance(items, list):
        sys.exit("items file must be a JSON list (or an object with an 'items' list)")
    now = datetime.now(timezone.utc)
    env = {"job": args.job, "adapter": "apify-mcp", "adapter_detail": args.actor, "input": inp,
           "fetched_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "evidence": "live",
           "item_count": len(items), "items": items, "errors": []}
    out_dir = Path(args.workspace) / CONFIG_DIR / "scrape" / args.job
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / ("%s-%d.json" % (now.strftime("%Y%m%dT%H%M%S%fZ"), os.getpid()))
    out.write_text(json.dumps(env, indent=2, ensure_ascii=False), encoding="utf-8")
    print(out)


def cmd_init(args):
    if load_section(args.workspace, "scrape")[0] and not args.force:
        sys.exit("scrape settings already exist for this workspace - edit _system/providers.json, or pass --force to overwrite")
    cfg = default_config(test=args.test)
    if not get_secret("APIFY_TOKEN", args.workspace):
        cfg["adapters"]["apify"]["access"] = "missing"
    print(save_section(args.workspace, "scrape", cfg))


def cmd_check(args):
    cfg, found = load_config(args.workspace)
    print("config: %s" % ("found" if found else "not found (defaults)"))
    for name, meta in cfg.get("adapters", {}).items():
        env_name = meta.get("credentials_env")
        state = ("credential present" if get_secret(env_name, args.workspace) else "credential MISSING (%s)" % env_name) \
            if env_name else "no credential needed"
        print("  %-14s %s" % (name, state))
    for job in BUILT_JOBS + PLANNED_JOBS:
        print("  job %-30s -> %s" % (job, ", ".join(adapters_for(cfg, job))))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("job")
    r.add_argument("input")
    r.add_argument("--workspace", required=True)
    r.add_argument("--fixture", action="store_true", help="force the fixture adapter (evidence: fixture)")
    r.set_defaults(func=cmd_run)
    i = sub.add_parser("init")
    i.add_argument("--workspace", required=True)
    i.add_argument("--test", action="store_true", help="append the fixture adapter to every job (test workspaces only)")
    i.add_argument("--force", action="store_true")
    i.set_defaults(func=cmd_init)
    pl = sub.add_parser("plan", help="print the Apify actor call(s) for a job (no token, no network) - for the Apify MCP path")
    pl.add_argument("job")
    pl.add_argument("input")
    pl.add_argument("--workspace", default=".")
    pl.set_defaults(func=cmd_plan)
    ig = sub.add_parser("ingest", help="wrap items fetched via the Apify MCP into the standard envelope file")
    ig.add_argument("job")
    ig.add_argument("input")
    ig.add_argument("--actor", required=True)
    ig.add_argument("--items-file", required=True)
    ig.add_argument("--workspace", required=True)
    ig.set_defaults(func=cmd_ingest)
    c = sub.add_parser("check")
    c.add_argument("--workspace", required=True)
    c.set_defaults(func=cmd_check)
    args = p.parse_args()
    try:
        args.func(args)
    except gw.Stop as e:   # money cap reached: stop and ask, never spend
        print(e, file=sys.stderr)
        sys.exit(4)


if __name__ == "__main__":
    main()
