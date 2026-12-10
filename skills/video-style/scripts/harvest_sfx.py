"""Harvest the sound effects the reference reels use into the shared sound library (step 3c of /video-style, owner decision 2026-11-20).

Usage: python harvest_sfx.py <workspace> [--min-isolation 12] [--per-reel-role 3] [--out <folder>] [--dry]

Reads every _breakdown/NN/shots.json in the workspace (the brand's style breakdown and any reel study under
02-content-plan/_research/), takes each cut or move whose sound sound_map.py named as an effect (cut, hit, accent, ui,
build, shutter; strong or plausible), and cuts a clean clip from the reel with the voice removed (no_vocals.wav):
  onset found on the loudness curve, end where it falls back to the music bed, 3 ms fade in, short fade out, peak at -3 dBFS.
Quality gate: the effect must stand at least --min-isolation dB above the music under it (measured just before the hit);
softer ones are mostly the music itself and are skipped. Near-copies (same sound reused) are dropped, keeping the cleanest,
and at most --per-reel-role clips per reel and role are kept.
Writes the WAVs and harvest.json (source reel, second, role, isolation) into the library's inbox:
  <EditAssetLibrary>/00-inbox/reel-harvest/<slug>-<date>/
then bring them in with /edit-asset-intelligence:  sort_sfx_library.py import --from <that folder> --pack reel-harvest --apply
Needs ffmpeg and numpy only.
"""
import json
import re
import subprocess
import sys
import wave
from datetime import date
from pathlib import Path

import numpy as np

SR = 48000
ROLES = {"cut", "hit", "accent", "ui", "build", "shutter"}
HERE = Path(__file__).resolve().parent


def library_inbox():
    for up in (HERE.parents[1], HERE.parents[2]):
        for cfg in list(up.glob("edit-asset-intelligence/edit_config.json")) + list(up.glob("*/edit-asset-intelligence/edit_config.json")):
            v = json.loads(cfg.read_text(encoding="utf-8"))["intake_root"]
            return (cfg.parent / Path(v).expanduser()).resolve()
    sys.exit("edit-asset-intelligence/edit_config.json not found next to this skill: pass --out")


