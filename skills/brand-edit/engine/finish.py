#!/usr/bin/env python3
"""Small ffmpeg finishing steps. No assets bundled - you pass the LUT / overlay / SRT.

  finish.py lut     <in> <out> --lut look.cube [--strength 0.8]
  finish.py overlay <in> <out> --overlay leak.mov [--mode screen|normal] [--opacity 0.6]
  finish.py burn    <in> <out> --srt captions.srt [--font Arial] [--size 18] [--margin-v 60]
  finish.py compose <plan.json>        # ONE ffmpeg pass: timed overlays/transitions + LUT + brand-font captions + SFX mix
     plan "reel_mode" is required when it has a "lut" or "overlays" (each overlay may say "layer": transition|overlay|vfx);
     those layers run only where edit-asset-intelligence references/layers-by-mode.json allows them (blocked_layer_off otherwise)
  finish.py --selftest
`overlay --mode screen` is for black-background overlays (light leaks, grain, film burn); `normal` respects alpha.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from _common import need, run

ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart"]


def size(path):
    r = run([need("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height", "-of", "csv=p=0:s=x", path])
    return r.stdout.strip()


def build(a):
    """-> (extra input args, ffmpeg filter args, cwd). Filters that take a file run with cwd=file's folder and a
    bare filename, which avoids Windows drive-colon / backslash escaping inside filter strings."""
    if a.cmd == "lut":
        lp = Path(a.lut).resolve()
        s = max(0.0, min(1.0, a.strength))
        g = f"[0:v]lut3d=file='{lp.name}'"
        if s < 1:
            g = (f"[0:v]split[o][c];[c]lut3d=file='{lp.name}'[g];[o]format=gbrp[a];[g]format=gbrp[b];"
                 f"[a][b]blend=all_expr='A*{1 - s:.3f}+B*{s:.3f}'")
        return [], ["-filter_complex", g + "[v]", "-map", "[v]", "-map", "0:a?"], str(lp.parent)
    if a.cmd == "overlay":
        w, h = size(a.input).split("x")
        op = max(0.0, min(1.0, a.opacity))
        if a.mode == "screen":
            g = (f"[1:v]scale={w}:{h},format=gbrp[o];[0:v]format=gbrp[b];"
                 f"[b][o]blend=all_mode=screen:all_opacity={op}[v]")
        else:
            g = (f"[1:v]scale={w}:{h},format=rgba,colorchannelmixer=aa={op}[o];"
                 f"[0:v][o]overlay=format=auto[v]")
        return (["-stream_loop", "-1", "-i", str(Path(a.overlay).resolve())],
                ["-filter_complex", g, "-map", "[v]", "-map", "0:a?", "-shortest"], None)
    sp = Path(a.srt).resolve()
    style = (f"FontName={a.font},FontSize={a.size},PrimaryColour=&H00FFFFFF&,OutlineColour=&H00000000&,"
             f"BorderStyle=1,Outline=2,Alignment=2,MarginV={a.margin_v}")
    return [], ["-vf", f"subtitles='{sp.name}':force_style='{style}'"], str(sp.parent)


# ---------------------------------------------------------------- compose (single pass)
def _ts(t):
    h, rem = divmod(float(t), 3600)
    m, sec = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{sec:06.3f}".replace(".", ",")


def _parse_ts(x):
    h, m, rest = x.strip().split(":")
    sec, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000


def chunk_srt(text, words, upper, end_s=None):
    """Split long caption blocks into <=`words` word chunks timed by character share. Reels read better in short lines."""
    out, n = [], 1
    for blk in re.split(r"\n\s*\n", text.strip()):
        ln = blk.strip().splitlines()
        if len(ln) < 3:
            continue
        a, b = [_parse_ts(x) for x in ln[1].split("-->")]
        body = " ".join(ln[2:]).strip()
        toks = body.split()
        groups = [toks[i:i + words] for i in range(0, len(toks), words)] if words else [toks]
        tot = sum(len(" ".join(g)) for g in groups) or 1
        t = a
        for g in groups:
            line = " ".join(g)
            if end_s is not None and t >= end_s: break
            d = (b - a) * len(line) / tot
            out.append(f"{n}\n{_ts(t)} --> {_ts(t + d - 0.04)}\n{line.upper() if upper else line}\n")
            n += 1
            t += d
    return "\n".join(out)


def _ass_colour(hexrgb, alpha=0):
    h = hexrgb.lstrip("#")
    return f"&H{alpha:02X}{h[4:6]}{h[2:4]}{h[0:2]}&".upper()


def _layer_refusals(mode, layers):
    """Layers 2-5 by reel mode (edit-asset-intelligence references/layers-by-mode.json, owner 2026-11-23). No rule file = refuse."""
    for d in (Path(__file__).resolve().parents[2] / "edit-asset-intelligence" / "scripts",):   # same level on D: (phase folder) and C: (flat)
        if (d / "layers_by_mode.py").exists() and str(d) not in sys.path:
            sys.path.insert(0, str(d))
    try:
        import layers_by_mode as LBM
    except ImportError:
        return [f"layers {', '.join(layers)} need edit-asset-intelligence/scripts/layers_by_mode.py, which was not found"]
    try:
        return LBM.check(mode, layers)
    except (ValueError, KeyError) as e:
        return [str(e)]


def compose(plan_path):
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    want = (["grade"] if plan.get("lut") else []) + sorted({o.get("layer", "overlay") for o in plan.get("overlays", [])})
    bad = _layer_refusals(plan.get("reel_mode"), want) if want else []
    if bad:   # grade / transition / overlay / vfx only where the reel mode allows them (render modes never; footage modes once switched on)
        sys.exit("blocked_layer_off: " + "; ".join(bad))
    src = Path(plan["input"]).resolve()
    out = Path(plan["output"]).resolve()
    for f in [src] + [Path(o["clip"]) for o in plan.get("overlays", [])] + [Path(a["wav"]) for a in plan.get("audio", [])]:
        if not Path(f).is_file():
            sys.exit(f"blocked_missing_input: {f}")
    w, h = size(str(src)).split("x")
    work = Path(tempfile.mkdtemp(prefix="finish_"))
    ins, g, last = ["-i", str(src)], [], "[0:v]"
    graphs = []
    n_in = 1
    lut = plan.get("lut")
    if lut:                                              # LUT first, so overlays are not graded
        shutil.copy(lut["file"], work / "look.cube")
        st = max(0.0, min(1.0, float(lut.get("strength", 1.0))))
        if st < 1:
            g.append(f"{last}split[lo][lc];[lc]lut3d=file=look.cube[lg];[lo]format=gbrp[la];[lg]format=gbrp[lb];"
                     f"[la][lb]blend=all_expr='A*{1 - st:.3f}+B*{st:.3f}'[vlut]")
        else:
            g.append(f"{last}lut3d=file=look.cube[vlut]")
        last = "[vlut]"
    for i, o in enumerate(plan.get("overlays", [])):
        at, dur, op = float(o.get("at", 0)), o.get("dur"), max(0.0, min(1.0, float(o.get("opacity", 1.0))))
        ss = float(o.get("from", 0))
        ins += ["-ss", str(ss), "-i", str(Path(o["clip"]).resolve())]
        chain = f"[{n_in}:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps=30"
        if dur:
            chain += f",trim=duration={float(dur)}"
        chain += f",setpts=PTS-STARTPTS,format=gbrp,tpad=start_duration={at}:stop_mode=add:stop_duration=600:color=black[o{i}]"
        g.append(chain)
        mode = o.get("mode", "screen")
        g.append(f"{last}format=gbrp[b{i}];[b{i}][o{i}]blend=all_mode={mode}:all_opacity={op}:shortest=1[v{i}]")
        last, n_in = f"[v{i}]", n_in + 1
    for j, im in enumerate(plan.get("images", [])):              # timed PNG graphic layers (brand-generated), faded in/out, normal alpha blend
        at, dur, fs = float(im["at"]), float(im["dur"]), float(im.get("fade_s", 0.25))
        ins += ["-loop", "1", "-i", str(Path(im["png"]).resolve())]
        graphs.append(f"[{n_in}:v]format=rgba,fade=t=in:st={at}:d={fs}:alpha=1,fade=t=out:st={at + dur - fs}:d={fs}:alpha=1[gi{j}]")
        sl = float(im.get("slide_px", 0)); yy = im.get("y", 0)
        yexp = f"'{yy}+{sl}*max(0,1-(t-{at})/{fs})'" if sl else str(yy)                          # slide up into place while fading in
        graphs.append(f"{last}[gi{j}]overlay=x={im.get('x', 0)}:y={yexp}:format=auto:enable='between(t,{at},{at + dur})'[vi{j}]")
        last, n_in = f"[vi{j}]", n_in + 1
    g += graphs
    cap = plan.get("captions")
    if cap:
        txt = chunk_srt(Path(cap["srt"]).read_text(encoding="utf-8-sig"), int(cap.get("chunk_words", 0)), bool(cap.get("uppercase")), cap.get("end_s"))
        (work / "cap.srt").write_text(txt, encoding="utf-8")
        fd = work / "fonts"
        fd.mkdir()
        for f in cap["fontfiles"]:
            shutil.copy(f, fd / Path(f).name)
        k = 288 / int(h)   # SRT->ASS uses a 384x288 PlayRes; libass scales every style number by video_h/288, so convert px -> that space
        style = (f"FontName={cap['font']},FontSize={cap.get('size', 64) * k:.2f},Bold={1 if cap.get('bold') else 0},"
                 f"PrimaryColour={_ass_colour(cap.get('text', 'FBF8F6'))},OutlineColour={_ass_colour(cap.get('box', '3A1E22'), cap.get('box_alpha', 40))},"
                 f"BorderStyle=3,Outline={cap.get('pad', 16) * k:.2f},Shadow=0,Alignment=2,MarginV={cap.get('margin_v', 400) * k:.2f},"
                 f"MarginL={cap.get('margin_h', 80) * k:.2f},MarginR={cap.get('margin_h', 80) * k:.2f},WrapStyle=0,Spacing={cap.get('spacing', 1) * k:.2f}")
        g.append(f"{last}subtitles=cap.srt:fontsdir=fonts:original_size={w}x{h}:force_style='{style}'[vcap]")
        last = "[vcap]"
    g.append(f"{last}format=yuv420p[vout]")
    amap = "0:a?"
    if plan.get("audio"):
        parts = []
        for a in plan["audio"]:                      # optional start_s / dur_s / fade_s trim a long track (music) to the reel
            if a.get("start_s"): ins += ["-ss", str(a["start_s"])]
            if a.get("dur_s"): ins += ["-t", str(a["dur_s"])]
            ins += ["-i", str(Path(a["wav"]).resolve())]
            fade = ""
            if a.get("fade_s") and a.get("dur_s"):
                fs = float(a["fade_s"]); fade = f",afade=t=in:d={fs},afade=t=out:st={max(float(a['dur_s']) - fs, 0)}:d={fs}"
            parts.append(f"[{n_in}:a]volume={float(a.get('gain_db', 0))}dB{fade}[x{n_in}]")
            n_in += 1
        labels = "".join(f"[x{k}]" for k in range(n_in - len(plan['audio']), n_in))
        g += parts
        has_a = bool(run([need("ffprobe"), "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(src)]).stdout.strip())
        # amix takes the first input's format: a 24 kHz mono voice would drag every sound to 24 kHz mono; this pan keeps the voice's level
        if has_a: g.append(f"[0:a]aresample=48000,pan=stereo|c0=FC+FL|c1=FC+FR[voice];[voice]{labels}amix=inputs={len(plan['audio']) + 1}:duration=first:normalize=0[aout]")
        else: g.append(f"{labels}amix=inputs={len(plan['audio'])}:duration=longest:normalize=0[aout]")
        amap = "[aout]"
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [need("ffmpeg"), "-y", *ins, "-filter_complex", ";".join(g), "-map", "[vout]", "-map", amap, "-shortest", *ENC, str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(work))
    shutil.rmtree(work, ignore_errors=True)
    if r.returncode:
        sys.exit(f"blocked_tool_error:\n{r.stderr[-1200:]}")
    print("wrote", out)


def parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("compose").add_argument("plan")
    for n in ("lut", "overlay", "burn"):
        p = sub.add_parser(n)
        p.add_argument("input")
        p.add_argument("output")
        if n == "lut":
            p.add_argument("--lut", required=True)
            p.add_argument("--strength", type=float, default=1.0)
        elif n == "overlay":
            p.add_argument("--overlay", required=True)
            p.add_argument("--mode", choices=["screen", "normal"], default="screen")
            p.add_argument("--opacity", type=float, default=1.0)
        else:
            p.add_argument("--srt", required=True)
            p.add_argument("--font", default="Arial")
            p.add_argument("--size", type=int, default=18)
            p.add_argument("--margin-v", type=int, default=60)
    return ap


def main(argv=None):
    ap = parser()
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.cmd:
        ap.error("choose lut | overlay | burn | compose")
    if a.cmd == "compose":
        return compose(a.plan)
    for k in ("input", "lut", "overlay", "srt"):
        v = getattr(a, k, None)
        if v and not Path(v).is_file():
            sys.exit(f"blocked_missing_input: {v}")
    inputs, filt, cwd = build(a)
    Path(a.output).parent.mkdir(parents=True, exist_ok=True)
    out = str(Path(a.output).resolve())
    cmd = [need("ffmpeg"), "-y", "-i", str(Path(a.input).resolve()), *inputs, *filt, *ENC, out]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if r.returncode:
        sys.exit(f"blocked_tool_error:\n{r.stderr[-800:]}")
    print("wrote", out)


def selftest():
    ff = need("ffmpeg")
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        run([ff, "-y", "-f", "lavfi", "-i", "testsrc=s=320x240:d=2:r=25", "-f", "lavfi", "-i", "sine=d=2",
             "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(td / "in.mp4")])
        run([ff, "-y", "-f", "lavfi", "-i", "color=c=0x302010:s=160x120:d=1:r=25", "-c:v", "libx264",
             "-pix_fmt", "yuv420p", str(td / "ov.mp4")])
        n = 8
        rows = [f"{1 - r_ / (n - 1):.4f} {g / (n - 1):.4f} {b / (n - 1):.4f}"
                for b in range(n) for g in range(n) for r_ in range(n)]
        (td / "t.cube").write_text("\n".join(["TITLE \"t\"", f"LUT_3D_SIZE {n}", *rows]))
        (td / "c.srt").write_text("1\n00:00:00,200 --> 00:00:01,500\nHello selftest\n")
        p = lambda x: str(td / x)
        (td / "pl.json").write_text(json.dumps({"input": p("in.mp4"), "output": p("x.mp4"), "reel_mode": "1.1", "lut": {"file": p("t.cube")}}))
        r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "compose", p("pl.json")], capture_output=True, text=True)
        assert r.returncode != 0 and "blocked_layer_off" in r.stderr and "brand-video-render" in r.stderr, r.stderr   # render mode: no grade
        for args in (["lut", p("in.mp4"), p("o1.mp4"), "--lut", p("t.cube"), "--strength", "0.7"],
                     ["lut", p("in.mp4"), p("o1b.mp4"), "--lut", p("t.cube")],
                     ["overlay", p("in.mp4"), p("o2.mp4"), "--overlay", p("ov.mp4"), "--opacity", "0.5"],
                     ["overlay", p("in.mp4"), p("o2b.mp4"), "--overlay", p("ov.mp4"), "--mode", "normal"],
                     ["burn", p("in.mp4"), p("o3.mp4"), "--srt", p("c.srt")]):
            r = subprocess.run([sys.executable, str(Path(__file__).resolve()), *args], capture_output=True, text=True)
            assert r.returncode == 0, args[0] + ": " + r.stdout + r.stderr
            assert Path(args[2]).stat().st_size > 1000, args[2]
            assert abs(float(run([need("ffprobe"), "-v", "error", "-show_entries", "format=duration",
                                  "-of", "csv=p=0", args[2]]).stdout) - 2.0) < 0.3, args[2]
    print("selftest OK")


if __name__ == "__main__":
    main()
