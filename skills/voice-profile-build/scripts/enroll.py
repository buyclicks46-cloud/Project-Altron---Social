#!/usr/bin/env python3
"""voice-profile-build: turn a human voice recording into a saved voice profile.

  python -I enroll.py build   --client DIR --audio FILE --slug SLUG --owner NAME --relationship TEXT
                              --uses TEXT --confirmed-by NAME [--language ta-IN] [--start S] [--sample-lines FILE] [--env FILE]
  python -I enroll.py approve --client DIR --slug SLUG --by NAME
  python -I enroll.py combine --client DIR --voice NAME --takes T1 T2 T3  (rank takes by flow, join the best ~6 s of the top two)
  python -I enroll.py blind  --client DIR --slugs A,B,C        (shuffled 1..n.mp3 for a blind pick; key in key.json)
  python -I enroll.py keep    --client DIR --slug SLUG [--drawer "05 Brand"]   (approved voice: lasting Sarvam copy + Drive copy)

Exit codes: 0 ok | 1 vendor/ffmpeg error | 2 consent details missing | 3 profile problem | 4 audio unusable.
The consent flags are the gate: the skill asks the user once, then passes the answers. Nothing is cloned without them.
"""
import argparse, datetime, json, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import voice_lib as V

SAMPLE = ["வணக்கம்! இது உங்க brand-ஓட voice sample.",
          "Prime location-ல, ready to occupy, good condition.",
          "இப்பவே call பண்ணுங்க, chance miss பண்ணாதீங்க."]


def die(code, msg):
    print("ERROR:", msg)
    sys.exit(code)


def cut_reference(audio, start, length, dst):
    tmp = Path(tempfile.mkdtemp()) / "raw.wav"
    V.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start}", "-t", f"{length}", "-i", str(audio),
           "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", str(tmp)])
    log = V.run(["ffmpeg", "-hide_banner", "-i", str(tmp), "-af", "volumedetect", "-f", "null", "-"])
    m = V.re.search(r"max_volume: (-?[\d.]+) dB", log)
    gain = (-3.0 - float(m.group(1))) if m else 0.0  # peak to -3 dB, as the benchmark recipe says
    V.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af", f"volume={gain}dB", "-c:a", "pcm_s16le", str(dst)])


def calibrate(key, vid, ref_text, lang, orig_speech):
    """Find the pace where the clone's speaking speed matches the original (ratio 1.00). Pace is not linear, so verify."""
    # Sentence by sentence: ad lines are short, and short phrases run slower than one long passage (the first
    # version calibrated on the whole text and landed at 1.09, a track 2 s too long against the approved 1.2).
    sents = [s for s in V.re.split(r"(?<=[.?!])\s+", ref_text) if s.strip()] or [ref_text]
    tried, p = [], 1.2
    for _ in range(3):
        total = 0.0
        for s in sents:
            with tempfile.TemporaryDirectory() as t:
                f = Path(t) / "c.wav"
                f.write_bytes(V.clone(key, vid, s, lang, p))
                total += V.speech_seconds(f)
        r = total / orig_speech
        tried.append((p, r))
        # +-15%: the same speaker measured 14% fast on the first 13 s and 12% slow on later phrases at pace 1.2, and the
        # speech-time figure moves with the silence threshold, so a tighter target would only chase noise. 1.2 is the
        # validated default; only a clearly different speaker pace moves it.
        if abs(r - 1) <= 0.15:
            break
        if len(tried) >= 2 and tried[-1][1] != tried[-2][1]:
            (p1, r1), (p2, r2) = tried[-2], tried[-1]
            p = p2 + (1 - r2) * (p2 - p1) / (r2 - r1)
        else:
            p = p * r
        p = round(min(1.8, max(0.8, p)), 2)
    return min(tried, key=lambda x: abs(x[1] - 1)), tried


