"""Find a song by name on YouTube, download it and put it in the music library with a beat map (2026-12-03, owner request).

  python fetch_song.py search "<song name>" [--n 5]      rank the top YouTube results (no download)
  python fetch_song.py add <video_id> [--title T]         download that video's audio and file it (import_music.py + analyze_music.py)
  python fetch_song.py get "<song name>" [--dry-run]      search, take the best result by itself, download and file it
  Run with the sfx venv python (~/.claude-video-skills-data/soundeffects-venv/Scripts/python.exe); yt-dlp must be on PATH.

yt-dlp does the search and the download: free, no login, no Apify credits. `get` is for a fastlane run where nobody can be asked after
the form: it prints which video it chose (title, channel, length, why) so a wrong pick is visible in the report.
Ranking: how many of the name's words the title and channel hold (most weight), official / audio / Topic / VEVO channels (+), covers,
remixes, lyric videos, slowed / sped-up / live / karaoke versions (-, unless the name asks for it), a length outside 60-480 s (-).
Refuses a video over 10 minutes (a mix: cut it at its chapters instead) and a video already in the library (same URL).
--dry-run downloads and beat-maps into the folder given by --workdir (default: a temp folder) and writes nothing to the library.
"""
import argparse, json, os, re, sqlite3, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "brand-edit" / "engine"))
from assetlib import LIB  # noqa: E402

BAD = re.compile(r"\b(cover|remix|lyrics?|lyric video|slowed|sped ?up|reverb|nightcore|8d|live|karaoke|instrumental|reaction|tutorial|mashup|bass boosted|tiktok version)\b", re.I)
VIDEO = re.compile(r"\b(music\s*video|official\s*video|mv|short\s*film)\b", re.I)    # videos carry intros and skits: the plain audio is the better bed
GOOD = re.compile(r"\b(official|audio|topic|vevo|records)\b", re.I)
MAX_S = 600


def run(cmd, env=None):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8", **(env or {})})


def words(t):
    return set(re.findall(r"[a-z0-9]+", t.lower()))


def search(query, n=5):
    r = run(["yt-dlp", "--encoding", "utf-8", "--no-playlist", "--skip-download", "--flat-playlist", "--print", "%(id)s\t%(duration)s\t%(channel)s\t%(title)s", f"ytsearch{n}:{query} audio"])
    qw, out = words(query), []
    for rank, line in enumerate(r.stdout.splitlines()):
        p = line.split("\t")
        if len(p) < 4 or not p[0]:
            continue
        vid, dur, ch, title = p[0], p[1], p[2], "\t".join(p[3:])
        d = float(dur) if dur.replace(".", "", 1).isdigit() else 0.0
        hay = title + " " + ch
        sc = 6 * len(qw & words(hay)) / max(len(qw), 1) - 0.3 * rank
        why = []
        if GOOD.search(hay):
            sc += 1.5; why.append("official/audio/topic channel")
        if words(ch) and words(ch) <= qw:
            sc += 1.0; why.append("the artist's own channel")
        if VIDEO.search(hay):
            sc -= 1.5; why.append("music video (intro/outro)")
        sc -= 0.15 * min(len(words(title) - qw), 10)             # extra words in the title: a longer title is more often a different cut
        if BAD.search(hay) and not (set(m.lower() for m in BAD.findall(hay)) <= qw):
            sc -= 5; why.append("cover/remix/lyrics/live version")
        if not 60 <= d <= 480:
            sc -= 6; why.append(f"length {d:.0f} s")
        out.append({"id": vid, "title": title, "channel": ch, "duration_s": d, "score": round(sc, 2), "why": why})
    return sorted(out, key=lambda x: -x["score"])


def in_library(vid):
    db = sqlite3.connect(LIB / "edit_assets.db")
    r = db.execute("select asset_id, name from assets where source_hint like ? and status='active'", (f"%watch?v={vid}%",)).fetchone()
    return r