def read(path, start, dur):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, start):.3f}", "-t", f"{dur:.3f}", "-i", str(path),
                          "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def env_db(x, hop=240, win=480):                    # 5 ms hop, 10 ms window
    n = max(1, (len(x) - win) // hop + 1)
    frames = np.lib.stride_tricks.sliding_window_view(x, win)[::hop][:n] if len(x) >= win else x[None, :]
    return 20 * np.log10(np.sqrt((frames ** 2).mean(axis=1)) + 1e-9)


def clip_at(audio, t, role):
    pre, post = 0.35, (3.2 if role == "build" else 1.8)
    x = read(audio, t - pre, pre + post)
    if len(x) < SR * 0.3:
        return None
    off = min(pre, t)                                # seconds of audio before t in x
    e = env_db(x)
    f = lambda s: int((off + s) * SR / 240)          # seconds relative to t -> envelope frame
    lo, hi = max(0, f(-0.06)), min(len(e), f(0.25 if role != "build" else 2.5))
    if hi <= lo:
        return None
    pk = lo + int(np.argmax(e[lo:hi]))
    bed_seg = e[max(0, f(-0.33)):max(1, f(-0.08))]
    bed = float(np.median(bed_seg)) if len(bed_seg) else -90.0
    iso = float(e[pk] - bed)
    on = pk
    while on > 0 and pk - on < 24 and e[on - 1] > bed + 6:     # back to where it rose out of the bed (max 120 ms)
        on -= 1
    floor, quiet, end = max(bed + 4, e[pk] - 45), 0, pk
    cap = len(e) - 1
    while end < cap:
        end += 1
        quiet = quiet + 1 if e[end] < floor else 0
        if quiet >= 8:                                # 40 ms under the bed line
            end -= 7
            break
    a, b = max(0, on * 240 - int(0.008 * SR)), min(len(x), end * 240 + 480)
    y = x[a:b].astype(np.float64)
    if len(y) < SR * 0.04:                         # clicks and ticks really are this short
        return None
    fi, fo = int(0.003 * SR), min(int(0.03 * SR), len(y) // 5)
    y[:fi] *= np.linspace(0, 1, fi)
    y[-fo:] *= np.linspace(1, 0, fo)
    peak = np.abs(y).max()
    if peak < 1e-4:
        return None
    y *= (10 ** (-3 / 20)) / peak
    return y, iso, (b - a) / SR


def fingerprint(y):
    s = np.abs(np.fft.rfft(y[: int(0.25 * SR)], n=8192))
    bands = np.array([b.mean() for b in np.array_split(s[:4000], 64)])
    v = np.log1p(bands * 1000)
    v = v - v.mean()                                  # centred: otherwise every broadband sound looks the same
    return v / (np.linalg.norm(v) + 1e-9)


def write_wav(path, y):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())


def breakdowns(ws):
    ws = Path(ws)
    roots = [ws / "01-brand/style-references/video/_breakdown"] + sorted(ws.glob("02-content-plan/_research/*/01-brand/style-references/video/_breakdown"))
    for r in roots:
        links = (r.parent / "_source/links.txt")
        lines = [l.strip() for l in links.read_text(encoding="utf-8").splitlines() if l.strip()] if links.exists() else []
        for sf in sorted(r.glob("*/shots.json")):
            n = int(sf.parent.name) if sf.parent.name.isdigit() else 0
            yield sf, (lines[n - 1] if 0 < n <= len(lines) else f"{r}/{sf.parent.name}")


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    ws = Path(a[0])
    opt = lambda k, d: type(d)(a[a.index(k) + 1]) if k in a else d
    min_iso, per = opt("--min-isolation", 12.0), opt("--per-reel-role", 3)
    out = Path(a[a.index("--out") + 1]) if "--out" in a else library_inbox() / "reel-harvest" / f"{ws.name.lower()}-{date.today().isoformat()}"
    found, kept, skipped = 0, [], {"music under it (isolation too low)": 0, "near-copy": 0, "per-reel cap": 0}
    for sf, link in breakdowns(ws):
        d = json.loads(sf.read_text(encoding="utf-8"))
        audio = sf.parent / "no_vocals.wav"
        if not audio.exists():
            continue
        code = (re.search(r"/reel/([\w-]+)", link) or re.search(r"([\w-]+)$", link)).group(1)
        cands = []
        for s in d["shots"]:
            hits = [(s.get("sound"), s["start"], "cut")] + [(m.get("sound"), s["start"] + m["at_ms"] / 1000, "move") for m in s.get("moves", [])]
            for snd, t, kind in hits:
                if not snd or snd.get("role") not in ROLES or snd.get("verdict") not in ("strong", "plausible"):
                    continue
                found += 1
                r = clip_at(audio, t + snd.get("offset_ms", 0) / 1000, snd["role"])
                if not r:                                      # gone within 40 ms: a music beat, not an effect
                    skipped["music under it (isolation too low)"] += 1; continue
                y, iso, length = r
                if iso < min_iso:
                    skipped["music under it (isolation too low)"] += 1; continue
                cands.append({"y": y, "fp": fingerprint(y), "role": snd["role"], "iso": round(iso, 1), "len": round(length, 3),
                              "shot": s["id"], "t": round(t, 3), "kind": kind, "verdict": snd["verdict"], "z": snd.get("z")})
        by_role = {}
        for c in sorted(cands, key=lambda c: -c["iso"]):                       # cleanest first
            if any(float(c["fp"] @ k["fp"]) > 0.985 for k in kept + by_role.get(c["role"], [])):
                skipped["near-copy"] += 1; continue
            if len(by_role.setdefault(c["role"], [])) >= per:
                skipped["per-reel cap"] += 1; continue
            c.update(source=link, reel=code)
            by_role[c["role"]].append(c)
        for lst in by_role.values():
            kept += lst
    print(f"effects named in the breakdowns: {found} · kept: {len(kept)} · skipped: {skipped}")
    roles = {}
    for c in kept:
        roles[c["role"]] = roles.get(c["role"], 0) + 1
    print("kept by role:", roles)
    if "--dry" in a or not kept:
        return
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for c in kept:
        name = f"ref-{c['role']}_{c['reel']}_{c['shot']}{'-m' if c['kind'] == 'move' else ''}.wav"
        write_wav(out / name, c["y"])
        rows.append({k: c[k] for k in ("role", "source", "reel", "shot", "t", "kind", "verdict", "z", "iso", "len")} | {"file": name,
                     "isolation_db": c["iso"], "rights": "owner-approved-reel-harvest"})
    (out / "harvest.json").write_text(json.dumps({"workspace": str(ws), "date": date.today().isoformat(), "min_isolation_db": min_iso,
                                                  "clips": rows}, indent=1), encoding="utf-8")
    print(f"wrote {len(rows)} clips + harvest.json -> {out}")


if __name__ == "__main__":
    main()
