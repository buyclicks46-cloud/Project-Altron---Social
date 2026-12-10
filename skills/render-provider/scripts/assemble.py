"""Normalize, trim and stitch rendered clips into one video, write timed captions, verify. (reel + story)

Usage: python assemble.py <_system/render/{stem}/render.json> [--vo-audio <file>] [--captions en|ta]
       python assemble.py --selftest

Reads every manifest item that has a clip, in order. Writes:
  03-creatives/{kind}/{stem}.mp4   size from the manifest (default 1080x1920), 30fps, H.264, exact timeline
  03-creatives/{kind}/{stem}.srt   one caption block per item carrying its VO line (only if any VO exists)
and records the verified result into the manifest under "assembly".

Why normalize first: clips from different providers/models (or a fallback mid-run) differ in
resolution/fps/codec, and joining breaks on mismatched streams. Why trim/fill: models only offer
fixed lengths (5s/10s ...), while storyboards specify exact beats (reel 4+6+6+6+6s).

Scene changes follow the "Transition:" line of each item's clip motion (how the NEXT item enters,
first word found wins): dissolve 0.5 s cross-blend, wipe 0.5 s smooth wipe, fade 0.5 s dip through
black, match 0.25 s blend; cut or no word = plain cut. A blend is centred on the planned scene
change, so the total stays exact. The last item's word is recorded as "end_transition" for the
edit step's end card (owner choice 2026-12-08).
Frozen ends: a clip's still tail (freezedetect, the same 0.3 s / 0.25-of-255 still test as
film-direction's frozen_run) is cut off and the moving part played up to 15 % slower to fill its
scene; only past that, the rest is held and a slow push (0.015 of the frame a second) keeps it
moving. Never a frozen pad (owner choice 2026-12-08).
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

FPS = 30
MAX_SLOW = 1.15   # owner 2026-12-08: up to 15 % slower, then push
PUSH = "scale={w2}:{h2},zoompan=z='1+0.015*on/30':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={w}x{h}:fps=30"
# storyboard word -> (ffmpeg xfade name, seconds); film-direction's ai_video.py reads the same words
BLENDS = {"match": ("fade", 0.25), "dissolve": ("fade", 0.5), "fade": ("fadeblack", 0.5), "wipe": ("smoothleft", 0.5)}


def transition(item):
    m = re.search(r"Transition:\s*(.*?)(?=\s*(?:Camera|Motion|Transition|Vibe):|$)", (item.get("clip") or {}).get("motion", ""), re.S | re.I)
    low = m.group(1).lower() if m else ""
    hits = [(low.find(w), w) for w in (*BLENDS, "cut") if w in low]
    return min(hits)[1] if hits else "cut"


def moving_length(src, length):
    """Seconds of the clip before its still tail (the last still stretch of 0.3 s+ that runs to the end, joined
    with still stretches less than 0.2 s before it). The clip's full length when it moves to the end."""
    # frame-to-frame mean change on small gray frames: the exact measure of film-direction's check_motion
    # (ffmpeg's freezedetect compares with the first still frame, so a slow creep passed it and still failed the check)
    log = run(["ffmpeg", "-v", "error", "-i", src, "-vf", "scale=108:192,format=gray,tblend=all_mode=difference,signalstats,"
               "metadata=print:key=lavfi.signalstats.YAVG:file=-", "-an", "-f", "null", "-"])
    runs, cur, t = [], None, 0.0
    for t, y in re.findall(r"pts_time:([0-9.]+)\s+lavfi\.signalstats\.YAVG=([0-9.]+)", log):
        t = float(t)
        if float(y) < 0.25 and cur is None:
            cur = t
        elif float(y) >= 0.25 and cur is not None:
            runs.append([cur, t])
            cur = None
    if cur is not None:
        runs.append([cur, length])
    runs = [r for r in runs if r[1] - r[0] >= 0.3]
    u = length
    for a, b in reversed(runs):
        if b >= u - 0.2:
            u = min(u, a)
        else:
            break
    return u


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        sys.exit(f"ffmpeg failed: {' '.join(cmd[:6])}...\n{r.stderr[-1500:]}")
    return r.stdout


