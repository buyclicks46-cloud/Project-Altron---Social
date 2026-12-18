"""Money report for one client: what the paid calls in _system/logs/{slug}-runs.jsonl cost, per month, provider and kind.

Usage:
  cost_report.py <ws>                  totals; old $0 lines estimated from references/prices.json
  cost_report.py <ws> --apify-actual   also read the real Apify charges from the Apify account(s) (free, read only)
  cost_report.py selftest

Three kinds of money, never mixed up:
  recorded  = the gateway wrote the price (vendor reply, price list x real units, or an Apify run's final charge)
  estimated = an old line written before prices were logged: price list x assumed units per call (prices.json)
  unknown   = no price in the list for that provider/model: add one to prices.json
Writes _system/logs/{slug}-cost-report.md and prints the same text. Changes nothing else.
"""
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gateway as gw  # noqa: E402
import ledger  # noqa: E402


def estimate_old(line, prices):
    """(usd, note) for a pre-pricing line, from assumed units per call. (None, why) when it cannot be estimated."""
    e = (prices.get(line.get("provider")) or {}).get(line.get("model")) or (prices.get(line.get("provider")) or {}).get("*")
    if not isinstance(e, dict) or "price" not in e:
        return None, "no price in prices.json"
    u = 1.0 if e["unit"] in ("call", "image") else (prices.get("assumed_units_per_call") or {}).get(e["unit"])
    if u is None:
        return None, f"no assumed units for {e['unit']}"
    fx = prices.get("INR_per_USD", 88) if e.get("currency") == "INR" else 1
    return u * e["price"] / fx, f"{u} {e['unit']}/call assumed"


def tally(lines, prices):
    """{month: {(provider, kind): {calls, recorded, estimated, unknown, apify_old}}}"""
    out = defaultdict(lambda: defaultdict(lambda: {"calls": 0, "recorded": 0.0, "estimated": 0.0, "unknown": 0, "apify_old": 0}))
    for r in lines:
        if r.get("event") not in ("call", "cost") or r.get("status") != "OK" or r.get("cached"):
            continue
        b = out[(r.get("ts") or "")[:7]][(r.get("provider"), r.get("kind"))]
        usd = float(r.get("cost_usd") or 0)
        if r.get("event") == "cost":                        # an Apify run's final charge
            b["recorded"] += usd
            continue
        b["calls"] += 1
        src = r.get("cost_source")
        if src is not None:                                 # written by the pricing gateway
            b["recorded"] += usd
            b["unknown"] += src == "unknown"
        elif usd > 0:                                       # an old line whose caller passed a price
            b["recorded"] += usd
        elif r.get("provider") == "apify":
            b["apify_old"] += 1                             # only the Apify account knows these
        else:
            est, _ = estimate_old(r, prices)
            if est is None:
                b["unknown"] += 1
            else:
                b["estimated"] += est
    return out


def apify_actual(ws):
    """{month: usd} per Apify account, from the account's run list (free GET). Covers the WHOLE account, every client."""
    for p in (HERE.parents[1], HERE.parents[2]):
        if (p / "brand-connect" / "scripts").is_dir():
            sys.path.insert(0, str(p / "brand-connect" / "scripts"))
    from eligoo_secrets import find_secret
    res = {}
    for name in ("APIFY_TOKEN", "APIFY_TOKEN_2"):
        tok = find_secret(name, workspace=str(ws))
        if not tok:
            continue
        hdr, months, off = {"Authorization": "Bearer " + tok}, defaultdict(float), 0
        while True:
            code, raw, _h, _n = gw.retry(lambda: gw.http("GET", f"https://api.apify.com/v2/actor-runs?limit=1000&offset={off}", hdr))
            if code != 200:
                res[name] = f"could not read (HTTP {code})"
                break
            items = json.loads(raw)["data"]["items"]
            for it in items:
                months[(it.get("startedAt") or "")[:7]] += float(it.get("usageTotalUsd") or 0)
            if len(items) < 1000:
                res[name] = dict(months)
                break
            off += 1000
    return res


