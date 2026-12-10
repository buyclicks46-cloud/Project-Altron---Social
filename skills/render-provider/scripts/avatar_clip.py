"""AI presenter clip for talking-head-render reels: one face + the reel's own voice file -> one talking clip.
The platform call itself is made by Claude through the connector (providers.md, "HeyGen"); this script is the guard around it:
consent, approved seconds, daily cap, never paying twice, and the check on the clip that comes back. It spends nothing.

  python avatar_clip.py presenter <ws> --name N --avatar-id ID --kind stock|invented|real_person
         real_person also needs the person's answers: --owner --relationship --uses --confirmed-by (saved as consent.json)
  python avatar_clip.py gate <ws> <post_id> --voice <voice file> --lang en|ta|.. [--approved-seconds N] [--not-found]
         GO (exit 0) = make the one call now, with the printed title. Exit 2 = blocked, 3 = needs the owner's yes, 4 = may already be paid for
  python avatar_clip.py submitted <ws> <post_id> --voice <voice file> --video-id ID      right after the call returns, before polling
  python avatar_clip.py finish <ws> <post_id> --voice <voice file> --clip <downloaded.mp4> --out <presenter.mp4>
  python avatar_clip.py lipsync <ws> <lang> pass|fail                                    what the owner said after watching a clip
  python avatar_clip.py selftest                                                         no network, needs ffmpeg

Approved seconds are the total for the post: a fast-lane post carries them in its file (spend_approved.avatar_seconds, from the form's
cost tick); any other post passes --approved-seconds only after the owner's yes to the approval card. A second take needs more seconds.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

for _skill, _mod in (("brand-connect", "providers_config"), ("harness-layer", "gateway")):
    for _p in (Path(__file__).resolve().parents[2] / _skill / "scripts", Path(__file__).resolve().parents[3] / "0 Pillars" / _skill / "scripts"):
        if (_p / f"{_mod}.py").exists():
            sys.path.insert(0, str(_p))
            break
    else:
        sys.exit(f"blocked: the {_skill} skill is not installed. Run /sync-skills.")
import gateway as gw  # noqa: E402
from providers_config import avatar_problem, load_section, save_section  # noqa: E402

W, H = 1080, 1920


def die(code, msg):
    print(msg)
    sys.exit(code)


def probe(f):
    """(seconds, width, height); width and height are 0 for a sound file."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height", "-of", "json", str(f)],
                       capture_output=True, text=True)
    try:
        d = json.loads(r.stdout)
        v = next((s for s in d["streams"] if s["codec_type"] == "video"), {})
        return float(d["format"]["duration"]), v.get("width", 0), v.get("height", 0)
    except (ValueError, KeyError):
        die(2, f"blocked: cannot read {f}: {r.stderr.strip()[:200]}")


def sha(f):
    return hashlib.sha1(Path(f).read_bytes()).hexdigest()


def state_file(ws, post):
    return ws / "_system" / "render" / f"avatar_{post}" / "state.json"


def load_state(ws, post):
    f = state_file(ws, post)
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {"post_id": post, "jobs": []}   # unreadable = stop, never start afresh


def save_state(ws, st):
    f = state_file(ws, st["post_id"])
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(st, indent=1, ensure_ascii=False), encoding="utf-8")


def approved_seconds(ws, post, given):
    if given is not None:
        return given
    f = ws / "02-content-plan" / "fastlane" / f"{post}.json"
    if not f.is_file():
        return 0
    return float((json.loads(f.read_text(encoding="utf-8")).get("spend_approved") or {}).get("avatar_seconds") or 0)


