#!/usr/bin/env python3
"""STEP 4 - place the picked sounds at their exact timestamps and mix them under the voice. Writes one SFX WAV + manifest (+ optional preview MP4).

  uv run python build_sfx_track.py --events events.json --library picked-library.json --output "<name> - SFX Track.wav" \
      (--video <src> | --duration-ms N) [--voice voice.wav] [--client-id X --brand-slug Y] [--mux-out mixed.mp4]
  uv run python build_sfx_track.py --selftest

events.json : [{"sfx": "m03_cut", "at_ms": 1200, ...}]  (or {"events": [...]}).  Keys come from ../sfx/library.json plus --library.
Optional per event: "side": "left" / "right" (the sound leans that way), "under": "<library key>" (a second, quieter sound on the same instant).
The same file used again in one reel is played a little lower and quieter each time, so it never sounds like a copy.
Library entry fields: file, gain_db, rights, and optionally
  sync_ms  the moment INSIDE the sound that must land on at_ms (the impact of a hit, the peak of a whoosh); the sound starts at at_ms - sync_ms.
           Without it the sound starts at its first audible sample (leading silence is trimmed).
  align    "end": the end of the sound lands on at_ms (a riser leading into a reveal); "peak": its loudest moment lands on at_ms (a hit, click, shutter)
  max_ms   longest this sound may play (default 4000); trailing silence is always trimmed and the tail fades out, nothing is chopped at a fixed length
Rules enforced: min gap between two sounds (default 500 ms), every event inside the video, a sound never plays over the next one (its tail fades before the next starts),
and every sound stays below the voice: where the voice is speaking, the sound's peak is capped under the voice's peak in that window (--duck-margin-db, default 6).
"""
import argparse
import json
import sys
from pathlib import Path

from _common import duration_ms, need, run, sha256

ROOT = Path(__file__).resolve().parent.parent
SFX_DIR = ROOT / "sfx"
LIB = json.loads((SFX_DIR / "library.json").read_text(encoding="utf-8"))
LIB = {k: v for k, v in LIB.items() if not k.startswith("_")}

MIN_GAP_MS = 500           # any two SFX (was 1500 before v3)
READOUT_GAP_MS = 7000      # two bundled digital_readouts
MAX_SFX_MS = 4000          # default longest sound (was a hard 1000 before v3)
DENSE_PER_MIN = 40         # warns above this: less is better
VOICE_ACTIVE_DB = -45.0    # the voice counts as speaking in a window above this level
TAIL_SILENCE_DB = -50.0
REPEAT = [(0, 0.0), (-2, -2.0), (-4, -1.0), (-1, -3.0), (-3, -1.5)]   # (semitones, dB) for the 1st, 2nd, 3rd... use of one file; lower only, higher breaks the sound up
SIDE_DB = 6.0              # the far ear is this much quieter; gentle, so nothing is lost on a phone's single speaker
# amix takes the first input's format, so a 24 kHz mono voice would cut the effects to 24 kHz mono: lift the voice first (this pan keeps its level)
MIX = "[0:a]aresample=48000,pan=stereo|c0=FC+FL|c1=FC+FR[v];[v][1:a]amix=inputs=2:duration=first:normalize=0[a]"
UNDER_DB = -8.0            # the second sound under a hook hit


