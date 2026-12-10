"""Reel modes v2 (owner, 2026-11-23; design: docs/reel-modes-v2.md). The one place that knows the four mode names and the old numbers.
Scripts in other skills find it the same way they find eligoo_secrets.py:
    for p in (HERE.parents[2] / "conductor" / "scripts", HERE.parents[3] / "0 Pillars" / "conductor" / "scripts"): ...
    from reel_modes import MODES, norm, norm_list, mode_block
Old numbers (1.1, 1.2, 2.1, 2.2) are still read, never written: 2.1 and 2.2 both become talking-head-footage (2.1 = split layout).
python reel_modes.py  -> self-test · python reel_modes.py menu  -> the menu to show people (Real / Render, owner 2026-12-03)
python reel_modes.py groups <client folder> [--sorted]  -> the four style groups: how many example videos each has and what to tell the user

Two layers: MAIN + TYPES are what people see and pick; MODES are the stored names scripts and files use. A picked type is stored as
`reel_mode` plus, where it has one, `reel_build` (code | code_ai | ai_footage) or `talking_look` (premium). 3D was removed as a
choice on 2026-12-03 (no reference reel was 3D); an old post that says 3d is read as code, the engine that built it."""

import json
import re
import sys
from pathlib import Path

MODES = {
    "brand-video-render": {"name": "Brand video, render mode", "talking": False, "rendered": True,
                           "line": "Full screen, no person talking; every shot made by computer (code, code with AI scenes, or all AI video)."},
    "brand-video-footage": {"name": "Brand video, raw footage", "talking": False, "rendered": False,
                            "line": "Full screen, no person talking; the client's own camera clips with a voiceover."},
    "talking-head-render": {"name": "Talking head, render mode", "talking": True, "rendered": True,
                            "line": "A presenter made by an AI avatar tool (HeyGen or similar), speaking the brand's voice."},
    "talking-head-footage": {"name": "Talking head, real footage", "talking": True, "rendered": False,
                             "line": "A real person filmed on camera; each beat shows them split screen or full screen."},
}
ORDER = list(MODES)
MAIN = {
    "real": {"name": "Real", "line": "Filmed with a camera: real people, places or products. Someone has to film. Best when trust matters most."},
    "render": {"name": "Render", "line": "Made by computer: nobody films. Best for explaining, news, tools and fast turnaround."},
}
TYPES = {   # the order shown; "fields" is what the pick writes into the post
    "brand-footage": {"main": "real", "name": "Brand footage", "fields": {"reel_mode": "brand-video-footage"},
                      "line": "Your own clips with a voiceover; nobody talks to the camera."},
    "talking-head": {"main": "real", "name": "Talking head", "fields": {"reel_mode": "talking-head-footage"},
                     "line": "A person talks to the camera, full screen or split screen, chosen shot by shot."},
    "talking-head-premium": {"main": "real", "name": "Talking head Premium", "fields": {"reel_mode": "talking-head-footage", "talking_look": "premium"},
                             "line": "The same, with big words behind the speaker and smoother camera moves."},
    "code": {"main": "render", "name": "Code", "fields": {"reel_mode": "brand-video-render", "reel_build": "code"},
             "line": "Brand cards, real pages, photos, clips and the mascot's poses, animated. The usual choice."},
    "code-ai": {"main": "render", "name": "Code + AI scenes", "fields": {"reel_mode": "brand-video-render", "reel_build": "code_ai"},
                "line": "A Code reel with 2 to 4 short moving scenes made by AI from the brand's own pictures. Each scene costs money."},
    "ai-video": {"main": "render", "name": "Full AI video", "fields": {"reel_mode": "brand-video-render", "reel_build": "ai_footage"},
                 "line": "Every scene is AI video; always 28 seconds. Every scene is a paid clip."},
    "ai-presenter": {"main": "render", "name": "AI presenter", "fields": {"reel_mode": "talking-head-render"},
                     "line": "A person made by AI speaks your brand voice. One paid clip per reel."},
}
BUILDS = ("code", "code_ai", "ai_footage")   # reel_build values of brand-video-render
# The four groups an uploaded example video is sorted into (owner, 2026-12-03). One group's videos teach every kind it serves: a talking
# video teaches the filmed speaker and the AI presenter alike. Full AI video needs no example videos: it follows the storyboard skill's own guides.
GROUPS = {
    "brand-footage": {"name": "Brand footage", "modes": ("brand-video-footage",), "types": ("brand-footage",),
                      "send": "videos cut from real clips of a place, product or people, with a voiceover and nobody talking to the camera"},
    "code": {"name": "Code", "modes": ("brand-video-render",), "types": ("code", "code-ai"),
             "send": "videos made of cards, screens, photos, text or a mascot, with nobody on camera"},
    "talking": {"name": "Talking", "modes": ("talking-head-footage", "talking-head-render"), "types": ("talking-head", "talking-head-premium", "ai-presenter"),
                "send": "videos where a person talks to the camera, filmed or AI-made, full screen or split screen"},
    "full-ai": {"name": "Full AI", "modes": (), "types": ("ai-video",), "send": None},
}
ENOUGH = 4   # example videos a group needs to count as learned; fewer = tell the user, never stop them
OLD = {"1.1": "brand-video-render", "1.2": "brand-video-footage", "2.1": "talking-head-footage", "2.2": "talking-head-footage"}
OLD_LAYOUT = {"2.1": "split", "2.2": "full"}
SIBLING = {"brand-video-render": "brand-video-footage", "brand-video-footage": "brand-video-render",
           "talking-head-render": "talking-head-footage", "talking-head-footage": "talking-head-render"}   # share a rhythm