def cmd_presenter(ws, a):
    slug = re.sub(r"[^a-z0-9]+", "-", a.name.lower()).strip("-") or "presenter"
    pr = {"name": a.name, "avatar_id": a.avatar_id, "kind": a.kind, "saved": date.today().isoformat()}
    if a.kind == "real_person":
        c = {"owner": a.owner, "relationship": a.relationship, "permitted_uses": a.uses, "confirmed_by": a.confirmed_by}
        missing = [k for k, v in c.items() if not (v or "").strip()]
        if missing:
            die(2, f"blocked: consent details missing: {', '.join(missing)}. Ask once: whose face is it, how are they connected to the "
                   "client, did they agree to an AI copy of it, and for what uses. Then re-run with those answers.")
        pr["consent"] = f"_system/avatar/{slug}/consent.json"
        f = ws / pr["consent"]
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({**c, "confirmed_on": date.today().isoformat(), "avatar_id": a.avatar_id, "scope": "this face only"},
                                indent=1, ensure_ascii=False), encoding="utf-8")
    old = load_section(ws, "avatar")[0] or {}
    same = (old.get("presenter") or {}).get("avatar_id") == a.avatar_id
    save_section(ws, "avatar", {**old, "provider": a.provider, "access": "mcp", "presenter": pr, "lipsync": old.get("lipsync", {}) if same else {}})
    print(f"saved presenter {a.name} ({a.kind})" + (f", consent in {pr['consent']}" if "consent" in pr else ""))


def cmd_gate(ws, a):
    bad = avatar_problem(ws)
    if bad:
        die(2, f"blocked: {bad}")
    av = load_section(ws, "avatar")[0]
    lips = (av.get("lipsync") or {}).get(a.lang)
    if lips == "fail":
        die(2, f"blocked: the owner said this presenter's lips do not match in '{a.lang}'. Use another mode, presenter or language.")
    secs, key, st = round(probe(a.voice)[0], 1), sha(a.voice), load_state(ws, a.post_id)
    title = f"{a.post_id}-{key[:8]}"
    for j in st["jobs"]:
        if j["voice_sha1"] == key and j.get("video_id"):
            die(4, f"ALREADY PAID: this voice was sent as video {j['video_id']}. Poll that id and finish it; never send it again.")
        if not j.get("video_id") and not a.not_found:
            die(4, f"CHECK FIRST: a call titled {j['title']} may have gone out without its id being saved. Look for that title in the platform's "
                   "video list. Found: run 'submitted' with its id. Not there: run gate again with --not-found.")
    used = sum(j["seconds"] for j in st["jobs"] if j.get("video_id"))
    ok = approved_seconds(ws, a.post_id, a.approved_seconds)
    if used + secs > ok + 0.5:
        die(3, f"NEEDS_APPROVAL: this clip is {secs} s, {used} s already made for {a.post_id}, the owner approved {ok} s in total. "
               "Show the approval card (providers.md, HeyGen) and wait for a yes.")
    try:
        gw.check_pause(ws)
        gw.check_cap(ws, "avatar")
    except gw.Stop as e:
        die(3, str(e))
    st["jobs"] = [j for j in st["jobs"] if j.get("video_id")] + [{"title": title, "voice_sha1": key, "seconds": secs, "lang": a.lang, "video_id": None}]
    save_state(ws, st)
    pr = av["presenter"]
    print(f"GO: one clip, {secs} s, presenter {pr['name']}, avatar_id {pr['avatar_id']}, title {title}")
    if lips != "pass":
        print(f"TEST CLIP: '{a.lang}' lips are not checked for this presenter. The owner watches the mouth before any client sees it.")


def cmd_submitted(ws, a):
    st, key = load_state(ws, a.post_id), sha(a.voice)
    j = next((x for x in st["jobs"] if x["voice_sha1"] == key), None)
    if not j:
        die(2, "blocked: this voice never passed the gate")
    if j.get("video_id") not in (None, a.video_id):
        die(2, f"blocked: this voice is already recorded as video {j['video_id']}")
    if not j.get("video_id"):
        j.update(video_id=a.video_id, sent=date.today().isoformat())
        save_state(ws, st)
        gw._bump(ws, "avatar")
        gw.log_call(ws, "avatar_clip", (load_section(ws, "avatar")[0] or {}).get("provider"), "avatar", "avatar", "OK", reason=f"{a.post_id} {j['seconds']} s")
    print(f"recorded {a.video_id}. Poll it every 30 s.")


