"""Query the edit-asset library.  python query_assets.py --type audio --kind impact --any cinematic dark --max-dur 2 --limit 5 [--json]
--rank Trait sorts by a 0-100 score, highest first (clips: Calm, Active, Loud, Vintage, Futuristic). Unrated assets are left out, never treated as 0."""
import argparse, json
from assetlib import connect, search
a = argparse.ArgumentParser()
for f in ("id", "type", "kind", "pack", "rights"): a.add_argument(f"--{f}")
a.add_argument("--any", nargs="*", default=[]); a.add_argument("--all", nargs="*", default=[])
a.add_argument("--min-dur", type=float); a.add_argument("--max-dur", type=float); a.add_argument("--limit", type=int, default=20); a.add_argument("--json", action="store_true"); a.add_argument("--rank")
x = a.parse_args()
db = connect()
rows = search(db, id=x.id, type=x.type, kind=x.kind, pack=x.pack, any=x.any, all=x.all, min_dur=x.min_dur, max_dur=x.max_dur, rights=x.rights, limit=10 ** 6 if x.rank else x.limit)
if x.rank:
    sc = dict(db.execute("select asset_id, score from asset_scores where trait=?", (x.rank,)).fetchall()) if db.execute("select 1 from sqlite_master where name='asset_scores'").fetchone() else {}
    rows = sorted((dict(r, score=sc[r["asset_id"]]) for r in rows if r["asset_id"] in sc), key=lambda r: -r["score"])[:x.limit]
if x.json: print(json.dumps(rows, indent=1))
else:
    for r in rows: print(f"{r['asset_id']} | {r['type']}/{r['kind']} | {r['duration_s']}s | {r['name'][:50]} | {r['path']}")
    print(f"({len(rows)} rows)")
