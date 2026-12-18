"""Speech-to-text router for brand-edit: English -> OpenAI, Indian languages and Tanglish -> Sarvam, local Whisper as fallback.

Every engine is a client with the one call roughcut.py and transcribe.py already use:
    client.audio.transcriptions.create(model, file, response_format, timestamp_granularities, language)
so the callers do not change shape. Settings live in the client's _system/providers.json, section "transcribe":
    {"english": "openai" | "local", "english_model": "whisper-1", "local_model": "small",
     "sarvam_model": "saaras:v3", "sarvam_mode": "translit" | "codemix" | "translate" | "transcribe",
     "default_language": "ta" | "en" | ...}
Language: --lang wins; "auto" uses default_language, else the voice section's language, else English (with a notice:
auto-detection mislabels Tamil-English speech as English, so the client's speech language is declared, not detected).
Keys come from eligoo_secrets (never printed). Sarvam gives text per clip, not per word, so its word times are spread
over each speech window in proportion to word length (timing: "proportional"). So the audio is cut at every short pause and each
phrase is sent by itself: a word can then only drift inside its own phrase (measured on one 30 s Tamil reel: mean error 0.14 s, worst 0.72 s;
with long windows 0.46 s and 1.15 s). The threshold is set from the recording's own volume.
shortcut: one Sarvam call per phrase (about 15-20 a minute, same seconds billed). Use their batch API if a 10 min clip is ever needed.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

_here = Path(__file__).resolve()
for _p in (_here.parents[2] / "brand-connect" / "scripts", _here.parents[3] / "0 Pillars" / "brand-connect" / "scripts"):
    if (_p / "eligoo_secrets.py").exists():
        sys.path.insert(0, str(_p))
        break
else:
    sys.exit("blocked: the brand-connect skill (key finder and providers file) is not installed. Run /sync-skills.")
from eligoo_secrets import find_secret  # noqa: E402
from providers_config import load_section  # noqa: E402
for _p in (_here.parents[2] / "harness-layer" / "scripts", _here.parents[3] / "0 Pillars" / "harness-layer" / "scripts"):
    if (_p / "gateway.py").exists():
        sys.path.insert(0, str(_p))
        break
else:
    sys.exit("blocked: the harness-layer skill (it holds the gateway) is not installed. Run /sync-skills.")
import gateway as gw  # noqa: E402  (retries, money cap, saved results, black box)

DEFAULTS = {"english": "openai", "english_model": "whisper-1", "local_model": "small",
            "sarvam_model": "saaras:v3", "sarvam_mode": "translit", "default_language": None}
SARVAM_LANGS = {"hi", "bn", "ta", "te", "kn", "ml", "mr", "gu", "pa", "od"}  # Indian languages Sarvam covers
SARVAM_API = os.environ.get("SARVAM_STT_URL", "https://api.sarvam.ai/speech-to-text")  # env override is for tests
MAX_CLIP_S = 28.0
MIN_PIECE_S = 0.5  # shorter bits of speech join the phrase next to them: the engine returns nothing useful for them


def settings(ws):
    s = dict(DEFAULTS)
    s.update(load_section(ws, "transcribe")[0] or {})
    return s


def declared_language(ws, s):
    """Primary-language code ('en', 'ta', ...) the client's speech is declared to be in, or None."""
    lang = s.get("default_language")
    if not lang:
        lang = (load_section(ws, "voice")[0] or {}).get("language")
    return (lang or "").split("-")[0].lower() or None


def pick_engine(lang, ws, forced=None, have_openai=None, have_local=None):
    """(engine, language_code, note). engine in openai | sarvam | local."""
    s = settings(ws)
    have_openai = bool(find_secret("OPENAI_API_KEY", ws)) if have_openai is None else have_openai
    note = ""
    code = None if lang in (None, "auto") else lang.split("-")[0].lower()
    if code is None:
        code = declared_language(ws, s)
        if code is None:
            note = "speech language not declared: assuming English (set transcribe.default_language in providers.json for Tamil/Tanglish clients)"
            code = "en"
    if forced and forced != "auto":
        return forced, code, note
    if code in SARVAM_LANGS:
        return "sarvam", code, note
    if s["english"] == "openai" and have_openai:
        return "openai", code, note
    if s["english"] == "openai":
        note = (note + "; " if note else "") + "no OPENAI_API_KEY: using the slower local model"
    return "local", code, note