GROUP_B = ("grade", "transition", "overlay", "vfx")   # layers 2-5: real footage only (owner, 2026-11-23)


def norm(m):
    """Old number or new name -> new name. None/'' -> None. Anything else unknown -> ValueError (never guessed)."""
    if m in (None, ""):
        return None
    s = str(m).strip()
    s = OLD.get(s, s)
    if s not in MODES:
        raise ValueError(f"unknown reel mode {m!r}: use one of {ORDER} (old numbers 1.1, 1.2, 2.1, 2.2 are read too)")
    return s


def norm_list(ms):
    """A fits_modes list in the new names, in the standard order, no repeats. An AI presenter is a speaker on screen, so whatever
    fits a filmed speaker fits it too (2026-12-03: without this a brand with only filmed-speaker reels had no scene types for it)."""
    got = {norm(m) for m in (ms or [])}
    if "talking-head-footage" in got:
        got.add("talking-head-render")
    return [m for m in ORDER if m in got]


def layout_of(m):
    """'split' or 'full' for an old talking number, else None (new names carry layout per beat, not per mode)."""
    return OLD_LAYOUT.get(str(m).strip()) if m is not None else None


def group_b_allowed(m):
    """Grade, transition, overlay, VFX: only when real camera footage is on screen."""
    return not MODES[norm(m)]["rendered"]


def norm_build(b):
    """reel_build in any form ever written ('option 2: built in code ...', 'code (borrowed look)', '3d') -> code | code_ai | ai_footage.
    None/'' -> None. Anything else -> ValueError."""
    if b in (None, ""):
        return None
    s = str(b).strip().lower()
    for key, starts in (("code_ai", ("code_ai", "code-ai", "code + ai")), ("ai_footage", ("ai_footage", "ai footage", "ai-video", "full ai", "option 1", "1")),
                        ("code", ("code", "3d", "full 3d", "option 2", "option 3", "2", "3"))):
        if s.startswith(starts):
            return key
    raise ValueError(f"unknown reel_build {b!r}: use one of {BUILDS}")


def type_of(m, build=None, look=None):
    """The menu type of a post. None when there is no mode, or a brand-video-render post has no reel_build yet (never guessed)."""
    m = norm(m)
    want = {"reel_mode": m}
    if m == "brand-video-render":
        want["reel_build"] = norm_build(build)
    elif m == "talking-head-footage" and str(look or "").lower() == "premium":
        want["talking_look"] = "premium"
    return next((k for k, t in TYPES.items() if t["fields"] == want), None)


def label(m, build=None, look=None):
    """What people see: 'Render · Code'."""
    if not norm(m):
        return "—"
    t = TYPES.get(type_of(m, build, look))
    return f"{MAIN[t['main']]['name']} · {t['name']}" if t else "Render · kind not chosen yet"


def menu():
    """The whole menu as text: the one wording every form uses."""
    return "\n".join(f"{g['name']}: {g['line']}\n" + "\n".join(f"  - {t['name']}: {t['line']}" for t in TYPES.values() if t["main"] == k) for k, g in MAIN.items())


def group_of(mode, build=None):
    """The style group of one sorted example video. None: no mode yet, or a mostly-3D video (3D is not a kind we offer)."""
    m = norm(mode)
    if not m or (m == "brand-video-render" and re.match(r"(full )?3d", str(build or "").strip().lower())):
        return None
    if m == "brand-video-render" and norm_build(build) == "ai_footage":
        return "full-ai"
    return next(k for k, g in GROUPS.items() if m in g["modes"])


def group_counts(rows):
    """{"01": {"mode": .., "build": .., "why": ..}} -> videos per group. A video marked duplicate is not counted."""
    got = [group_of(v.get("mode"), v.get("build")) for v in rows.values() if "duplicate" not in str(v.get("why", ""))]
    return {k: got.count(k) for k in GROUPS}


