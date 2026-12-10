#!/usr/bin/env python3
"""Shared helpers for voice-profile-build and voiceover-render: Sarvam and ElevenLabs voices + ffmpeg.

Run with `python -I` (isolated). `python -I voice_lib.py selftest` runs the offline checks.
Vendors are called through curl (proven on Windows 2026-11; urllib hit SSL EOF on big uploads).
ElevenLabs (added 2026-11-19): el_* functions; key ELEVENLABS_API_KEY through the same brand-connect finder.
"""
import base64, contextlib, difflib, io, json, os, re, shutil, subprocess, sys, tempfile, time, wave
from pathlib import Path


def _load_finder():
    here = Path(__file__).resolve()
    for p in (here.parents[2] / "brand-connect" / "scripts", here.parents[3] / "0 Pillars" / "brand-connect" / "scripts"):
        if (p / "eligoo_secrets.py").exists():
            sys.path.insert(0, str(p))
            from eligoo_secrets import find_secret
            return find_secret
    sys.exit("blocked: the brand-connect skill (it holds the key finder) is not installed. Run /sync-skills.")


_find_secret = _load_finder()


def _load_gateway():
    here = Path(__file__).resolve()
    for p in (here.parents[2] / "harness-layer" / "scripts", here.parents[3] / "0 Pillars" / "harness-layer" / "scripts"):
        if (p / "gateway.py").exists():
            sys.path.insert(0, str(p))
            import gateway
            return gateway
    sys.exit("blocked: the harness-layer skill (it holds the gateway) is not installed. Run /sync-skills.")


gw = _load_gateway()
WS = None   # the client folder, found from the folder find_key / find_el_key is given (shortcut: one client per process)


def _set_ws(start):
    global WS
    for p in [Path(start).resolve(), *Path(start).resolve().parents]:
        if (p / "_system").is_dir():
            WS = str(p)
            return


def _paid(step, provider, model, kind, one, request, use_cache=False, input_files=()):
    """One paid vendor call through the gateway: money cap, retries (408/429/5xx/network only), black box. -> (code, text)."""
    if not WS:
        raise VoiceError("client folder unknown: call find_key / find_el_key with a path inside the client folder first")
    try:
        code, body = gw.paid(WS, step, provider, model, kind, one, request=request, use_cache=use_cache, input_files=input_files)
    except gw.Stop as e:
        raise VoiceError(str(e))
    return code, body.decode("utf-8", "replace") if isinstance(body, bytes) else body

API = os.environ.get("SARVAM_API", "https://api.sarvam.ai")  # env override is for tests with a fake server
SEED_PRON = Path(__file__).resolve().parents[1] / "references" / "pronunciation-seed.json"


class VoiceError(RuntimeError):
    pass


def utf8_io():
    # Tamil text crashes the default Windows console encoding
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass


# ---------- key ----------
def find_key(start, env_file=None):
    """SARVAM_API_KEY from env_file if given, else the shared finder (environment, then _system/.env, .env, .env.local
    in `start` and up to 6 folders above). The key is only ever read here and passed to curl; never print it."""
    _set_ws(start)
    if env_file and Path(env_file).is_file():
        for line in Path(env_file).read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("SARVAM_API_KEY="):
                k = line.split("=", 1)[1].strip().strip("\"'")
                if k:
                    return k
    k = _find_secret("SARVAM_API_KEY", start, walk_up=6)
    if not k:
        raise VoiceError("SARVAM_API_KEY not found. Add it to the client's _system/.env (python connect_check.py <client folder> --init makes the template) and re-run.")
    return k


# ---------- vendor calls ----------
def _curl(key, method, path, form=None, timeout=120):
    """Free calls (create/delete/list): retried on recoverable errors only."""
    code, body, _h, _n = gw.retry(lambda: _curl_once(key, method, path, form, timeout))
    return code, body


