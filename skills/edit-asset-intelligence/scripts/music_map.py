"""Music by content: which song fits what a post is about (2026-12-03, owner: music had no library and no map like the sound effects have).
The map is references/music-map.json: 7 music jobs (explain, news, problem, reveal, result, story, festive), each with moods, tempo and searches.

  python music_map.py jobs                                             the jobs and when to use each
  python music_map.py coverage                                         how many library songs fit each job (the shopping list)
  python music_map.py pick (--job J | --hook-pattern P | --post post.json) [--workspace W] [--no-voice] [--json]
        top 3 songs on file for that job + top 5 Instagram songs. With --workspace the brand's character and its last posts count too.
  python music_map.py ig-refresh --workspace W [--job J | --query "..."] [--cap 0.10]
        one paid Apify search (about USD 0.008 a song, hard cap per run) of Instagram's own song list, with how many reels use each song.
  python music_map.py ig-load <saved.json> | selftest
  Run ig-refresh / ig-load with the sfx venv python (they listen to the songs); the rest runs with any python.

Instagram songs: only facts are kept (table ig_music: title, artist, reel count, trending, tempo, mood, audio page link). The sound is read into
memory to measure it and is never written to disk. A song that is picked is fetched by name (fetch_song.py) and goes into the file (owner, 2026-12-03).
"""
import argparse, io, json, math, re, sqlite3, subprocess, sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1] / "brand-edit" / "engine"))
from assetlib import LIB, access_sql  # noqa: E402
MAP = json.loads((HERE.parent / "references" / "music-map.json").read_text(encoding="utf-8"))
JOBS, R = MAP["jobs"], MAP["rules"]
MOODW = json.loads((HERE.parent / "references" / "brand-edit-rules.json").read_text(encoding="utf-8"))["music_moods"]
ACTOR = "seemuapps~instagram-music-scraper"     # gives reel counts on the free plan; memo23/instagram-audio-scraper does not
PACK = "meta-sound-"                            # import pack name = PACK + job: filed under a job by Meta's own mood label


def job_for(job=None, pattern=None, post=None):
    """The post's own music_job wins, then the job asked for, then the hook pattern's default."""
    post = post or {}
    job = post.get("music_job") or job
    if job:
        if job not in JOBS: sys.exit(f"music_map: unknown job '{job}'. Use one of: {', '.join(JOBS)}")
        return job
    pattern = pattern or post.get("hook_pattern")
    return next((j for j, d in JOBS.items() if pattern in d["hook_patterns"]), None) or sys.exit(
        f"music_map: no job for hook pattern '{pattern}'. Read `music_map.py jobs` and pass --job.")


def score(s, job, axes=None, voice=True, used=()):
    """s: mood, mood2, mood_score, vocals, bpm, steady, pack, id. Returns (total, fit); fit is the content match alone, 0-1."""
    J = JOBS[job]; m = J["moods"]
    conf = 0.5 + 0.5 * (s["mood_score"] or 0)
    fit = m.get(s["mood"], 0) * conf + 0.3 * m.get(s["mood2"], 0)
    if s.get("pack") == PACK + job: fit = 1.0     # a person at Meta labelled it for this mood: stronger than our listening model
    fit, t = min(fit, 1.0), 0.0
    if s["bpm"]:
        lo, hi = J["bpm"]; off = min(abs(s["bpm"] * k - min(max(s["bpm"] * k, lo), hi)) for k in (0.5, 1, 2))
        t += R["tempo_hit"] if off == 0 else -R["tempo_hit"] * min(off / 20, 1)
        t += R["steady"] if s["steady"] else -R["steady"]
    if voice and (s["vocals"] or 0) > R["vocal_threshold"]: t -= R["vocal_penalty"]
    if axes and s["mood"] in MOODW:
        w = MOODW[s["mood"]]; a = {k: (float(axes.get(k, 5)) - 5) / 5 for k in ("energy", "register", "tone", "time")}
        t += R["brand_weight"] * (w["base"] + w["e"] * a["energy"] + w["r"] * a["register"] + w["t"] * a["tone"] + w["m"] * a["time"])
    if s["id"] in used: t -= R["repeat_penalty"]
    if s.get("pack") == "music-set": t += R["set_bonus"]      # the owner chose this reel for its music (reel_music.py)
    return fit + t, fit


