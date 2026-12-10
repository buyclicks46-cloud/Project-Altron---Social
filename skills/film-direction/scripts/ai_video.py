#!/usr/bin/env python
"""Full AI video (reel_build ai_footage): the film-direction module for this kind.

Its plan is the /reel-director storyboard (.md): each of the 5 scenes is one beat. The shared scripts call this module
whenever the plan they are given is a storyboard, so the commands stay the same as for a Code reel:
  python ai_video.py seed <storyboard.md> [--vo <_vo.json>] [--master-table <file>] --out direction.json
  python direction.py check|sheet <direction.json>        (calls check() below)
  python check_motion.py <reel.mp4> --plan <storyboard.md> (adds model_cut below)
  python ai_video.py --selftest
Read-only on the storyboard and the video.
"""
import hashlib, json, re, subprocess, sys
from pathlib import Path
import numpy as np
import brand_rules
from check_motion import RULES, longest_run, tc

CAMERA = ("push", "pull", "pan", "tilt", "track", "dolly", "crane", "orbit", "zoom", "truck", "arc", "static", "locked")
ENTRANCES = ("match", "dissolve", "fade", "wipe", "cut")   # words of a storyboard Transition line, first one found wins


def _parser():
    """reel-render's own storyboard reader (never a copy): D: phase folder or the flat C: skills folder."""
    here = Path(__file__).resolve()
    for root in here.parents[1:4]:
        for p in (root / "reel-render" / "scripts", root / "1 Booster Phase 1 - Organic Social" / "reel-render" / "scripts"):
            if (p / "parse_storyboard.py").is_file():
                sys.path.insert(0, str(p))
                import parse_storyboard
                return parse_storyboard
    sys.exit("cannot find reel-render/scripts/parse_storyboard.py next to this skill")


def _field(motion, name):
    m = re.search(rf"{name}:\s*(.*?)(?=\s*(?:Camera|Motion|Transition|Vibe):|$)", motion, re.S | re.I)
    return m.group(1).strip(" .") if m else ""


def _word(text, words, default):
    low = text.lower()
    hits = [(low.find(w), w) for w in words if w in low]
    return min(hits)[1] if hits else default


def _sha(s):
    return hashlib.sha1((s["frame1"] + "|" + s["frame2"] + "|" + s["motion"]).encode("utf-8")).hexdigest()[:12]


def scenes(md, table=None):
    """The storyboard's scenes with start and end times, read by reel-render's parser."""
    md = Path(md)
    r = _parser().parse(md.read_text(encoding="utf-8"), Path(table).read_text(encoding="utf-8") if table else None, md.name)
    t, out = 0.0, []
    for s in r["scenes"]:
        out.append(dict(s, start=round(t, 3), end=round(t + s["duration"], 3), camera=_field(s["motion"], "Camera"),
                        moves=_field(s["motion"], "Motion"), transition=_field(s["motion"], "Transition")))
        t += s["duration"]
    return out


def shots(md, video_s=None):
    """Shots in the shape of a presenter plan, for check_motion, review_frames and brand rules. A scene's Transition line
    is how the NEXT scene enters. Time the edit adds after the last scene (pro-edit's end card) becomes one 'end' shot."""
    sc = scenes(md)
    out = [dict(start=s["start"], end=s["end"], tr="cut" if i == 0 else _word(sc[i - 1]["transition"], ENTRANCES, "cut"),
                bg=dict(kind="ai_scene")) for i, s in enumerate(sc)]
    if out and video_s and video_s - out[-1]["end"] > 0.5:
        out.append(dict(start=out[-1]["end"], end=round(video_s, 3), tr=_word(sc[-1]["transition"], ENTRANCES, "cut"), bg=dict(kind="end")))
    return out


def seed(md, vo=None, table=None):
    md = Path(md)
    vo = Path(vo) if vo else md.with_name(md.stem + "_vo.json")
    lines = {s["scene"]: s.get("vo_en", "") for s in json.loads(vo.read_text(encoding="utf-8"))["scenes"]} if vo.is_file() else {}
    beats = []
    for i, s in enumerate(scenes(md, table)):
        enter = shots(md)[i]["tr"]
        beats.append(dict(n=i + 1, start=s["start"], end=s["end"], line=lines.get(s["scene"]) or s.get("vo_en", ""), build="ai_scene", source="",
                          hero="", hero_at="full", enter=enter, hold=dict(type=_word(s["camera"], CAMERA, "none"), amount="", dir="", what=s["moves"]),
                          carries="", start_frame=s["frame1"], end_frame=s["frame2"], camera=s["camera"],
                          transition=s["transition"], sb=_sha(s), mascot=dict(side="none", pose="none")))
    return dict(post_id=md.parent.name if md.parent.name.startswith(("reel", "fl-", "manual")) else md.stem, kind="ai_video", plan=str(md), beats=beats)


