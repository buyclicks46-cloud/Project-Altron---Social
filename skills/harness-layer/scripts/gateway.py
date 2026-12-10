"""H2 one door for paid calls. Every script that pays a vendor (fal, Muapi, Sarvam, ElevenLabs, OpenAI, Apify) goes through here.

Rules (docs/harness-layer.md, "Gateway rules"):
  * retry only 408, 429, 5xx and network errors (code 0); waits 2, 4, 8, 16 s or Retry-After; never 400/401/402/403/404.
  * a backup model is used only if its providers.json entry is an object with "same_kind": true (backups()).
  * money cap checked before every paid call, from the client's _system/routine.json caps.max_jobs (routine-runner's
    rr_common.load_routine, same file gate.py reads). No routine.json, or no cap for the kind = the call is refused.
  * same request = same saved result (_system/cache/), so a job is never paid for twice.
  * every call is one line in the black box (ledger.py, event "call"). Keys are never stored.

Library use:  import gateway;  code, body = gateway.paid(ws, step, provider, model, kind, fn, request=<dict or bytes>)
  fn() does ONE attempt and returns (http_code, body[, headers]); body is bytes or str. Raise nothing for HTTP errors.
Tests: GATEWAY_FAKE_SLEEP=1 skips the waits. `python gateway.py selftest` runs the offline checks.
"""
import hashlib
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402

WAITS = (2, 4, 8, 16)
RETRY_CODES = {408, 429}          # plus every 5xx and code 0 (network)
NEVER = {400, 401, 402, 403, 404}


class Stop(RuntimeError):
    """The call must not happen or must not continue. The message is plain words for the owner."""


class Pending(Stop):
    """A job is still running at the vendor. Re-run to keep waiting; never submit again."""


def _sleep(s):
    if os.environ.get("GATEWAY_FAKE_SLEEP") != "1":
        time.sleep(s)


def retryable(code):
    return code in RETRY_CODES or code == 0 or 500 <= code < 600


def _retry_after(headers):
    try:
        v = {k.lower(): x for k, x in (headers or {}).items()}.get("retry-after")
        return min(float(v), 120) if v is not None else None
    except (TypeError, ValueError):
        return None


def retry(fn):
    """(code, body, headers, attempts). Retries recoverable errors only. A non-recoverable code returns at once."""
    n = 0
    while True:
        n += 1
        try:
            r = fn()
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError):
            r = (0, b"network error", None)
        code, body, headers = (tuple(r) + (None,))[:3]
        if not retryable(code) or n > len(WAITS):
            return code, body, headers, n
        _sleep(_retry_after(headers) or WAITS[n - 1])


def http(method, url, headers=None, data=None, timeout=120, ctx=None):
    """One urllib attempt -> (code, bytes, headers). HTTP errors come back as a code, not an exception."""
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers or {})


# ---------- money cap ----------
def _rr():
    here = Path(__file__).resolve()
    for p in (here.parents[2] / "routine-runner" / "scripts", here.parents[3] / "0 Pillars" / "routine-runner" / "scripts"):
        if (p / "rr_common.py").exists():
            sys.path.insert(0, str(p))
            import rr_common
            return rr_common
    raise Stop("blocked: routine-runner (it holds the money caps) is not installed. Run /sync-skills.")


def _count_file(ws):
    return Path(ws) / "_system" / "cache" / f"calls-{date.today():%Y%m%d}.json"