def build(a):
    need = {"owner": a.owner, "relationship": a.relationship, "uses": a.uses, "confirmed-by": a.confirmed_by}
    missing = [k for k, v in need.items() if not (v or "").strip()]
    if missing:
        die(2, f"consent details missing: {', '.join(missing)}. Ask the user once: whose voice is it, how are they connected "
               "to the client, did they agree, and for what uses. Then re-run with those answers.")
    pdir = Path(a.client) / "_system" / "voice" / a.slug
    if (pdir / "voice-profile.json").is_file() and not a.force:
        die(3, f"profile {a.slug} already exists. Use another --slug, or --force to rebuild it.")
    audio = Path(a.audio)
    if not audio.is_file():
        die(4, f"audio file not found: {audio}")

    dur, sil = V.duration(audio), None
    sil = V.silences(audio)
    speech = dur - sum(e - s for s, e in sil)
    if speech < 8:
        die(4, f"only {speech:.1f} s of speech found; need at least 8 s (12-15 s is best). Ask for a longer recording.")
    start = a.start if a.start is not None else V.best_window(sil, dur)
    length = min(13.0, dur - start)
    warns = []
    if speech < 12:
        warns.append(f"only {speech:.1f} s of speech: the clone may be weaker")
    warns.append("one-speaker and no-music-under-speech are not machine-checked: listen to reference.wav")

    pdir.mkdir(parents=True, exist_ok=True)
    ref = pdir / "reference.wav"
    cut_reference(audio, start, length, ref)
    key = V.find_key(a.client, a.env)
    ref_text = V.stt(key, ref)
    (pdir / "reference.txt").write_text(ref_text, encoding="utf-8")
    now = datetime.date.today().isoformat()
    (pdir / "consent.json").write_text(json.dumps({
        "owner": a.owner, "relationship": a.relationship, "permitted_uses": a.uses,
        "confirmed_by": a.confirmed_by, "confirmed_on": now, "scope": "this voice only"}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    if not (pdir / "pronunciation.json").is_file():
        (pdir / "pronunciation.json").write_text("{}", encoding="utf-8")

    lines = [l.strip() for l in Path(a.sample_lines).read_text(encoding="utf-8").splitlines() if l.strip()] \
        if a.sample_lines else SAMPLE
    pron = V.load_pron(pdir)
    with V.temp_voice(key, f"voiceprofile-{a.slug}", ref, a.language) as vid:
        (pace, ratio), tried = calibrate(key, vid, ref_text, a.language, V.speech_seconds(ref))
        tmp, wavs = Path(tempfile.mkdtemp()), []
        for i, line in enumerate(lines, 1):
            raw, out = tmp / f"r{i}.wav", tmp / f"p{i}.wav"
            raw.write_bytes(V.clone(key, vid, V.apply_pron(line, pron), a.language, pace))
            V.polish(raw, out)
            wavs.append(out)
        V.join(wavs, tmp / "s.wav")
        V.to_mp3(tmp / "s.wav", pdir / "sample.mp3")
    if abs(ratio - 1) > 0.15:
        warns.append(f"clone speed is {ratio:.2f}x the original at the best pace ({pace}); check timing by ear")
    prof = {"voice_slug": a.slug, "owner": a.owner, "language": a.language, "vendor": "sarvam",
            "pace": pace, "pace_ratio_measured": round(ratio, 3), "pace_tries": [[p, round(r, 3)] for p, r in tried],
            "reference": "reference.wav", "reference_text": "reference.txt", "reference_window_s": [round(start, 2), round(start + length, 2)],
            "sample": "sample.mp3", "status": "pending_approval", "created": now, "warnings": warns}
    (pdir / "voice-profile.json").write_text(json.dumps(prof, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"profile": str(pdir), "pace": pace, "speed_ratio": round(ratio, 3), "sample": str(pdir / "sample.mp3"),
                      "status": "pending_approval", "vendor_voices_left": 0, "warnings": warns}, ensure_ascii=False, indent=1))


def approve(a):
    f = Path(a.client) / "_system" / "voice" / a.slug / "voice-profile.json"
    if not f.is_file():
        die(3, f"no profile at {f}")
    p = json.loads(f.read_text(encoding="utf-8"))
    p.update(status="approved", approved_by=a.by, approved_on=datetime.date.today().isoformat())
    f.write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"approved: {a.slug} by {a.by}")