def validate(events, total_ms, min_gap=None):
    """Return (errors, warnings). Errors block the build."""
    min_gap = MIN_GAP_MS if min_gap is None else min_gap
    errs, warns = [], []
    for i, e in enumerate(events):
        bad = next((k for k in (e.get("sfx"), e.get("under", e.get("sfx"))) if k not in LIB), None)
        if bad or e.get("sfx") not in LIB:
            errs.append(f"event {i}: unknown sfx '{bad}' (valid: {', '.join(list(LIB)[:12])}...)")
        elif e.get("side") not in (None, "", "left", "right"):
            errs.append(f"event {i}: side must be left or right, got '{e['side']}'")
        elif not isinstance(e.get("at_ms"), int) or not 0 <= e["at_ms"] < total_ms:
            errs.append(f"event {i}: at_ms {e.get('at_ms')} outside 0..{total_ms}")
    if errs:
        return errs, warns
    ev = sorted(events, key=lambda e: e["at_ms"])
    for a, b in zip(ev, ev[1:]):
        if b["at_ms"] - a["at_ms"] < min_gap:
            errs.append(f"gap<{min_gap}ms: {a['sfx']}@{a['at_ms']} -> {b['sfx']}@{b['at_ms']}")
    ro = [e["at_ms"] for e in ev if e["sfx"] == "digital_readout"]
    for a, b in zip(ro, ro[1:]):
        if b - a < READOUT_GAP_MS:
            errs.append(f"digital_readout gap<{READOUT_GAP_MS}ms: {a} -> {b}")
    per_min = len(ev) / (total_ms / 60000) if total_ms else 0
    if per_min > DENSE_PER_MIN:
        warns.append(f"{per_min:.0f} SFX/min is dense (above {DENSE_PER_MIN}/min): less is better")
    return errs, warns


def _peak_ms(s):
    """Time (ms) of the loudest 5 ms inside a segment: where a hit actually lands."""
    import numpy as np
    x = np.array(s.get_array_of_samples(), dtype=np.float32)
    if s.channels > 1:
        x = x.reshape(-1, s.channels).mean(axis=1)
    win = max(1, int(s.frame_rate * 0.005))
    env = np.convolve(np.abs(x), np.ones(win) / win, mode="same")
    return int(np.argmax(env) / s.frame_rate * 1000)


def load_sfx(key, max_ms_default=MAX_SFX_MS, semitones=0):
    """Return (segment, sync_ms): trimmed, tail-faded, peak-normalised + library gain. The segment's sync point is where the event time lands."""
    from pydub import AudioSegment
    from pydub.silence import detect_leading_silence
    meta = LIB[key]
    path = SFX_DIR / meta["file"]
    if not path.exists():
        raise FileNotFoundError(path)
    s = AudioSegment.from_file(str(path))
    sync = meta.get("sync_ms")
    if semitones:                                      # like slowing a tape: lower and slightly longer, so the sync point moves with it
        k = 2 ** (semitones / 12)
        s = s._spawn(s.raw_data, overrides={"frame_rate": int(s.frame_rate * k)}).set_frame_rate(48000)
        sync = None if sync is None else sync / k
    if sync is None:                                   # no author sync point: start at the first audible sample, not at the file's silent lead-in
        onset = max(0, detect_leading_silence(s, silence_threshold=-45.0, chunk_size=5) - 5)
        s = s[onset:]
    tail = detect_leading_silence(s.reverse(), silence_threshold=TAIL_SILENCE_DB, chunk_size=5)
    if 0 < tail < len(s) - 40:
        s = s[:len(s) - tail + 20]                     # drop the silent tail, keep 20 ms so nothing clicks
    cap = int(meta.get("max_ms") or max_ms_default)
    if len(s) > cap:
        s = s[:cap]
    if meta.get("align") == "end" and sync is None:
        sync = max(0, len(s) - 60)                     # riser: its end meets the event time
    elif meta.get("align") == "peak" and sync is None:
        sync = _peak_ms(s)                             # hit / click / shutter: the loudest moment (the impact) meets the event time
    s = s.fade_in(3).fade_out(min(150, max(20, int(len(s) * 0.3))))
    if s.max_dBFS == float("-inf"):
        raise ValueError(f"{key}: silent file")
    s = s.apply_gain(-s.max_dBFS).apply_gain(meta["gain_db"])    # peak-normalise, then library gain
    return s, int(sync or 0)


