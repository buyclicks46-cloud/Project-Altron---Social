"""The video measuring sheet (docs/quality-agents-plan.md section 4): turns a finished reel or story into things visual-checker can read.
No opinion here, only measurements. Spends nothing: speech is read with the local model unless a words.json is given.

  measure_video.py <client folder> <video> --post <post id> [--words words.json] [--sfx-qa qa.json] [--out <folder>]
  measure_video.py --selftest

Writes, next to the video in _check/ (or --out): {stem}_measure.md (the sheet), {stem}_measure.json, {stem}_first.jpg (0, 1, 2 s),
{stem}_sheet.jpg (8 frames over the clip), {stem}_end.jpg (last 3 s), {stem}_shots.jpg (one frame per shot, with times) and,
through formats_check.py opening, {stem}_opening.jpg.
Run it with the text reader's Python so captions are read: ~/.claude-video-skills-data/ocr-venv/Scripts/python.exe
(plain Python works too; the captions part then says it was not read). Speech: brand-edit's transcribe.py, local engine, run with
the produce venv (~/.claude-video-skills-data/leadgenman-produce-venv). Uses ffmpeg and ffprobe.
"""
import difflib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parents[2] if (HERE.parents[2] / "0 Pillars").exists() else HERE.parents[1]   # D: has phase folders, C: is flat
def _find(*parts):
    for base in (SKILLS / "0 Pillars", SKILLS / "1 Booster Phase 1 - Organic Social", SKILLS):
        p = base.joinpath(*parts)
        if p.exists():
            return p
    return SKILLS.joinpath(*parts)
FORMATS_CHECK = _find("harness-layer", "scripts", "formats_check.py")
TRANSCRIBE = _find("brand-edit", "engine", "transcribe.py")
PRODUCE_PY = str(Path.home() / ".claude-video-skills-data" / "leadgenman-produce-venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python"))
PAUSE, CHOPPY_PAUSE, CHOPPY_COUNT, DEAD_DB, DEAD_S = 0.25, 0.3, 3, -45, 1.0


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def probe(v):
    d = json.loads(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", str(v)]).stdout)
    return float(d["format"]["duration"]), any(s.get("codec_type") == "audio" for s in d.get("streams", []))


NUMS = dict(enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()))


def norm(w):
    w = re.sub(r"[^a-z0-9']", "", w.lower().replace("’", "'"))
    if w.isdigit():
        return NUMS.get(int(w), w) if int(w) <= 20 else w  # the reader writes "1" or "one" at random
    # the reader writes American spelling: centre/center, colour/color, organise/organize count as one word (both sides get this)
    return re.sub(r"(?<=\w{3})is(e|ed|es|ing)$", lambda m: "iz" + m.group(1), re.sub(r"(?<=\w\w)our$", "or", re.sub(r"(?<=\w\w)tre$", "ter", w)))


def script_of(post):
    b = post.get("script_beats") or {}
    text = " ".join(v for v in b.values() if isinstance(v, str)) if b else " ".join(post.get(k) or "" for k in ("hook", "body", "cta"))
    return post.get("voiceover") or post.get("script") or text


def find_post(ws, pid):
    for f in [*sorted((ws / "02-content-plan").glob("*-content-calendar.json")), ws / f"02-content-plan/fastlane/{pid}.json"]:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for p in d.get("posts", [d]):
            if p.get("id") == pid or p.get("post_id") == pid:
                return p
    return None


# ---------- pictures
def sheets(v, out, stem, dur):
    def tile(name, times, cols):
        cmd = ["ffmpeg", "-v", "error", "-y"]
        for t in times:
            cmd += ["-ss", f"{max(0, t):.2f}", "-i", str(v)]
        font = "fontfile='C\\:/Windows/Fonts/arial.ttf':" if sys.platform == "win32" else ""  # Windows ffmpeg has no fontconfig file
        g = "".join(f"[{i}:v]trim=end_frame=1,scale=360:-2,drawtext={font}text='{t:.1f}s':x=8:y=8:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.6[v{i}];" for i, t in enumerate(times))
        rows = [list(range(i, min(i + cols, len(times)))) for i in range(0, len(times), cols)]
        for r, idx in enumerate(rows):
            while len(idx) < cols and len(rows) > 1:  # pad the last row so rows stack
                g += f"color=black:s=360x640:d=1,trim=end_frame=1[p{r}{len(idx)}];"
                idx.append(f"p{r}{len(idx)}")
            g += "".join(f"[v{i}]" if isinstance(i, int) else f"[{i}]" for i in idx) + (f"hstack=inputs={len(idx)}[r{r}];" if len(idx) > 1 else f"null[r{r}];")
        g += "".join(f"[r{r}]" for r in range(len(rows))) + (f"vstack=inputs={len(rows)}" if len(rows) > 1 else "null")
        r = sh(cmd + ["-filter_complex", g, "-frames:v", "1", str(out / f"{stem}_{name}.jpg")])
        return f"{stem}_{name}.jpg" if r.returncode == 0 else f"not made: {r.stderr[-200:]}"
    shots = [0.0] + [float(x) for x in re.findall(r"pts_time:([\d.]+)", sh(["ffmpeg", "-i", str(v), "-vf", "select='gt(scene,0.2)',showinfo", "-f", "null", "-"]).stderr)]
    shots = [t for i, t in enumerate(shots) if i == 0 or t - shots[i - 1] > 0.3][:24]
    return {"first": tile("first", [0, 1, 2], 3), "sheet": tile("sheet", [dur * (i + 0.5) / 8 for i in range(8)], 4),
            "end": tile("end", [max(0, dur - 3 + i) for i in range(3)], 3),
            "shots": tile("shots", [min(t + 0.15, dur - 0.05) for t in shots], 6), "shot_starts": shots}


