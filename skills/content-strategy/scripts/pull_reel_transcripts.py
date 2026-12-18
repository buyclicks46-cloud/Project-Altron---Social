"""STEP 1B / 3B: one Apify run of steadyfetch/instagram-reel-transcript-scraper, merged into
02-content-plan/_research/{slug}-reel-transcripts.json with an outlier multiple per reel.

Key fallback: runs with APIFY_TOKEN. If that account is refused (bad key, out of credit) or the run stops at the
account's daily transcript allowance, the handles still short of their reels are run once more with APIFY_TOKEN_2
(a second, genuinely separate account), when that key exists. Spend stays capped per run (--cap, default USD 2).

  python pull_reel_transcripts.py <workspace> --handles a,b,c [--per-handle 12] [--reel-urls u1,u2] [--purpose repurpose] [--cap 2]
"""
import argparse, datetime, json, os, pathlib, statistics, sys, time

HERE = pathlib.Path(__file__).resolve().parent
for p in (HERE.parents[1] / "brand-connect" / "scripts", HERE.parents[2] / "0 Pillars" / "brand-connect" / "scripts"):
    if p.is_dir():
        sys.path.insert(0, str(p))
from eligoo_secrets import find_secret  # noqa: E402
for p in (HERE.parents[1] / "harness-layer" / "scripts", HERE.parents[2] / "0 Pillars" / "harness-layer" / "scripts"):
    if (p / "gateway.py").exists():
        sys.path.insert(0, str(p))
        break
import gateway as gw  # noqa: E402  (retries, money cap, saved results, black box)

WS = None   # the client folder, set in main()

API = os.environ.get("APIFY_BASE", "https://api.apify.com/v2")  # env override is for tests with a fake server
ACTOR = "steadyfetch~instagram-reel-transcript-scraper"


class AccountError(Exception):
    pass


def call(token, url, body=None, paid=False):
    """paid=True is the run start (money cap, retries, black box). Everything else is free and only retried."""
    hdr = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    data = json.dumps(body).encode() if body is not None else None
    one = lambda: gw.http("POST" if data is not None else "GET", url, hdr, data, 120)
    if paid:
        code, raw = gw.paid(WS, "pull_reel_transcripts/apify", "apify", ACTOR, "scrape", one, request=data or b"", use_cache=False)
    else:
        code, raw, _h, _n = gw.retry(one)
    if code >= 400 or code == 0:
        msg = f"HTTP {code}: {raw.decode('utf-8', 'replace')[:200]}"
        if code in (401, 402, 403, 429):
            raise AccountError(msg)
        raise RuntimeError(msg)
    return json.loads(raw)


def run_once(token, inp, cap):
    """Same request within a day = the saved result. A run still going at max_wait_s keeps its id: the next call waits on it."""
    ck = gw.cache_key("apify", ACTOR, {"in": inp, "cap": cap})
    hit = gw.cache_get(WS, ck, 24 * 3600)
    if hit is not None:
        gw.log_call(WS, "pull_reel_transcripts/apify", "apify", ACTOR, "scrape", "OK", reason="reused saved result", cached=True)
        d = json.loads(hit)
        return d["meta"], d["items"]
    saved = gw.cache_get(WS, ck + "-run")
    if saved:
        run = call(token, f"{API}/actor-runs/{saved.decode()}")["data"]
    else:
        run = call(token, f"{API}/acts/{ACTOR}/runs?maxTotalChargeUsd={cap}", inp, paid=True)["data"]
        gw.cache_put(WS, ck + "-run", run["id"].encode())
    rid = run["id"]

    def poll():
        r = call(token, f"{API}/actor-runs/{rid}")["data"]
        return None if r["status"] in ("READY", "RUNNING") else r
    run = gw.wait_until(poll, gw.max_wait(WS, "scrape", "apify", 1800), 15, rid)   # raises Pending: re-run to keep waiting
    gw._cache_path(WS, ck + "-run").unlink(missing_ok=True)
    gw.log_cost(WS, "pull_reel_transcripts/apify", "apify", ACTOR, "scrape", run.get("usageTotalUsd"), f"run {rid} {run['status']}")
    items = call(token, f"{API}/datasets/{run['defaultDatasetId']}/items?clean=true")
    items = items if isinstance(items, list) else items.get("data", items.get("items", []))
    meta = {"run_id": run["id"], "date": datetime.date.today().isoformat(), "status": run["status"],
            "usage_usd": run.get("usageTotalUsd")}
    if not hit_allowance(items):  # a limit-cut result must not be reused: a retry with a new key would get it back
        gw.cache_put(WS, ck, json.dumps({"meta": meta, "items": items}, ensure_ascii=False).encode())
    return meta, items


