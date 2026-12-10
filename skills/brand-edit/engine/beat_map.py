"""Beat map for any song, and cut-to-beat sync for a presenter_reel plan. Built 2026-12-03 from the study of reel Dgck4G3OVVi.

Idea: read the music first, then make the edit follow it. Any song works; no per-song hand work.

  python beat_map.py map  <song>  [--out beatmap.json]
      Finds the beats (librosa), fits ONE steady grid to them, writes bpm, grid beat times, bar starts (downbeats),
      and "steady" (false when the song drifts: loose live feel, tempo changes; then check by ear).
  python beat_map.py fit  <plan.json> <beatmap.json | --asset ID> [--out plan.beat.json] [--max-shift 0.15] [--min-start 0]
                          [--words words.json] [--gain-db -18] [--no-loop]
      --asset ID reads the beat map the library keeps (table music_beats, written by import_music.py) instead of a file.
      1. Chooses where in the song the reel starts ("start_s") so the most cuts land on a bar, beat or half-beat
         (first choice: the reel's first frame on a bar start).
      2. Moves each cut to the nearest half-beat if that is within --max-shift seconds (default 0.15 s = 4-5 frames;
         never into the middle of a spoken word when --words is given; never leaves a shot under 0.3 s).
      3. Writes the bed as <out>.music.wav: the song from the chosen start for the reel's length (starts at reel time 0). A song
         shorter than the reel is repeated from a bar start (whole bars, 8 ms crossfade, the beat never slips); --no-loop refuses instead.
      4. Writes the plan with the new shot times, "music" (a finish.py audio entry: wav = the bed, start_s 0, dur_s, fade_s, gain_db)
         and "beat_fit" (what moved, shot lengths in beats). Voice and captions are not touched.
      --start S keeps the music as it is in its own reel: it starts at S, only the cuts move. An asset filed from a reel (reel_music.py)
      brings its own start, so --start is not needed. --voice voice.wav sets the volume from measured levels: --under dB (14) below the voice.
  python beat_map.py bed --asset ID --dur SECONDS --out bed.wav [--start S] [--voice voice.wav] [--under 14]
      The bed alone, for a reel or story whose cuts do not move. Prints the gain to mix it with.
  python beat_map.py --selftest

Run with a python that has librosa, e.g. ~\\.claude-video-skills-data\\soundeffects-venv\\Scripts\\python.exe.
shortcut: one steady tempo per song and no speed change of the music; for a drifting song change the song (or stretch it) first.
shortcut: gain_db is a starting value, not measured against the voice; check the mix (qa_mix) before the reel ships.
"""
import argparse
import copy
import json
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

MIN_BPM, MAX_BPM = 80, 160     # a song is read in this range (one octave: 60 BPM is felt as 120, 240 as 120)
MIN_SHOT = 0.3
HOP = 128                      # analysis step 5.8 ms (librosa's default 23 ms rounds beats too coarsely)


def comb_grid(env, step, dur):
    """One steady grid found by trying every tempo and phase against the music's onset strength (no beat tracker, which
    flips between beat and off-beat on real songs). Returns period_s, offset_s of the first grid beat, grid times, residuals (s)."""
    from scipy.ndimage import gaussian_filter1d
    t_env = np.arange(len(env)) * step
    e = np.clip(env - np.median(env), 0, None)
    es = gaussian_filter1d(e, 0.02 / step)

    def best(bpms, phase_step, curve):
        top = (-1.0, 0.0, 0.0)
        for bpm in bpms:
            p = 60 / bpm
            ph = np.arange(0, p, phase_step)
            t = ph[:, None] + np.arange(int(dur / p) + 1)[None, :] * p
            sc = np.interp(t, t_env, curve, right=0).mean(axis=1)
            j = int(sc.argmax())
            if sc[j] > top[0]:
                top = (float(sc[j]), float(bpm), float(ph[j]))
        return top

    _, bpm, ph = best(np.arange(MIN_BPM, MAX_BPM + 0.01, 0.25), 0.01, es)
    _, bpm, ph = best(np.arange(bpm - 0.4, bpm + 0.41, 0.02), 0.003, es)
    p = 60 / bpm
    for _ in range(2):                                   # refine on the real onset peaks near each grid beat
        grid = ph + p * np.arange(int((dur - ph) / p) + 1)
        pk = []
        for k, g in enumerate(grid):
            a, b = int(max(g - 0.06, 0) / step), int((g + 0.06) / step) + 1
            if b - a > 2:
                j = a + int(np.argmax(e[a:b]))
                pk.append((k, j * step, e[j]))
        pk = np.array(pk)
        keep = pk[pk[:, 2] >= np.median(pk[:, 2])]
        (ph, p), *_ = np.linalg.lstsq(np.vstack([np.ones(len(keep)), keep[:, 0]]).T, keep[:, 1], rcond=None)
        ph, p = float(ph), float(p)
    o = float(ph - np.floor(ph / p) * p)
    grid = o + p * np.arange(int((dur - o) / p) + 1)
    res = np.abs(keep[:, 1][:, None] - grid[None, :]).min(axis=1)
    return p, o, grid, res