def rows(db, slug=""):
    acc, p = access_sql(slug)
    return [dict(r) for r in db.execute("""select a.asset_id id, a.name, a.path, a.pack, m.mood, m.mood2, m.mood_score, m.vocals, b.bpm, b.steady, m.dur_s from assets a
        join music_analysis m using(asset_id) left join music_beats b using(asset_id) left join music_check c using(asset_id) where a.kind='music' and a.status='active' and m.usable=1 and a.pack<>'music-for-post'
        and coalesce(c.verdict,'')<>'fail'""" + acc, p)]   # a song check_music.py failed is never offered


def ig_rows(db):
    ensure(db)
    return [dict(r) for r in db.execute("select audio_id id, '' pack, * from ig_music where mood is not null and explicit=0")]


def brand(ws):
    """(slug, personality axes, song ids in the brand's last posts). Empty values when a file is missing: the pick still works."""
    ws = Path(ws); ctx = next((f for f in (ws / "01-brand/style-references/_brand_context.json", ws / "_brand_context.json") if f.exists()), None)
    c = json.loads(ctx.read_text(encoding="utf-8")) if ctx else {}
    used = []
    for f in sorted((ws / "02-content-plan/fastlane").glob("fl-[0-9]*.json"), reverse=True):
        if not re.fullmatch(r"fl-\d+", f.stem): continue
        mu = json.loads(f.read_text(encoding="utf-8")).get("music")
        used.append({mu.get(k) for k in ("asset_id", "library_asset_id", "audio_id")} if isinstance(mu, dict) else set())
    return c.get("brand", {}).get("slug", ""), c.get("personality_axes"), set().union(*used[:R["repeat_window"]]) - {None}


def pick(db, job, ws=None, voice=True):
    slug, axes, used = brand(ws) if ws else ("", None, set())
    def top(cands, n, bonus=lambda s: 0):
        sc = [(*score(s, job, axes, voice, used), s) for s in cands]
        sc = sorted(((t + bonus(s), f, s) for t, f, s in sc if f >= R["min_fit"]), key=lambda x: -x[0])
        return [{**s, "score": round(t, 2), "fit": round(f, 2), "lyrics": (s["vocals"] or 0) > R["vocal_threshold"], "used_recently": s["id"] in used} for t, f, s in sc[:n]]
    lib = top(rows(db, slug), 3)
    ig = top(ig_rows(db), 5, lambda s: 0.1 * math.log10(max(s["reels"] or 1, 1)) + (R["trending_bonus"] if s["trending"] else 0))
    return {"job": job, "label": JOBS[job]["label"], "library": lib, "instagram": ig}


def coverage(db):
    lib = rows(db); out = {}
    for j in JOBS:
        ok = [s for s in lib if score(s, j)[1] >= R["min_fit"]]
        out[j] = {"songs": len(ok), "without_singing": sum((s["vocals"] or 0) <= R["vocal_threshold"] for s in ok), "target": R["per_job_target"]}
    return out


# ---------- Instagram's own song list ----------
def ensure(db):
    db.execute("""create table if not exists ig_music(audio_id text primary key, title text, artist text, name text, dur_s real, reels int, trending int, explicit int,
        bpm real, steady int, mood text, mood2 text, mood_score real, vocals real, query text, url text, free_in_meta int default 0, fetched text)""")


def reels(text):
    m = re.match(r"([\d.,]+)\s*([KMB]?)", text or "")
    return int(float(m[1].replace(",", "")) * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m[2]]) if m else None


def key(title, artist):
    return re.sub(r"\W+", "", (title or "").lower()) + "|" + re.sub(r"\W+", "", (artist or "").lower())


def listen(url):
    """Tempo and mood of one song, read in memory. {} when it cannot be read."""
    import certifi, ssl, urllib.request
    import analyze_music, beat_map
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60, context=ssl.create_default_context(cafile=certifi.where())) as r: raw = r.read(40_000_000)
        wav = subprocess.run(["ffmpeg", "-v", "error", "-i", "pipe:0", "-t", "150", "-ac", "1", "-ar", "22050", "-f", "wav", "pipe:1"], input=raw, capture_output=True, check=True).stdout
        analyze_music.load_model(); a = analyze_music.analyse(io.BytesIO(wav)); b = beat_map.beat_map(io.BytesIO(wav))
        return {} if a is None else dict(zip(("mood", "mood2", "mood_score", "vocals"), a["label"]), bpm=b["bpm"], steady=int(b["steady"]))
    except Exception as e:
        print("  could not listen:", type(e).__name__, str(e)[:80]); return {}


