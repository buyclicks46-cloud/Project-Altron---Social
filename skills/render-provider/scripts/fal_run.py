"""Run a render pack (_system/render/{stem}/render.json) on fal.ai, resumably. Stdlib only.

Usage: python fal_run.py <render.json> [--only <item_id>] [--images-only] [--parallel]
       python fal_run.py --check-key          # free: 0 = key accepted, 1 = rejected (401)

Why: render-flow.md §D asks for submit -> record job id -> wait -> download for every image and clip.
Doing that by hand for a reel (10 keyframes + 5 clips) is error-prone, so this does it with the same
rules: the job's status/response URLs are written to the manifest before waiting (a crash or timeout
resumes by polling, never by paying twice), a file already on disk is skipped, and the model that
actually rendered each output is recorded.

Field names come from _system/render-provider.json, never from this file:
  text_to_image:  {"model", "size_field", "sizes": {"3:4": <value>, ...}, "extra": {...}}
  image_to_image: {"model", "image_field", "aspect_field", "extra": {...}}
  image_to_video: {"model", "start_field", "end_frame_param", "durations": [5, 10], "duration_as_string", "extra"}
Local reference files (style refs, logo) are sent as data URIs; earlier outputs ("@item/name") use their fal URL.
Credentials: FAL_KEY from the environment or the client's _system/.env (brand-connect/scripts/eligoo_secrets.py); never printed.
"""
import base64
import json
import mimetypes
import os
import sys
import threading
import time
import urllib.error
import urllib.request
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

BASE = os.environ.get("FAL_BASE", "https://queue.fal.run")  # env override is for tests with a fake server


START = Path.cwd()  # main() points this at the render manifest, so the client's _system/.env is found from any folder


def key():
    k = _find_secret("FAL_KEY", START, walk_up=3)
    if not k:
        sys.exit("blocked_missing_secret: FAL_KEY not found. Run the /brand-connect check (connect_check.py <client folder>) to see what is missing.")
    return k


def _ws():
    """The client folder: the parent of the _system folder the manifest lives in (else the manifest's folder)."""
    for p in START.parents:
        if p.name == "_system":
            return p.parent
    return START.parent


def call(url, body=None, kind=None, model="fal"):
    """GET = free status/result (retries only). POST = the paid submit: money cap, retries, black-box line (kind = t2i/i2i/i2v)."""
    hdr = {"Authorization": f"Key {key()}", "Content-Type": "application/json"}
    data = json.dumps(body).encode() if body is not None else None
    one = lambda: gw.http("POST" if data is not None else "GET", url, hdr, data, 120)
    if data is not None:
        code, raw = gw.paid(_ws(), "fal_run/submit", "fal", model, kind or "i2v", one, request=data, use_cache=False)
    else:
        code, raw, _h, _n = gw.retry(one)
    if code >= 400 or code == 0:
        raise RuntimeError(f"HTTP {code}: {raw.decode(errors='replace')[:800]}")
    return json.loads(raw.decode())


