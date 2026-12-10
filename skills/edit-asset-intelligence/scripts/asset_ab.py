"""Built-in vs competitor A/B record per brand, reel mode and slot (step 5 of docs/edit-asset-by-mode-plan.md).
  ingest <workspace>   rebuild this brand's rows of table asset_ab from its sound-effect runs: every 03-creatives/**/sfx/**/picks.json
                       (folders named _old-* skipped). shown = offered as a library candidate, picked = chosen, kept_after_edit = still the
                       pick in that reel's newest run. Mode = the run's moments.json reel_mode, else the brand's only locked mode, else 'any'.
  report <slug>        per mode and slot: built-in vs competitor shown / picked / kept.
perf_score (step 6): when _system/logs/{slug}-post-results.csv exists (columns post_id, views; one row per posted reel, written by
/performance-feedback), each posted reel scores min(1, views / (2 x median views of the listed reels)); the reel's folder
03-creatives/reel/{post_id}/ holds its newest sound run, so every sound that run chose gets the mean score of the reels that used it.
Database backup before every write.
Self-check: python asset_ab.py --selftest"""
import argparse, csv, datetime, json, sqlite3, statistics, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import assetlib

DDL = """create table if not exists asset_ab(asset_id text, brand text, mode text, slot text, shown int default 0, picked int default 0,
    kept_after_edit int default 0, perf_score real, updated text, primary key(asset_id, brand, mode, slot))"""


def runs(ws):
    """[(reel folder, run folder, picks dict, reel_mode)] newest last per reel."""
    out = []
    for p in sorted(Path(ws, "03-creatives").rglob("picks.json"), key=lambda p: p.stat().st_mtime):
        if any(x.startswith("_old") for x in p.parts) or "sfx" not in p.parts: continue
        reel = Path(*p.parts[:p.parts.index("sfx")])
        mf = p.parent / "moments.json"
        mode = json.loads(mf.read_text(encoding="utf-8")).get("reel_mode") if mf.exists() else None
        out.append((reel, p.parent, json.loads(p.read_text(encoding="utf-8")), mode))
    return out


def tally(rs, default_mode):
    """{(asset_id, mode, slot): [shown, picked, kept]} from runs."""
    newest = {r[0]: r[1] for r in rs}                                         # runs are mtime-sorted: last one per reel wins
    t = {}
    for reel, run, pk, mode in rs:
        mode = assetlib.OLD_MODES.get(mode, mode) or default_mode
        for p in pk.get("picks", []):
            slot = p.get("moment", {}).get("role", "?"); ch = p.get("chosen") or {}
            for c in p.get("candidates", []):
                if c.get("source") == "library" and c.get("id"): t.setdefault((c["id"], mode, slot), [0, 0, 0])[0] += 1
            if ch.get("source") == "library" and ch.get("asset_id"):
                v = t.setdefault((ch["asset_id"], mode, slot), [0, 0, 0]); v[1] += 1
                if newest[reel] == run: v[2] += 1
    return t


def perf(rs, results, default_mode):
    """{(asset_id, mode, slot): mean score} from posted reels. results: [(post_id, views)]. A reel is matched by its folder name."""
    views = [v for _, v in results if v > 0]
    if not views: return {}
    med = statistics.median(views); score = {p: min(1.0, v / (2 * med)) for p, v in results}
    newest = {}
    for reel, run, pk, mode in rs: newest[reel.name] = (pk, mode)                # mtime-sorted: last run per reel wins
    acc = {}
    for post, s in score.items():
        if post not in newest: continue
        pk, mode = newest[post]; mode = assetlib.OLD_MODES.get(mode, mode) or default_mode
        for p in pk.get("picks", []):
            ch = p.get("chosen") or {}
            if ch.get("source") == "library" and ch.get("asset_id"):
                acc.setdefault((ch["asset_id"], mode, p.get("moment", {}).get("role", "?")), []).append(s)
    return {k: round(sum(v) / len(v), 3) for k, v in acc.items()}


