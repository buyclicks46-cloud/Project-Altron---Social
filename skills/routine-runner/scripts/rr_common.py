"""Shared helpers for the routine-runner scripts. Stdlib + Pillow only."""
import json
import os
import re
import sys
import time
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
from providers_config import load_providers  # noqa: E402  (same brand-connect/scripts folder)

# Client workspace layout: conductor/references/client-layout.json
BRAND, PLAN, CREATIVES, DELIVERY, SYSTEM = "01-brand", "02-content-plan", "03-creatives", "04-delivery", "_system"
CANVAS_PX = {"3:4": (1080, 1440), "9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350)}


def workspace(arg):
    ws = Path(arg).resolve()
    if not ws.is_dir():
        sys.exit(f"workspace not found: {ws}")
    return ws


def load_routine(ws):
    p = ws / SYSTEM / "routine.json"
    if not p.exists():
        sys.exit(f"blocked: {p} missing. Copy references/routine.example.json to {p} and fill it in.")
    r = json.loads(p.read_text(encoding="utf-8"))
    voice = load_providers(ws).get("voice")  # providers.json wins over the old routine.json voice block
    if voice:
        r["voice"] = voice
    for k in ("slug", "brand_name", "counts", "caps", "approvals"):
        if k not in r:
            sys.exit(f"blocked: routine.json is missing '{k}'")
    return r


def env_value(ws, name):
    """Secret from the process environment, else the client's _system/.env (or older .env). Returned, never printed."""
    return _find_secret(name, ws)


def logo_zone_for(manifest, ctx, kind):
    """The logo zone for one creative (owner 2026-11-23): its own `logo_zone` in the render manifest when the designer chose one, else the brand's
    `logo_zones[kind]` default. Returns (zone or None, 'creative'|'brand'|'none')."""
    z = (manifest or {}).get("logo_zone")
    if isinstance(z, dict) and all(k in z for k in ("x_pct", "y_pct", "w_pct")):
        return z, "creative"
    z = (ctx.get("logo_zones") or {}).get(kind)
    return (z, "brand") if z else (None, "none")


def write_zone_sidecar(path, zone, source):
    """Remember the zone a finished file's logo was stamped at, next to the file (QA reads it back)."""
    Path(path).with_suffix(".logo.json").write_text(json.dumps({"logo_zone": zone, "source": source}), encoding="utf-8")


def read_zone_sidecar(path):
    f = Path(path).with_suffix(".logo.json")
    try:
        return json.loads(f.read_text(encoding="utf-8")).get("logo_zone") if f.is_file() else None
    except ValueError:
        return None


def brand_context(ws):
    p = ws / BRAND / "style-references" / "_brand_context.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def log(ws, slug, event, **data):
    d = ws / SYSTEM / "logs"
    d.mkdir(parents=True, exist_ok=True)
    with open(d / f"{slug}-routine-log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event, **data}, ensure_ascii=False) + "\n")


def norm(text):
    """Lowercase, straighten quotes/dashes, drop punctuation and collapse spaces: for verbatim-quote and number matching."""
    t = (text or "").lower().replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    t = re.sub(r"[^a-z0-9\u0b80-\u0bff ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def post_ids(ws, slug):
    p = ws / PLAN / f"{slug}-content-calendar.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"posts": []}