def cmd_finish(ws, a):
    vs, (cs, w, h) = probe(a.voice)[0], probe(a.clip)
    st = load_state(ws, a.post_id)
    if not any(j["voice_sha1"] == sha(a.voice) and j.get("video_id") for j in st["jobs"]):
        die(2, "blocked: no sent clip is recorded for this voice")
    if not w or abs(w / h - W / H) > 0.01:
        die(3, f"WRONG SHAPE: the clip is {w}x{h}, a reel is 9:16. Nothing was cropped. Show the owner; a new take is a new approval.")
    if abs(cs - vs) > 0.5:
        die(3, f"WRONG LENGTH: the clip is {cs:.1f} s, the voice is {vs:.1f} s, so the lips would drift. Nothing was written.")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    # the brand's own voice file goes back in, so the platform's re-encoded sound never reaches the reel
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(a.clip), "-i", str(a.voice), "-map", "0:v:0", "-map", "1:a:0",
                        "-vf", f"scale={W}:{H},fps=30,setsar=1", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest", str(a.out)], capture_output=True, text=True)
    if r.returncode:
        die(2, f"ffmpeg failed: {r.stderr.strip()[:300]}")
    print(f"wrote {a.out} ({min(cs, vs):.1f} s, {W}x{H}" + (f"; enlarged from {w}x{h}, so it is a little soft)" if w < W else ")"))


def cmd_lipsync(ws, a):
    av = load_section(ws, "avatar")[0] or die(2, "blocked: no AI presenter saved for this brand yet")
    av.setdefault("lipsync", {})[a.lang] = a.result
    save_section(ws, "avatar", av)
    print(f"lips in '{a.lang}': {a.result}")


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest="cmd", required=True)
    s.add_parser("selftest")
    c = {n: s.add_parser(n) for n in ("presenter", "gate", "submitted", "finish", "lipsync")}
    for p in c.values():
        p.add_argument("ws")
    for n in ("gate", "submitted", "finish"):
        c[n].add_argument("post_id")
        c[n].add_argument("--voice", required=True)
    for f in ("--name", "--avatar-id"):
        c["presenter"].add_argument(f, required=True)
    c["presenter"].add_argument("--kind", required=True, choices=["stock", "invented", "real_person"])
    c["presenter"].add_argument("--provider", default="heygen")
    for f in ("--owner", "--relationship", "--uses", "--confirmed-by"):
        c["presenter"].add_argument(f)
    c["gate"].add_argument("--lang", required=True)
    c["gate"].add_argument("--approved-seconds", type=float)
    c["gate"].add_argument("--not-found", action="store_true")
    c["submitted"].add_argument("--video-id", required=True)
    c["finish"].add_argument("--clip", required=True)
    c["finish"].add_argument("--out", required=True)
    c["lipsync"].add_argument("lang")
    c["lipsync"].add_argument("result", choices=["pass", "fail"])
    return ap


def run(argv):
    a = build_parser().parse_args(argv)
    if a.cmd == "selftest":
        return selftest()
    ws = Path(a.ws).resolve()
    if not (ws / "_system").is_dir():
        die(2, f"not a client folder: {ws}")
    for f in ("voice", "clip"):
        if getattr(a, f, None) and not Path(getattr(a, f)).is_file():
            die(2, f"blocked: file not found: {getattr(a, f)}")
    globals()[f"cmd_{a.cmd}"](ws, a)


