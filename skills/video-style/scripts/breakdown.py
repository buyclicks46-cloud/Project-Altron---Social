"""Break each reference reel into shots, an animation library, keyframes and a contact sheet for /video-style.

Usage: python breakdown.py <workspace> [--threshold 0.3] [--min-shot 0.25] [--transcribe [--transcribe-with local|openai]] [--model medium] [--whisper-python PATH] [--no-clips]

Reads 01-brand/style-references/video/_source/sources.json (written by fetch_reels.py).
Per reel writes _breakdown/{NN}/: shots.json, shot_{ii}.jpg (middle frame of each shot), sheet.jpg (contact sheet with the
animation id, times and a motion score), and words.json when --transcribe is given.
Per shot writes the animation library entry animations/V{NN}-A{ii}/: still.jpg, strip.jpg (8 frames across the shot, shows
how things move), clip.mp4 (540 px, with sound; --no-clips skips it) and notes.md (the measured facts; the session adds the
title and the recipe in step 4).
Writes _breakdown/summary.json: pacing and sound hits measured across all reels.
--min-shot S (default 0.25): cuts closer than S seconds to the previous one are merged. A fast-cut reel (pictures every 2-4
frames) needs about 0.08, else its real rhythm is hidden (fastlane fl-04: 65 shots at 0.25, about 270 picture changes by ffmpeg).

Measured, never judged (the session judges by reading the frames):
- cuts: ffmpeg scene changes on the whole picture AND on its top and bottom halves (a card that changes only half of a split
  frame is a cut too), after cropping away black borders;
- moves: bursts of movement inside a shot (a word popping in, a line drawing, a camera push), 30 frames a second, with where
  they happen (top / bottom / full) and how long they take; settle_ms = how long the shot's entrance keeps moving;
- sound: whether a sharp sound lands within 150 ms of each cut or move (spectral flux against the reel's median), and how long
  it rings (est.), measured on the reel with the VOICE REMOVED (Demucs, cached as no_vocals.wav; without Demucs the high band
  of the mix is used and stats say so). What kind of sound it is comes from sound_map.py.

--vdir DIR (any script): work in DIR instead of 01-brand/style-references/video, for a one-off study of one reel
(fastlane "another reel's style"). DIR must be inside the workspace; the brand's approved style is never touched.
"""
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from collections import Counter
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

MIN_SHOT = 0.25          # a cut closer than this to the previous one is merged (flashes, double-detects)
FPS = 30
THUMB_W, THUMB_H = 180, 320
COLS = 6
GW, GH = 72, 128         # analysis frame (gray)
SR, HOP = 16000, 160     # audio analysis: 10 ms hops
HIT_RATIO = {True: 6.0, False: 4.0}   # flux peak vs the reel's median for a "hit": voice-free track / high band of the mix (tuned on a known mix)
DEMUCS_PY = Path(os.environ.get("VIDEO_STYLE_DEMUCS", Path.home() / ".claude-video-skills-data" / "demucs-venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")))
STRIP_N = 8
SCENE_RE = re.compile(r"pts_time:([0-9.]+)")
CROP_RE = re.compile(r"crop=(\d+:\d+:\d+:\d+)")
WHISPER_CODE = (
    "import json,sys,whisper\n"
    "m=whisper.load_model(sys.argv[3])\n"
    "r=m.transcribe(sys.argv[1],word_timestamps=True)\n"
    "w=[{'word':x['word'].strip(),'start':round(x['start'],2),'end':round(x['end'],2)} for s in r['segments'] for x in s.get('words',[])]\n"
    "json.dump({'language':r.get('language'),'words':w},open(sys.argv[2],'w',encoding='utf-8'),ensure_ascii=False)\n"
)
DEFAULT_WHISPER = Path.home() / ".claude-video-skills-data" / "soundeffects-venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace")