def _curl_once(key, method, path, form=None, timeout=120):
    args = ["curl", "-s", "-m", str(timeout), "-X", method, API + path,
            "-H", "api-subscription-key: " + key, "-w", "\n%{http_code}"]
    for k, v in (form or {}).items():
        args += ["-F", f"{k}={v}"]
    r = subprocess.run(args, capture_output=True)
    body, _, code = r.stdout.rpartition(b"\n")
    return (int(code) if code.strip().isdigit() else 0), body.decode("utf-8", "replace")


def _ascii_copy(src, tmp, name):
    dst = Path(tmp) / name
    shutil.copyfile(src, dst)
    return dst.as_posix()


def create_voice(key, name, ref_wav, language="ta-IN"):
    with tempfile.TemporaryDirectory() as t:
        f = _ascii_copy(ref_wav, t, "ref.wav")
        code, body = _curl(key, "POST", "/voices/create",
                           {"name": name, "language": language, "file": f"@{f};type=audio/wav"})
    try:
        return json.loads(body)["data"]["voice_id"]
    except Exception:
        raise VoiceError(f"voice create failed (http {code}): {body[:200]}")


def clone(key, voice_id, text, language="ta-IN", pace=1.2, tries=3):
    """Return 24 kHz wav bytes. A reply that is 200 but unreadable (the vendor once returned truncated JSON) is tried again;
    HTTP errors are retried (or not) by the gateway. Every try is a counted, logged paid call. Never cached: takes differ on purpose."""
    last = ""
    for _ in range(tries):
        with tempfile.TemporaryDirectory() as t:
            tf = Path(t) / "t.txt"
            tf.write_text(text, encoding="utf-8")
            code, body = _paid("voice_lib/clone", "sarvam", "voices/clone", "tts",
                               lambda: _curl_once(key, "POST", "/voices/clone",
                                                  {"voice_id": voice_id, "language_code": language,
                                                   "pace": f"{pace}", "text": f"<{tf.as_posix()}"}),
                               request=f"{voice_id}|{text}|{pace}|{time.time()}")
        try:
            j = json.loads(body)
            b = j.get("audio_b64") or j.get("audio")
            if b:
                return base64.b64decode(b)
            last = body[:200]
        except Exception:
            last = f"http {code} unreadable reply"
        if code in gw.NEVER:
            break   # a wrong key, voice or request does not get better by trying again
    raise VoiceError(f"clone failed after {tries} tries: {last}")


def delete_voice(key, voice_id):
    """Delete with retries, then confirm the id is gone. Raises (with the id) if it is not."""
    for _ in range(5):
        code, _b = _curl(key, "DELETE", f"/voices/delete/{voice_id}", timeout=90)
        if code == 204:
            break
        time.sleep(3)
    _c, body = _curl(key, "GET", "/voices", timeout=60)
    if voice_id in body:
        raise VoiceError(f"voice {voice_id} is STILL on the Sarvam account - delete it in the dashboard")


@contextlib.contextmanager
def temp_voice(key, name, ref_wav, language="ta-IN"):
    vid = create_voice(key, name, ref_wav, language)
    try:
        yield vid
    finally:
        delete_voice(key, vid)


def stt(key, wav, tries=2):
    """Codemix transcript of a clip under 30 s (sync API cap). The same audio is transcribed once (saved result)."""
    last = ""
    for _ in range(tries):
        with tempfile.TemporaryDirectory() as t:
            f = _ascii_copy(wav, t, "a.wav")
            code, body = _paid("voice_lib/stt", "sarvam", "saaras:v3", "stt",
                               lambda: _curl_once(key, "POST", "/speech-to-text",
                                                  {"file": f"@{f};type=audio/wav", "model": "saaras:v3", "mode": "codemix"}, 90),
                               request="codemix", use_cache=True, input_files=(wav,))
        try:
            return json.loads(body)["transcript"]
        except Exception:
            last = body[:200]
        if code in gw.NEVER:
            break
    raise VoiceError(f"transcription failed: {last}")


# ---------- ElevenLabs (added 2026-11-19) ----------
EL_API = os.environ.get("ELEVEN_API", "https://api.elevenlabs.io")