def ts(sec):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "--selftest":
        t = lambda s: transition({"clip": {"motion": f"Camera: push. Motion: x. Transition: {s}. Vibe: calm"}})
        assert [t(s) for s in ("but, a match cut to paper", "hard cut on the impact", "soft dissolve", "smooth wipe",
                               "fade to the end card", "keep panning")] == ["match", "cut", "dissolve", "wipe", "fade", "cut"]
        assert transition({"clip": {"motion": "Camera: static."}}) == "cut" and transition({}) == "cut"
        return print("selftest ok")
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not on PATH - installed via winget 2026-09-11; open a new shell or refresh PATH")
    mpath = Path(a[0])
    m = json.loads(mpath.read_text(encoding="utf-8"))
    vo_audio = a[a.index("--vo-audio") + 1] if "--vo-audio" in a else None
    lang = a[a.index("--captions") + 1] if "--captions" in a else "en"
    W, H = m.get("size") or (1080, 1920)

    items = [it for it in m["items"] if it.get("clip")]
    if not items:
        sys.exit("no clip items in this manifest - image deliverables use finalize_images.py")
    missing = [it["id"] for it in items if not Path(it["clip"]["file"]).exists()]
    if missing:
        sys.exit(f"clips missing for {missing} - render them (or drop them in under the render-pack filenames) first")

    work = Path(m["work_dir"])
    words = [transition(it) for it in items]
    blend = [BLENDS.get(w, (None, 0.0)) for w in words[:-1]] + [(None, 0.0)]   # blend[i] = how item i+1 enters
    parts, letterboxed, fills = [], [], []
    for n, it in enumerate(items):
        d = float(it["duration"])
        # a blend is centred on the planned scene change: each side of it plays half the blend longer
        need = d + blend[n][1] / 2 + (blend[n - 1][1] / 2 if n else 0.0)
        src = it["clip"]["file"]
        # A model that ignored the aspect ratio gets letterboxed (not stretched) - flag it so black bars don't ship unnoticed
        wh = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                  "-of", "csv=p=0", src]).strip().split(",")
        if abs(int(wh[0]) / int(wh[1]) - W / H) > 0.02:
            letterboxed.append({"item": it["id"], "source": f"{wh[0]}x{wh[1]}"})
        out = work / f"norm_{it['id']}.mp4"
        # within 3% of the target aspect (a 480x832 clip is 2.6% off 9:16): fill and crop the sliver, never pad it into
        # visible black bars (found on fl-01, 2026-11-17). Further off: letterbox, and it is flagged above.
        near = abs(int(wh[0]) / int(wh[1]) - W / H) / (W / H) <= 0.03
        fit = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}" if near else
               f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2")
        length = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", src]).strip())
        u = max(moving_length(src, length), 1 / FPS)
        slow = min(max(need / u, 1.0), MAX_SLOW)
        push = u * slow < need - 0.5 / FPS
        vf = (f"trim=end={u:.3f},setpts=(PTS-STARTPTS)*{slow:.4f},{fit},setsar=1,fps={FPS},"
              f"tpad=stop_mode=clone:stop_duration={need}")
        if push:   # still short after the 15 % slow-down: the held end gets a slow push, never a frozen pad
            vf += "," + PUSH.format(w=W, h=H, w2=2 * W, h2=2 * H)
        run(["ffmpeg", "-y", "-v", "error", "-i", src, "-vf", vf, "-t", f"{need:.3f}", "-an",
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS), str(out)])
        parts.append(out)
        fills.append({"item": it["id"], "clip_s": round(length, 2), "moving_s": round(u, 2), "needed_s": round(need, 2),
                      "slowed": round(slow, 3), "push": push})

    # One pass: plain cuts join with concat, blends with xfade at the planned scene change minus half the blend.
    # concat outputs a 1/1000000 timebase and xfade refuses mixed ones: give every input that same timebase
    graph, label, acc = [f"[{n}:v]settb=AVTB[s{n}]" for n in range(len(parts))], "[s0]", 0.0
    for n in range(len(parts)):
        acc += fills[n]["needed_s"] if n == 0 else 0.0
        if n == len(parts) - 1:
            break
        name, t = blend[n]
        nxt, out_l = f"[s{n + 1}]", f"[v{n + 1}]"
        if name:
            graph.append(f"{label}{nxt}xfade=transition={name}:duration={t}:offset={acc - t:.3f}{out_l}")
            acc += fills[n + 1]["needed_s"] - t
        else:
            graph.append(f"{label}{nxt}concat=n=2:v=1:a=0{out_l}")
            acc += fills[n + 1]["needed_s"]
        label = out_l
    silent = work / "stitched_silent.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for p in parts:
        cmd += ["-i", str(p)]
    if len(parts) > 1:
        cmd += ["-filter_complex", ";".join(graph), "-map", label]
    run(cmd + ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS), str(silent)])

    base = Path(m["out_base"])
    base.parent.mkdir(parents=True, exist_ok=True)
    final = base.with_suffix(".mp4")
    total = sum(float(it["duration"]) for it in items)
    if vo_audio:
        run(["ffmpeg", "-y", "-v", "error", "-i", str(silent), "-i", vo_audio, "-map", "0:v", "-map", "1:a",
             "-c:v", "copy", "-c:a", "aac", "-t", str(total), str(final)])
    else:
        shutil.copyfile(silent, final)

    # Captions straight from the VO script on the item timeline - no transcription needed.
    key = "vo_ta" if lang == "ta" else "vo_en"
    blocks, t, i = [], 0.0, 1
    for it in items:
        d = float(it["duration"])
        if it.get(key):
            blocks.append(f"{i}\n{ts(t)} --> {ts(t + d - 0.05)}\n{it[key]}\n")
            i += 1
        t += d
    srt = base.with_suffix(".srt")
    if blocks:
        srt.write_text("\n".join(blocks), encoding="utf-8")

    actual = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", str(final)]).strip())
    ok = abs(actual - total) <= 0.25
    m["assembly"] = {"video": final.as_posix(), "captions": srt.as_posix() if blocks else None,
                     "caption_lang": lang, "voiced": bool(vo_audio), "size": f"{W}x{H}",
                     "expected_duration": total, "actual_duration": round(actual, 2), "duration_ok": ok,
                     "letterboxed": letterboxed, "fills": fills,
                     "transitions": [{"into": items[n + 1]["id"], "word": words[n], "made": blend[n][0] or "cut", "s": blend[n][1]}
                                     for n in range(len(items) - 1)],
                     "end_transition": words[-1]}
    mpath.write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(m["assembly"], indent=2, ensure_ascii=False))
    sys.exit(0 if ok else 3)


if __name__ == "__main__":
    main()