def render(ws, out, prices, apify=None):
    fx = prices.get("INR_per_USD", 88)
    rs = lambda usd: f"₹{usd * fx:,.0f}"
    L = [f"# Cost report: {ws.name}", f"Written {datetime.now():%Y-%m-%d %H:%M}. USD 1 = ₹{fx} (prices.json).", "",
         "- **Recorded**: price written at the time of the call. **Estimated**: old line, price list x assumed units per call.",
         "- **Unknown**: no price in prices.json. **Apify (old)**: runs logged before prices; real figure below, from the Apify account.", ""]
    grand_r = grand_e = 0.0
    for month in sorted(out):
        rows = out[month]
        tr, te = sum(v["recorded"] for v in rows.values()), sum(v["estimated"] for v in rows.values())
        grand_r, grand_e = grand_r + tr, grand_e + te
        L += [f"## {month or 'no date'}: recorded ${tr:.2f} ({rs(tr)}) + estimated ${te:.2f} ({rs(te)})", "",
              "| Provider | Kind | Paid calls | Recorded | Estimated | Unknown | Apify (old) |", "|---|---|---|---|---|---|---|"]
        for (prov, kind), v in sorted(rows.items(), key=lambda kv: -(kv[1]["recorded"] + kv[1]["estimated"])):
            L.append(f"| {prov} | {kind} | {v['calls']} | ${v['recorded']:.2f} | ${v['estimated']:.2f} | {v['unknown'] or ''} | {v['apify_old'] or ''} |")
        L.append("")
    L += [f"## All months: recorded ${grand_r:.2f} ({rs(grand_r)}) + estimated ${grand_e:.2f} ({rs(grand_e)})", ""]
    if apify is not None:
        L += ["## Apify, real charges from the account (every client on that account, not only this one)", ""]
        if not apify:
            L.append("No Apify token found for this client.")
        for name, m in apify.items():
            if isinstance(m, str):
                L.append(f"- {name}: {m}")
                continue
            for month in sorted(m):
                L.append(f"- {name} {month}: ${m[month]:.2f} ({rs(m[month])})")
        L.append("")
    L += ["Estimated lines assume per call: " + ", ".join(f"{k} = {v}" for k, v in (prices.get("assumed_units_per_call") or {}).items()
                                                        if not k.startswith("_")) + ". Edit them in prices.json if they look wrong."]
    return "\n".join(L) + "\n"


def main():
    if sys.argv[1:] == ["selftest"]:
        return selftest()
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ws = ledger.ws_path(sys.argv[1])
    prices = gw.load_prices()
    text = render(ws, tally(ledger.read_lines(ws), prices), prices, apify_actual(ws) if "--apify-actual" in sys.argv else None)
    dest = ledger.log_path(ws).with_name(f"{ledger.client_slug(ws)}-cost-report.md")
    dest.write_text(text, encoding="utf-8")
    print(text)
    print(f"saved: {dest}")


def selftest():
    P = {"INR_per_USD": 100, "assumed_units_per_call": {"1k_chars": 0.5},
         "sarvam": {"bulbul:v3": {"unit": "1k_chars", "price": 4.0, "currency": "INR"}}}
    lines = [
        {"ts": "2026-11-02", "event": "call", "status": "OK", "provider": "sarvam", "model": "bulbul:v3", "kind": "tts", "cost_usd": 0.0},
        {"ts": "2026-11-03", "event": "call", "status": "OK", "provider": "sarvam", "model": "bulbul:v3", "kind": "tts", "cost_usd": 0.0, "cached": True},
        {"ts": "2026-11-04", "event": "call", "status": "FAILED", "provider": "sarvam", "model": "bulbul:v3", "kind": "tts", "cost_usd": 0.0},
        {"ts": "2026-11-05", "event": "call", "status": "OK", "provider": "apify", "model": "a", "kind": "scrape", "cost_usd": 0.0},
        {"ts": "2026-12-01", "event": "call", "status": "OK", "provider": "muapi", "model": "m", "kind": "t2i", "cost_usd": 0.05, "cost_source": "vendor"},
        {"ts": "2026-12-01", "event": "call", "status": "OK", "provider": "apify", "model": "a", "kind": "scrape", "cost_usd": 0.0, "cost_source": "apify-at-end"},
        {"ts": "2026-12-01", "event": "cost", "status": "OK", "provider": "apify", "model": "a", "kind": "scrape", "cost_usd": 0.3},
        {"ts": "2026-12-02", "event": "call", "status": "OK", "provider": "zz", "model": "q", "kind": "tts", "cost_usd": 0.0, "cost_source": "unknown"},
    ]
    t = tally(lines, P)
    nov, dec = t["2026-11"], t["2026-12"]
    assert nov[("sarvam", "tts")]["calls"] == 1 and abs(nov[("sarvam", "tts")]["estimated"] - 0.02) < 1e-9   # 0.5k chars x ₹4 / 100
    assert nov[("apify", "scrape")]["apify_old"] == 1 and nov[("apify", "scrape")]["recorded"] == 0
    assert dec[("muapi", "t2i")]["recorded"] == 0.05 and dec[("apify", "scrape")]["recorded"] == 0.3
    assert dec[("apify", "scrape")]["calls"] == 1 and dec[("zz", "tts")]["unknown"] == 1
    assert "recorded $0.35" in render(Path("x"), t, P)
    print("cost_report selftest OK")


if __name__ == "__main__":
    main()