def download(vid, workdir, allow_long=False):
    url = f"https://www.youtube.com/watch?v={vid}"
    d = run(["yt-dlp", "--encoding", "utf-8", "--no-playlist", "--skip-download", "--print", "%(duration)s|%(title)s", url]).stdout.strip().splitlines()[-1:]
    dur, _, title = (d[0] if d else "0|").partition("|")
    if float(dur or 0) > MAX_S and not allow_long:
        sys.exit(f"fetch_song: that video is {float(dur):.0f} s (over {MAX_S} s): a mix. Cut it at its chapters instead (import_music.py on the cuts).")
    wd = Path(workdir) / vid
    wd.mkdir(parents=True, exist_ok=True)
    r = run(["yt-dlp", "--no-playlist", "-f", "bestaudio", "-x", "--audio-format", "wav", "-o", str(wd / "song.%(ext)s"), url])
    if not (wd / "song.wav").exists():
        sys.exit("fetch_song: download failed:\n" + r.stderr[-600:])
    return wd / "song.wav", title, url


def add(vid, title=None, dry_run=False, workdir=None, allow_long=False):
    have = in_library(vid)
    if have and not dry_run:
        print(f"already in the library: {have[1]} ({have[0]})")
        return have[0]
    wd = workdir or (Path(tempfile.gettempdir()) / "fetch_song" if dry_run else LIB.parent / "00-inbox" / "songs")
    wav, vtitle, url = download(vid, wd, allow_long)
    title = title or vtitle
    clean = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60] or vid
    final = wav.with_name(clean + ".wav")
    wav.replace(final)
    if dry_run:
        import beat_map
        bm = beat_map.beat_map(final)
        print(f"DRY RUN (nothing filed): {final} - {bm['bpm']} BPM, {'steady' if bm['steady'] else 'NOT steady'} ({bm['residual_p90_ms']} ms), {bm['dur_s']} s")
        return None
    (wav.parent / "titles.json").write_text(json.dumps({clean: title}, ensure_ascii=False), encoding="utf-8")
    r = run([sys.executable, str(HERE / "import_music.py"), str(wav.parent), "--pack", "song-by-name", "--source", url, "--titles", str(wav.parent / "titles.json"), "--apply"])
    print(r.stdout.strip()[-400:])
    if r.returncode:
        sys.exit("fetch_song: import failed:\n" + r.stderr[-600:])
    run([sys.executable, str(HERE / "analyze_music.py")], env={"HF_HOME": str(Path.home() / ".claude-vision-data" / "hf")})
    row = in_library(vid)
    if not row:
        sys.exit("fetch_song: the song was not found in the library after import")
    db = sqlite3.connect(LIB / "edit_assets.db")
    x = db.execute("select b.bpm, b.steady, m.mood, m.vocals from music_beats b left join music_analysis m using(asset_id) where asset_id=?", (row[0],)).fetchone()
    print(f"FILED asset_id={row[0]} name={row[1]} bpm={x[0]} steady={bool(x[1])} mood={x[2]} vocals={round(x[3], 2) if x[3] is not None else '?'}")
    return row[0]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")     # song titles carry any script; the Windows console default would crash
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search"); s.add_argument("name"); s.add_argument("--n", type=int, default=5)
    a_ = sub.add_parser("add"); a_.add_argument("video_id"); a_.add_argument("--title"); a_.add_argument("--allow-long", action="store_true")
    g = sub.add_parser("get"); g.add_argument("name"); g.add_argument("--dry-run", action="store_true"); g.add_argument("--workdir")
    a = ap.parse_args()
    if a.cmd == "search":
        for c in search(a.name, a.n):
            print(f"{c['score']:>5}  {c['id']}  {c['duration_s']:.0f}s  {c['channel']} | {c['title']}  {'; '.join(c['why'])}")
    elif a.cmd == "add":
        add(a.video_id, a.title, allow_long=a.allow_long)
    else:
        found = search(a.name)
        if not found or found[0]["score"] < 2:
            sys.exit(f"fetch_song: no confident match for '{a.name}' (best: {found[0]['title'] if found else 'none'}); ask for a link instead")
        c = found[0]
        print(f"CHOSE {c['id']}: {c['title']} | {c['channel']} | {c['duration_s']:.0f} s | score {c['score']} {'; '.join(c['why'])}")
        add(c["id"], c["title"], dry_run=a.dry_run, workdir=a.workdir)


if __name__ == "__main__":
    main()
