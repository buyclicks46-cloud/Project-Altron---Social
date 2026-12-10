"""Minimal Higgsfield REST client: upload, estimate, submit, poll. Key from the brand's _system/.env, never printed:
HIGGSFIELD_API_KEY=<key id>:<key secret>   (https://console.higgsfield.ai, API keys; the secret is shown once)
  python higgsfield_rest.py <ws> upload <image>                 -> prints the hosted URL (png, jpg, webp)
  python higgsfield_rest.py <ws> estimate <model> <body.json>   -> price or rate text; generates nothing
  python higgsfield_rest.py <ws> submit <model> <body.json> [--kind t2i|i2i|i2v] [--fresh]   -> request_id
  python higgsfield_rest.py <ws> poll <request_id> [--wait]     -> status; on completed: video.url or images[].url
  python higgsfield_rest.py selftest                            (no network, no key)
<model> is the endpoint path, e.g. bytedance/seedance-2.0/image-to-video. Paid calls go through harness-layer's
gateway.py (money cap, retries, saved results, black box). A submit carries an Idempotency-Key made from model + body,
so a retry or a re-run of the same job cannot be charged twice; --fresh asks for a new generation.
Written from docs.higgsfield.ai (llms-full.txt) on 2026-12-01. Upload and estimate ran live 2026-12-01; submit and poll have not.
"""
import json, os, pathlib, ssl, sys, uuid

API = os.environ.get("HIGGSFIELD_API", "https://api.higgsfield.ai")  # env override is for tests with a fake server
TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
DONE = ("completed", "failed", "nsfw", "canceled")


def _load_gateway():
    here = pathlib.Path(__file__).resolve()
    for p in (here.parents[2] / "harness-layer" / "scripts", here.parents[3] / "0 Pillars" / "harness-layer" / "scripts"):
        if (p / "gateway.py").exists():
            sys.path.insert(0, str(p))
            import gateway
            return gateway
    sys.exit("blocked: the harness-layer skill (it holds the gateway) is not installed. Run /sync-skills.")


def idem_key(model, body, fresh=False):
    return str(uuid.uuid4() if fresh else uuid.uuid5(uuid.NAMESPACE_URL, model + "\n" + body.decode("utf-8")))


def parse(code, raw):
    text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw
    try:
        return code, json.loads(text or "{}")
    except ValueError:
        return code, {"error": text[:400]}


def main(argv):
    gw = _load_gateway()
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "brand-connect" / "scripts"))
    from eligoo_secrets import find_secret
    import certifi
    ctx = ssl.create_default_context(cafile=certifi.where())  # verification stays on
    ws, cmd = argv[0], argv[1]
    key = find_secret("HIGGSFIELD_API_KEY", workspace=ws)
    if not key or ":" not in key:
        sys.exit("HIGGSFIELD_API_KEY (as keyid:keysecret) not found in the workspace _system/.env")

    def attempt(method, url, body=None, headers=None, auth=True):
        h = {"User-Agent": "render-client/1.0", **({"Authorization": "Key " + key} if auth else {}), **(headers or {})}
        return lambda: gw.http(method, url, h, body, 180, ctx)

    def free(method, url, body=None, headers=None, auth=True):
        code, raw, _h, _n = gw.retry(attempt(method, url, body, headers, auth))
        return parse(code, raw)

    js_head = {"Content-Type": "application/json"}
    try:
        if cmd == "upload":
            p = pathlib.Path(argv[2])
            kind = TYPES.get(p.suffix.lower()) or sys.exit("upload takes png, jpg or webp")
            code, js = free("POST", f"{API}/files/generate-upload-url", json.dumps({"content_type": kind}).encode(), js_head)
            if code >= 300:
                sys.exit(f"{code} {json.dumps(js)}")
            code2, js2 = free("PUT", js["upload_url"], p.read_bytes(), js["upload_headers"], auth=False)  # never send the key to storage
            if code2 >= 300:
                sys.exit(f"upload failed: {code2} {json.dumps(js2)}")
            print(js["public_url"])
        elif cmd in ("estimate", "submit"):
            model, body = argv[2].strip("/"), pathlib.Path(argv[3]).read_bytes()
            if cmd == "estimate":
                code, js = free("POST", f"{API}/estimate/{model}", body, js_head)
            else:
                fresh = "--fresh" in argv
                kind = argv[argv.index("--kind") + 1] if "--kind" in argv else ("i2v" if "video" in model or "frame" in model else "t2i")
                head = {**js_head, "Idempotency-Key": idem_key(model, body, fresh)}
                code, js = parse(*gw.paid(ws, "higgsfield_rest/submit", "higgsfield", model, kind,
                                          attempt("POST", f"{API}/{model}", body, head), request=body, use_cache=not fresh))
            print(code, json.dumps(js))
            if code >= 300:
                sys.exit(1)
        elif cmd == "poll":
            rid = argv[2]

            def poll():
                code, js = free("GET", f"{API}/requests/{rid}/status")
                if "--wait" not in argv or code >= 400 or js.get("status") in DONE:
                    return code, js
                return None

            code, js = gw.wait_until(poll, gw.max_wait(ws, "render", "image_to_video", 1200), 8, rid)
            print(code, json.dumps(js))
            if code >= 300 or js.get("status") in DONE[1:]:
                sys.exit(1)
        else:
            sys.exit(__doc__)
    except gw.Pending as e:
        print(e); sys.exit(3)
    except gw.Stop as e:
        print(e); sys.exit(4)


def selftest():
    b = b'{"prompt":"x"}'
    assert idem_key("m", b) == idem_key("m", b), "the same job must reuse its key"
    assert idem_key("m", b) != idem_key("m", b'{"prompt":"y"}') and idem_key("m", b, True) != idem_key("m", b, True)
    assert parse(200, b'{"a":1}') == (200, {"a": 1}) and parse(500, b"oops")[1] == {"error": "oops"}
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["selftest"]:
        selftest()
    elif len(sys.argv) < 3:
        sys.exit(__doc__)
    else:
        main(sys.argv[1:])
