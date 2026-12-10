"""Minimal Muapi REST client: upload, submit, poll. Key from the brand's _system/.env (MUAPI_KEY), never printed.
  python muapi_rest.py <ws> upload <file>
  python muapi_rest.py <ws> submit <model> <json-body-file> [--kind t2i|i2i|i2v] [--fresh]   -> prints request_id
  python muapi_rest.py <ws> poll <request_id> [--wait]           -> prints result json
All paid calls go through harness-layer/scripts/gateway.py: retries (408/429/5xx/network only), money cap, saved results
(--fresh skips the saved result, for a deliberate re-roll), black-box line. --wait ends as PENDING at max_wait_s
(providers.json render.<op>.max_wait_s, default 1200 s): re-run to keep waiting, do not submit again.
"""
import json, sys, uuid, pathlib, os, mimetypes


def _load_gateway():
    here = pathlib.Path(__file__).resolve()
    for p in (here.parents[2] / "harness-layer" / "scripts", here.parents[3] / "0 Pillars" / "harness-layer" / "scripts"):
        if (p / "gateway.py").exists():
            sys.path.insert(0, str(p))
            import gateway
            return gateway
    sys.exit("blocked: the harness-layer skill (it holds the gateway) is not installed. Run /sync-skills.")


gw = _load_gateway()
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "brand-connect" / "scripts"))
from eligoo_secrets import find_secret

import ssl, certifi
CTX = ssl.create_default_context(cafile=certifi.where())  # this PC's default CA store is out of date; verification stays on
API = os.environ.get("MUAPI_API", "https://api.muapi.ai/api/v1")  # env override is for tests with a fake server
ws, cmd = sys.argv[1], sys.argv[2]
KEY = find_secret("MUAPI_KEY", workspace=ws)
if not KEY:
    sys.exit("MUAPI_KEY not found in the workspace _system/.env")


def attempt(method, url, body=None, headers=None):
    return lambda: gw.http(method, url, {"x-api-key": KEY, **(headers or {})}, body, 180, CTX)


def parse(code, raw):
    text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw
    try:
        return code, json.loads(text or "{}")
    except ValueError:
        return code, {"error": text[:400]}


def free_req(method, url, body=None, headers=None):
    """Not paid (upload, status): retries only."""
    code, raw, _h, _n = gw.retry(attempt(method, url, body, headers))
    return parse(code, raw)


def kind_of(model):
    m = model.lower()
    return "i2v" if "video" in m else "i2i" if ("edit" in m or "image-to-image" in m) else "t2i"


try:
    if cmd == "upload":
        p = pathlib.Path(sys.argv[3]); b = "----" + uuid.uuid4().hex
        data = (f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{p.name}\"\r\n"
                f"Content-Type: {mimetypes.guess_type(p.name)[0] or 'application/octet-stream'}\r\n\r\n").encode() + p.read_bytes() + f"\r\n--{b}--\r\n".encode()
        code, js = free_req("POST", f"{API}/upload_file", data, {"Content-Type": f"multipart/form-data; boundary={b}"})
        print(code, json.dumps(js))
    elif cmd == "submit":
        model, body = sys.argv[3], pathlib.Path(sys.argv[4]).read_bytes()
        kind = sys.argv[sys.argv.index("--kind") + 1] if "--kind" in sys.argv else kind_of(model)
        code, raw = gw.paid(ws, "muapi_rest/submit", "muapi", model, kind,
                            attempt("POST", f"{API}/{model}", body, {"Content-Type": "application/json"}),
                            request=body, use_cache="--fresh" not in sys.argv)
        print(*parse(code, raw)[:1], json.dumps(parse(code, raw)[1]))
    elif cmd == "poll":
        rid = sys.argv[3]

        def poll():
            code, js = free_req("GET", f"{API}/predictions/{rid}/result")
            st = (js.get("status") or js.get("data", {}).get("status") or "").lower() if isinstance(js, dict) else ""
            if "--wait" not in sys.argv or st in ("completed", "succeeded", "failed", "error") or code >= 400:
                return code, js
            return None

        code, js = gw.wait_until(poll, gw.max_wait(ws, "render", "image_to_video", 1200), 8, rid)
        print(code, json.dumps(js))
except gw.Pending as e:
    print(e); sys.exit(3)
except gw.Stop as e:
    print(e); sys.exit(4)