def find_el_key(start):
    """ELEVENLABS_API_KEY through the shared finder (environment, then the client's _system/.env, .env, .env.local, up to
    6 folders above). Read only here and passed to curl; never print it."""
    _set_ws(start)
    k = _find_secret("ELEVENLABS_API_KEY", start, walk_up=6)
    if not k:
        raise VoiceError("ELEVENLABS_API_KEY not found. Add it to the client's _system/.env and run /brand-connect's check.")
    return k


def _el(key, method, path, form=None, json_body=None, out=None, timeout=120):
    """Free calls (voice list, delete, subscription): retried on recoverable errors only."""
    code, body, _h, _n = gw.retry(lambda: _el_once(key, method, path, form, json_body, out, timeout))
    return code, body


def _el_once(key, method, path, form=None, json_body=None, out=None, timeout=120):
    """(http code, reply text). json_body goes through a temp file so Tamil text is sent as UTF-8; out saves a binary reply."""
    with tempfile.TemporaryDirectory() as t:
        args = ["curl", "-s", "-m", str(timeout), "-X", method, EL_API + path, "-H", "xi-api-key: " + key, "-w", "\n%{http_code}"]
        if json_body is not None:
            jf = Path(t) / "b.json"
            jf.write_text(json.dumps(json_body, ensure_ascii=False), encoding="utf-8")
            args += ["-H", "Content-Type: application/json", "--data-binary", f"@{jf.as_posix()}"]
        for k, v in (form or {}).items():
            args += ["-F", f"{k}={v}"]
        if out:
            args += ["-o", str(out)]
        r = subprocess.run(args, capture_output=True)
    body, _, code = r.stdout.rpartition(b"\n")
    if out and not body and Path(out).is_file() and not (code.strip().isdigit() and int(code) == 200):
        body = Path(out).read_bytes()[:400]   # an error reply was written to the out file
    return (int(code) if code.strip().isdigit() else 0), body.decode("utf-8", "replace")


def pcm_to_wav(pcm, rate=24000):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)
    return b.getvalue()


def el_tts(key, voice_id, text, model="eleven_multilingual_v2", speed=1.0, tries=5):
    """24 kHz mono wav bytes. speed is ElevenLabs' 0.7-1.2 range (clamped). Retries and waits belong to the gateway
    (2, 4, 8, 16 s on 408/429/5xx/network only); `tries` is kept for old callers and ignored. Never cached: takes differ on purpose."""
    speed = max(0.7, min(1.2, float(speed)))
    with tempfile.TemporaryDirectory() as t:
        o = Path(t) / "a.pcm"

        def one():
            c, b = _el_once(key, "POST", f"/v1/text-to-speech/{voice_id}?output_format=pcm_24000", out=o,
                            json_body={"text": text, "model_id": model, "voice_settings": {"speed": speed}})
            return (200 if c == 200 and o.is_file() and o.stat().st_size > 1000 else (c if c != 200 else 502)), b
        code, body = _paid("voice_lib/el_tts", "elevenlabs", model, "tts", one, f"{voice_id}|{text}|{speed}|{time.time()}")
        if code == 200:
            return pcm_to_wav(o.read_bytes())
    last = f"http {code}: {body[:200]}"
    if code == 402:
        last += (" (the ElevenLabs plan does not allow this voice through the API: on the free plan, Voice Library voices"
                 " are blocked and only ElevenLabs' own premade voices work; upgrade the plan or pick a premade voice)")
    raise VoiceError(f"ElevenLabs speech failed: {last}")


def el_stt(key, wav, tries=5):
    """Transcript of a take (Scribe), so a take is checked with the same account that made it. Same audio = one paid call."""
    with tempfile.TemporaryDirectory() as t:
        f = _ascii_copy(wav, t, "a.wav")
        code, body = _paid("voice_lib/el_stt", "elevenlabs", "scribe_v1", "stt",
                           lambda: _el_once(key, "POST", "/v1/speech-to-text", form={"file": f"@{f};type=audio/wav", "model_id": "scribe_v1"}, timeout=90),
                           "scribe_v1", use_cache=True, input_files=(wav,))
    try:
        return json.loads(body)["text"]
    except Exception:
        raise VoiceError(f"ElevenLabs transcription failed: http {code}: {body[:200]}")