def carried(b):
    return str(b.get("carries", "")).strip().lower() not in ("", "none")


def check(dr, plan=None):
    """Plan-time rules for a Full AI video direction sheet (before any paid render)."""
    brand = brand_rules.load(plan) if plan else []
    r = brand_rules.loosened(json.loads(RULES.read_text(encoding="utf-8")), brand)
    k, d, B, out = r["kinds"]["ai_video"], r["direction"], dr["beats"], []

    def missing(b):
        return [why for why, ok in (("hero missing", bool(str(b.get("hero", "")).strip())),
                                    ("hero is the start-frame prompt copied", str(b.get("hero", "")).strip() != str(b.get("start_frame", "")).strip()),
                                    ("carries missing (write what carries from the previous scene's end frame, or none)", b["n"] == 1 or bool(str(b.get("carries", "")).strip())),
                                    ("no spoken line (pass --vo <_vo.json> or --master-table)", bool(str(b.get("line", "")).strip())),
                                    ("storyboard has no Camera", bool(str(b.get("camera", "")).strip())),
                                    ("storyboard has no Motion", bool(str((b.get("hold") or {}).get("what", "")).strip())),
                                    ("storyboard has no Transition", bool(str(b.get("transition", "")).strip()))) if not ok]
    bad = [f"beat {b['n']}: " + ", ".join(m) for b in B if (m := missing(b))]
    out.append(dict(rule="complete", ok=not bad, measured=f"{len(bad)} of {len(B)} beats incomplete", evidence=bad[:8]))

    sl = k["scene_length"]
    wrong = [f"scene {b['n']} is {b['end'] - b['start']:.1f} s" for b in B if not sl["min_s"] - 1e-6 <= b["end"] - b["start"] <= sl["max_s"] + 1e-6]
    out.append(dict(rule="scene_length", ok=len(B) == sl["scenes"] and not wrong,
                    measured=f"{len(B)} scenes (want {sl['scenes']}), each {sl['min_s']} to {sl['max_s']} s", evidence=wrong))

    h = k["scene_carry"]   # not "handoff": check_motion reads that name as the Code after-render rule
    n = sum(1 for b in B[1:] if carried(b))
    out.append(dict(rule="handoff", ok=n >= h["min_carries"], measured=f"{n} of {len(B) - 1} scene changes carry something from the previous scene (want {h['min_carries']} or more)",
                    evidence=[f"beat {b['n']}: carries none" for b in B[1:] if not carried(b)] if n < h["min_carries"] else []))

    cam = [(b.get("hold") or {}).get("type") for b in B]
    n, at = longest_run(cam, lambda a, b: a == b)
    out.append(dict(rule="same_action_run", ok=n <= d["max_run_same"], measured=f"longest run of scenes with the same camera move: {n}",
                    evidence=[f"beats {at + 1} to {at + n}: {cam[at]}"] if n > d["max_run_same"] else []))

    if plan:
        sc = scenes(plan)
        off = [f"beat {b['n']}: sheet {tc(b['start'])} to {tc(b['end'])}, storyboard {tc(s['start'])} to {tc(s['end'])}" for b, s in zip(B, sc)
               if abs(b["start"] - s["start"]) > .01 or abs(b["end"] - s["end"]) > .01]
        changed = [f"beat {b['n']}: the storyboard scene changed after the sheet was written (seed again or update this beat)" for b, s in zip(B, sc) if b.get("sb") != _sha(s)]
        out.append(dict(rule="matches_plan", ok=len(sc) == len(B) and not off and not changed,
                        measured=f"direction has {len(B)} beats, storyboard has {len(sc)} scenes", evidence=(off + changed)[:8]))
        out += brand_rules.measure(brand, shots(plan))
    return out


def blocks(frame):
    """48x27 colour frame -> 8x9 colour blocks."""
    return frame.reshape(8, 6, 9, 3, 3).mean(axis=(1, 3))


