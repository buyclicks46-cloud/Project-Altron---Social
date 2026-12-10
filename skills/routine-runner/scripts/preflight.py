"""Preflight for a scheduled client run. Spend-free. Exit 0 = go, 2 = blocked.

Usage: python preflight.py <workspace> [--json]

Keys, tools, models, pause switch, brand-file contents, changed inputs and outside-text scan now come from the shared
check (harness-layer/scripts/preflight_check.py, step "routine-runner"), the same one every step runs. This script adds only
what is specific to a monthly run: routine.json, brand context, logo and logo zones, the scrape settings and disk space.
A routine must stop here, notify, and never fall back to guessing a key or skipping a missing file.
"""
import json
import shutil
import sys
from pathlib import Path

from rr_common import brand_context, load_routine, log, workspace
from providers_config import load_section


def _shared_check():
    here = Path(__file__).resolve()
    for p in (here.parents[2] / "harness-layer" / "scripts", here.parents[3] / "0 Pillars" / "harness-layer" / "scripts"):
        if (p / "preflight_check.py").exists():
            sys.path.insert(0, str(p))
            import preflight_check
            return preflight_check
    sys.exit("blocked: the harness-layer skill (it holds the shared pre-flight check) is not installed. Run /sync-skills.")


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    ws = workspace(a[0])
    r = load_routine(ws)
    slug = r["slug"]
    rows = []  # (ok, name, detail, soft)

    def chk(ok, name, detail="", soft=False):
        rows.append((bool(ok), name, detail, soft))

    six = [f"01-brand/{slug}-brand-dna.md", f"01-brand/{slug}-visual-identity.md", f"01-brand/{slug}-brand-messaging.md",
           f"02-content-plan/{slug}-content-strategy.md", f"01-brand/{slug}-channel-audit.md", f"01-brand/{slug}-onboarding-intake.json"]
    shared = _shared_check().run(ws, "routine-runner", extra_files=six)
    for level, name, detail in shared["rows"]:
        chk(level == "ok", name, detail, soft=(level == "warn"))

    ctx = brand_context(ws)
    chk(ctx, "brand context (_brand_context.json)")
    logo = (ctx.get("asset_paths") or {}).get("logo")
    chk(logo and (ws / logo).exists(), "logo file", str(logo))
    zones = ctx.get("logo_zones") or {}
    for k in ("poster", "carousel", "reel", "story"):
        chk(k in zones, f"logo zone default: {k}", "only a fallback for creatives without their own logo_zone; add logo_zones to _brand_context.json", soft=True)
    chk(load_section(ws, "scrape")[0], "provider settings: scrape (_system/providers.json)",
        "run /scrape-provider setup, or: python brand-connect/scripts/providers_config.py migrate <workspace>")
    free_gb = shutil.disk_usage(ws).free / 1e9
    chk(free_gb > 5, "free disk > 5 GB", f"{free_gb:.1f} GB")

    blocked = [x for x in rows if not x[0] and not x[3]]
    soft = [x for x in rows if not x[0] and x[3]]
    log(ws, slug, "preflight", ok=not blocked, blocked=[x[1] for x in blocked], soft=[x[1] for x in soft])
    if "--json" in a:
        print(json.dumps({"ok": not blocked, "blocked": [x[1] for x in blocked], "warnings": [x[1] for x in soft]}, indent=1))
    else:
        for ok, name, d, soft_ in rows:
            print(("  OK    " if ok else "  NOTE  " if soft_ else "  FAIL  ") + name + (f"  [{d}]" if d and not ok else ""))
        print("\nPREFLIGHT: " + ("GO" if not blocked else f"BLOCKED ({len(blocked)} problem(s)) - stop, notify the owner, do not improvise"))
    sys.exit(0 if not blocked else 2)


if __name__ == "__main__":
    main()
