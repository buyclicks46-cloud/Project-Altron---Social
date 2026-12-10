"""Take the music of a reel, as it is, for a brand (2026-12-03, owner: a music set built from pasted reel links, like the video style).

  python reel_music.py add <reel link> --workspace W [--file source.mp4] [--for-post] [--keep-voice]
  python reel_music.py set <link> <link> ... --workspace W          the brand's music set: every link, then the listening page
  python reel_music.py check <video file>                           is there real music in it? free, about a minute, nothing saved
  python reel_music.py page --workspace W                           01-brand/{slug}-music-set.html: hear each one from the part its reel used
  python reel_music.py selftest
  Run with the sfx venv python (~/.claude-video-skills-data/soundeffects-venv/Scripts/python.exe).

What `add` does:
1. Gets the reel (yt-dlp, free, no login; --file uses one already on disk).
2. Asks Instagram's data for the song's name (one Apify call, under USD 0.01, through the gateway's daily cap). Most talking reels say "Original
   audio": the music is only inside the reel's own sound, so there is no name.
3. Named song: takes the clean song and finds which part of it the reel used, by matching the two sounds. No match = wrong song, so step 4.
   A reel that plays a slowed, sped-up or remixed version does not match the normal song either, and that is right: the music is kept as it is.
4. Otherwise removes the voice from the reel's sound (Demucs, local, free). The reel's own sound effects stay in, and a trace of the voice can.
   --keep-voice: nobody talks in the reel, so its whole sound is the music.
5. Files it for this brand only (shared/music/competitor/<brand>) with its beat map, its mood and the part to use. Prints FILED asset_id=...
The music is never cut up, sped up or re-mixed: beat_map.py moves the reel's cuts to it and lowers its volume.
--for-post: this post only, not part of the set that other posts pick from.
"""
import argparse, html, json, os, re, sqlite3, subprocess, sys, tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1] / "brand-edit" / "engine"))
from assetlib import LIB  # noqa: E402
import beat_map, music_map  # noqa: E402
from import_music import backup, ensure_table, file_song  # noqa: E402

DEMUCS_PY = Path(os.environ.get("VIDEO_STYLE_DEMUCS", Path.home() / ".claude-video-skills-data" / "demucs-venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")))
NAMER = "memo23~instagram-audio-scraper"
SET, POST = "music-set", "music-for-post"
NO_MUSIC_DB = 28        # measured 2026-12-03: real reels with music 13-17, a voice alone and a reel with effects only 39-40
MATCH = 0.20            # measured 2026-12-03 on songs under a real voice: right song 0.48-0.60, wrong song 0.10 at most
UNASKED = "(song name not asked yet)"
HOP, SR = 256, 22050


def run(cmd):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})


def to_wav(src, out):
    r = run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-ac", "2", "-ar", "44100", out])
    if r.returncode or not Path(out).exists(): sys.exit(f"reel_music: no sound could be read from {src}: {r.stderr[-200:]}")
    return Path(out)


def without_voice(mix, work):
    if not DEMUCS_PY.exists(): sys.exit(f"reel_music: the voice remover is not installed ({DEMUCS_PY})")
    r = run([DEMUCS_PY, "-m", "demucs", "--two-stems=vocals", "-n", "htdemucs", "-o", work / "sep", mix])
    out = work / "sep" / "htdemucs" / Path(mix).stem / "no_vocals.wav"
    if not out.exists(): sys.exit("reel_music: voice removal failed: " + r.stderr[-300:])
    return out


def music_gap(bed, mix):
    """How far the typical second of the voice-free sound sits under the whole sound, in dB. Effects are rare, so they do not lift a median."""
    import soundfile as sf
    y, sr = sf.read(str(bed), always_2d=True); y = y.mean(axis=1)
    p = [np.mean(y[i:i + sr] ** 2) for i in range(0, max(len(y) - sr, 1), sr)]
    return beat_map.level_db(mix) - float(10 * np.log10(np.median(p) + 1e-12))