def repair_word_times(words, audio_end):
    """Whisper-style engines sometimes return words with no duration (start == end), several in a row, on music or compressed audio
    (a real reel: 51 of 118 words). Spread each run of such words over the gap up to the next word that has a real time, in
    proportion to word length. words: list of {"word", "start", "end"} dicts, edited in place. Returns how many were repaired."""
    n, i = 0, 0
    while i < len(words):
        if words[i]["end"] - words[i]["start"] > 0.001:
            i += 1
            continue
        j = i
        while j < len(words) and words[j]["end"] - words[j]["start"] <= 0.001:
            j += 1
        a = words[i]["start"]
        b = words[j]["start"] if j < len(words) else min(audio_end, a + 0.3 * (j - i))
        if b > a:
            total = sum(len(w["word"]) for w in words[i:j]) or 1
            t = a
            for w in words[i:j]:
                d = (b - a) * len(w["word"]) / total
                w["start"], w["end"] = round(t, 3), round(t + d, 3)
                t += d
            n += j - i
        i = j
    return n


# ---------------------------------------------------------------- Sarvam

def split_plan(duration, silences, max_s=MAX_CLIP_S):
    """[(start, end), ...] pieces of at most max_s, cut at the last silence midpoint that fits (else hard cut)."""
    mids = sorted((a + b) / 2 for a, b in silences)
    out, start = [], 0.0
    while duration - start > max_s:
        fit = [m for m in mids if start + 2.0 < m <= start + max_s]
        cut = fit[-1] if fit else start + max_s
        out.append((start, cut))
        start = cut
    out.append((start, duration))
    return out


def speech_pieces(duration, silences, max_s=MAX_CLIP_S):
    """[(start, end), ...] one per phrase: the speech between pauses, so spread word times never cross a pause."""
    spans, t = [], 0.0
    for a, b in list(silences) + [(duration, duration)]:
        if a - t > 0.05:
            spans.append([t, min(a, duration)])
        t = b
    out = []
    for s in spans:
        if out and min(s[1] - s[0], out[-1][1] - out[-1][0]) < MIN_PIECE_S and s[0] - out[-1][1] < 0.45 and s[1] - out[-1][0] <= max_s:
            out[-1][1] = s[1]
        else:
            out.append(s)
    return [(a + x, a + y) for a, b in out for x, y in split_plan(b - a, [], max_s)] or [(0.0, duration)]


def spread_words(text, start, end):
    """Words with times spread over [start, end] in proportion to word length."""
    words = text.split()
    total = sum(len(w) for w in words) or 1
    t, out = start, []
    for w in words:
        d = (end - start) * len(w) / total
        out.append(SimpleNamespace(word=w, start=round(t, 3), end=round(t + d, 3)))
        t += d
    return out


def _ffprobe_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return float(r.stdout.strip())