def jumps(small, cuts, ends, fps, m):
    """[(time, share)] for picture jumps inside a scene: a hard change far from every planned scene change, that replaces
    a large share of the picture (an AI model's own cut), not fast action on a picture that stays (a stamp falling)."""
    found = []
    for c in cuts:
        if any(abs(c - e) <= m["min_away_s"] for e in ends):
            continue
        i = int(round(c * fps))
        a, b = blocks(small[max(0, i - 3)]), blocks(small[min(len(small) - 1, i + 2)])
        share = float((np.abs(a - b).mean(axis=2) > m["block_change"]).mean())
        if share >= m["min_share"]:
            found.append((c, share))
    return found


def render_checks(video, fps, shots_, rules, cuts, offset):
    m = rules["kinds"]["ai_video"]["model_cut"]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", "scale=27:48", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    small = np.frombuffer(raw, np.uint8).reshape(-1, 48, 27, 3).astype(np.float32)
    ends = [s["end"] + offset for s in shots_[:-1]]
    found = jumps(small, cuts, ends, fps, m)
    where = lambda t: next((i + 1 for i, s in enumerate(shots_) if s["start"] + offset <= t < s["end"] + offset), len(shots_))
    return [dict(rule="model_cut", ok=len(found) <= m["max"], measured=f"{len(found)} picture jumps inside a scene that the storyboard did not plan",
                 evidence=[f"{tc(t)} in scene {where(t)}: {s:.0%} of the picture changed" for t, s in found[:8]])]


def selftest():
    import tempfile
    sc = lambda n, d, cam, tr: (f"Scene {n} thumbnail row — {d}s | beat | Hook: Frame 1 (START) shows a passport on a desk {n}. "
                                f"Frame 2 (END) shows the same passport stamped {n}. Motion Prompt column: Camera: {cam}. Motion: the stamp drops. "
                                f"Transition: {tr}. Vibe: worry.\n\n")
    text = sc(1, 4, "slow push-in", "match cut to paper") + "".join(sc(i, 6, "slow pan", "soft dissolve") for i in range(2, 6))
    with tempfile.TemporaryDirectory() as t:
        md = Path(t) / "reel-01" / "reel_reel-01_20261208.md"
        md.parent.mkdir()
        md.write_text(text, encoding="utf-8")
        (md.parent / "reel_reel-01_20261208_vo.json").write_text(json.dumps({"scenes": [{"scene": i, "vo_en": f"line {i}"} for i in range(1, 6)]}), encoding="utf-8")
        dr = seed(md)
        assert [b["enter"] for b in dr["beats"]] == ["cut", "match", "dissolve", "dissolve", "dissolve"], dr["beats"]
        assert [s["tr"] for s in shots(md, 32.0)][-1] == "dissolve" and shots(md, 32.0)[-1]["bg"]["kind"] == "end" and len(shots(md, 28.2)) == 5
        res = lambda: {r["rule"]: r for r in check(dr, str(md))}
        assert not res()["complete"]["ok"] and res()["matches_plan"]["ok"]
        for b in dr["beats"]:
            b.update(hero=f"the passport {b['n']}", carries="the passport" if b["n"] in (2, 3) else "none")
        assert res()["complete"]["ok"] and res()["handoff"]["ok"] and not res()["same_action_run"]["ok"]   # 4 pans in a row
        dr["beats"][2]["carries"] = "none"
        assert not res()["handoff"]["ok"]
        md.write_text(text.replace("6s", "9s", 1), encoding="utf-8")
        assert not res()["matches_plan"]["ok"] and not check(seed(md), str(md))[1]["ok"]   # a 9 s scene
    m = dict(min_away_s=0.35, block_change=25, min_share=0.4)
    small = np.zeros((90, 48, 27, 3), np.float32)
    small[30:] = 200                      # the whole picture changes at frame 30 (1.0 s): a model cut
    small[60:, :10] = 0                   # a small part changes at frame 60 (2.0 s): action
    assert [round(x, 1) for x, _ in jumps(small, [1.0, 2.0], [], 30, m)] == [1.0]
    assert jumps(small, [1.0], [1.1], 30, m) == []   # at a planned scene change: not a jump
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    elif len(sys.argv) >= 3 and sys.argv[1] == "seed":
        args = sys.argv[2:]
        opt = lambda k: args[args.index(k) + 1] if k in args else None
        Path(opt("--out")).write_text(json.dumps(seed(args[0], opt("--vo"), opt("--master-table")), indent=1, ensure_ascii=False), encoding="utf-8")
        print("wrote", opt("--out"))
    else:
        sys.exit(__doc__)