def ingest(ws):
    ctxf = Path(ws, "01-brand", "style-references", "_brand_context.json")
    slug = json.loads(ctxf.read_text(encoding="utf-8"))["brand"]["slug"].lower()
    bm = assetlib.brand_modes(ws, slug)
    dm = bm[0] if len(bm) == 1 else "any"
    rs = runs(ws); t = tally(rs, dm)
    rf = Path(ws, "_system", "logs", f"{slug}-post-results.csv")
    pf = perf(rs, [(r["post_id"].strip(), float(r["views"] or 0)) for r in csv.DictReader(open(rf, encoding="utf-8-sig"))], dm) if rf.exists() else {}
    db = sqlite3.connect(assetlib.DB_PATH)
    bk = assetlib.LIB / "backups" / f"edit_assets.backup-{datetime.datetime.now():%Y-%m-%d-%H%M%S}-before-asset-ab.db"
    d = sqlite3.connect(bk); db.backup(d); d.close()
    db.execute(DDL); db.execute("delete from asset_ab where brand=?", (slug,))    # rebuilt from the logs each time: re-running gives the same rows
    now = datetime.date.today().isoformat()
    db.executemany("insert into asset_ab(asset_id,brand,mode,slot,shown,picked,kept_after_edit,perf_score,updated) values(?,?,?,?,?,?,?,?,?)",
                   [(a, slug, m, s, *v, pf.get((a, m, s)), now) for (a, m, s), v in t.items()])
    db.commit(); db.close()
    print(f"{slug}: {len(rs)} sound runs -> {len(t)} asset_ab rows | performance scores: {len(pf) if rf.exists() else 'none (no ' + rf.name + ' yet)'} | backup {bk.name}")


def report(slug):
    db = sqlite3.connect(assetlib.DB_PATH)
    rows = db.execute("""select b.mode, b.slot, coalesce(a.source,'built-in'), count(*), sum(b.shown), sum(b.picked), sum(b.kept_after_edit)
        from asset_ab b join assets a using(asset_id) where b.brand=? group by 1,2,3 order by 1,2,3""", (slug.lower(),)).fetchall()
    print(f"{'mode':22} {'slot':8} {'source':11} assets shown picked kept")
    for r in rows: print(f"{r[0]:22} {r[1]:8} {r[2]:11} {r[3]:6} {r[4]:5} {r[5]:6} {r[6]:4}")
    if not rows: print("(no rows: run ingest first)")


def selftest():
    a, b = Path("r/sfx/v1"), Path("r/sfx/v2")
    pk = lambda cid: {"picks": [{"moment": {"role": "cut"}, "chosen": {"source": "library", "asset_id": cid},
                                 "candidates": [{"source": "library", "id": "A"}, {"source": "library", "id": "B"}, {"source": "openverse", "id": "x"}]}]}
    t = tally([(Path("r"), a, pk("A"), "1.1"), (Path("r"), b, pk("B"), None)], "brand-video-render")
    assert t[("A", "brand-video-render", "cut")] == [2, 1, 0]     # shown twice, picked in v1, dropped in the newest run
    assert t[("B", "brand-video-render", "cut")] == [2, 1, 1]
    assert not any(k[0] == "x" for k in t)
    rs = [(Path("reel-01"), a, pk("A"), "1.1"), (Path("reel-02"), b, pk("B"), "1.1"), (Path("reel-03"), b, pk("B"), "1.1")]
    p = perf(rs, [("reel-01", 100), ("reel-02", 400), ("reel-03", 200), ("not-a-reel", 50)], "brand-video-render")
    assert p[("A", "brand-video-render", "cut")] == round(100 / 300, 3)       # median of 50,100,200,400 = 150 -> 100/300
    assert p[("B", "brand-video-render", "cut")] == round((1.0 + 200 / 300) / 2, 3)
    print("asset_ab selftest OK")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", nargs="?", choices=["ingest", "report"]); ap.add_argument("arg", nargs="?")
    ap.add_argument("--selftest", action="store_true"); a = ap.parse_args()
    if a.selftest: selftest()
    elif a.cmd == "ingest": ingest(a.arg)
    elif a.cmd == "report": report(a.arg)
    else: ap.print_help()