def content_crop(video):
    """The picture area without black borders, as an ffmpeg crop (None = the whole frame is picture)."""
    p = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-vf", "cropdetect=limit=24:round=2:reset=0", "-an", "-f", "null", "-"])
    found = CROP_RE.findall(p.stderr)
    if not found:
        return None
    w, h, x, y = map(int, Counter(found[len(found) // 3:]).most_common(1)[0][0].split(":"))
    pw = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(video)])
    try:
        fw, fh = map(int, pw.stdout.strip().split(",")[:2])
    except ValueError:
        return None
    return None if w * h >= 0.95 * fw * fh else f"crop={w}:{h}:{x}:{y}"


def cut_times(video, threshold, crop):
    """Scene changes on the whole picture and on each half, merged."""
    base = f"{crop}," if crop else ""
    cuts = set()
    for region in ("", "crop=iw:ih/2:0:0,", "crop=iw:ih/2:0:ih/2,"):
        p = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-filter:v",
                 f"{base}{region}select='gt(scene,{threshold})',showinfo", "-an", "-f", "null", "-"])
        cuts |= {round(float(t), 3) for t in SCENE_RE.findall(p.stderr)}
    return sorted(cuts)


def shots_from(cuts, duration, min_shot=MIN_SHOT):
    bounds = [0.0]
    for c in cuts:
        if c - bounds[-1] >= min_shot and duration - c >= min_shot:
            bounds.append(c)
    bounds.append(duration)
    return [(round(a, 3), round(b, 3)) for a, b in zip(bounds, bounds[1:])]


def frames_gray(video, crop):
    """Every frame at 30 fps as a small gray array: shape (n, GH, GW)."""
    vf = f"{crop + ',' if crop else ''}fps={FPS},scale={GW}:{GH},format=gray"
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", vf, "-f", "rawvideo", "-"], capture_output=True)
    n = len(p.stdout) // (GW * GH)
    return np.frombuffer(p.stdout[: n * GW * GH], dtype=np.uint8).reshape(n, GH, GW).astype(np.int16)


def diffs(fr):
    """Per frame: how much changed since the previous frame, 0-100, for the full / top / bottom picture."""
    if len(fr) < 2:
        return np.zeros((len(fr), 3))
    d = np.abs(np.diff(fr, axis=0)) / 255 * 100
    half = GH // 2
    out = np.stack([d.mean(axis=(1, 2)), d[:, :half].mean(axis=(1, 2)), d[:, half:].mean(axis=(1, 2))], axis=1)
    return np.vstack([np.zeros((1, 3)), out])


def runs(active, min_len=3, max_gap=4):
    """(start, end) index pairs of True runs, small gaps bridged."""
    out, i = [], 0
    while i < len(active):
        if not active[i]:
            i += 1
            continue
        j = i
        while True:
            nxt = next((k for k in range(j + 1, min(len(active), j + 2 + max_gap)) if active[k]), None)
            if nxt is None:
                break
            j = nxt
        if j - i + 1 >= min_len:
            out.append((i, j))
        i = j + 1
    return out


def moves_in(fr, s, e):
    """Movement inside one shot, per half of the frame, from the change against 200 ms earlier.
    A half that 'rests' between moves (median change <= 1.5, typical of graphics): a move = change above 0.8.
    A half that is 'always moving' (a speaker, footage, a constant animation): a move = a spike well above its own level.
    Returns (moves, settle_ms, kinds)."""
    a, b = max(int(s * FPS) + 3, 6), min(int(e * FPS) - 1, len(fr))   # skip the cut itself
    if b - a < 4:
        return [], None, {}
    half = GH // 2
    d6 = np.abs(fr[a:b] - fr[a - 6:b - 6]) / 255 * 100
    sig = {"top": d6[:, :half].mean(axis=(1, 2)), "bottom": d6[:, half:].mean(axis=(1, 2))}
    kinds, found = {}, []
    for reg, x in sig.items():
        med = float(np.median(x))
        if med <= 1.5:
            kinds[reg], thr = "rests", 0.8
        else:
            q1, q3 = np.percentile(x, [25, 75])
            kinds[reg], thr = "always moving", med + 2.5 * (q3 - q1) + 1
        for i, j in runs(x > thr):
            found.append([i, j, reg, float(x[i:j + 1].max())])
    found.sort()
    moves = []
    for i, j, reg, pk in found:   # a move seen in both halves at once is one full-frame move
        if moves and i <= moves[-1][1] and moves[-1][2] != reg:
            moves[-1] = [moves[-1][0], max(j, moves[-1][1]), "full", max(pk, moves[-1][3])]
        else:
            moves.append([i, j, reg, pk])
    out = [{"at_ms": int((a + i) / FPS * 1000 - s * 1000), "dur_ms": int((j - i + 1) / FPS * 1000), "region": reg, "peak": round(pk, 1)}
           for i, j, reg, pk in moves]
    graphic = [sig[r] for r, k in kinds.items() if k == "rests"]
    settle = None
    if graphic:
        quiet = np.convolve((np.max(graphic, axis=0) <= 0.3).astype(int), np.ones(5, int), "valid")
        if (quiet == 5).any():
            settle = int((a + int(np.argmax(quiet == 5))) / FPS * 1000 - s * 1000)
    return out, settle, kinds