def combine(a):
    """Clone C recipe (Eligoo, 2026-12-05): rank the takes by flow (least silence), then join the cleanest ~6 s of the
    top two (each cut at a pause) with a 0.25 s gap. Builds: best take -> -a, second -> -b, the combination -> -c."""
    takes = [Path(t) for t in a.takes]
    for t in takes:
        if not t.is_file():
            die(4, f"take not found: {t}")
    info = []
    for t in takes:
        dur, sil = V.duration(t), V.silences(t)
        info.append({"take": t, "dur": dur, "sil": sil, "flow": round(1 - sum(e - s for s, e in sil) / dur, 3)})
    info.sort(key=lambda x: -x["flow"])
    out = Path(a.client) / "_system" / "voice" / "_takes"; out.mkdir(parents=True, exist_ok=True)
    tmp, pieces = Path(tempfile.mkdtemp()), []
    for i, x in enumerate(info[:2]):
        st = V.best_window(x["sil"], x["dur"], 6.0)
        ends = [s for s, _e in x["sil"] if st + 5.0 <= s <= st + 7.0]   # end the piece where a pause starts
        en = min(ends, key=lambda s: abs(s - (st + 6.0))) if ends else min(x["dur"], st + 6.0)
        p = tmp / f"p{i}.wav"
        V.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{st}", "-t", f"{en - st}", "-i", str(x["take"]),
               "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", str(p)])
        pieces.append(p); x["piece_s"] = [round(st, 2), round(en, 2)]
    combo = out / f"{a.voice}-combined.wav"
    V.join(pieces, combo, gap=0.25)
    d = V.duration(combo)
    assert 8.0 <= d <= 15.0, f"combined clip is {d:.1f} s; expected 8-15 s"
    builds = [{"slug": f"{a.voice}-a", "audio": str(info[0]["take"])}, {"slug": f"{a.voice}-c", "audio": str(combo)}]
    if len(info) > 1:
        builds.insert(1, {"slug": f"{a.voice}-b", "audio": str(info[1]["take"])})
    print(json.dumps({"ranking": [{"take": str(x["take"]), "flow": x["flow"], "piece_s": x.get("piece_s")} for x in info],
                      "combined": str(combo), "combined_s": round(d, 2), "build": builds}, ensure_ascii=False, indent=1))


def blind(a):
    """Copy each take's sample.mp3 to blind-test-{date}/1..n.mp3 in a shuffled order; the key goes to key.json."""
    import random, shutil
    vdir = Path(a.client) / "_system" / "voice"
    slugs = [s.strip() for s in a.slugs.split(",") if s.strip()]
    for s in slugs:
        if not (vdir / s / "sample.mp3").is_file():
            die(3, f"no sample.mp3 for {s}: build it first")
    order = slugs[:]; random.shuffle(order)
    out = vdir / f"blind-test-{datetime.date.today().isoformat()}"; out.mkdir(exist_ok=True)
    for i, s in enumerate(order, 1):
        shutil.copyfile(vdir / s / "sample.mp3", out / f"{i}.mp3")
    (out / "key.json").write_text(json.dumps({str(i): s for i, s in enumerate(order, 1)}, indent=1), encoding="utf-8")
    print(json.dumps({"folder": str(out), "clips": len(order), "key": "key.json (do not show the owner before they pick)"}, indent=1))


