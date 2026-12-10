"""Transcribe the client's sampled reels with Sarvam (Tamil, other Indian languages, English) for /content-strategy STEP 1 step 3c.

Usage: python transcribe_reels.py <workspace> [--force] [--selftest]

Reads 02-content-plan/_research/client-media/media-index.json (written by fetch_client_media.py) and each reel's audio beside it
(the separate -audio.mp4 when there is one: Instagram's video file can carry no sound; else the .mp4).
A reel that already has a transcript is skipped unless --force (each run is paid).
Per reel: audio -> pieces of at most 27 s, cut at a pause (Sarvam's sync API refuses more than 30 s) -> POST /speech-to-text twice:
mode=codemix (Tamil script + English words, the faithful text) and mode=translate (English, for meaning). Language is auto-detected.
Model saaras:v3 (proven on Tamil/English here; set SARVAM_STT_MODEL to try another). Writes {shortCode}-transcript.json beside the video.
SARVAM_API_KEY comes from the shared key finder (/brand-connect: environment, <workspace>/_system/.env, older .env / .env.local). It is never printed.
Cost: about Rs 0.49 per audio minute per mode (pay as you go). The audio leaves this machine: public reel audio only.
Sarvam timestamps are per piece and it can mishear short words: the text is readable, not an exact quote. Uses curl because
urllib uploads failed with SSL errors on this Windows PC.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BASE = os.environ.get("SARVAM_BASE_URL", "https://api.sarvam.ai")
MODEL = os.environ.get("SARVAM_STT_MODEL", "saaras:v3")
LIMIT = 27.0
WS = None   # the client folder, set in main()


def _load_gateway():
    here = Path(__file__).resolve()
    for p in (here.parents[2] / "harness-layer" / "scripts", here.parents[3] / "0 Pillars" / "harness-layer" / "scripts"):
        if (p / "gateway.py").exists():
            sys.path.insert(0, str(p))
            import gateway
            return gateway
    sys.exit("blocked: the harness-layer skill (it holds the gateway) is not installed. Run /sync-skills.")


gw = _load_gateway()


def get_key(ws):
    """The shared Eligoo key finder (the brand-connect skill): environment, <ws>/_system/.env, then the older .env / .env.local."""
    here = Path(__file__).resolve()
    for p in (here.parents[2] / "brand-connect" / "scripts", here.parents[3] / "0 Pillars" / "brand-connect" / "scripts"):
        if (p / "eligoo_secrets.py").exists():
            sys.path.insert(0, str(p))
            from eligoo_secrets import find_secret
            return find_secret("SARVAM_API_KEY", ws)
    sys.exit("blocked: the brand-connect skill (it holds the key finder) is not installed. Run /sync-skills.")


def plan(dur, sil, limit=LIMIT):
    """-> [(start, end)] pieces of at most `limit` s, each cut at the pause nearest the limit (hard cut if none)."""
    cuts, start = [], 0.0
    while dur - start > limit:
        mids = [(s + e) / 2 for s, e in sil if start + 8 < (s + e) / 2 <= start + limit]
        start = max(mids) if mids else start + limit
        cuts.append(start)
    edges = [0.0] + cuts + [dur]
    return list(zip(edges, edges[1:]))


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True)
    return float(r.stdout.decode().strip())


def silences(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "silencedetect=noise=-35dB:d=0.3", "-f", "null", "-"], capture_output=True)
    out, start = [], None
    for line in r.stderr.decode("utf-8", "replace").splitlines():
        m = re.search(r"silence_start: (-?[\d.]+)", line)
        if m:
            start = max(0.0, float(m.group(1)))
        m = re.search(r"silence_end: ([\d.]+)", line)
        if m and start is not None:
            out.append((start, float(m.group(1))))
            start = None
    return out


def stt(key, wav, mode, tries=2):
    """One paid Sarvam call through the gateway: retries on 408/429/5xx/network only, money cap (kind stt), black box,
    and the same audio + mode is transcribed once (saved result). `tries` is kept for old callers: also covers an unreadable 200 reply."""
    def one():
        p = subprocess.run(["curl", "-s", "-m", "90", "-X", "POST", BASE + "/speech-to-text", "-H", "api-subscription-key: " + key,
                            "-F", "file=@%s;type=audio/wav" % wav, "-F", "model=" + MODEL, "-F", "mode=" + mode,
                            "-w", "\n%{http_code}"], capture_output=True)
        body, _, code = p.stdout.rpartition(b"\n")
        return (int(code) if code.strip().isdigit() else 0), body.decode("utf-8", "replace")
    last = ""
    for _ in range(tries):
        try:
            code, body = gw.paid(WS, "transcribe_reels/stt", "sarvam", MODEL, "stt", one, request=mode, input_files=(wav,))
        except gw.Stop as e:
            raise RuntimeError(str(e))
        body = body.decode("utf-8", "replace") if isinstance(body, bytes) else body
        try:
            j = json.loads(body)
            return j["transcript"], j.get("language_code")
        except Exception:
            last = f"http {code}: {body[:200]}"
            if code in gw.NEVER:
                break
    raise RuntimeError("transcription failed: " + last)


def transcribe(key, video, shortcode):
    dur = duration(video)
    pieces = plan(dur, silences(video))
    chunks = []
    with tempfile.TemporaryDirectory() as t:   # ASCII temp path: curl and non-ASCII client paths do not mix
        for i, (a, b) in enumerate(pieces):
            wav = Path(t) / ("p%02d.wav" % i)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.2f" % a, "-t", "%.2f" % (b - a), "-i", str(video),
                            "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)], check=True)
            cm, lang = stt(key, wav, "codemix")
            en, _ = stt(key, wav, "translate")
            chunks.append({"start": round(a, 2), "end": round(b, 2), "codemix": cm, "english": en, "language": lang})
    return {"post": shortcode, "model": MODEL, "duration": round(dur, 2), "language": next((c["language"] for c in chunks if c["language"]), None),
            "pieces": len(chunks), "chunks": chunks}


def selftest():
    assert plan(20, []) == [(0.0, 20)]
    p = plan(60, [(20.0, 21.0)])                                  # a pause at 20.5 s: cut there, then hard cut
    assert p[0] == (0.0, 20.5) and all(b - a <= LIMIT + 1e-9 for a, b in p) and p[-1][1] == 60, p
    p = plan(60, [])                                              # no pause: hard cuts every 27 s
    assert p == [(0.0, 27.0), (27.0, 54.0), (54.0, 60)], p
    assert plan(60, [(2.0, 3.0)])[0] == (0.0, 27.0)               # a pause too close to the start (< 8 s) is ignored
    print("selftest ok")


def main():
    a = sys.argv[1:]
    if "--selftest" in a:
        return selftest()
    if not a:
        sys.exit(__doc__)
    ws = Path(a[0])
    global WS
    WS = str(ws.resolve())
    d = ws / "02-content-plan" / "_research" / "client-media"
    if not (d / "media-index.json").exists():
        sys.exit("no media-index.json: run fetch_client_media.py first")
    idx = json.loads((d / "media-index.json").read_text(encoding="utf-8"))
    src = lambda r: next((f for f in ("%s-audio.mp4" % r["post"], "%s.mp4" % r["post"]) if f in r["files"]), None)   # separate audio file first
    reels = [r for r in idx["posts"] if r["kind"] == "reel" and src(r)]
    if not reels:
        sys.exit("no downloaded reel audio or video in the index (expired or none sampled): nothing to transcribe")
    key = get_key(ws)
    if not key:
        sys.exit("no SARVAM_API_KEY for this client (run /brand-connect): reels not transcribed (use the Apify transcript fallback)")
    for r in reels:
        if (d / ("%s-transcript.json" % r["post"])).exists() and "--force" not in a:
            print("%s: transcript already there, skipped (--force to redo; each run is paid)" % r["post"])
            continue
        try:
            out = transcribe(key, d / src(r), r["post"])
        except (RuntimeError, subprocess.CalledProcessError, FileNotFoundError) as e:
            print("%s: FAILED (%s)" % (r["post"], e))
            continue
        out["collab"] = bool(r.get("collab"))
        (d / ("%s-transcript.json" % r["post"])).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
        print("%s: %d piece(s), language %s -> %s-transcript.json" % (r["post"], out["pieces"], out["language"], r["post"]))


if __name__ == "__main__":
    main()