def bands(path):
    import librosa
    y, _ = librosa.load(str(path), sr=SR, mono=True)
    m = librosa.power_to_db(librosa.feature.melspectrogram(y=y, sr=SR, hop_length=HOP, n_mels=48, fmin=60, fmax=8000), top_db=70)
    f = np.maximum(np.diff(m, axis=1), 0)                       # what starts when, per band: survives volume changes and leftover voice
    return f - f.mean(axis=1, keepdims=True)


def find_part(reel, song):
    """(start in the song in seconds, match 0-1): where the reel's sound sits in the song."""
    from scipy.signal import fftconvolve
    a, b = bands(reel), bands(song); n = a.shape[1]
    if b.shape[1] < n: b = np.pad(b, ((0, 0), (0, n - b.shape[1])))
    num = sum(fftconvolve(b[k], a[k][::-1], mode="valid") for k in range(len(a)))
    en = np.concatenate([[0], np.cumsum((b ** 2).sum(axis=0))]); en = en[n:] - en[:-n]
    c = num / (np.sqrt((a ** 2).sum() * np.maximum(en[:len(num)], 1e-9)))
    i = int(np.argmax(c))
    return i * HOP / SR, float(c[i])


def name_of(ws, link):
    """The song (name, artist, clean file address), None = Instagram says original audio, False = could not ask (daily cap, no credit, error)."""
    try:
        items = music_map.apify(ws, NAMER, {"postUrls": [link], "queries": [], "trackIds": [], "profileHandles": [], "maxItems": 1}, 0.05)
    except (Exception, SystemExit) as e:
        print("song name not looked up, so the clean song could not be searched (adding this reel again another day asks again):", str(e)[:200]); return False
    it = next((x for x in items if x.get("title")), None)
    if not it: print("song name not looked up: no answer for this reel"); return False
    if it.get("isOriginalAudio"):
        print("Instagram says: original audio (the music is only inside this reel's sound)"); return None
    print(f"Instagram names the song: {it['title']} - {it.get('artist')}")
    return it


def clean_song(it, work):
    """Instagram's own file of the song first, then YouTube by name. Yields candidates to match against the reel."""
    if it.get("audioDownloadUrl"):
        import certifi, ssl, urllib.request
        try:
            with urllib.request.urlopen(urllib.request.Request(it["audioDownloadUrl"], headers={"User-Agent": "Mozilla/5.0"}), timeout=90, context=ssl.create_default_context(cafile=certifi.where())) as r:
                (work / "ig.mp4").write_bytes(r.read(60_000_000))
            yield to_wav(work / "ig.mp4", work / "song-ig.wav"), "Instagram's clean song"
        except Exception as e: print("  Instagram's file could not be read:", str(e)[:100])
    import fetch_song
    q = f"{it['title']} {it.get('artist') or ''}".strip()
    for c in [x for x in fetch_song.search(q) if x["score"] >= 2 and x["duration_s"] <= fetch_song.MAX_S][:2]:
        try: wav, _, url = fetch_song.download(c["id"], work)
        except SystemExit as e: print(" ", str(e)[:150]); continue
        yield wav, f"clean song from {url}"


