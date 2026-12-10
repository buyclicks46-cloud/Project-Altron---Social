#!/usr/bin/env python3
"""STEP 2 helper - search Openverse for free sounds and download candidates. Stdlib only (any python).

  python openverse.py --role cut --out work/candidates/m03 [--licenses cc0,pdm] [--max-ms 2000] [--n 3] [--query "whoosh short"]

Writes the files plus <out>/candidates.json with title, creator, licence, licence URL and the page to credit, so the licence of every sound is on record.
Default licences are cc0 + pdm (no credit needed). Add `by` to the list to allow CC-BY (needs the credit line the manifest keeps).
"""
import argparse
import json
import re
import shutil
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from pool import OPENVERSE_TERMS

API = "https://api.openverse.org/v1/audio/"
UA = "brand-sound-effect/3 (local sound sourcing)"


def _bytes(url, timeout=60):
    """GET with urllib; if Python cannot verify the certificate chain (seen on this PC), use curl, which uses the Windows certificate store. Verification is never switched off."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except (ssl.SSLError, urllib.error.URLError) as ex:
        if "CERTIFICATE" not in str(ex).upper() and not isinstance(ex, ssl.SSLError):
            raise
        curl = shutil.which("curl") or shutil.which("curl.exe")
        if not curl:
            raise
        r = subprocess.run([curl, "-sSL", "--max-time", str(timeout), "-A", UA, url], capture_output=True)
        if r.returncode != 0 or not r.stdout:
            raise RuntimeError(f"curl failed ({r.returncode}): {r.stderr[-120:].decode(errors='replace')}")
        return r.stdout


def get_json(url):
    return json.loads(_bytes(url, 30).decode("utf-8"))


def search(query, licenses, max_ms, n, min_ms=60):
    url = API + "?" + urllib.parse.urlencode({"q": query, "license": licenses, "page_size": 20})
    res = get_json(url).get("results", [])
    good = [r for r in res if r.get("url") and min_ms <= (r.get("duration") or 0) <= max_ms and not r.get("mature")]
    return good[:n]


def download(r, out_dir, tag):
    ext = (r.get("filetype") or Path(urllib.parse.urlparse(r["url"]).path).suffix.lstrip(".") or "mp3").lower()
    name = re.sub(r"[^\w-]+", "_", r["title"])[:40].strip("_") or "sound"
    path = Path(out_dir) / f"{tag}_{name}.{ext}"
    path.write_bytes(_bytes(r["url"], 60))
    return path


def fetch(role, out_dir, licenses="cc0,pdm", max_ms=2000, n=3, query=None):
    """Return a list of candidate dicts (file + licence record). Politely sequential; empty list if nothing fits."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    terms = [query] if query else OPENVERSE_TERMS.get(role, [role])
    seen, cands = set(), []
    for t in terms:
        try:
            for r in search(t, licenses, max_ms, n):
                if r["id"] in seen or len(cands) >= n:
                    continue
                seen.add(r["id"])
                p = download(r, out, f"ov{len(cands) + 1}")
                cands.append(dict(file=str(p), title=r["title"], creator=r.get("creator"), license=r["license"], license_version=r.get("license_version"),
                                  license_url=r.get("license_url"), page=r.get("foreign_landing_url"), provider=r.get("provider"), duration_ms=r.get("duration"),
                                  openverse_id=r["id"], search_term=t, attribution=r.get("attribution")))
                time.sleep(0.4)
        except Exception as ex:
            print(f"  openverse '{t}': {str(ex)[:100]}", file=sys.stderr)
        if len(cands) >= n:
            break
    (out / "candidates.json").write_text(json.dumps(cands, indent=1, ensure_ascii=False), encoding="utf-8")
    return cands


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--licenses", default="cc0,pdm")
    ap.add_argument("--max-ms", type=int, default=2000)
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--query")
    a = ap.parse_args()
    for c in fetch(a.role, a.out, a.licenses, a.max_ms, a.n, a.query):
        print(f"{c['license']:<4} {c['duration_ms']:>5} ms  {c['title'][:40]:<40} {c['file']}")