def no_vocals(video, bdir):
    """The reel's sound with the voice removed (Demucs, two stems), cached as _breakdown/NN/no_vocals.wav. None without Demucs.
    Why: in a talking reel the voice's syllable starts look like sound effects (tested 2026-11-19 on a mix with 17 known effects:
    on the full mix 21 of 33 silent picture changes were flagged as effects; on the voice-free track 4)."""
    out = bdir / "no_vocals.wav"
    if out.exists():
        return out
    if not DEMUCS_PY.exists():
        return None
    tmp = bdir / "_sep"
    wav = bdir / "_mix.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vn", "-ac", "2", "-ar", "44100", str(wav)], check=False)
    p = run([str(DEMUCS_PY), "-m", "demucs", "--two-stems=vocals", "-n", "htdemucs", "-o", str(tmp), str(wav)])
    stem = tmp / "htdemucs" / "_mix" / "no_vocals.wav"
    if p.returncode == 0 and stem.exists():
        stem.replace(out)
    for f in (wav,):
        f.unlink(missing_ok=True)
    shutil.rmtree(tmp, ignore_errors=True)
    return out if out.exists() else None


def audio_envelopes(path, separated):
    """(flux, rms_db) per 10 ms, or (None, None) when the reel has no sound. On the voice-free track: flux over the whole band.
    Without separation: flux of the log high band (3.5 kHz up), which the voice disturbs least (same test: 4 of 33 false)."""
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], capture_output=True)
    x = np.frombuffer(p.stdout[: len(p.stdout) // 2 * 2], dtype=np.int16).astype(np.float32) / 32768
    if len(x) < SR // 2:
        return None, None
    n = 1 + (len(x) - 512) // HOP
    idx = np.arange(512)[None, :] + HOP * np.arange(n)[:, None]
    frames = x[idx] * np.hanning(512)
    mag = np.abs(np.fft.rfft(frames, axis=1))
    if not separated:
        mag = np.log1p(mag[:, np.fft.rfftfreq(512, 1 / SR) >= 3500] * 50)
    flux = np.maximum(np.diff(mag, axis=0), 0).sum(axis=1)
    flux = np.concatenate([[0.0], flux])
    rms = 20 * np.log10(np.sqrt((frames ** 2).mean(axis=1)) + 1e-6)
    return flux, rms


def sound_at(t, flux, rms, ratio_needed=HIT_RATIO[False]):
    """Does a sharp sound land within 150 ms of time t? Returns {hit, ratio, offset_ms, ring_ms(est)}."""
    if flux is None:
        return None
    med = float(np.median(flux)) or 1e-6
    i0, i1 = max(0, int((t - 0.15) * 100)), min(len(flux), int((t + 0.15) * 100) + 1)
    if i1 <= i0:
        return None
    k = i0 + int(np.argmax(flux[i0:i1]))
    ratio = round(float(flux[k]) / med, 1)
    out = {"hit": ratio >= ratio_needed, "ratio": ratio, "offset_ms": int(k * 10 - t * 1000)}
    if out["hit"]:
        pre = float(np.median(rms[max(0, k - 30):max(1, k - 2)])) if k > 3 else float(rms[k])
        j = k
        while j < min(len(rms) - 1, k + 300) and rms[j] > pre + 2:
            j += 1
        out["ring_ms"] = int((j - k) * 10)
    return out


def grab(video, t, out, width=THUMB_W * 2):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                    "-vf", f"scale={width}:-2", "-q:v", "3", str(out)], check=False)