def add(ws, link, file=None, for_post=False, keep_voice=False):
    ws = Path(ws); slug, _, _ = music_map.brand(ws)
    if not slug: sys.exit(f"reel_music: no _brand_context.json in {ws}: run /altron-agent, brand-visual writes it")
    code = (re.search(r"/(?:reels?|p)/([\w-]+)", link or "") or [None, Path(file).stem if file else "reel"])[1]
    db = sqlite3.connect(LIB / "edit_assets.db"); ensure_table(db); db.commit()
    have = db.execute("select asset_id, name, pack from assets where kind='music' and status='active' and brand=? and source_hint like ?", (slug, f"%/{code}%")).fetchone()
    if have and not have[1].endswith(UNASKED):
        if have[2] == POST and not for_post: db.execute("update assets set pack=? where asset_id=?", (SET, have[0])); db.commit()
        print(f"FILED asset_id={have[0]} name={have[1]} (already in the library)"); return have[0]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        work = Path(td)
        if not file:
            r = run(["yt-dlp", "--no-playlist", "-o", work / "source.%(ext)s", link]); file = next(work.glob("source.*"), None)
            if not file: sys.exit(f"reel_music: the reel could not be downloaded ({r.stderr.strip()[-200:]}). Save the video and pass it with --file.")
        mix = to_wav(file, work / "mix.wav"); bed = mix if keep_voice else without_voice(mix, work)
        gap = 0.0 if keep_voice else music_gap(bed, mix)
        pick = None; it = name_of(ws, link) if link else False
        if it:
            for wav, how in clean_song(it, work):
                s, m = find_part(bed, wav); print(f"  {how}: match {m:.2f}, the reel uses it from {s:.1f} s")
                if m >= MATCH: pick = (wav, how, s, f"{it['title']} - {it.get('artist')}"); break
            if not pick: print("  no clean version matches this reel's sound: using the reel's own sound")
        if not pick and have:       # already filed from the reel's own sound, and still no clean song
            nm = have[1] if it is False else have[1].replace(UNASKED, "").strip()
            db.execute("update assets set name=? where asset_id=?", (nm, have[0])); db.commit()
            print(f"FILED asset_id={have[0]} name={nm} (already in the library)"); return have[0]
        if not pick:
            if gap > NO_MUSIC_DB: sys.exit(f"NO MUSIC: without the voice this reel is {gap:.0f} dB quieter, so it has effects at most. Choose another reel for the music.")
            pick = (bed, "the reel's own sound" + ("" if keep_voice else ", voice removed"), 0.0, f"Music of reel {code}" + (f" {UNASKED}" if it is False else ""))
        wav, how, s, name = pick
        out = work / (re.sub(r"[^a-z0-9]+", "-", f"{name.replace(UNASKED, '')} {code}".lower()).strip("-")[:56] + ".wav"); Path(wav).replace(out)
        bm = beat_map.beat_map(out); backup(f"reel-music-{code}")
        aid = file_song(db, out, name, POST if for_post else SET, link or str(file), "owner-approved-reel-music", bm, slug, round(s, 3))
        if have: db.execute("update assets set status='removed' where asset_id=?", (have[0],))       # the clean song replaces the reel's own sound
        db.commit()
    r = subprocess.run([sys.executable, str(HERE / "analyze_music.py")], capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "HF_HOME": r"~\.claude-vision-data\hf", "PYTHONIOENCODING": "utf-8"})
    m = db.execute("select mood, vocals from music_analysis where asset_id=?", (aid,)).fetchone()
    if not m: print("WARNING: mood not measured:", r.stderr[-200:])
    print(f"FILED asset_id={aid} name={name} from={how} part_starts_s={s:.2f} bpm={bm['bpm']} steady={bm['steady']} mood={m and m[0]}")
    return aid