def beat_map(song):
    import librosa
    buf = hasattr(song, "read")                                        # an open wav (music_map.py: an Instagram song that is never saved)
    y, sr = librosa.load(song if buf else str(song), sr=22050, mono=True)
    dur = len(y) / sr
    env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=HOP)
    p, o, grid, res = comb_grid(env, HOP / sr, dur)
    fr = np.clip(librosa.time_to_frames(grid, sr=sr, hop_length=HOP), 0, len(env) - 1)
    d = int(np.argmax([env[fr][k::4].mean() for k in range(4)]))      # the beat position that hits hardest = bar start
    return {"song": "" if buf else str(Path(song).resolve()), "dur_s": round(dur, 3), "bpm": round(60 / p, 2), "period_s": round(p, 5),
            "offset_s": round(o, 4), "downbeat_phase": d, "beats": [round(float(t), 3) for t in grid],
            "downbeats": [round(float(t), 3) for t in grid[d::4]],
            "steady": bool(np.percentile(res, 90) <= 0.04), "residual_p90_ms": round(float(np.percentile(res, 90)) * 1000, 1)}


def load_asset(asset_id):
    """Beat map the library keeps for one music asset (table music_beats + assets.path)."""
    import os
    import sqlite3
    lib = Path(os.environ.get("EDIT_ASSET_LIBRARY", str(Path(__file__).resolve().parents[3] / "Master Assets" / "Edit Assets" / "_system")))
    r = sqlite3.connect(lib / "edit_assets.db").execute(
        "select a.path, b.bpm, b.period_s, b.offset_s, b.downbeat_phase, b.steady, b.residual_p90_ms, b.dur_s, b.beats_json, b.use_start_s from music_beats b join assets a using(asset_id) where asset_id=?",
        (asset_id,)).fetchone()
    if not r:
        sys.exit(f"beat_map: no beat map for asset {asset_id} (run import_music.py, or beat_map.py map)")
    beats = json.loads(r[8])
    return {"song": r[0], "bpm": r[1], "period_s": r[2], "offset_s": r[3], "downbeat_phase": r[4], "steady": bool(r[5]), "residual_p90_ms": r[6],
            "dur_s": r[7], "beats": beats, "downbeats": beats[r[4]::4], "use_start_s": r[9]}


def level_db(path, start=0.0, dur=None):
    """Loudness of the parts that are heard: mean power of the 0.4 s pieces within 20 dB of the loudest piece."""
    import soundfile as sf
    y, sr = sf.read(str(path), always_2d=True)
    y = y[int(start * sr):int((start + dur) * sr) if dur else None].mean(axis=1)
    n = int(0.4 * sr)
    pw = np.array([np.mean(y[i:i + n] ** 2) for i in range(0, max(len(y) - n, 1), n)]) + 1e-12
    return float(10 * np.log10(pw[pw >= pw.max() / 100].mean()))


def bed_for(bm, start_s, dur, out, voice=None, under=14.0, loop=True):
    """Write the bed (repeated from a bar when the music is shorter). Returns (gain_db or None, loop bar, bars)."""
    looped = start_s + dur > bm["dur_s"] + 0.05
    if looped and not loop:
        sys.exit("beat_map: the music is shorter than the reel (--no-loop)")
    b0, bars = make_bed(bm, start_s, dur, out, looped)
    return (round(level_db(voice) - under - level_db(out), 1) if voice else None), b0, bars