def opening(v):
    r = sh([sys.executable, str(FORMATS_CHECK), "opening", str(v)])
    return (r.stdout + r.stderr).strip()


# ---------- sound
def words_of(v, ws, given, out):
    if given:
        return json.loads(Path(given).read_text(encoding="utf-8")), f"given: {given}"
    py = PRODUCE_PY if Path(PRODUCE_PY).exists() else sys.executable
    w = out / f"{v.stem}_words.json"
    r = sh([py, str(TRANSCRIBE), str(v), "--out", str(w), "--workspace", str(ws), "--engine", "local", "--lang", "en"], cwd=str(TRANSCRIBE.parent))
    if r.returncode or not w.exists():
        return None, "speech not read: " + (r.stderr or r.stdout)[-300:]
    return json.loads(w.read_text(encoding="utf-8")), "local model (free)"


def compare(script, heard):
    a, b = [norm(x) for x in script.split() if norm(x)], [norm(x["word"]) for x in heard if norm(x["word"])]
    sm, diff = difflib.SequenceMatcher(None, a, b, autojunk=False), []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op != "equal":
            diff.append({"op": op, "script": " ".join(a[i1:i2]), "heard": " ".join(b[j1:j2]),
                         "at": heard[min(j1, len(heard) - 1)]["start"] if heard else None})
    return round(sm.ratio() * 100), diff


def sentence_ends(script, heard):
    """Indexes of heard words that end a sentence of the script (the speech reader often drops the full stops)."""
    a = [w for w in script.split() if norm(w)]
    b = [norm(x["word"]) for x in heard]
    ends = {i for i, x in enumerate(heard) if re.search(r"[.?!]$", x["word"])}
    for blk in difflib.SequenceMatcher(None, [norm(w) for w in a], b, autojunk=False).get_matching_blocks():
        ends |= {blk.b + k for k in range(blk.size) if re.search(r"[.?!]$", a[blk.a + k])}
    return ends


def pauses(heard, ends=None):
    out, sent, choppy = [], [], []
    ends = ends if ends is not None else {i for i, x in enumerate(heard) if re.search(r"[.?!]$", x["word"])}
    for i, (x, y) in enumerate(zip(heard, heard[1:])):
        gap = round(y["start"] - x["end"], 2)
        inside = i not in ends
        if gap >= PAUSE:
            out.append({"after": x["word"], "at": x["end"], "gap": gap, "inside_sentence": inside})
        if inside and gap >= CHOPPY_PAUSE:
            sent.append((x["end"], gap))
        if not inside:
            if len(sent) >= CHOPPY_COUNT:
                choppy.append({"ends_at": x["end"], "pauses": sent})
            sent = []
    if len(sent) >= CHOPPY_COUNT:
        choppy.append({"ends_at": heard[-1]["end"] if heard else 0, "pauses": sent})
    return out, choppy


def dead(v):
    log = sh(["ffmpeg", "-i", str(v), "-vn", "-af", f"silencedetect=n={DEAD_DB}dB:d={DEAD_S}", "-f", "null", "-"]).stderr
    starts, ends = re.findall(r"silence_start: (-?[\d.]+)", log), re.findall(r"silence_end: ([\d.]+) \| silence_duration: ([\d.]+)", log)
    return [{"from": round(max(0, float(s)), 2), "seconds": round(float(e[1]), 2)} for s, e in zip(starts, ends)]