def page(ws):
    ws = Path(ws); slug, _, _ = music_map.brand(ws); db = sqlite3.connect(LIB / "edit_assets.db"); ensure_table(db)
    rs = db.execute("""select a.asset_id, a.name, a.path, a.source_hint, b.bpm, b.use_start_s, m.mood, m.mood2, m.mood_score from assets a join music_beats b using(asset_id) left join music_analysis m using(asset_id)
        where a.kind='music' and a.status='active' and a.brand=? and a.pack=? order by a.name""", (slug, SET)).fetchall()
    li = ""
    for aid, name, path, link, bpm, st, mo, mo2, sc in rs:
        s = dict(id=aid, mood=mo, mood2=mo2, mood_score=sc, vocals=0, bpm=bpm, steady=1, pack="")
        jobs = [d["label"] for j, d in music_map.JOBS.items() if mo and music_map.score(s, j)[1] >= music_map.R["min_fit"]]
        li += (f"<li><b>{html.escape(name)}</b><br>Good for: {html.escape(', '.join(jobs) or 'not clear')} &middot; {round(bpm)} beats a minute &middot; <a href='{html.escape(link)}'>the reel</a><br>"
               f"<audio controls preload='none' src='{Path(path).as_uri()}#t={st or 0:.1f}'></audio></li>")
    out = ws / "01-brand" / f"{slug}-music-set.html"
    out.write_text(f"<!doctype html><meta charset='utf-8'><title>{slug} music set</title><body style='font-family:sans-serif;max-width:680px;margin:24px auto;line-height:1.7'>"
                   f"<h2>Music set: {len(rs)} from your reels</h2><p>Each one plays from the part its reel used. Say which to drop.</p><ol>{li}</ol>", encoding="utf-8")
    print(f"{len(rs)} in the set -> {out}"); return out


def selftest():
    """Mix a voice-like noise over a known part of a song: the part must be found, and a wrong song must not match."""
    import soundfile as sf
    rng = np.random.default_rng(1); sr = SR
    def song(seed, n=60):
        r = np.random.default_rng(seed); y = np.zeros(n * sr)
        for k in range(n * 4):
            i = int((k * 0.25 + r.choice([0, .06, .11])) * sr); t = np.arange(min(4000, len(y) - i)); y[i:i + len(t)] += r.uniform(.2, 1) * np.sin(2 * np.pi * r.choice([110, 220, 330, 880, 1760, 3000]) * t / sr) * np.exp(-t / 900)
        return y
    with tempfile.TemporaryDirectory() as td:
        a, b, c = (Path(td) / x for x in ("a.wav", "b.wav", "reel.wav")); A = song(2)
        sf.write(str(a), A * .3, sr); sf.write(str(b), song(3) * .3, sr)
        sf.write(str(c), A[int(17.4 * sr):][:20 * sr] * .1 + rng.normal(0, .01, 20 * sr), sr)
        s, m = find_part(c, a); _, w = find_part(c, b)
        assert abs(s - 17.4) < 0.05 and m >= MATCH > w, (s, m, w)
        assert music_gap(c, c) < 6
        q = Path(td) / "q.wav"; sf.write(str(q), np.zeros(5 * sr) + 1e-5, sr); assert music_gap(q, c) > NO_MUSIC_DB
    print(f"selftest ok: part found at {s:.2f} s, right song {m:.2f}, wrong song {w:.2f}")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["add", "set", "check", "page", "selftest"]); ap.add_argument("src", nargs="*")
    ap.add_argument("--workspace"); ap.add_argument("--file"); ap.add_argument("--for-post", action="store_true"); ap.add_argument("--keep-voice", action="store_true")
    a = ap.parse_args()
    if a.cmd == "selftest": return selftest()
    if a.cmd == "check":
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            mix = to_wav(a.src[0], Path(td) / "mix.wav"); g = music_gap(without_voice(mix, Path(td)), mix)
        return print(f"{'MUSIC' if g <= NO_MUSIC_DB else 'NO MUSIC'}: {g:.0f} dB under the reel's whole sound")
    if not a.workspace: ap.error("--workspace is needed")
    if a.cmd == "page": return page(a.workspace)
    if a.cmd == "add": return add(a.workspace, a.src[0] if a.src else None, a.file, a.for_post, a.keep_voice)
    bad = []
    for l in a.src:
        print("==", l)
        try: add(a.workspace, l, keep_voice=a.keep_voice)
        except SystemExit as e: print(e); bad.append(l)
    page(a.workspace)
    if bad: print("NOT ADDED:", *bad, sep="\n  ")


if __name__ == "__main__":
    main()