def el_create_voice(key, name, ref_wav):
    """Instant voice clone from the profile's reference clip (needs a paid ElevenLabs plan)."""
    with tempfile.TemporaryDirectory() as t:
        f = _ascii_copy(ref_wav, t, "ref.wav")
        code, body = _el(key, "POST", "/v1/voices/add", form={"name": name, "files": f"@{f};type=audio/wav"}, timeout=180)
    try:
        return json.loads(body)["voice_id"]
    except Exception:
        raise VoiceError(f"ElevenLabs voice clone failed (http {code}): {body[:200]}")


def el_delete_voice(key, voice_id):
    for _ in range(5):
        code, _b = _el(key, "DELETE", f"/v1/voices/{voice_id}", timeout=60)
        if code == 200:
            break
        time.sleep(3)
    code, _b = _el(key, "GET", f"/v1/voices/{voice_id}", timeout=60)
    if code == 200:
        raise VoiceError(f"voice {voice_id} is STILL on the ElevenLabs account - delete it under Voices > My voices")


@contextlib.contextmanager
def el_temp_voice(key, name, ref_wav):
    vid = el_create_voice(key, name, ref_wav)
    try:
        yield vid
    finally:
        el_delete_voice(key, vid)


# ---------- ffmpeg ----------
def run(cmd):
    if shutil.which(cmd[0]) is None:
        raise VoiceError(f"{cmd[0]} not found on PATH (install ffmpeg)")
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode:
        raise VoiceError(f"{cmd[0]} failed: {r.stderr.decode('utf-8', 'replace')[-300:]}")
    return r.stderr.decode("utf-8", "replace")


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True)
    return float(r.stdout.decode().strip())


def silences(path, noise="-35dB", d=0.12):
    log = run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", f"silencedetect=noise={noise}:d={d}", "-f", "null", "-"])
    out, start = [], None
    for line in log.splitlines():
        m = re.search(r"silence_start: (-?[\d.]+)", line)
        if m:
            start = max(0.0, float(m.group(1)))
        m = re.search(r"silence_end: ([\d.]+)", line)
        if m and start is not None:
            out.append((start, float(m.group(1))))
            start = None
    if start is not None:
        out.append((start, duration(path)))
    return out


def speech_seconds(path):
    return duration(path) - sum(e - s for s, e in silences(path))


def best_window(sil, dur, win=13.0):
    """Start time of the `win`-second window with the least silence (the cleanest continuous speech)."""
    if dur <= win:
        return 0.0
    cands = {0.0, max(0.0, dur - win)} | {e for _s, e in sil if e + win <= dur}

    def silent(c):
        return sum(max(0.0, min(e, c + win) - max(s, c)) for s, e in sil)
    return min(sorted(cands), key=silent)


def edge_bursts(wav):
    """Short isolated sound (under 0.3 s) at the very start or end of a polished line, set apart by a gap of 0.1 s or more.
    The clone copies breaths and 'hm' sounds from a natural reference recording; the transcriber ignores them, so this is the
    only machine hint. A real short word can trip it, so it ranks takes, it never rejects one. Returns e.g. ['start 0.26s']."""
    dur, sil = duration(wav), silences(wav, noise="-38dB", d=0.06)
    segs, t = [], 0.0
    for s, e in sil:
        if s > t + 0.01:
            segs.append((t, s))
        t = e
    if t < dur - 0.01:
        segs.append((t, dur))
    flags = []
    if len(segs) > 1:
        if segs[0][1] - segs[0][0] < 0.30 and segs[1][0] - segs[0][1] >= 0.10:
            flags.append(f"start {segs[0][1] - segs[0][0]:.2f}s")
        if segs[-1][1] - segs[-1][0] < 0.30 and segs[-1][0] - segs[-2][1] >= 0.10:
            flags.append(f"end {segs[-1][1] - segs[-1][0]:.2f}s")
    return flags