def drive_sync_script():
    here = Path(__file__).resolve()
    for c in (here.parents[2] / "drive-sync", here.parents[3] / "0 Pillars" / "drive-sync"):   # C: flat tree, D: phase tree
        if (c / "scripts" / "drive_sync.py").is_file():
            return c / "scripts" / "drive_sync.py"


def keep(a):
    """The approved voice, kept on purpose (owner 2026-12-06): a lasting voice in the Sarvam account plus a Drive copy of
    the profile folder. Both are copies; the local folder stays the master and /voiceover-render keeps using it."""
    pdir = Path(a.client) / "_system" / "voice" / a.slug
    f = pdir / "voice-profile.json"
    if not f.is_file():
        die(3, f"no profile at {f}")
    p = json.loads(f.read_text(encoding="utf-8"))
    if p.get("status") != "approved":
        die(3, f"{a.slug} is not approved yet: keep only the voice the owner picked")
    key = V.find_key(a.client, a.env)
    saved = p.get("sarvam_saved_voice") or {}
    code, body = V._curl(key, "GET", "/voices")
    live = {v.get("id") for v in (json.loads(body).get("data") or {}).get("voices", [])} if code == 200 else set()
    if saved.get("voice_id") in live:
        print("Sarvam: already saved as", saved["voice_id"])
    else:
        vid = V.create_voice(key, a.slug, pdir / p["reference"], p.get("language", "ta-IN"))
        p["sarvam_saved_voice"] = {"voice_id": vid, "name": a.slug, "created": datetime.date.today().isoformat()}
        f.write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
        print("Sarvam: saved as", vid)
    ds = drive_sync_script()
    if not ds:
        print("Drive copy skipped: drive-sync not found"); return
    ws = str(Path(a.client))
    st = V.subprocess.run([sys.executable, "-I", str(ds), "status", ws], capture_output=True, text=True, encoding="utf-8")
    if st.returncode != 0 or "Drive folder: yes" not in st.stdout:
        print("Drive copy skipped (not blocking):", (st.stdout + st.stderr).strip().splitlines()[-1:] or "not connected"); return
    for name in ("reference.wav", "reference.txt", "voice-profile.json", "pronunciation.json", "consent.json", "sample.mp3"):
        if (pdir / name).is_file():
            r = V.subprocess.run([sys.executable, "-I", str(ds), "file", ws, "--drawer", a.drawer, "--path", str(pdir / name),
                                  "--name", f"voice {a.slug} - {name}"], capture_output=True, text=True, encoding="utf-8")
            print("Drive:", (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else r.returncode)


if __name__ == "__main__":
    V.utf8_io()
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("build")
    b.add_argument("--client", required=True); b.add_argument("--audio", required=True); b.add_argument("--slug", required=True)
    for k in ("owner", "relationship", "uses", "confirmed-by"):
        b.add_argument("--" + k, default="")
    b.add_argument("--language", default="ta-IN"); b.add_argument("--start", type=float)
    b.add_argument("--sample-lines"); b.add_argument("--env"); b.add_argument("--force", action="store_true")
    c = sp.add_parser("approve")
    c.add_argument("--client", required=True); c.add_argument("--slug", required=True); c.add_argument("--by", required=True)
    cb = sp.add_parser("combine")
    cb.add_argument("--client", required=True); cb.add_argument("--voice", required=True); cb.add_argument("--takes", nargs="+", required=True)
    bl = sp.add_parser("blind")
    bl.add_argument("--client", required=True); bl.add_argument("--slugs", required=True, help="comma list, e.g. jaga-a,jaga-b,jaga-c")
    k = sp.add_parser("keep")
    k.add_argument("--client", required=True); k.add_argument("--slug", required=True)
    k.add_argument("--drawer", default="05 Brand"); k.add_argument("--env")
    a = ap.parse_args()
    try:
        {"build": build, "approve": approve, "combine": combine, "blind": blind, "keep": keep}[a.cmd](a)
    except V.VoiceError as e:
        die(1, e)