def strip(video, s, e, out):
    """STRIP_N frames spread across the shot, side by side, each labelled with its time."""
    ts = [s + (e - s) * (k + 0.5) / STRIP_N for k in range(STRIP_N)]
    tiles = []
    for t in ts:
        p = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                            "-vf", "scale=160:-2", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
        try:
            tiles.append(Image.open(BytesIO(p.stdout)).convert("RGB"))
        except Exception:
            tiles.append(Image.new("RGB", (160, 284), (30, 30, 30)))
    h = max(t.height for t in tiles)
    im = Image.new("RGB", (160 * len(tiles), h + 18), (20, 20, 24))
    d, f = ImageDraw.Draw(im), font(12)
    for k, (t, tile) in enumerate(zip(ts, tiles)):
        im.paste(tile, (160 * k, 18))
        d.text((160 * k + 4, 2), f"+{(t - s):.2f}s", fill=(230, 230, 120), font=f)
    im.save(out, quality=85)


def clip(video, s, e, out):
    a = max(0.0, s - 0.2)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.3f}", "-i", str(video), "-t", f"{(e + 0.2) - a:.3f}",
                    "-vf", "scale=540:-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-c:a", "aac", "-b:a", "96k",
                    str(out)], check=False)


def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:          # Pillow < 10.1
        return ImageFont.load_default()