def polish(src, dst):
    """Recipe from the 2026-11 benchmark: drop pauses > 0.12 s (keep 0.05 s), level to -20 LUFS. No pitch/treble change."""
    run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af",
         "silenceremove=stop_periods=-1:stop_duration=0.12:stop_threshold=-40dB:stop_silence=0.05,loudnorm=I=-20:TP=-2:LRA=7",
         "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(dst)])


def join(wavs, out_wav, gap=0.35):
    """Concatenate wavs with `gap` seconds of silence between. Returns [(start, end)] per wav."""
    tmp = Path(tempfile.mkdtemp())
    try:
        g = tmp / "gap.wav"
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", str(gap),
             "-c:a", "pcm_s16le", str(g)])
        lst, times, t = [], [], 0.0
        for i, w in enumerate(wavs):
            d = duration(w)
            times.append((round(t, 3), round(t + d, 3)))
            t += d + (gap if i < len(wavs) - 1 else 0)
            lst.append(f"file '{Path(w).resolve().as_posix()}'")
            if i < len(wavs) - 1:
                lst.append(f"file '{g.as_posix()}'")
        (tmp / "l.txt").write_text("\n".join(lst), encoding="utf-8")
        run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(tmp / "l.txt"),
             "-c:a", "pcm_s16le", str(out_wav)])
        return times
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def to_mp3(wav, mp3):
    run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-b:a", "128k", str(mp3)])


# ---------- text ----------
def load_pron(profile_dir=None):
    """Seed spellings (Tamil script for English words the clone mispronounces) + the profile's own list; profile wins."""
    p = {}
    if SEED_PRON.is_file():
        p.update({k: v for k, v in json.loads(SEED_PRON.read_text(encoding="utf-8")).items() if not k.startswith("_")})
    if profile_dir and (Path(profile_dir) / "pronunciation.json").is_file():
        p.update(json.loads((Path(profile_dir) / "pronunciation.json").read_text(encoding="utf-8")))
    return p


def apply_pron(text, pron):
    for k in sorted(pron, key=len, reverse=True):  # longest first so "Prime location" beats "Prime"
        text = re.sub(rf"(?<![A-Za-z]){re.escape(k)}(?![A-Za-z])", pron[k], text, flags=re.I)
    return text


def pron_hits(intended, heard, pron):
    """Of the pronunciation-list words in `intended`, how many did the transcriber hear (English or Tamil spelling)?"""
    keys = [k for k in pron if re.search(rf"(?<![A-Za-z]){re.escape(k)}(?![A-Za-z])", intended, flags=re.I)]
    h = heard.casefold()
    return sum(1 for k in keys if k.casefold() in h or pron[k] in heard), len(keys)


def norm(s):
    return re.sub(r"[\W_]+", "", s.casefold())


def similarity(a, b):
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


def selftest():
    p = {"salon": "சலூன்", "Prime location": "பிரைம் லொகேஷன்"}
    assert apply_pron("academy or Salon open, Prime location at ECR", p) == "academy or சலூன் open, பிரைம் லொகேஷன் at ECR"
    assert apply_pron("salons", p) == "salons"            # whole words only
    assert similarity("Chance miss!", "chance  miss") == 1.0
    assert similarity("abc", "xyz") < 0.2
    assert pron_hits("Prime location now", "Right location now", p) == (0, 1)
    assert pron_hits("open a salon", "open a சலூன்", p) == (1, 1)
    assert pron_hits("no keys here", "x", p) == (0, 0)
    assert best_window([(0, 3), (10, 12)], 30, 13) == 12.0  # first window with no silence in it
    assert best_window([], 8, 13) == 0.0
    w = pcm_to_wav(bytes(2) * 24000)
    with wave.open(io.BytesIO(w)) as r:
        assert (r.getframerate(), r.getnchannels(), r.getnframes()) == (24000, 1, 24000)   # 1 s of 24 kHz mono
    print("selftest ok")


if __name__ == "__main__":
    utf8_io()
    if sys.argv[1:] == ["selftest"]:
        selftest()
    else:
        print(__doc__)
