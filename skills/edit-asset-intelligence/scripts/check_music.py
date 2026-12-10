"""Technical listening check for every song in the music library (owner 2026-12-06: music gets the same care as sound effects).
Measures what a person would hear as "bad": clipping, dead air, a dull / low-bitrate sound, an abrupt end, mono, unsteady beat, a wrong tempo label.
Writes table music_check in edit_assets.db: verdict pass | check | fail + the reasons. music_map.py skips 'fail'. Local, zero Claude tokens, no paid calls.
It cannot judge taste or whether the song suits a brand: 'check' means play it once before first use.
Usage (sfx venv): python check_music.py [--asset ID] [--selftest]"""
import argparse, sqlite3, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); from assetlib import LIB

LIMITS = dict(clip_frac_fail=0.01, clip_frac_check=0.001, gap_fail_s=3.0, gap_check_s=1.5, rolloff_fail_hz=9000, rolloff_check_hz=13000,
              min_len_s=20, tempo_ratio_tol=0.08, mood_score_check=0.40)


def db_(x): return float(20 * np.log10(max(float(x), 1e-9)))


def measure(y, sr, ch):
    """y mono float array, sr, ch = channels in the file. Returns raw measurements."""
    hop = int(sr * 0.25); n = len(y) // hop
    rms = np.array([np.sqrt((y[k * hop:(k + 1) * hop] ** 2).mean()) for k in range(n)]) + 1e-9; rd = 20 * np.log10(rms)
    med = float(np.median(rd))
    lo, hi = int(n * 0.03), max(int(n * 0.97), 1)                        # ignore the song's own fade in and out
    quiet = rd[lo:hi] < -55; gap = run = 0
    for q in quiet:
        run = run + 1 if q else 0; gap = max(gap, run)
    # top of the sound = highest pitch within 70 dB of the loudest band, averaged over up to 60 s (YouTube-sourced audio normally stops at 15-16 kHz)
    w = np.hanning(4096); yy = y[: sr * 60]; fr = [yy[k:k + 4096] * w for k in range(0, max(len(yy) - 4096, 1), 2048)]
    psd = 10 * np.log10(np.mean([np.abs(np.fft.rfft(x)) ** 2 for x in fr if len(x) == 4096], axis=0) + 1e-20)
    rolloff = float(np.fft.rfftfreq(4096, 1 / sr)[np.where(psd > psd.max() - 70)[0].max()])
    return dict(peak_db=db_(np.abs(y).max()), clip_frac=float((np.abs(y) >= 0.999).mean()), loud_db=med, gap_s=gap * 0.25, rolloff_hz=rolloff,
                end_drop_db=float(rd[-1] - med) if n else 0.0, mono=int(ch == 1), dur_s=len(y) / sr)


def judge(m, tempo=None, bpm=None, steady=None, mood_score=None, vocals=None):
    """Returns (verdict, [reasons], [notes]). Reasons decide the verdict; notes are facts the picker or a person should know."""
    L = LIMITS; fail, check, notes = [], [], []
    if m["dur_s"] < L["min_len_s"]: fail.append(f"only {m['dur_s']:.0f} s long")
    if m["clip_frac"] >= L["clip_frac_fail"]: fail.append(f"clipped: {m['clip_frac'] * 100:.1f}% of samples at the limit")
    elif m["clip_frac"] >= L["clip_frac_check"]: check.append(f"some clipping ({m['clip_frac'] * 100:.2f}% of samples)")
    if m["gap_s"] >= L["gap_fail_s"]: fail.append(f"{m['gap_s']:.1f} s of near silence inside the song")
    elif m["gap_s"] >= L["gap_check_s"]: check.append(f"{m['gap_s']:.1f} s near-silent gap (a break, or dead air)")
    if m["rolloff_hz"] < L["rolloff_fail_hz"]: fail.append(f"dull sound: nothing above {m['rolloff_hz'] / 1000:.1f} kHz (low-quality source)")
    elif m["rolloff_hz"] < L["rolloff_check_hz"]: check.append(f"slightly dull: top at {m['rolloff_hz'] / 1000:.1f} kHz")
    if steady == 0: check.append("beat not steady: cuts will not land on beats")
    if mood_score is not None and mood_score < L["mood_score_check"]: check.append(f"mood label unsure ({mood_score:.2f})")
    if m["end_drop_db"] > -10: notes.append("ends abruptly (no fade): fade it out when used")
    if m["mono"]: notes.append("mono file")
    if vocals is not None and vocals > 0.6: notes.append("sung lyrics: keep it for no-voice posts or very low under a voice")
    if tempo and bpm and abs(tempo / bpm - 1) > L["tempo_ratio_tol"]: notes.append(f"analysis tempo {tempo:.0f} differs from the beat map {bpm:.0f}: use the beat map")
    return ("fail" if fail else "check" if check else "pass"), fail + check, notes