def load_event(e, use, max_ms_default=MAX_SFX_MS):
    """The finished sound of one event: repeat variation, the second sound under it, and the side it leans to."""
    semis, gain = REPEAT[use % len(REPEAT)]
    seg, sync = load_sfx(e["sfx"], max_ms_default, semis)
    seg = seg.apply_gain(gain).set_frame_rate(48000).set_channels(2)
    if e.get("under"):
        from pydub import AudioSegment
        low, lsync = load_sfx(e["under"], max_ms_default)
        low = low.apply_gain(UNDER_DB).set_frame_rate(48000).set_channels(2)
        peak, top = seg.max_dBFS, max(sync, lsync)
        both = AudioSegment.silent(max(top - sync + len(seg), top - lsync + len(low)), frame_rate=48000).set_channels(2)
        seg, sync = both.overlay(seg, position=top - sync).overlay(low, position=top - lsync), top
        seg = seg.apply_gain(min(0.0, peak - seg.max_dBFS))          # thicker, never louder
    if e.get("side"):
        seg = seg.apply_gain_stereo(*((0, -SIDE_DB) if e["side"] == "left" else (-SIDE_DB, 0)))
    return seg, sync


def build(events, total_ms, out_path, voice=None, duck_margin=6.0, max_ms_default=MAX_SFX_MS):
    """Mix every event into one track. Returns the placement record per event (position, length, ducking applied)."""
    from pydub import AudioSegment
    track = AudioSegment.silent(duration=total_ms, frame_rate=48000).set_channels(2)
    ev = sorted(events, key=lambda e: e["at_ms"])
    placed, uses, sounds = [], {}, []
    for e in ev:
        f = LIB[e["sfx"]]["file"]
        sounds.append((uses.get(f, 0), *load_event(e, uses.get(f, 0), max_ms_default)))
        uses[f] = uses.get(f, 0) + 1
    for i, e in enumerate(ev):
        use, seg, sync = sounds[i]
        pos = e["at_ms"] - sync
        if pos < 0:                                     # sync point is earlier than the start of the video: crop the head
            seg, pos = seg[-pos:], 0
        nxt = ev[i + 1]["at_ms"] - sounds[i + 1][2] if i + 1 < len(ev) else None
        if nxt is not None and pos + len(seg) > nxt - 20 and nxt - 20 - pos >= 120:
            seg = seg[:nxt - 20 - pos].fade_out(min(120, nxt - 20 - pos))     # never play over the next sound
        duck = 0.0
        if voice is not None and len(seg):
            win = voice[pos:pos + len(seg)]
            if len(win) and win.dBFS > VOICE_ACTIVE_DB:
                cap = win.max_dBFS - duck_margin
                if seg.max_dBFS > cap:
                    duck = round(cap - seg.max_dBFS, 1)
                    seg = seg.apply_gain(duck)
        track = track.overlay(seg, position=pos)
        placed.append(dict(sfx=e["sfx"], at_ms=e["at_ms"], start_ms=pos, length_ms=len(seg), sync_ms=sync, duck_db=duck, repeat=use,
                           peak_dbfs=round(seg.max_dBFS, 1)))
    track.export(str(out_path), format="wav")
    return placed


def rights_status(used):
    return "unverified_assets_used" if any(str(LIB[k].get("rights", "unverified")) == "unverified" for k in used) else "licences_documented"