def group_lines(counts):
    """What to tell the user, one line per group. Short is a notice, never a stop."""
    out = []
    for k, g in GROUPS.items():
        n, serves = counts.get(k, 0), ", ".join(TYPES[t]["name"] for t in g["types"])
        if g["send"] is None:
            s = "no example videos needed (it follows the built-in guides)"
        elif n >= ENOUGH:
            s = "enough"
        else:
            s = f"SHORT: upload {ENOUGH - n} or more {'other ' if n else ''}{g['send']}; you can go on without them, the edit then borrows from the other groups"
        out.append(f"{g['name']} (for {serves}): {n} video{'' if n == 1 else 's'}, {s}")
    return out


def groups_of_brand(ws, with_sort=False):
    """Counts for a client folder: the catalogued style, plus (with_sort) the videos sorted since."""
    v = Path(ws) / "01-brand" / "style-references" / "video"
    read = lambda p: json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    rows = dict((read(v / "video_style.json").get("modes") or {}).get("by_reel") or {})
    sort = read(v / "_breakdown" / "reel_modes.json")
    for n, row in sort.items():
        if n in rows or with_sort:
            rows[n] = {**rows.get(n, {}), **row}
    return group_counts(rows)


def mode_block(modes, m):
    """A mode's block from video_style.json `modes`, written in new names or (not yet refreshed) in old numbers.
    Old file, talking-head-footage: the full-screen block (2.2) first, then split (2.1)."""
    m = norm(m)
    if not m or not isinstance(modes, dict):
        return {}
    if isinstance(modes.get(m), dict):
        return modes[m]
    for old in ("2.2", "2.1", "1.1", "1.2"):
        if OLD[old] == m and isinstance(modes.get(old), dict):
            return modes[old]
    return {}


def _selftest():
    assert norm("1.1") == "brand-video-render" and norm(2.2) == "talking-head-footage" and norm("talking-head-render") == "talking-head-render"
    assert norm(None) is None and norm("") is None
    try:
        norm("3.1"); raise AssertionError("3.1 accepted")
    except ValueError:
        pass
    assert norm_list(["2.2", "1.1", "2.1"]) == ["brand-video-render", "talking-head-render", "talking-head-footage"]
    assert norm_list(["talking-head-render"]) == ["talking-head-render"] and norm_list(["1.1"]) == ["brand-video-render"]
    assert layout_of("2.1") == "split" and layout_of("2.2") == "full" and layout_of("1.1") is None
    assert not group_b_allowed("1.1") and group_b_allowed("1.2") and not group_b_allowed("talking-head-render") and group_b_allowed("2.1")
    old = {"2.1": {"x": "split"}, "2.2": {"x": "full"}}
    assert mode_block(old, "talking-head-footage") == {"x": "full"} and mode_block({"talking-head-footage": {"x": 1}}, "2.1") == {"x": 1}
    assert mode_block(old, "brand-video-render") == {} and all(SIBLING[SIBLING[m]] == m for m in MODES)
    assert all(type_of(*[t["fields"].get(f) for f in ("reel_mode", "reel_build", "talking_look")]) == k for k, t in TYPES.items())
    assert {t["fields"]["reel_mode"] for t in TYPES.values()} == set(MODES) and all((t["main"] == "render") == MODES[t["fields"]["reel_mode"]]["rendered"] for t in TYPES.values())
    assert [norm_build(x) for x in ("option 2: built in code (presenter_reel.py)", "code (borrowed look)", "code_ai", "3d", "option 1", None)] == ["code", "code", "code_ai", "code", "ai_footage", None]
    assert label("1.1", "code") == "Render · Code" and label("2.1") == "Real · Talking head" and label("2.2", None, "premium") == "Real · Talking head Premium"
    assert label("brand-video-render") == "Render · kind not chosen yet" and label(None) == "—" and "3D" not in menu()
    rows = {"01": {"mode": "2.1"}, "02": {"mode": "talking-head-render"}, "03": {"mode": "1.1", "build": "code_ai"}, "04": {"mode": "1.1"}, "05": {"mode": "1.1", "build": "ai_footage"},
            "06": {"mode": "1.1", "build": "3d"}, "07": {"mode": "1.2"}, "08": {"mode": "1.2", "why": "duplicate of 07"}, "09": {}}
    assert group_counts(rows) == {"brand-footage": 1, "code": 2, "talking": 2, "full-ai": 1}
    assert sorted(t for g in GROUPS.values() for t in g["types"]) == sorted(TYPES)   # every kind belongs to exactly one group
    ln = group_lines({"talking": 4, "code": 3})
    assert "SHORT: upload 4" in ln[0] and "SHORT: upload 1 or more other" in ln[1] and ln[2].endswith("enough") and "no example videos needed" in ln[3]
    print("reel_modes selftest OK")


if __name__ == "__main__":
    if sys.argv[1:] == ["menu"]:
        sys.stdout.reconfigure(encoding="utf-8")
        print(menu())
    elif sys.argv[1:2] == ["groups"] and len(sys.argv) > 2:
        sys.stdout.reconfigure(encoding="utf-8")
        print("\n".join(group_lines(groups_of_brand(sys.argv[2], "--sorted" in sys.argv))))
    else:
        _selftest()