def ig_load(db, items):
    ensure(db); cat = LIB / "meta-sound-catalogue.json"; n = 0
    free = {key(t[0], t[1]) for d in json.loads(cat.read_text(encoding="utf-8")).values() for t in d["rows"]} if cat.exists() else set()
    for it in items:
        aid = it.get("audioAssetId")
        if not aid or (it.get("durationSeconds") or 0) < 12: continue
        f = listen(it["downloadUrl"]) if it.get("downloadUrl") else {}
        db.execute("insert or replace into ig_music values(" + ",".join("?" * 18) + ")", (aid, it.get("title"), it.get("artist"), f"{it.get('title')} - {it.get('artist')}", it.get("durationSeconds"),
                   reels(it.get("reelsCountText")), int(bool(it.get("isTrending"))), int(bool(it.get("isExplicit"))), f.get("bpm"), f.get("steady"), f.get("mood"), f.get("mood2"), f.get("mood_score"),
                   f.get("vocals"), it.get("query"), f"https://www.instagram.com/reels/audio/{aid}/", int(key(it.get("title"), it.get("artist")) in free), date.today().isoformat()))
        db.commit(); n += 1
        print(f"  {it.get('title')} - {it.get('artist')}: {it.get('reelsCountText')}, {f.get('mood')}, {f.get('bpm')} BPM")
    print(f"ig_music: {n} song(s) saved")


def apify(ws, actor, inp, cap):
    """Run one actor on the first Apify account that has `cap` dollars left, through the gateway (daily cap, retries, black box). Returns its rows."""
    for p in (HERE.parents[1], HERE.parents[2] / "0 Pillars"):      # flat C: tree, then the D: tree
        for s in ("brand-connect/scripts", "harness-layer/scripts"):
            if (p / s).is_dir(): sys.path.insert(0, str(p / s))
    import gateway as gw; from eligoo_secrets import find_secret
    api, body = "https://api.apify.com/v2", json.dumps(inp).encode()
    for name in ("APIFY_TOKEN", "APIFY_TOKEN_2"):
        tok = find_secret(name, workspace=str(ws))
        if not tok: continue
        hdr = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
        c, raw, *_ = gw.retry(lambda: gw.http("GET", f"{api}/users/me/limits", hdr))      # free: an empty account must not use up one of the day's paid calls
        if c == 200:
            d = json.loads(raw)["data"]; left = (d["limits"].get("maxMonthlyUsageUsd") or 0) - (d["current"].get("monthlyUsageUsd") or 0)
            if left < cap: print(f"{name}: USD {left:.2f} left this month, skipped"); continue
        code, raw = gw.paid(ws, "music_map/apify", "apify", actor, "scrape", lambda: gw.http("POST", f"{api}/acts/{actor}/runs?maxTotalChargeUsd={cap}", hdr, body, 120), request=body, use_cache=False)
        if code in (401, 402, 403, 429): print(f"{name}: HTTP {code}, trying the next account"); continue
        if code >= 400 or not code: sys.exit(f"music_map: Apify HTTP {code}: {raw[:200]}")
        rid = json.loads(raw)["data"]["id"]
        def poll():
            r = json.loads(gw.retry(lambda: gw.http("GET", f"{api}/actor-runs/{rid}", hdr))[1])["data"]
            return None if r["status"] in ("READY", "RUNNING") else r
        run = gw.wait_until(poll, 600, 10, rid)       # ABORTED at the money cap is normal: the rows found so far are in the dataset
        gw.log_cost(ws, "music_map/apify", "apify", actor, "scrape", run.get("usageTotalUsd"), f"run {rid} {run['status']}")
        items = json.loads(gw.retry(lambda: gw.http("GET", f"{api}/datasets/{run['defaultDatasetId']}/items?clean=true", hdr))[1])
        print(f"{len(items)} row(s), USD {run.get('usageTotalUsd')} ({run['status']}, {name})"); return items
    sys.exit("music_map: no Apify account could run it (key missing, or out of credit)")