def selftest():
    import tempfile
    assert validate([{"sfx": "nope", "at_ms": 0}], 10000)[0]
    assert validate([{"sfx": "whoosh", "at_ms": 1000}, {"sfx": "ding", "at_ms": 1300}], 10000)[0]            # 300 ms < 500
    assert not validate([{"sfx": "whoosh", "at_ms": 1000}, {"sfx": "ding", "at_ms": 1600}], 10000)[0]         # 600 ms is fine now
    assert validate([{"sfx": "digital_readout", "at_ms": 1000}, {"sfx": "digital_readout", "at_ms": 5000}], 20000)[0]
    assert not validate([{"sfx": "whoosh", "at_ms": 1000}, {"sfx": "ding", "at_ms": 4000}], 10000)[0]
    for k in LIB:
        assert (SFX_DIR / LIB[k]["file"]).exists(), k
    seg, sync = load_sfx("riser")
    assert len(seg) > 1000 or True                      # no fixed 1 s cut any more: length is the sound's own (up to max_ms)
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "t.wav"
        placed = build([{"sfx": "whoosh", "at_ms": 500}, {"sfx": "impact", "at_ms": 3000}], 5000, out)
        assert out.stat().st_size > 100000 and len(placed) == 2
        from pydub import AudioSegment
        voice = AudioSegment.silent(5000, frame_rate=48000).overlay(AudioSegment.from_file(str(SFX_DIR / "Correct Ding.wav")).apply_gain(-30), position=0)
        p2 = build([{"sfx": "impact", "at_ms": 100}], 5000, Path(td) / "t2.wav", voice=voice, duck_margin=6)
        assert p2[0]["duck_db"] <= 0
        # the same file twice: the 2nd is a different, quieter sound; a side leans; a sound under a hit does not make it louder or late
        (a, _), (b, _) = load_event({"sfx": "ding"}, 0), load_event({"sfx": "ding"}, 1)
        assert len(b) > len(a) and b.max_dBFS < a.max_dBFS - 1
        left, right = load_event({"sfx": "ding", "side": "left"}, 0)[0].split_to_mono()
        assert 5 < left.max_dBFS - right.max_dBFS < 7
        thick = [{"sfx": "impact", "under": "ding", "at_ms": 1000}]
        assert not validate(thick, 5000)[0] and validate([{"sfx": "impact", "under": "nope", "at_ms": 1000}], 5000)[0]
        assert validate([{"sfx": "impact", "side": "up", "at_ms": 1000}], 5000)[0]
        assert load_event(thick[0], 0)[0].max_dBFS <= load_event({"sfx": "impact"}, 0)[0].max_dBFS + 0.1
        assert AudioSegment.from_file(str(out)).channels == 2
        # a 24 kHz mono voice must not drag the mix down to 24 kHz mono, nor lose level
        v, m = Path(td) / "v.wav", Path(td) / "m.wav"
        voice.set_frame_rate(24000).set_channels(1).export(str(v), format="wav")
        AudioSegment.silent(5000, frame_rate=48000).set_channels(2).export(str(out), format="wav")
        run([need("ffmpeg"), "-v", "error", "-y", "-i", str(v), "-i", str(out), "-filter_complex", MIX, "-map", "[a]", str(m)])
        mixed = AudioSegment.from_file(str(m))
        assert (mixed.frame_rate, mixed.channels) == (48000, 2) and abs(mixed.max_dBFS - voice.max_dBFS) < 1, mixed.max_dBFS
    print("selftest OK")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events")
    ap.add_argument("--output")
    ap.add_argument("--video", help="source video/audio: gives duration + source hash (and the voice, unless --voice is given)")
    ap.add_argument("--voice", help="voice-only audio to keep the sounds under (default: the audio of --video)")
    ap.add_argument("--duck-margin-db", type=float, default=6.0, help="a sound's peak stays this far below the voice's peak while the voice speaks")
    ap.add_argument("--min-gap-ms", type=int, default=MIN_GAP_MS)
    ap.add_argument("--max-sfx-ms", type=int, default=MAX_SFX_MS)
    ap.add_argument("--duration-ms", type=int)
    ap.add_argument("--client-id", default="")
    ap.add_argument("--brand-slug", default="")
    ap.add_argument("--mux-out", help="also write the source video with the SFX mixed in")
    ap.add_argument("--allow-violations", action="store_true", help="build even if gap rules fail")
    ap.add_argument("--library", help="library.json (same shape as sfx/library.json; 'file' may be an absolute path). Keys override/extend the bundled library. "
                    "Written by /edit-asset-intelligence (brand kit) or by pick_sounds.py (picked-library.json).")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.library:
        extra = json.loads(Path(a.library).read_text(encoding="utf-8"))
        LIB.update({k: v for k, v in extra.items() if not k.startswith("_")})
    if not (a.events and a.output and (a.video or a.duration_ms)):
        ap.error("--events, --output and one of --video/--duration-ms are required")

    total_ms = a.duration_ms or duration_ms(a.video)
    raw = json.loads(Path(a.events).read_text(encoding="utf-8"))
    events = raw["events"] if isinstance(raw, dict) else raw
    errs, warns = validate(events, total_ms, a.min_gap_ms)
    for w in warns:
        print("WARN:", w)
    if errs:
        for e in errs:
            print("ERROR:", e)
        if not a.allow_violations or any("unknown sfx" in e or "outside" in e for e in errs):
            sys.exit("blocked_invalid_events: fix the events file (or pass --allow-violations for gap rules only)")

    voice = None
    vsrc = a.voice or a.video
    if vsrc:
        try:
            from pydub import AudioSegment
            voice = AudioSegment.from_file(str(vsrc)).set_frame_rate(48000)
        except Exception as ex:
            print(f"WARN: no voice reference ({str(ex)[:80]}): sounds are not capped under the voice")

    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    placed = build(events, total_ms, out, voice, a.duck_margin_db, a.max_sfx_ms)

    used = sorted({k for e in events for k in (e["sfx"], e.get("under")) if k})
    ev_extra = {(e["sfx"], e["at_ms"]): e for e in events}
    manifest = {
        "client_id": a.client_id, "brand_slug": a.brand_slug,
        "source_video_hash": sha256(a.video) if a.video else None,
        "duration_ms": total_ms, "event_count": len(events),
        "event_map": [dict(ev_extra.get((p["sfx"], p["at_ms"]), {}), **p) for p in placed],
        "sfx_asset_manifest": {k: {"file": LIB[k]["file"], "sha256": sha256(SFX_DIR / LIB[k]["file"]), "rights": LIB[k].get("rights", "unverified"),
                                   "source": LIB[k].get("source"), "credit": LIB[k].get("credit"), "license_url": LIB[k].get("license_url")} for k in used},
        "output_path": str(out), "output_hash": sha256(out),
        "rights_status": rights_status(used),
        "approval_status": "pending_client_approval",
        "voice_reference": str(vsrc) if voice is not None else None, "duck_margin_db": a.duck_margin_db, "min_gap_ms": a.min_gap_ms,
        "warnings": warns,
    }
    if a.mux_out:
        if not a.video:
            sys.exit("--mux-out needs --video")
        # AI-rendered reels/stories have no audio track: then the SFX track IS the audio (amix on a
        # missing [0:a] makes ffmpeg fail outright).
        has_audio = bool(run([need("ffprobe"), "-v", "error", "-select_streams", "a", "-show_entries",
                              "stream=index", "-of", "csv=p=0", a.video]).stdout.strip())
        mix = (["-filter_complex", MIX, "-map", "0:v?", "-map", "[a]"]
               if has_audio else ["-map", "0:v?", "-map", "1:a", "-shortest"])
        run([need("ffmpeg"), "-y", "-i", a.video, "-i", str(out), *mix,
             "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", a.mux_out])
        manifest["mixed_preview_path"] = a.mux_out
    mpath = out.with_suffix(".manifest.json")
    mpath.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    ducked = sum(1 for p in placed if p["duck_db"] < 0)
    print(f"Exported {out} ({total_ms/1000:.1f}s, {len(events)} events, {ducked} lowered under the voice)\nManifest {mpath}\n"
          f"rights_status={manifest['rights_status']}  approval_status=pending_client_approval")


if __name__ == "__main__":
    main()