def handle_of(x):
    return (x.get("handle") or x.get("ownerUsername") or "").lstrip("@").lower()


def hit_allowance(items):
    return any(not handle_of(x) and x.get("status") in ("stopped_at_limit", "input_note") for x in items)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("workspace")
    ap.add_argument("--handles", default="")
    ap.add_argument("--per-handle", type=int, default=12)
    ap.add_argument("--reel-urls", default="")
    ap.add_argument("--purpose", default=None)
    ap.add_argument("--cap", type=float, default=2.0)
    a = ap.parse_args()
    ws = pathlib.Path(a.workspace)
    global WS
    WS = str(ws.resolve())
    handles = [h.strip().lstrip("@") for h in a.handles.split(",") if h.strip()]
    urls = [u.strip() for u in a.reel_urls.split(",") if u.strip()]
    keys = [(n, find_secret(n, workspace=str(ws))) for n in ("APIFY_TOKEN", "APIFY_TOKEN_2")]
    keys = [(n, t) for n, t in keys if t]
    if not keys:
        sys.exit("APIFY_TOKEN not found: run /altron-agent (its first step connects this client's accounts)")

    runs, got = [], []
    todo_handles, todo_urls = handles, urls
    for i, (name, token) in enumerate(keys):
        inp = {"handles": todo_handles, "maxReelsPerHandle": a.per_handle, "reelUrls": todo_urls,
               "includeOnScreenText": True}
        try:
            meta, items = run_once(token, inp, a.cap)
        except AccountError as e:
            print(f"{name} refused at account level ({e}).", flush=True)
            if i + 1 < len(keys):
                continue
            raise
        meta["key"] = name
        runs.append(meta)
        got += items
        last = items
        print(f"{name}: run {meta['run_id']} {meta['status']} USD {meta['usage_usd']}, {len(items)} rows", flush=True)
        if not hit_allowance(items) or i + 1 >= len(keys):
            break
        done = {}
        for x in got:
            if handle_of(x):
                done[handle_of(x)] = done.get(handle_of(x), 0) + 1
        seen_urls = {x.get("postUrl") for x in got}
        todo_handles = [h for h in handles if done.get(h.lower(), 0) < a.per_handle]
        todo_urls = [u for u in urls if u not in seen_urls]
        if not todo_handles and not todo_urls:
            break
        # shortcut: a short handle is re-run from the top, so its first reels are transcribed (and charged) again
        print(f"{name} hit its daily allowance; running {todo_handles + todo_urls} with {keys[i + 1][0]}", flush=True)

    if a.purpose:
        for x in got:
            x["purpose"] = a.purpose
    out = ws / "02-content-plan" / "_research" / f"{ws.name.lower()}-reel-transcripts.json"
    old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    by_code = {x.get("shortCode"): x for x in old.get("reels", []) + got if x.get("shortCode")}
    reels = list(by_code.values())
    if a.purpose:  # tag every requested link, including one already in the file
        for u in urls:
            code = u.split("?")[0].rstrip("/").split("/")[-1]
            if code in by_code:
                by_code[code]["purpose"] = a.purpose
    plays = lambda x: x.get("plays") or x.get("videoPlayCount") or 0
    per = {}
    for x in reels:
        per.setdefault(handle_of(x), []).append(plays(x))
    med = {h: statistics.median(v) for h, v in per.items() if v}
    for x in reels:
        m = med.get(handle_of(x))
        x["outlier_multiple"] = round(plays(x) / m, 2) if m else None
    notes = [x for x in got if not x.get("shortCode")]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"date": datetime.date.today().isoformat(), "runs": old.get("runs", []) + runs,
                               "reels": reels, "notes": notes}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"saved {len(reels)} reels -> {out}")
    if runs and hit_allowance(last):  # only the final run decides; an earlier key's limit was already handed over
        print("WARNING: the last run stopped at the account's daily allowance; some reels are missing.")


if __name__ == "__main__":
    try:
        main()
    except gw.Stop as e:   # money cap reached (4) or a run still going (3): stop, never pay again
        print(e)
        sys.exit(3 if isinstance(e, gw.Pending) else 4)