def make_bed(bm, start_s, dur, out, loop):
    """The music bed for the reel, one ready file that starts at reel time 0. Not looped: the song from start_s for dur seconds.
    Looped: the song from start_s, repeated from a bar start over whole bars until it is dur seconds long; the grid keeps its phase."""
    import soundfile as sf
    y, sr = sf.read(bm["song"], always_2d=True)
    if not loop:
        sf.write(str(out), y[int(round(start_s * sr)):int(round((start_s + dur) * sr))], sr)
        return None, 0
    bar = 4 * bm["period_s"]
    db = [t for t in bm["downbeats"] if t >= start_s]
    if not db:
        sys.exit("beat_map: no bar start after the chosen start; cannot loop this song")
    b0 = db[0]
    bars = int((len(y) / sr - 0.05 - b0) // bar)
    if bars < 2:
        sys.exit("beat_map: less than 2 whole bars to repeat; pick a longer song")
    i0, i1 = int(round(b0 * sr)), int(round((b0 + bars * bar) * sr))
    x, head = int(0.008 * sr), y[int(round(start_s * sr)):int(round(b0 * sr))]
    seg = y[i0:i1 + x].copy()
    fo, fi = np.linspace(1, 0, x)[:, None], np.linspace(0, 1, x)[:, None]
    L, n = i1 - i0, int(np.ceil((dur - (b0 - start_s)) * sr / (i1 - i0))) + 1
    buf = np.zeros((len(head) + n * L + x, y.shape[1]))
    buf[:len(head)] = head
    for k in range(n):
        g = seg.copy()
        g[-x:] *= fo
        if k:
            g[:x] *= fi
        buf[len(head) + k * L:len(head) + k * L + len(g)] += g
    sf.write(str(out), buf[:int(round(dur * sr))], sr)
    return b0, bars


def _inside_word(t, words):
    return any(w[0] + 0.03 < t < w[1] - 0.03 for w in words)


def _words(path):
    out = []
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    for w in d["words"] if isinstance(d, dict) else d:      # voiceover-render's words.json, or a plain list
        out.append((float(w.get("s", w.get("start"))), float(w.get("e", w.get("end")))))
    return out


def fit(plan, bm, max_shift=0.15, min_start=0.0, words=None, gain_db=-18.0, loop=True, start=None):
    plan = copy.deepcopy(plan)
    shots = plan["shots"]
    p, o, d = bm["period_s"], bm["offset_s"], bm["downbeat_phase"]
    h = p / 2
    cuts = [s["start"] for s in shots[1:]]
    dur = shots[-1]["end"] + float(plan.get("tail", 0))

    def err(t, s):
        x = (t + s - o) / h
        return (x - round(x)) * h

    s0 = min(range(int(h * 1000)), key=lambda ms: sum(min(abs(err(c, ms / 1000)), max_shift) ** 2 for c in cuts)) / 1000

    def score(s):
        tot = 0.0
        for t, wt in [(0.0, 2.0)] + [(c, 1.0) for c in cuts]:
            if abs(err(t, s)) > max_shift:
                continue
            k = round((t + s - o) / h)
            tot += wt * (2 if k % 2 == 0 and (k // 2) % 4 == d else 1 if k % 2 == 0 else 0.5)
        return tot

    fits = lambda c: c + dur <= bm["dur_s"]
    room = lambda c: bm["dur_s"] - c >= 8 * p + 0.3          # a looped song needs 2 whole bars after its start
    cands = [start] if start is not None and (fits(start) or (loop and room(start))) else [] if start is not None else [s0 + j * h for j in range(32) if s0 + j * h >= min_start and (fits(s0 + j * h) or (loop and room(s0 + j * h)))]
    if not cands:
        sys.exit("beat_map: the song is too short for this reel (--no-loop, or no 2 bars left); pick a longer song or lower --min-start")
    s = max(cands, key=lambda c: (score(c) - (0 if fits(c) else 0.5), -c))

    moved, new = [], []
    for i, sh in enumerate(shots[1:], 1):
        c = sh["start"]
        t = o - s + round((c + s - o) / h) * h
        ok = abs(t - c) <= max_shift
        prev = new[-1] if new else shots[0]["start"]
        nxt = shots[i + 1]["start"] if i + 1 < len(shots) else shots[-1]["end"]
        ok = ok and t - prev >= MIN_SHOT and nxt - t >= MIN_SHOT
        ok = ok and not (words and _inside_word(t, words) and not _inside_word(c, words))
        new.append(t if ok else c)
        moved.append(round((new[-1] - c) * 1000) if ok else None)
    for i, t in enumerate(new, 1):
        shots[i - 1]["end"] = round(t, 3)
        shots[i]["start"] = round(t, 3)
    bounds = [shots[0]["start"]] + new + [shots[-1]["end"]]
    on = [abs(err(t, s)) < 0.02 for t in new]
    plan["music"] = {"wav": bm["song"], "start_s": round(s, 3), "dur_s": round(dur, 3), "fade_s": 0.5, "gain_db": gain_db}
    if not fits(s):
        plan["music"]["loop"] = True                          # the CLI writes the looped file and points "wav" at it
    plan["beat_fit"] = {"bpm": bm["bpm"], "steady": bm["steady"], "cuts": len(new), "on_grid": sum(on),
                        "unsnapped_cuts": [i + 1 for i, v in enumerate(on) if not v], "moved_ms": moved,
                        "first_frame_on_bar": abs(err(0, s)) < 0.02 and round((s - o) / h) % 2 == 0 and (round((s - o) / h) // 2) % 4 == d,
                        "shot_lengths_beats": [round((b - a) / p, 2) for a, b in zip(bounds, bounds[1:])]}
    return plan


def selftest():
    sr, bpm, off = 22050, 120, 0.13
    t = np.arange(int(sr * 24)) / sr
    y = np.zeros_like(t)
    for n in range(int((24 - off) / 0.5)):
        i = int((off + n * 0.5) * sr)
        k = np.arange(min(1500, len(y) - i))
        y[i:i + len(k)] += (1.0 if n % 4 == 0 else 0.5) * np.sin(2 * np.pi * 1000 * k / sr) * np.exp(-k / 300)
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "click.wav"
        with wave.open(str(f), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes((np.clip(y, -1, 1) * 32000).astype(np.int16).tobytes())
        bm = beat_map(f)
        short = Path(td) / "short.wav"                     # 10 s of the same click, for the loop test
        with wave.open(str(short), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes((np.clip(y[:sr * 10], -1, 1) * 32000).astype(np.int16).tobytes())
        sbm = beat_map(short)
        lplan = {"shots": [{"start": 0.0, "end": 7.7}, {"start": 7.7, "end": 15.3}, {"start": 15.3, "end": 20.0}], "tail": 0.0}
        lout = fit(lplan, sbm)
        assert lout["music"].get("loop"), "a 10 s song under a 20 s reel must loop"
        make_bed(sbm, lout["music"]["start_s"], lout["music"]["dur_s"], Path(td) / "loop.wav", True)
        lbm = beat_map(Path(td) / "loop.wav")
        assert abs(lbm["bpm"] - bpm) < 1.5 and lbm["steady"] and 19.5 < lbm["dur_s"] < 20.5, lbm
        try:
            fit(lplan, sbm, loop=False)
            raise AssertionError("--no-loop must refuse a short song")
        except SystemExit:
            pass
    assert abs(bm["bpm"] - bpm) < 1.5, bm["bpm"]
    assert abs(((bm["offset_s"] - off + 0.25) % 0.5) - 0.25) < 0.03, bm["offset_s"]
    assert bm["steady"], bm["residual_p90_ms"]
    plan = {"shots": [{"start": 0.0, "end": 1.2}, {"start": 1.2, "end": 2.7}, {"start": 2.7, "end": 4.1}, {"start": 4.1, "end": 6.3}, {"start": 6.3, "end": 8.0}], "tail": 1.0}
    out = fit(plan, bm)
    s = out["music"]["start_s"]
    for sh in out["shots"][1:]:
        x = (sh["start"] + s - bm["offset_s"]) / (bm["period_s"] / 2)
        assert abs(x - round(x)) * bm["period_s"] / 2 < 0.02, (sh, x)
    assert out["beat_fit"]["on_grid"] == 4 and out["shots"][0]["end"] == out["shots"][1]["start"]
    fixed = fit(plan, bm, start=3.1)                         # the music keeps its own start; only the cuts move
    assert fixed["music"]["start_s"] == 3.1 and all(abs(a["start"] - b["start"]) <= 0.151 for a, b in zip(fixed["shots"], plan["shots"]))
    assert fixed["beat_fit"]["on_grid"] >= 3, fixed["beat_fit"]
    with tempfile.TemporaryDirectory() as td:
        import soundfile as sf
        v, q = Path(td) / "v.wav", Path(td) / "q.wav"
        sf.write(str(v), 0.2 * np.sin(np.arange(sr * 4) * 0.1), sr); sf.write(str(q), 0.5 * np.sin(np.arange(sr * 4) * 0.1), sr)
        assert abs((level_db(q) - level_db(v)) - 20 * np.log10(2.5)) < 0.1
    print("selftest ok:", bm["bpm"], "bpm, start_s", s, out["beat_fit"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    m = sub.add_parser("map"); m.add_argument("song"); m.add_argument("--out")
    f = sub.add_parser("fit"); f.add_argument("plan"); f.add_argument("beatmap", nargs="?"); f.add_argument("--asset"); f.add_argument("--out"); f.add_argument("--no-loop", action="store_true")
    f.add_argument("--max-shift", type=float, default=0.15); f.add_argument("--min-start", type=float, default=0.0)
    f.add_argument("--words"); f.add_argument("--gain-db", type=float, default=-18.0)
    f.add_argument("--start", type=float); f.add_argument("--voice"); f.add_argument("--under", type=float, default=14.0)
    b = sub.add_parser("bed"); b.add_argument("--asset", required=True); b.add_argument("--dur", type=float, required=True); b.add_argument("--out", required=True)
    b.add_argument("--start", type=float); b.add_argument("--voice"); b.add_argument("--under", type=float, default=14.0)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.cmd == "map":
        bm = beat_map(a.song)
        out = Path(a.out or Path(a.song).stem + ".beatmap.json")
        out.write_text(json.dumps(bm, indent=1), encoding="utf-8")
        print(f"wrote {out}: {bm['bpm']} BPM, {len(bm['beats'])} beats, steady={bm['steady']} (p90 off-grid {bm['residual_p90_ms']} ms)")
    elif a.cmd == "bed":
        bm = load_asset(a.asset)
        s = a.start if a.start is not None else bm["use_start_s"] or 0.0
        gain, b0, bars = bed_for(bm, s, a.dur, a.out, a.voice, a.under)
        print(f"wrote {a.out}: music from {s:.2f} s" + (f", repeated {bars} bars from {b0:.2f} s" if bars else "") + (f", mix it at {gain} dB ({a.under:g} dB under the voice)" if gain is not None else ""))
    elif a.cmd == "fit":
        if not (a.beatmap or a.asset):
            sys.exit("beat_map: give a beatmap.json or --asset ID")
        bm = load_asset(a.asset) if a.asset else json.loads(Path(a.beatmap).read_text(encoding="utf-8"))
        plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
        res = fit(plan, bm, a.max_shift, a.min_start, _words(a.words) if a.words else None, a.gain_db, not a.no_loop, a.start if a.start is not None else bm.get("use_start_s"))
        out = Path(a.out or Path(a.plan).with_suffix(".beat.json"))
        bed = out.with_suffix(".music.wav")                  # always written: mixers use this file from 0 s, no -ss, no -stream_loop
        looped = bool(res["music"].get("loop"))
        b0, bars = make_bed(bm, res["music"]["start_s"], res["music"]["dur_s"], bed, looped)
        if a.voice:
            res["music"]["gain_db"] = round(level_db(a.voice) - a.under - level_db(bed), 1)
            print(f"music volume {res['music']['gain_db']} dB ({a.under:g} dB under the voice)")
        res["music"].update(wav=str(bed), song_start_s=res["music"]["start_s"], start_s=0.0)
        if looped:
            res["music"].update(looped_from_bar_s=round(b0, 3), loop_bars=bars)
            print(f"song shorter than the reel: repeated {bars} bars from {b0:.2f} s")
        out.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
        r = res["beat_fit"]
        print(f"wrote {out}: music starts at {res['music']['start_s']} s, {r['on_grid']}/{r['cuts']} cuts on the grid, first frame on a bar: {r['first_frame_on_bar']}, shot lengths in beats {r['shot_lengths_beats']}")
        if not r["steady"]:
            print("WARNING: this song's tempo is not steady; listen before using it")
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