def _pause_level(path):
    """Silence threshold for this recording: 10 dB under its mean volume."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"mean_volume: (-?[\d.]+)", r.stderr)
    return f"{float(m.group(1)) - 10:.1f}dB" if m else "-30dB"


def _silences(path, noise="-30dB", d=0.2):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", f"silencedetect=noise={noise}:d={d}", "-f", "null", "-"], capture_output=True, text=True)
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return list(zip(st, en))


class _Sarvam:
    def __init__(self, ws, s, language):
        self.key = find_secret("SARVAM_API_KEY", ws)
        if not self.key:
            sys.exit("blocked_missing_secret: SARVAM_API_KEY not found. Run the /brand-connect check (connect_check.py <client folder>).")
        self.model, self.mode, self.language = s["sarvam_model"], s["sarvam_mode"], language
        self.ws = str(Path(ws).resolve())

    def _clip(self, wav):
        """One paid call through the gateway: retries 408/429/5xx/network only, money cap (kind stt), black box, same clip once."""
        def one():
            r = subprocess.run(["curl", "-s", "-m", "90", "-X", "POST", SARVAM_API, "-H", "api-subscription-key: " + self.key,
                                "-F", f"file=@{wav};type=audio/wav", "-F", f"model={self.model}", "-F", f"mode={self.mode}",
                                "-w", "\n%{http_code}"], capture_output=True)
            body, _, code = r.stdout.rpartition(b"\n")
            return (int(code) if code.strip().isdigit() else 0), body.decode("utf-8", "replace")
        try:
            code, body = gw.paid(self.ws, "stt_router/sarvam", "sarvam", self.model, "stt", one, request=self.mode, input_files=(wav,))
        except gw.Stop as e:
            raise RuntimeError(str(e))
        body = body.decode("utf-8", "replace") if isinstance(body, bytes) else body
        try:
            return json.loads(body)["transcript"]
        except Exception:
            raise RuntimeError(f"Sarvam transcription failed: http {code}: {body[:200]}")

    def create(self, model=None, file=None, response_format="text", timestamp_granularities=None, language=None):
        src = file.name if hasattr(file, "name") else str(file)
        with tempfile.TemporaryDirectory() as t:
            wav = Path(t) / "a.wav"  # ASCII path, 16 kHz mono: curl on Windows chokes on non-ASCII paths
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-vn", "-ac", "1", "-ar", "16000", str(wav)], check=True)
            dur = _ffprobe_duration(wav)
            pieces = speech_pieces(dur, _silences(wav, _pause_level(wav)))
            texts, words = [], []
            for a, b in pieces:
                part = Path(t) / f"p_{int(a * 1000)}.wav"
                lead = max(0.0, a - 0.08)  # a little of the pause on both sides, so first and last sounds are not clipped
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{lead:.3f}", "-t", f"{min(dur, b + 0.08) - lead:.3f}", "-i", str(wav), str(part)], check=True)
                txt = self._clip(part).strip()
                texts.append(txt)
                words += spread_words(txt, a, b)
        text = " ".join(x for x in texts if x)
        if response_format == "text":
            return text
        return SimpleNamespace(text=text, segments=[SimpleNamespace(text=x) for x in texts], words=words, language=self.language, timing="proportional")


class _GatedOpenAI:
    """client.audio.transcriptions.create through the gateway (the SDK's own retries are off): retries 408/429/5xx/network
    only, money cap (kind stt), black box. Not saved-result: callers pass open files, and a re-run is a new decision."""
    def __init__(self, real, ws):
        self.real, self.ws = real, str(Path(ws).resolve())

    def create(self, **kw):
        out = {}

        def one():
            try:
                out["r"] = self.real.audio.transcriptions.create(**kw)
                return 200, b"ok"
            except Exception as e:  # openai.APIStatusError has status_code; connection errors have none
                return getattr(e, "status_code", 0), str(e).encode()[:300]
        f = getattr(kw.get("file"), "name", None)   # the open audio file: its length prices the call
        code, body = gw.paid(self.ws, "stt_router/openai", "openai", kw.get("model", "whisper-1"), "stt", one, use_cache=False,
                             input_files=(f,) if isinstance(f, str) and Path(f).is_file() else ())
        if code != 200:
            raise RuntimeError(f"OpenAI transcription failed: http {code}: {body.decode('utf-8', 'replace')[:200]}")
        return out["r"]


def _gated_openai(real, ws):
    return SimpleNamespace(audio=SimpleNamespace(transcriptions=_GatedOpenAI(real, ws)))


def make_client(lang, ws, forced=None, quiet=False):
    """(client, engine, language_code). The client looks like the OpenAI client for the one call used here."""
    engine, code, note = pick_engine(lang, ws, forced=forced)
    s = settings(ws)
    if note and not quiet:
        print(f"stt: {note}", file=sys.stderr)
    if engine == "sarvam":
        client = SimpleNamespace(audio=SimpleNamespace(transcriptions=_Sarvam(ws, s, code)))
    elif engine == "openai":
        from openai import OpenAI
        client = _gated_openai(OpenAI(api_key=find_secret("OPENAI_API_KEY", ws), timeout=300, max_retries=0), ws)
    else:
        os.environ.setdefault("PRODUCE_WHISPER_MODEL", s["local_model"])
        from local_whisper import LocalClient
        client = LocalClient()
    if not quiet:
        print(f"stt: engine={engine} language={code}", file=sys.stderr)
    return client, engine, code


def _selftest():
    import tempfile as _t
    from unittest import mock
    # silence-based split: stays under the cap, covers the whole clip, cuts at a silence when one fits
    p = split_plan(70.0, [(20.0, 20.4), (45.0, 45.6)])
    assert [(round(a, 1), round(b, 1)) for a, b in p] == [(0.0, 20.2), (20.2, 45.3), (45.3, 70.0)], p
    assert all(b - a <= 28.0 + 1e-6 for a, b in p) and p[0][0] == 0.0 and p[-1][1] == 70.0
    assert all(p[i][1] == p[i + 1][0] for i in range(len(p) - 1)), "no gaps between pieces"
    assert split_plan(10.0, []) == [(0.0, 10.0)] and split_plan(60.0, []) == [(0.0, 28.0), (28.0, 56.0), (56.0, 60.0)]
    # one piece per phrase: never across a pause; tiny bits join a neighbour; long unbroken speech stays under the cap
    assert speech_pieces(10.0, [(0.0, 1.0), (3.0, 3.5), (6.0, 6.6)]) == [(1.0, 3.0), (3.5, 6.0), (6.6, 10.0)]
    assert speech_pieces(5.0, [(2.0, 2.3), (2.6, 3.0)]) == [(0.0, 2.6), (3.0, 5.0)], "a 0.3 s bit joins the phrase before it"
    assert speech_pieces(5.0, []) == [(0.0, 5.0)] and all(b - a <= 28.0 for a, b in speech_pieces(70.0, []))
    # collapsed words (start == end) are spread up to the next real word; good words are left alone
    ws = [{"word": "Are", "start": 0.0, "end": 0.7}, {"word": "you", "start": 0.7, "end": 2.2}, {"word": "planning", "start": 2.2, "end": 2.2},
          {"word": "to", "start": 2.2, "end": 2.2}, {"word": "go", "start": 2.2, "end": 2.2}, {"word": "honeymoon", "start": 3.0, "end": 3.5}]
    assert repair_word_times(ws, 10.0) == 3 and ws[0] == {"word": "Are", "start": 0.0, "end": 0.7} and ws[5]["start"] == 3.0
    assert ws[2]["start"] == 2.2 and all(w["end"] > w["start"] for w in ws[2:5]) and ws[4]["end"] <= 3.0 + 1e-9
    assert all(ws[i]["end"] <= ws[i + 1]["start"] + 1e-9 for i in range(1, 5)), "spread words stay in order without overlap"
    nr = [{"word": "a", "start": 2.0, "end": 2.0}, {"word": "b", "start": 2.0, "end": 2.6}]  # no gap to spread into: left as the engine gave it
    assert repair_word_times(nr, 5.0) == 0 and nr[0] == {"word": "a", "start": 2.0, "end": 2.0}
    tail = [{"word": "ok", "start": 9.0, "end": 9.0}]
    assert repair_word_times(tail, 9.5) == 1 and tail[0]["end"] <= 9.5 and tail[0]["end"] > 9.0, "last word is bounded by the audio end"
    assert repair_word_times([{"word": "a", "start": 1.0, "end": 2.0}], 5.0) == 0
    # words spread across the window, in order, no overlap
    w = spread_words("naan oru vandi", 1.0, 4.0)
    assert [x.word for x in w] == ["naan", "oru", "vandi"] and w[0].start == 1.0 and abs(w[-1].end - 4.0) < 0.01
    assert all(w[i].end <= w[i + 1].start + 0.002 for i in range(2)) and spread_words("", 0, 1) == []
    # routing: declared language, not detection
    with _t.TemporaryDirectory() as t:
        ws = Path(t)
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "x"}):
            assert pick_engine("en", ws)[0] == "openai"
            assert pick_engine("ta", ws)[0] == "sarvam" and pick_engine("hi-IN", ws)[0] == "sarvam"
            assert pick_engine("fr", ws)[0] == "openai", "non-Indian languages stay on OpenAI"
            e, c, note = pick_engine("auto", ws)
            assert (e, c) == ("openai", "en") and "not declared" in note
            (ws / "_system").mkdir()
            (ws / "_system" / "providers.json").write_text(json.dumps({"version": 1, "voice": {"language": "ta-IN"}}))
            assert pick_engine("auto", ws)[:2] == ("sarvam", "ta"), "voice.language declares the client's speech"
            (ws / "_system" / "providers.json").write_text(json.dumps({"version": 1, "voice": {"language": "ta-IN"}, "transcribe": {"default_language": "en", "english": "local"}}))
            assert pick_engine("auto", ws)[:2] == ("local", "en"), "transcribe.default_language wins; english=local forces local"
            assert pick_engine("en", ws, forced="openai")[0] == "openai", "--engine override"
        e, c, note = pick_engine("en", Path(t) / "x", have_openai=False)
        assert e == "local" and "no OPENAI_API_KEY" in note, (e, note)
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["selftest"]:
        _selftest()
    else:
        sys.exit(__doc__)