def level(v, spans):
    """Mean loudness (dB) over time spans, measured one span at a time (at most 12)."""
    vals = []
    for a, b in spans[:12]:
        m = re.search(r"mean_volume: (-?[\d.]+) dB", sh(["ffmpeg", "-ss", f"{a:.2f}", "-t", f"{b - a:.2f}", "-i", str(v), "-vn", "-af", "volumedetect", "-f", "null", "-"]).stderr)
        if m:
            vals.append(float(m[1]))
    return round(sum(vals) / len(vals), 1) if vals else None


# ---------- captions
def captions(v, dur, heard, allowed=""):
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError:
        return None, "not read: run this with the text reader's Python (ocr-venv)"
    ocr, rows = RapidOCR(), []
    spoken = {norm(x["word"]) for x in heard}
    run = "".join(norm(x["word"]) for x in heard)  # words the reader glued together ("NOTARTISTIC") are still spoken
    ok = {norm(w) for w in allowed.split()}
    fine = lambda w: norm(w) in spoken or norm(w) in run or any(norm(w) in a for a in ok if len(norm(w)) >= 3)
    with tempfile.TemporaryDirectory() as tmp:
        sh(["ffmpeg", "-v", "error", "-i", str(v), "-vf", "fps=2,scale=540:-2", str(Path(tmp) / "f%04d.png")])
        for i, f in enumerate(sorted(Path(tmp).glob("f*.png"))):
            t = i / 2
            res, _ = ocr(str(f))
            text = " ".join(x[1] for x in res or [] if float(x[2]) >= 0.6)
            if not text.strip():
                continue
            near = {norm(x["word"]) for x in heard if x["start"] - 1.5 <= t <= x["end"] + 1.5}
            odd = [w for w in text.split() if len(norm(w)) >= 3 and norm(w) not in near and not fine(w)]
            if rows and rows[-1]["text"] == text:
                rows[-1]["to"] = t
            else:
                rows.append({"at": t, "to": t, "text": text, "not_spoken": odd})
    return rows, "read at 2 frames a second (RapidOCR)"