def run(a):
    import librosa
    db = sqlite3.connect(LIB / "edit_assets.db")
    db.execute("""create table if not exists music_check(asset_id text primary key, verdict text, reasons text, notes text, peak_db real, loud_db real, clip_frac real,
        gap_s real, rolloff_hz real, end_drop_db real, mono int, checked text default (date('now')))""")
    q = """select a.asset_id, a.path, m.tempo, m.mood_score, m.vocals, b.bpm, b.steady from assets a left join music_analysis m using(asset_id)
        left join music_beats b using(asset_id) where a.kind='music' and a.status='active'""" + (" and a.asset_id=?" if a.asset else "")
    out = []
    for aid, path, tempo, ms, voc, bpm, steady in db.execute(q, (a.asset,) if a.asset else ()).fetchall():
        p = Path(path) if Path(path).is_absolute() else LIB.parent / path
        if not p.exists(): out.append((aid, "fail", "file missing", "")); db.execute("insert or replace into music_check(asset_id,verdict,reasons,notes) values(?,?,?,?)", (aid, "fail", "file missing", "")); continue
        y, sr = librosa.load(str(p), sr=None, mono=False); ch = 1 if y.ndim == 1 else y.shape[0]; y = y if y.ndim == 1 else y.mean(0)
        m = measure(y, sr, ch); v, why, notes = judge(m, tempo, bpm, steady, ms, voc)
        db.execute("insert or replace into music_check(asset_id,verdict,reasons,notes,peak_db,loud_db,clip_frac,gap_s,rolloff_hz,end_drop_db,mono) values(?,?,?,?,?,?,?,?,?,?,?)",
                   (aid, v, "; ".join(why), "; ".join(notes), m["peak_db"], m["loud_db"], m["clip_frac"], m["gap_s"], m["rolloff_hz"], m["end_drop_db"], m["mono"]))
        out.append((aid, v, "; ".join(why), p.name[:40]))
    db.commit()
    for o in out: print(o)
    print({k: sum(1 for o in out if o[1] == k) for k in ("pass", "check", "fail")})


def selftest():
    sr = 44100; t = np.arange(sr * 40) / sr; clean = 0.3 * np.sin(2 * np.pi * 440 * t) * (1 + 0.5 * np.sin(2 * np.pi * 2 * t))
    dull = clean.copy(); clean = clean + 0.05 * np.random.default_rng(1).standard_normal(len(t)); clean[-sr // 2:] *= np.linspace(1, 0, sr // 2)
    v, why, _ = judge(measure(clean, sr, 2), steady=1); assert v == "pass", (v, why)
    v, why, _ = judge(measure(dull, sr, 2), steady=1); assert v == "fail" and "dull" in why[0], (v, why)   # a pure tone has nothing above 440 Hz
    loud = np.clip(clean * 8, -1, 1); v, why, _ = judge(measure(loud, sr, 2), steady=1); assert v == "fail" and any("clipped" in w for w in why), (v, why)
    gap = clean.copy(); gap[sr * 10: sr * 15] = 0; v, why, _ = judge(measure(gap, sr, 2), steady=1); assert any("silence" in w for w in why), why
    short = clean[: sr * 10]; v, why, _ = judge(measure(short, sr, 2), steady=1); assert v == "fail" and "long" in why[0], why
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--asset"); ap.add_argument("--selftest", action="store_true"); a = ap.parse_args()
    selftest() if a.selftest else run(a)
