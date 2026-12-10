"""Resolve a brand's edit-profile slots against the library and write _system/{slug}-edit-asset-profile.json (+ an SFX map for /brand-sound-effect).
Usage: python build_profile.py --slug jay-kay --slots slots.json --out "<client folder>"
slots.json: {"brand": {...rationale...}, "slots": [{"slot":"price_impact","type":"audio","kind":"impact","any":["cinematic"],"max_dur":2,"limit":3}, ...]}"""
import argparse, json
from pathlib import Path
from assetlib import connect, search
a = argparse.ArgumentParser(); a.add_argument("--slug", required=True); a.add_argument("--slots", required=True); a.add_argument("--out", required=True)
a.add_argument("--rights", help="only this rights_status, e.g. cleared")
x = a.parse_args()
spec = json.load(open(x.slots, encoding="utf-8")); db = connect(); out = {"slug": x.slug, "brand": spec.get("brand", {}), "slots": {}, "sfx_library_map": {}}
for s in spec["slots"]:
    rows = search(db, type=s.get("type"), kind=s.get("kind"), any=s.get("any", ()), all=s.get("all", ()), min_dur=s.get("min_dur"), max_dur=s.get("max_dur"), rights=x.rights, limit=s.get("limit", 3))
    out["slots"][s["slot"]] = {"query": {k: v for k, v in s.items() if k != "slot"}, "picks": [{k: r[k] for k in ("asset_id", "name", "kind", "duration_s", "rights_status", "path")} for r in rows]}
    if s.get("type") == "audio" and rows: out["sfx_library_map"][s["slot"]] = rows[0]["path"]   # key -> first pick; build_sfx_track.py --library-map reads this
    if not rows: print(f"WARN: slot '{s['slot']}' matched 0 assets - loosen the query")
dest = Path(x.out) / "_system" / f"{x.slug}-edit-asset-profile.json"; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
print(f"wrote {dest}: " + ", ".join(f"{k}={len(v['picks'])}" for k, v in out["slots"].items()))