def measure(ws, v, pid, words=None, sfx=None, out=None):
    ws, v = Path(ws).resolve(), Path(v).resolve()
    out = Path(out) if out else v.parent / "_check"
    out.mkdir(parents=True, exist_ok=True)
    dur, has_audio = probe(v)
    post = find_post(ws, pid) or {}
    m = {"file": v.relative_to(ws).as_posix() if ws in v.parents else str(v), "post": pid, "seconds": round(dur, 2), "audio_stream": has_audio,
         "max_seconds": post.get("max_seconds"), "pictures": sheets(v, out, v.stem, dur), "opening": opening(v)}
    heard, how = (words_of(v, ws, words, out) if has_audio else (None, "no audio stream"))
    heard = (heard or {}).get("words") if isinstance(heard, dict) else heard
    m["speech"] = {"how": how}
    if heard:
        script = script_of(post)
        ratio, diff = compare(script, heard) if script else (None, [])
        talk = heard[-1]["end"] - heard[0]["start"]
        ps, ch = pauses(heard, sentence_ends(script, heard) if script else None)
        gaps = [(p["at"], p["at"] + p["gap"]) for p in ps if p["gap"] >= 0.4]
        m["speech"].update({"script": script, "heard": " ".join(x["word"] for x in heard), "match_pct": ratio, "differences": diff,
                            "words": len(heard), "wpm": round(len(heard) / talk * 60) if talk > 0 else None, "pauses": ps, "choppy_sentences": ch})
        m["levels"] = {"voice_db": level(v, [(x["start"], x["end"]) for x in heard if x["end"] - x["start"] >= 0.25][::max(1, len(heard) // 12)]),
                       "between_words_db": level(v, gaps), "note": "between_words_db is what plays in the pauses (music or room); voice minus it is the music gap"}
        brand = ws.name + " " + " ".join(f.name.split("-")[0] for f in (ws / "01-brand").glob("*-brand-dna.md"))
        m["captions"], m["captions_how"] = captions(v, dur, heard, " ".join([brand, str((post.get("opening") or {}).get("on_screen") or ""), post.get("hook") or ""]))
    m["dead_silence"] = dead(v) if has_audio else []
    m["sound_effects"] = json.loads(Path(sfx).read_text(encoding="utf-8")) if sfx and Path(sfx).exists() else "not measured (no sound-effect qa.json given)"
    (out / f"{v.stem}_measure.json").write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / f"{v.stem}_measure.md").write_text(sheet_text(m), encoding="utf-8")
    return out / f"{v.stem}_measure.md", m


def sheet_text(m):
    s, L = m.get("speech", {}), m.get("levels") or {}
    gap = None if L.get("voice_db") is None or L.get("between_words_db") is None else round(L["voice_db"] - L["between_words_db"], 1)
    lines = [f"# Measuring sheet: {m['file']} ({m['post']})", "", "Measured by measure_video.py. No opinion, only numbers. The local speech reader can mishear short words that sound alike.", "",
             f"- Length: {m['seconds']} s (post's max_seconds: {m['max_seconds'] or 'none'})", f"- Audio stream: {'yes' if m['audio_stream'] else 'NO'}",
             f"- Speech read by: {s.get('how')}"]
    if "heard" in s:
        lines += [f"- Words heard: {s['words']} · speed {s['wpm']} words a minute · script match {s['match_pct']}%", "", "## Words heard against the script",
                  f"Script: {s['script']}", "", f"Heard: {s['heard']}", ""]
        lines += [f"- {d['op']} at {d['at']} s: script \"{d['script']}\" · heard \"{d['heard']}\"" for d in s["differences"]] or ["- no differences"]
        lines += ["", f"## Pauses (gaps of {PAUSE} s or more between words)"]
        lines += [f"- {p['at']:.2f} s after \"{p['after']}\": {p['gap']} s{' (inside a sentence)' if p['inside_sentence'] else ''}" for p in s["pauses"]] or ["- none"]
        lines += [f"- CHOPPY: the sentence ending at {c['ends_at']:.2f} s has {len(c['pauses'])} pauses of {CHOPPY_PAUSE} s or more inside it" for c in s["choppy_sentences"]]
        lines += ["", "## Levels", f"- Voice: {L.get('voice_db')} dB mean · in the pauses (music or room): {L.get('between_words_db')} dB · gap: {gap} dB", ""]
    lines += [f"## Dead silence (below {DEAD_DB} dB for {DEAD_S} s or more)"] + ([f"- from {d['from']} s for {d['seconds']} s" for d in m["dead_silence"]] or ["- none"])
    lines += ["", "## Captions read on screen", f"({m.get('captions_how', 'not read: no speech')})"]
    lines += [f"- {c['at']:.1f}-{c.get('to', c['at']):.1f} s: \"{c['text']}\"" + (f" · NOT SPOKEN: {', '.join(c['not_spoken'])}" if c["not_spoken"] else "") for c in m.get("captions") or []]
    sfx = m["sound_effects"]
    lines += ["", "## Sound effects", f"- {sfx}" if isinstance(sfx, str) else "- " + json.dumps(sfx, ensure_ascii=False)[:1500]]
    p = m["pictures"]
    lines += ["", "## Pictures", f"- first look (0, 1, 2 s): {p['first']}", f"- whole clip (8 frames): {p['sheet']}", f"- ending (last 3 s): {p['end']}",
              f"- one frame per shot: {p['shots']} (shots start at {', '.join(f'{t:.1f}' for t in p['shot_starts'])} s)", "", "## Opening script", "```", m["opening"], "```", ""]
    return "\n".join(lines)


def selftest():
    heard = [{"word": w, "start": s, "end": s + 0.2} for w, s in zip("This is one. Then a b c d.".split(), [0, 0.3, 0.6, 1.0, 1.6, 2.2, 2.8, 3.4])]
    ps, ch = pauses(heard)
    assert len(ch) == 1 and len(ch[0]["pauses"]) == 4, ch  # "Then a b c d." has 4 gaps of 0.4 s
    bare = [{**x, "word": x["word"].strip(".")} for x in heard]  # the reader drops full stops: the script gives the sentence ends
    assert sentence_ends("This is one. Then a b c d.", bare) == {2, 7} and pauses(bare, {2, 7})[1] == ch
    assert norm("2,") == "two" == norm("Two") and norm("150") == "150"
    assert norm("centre.") == norm("center") and norm("Colour") == norm("color") and norm("organise") == norm("organize") and norm("the") == "the"
    r, d = compare("This is one then a b c d", heard)
    assert r == 100 and not d, (r, d)
    r, d = compare("This is two then a b c d", heard)
    assert r < 100 and d[0]["script"] == "two", d
    with tempfile.TemporaryDirectory() as t:
        v = Path(t) / "v.mp4"
        sh(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=540x960:d=4", "-f", "lavfi", "-i", "sine=f=440:d=1.5", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
            "-filter_complex", "[1][2]concat=n=2:v=0:a=1,atrim=0:4[a]", "-map", "0", "-map", "[a]", "-shortest", str(v)])
        assert probe(v)[1] and dead(v) and dead(v)[0]["from"] >= 1.4, dead(v)
        assert sheets(v, Path(t), "v", 4.0)["first"] == "v_first.jpg"
    print("selftest ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "--selftest":
        selftest() if a else sys.exit(__doc__)
    else:
        opt = lambda k: a[a.index(k) + 1] if k in a else None
        f, m = measure(a[0], a[1], opt("--post"), opt("--words"), opt("--sfx-qa"), opt("--out"))
        print(f"measuring sheet: {f}")