def calls_today(ws):
    try:
        return json.loads(_count_file(ws).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def check_pause(ws):
    """Refuse every paid call while _system/harness.json says paused; an unreadable switch counts as paused."""
    p = Path(ws) / "_system" / "harness.json"
    if not p.is_file():
        return
    try:
        h = json.loads(p.read_text(encoding="utf-8-sig"))
    except (ValueError, OSError):
        raise Stop('PAUSED: _system/harness.json cannot be read, so spending is stopped. Fix it (JSON like {"paused": false}).')
    if isinstance(h, dict) and h.get("paused") is True:
        raise Stop(f"PAUSED: this client is paused ({h.get('reason') or 'no reason written'}). Set \"paused\": false in _system/harness.json to resume.")


def check_plan(ws, kind, plan=None):
    """Door 2: a picture or video is paid for only when its design plan has a pass slip (brands with that check on)."""
    import pass_slip
    try:
        pass_slip.door_paid(ws, kind, plan or os.environ.get("ELIGOO_PLAN"))
    except pass_slip.Refuse as e:
        raise Stop(str(e))
    except (Exception, SystemExit) as e:  # only reached when a check is on: a lock that cannot read its map stays shut
        raise Stop(f"LOCKED: the design-plan lock could not do its work ({e}), so nothing is spent. Run /sync-skills.")


def check_cap(ws, kind):
    """Refuse when today's paid calls of this kind already reached caps.max_jobs[kind] in _system/routine.json."""
    try:
        r = _rr().load_routine(Path(ws).resolve())
    except SystemExit as e:  # rr_common exits on a missing or incomplete routine.json
        raise Stop(f"NEEDS_APPROVAL: no usable money cap ({e}). Create _system/routine.json with caps.max_jobs.{kind}.")
    cap = r["caps"]["max_jobs"].get(kind, 0)
    used = calls_today(ws).get(kind, 0)
    if used >= cap:
        raise Stop(f"NEEDS_APPROVAL: {used} paid '{kind}' call(s) today, cap is {cap} (routine.json caps.max_jobs.{kind}). "
                   "Only the owner raises a cap.")


def _bump(ws, kind):
    c = calls_today(ws)
    c[kind] = c.get(kind, 0) + 1
    f = _count_file(ws)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(c), encoding="utf-8")


# ---------- saved results ----------
def cache_key(provider, model, request, input_files=()):
    h = hashlib.sha1(f"{provider}|{model}|".encode())
    h.update(request if isinstance(request, bytes) else json.dumps(request, sort_keys=True, default=str).encode())
    for f in input_files:
        h.update(hashlib.sha1(Path(f).read_bytes()).digest())
    return h.hexdigest()


def _cache_path(ws, key):
    return Path(ws) / "_system" / "cache" / f"{key}.bin"


def cache_get(ws, key, max_age_s=None):
    """Saved bytes, or None. max_age_s: older than this counts as missing (a scrape must not go stale for ever)."""
    p = _cache_path(ws, key)
    if not p.is_file() or (max_age_s is not None and time.time() - p.stat().st_mtime > max_age_s):
        return None
    return p.read_bytes()


def cache_put(ws, key, body):
    p = _cache_path(ws, key)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(body if isinstance(body, bytes) else str(body).encode("utf-8"))


# ---------- backup models ----------
def backups(entries):
    """Only dict entries with "same_kind": true. A plain string, or no flag, is not a backup (the owner sets the flag)."""
    return [e for e in (entries or []) if isinstance(e, dict) and e.get("same_kind") is True and e.get("model")]


def max_wait(ws, section, op, default):
    """providers.json {section}.{op}.max_wait_s, else default (seconds)."""
    try:
        p = json.loads((Path(ws) / "_system" / "providers.json").read_text(encoding="utf-8"))
        return int(p[section][op]["max_wait_s"])
    except (OSError, ValueError, KeyError, TypeError):
        return default


def wait_until(poll, max_wait_s, every, job_id="job"):
    """poll() -> result or None while running (raise for a failed job). Ends as Pending at the time limit."""
    deadline = time.time() + max_wait_s
    while True:
        r = poll()
        if r is not None:
            return r
        if time.time() >= deadline:
            raise Pending(f"PENDING {job_id}: still running after {max_wait_s}s. Re-run to keep waiting, do not pay again.")
        _sleep(every)


# ---------- the door ----------
def log_call(ws, step, provider, model, kind, status, code=None, reason="", cost=0.0, fallback=False, attempts=1, cached=False):
    try:
        ledger.append(Path(ws).resolve(), {"run": os.environ.get("ELIGOO_RUN", "gateway"), "step": step, "event": "call",
                                           "status": status, "reason": ledger.scrub(reason)[:300], "provider": provider,
                                           "model": model, "kind": kind, "http": code, "attempts": attempts,
                                           "cached": cached, "fallback_used": fallback, "cost_usd": cost})
    except SystemExit:
        pass  # not a client folder: never let the black box stop a call