def data_uri(path):
    mime = mimetypes.guess_type(str(path))[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(Path(path).read_bytes()).decode()


_LOCK = threading.RLock()


def save(manifest, path):
    with _LOCK:
        Path(path).write_text(json.dumps(manifest, indent=1), encoding="utf-8")


def run_job(job, model, payload, manifest, mpath, pick_url, kind=None):
    """Submit (unless a job is already recorded), wait, download. Mutates `job` and saves after each change."""
    if Path(job["file"]).exists():
        job["status"] = "done"
        return
    if not job.get("job"):
        r = call(f"{BASE}/{model}", payload, kind or job.get("op", "i2v"), model)
        job.update(job=r["request_id"], status_url=r.get("status_url"), response_url=r.get("response_url"),
                   model=model, status="submitted")
        save(manifest, mpath)
        print(f"  submitted {job['file']} on {model} ({r['request_id']})", flush=True)
    for _ in range(max(1, gw.max_wait(_ws(), "render", "wait", 1200) // 5)):  # providers.json render.wait.max_wait_s, default ~20 min
        st = call(job["status_url"])
        if st.get("status") == "COMPLETED":
            break
        if st.get("status") in ("FAILED", "ERROR"):
            job["status"] = "failed"
            save(manifest, mpath)
            raise RuntimeError(f"job failed: {json.dumps(st)[:500]}")
        gw._sleep(5)
    else:
        save(manifest, mpath)
        sys.exit(f"PENDING {job['job']} - re-run to keep polling; do not resubmit")
    res = call(job["response_url"])
    url = pick_url(res)
    urllib.request.urlretrieve(url, job["file"])
    job.update(url=url, status="done")
    save(manifest, mpath)
    print(f"  done {job['file']}", flush=True)


def check_key():
    """Free key test: a status lookup for a job id that cannot exist. A valid key gets 404, a bad key 401."""
    req = urllib.request.Request(f"{BASE}/fal-ai/gpt-image-2/requests/00000000-0000-0000-0000-000000000000/status",
                                 headers={"Authorization": f"Key {key()}"})
    try:
        urllib.request.urlopen(req, timeout=30)
        return True
    except urllib.error.HTTPError as e:
        return e.code != 401


def run_clip(item, cfg, m, mpath):
    clip, c = item["clip"], cfg["image_to_video"]
    imgs = {i["name"]: i for i in item["images"]}
    start, end = imgs[clip["start"]], imgs.get(clip.get("end") or "")
    need = item.get("duration", 5)
    clip["end_frame_honoured"] = bool(end and c.get("end_frame_param"))
    skipped = [f for f in c.get("fallbacks", []) if f not in gw.backups(c.get("fallbacks"))]
    if skipped:
        print(f"  {item['id']}: {len(skipped)} backup model(s) not used: each needs \"same_kind\": true in providers.json", flush=True)
    for k, alt in enumerate([c] + gw.backups(c.get("fallbacks"))):
        d = min([x for x in alt["durations"] if x >= need] or [max(alt["durations"])])
        payload = {"prompt": clip["motion"], alt["start_field"]: start.get("url") or data_uri(start["file"]),
                   "duration": str(d) if alt.get("duration_as_string") else d, **alt.get("extra", {})}
        if end and alt.get("end_frame_param"):
            payload[alt["end_frame_param"]] = end.get("url") or data_uri(end["file"])
        if k:  # next model in the chain: its own field names, a fresh job
            clip.update(job=None, status="planned")
            print(f"  {item['id']}: falling back to {alt['model']}", flush=True)
        try:
            run_job(clip, alt["model"], payload, m, mpath, lambda r: r["video"]["url"])
            return
        except RuntimeError as e:  # hard API error (render-flow section D): try the next same-kind model
            if any(f"HTTP {x}" in str(e) for x in (400, 401, 402, 403)):
                raise  # a wrong key, plan or request is not fixed by another model
            clip.setdefault("errors", []).append(f"{alt['model']}: {e}"[:600])
            save(m, mpath)
            print(f"  {item['id']}: {alt['model']} failed: {str(e)[:200]}", flush=True)
    raise RuntimeError(f"{item['id']}: every image-to-video model failed; see clip.errors in the manifest")


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if "--check-key" in a:
        ok = check_key()
        print("fal key: OK" if ok else "fal key: REJECTED (401 invalid key credentials)")
        sys.exit(0 if ok else 1)
    mpath = a[0]
    global START
    START = Path(mpath).resolve()
    only = a[a.index("--only") + 1] if "--only" in a else None
    images_only = "--images-only" in a
    parallel = "--parallel" in a
    m = json.loads(Path(mpath).read_text(encoding="utf-8"))
    if m.get("source"):
        os.environ["ELIGOO_PLAN"] = m["source"]  # the design file this pack came from: the paid-picture door asks if it was checked
    cfg = m["provider_config"]
    aspect = m["aspect"]
    by_name = {}
    clip_items = []

    for item in m["items"]:
        if only and item["id"] != only:
            for img in item.get("images", []):
                by_name[f"{item['id']}/{img['name']}"] = img
            continue
        print(f"{item['id']}:", flush=True)
        for img in item.get("images", []):
            if img["op"] == "t2i":
                c = cfg["text_to_image"]
                payload = {"prompt": img["prompt"], **c.get("extra", {})}
                payload[c["size_field"]] = c["sizes"][aspect]
            else:
                c = cfg["image_to_image"]
                refs = img.get("refs") or []
                if not refs:
                    sys.exit(f"{item['id']}/{img['name']}: i2i with no refs")
                vals = []                            # every reference, in the order the prompt names them (only the first was sent until 2026-12-03)
                for ref in refs[:c.get("max_refs") or 16] if c.get("image_field_is_list") else refs[:1]:
                    src = by_name[ref[1:]] if ref.startswith("@") else None
                    vals.append((src.get("url") or data_uri(src["file"])) if src else data_uri(ref))
                payload = {"prompt": img["prompt"], c["image_field"]: vals if c.get("image_field_is_list") else vals[0],
                           **c.get("extra", {})}
                if c.get("aspect_field"):
                    payload[c["aspect_field"]] = aspect
                if c.get("size_field"):
                    payload[c["size_field"]] = c["sizes"][aspect]
            run_job(img, c["model"], payload, m, mpath, lambda r: r["images"][0]["url"])
            by_name[f"{item['id']}/{img['name']}"] = img
        if item.get("clip") and not images_only:
            if parallel:
                clip_items.append(item)  # submitted together below, once every still it needs exists
            else:
                run_clip(item, cfg, m, mpath)
    if clip_items:
        from concurrent.futures import ThreadPoolExecutor
        print(f"submitting {len(clip_items)} clips in parallel", flush=True)
        with ThreadPoolExecutor(max_workers=len(clip_items)) as ex:
            errs = [f.exception() for f in [ex.submit(run_clip, it, cfg, m, mpath) for it in clip_items]]
        errs = [e for e in errs if e]
        if errs:
            sys.exit("; ".join(str(e) for e in errs))
    print("all jobs done")


if __name__ == "__main__":
    main()
