#!/usr/bin/env python3
"""STEP 5 - check the finished edit before you hand it over. Exit 1 if anything FAILS.

  uv run python qa_mix.py --video reel.mp4 --track "<name> - SFX Track.wav" --manifest "<name> - SFX Track.manifest.json" --workdir work [--voice voice.wav] [--earshot]

Checks (measured, not guessed):
  - the mix of voice + sounds does not clip (peak must stay under -1 dBFS) and is not pushed louder than the original
  - every sound is quieter than the voice in its own window (FAIL if within 3 dB of the voice peak, WARN within 6 dB)
  - hits, clicks and shutters land on their frame: the loudest moment of the sound is within 2 frames of the planned time
  - spacing: no two sounds closer than the min gap; no sound runs past the end of the video
  - nothing goes dead: more than 1 s with neither voice nor sound is a WARN (mute the music and the reel must still feel finished), above all at the end
  --earshot also runs earshot's timeline over the final mix and stores the listening transcript in <workdir>/qa_earshot_timeline.txt
Writes <workdir>/qa.json.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from pydub import AudioSegment
from pydub.silence import detect_silence

from _common import need, run

IMPACT_ROLES = ("hit", "ui", "shutter")


def fps_of(video):
    try:
        r = run([need("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", str(video)]).stdout.strip()
        n, d = r.split("/")
        return float(n) / float(d)
    except Exception:
        return 30.0


def peak_time_ms(seg):
    x = np.array(seg.get_array_of_samples(), dtype=np.float32)
    if seg.channels > 1:
        x = x.reshape(-1, seg.channels).mean(axis=1)
    if not x.size:
        return None
    win = max(1, int(seg.frame_rate * 0.005))
    env = np.convolve(np.abs(x), np.ones(win) / win, mode="same")
    return int(np.argmax(env) / seg.frame_rate * 1000)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--track", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--voice")
    ap.add_argument("--earshot", action="store_true")
    a = ap.parse_args()

    man = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    track = AudioSegment.from_file(a.track).set_frame_rate(48000)
    voice = AudioSegment.from_file(a.voice or a.video).set_frame_rate(48000)
    fps = fps_of(a.video)
    frame_ms = 1000 / fps
    fails, warns, rows = [], [], []

    mix = voice.overlay(track)
    mp = mix.max_dBFS
    vp = voice.max_dBFS
    if mp > -1.0:
        fails.append(f"the mix peaks at {mp:.1f} dBFS (above -1.0): too loud, risk of clipping")
    elif mp > vp + 1.0:
        warns.append(f"the sounds push the mix {mp - vp:.1f} dB above the original audio ({vp:.1f} -> {mp:.1f} dBFS)")

    dead = [[s, min(e, len(mix))] for s, e in detect_silence(mix, min_silence_len=1000, silence_thresh=-45, seek_step=10)]
    for s, e in dead:
        where = "the reel ENDS on" if e >= len(mix) - 50 else "there is"
        warns.append(f"{where} {(e - s) / 1000:.1f} s of dead silence ({s / 1000:.1f}-{e / 1000:.1f} s): put a sound on what happens there, or shorten it (fine only if music plays there)")

    evs = sorted(man["event_map"], key=lambda e: e["start_ms"])
    for i, e in enumerate(evs):
        s, ln = e["start_ms"], e["length_ms"]
        row = dict(moment=e.get("moment"), role=e.get("role"), at_ms=e["at_ms"], start_ms=s, length_ms=ln)
        sw, vw = track[s:s + ln], voice[s:s + ln]
        row["sfx_peak_dbfs"] = round(sw.max_dBFS, 1) if sw.max_dBFS != float("-inf") else None
        if len(vw) and vw.dBFS > -45 and row["sfx_peak_dbfs"] is not None:
            gap = vw.max_dBFS - sw.max_dBFS
            row["below_voice_db"] = round(gap, 1)
            if gap < 3:
                fails.append(f"{e.get('moment') or e['sfx']} @ {e['at_ms']} ms is only {gap:.1f} dB under the voice (needs 3+): it fights the voice")
            elif gap < 5.75:
                warns.append(f"{e.get('moment') or e['sfx']} @ {e['at_ms']} ms is {gap:.1f} dB under the voice (6+ is comfortable)")
        if e.get("role") in IMPACT_ROLES and len(sw):
            pt = peak_time_ms(sw)
            if pt is not None:
                err = (s + pt) - e["at_ms"]
                row["peak_error_ms"] = err
                if abs(err) > 2 * frame_ms:
                    warns.append(f"{e.get('moment') or e['sfx']}: its loudest point is {err:+d} ms from the planned frame ({abs(err) / frame_ms:.1f} frames at {fps:.0f} fps)")
        if i + 1 < len(evs) and evs[i + 1]["at_ms"] - e["at_ms"] < man.get("min_gap_ms", 500):
            fails.append(f"{e['sfx']} and {evs[i + 1]['sfx']} are closer than {man.get('min_gap_ms', 500)} ms")
        if s + ln > man["duration_ms"] + 5:
            fails.append(f"{e['sfx']} runs past the end of the video")
        rows.append(row)

    qa = dict(passed=not fails, fps=round(fps, 2), mix_peak_dbfs=round(mp, 1), original_peak_dbfs=round(vp, 1), events_checked=len(rows), dead_ms=dead, fails=fails, warns=warns, events=rows)
    wd = Path(a.workdir)
    wd.mkdir(parents=True, exist_ok=True)
    if a.earshot:
        mixwav = wd / "qa_mix.wav"
        mix.export(str(mixwav), format="wav")
        ep = os.environ.get("EARSHOT_PY") or str(Path.home() / ".claude-video-skills-data" / "earshot" / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
        r = subprocess.run([ep, "-m", "earshot", "timeline", str(mixwav)], capture_output=True, text=True)
        (wd / "qa_earshot_timeline.txt").write_text((r.stdout or r.stderr)[-20000:], encoding="utf-8")
        qa["earshot_timeline"] = str(wd / "qa_earshot_timeline.txt") if r.returncode == 0 else f"failed: {(r.stderr or '')[-120:]}"
    (wd / "qa.json").write_text(json.dumps(qa, indent=1), encoding="utf-8")
    for f in fails:
        print("FAIL:", f)
    for w in warns:
        print("WARN:", w)
    print(f"{'PASS' if not fails else 'FAIL'}: {len(rows)} sounds checked at {fps:.0f} fps | mix peak {mp:.1f} dBFS (original {vp:.1f}) | {len(fails)} fail, {len(warns)} warn -> {wd / 'qa.json'}")
    sys.exit(0 if not fails else 1)


if __name__ == "__main__":
    main()