def selftest():
    lofi = dict(id="a", mood="chill_lofi", mood2="calm_ambient", mood_score=.8, vocals=.1, bpm=90, steady=1, pack="")
    party = dict(id="b", mood="happy_playful", mood2="uplifting_motivational", mood_score=.8, vocals=.9, bpm=100, steady=1, pack="")
    assert score(lofi, "clear_explainer")[0] > score(party, "clear_explainer")[0] and score(party, "festive_fun", voice=False)[0] > score(lofi, "festive_fun", voice=False)[0]
    assert score(party, "clear_explainer")[1] < R["min_fit"] <= score(party, "festive_fun")[1]
    assert score(lofi, "clear_explainer", used={"a"})[0] < score(lofi, "clear_explainer")[0]
    assert score({**lofi, "pack": PACK + "story_emotion"}, "story_emotion")[1] == 1.0
    assert abs(score({**lofi, "bpm": 180}, "clear_explainer")[0] - score(lofi, "clear_explainer")[0]) < 1e-9      # 180 is felt as 90
    assert (reels("3.9M reels"), reels("465K reels"), reels("12 reels"), reels(None)) == (3900000, 465000, 12, None)
    assert job_for(pattern="newsjack") == "news_energy" and job_for(pattern="newsjack", post={"music_job": "proof_win"}) == "proof_win"
    labels = json.loads((HERE.parent / "references" / "music-labels.json").read_text(encoding="utf-8"))["moods"]
    assert all(m in labels and m in MOODW for d in JOBS.values() for m in d["moods"])
    pats = re.search(r"PATTERNS = \[(.*?)\]", (HERE.parents[1] / "hook-writer/scripts/hook_bank.py").read_text(encoding="utf-8"), re.S)[1]
    assert sorted(re.findall(r'"([^"]+)"', pats)) == sorted(p for d in JOBS.values() for p in d["hook_patterns"])     # every hook pattern has exactly one job
    print("selftest ok")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["jobs", "coverage", "pick", "ig-refresh", "ig-load", "selftest"]); ap.add_argument("file", nargs="?")
    for o in ("--job", "--hook-pattern", "--post", "--workspace", "--query"): ap.add_argument(o)
    ap.add_argument("--no-voice", action="store_true"); ap.add_argument("--json", action="store_true"); ap.add_argument("--cap", type=float, default=0.10)
    a = ap.parse_args()
    if a.cmd == "selftest": return selftest()
    if a.cmd == "jobs":
        for j, d in JOBS.items(): print(f"{j:17} {d['label']}: {d['when']}")
        return
    db = sqlite3.connect(LIB / "edit_assets.db"); db.row_factory = sqlite3.Row
    if a.cmd == "coverage":
        for j, c in coverage(db).items(): print(f"{j:17} {c['songs']:3} songs, {c['without_singing']:3} without singing (target {c['target']})")
    elif a.cmd == "ig-load": ig_load(db, json.loads(Path(a.file).read_text(encoding="utf-8")))
    elif a.cmd == "ig-refresh":
        if not a.workspace: ap.error("ig-refresh needs --workspace (the client folder that holds the Apify key and the money cap)")
        ig_load(db, apify(a.workspace, ACTOR, {"queries": [a.query or JOBS[job_for(a.job)]["ig_queries"][0]], "reelsPerTrack": 0, "maxItems": 12}, a.cap))
    else:
        post = json.loads(Path(a.post).read_text(encoding="utf-8")) if a.post else None
        r = pick(db, job_for(a.job, a.hook_pattern, post), a.workspace, not a.no_voice)
        if a.json: return print(json.dumps(r, ensure_ascii=False, indent=1))
        print(f"Music job: {r['label']} ({r['job']})\nOn file (goes into the reel, cuts sync to it):")
        for s in r["library"] or [None]: print("  none fits: add songs for this job" if s is None else f"  {s['score']:5} {s['id']}  {s['name'][:50]} | {s['mood']} | {round(s['bpm'] or 0)} BPM{' | has lyrics' if s['lyrics'] else ''}{' | used recently' if s['used_recently'] else ''}")
        print("Popular on Instagram (fetch_song.py get \"<name>\" puts one in the file):")
        for s in r["instagram"] or [None]: print("  none saved yet: run ig-refresh" if s is None else f"  {s['score']:5} {s['name'][:50]} | {s['reels'] or '?'} reels{' | trending' if s['trending'] else ''}{' | also free in Sound Collection' if s['free_in_meta'] else ''} | {s['mood']} | {s['url']}")


if __name__ == "__main__":
    main()
