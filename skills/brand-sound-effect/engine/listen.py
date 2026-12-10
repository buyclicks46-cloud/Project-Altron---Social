#!/usr/bin/env python3
"""STEP 3 helper - 'listen' to candidate sounds with earshot (run with the EARSHOT python, not the torch venv):

  <earshot-venv>/python listen.py in.json out.json

in.json  : [{"id": "...", "file": "<path>", "query": "a short whoosh for a fast cut", "realness": false}]
out.json : {id: {z, verdict, peak_dbfs, rms_dbfs, clip_frac, lead_ms, tail_ms, dur_ms, real, error}}
z / verdict = how well the sound matches the description (earshot match: strong / plausible / weak / no match).
Measured here: clipping, silent lead and tail, length. `real` (only when asked) = real recording vs code-made, from earshot realness.
"""
import json
import sys

import numpy as np


def measure(path):
    """True levels: loads stereo and looks at every channel (earshot's mono=True adds the channels, which reads ~6 dB hot on stereo files)."""
    from earshot import audio
    x = audio.load(path, mono=False)
    if isinstance(x, tuple):
        x, sr = x[0], x[1]
    else:
        sr = getattr(audio, "SR", 48000)
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        x = x[:, None]
    if x.size == 0:
        raise ValueError("empty audio")
    ab = np.abs(x).max(axis=1)                       # loudest channel at each sample
    thr = 10 ** (-45 / 20)
    on = np.where(ab > thr)[0]
    lead = int(on[0] / sr * 1000) if on.size else int(x.shape[0] / sr * 1000)
    tail = int((x.shape[0] - 1 - on[-1]) / sr * 1000) if on.size else int(x.shape[0] / sr * 1000)
    peak = float(20 * np.log10(ab.max() + 1e-9))
    rms = float(20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9))
    return dict(peak_dbfs=round(peak, 1), rms_dbfs=round(rms, 1), clip_frac=round(float((ab >= 0.999).mean()), 5),
                lead_ms=lead, tail_ms=tail, dur_ms=int(x.shape[0] / sr * 1000))


def main(inp, outp):
    from earshot import api
    items = json.load(open(inp, encoding="utf-8"))
    out = {}
    for it in items:
        r = {}
        try:
            r.update(measure(it["file"]))
            m = api.match(it["file"], it["query"])
            r.update(z=round(float(m["z"]), 2), verdict=m["verdict"])
            if it.get("realness"):
                try:
                    rr = api.realness(it["file"])
                    r["real"] = (rr.get("verdict") if isinstance(rr, dict) else str(rr))
                except Exception as ex:   # realness is advice, never a blocker
                    r["real"] = f"unavailable: {str(ex)[:60]}"
        except Exception as ex:
            r["error"] = str(ex)[:160]
        out[it["id"]] = r
        print(it["id"], r.get("verdict"), r.get("z"), r.get("error", ""), flush=True)
    json.dump(out, open(outp, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