def selftest():
    import contextlib
    import io
    import tempfile

    def t(want, has, *argv):
        out, code = io.StringIO(), 0
        with contextlib.redirect_stdout(out):
            try:
                run([str(x) for x in argv])
            except SystemExit as e:
                code = e.code or 0
        assert code == want and has in out.getvalue(), (argv, code, out.getvalue())

    def ff(*args):
        subprocess.run(["ffmpeg", "-y", "-v", "error", *map(str, args)], check=True)

    with tempfile.TemporaryDirectory() as d:
        ws = Path(d) / "c"
        (ws / "_system").mkdir(parents=True)
        fl = ws / "02-content-plan" / "fastlane"
        fl.mkdir(parents=True)
        v, v2, good, wide, short = (Path(d) / n for n in ("v.wav", "v2.wav", "good.mp4", "wide.mp4", "short.mp4"))
        ff("-f", "lavfi", "-i", "sine=440:duration=3", v)
        ff("-f", "lavfi", "-i", "sine=660:duration=3", v2)
        for f, size, n in ((good, "720x1280", 3), (wide, "1280x720", 3), (short, "720x1280", 1)):
            ff("-f", "lavfi", "-i", f"testsrc=size={size}:rate=25:duration={n}", "-pix_fmt", "yuv420p", f)
        gate = ("gate", ws, "p1", "--voice", v, "--lang", "ta")
        t(2, "no AI presenter", *gate)
        t(2, "consent details missing", "presenter", ws, "--name", "R K", "--avatar-id", "a1", "--kind", "real_person", "--owner", "R K")
        t(2, "no AI presenter", *gate)                                             # a refused presenter saves nothing
        t(0, "consent in", "presenter", ws, "--name", "R K", "--avatar-id", "a1", "--kind", "real_person", "--owner", "R K",
          "--relationship", "founder", "--uses", "brand reels", "--confirmed-by", "R K")
        (ws / "_system" / "avatar" / "r-k" / "consent.json").unlink()
        t(2, "no complete consent", *gate, "--approved-seconds", 10)               # consent withdrawn = blocked again
        t(0, "saved presenter", "presenter", ws, "--name", "Stock", "--avatar-id", "s1", "--kind", "stock")
        t(3, "NEEDS_APPROVAL", *gate)                                              # no yes from the owner
        t(3, "no usable money cap", *gate, "--approved-seconds", 10)
        (ws / "_system" / "routine.json").write_text(json.dumps({"slug": "c", "brand_name": "C", "counts": {}, "approvals": {}, "caps": {"max_jobs": {"avatar": 1}}}))
        t(0, "TEST CLIP", *gate, "--approved-seconds", 4)
        t(4, "CHECK FIRST", *gate, "--approved-seconds", 4)                        # sent or not? look before paying again
        t(0, "GO:", *gate, "--approved-seconds", 4, "--not-found")
        t(2, "no sent clip", "finish", ws, "p1", "--voice", v, "--clip", good, "--out", Path(d) / "o.mp4")
        t(0, "recorded", "submitted", ws, "p1", "--voice", v, "--video-id", "vid1")
        t(4, "ALREADY PAID", *gate, "--approved-seconds", 99, "--not-found")
        t(2, "already recorded", "submitted", ws, "p1", "--voice", v, "--video-id", "vid2")
        second = ("gate", ws, "p1", "--voice", v2, "--lang", "ta")
        t(3, "already made", *second, "--approved-seconds", 4)                     # a second take needs its own yes
        t(3, "cap is 1", *second, "--approved-seconds", 8)
        (fl / "p1.json").write_text(json.dumps({"spend_approved": {"avatar_seconds": 8}}))
        t(3, "cap is 1", *second)                                                  # the fast-lane form's approval is read
        t(3, "WRONG SHAPE", "finish", ws, "p1", "--voice", v, "--clip", wide, "--out", Path(d) / "o.mp4")
        t(3, "WRONG LENGTH", "finish", ws, "p1", "--voice", v, "--clip", short, "--out", Path(d) / "o.mp4")
        t(0, "enlarged from 720x1280", "finish", ws, "p1", "--voice", v, "--clip", good, "--out", Path(d) / "o.mp4")
        s, w, h = probe(Path(d) / "o.mp4")
        assert (w, h) == (W, H) and abs(s - 3) < 0.2
        t(0, "fail", "lipsync", ws, "ta", "fail")
        t(2, "do not match", *second, "--approved-seconds", 99)
    print("avatar_clip selftest OK")


if __name__ == "__main__":
    run(sys.argv[1:])
