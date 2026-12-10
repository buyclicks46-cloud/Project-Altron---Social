"""Minimal fal.ai queue client (stdlib only) — submit / status / result / download.

UNTESTED against a live account as of 2026-09-19 (no FAL_KEY configured yet). First real use:
run one `submit` + `wait` by hand and fix anything that differs before trusting it in a render.

Credentials: FAL_KEY in the environment or the workspace .env (never hard-code, never print it).

Usage:
  python fal_queue.py submit <model_id> '<json input>' --ws <client folder> --kind t2i|i2i|i2v   -> prints {"request_id", "status_url", "response_url"}
  python fal_queue.py wait   <model_id> <request_id> [--every 10] [--max 90]  -> prints the result JSON
  python fal_queue.py download <url> <out_file>

fal's queue API: POST https://queue.fal.run/{model_id} with header "Authorization: Key $FAL_KEY";
the response carries status_url / response_url for polling. Input field names (image_url,
end_image_url / tail_image_url, prompt, duration, aspect_ratio ...) differ per model — read the
model's page on fal.ai and record the mapping in _system/render-provider.json, don't guess.

Paid submits go through harness-layer/scripts/gateway.py (retries, money cap from the client's _system/routine.json,
black-box line), so submit needs --ws and --kind. Status and result calls are free and only retried.
"""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path


def _load_gateway():
    here = Path(__file__).resolve()
    for p in (here.parents[2] / "harness-layer" / "scripts", here.parents[3] / "0 Pillars" / "harness-layer" / "scripts"):
        if (p / "gateway.py").exists():
            sys.path.insert(0, str(p))
            import gateway
            return gateway
    sys.exit("blocked: the harness-layer skill (it holds the gateway) is not installed. Run /sync-skills.")


gw = _load_gateway()

BASE = os.environ.get("FAL_BASE", "https://queue.fal.run")  # env override is for tests with a fake server


def key():
    k = os.environ.get("FAL_KEY")
    if not k and Path(".env").exists():
        for line in Path(".env").read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("FAL_KEY="):
                k = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not k:
        sys.exit("FAL_KEY not set (env or ./.env)")
    return k


def call(url, body=None, ws=None, kind=None, model="fal"):
    hdr = {"Authorization": f"Key {key()}", "Content-Type": "application/json"}
    data = json.dumps(body).encode() if body is not None else None
    one = lambda: gw.http("POST" if data is not None else "GET", url, hdr, data, 60)
    try:
        if data is not None:
            code, raw = gw.paid(ws, "fal_queue/submit", "fal", model, kind, one, request=data, use_cache=False)
        else:
            code, raw, _h, _n = gw.retry(one)
    except gw.Stop as e:
        sys.exit(str(e))
    if code >= 400 or code == 0:
        sys.exit(f"HTTP {code}: {raw.decode(errors='replace')[:500]}")
    return json.loads(raw.decode())


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "submit":
        if "--ws" not in a or "--kind" not in a:
            sys.exit("submit is a paid call: add --ws <client folder> --kind t2i|i2i|i2v (the money cap lives in that folder)")
        r = call(f"{BASE}/{a[1]}", json.loads(a[2]), a[a.index("--ws") + 1], a[a.index("--kind") + 1], a[1])
        print(json.dumps({k: r.get(k) for k in ("request_id", "status_url", "response_url")}))
    elif a[0] == "wait":
        model, rid = a[1], a[2]
        every = int(a[a.index("--every") + 1]) if "--every" in a else 10
        tries = int(a[a.index("--max") + 1]) if "--max" in a else 90
        root = model.split("/")[0] + "/" + model.split("/")[1] if model.count("/") >= 1 else model
        for _ in range(tries):
            st = call(f"{BASE}/{root}/requests/{rid}/status")
            if st.get("status") == "COMPLETED":
                print(json.dumps(call(f"{BASE}/{root}/requests/{rid}")))
                return
            if st.get("status") in ("FAILED", "ERROR"):
                sys.exit(json.dumps(st))
            gw._sleep(every)
        sys.exit(json.dumps({"status": "PENDING", "request_id": rid, "note": "still running — resume by polling this id, do not resubmit"}))
    elif a[0] == "download":
        urllib.request.urlretrieve(a[1], a[2])
        print(a[2])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