def contact_sheet(rows, out):
    rows_n = (len(rows) + COLS - 1) // COLS
    label_h = 50
    sheet = Image.new("RGB", (COLS * THUMB_W, rows_n * (THUMB_H + label_h)), (24, 24, 28))
    draw, f = ImageDraw.Draw(sheet), font(13)
    for k, s in enumerate(rows):
        x, y = (k % COLS) * THUMB_W, (k // COLS) * (THUMB_H + label_h)
        if Path(s["_abs"]).exists():
            im = Image.open(s["_abs"]).convert("RGB")
            im.thumbnail((THUMB_W, THUMB_H))
            sheet.paste(im, (x + (THUMB_W - im.width) // 2, y + (THUMB_H - im.height) // 2))
        m = "-" if s["motion"] is None else s["motion"]
        snd = "snd" if (s.get("sound") or {}).get("hit") else ""
        draw.text((x + 4, y + THUMB_H + 2), f"{s['id']}  {s['start']:.1f}-{s['end']:.1f}s", fill=(235, 235, 235), font=f)
        draw.text((x + 4, y + THUMB_H + 17), f"{s['dur']:.1f}s  motion {m}  {snd}", fill=(160, 170, 185), font=f)
        draw.text((x + 4, y + THUMB_H + 32), f"{len(s['moves'])} moves {s.get('cut_in') or ''}", fill=(160, 170, 185), font=f)
    sheet.save(out, quality=85)


def notes_md(row, reel, words_text):
    lines = [f"# {row['id']}  (title: added in step 4)", "",
             f"- Source: reel {reel['n']:02d} {reel['source']} - {row['start']:.2f}-{row['end']:.2f} s "
             f"(frames {int(row['start'] * FPS)}-{int(row['end'] * FPS)} at {FPS} fps, {int(row['dur'] * 1000)} ms)",
             f"- Words: \"{words_text}\"" if words_text else "- Words: (none spoken)",
             f"- Cut in: {row.get('cut_in') or 'whole frame'} · motion score {row['motion']} · halves: "
             + ", ".join(f"{k} {v}" for k, v in (row.get("halves") or {}).items())
             + (f" · graphics settle after {row['settle_ms']} ms" if row.get("settle_ms") is not None else "")]
    for m in row["moves"]:
        snd = m.get("sound") or {}
        lines.append(f"- Move at +{m['at_ms']} ms, {m['dur_ms']} ms long, {m['region']} of the frame, peak {m['peak']}"
                     + (f"; sound hit ({snd['ratio']}x, rings ~{snd.get('ring_ms')} ms est.)" if snd.get("hit") else ""))
    snd = row.get("sound") or {}
    if snd.get("hit"):
        lines.append(f"- Sound on the cut: {snd['ratio']}x the reel's median, {snd['offset_ms']:+d} ms from the cut, rings ~{snd.get('ring_ms')} ms (est.)")
    lines += ["", "## Recipe (session, step 4)", "", "Category: ", "What happens, measured: ", ""]
    return "\n".join(lines)


def transcribe(video, out, py, model):
    p = run([str(py), "-c", WHISPER_CODE, str(video), str(out), model])
    if p.returncode != 0:
        print(f"    transcript failed: {(p.stderr.strip().splitlines() or ['?'])[-1][:200]}")
        return None
    return json.loads(Path(out).read_text(encoding="utf-8"))


def transcribe_openai(video, out, key):
    """OpenAI's hosted Whisper (whisper-1, word timestamps), same words.json shape as the local model. About USD 0.006 a minute;
    much faster than the local medium model on this PC (added 2026-11-20, owner). The key is passed to curl, never printed."""
    with tempfile.TemporaryDirectory() as t:
        mp3 = Path(t) / "a.mp3"
        run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", str(mp3)])
        p = subprocess.run(["curl", "-s", "-m", "300", "https://api.openai.com/v1/audio/transcriptions", "-H", "Authorization: Bearer " + key,
                            "-F", f"file=@{mp3.as_posix()}", "--form-string", "model=whisper-1", "--form-string", "response_format=verbose_json",
                            "--form-string", "timestamp_granularities[]=word"], capture_output=True)
    try:
        r = json.loads(p.stdout.decode("utf-8", "replace"))
        w = [{"word": x["word"].strip(), "start": round(x["start"], 2), "end": round(x["end"], 2)} for x in r["words"]]
    except (ValueError, KeyError, TypeError):
        print(f"    transcript failed (OpenAI): {p.stdout[:200].decode('utf-8', 'replace')}")
        return None
    data = {"language": r.get("language"), "words": w, "engine": "openai whisper-1"}
    Path(out).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    ws = Path(a[0])
    threshold = float(a[a.index("--threshold") + 1]) if "--threshold" in a else 0.3
    min_shot = float(a[a.index("--min-shot") + 1]) if "--min-shot" in a else MIN_SHOT
    model = a[a.index("--model") + 1] if "--model" in a else "medium"
    wpy = Path(a[a.index("--whisper-python") + 1]) if "--whisper-python" in a else Path(os.environ.get("VIDEO_STYLE_WHISPER", DEFAULT_WHISPER))
    do_words, do_clips = "--transcribe" in a, "--no-clips" not in a
    engine = a[a.index("--transcribe-with") + 1] if "--transcribe-with" in a else "local"
    okey = None
    if do_words and engine == "openai":
        sys.path.insert(0, str(next(p for p in (Path(__file__).resolve().parents[2] / "brand-connect" / "scripts",
                                                 Path(__file__).resolve().parents[3] / "0 Pillars" / "brand-connect" / "scripts") if p.exists())))
        from eligoo_secrets import find_secret
        okey = find_secret("OPENAI_API_KEY", ws)
        if not okey:
            sys.exit("--transcribe-with openai needs OPENAI_API_KEY in the client's _system/.env (/brand-connect)")
        model = "openai whisper-1"
    elif do_words and not wpy.exists():
        sys.exit(f"--transcribe needs a python with whisper installed; not found: {wpy}")

    vdir = Path(sys.argv[sys.argv.index("--vdir") + 1]) if "--vdir" in sys.argv else ws / "01-brand" / "style-references" / "video"  # --vdir: a one-off style study (fastlane), outside the brand style
    src = json.loads((vdir / "_source" / "sources.json").read_text(encoding="utf-8"))
    reels = [r for r in src["reels"] if r["status"] == "ok"]
    if not reels:
        sys.exit("no fetched reels in sources.json: run fetch_reels.py first")
    lib = vdir / "animations"

    summary = []
    for r in reels:
        video = ws / r["file"]
        bdir = vdir / "_breakdown" / f"{r['n']:02d}"
        bdir.mkdir(parents=True, exist_ok=True)
        duration = r.get("duration") or 0
        words = None
        if do_words and (bdir / "words.json").exists():  # resume: a stopped run keeps its finished transcripts
            words = json.loads((bdir / "words.json").read_text(encoding="utf-8"))
        elif do_words:
            print(f"  {r['n']:02d}: transcribing ({model}) ...")
            words = transcribe_openai(video, bdir / "words.json", okey) if okey else transcribe(video, bdir / "words.json", wpy, model)
        crop = content_crop(video)
        cuts = cut_times(video, threshold, crop)
        fr = frames_gray(video, crop)
        dd = diffs(fr)
        nv = no_vocals(video, bdir)
        flux, rms = audio_envelopes(nv or video, bool(nv))
        need = HIT_RATIO[bool(nv)]
        shots = []
        for i, (s, e) in enumerate(shots_from(cuts, duration, min_shot), 1):
            aid = f"V{r['n']:02d}-A{i:02d}"
            frame = bdir / f"shot_{i:02d}.jpg"
            grab(video, (s + e) / 2, frame)
            mv, settle, kinds = moves_in(fr, s, e)
            for m in mv:
                m["sound"] = sound_at(s + m["at_ms"] / 1000, flux, rms, need)
            ci = int(s * FPS)
            cut_in = None
            if i > 1 and ci < len(dd):
                w = dd[ci:ci + 2].max(axis=0)
                cut_in = "top half" if w[1] > 3 * w[2] else "bottom half" if w[2] > 3 * w[1] else None
            row = {"i": i, "id": aid, "start": s, "end": e, "dur": round(e - s, 2),
                   "motion": round(float(np.abs(dd[int(s * FPS) + 3:int(e * FPS)]).sum(axis=0)[0] / max(1, (e - s) * FPS)), 1) if e - s >= 0.4 else None,
                   "settle_ms": settle, "moves": mv, "halves": kinds, "cut_in": cut_in,
                   "sound": sound_at(s, flux, rms, need) if i > 1 else None,
                   "frame": frame.relative_to(ws).as_posix(), "_abs": str(frame)}
            text = " ".join(w["word"] for w in words["words"] if s <= (w["start"] + w["end"]) / 2 < e) if words else ""
            if words:
                row["text"] = text
            adir = lib / aid
            adir.mkdir(parents=True, exist_ok=True)
            if frame.exists():
                Image.open(frame).save(adir / "still.jpg")
            strip(video, s, e, adir / "strip.jpg")
            if do_clips and not (adir / "clip.mp4").exists():
                clip(video, s, e, adir / "clip.mp4")
            notes = adir / "notes.md"
            if not notes.exists() or "## Recipe (session, step 4)\n\nCategory: \n" in notes.read_text(encoding="utf-8"):
                notes.write_text(notes_md(row, r, text), encoding="utf-8")   # never overwrite a recipe the session already wrote
            row["library"] = adir.relative_to(ws).as_posix()
            shots.append(row)
        contact_sheet(shots, bdir / "sheet.jpg")
        for s in shots:
            s.pop("_abs")
        durs = [s["dur"] for s in shots]
        events = [s["sound"] for s in shots if s["sound"]] + [m["sound"] for s in shots for m in s["moves"] if m["sound"]]
        stats = {"n": r["n"], "source": r["source"], "duration": duration, "shots": len(shots), "crop": crop,
                 "sound_from": "voice removed (Demucs)" if nv else "high band of the mix (no Demucs)",
                 "median_shot_s": round(statistics.median(durs), 2),
                 "cuts_per_10s": round((len(shots) - 1) / duration * 10, 2) if duration else None,
                 "first_cut_s": shots[1]["start"] if len(shots) > 1 else None,
                 "moves": sum(len(s["moves"]) for s in shots),
                 "half_frame_cuts": sum(1 for s in shots if s["cut_in"]),
                 "sound_hits_per_10s": round(sum(1 for x in events if x["hit"]) / duration * 10, 2) if duration and flux is not None else None,
                 "cuts_with_sound": round(sum(1 for s in shots if (s["sound"] or {}).get("hit")) / max(1, len(shots) - 1), 2) if flux is not None else None,
                 "language": words.get("language") if words else None}
        (bdir / "shots.json").write_text(json.dumps({**stats, "threshold": threshold, "min_shot": min_shot, "shots": shots}, indent=1, ensure_ascii=False), encoding="utf-8")
        summary.append(stats)
        print(f"  {r['n']:02d}: {len(shots)} shots ({stats['half_frame_cuts']} half-frame), {stats['moves']} moves, "
              f"{stats['sound_hits_per_10s']} sound hits/10s, crop {crop or 'none'} -> {bdir / 'sheet.jpg'}")

    med = lambda k: round(statistics.median([s[k] for s in summary if s[k] is not None]), 2) if any(s[k] is not None for s in summary) else None
    overall = {"reels": len(summary), "median_shot_s": med("median_shot_s"), "cuts_per_10s": med("cuts_per_10s"),
               "first_cut_s": med("first_cut_s"), "median_duration_s": med("duration"), "sound_hits_per_10s": med("sound_hits_per_10s"),
               "cuts_with_sound": med("cuts_with_sound"), "animations": sum(s["shots"] for s in summary), "threshold": threshold, "min_shot": min_shot}
    (vdir / "_breakdown" / "summary.json").write_text(json.dumps({"overall": overall, "reels": summary}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"overall: {overall}")


if __name__ == "__main__":
    main()