def paid(ws, step, provider, model, kind, fn, request=b"", input_files=(), cost=0.0, fallback=False, use_cache=True, max_age_s=None, plan=None):
    """One paid call: saved result -> pause -> design plan (plan=, else env ELIGOO_PLAN) -> money cap -> retries -> black box. Returns (code, body). Stop on a refusal."""
    key = cache_key(provider, model, request, input_files)
    if use_cache:
        hit = cache_get(ws, key, max_age_s)
        if hit is not None:
            log_call(ws, step, provider, model, kind, "OK", reason="reused saved result", cached=True, fallback=fallback)
            return 200, hit
    try:
        check_pause(ws)
        check_plan(ws, kind, plan)
        check_cap(ws, kind)
    except Stop as e:
        log_call(ws, step, provider, model, kind, "STOPPED", reason=str(e), fallback=fallback)
        raise
    _bump(ws, kind)
    code, body, _h, n = retry(fn)
    ok = 200 <= code < 300
    reason = "" if ok else (f"http {code}: " + (body.decode("utf-8", "replace") if isinstance(body, bytes) else str(body))[:200])
    log_call(ws, step, provider, model, kind, "OK" if ok else "FAILED", code, reason, cost if ok else 0.0, fallback, n)
    if ok and use_cache:
        cache_put(ws, key, body)
    return code, body


def selftest():
    import tempfile
    os.environ["GATEWAY_FAKE_SLEEP"] = "1"
    seq = iter([(429, b"busy", {"Retry-After": "1"}), (503, b"x", None), (200, b"ok", None)])
    assert retry(lambda: next(seq))[0] == 200
    n = []
    assert retry(lambda: (n.append(1), (401, b"bad key", None))[1])[3] == 1 and len(n) == 1   # 401 never retried
    n.clear()
    assert retry(lambda: (n.append(1), (500, b"", None))[1])[0] == 500 and len(n) == 5         # 1 try + 4 retries
    assert backups(["str-model", {"model": "a"}, {"model": "b", "same_kind": True}]) == [{"model": "b", "same_kind": True}]
    try:
        wait_until(lambda: None, 0, 0, "j1")
        raise AssertionError("no Pending")
    except Pending as e:
        assert "do not pay again" in str(e)
    with tempfile.TemporaryDirectory() as t:
        ws = Path(t) / "c"; (ws / "_system").mkdir(parents=True)
        try:
            check_cap(ws, "t2i"); raise AssertionError("no cap file must refuse")
        except Stop:
            pass
        cache_put(ws, "k", b"v"); assert cache_get(ws, "k") == b"v"
        hj = ws / "_system" / "harness.json"
        for body, must_stop in (('{"paused": false}', False), ('{"paused": true, "reason": "t"}', True), ("{bad", True)):
            hj.write_text(body)
            try:
                check_pause(ws); assert not must_stop, body
            except Stop as e:
                assert must_stop and "PAUSED" in str(e), body
        # door 2: shut without a slip, before any money is spent; open when the owner accepted the plan; other kinds not asked
        import pass_slip
        (ws / "01-brand").mkdir(); (ws / "_system" / "routine.json").write_text("{}"); (ws / "plan.md").write_text("v1")
        hj.write_text('{"checks_on": ["visual-checker"]}')
        n.clear()
        try:
            paid(ws, "t", "p", "m", "t2i", lambda: n.append(1), plan="plan.md"); raise AssertionError("no slip must refuse")
        except Stop as e:
            assert "LOCKED" in str(e) and "no pass slip" in str(e) and not n
        check_plan(ws, "tts")
        pass_slip.accept(ws, "t", ["plan.md"]); check_plan(ws, "t2i", "plan.md")
    print("gateway selftest OK")


if __name__ == "__main__":
    if sys.argv[1:] == ["selftest"]:
        selftest()
    else:
        sys.exit(__doc__)
