"""Reel templates: every reference reel /video-style studied becomes a template, so each new reel borrows a different
structure from the brand's own top reels instead of converging on one look (owner, 2026-11-26: "identifiable, not identical").
Same day, after fl-06 v6 (built from a weak reel, R33) lacked engagement: "make a collection of templates from the winners".
So templates are ranked by the reference reel's real engagement (01-brand/style-references/video/reel_engagement.json:
likes + 3 x comments, plays when known), and each reel takes the best-ranked winner not used by the last few reels.

  python reel_templates.py build <workspace>
      -> 01-brand/style-references/video/reel_templates.json, one template per studied reel: opening (scene types in the
         first 3 s), scene sequence, scene mix, ending, measured pacing, plus a look for the code engine (page colour order,
         transition pattern, mascot side, frame order, end page). The look is a rotation seeded by the template id (the
         brand's palette, fonts, logo and mascot never change); the structure and pacing are measured from the reel.
  python reel_templates.py pick <workspace> --mode brand-video-render [--post fl-07] [--record] [--top 4]
      -> the WINNERS: the mode's templates ranked by engagement, the top 4 kept. Takes the highest-ranked winner not used
         by the last 3 reels, so reels rotate through the winners. --record logs it in _system/logs/{slug}-reel-templates.jsonl.
  python reel_templates.py check <new presenter-plan.json> [<previous presenter-plan.json>]
      -> dead space: a shot with no picture (only the mascot and a caption, "beat") fails; text-only cards (headline,
         number, ticklist, end) over a third of the shots fail. Hook: the first shot's design must not be used again in
         the reel (the hook is its own shot, not "just like other shots"). With a previous plan: how alike the two reels
         are; the opening repeating or 50 %+ alike fails. Exit 1 on any failure: plan it again.
         Relaxed for a brand with 01-brand/{slug}-code-mode-default.md (owner 2026-12-02, Eligoo): the hook design may repeat,
         text cards may be up to 40 %, and only a near copy of the last plan (90 %+ alike) fails.
  python reel_templates.py --selftest
"""
import difflib
import json
import random
import statistics as st
import sys
import time
from pathlib import Path

PAGES = ["white", "dark", "orange"]                         # the engine's flat brand pages (pro-edit: 3 primary colours)
TRS = [["cut", "swipe", "cut", "cut", "punch", "cut", "swipe", "cut"],
       ["cut", "cut", "punch", "cut", "swipe", "cut", "cut", "punch"],
       ["swipe", "cut", "cut", "punch", "cut", "cut", "swipe", "cut"],
       ["cut", "punch", "cut", "swipe", "cut", "punch", "cut", "cut"]]
FRAMES = ["split", "card", "phone", "post", "titled", "story", "player", "polaroid", "tv", "widget", "bubble", "window_s"]
OPEN_S = 3.0


def vdir(ws):
    return Path(ws) / "01-brand" / "style-references" / "video"


def reel_mode_of(style):
    out = {}
    for mode, blk in (style.get("modes") or {}).items():
        for n in blk.get("reels", []):
            out[int(n)] = mode
    return out


def look_for(tid):
    r = random.Random(tid)
    pages = PAGES[:]
    r.shuffle(pages)
    frames = FRAMES[:]
    r.shuffle(frames)
    return {"page_order": pages, "transitions": TRS[r.randrange(len(TRS))], "mascot_side": r.choice(["right", "left"]),
            "frame_order": frames, "end_page": r.choice(PAGES), "section_pages": r.sample(PAGES, 3)}


def engagement(vd):
    p = vd / "reel_engagement.json"
    if not p.exists():
        return {}
    out = {}
    for n, e in json.loads(p.read_text(encoding="utf-8")).get("reels", {}).items():
        score = (e.get("likes") or 0) + 3 * (e.get("comments") or 0)
        out[int(n)] = {**e, "score": score or None}
    return out


def build(ws):
    vd = vdir(ws)
    eng = engagement(vd)
    style = json.loads((vd / "video_style.json").read_text(encoding="utf-8"))
    tmap = {a: s["id"] for s in style["scene_types"] for a in s.get("animations", [])}
    modes = reel_mode_of(style)
    out = []
    for f in sorted((vd / "_breakdown").glob("*/shots.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        shots = [s for s in d["shots"] if s["id"] in tmap]
        if len(shots) < 4:
            continue
        dur = d["duration"]
        seq = []
        for s in shots:
            t = tmap[s["id"]]
            if seq and seq[-1]["type"] == t:
                seq[-1]["s"] = round(seq[-1]["s"] + s["dur"], 2)
                seq[-1]["shots"] += 1
            else:
                seq.append({"type": t, "s": round(s["dur"], 2), "shots": 1})
        mix = {}
        for s in shots:
            mix[tmap[s["id"]]] = mix.get(tmap[s["id"]], 0) + s["dur"]
        tot = sum(mix.values()) or 1
        durs = [s["dur"] for s in d["shots"]]
        tid = f"R{d['n']:02d}"
        out.append({"id": tid, "reel": d["n"], "source": d["source"], "mode": modes.get(d["n"]), "duration": dur,
                    "opening": [tmap[s["id"]] for s in shots if s["start"] < OPEN_S],
                    "ending": tmap[shots[-1]["id"]], "sequence": seq,
                    "mix": {k: round(v / tot, 3) for k, v in sorted(mix.items(), key=lambda kv: -kv[1])},
                    "pacing": {"shots": len(d["shots"]), "median_shot_s": round(st.median(durs), 2),
                               "cuts_per_10s": round((len(durs) - 1) / dur * 10, 2), "first_cut_s": round(durs[0], 2)},
                    "engagement": eng.get(d["n"], {}), "look": look_for(tid)})
    doc = {"brand": style.get("brand"), "built": time.strftime("%Y-%m-%d"), "from": "video_style.json + _breakdown/*/shots.json",
           "rule": "winners only: rank by engagement, keep the top 4, take the best one not used by the last 3 reels",
           "templates": out}
    p = vd / "reel_templates.json"
    p.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(out)} templates -> {p}")
    return doc


def log_path(ws, slug):
    return Path(ws) / "_system" / "logs" / f"{slug}-reel-templates.jsonl"


def recent(ws, slug, k):
    p = log_path(ws, slug)
    if not p.exists():
        return []
    rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    return [r["template"] for r in rows][-k:]


def distance(a, b):
    """0 = the same reel structure and look, 1 = nothing alike."""
    mix = sum(min(a["mix"].get(t, 0), b["mix"].get(t, 0)) for t in set(a["mix"]) | set(b["mix"]))
    opening = 1.0 if a["opening"][:1] == b["opening"][:1] else 0.0
    look = sum(a["look"][k] == b["look"][k] for k in ("page_order", "transitions", "mascot_side", "end_page")) / 4
    return round(1 - (0.5 * mix + 0.25 * opening + 0.25 * look), 3)


def eng_score(t):
    return (t.get("engagement") or {}).get("score") or 0


def pick(ws, mode, post=None, record=False, top=4):
    vd = vdir(ws)
    doc = build(ws)   # rebuilt each time: cheap, and picks up new engagement numbers
    style = json.loads((vd / "video_style.json").read_text(encoding="utf-8"))
    slug = (style.get("brand") or Path(ws).name).lower()
    same = ("talking-head-footage", "talking-head-render") if mode.startswith("talking-head") else (mode,)   # one style group (reel_modes.py GROUPS)
    pool = [t for t in doc["templates"] if t["mode"] in same] or doc["templates"]
    ranked = sorted(pool, key=lambda t: -eng_score(t))
    winners = ranked[:top]
    used = recent(ws, slug, top - 1)
    fresh = [t for t in winners if t["id"] not in used]
    chosen = fresh[0] if fresh else min(winners, key=lambda t: used.index(t["id"]) if t["id"] in used else -1)
    print(f"mode {mode}: {len(pool)} templates; winners = top {top} by engagement; recent {used or 'none'}")
    for t in ranked[:top + 3]:
        e = t.get("engagement") or {}
        mark = "PICK" if t is chosen else ("used" if t["id"] in used else ("winner" if t in winners else ""))
        print(f"  {t['id']} score {eng_score(t):>6} (likes {e.get('likes')}, comments {e.get('comments')}, plays {e.get('plays')}) "
              f"open {t['opening'][:2]} median {t['pacing']['median_shot_s']}s {mark}")
    if record:
        p = log_path(ws, slug)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"date": time.strftime("%Y-%m-%d"), "post": post, "mode": mode, "template": chosen["id"],
                                "winners": [t["id"] for t in winners], "skipped_recent": used}) + "\n")
    print(json.dumps({"template": chosen["id"], "source": chosen["source"], "engagement": chosen.get("engagement"),
                      "opening": chosen["opening"], "ending": chosen["ending"],
                      "sequence": [x["type"] for x in chosen["sequence"]], "pacing": chosen["pacing"], "look": chosen["look"]}, indent=1))
    return chosen


def plan_features(p):
    sh = p["shots"]
    f = lambda s: s["bg"].get("frame") or s["bg"]["kind"]
    return {"opening": [(f(s), Path(str(s.get("pose", ""))).name, s["bg"].get("path")) for s in sh[:2]],
            "pages": [s.get("page") for s in sh], "tr": [s.get("tr") for s in sh], "frames": [f(s) for s in sh],
            "poses": [Path(str(s.get("pose", ""))).name for s in sh], "sides": [s.get("side") for s in sh],
            "end": (sh[-1]["bg"]["kind"], sh[-1].get("page"))}


def similarity(a, b):
    fa, fb = plan_features(a), plan_features(b)
    seq = {k: difflib.SequenceMatcher(None, fa[k], fb[k]).ratio() for k in ("pages", "tr", "frames", "poses", "sides")}
    seq["end"] = 1.0 if fa["end"] == fb["end"] else 0.0
    opening_same = any(x == y or (x[2] and x[2] == y[2]) for x, y in zip(fa["opening"], fb["opening"])) or fa["opening"][0][0] == fb["opening"][0][0]
    return round(sum(seq.values()) / len(seq), 3), seq, opening_same


TEXT_ONLY = ("headline", "number", "ticklist", "checklist", "end", "kinetic", "toggle", "progress")


def design(sh):
    return sh["bg"].get("frame") or sh["bg"]["kind"]


def brand_default(p):
    """The brand's own code-mode default file (01-brand/{slug}-code-mode-default.md), found from the plan's workspace; None when there is none.
    Owner 2026-12-02: a brand with such a default is edited in ONE pattern on purpose (Eligoo: talk beats with a big word, full-frame show
    beats), so the checks that force reels to differ are relaxed for it."""
    ws = Path(str(p.get("workspace", "")))
    found = sorted((ws / "01-brand").glob("*-code-mode-default.md")) if (ws / "01-brand").is_dir() else []
    return found[0] if found else None


def own_problems(p, relaxed=False):
    sh = p["shots"]
    bad = []
    dead = [i for i, x in enumerate(sh) if x["bg"]["kind"] == "beat"]
    if dead:
        bad.append(f"dead space: shots {[i + 1 for i in dead]} have no picture (mascot + caption only)")
    txt = sum(1 for x in sh if x["bg"]["kind"] in TEXT_ONLY)
    top = 0.4 if relaxed else 1 / 3           # relaxed: the talk beats (a big word or a number on orange) are part of the pattern
    if txt > len(sh) * top:
        bad.append(f"{txt} of {len(sh)} shots are text-only cards (max {'40 %' if relaxed else 'a third'})")
    if not relaxed and any(design(x) == design(sh[0]) for x in sh[1:]):
        bad.append(f"the hook shot's design ({design(sh[0])}) is used again later: the hook must be its own shot")
    return bad


def check(new, old=None):
    a = json.loads(Path(new).read_text(encoding="utf-8"))
    rf = brand_default(a)
    bad = own_problems(a, bool(rf))
    if rf:
        print(f"relaxed: {rf.name} is this brand's default pattern (hook design may repeat, text cards up to 40 %, only a near copy of the last reel fails)")
    for x in bad:
        print("  -", x)
    if old:
        b = json.loads(Path(old).read_text(encoding="utf-8"))
        total, parts, op = similarity(a, b)
        for k, v in parts.items():
            print(f"  {k:6s} {v:.2f}")
        print(f"alike {total:.0%}; opening repeats: {'yes' if op else 'no'}")
        if (not rf and (op or total >= 0.5)) or (rf and total >= 0.9):
            bad.append("too close to the previous reel" if not rf else "a near copy of the previous reel's plan (90 %+ alike): plan it fresh")
    print("FAIL: plan it again" if bad else "PASS")
    return 1 if bad else 0


def selftest():
    a = {"mix": {"x": 1.0}, "opening": ["x"], "look": look_for("R01")}
    assert distance(a, a) == 0.0
    b = {"mix": {"y": 1.0}, "opening": ["y"], "look": look_for("R02")}
    assert distance(a, b) > 0.5
    s = lambda pg, fr, pose: {"page": pg, "tr": "cut", "side": "right", "pose": pose, "bg": {"kind": "clip", "frame": fr, "path": None}}
    p1 = {"shots": [s("white", "story", "a.png"), s("dark", "titled", "b.png"), s("orange", "end", "c.png")]}
    p2 = {"shots": [s("orange", "phone", "x.png"), s("white", "tv", "y.png"), s("dark", "card", "z.png")]}
    assert similarity(p1, p1)[0] == 1.0 and similarity(p1, p1)[2]
    assert similarity(p1, p2)[0] < 0.6 and not similarity(p1, p2)[2]
    assert look_for("R05") == look_for("R05")
    beat = {"shots": [s("white", "story", "a.png"), {"page": "dark", "tr": "cut", "side": "right", "pose": "b.png", "bg": {"kind": "beat"}}]}
    assert any("dead space" in x for x in own_problems(beat))
    assert any("hook" in x for x in own_problems({"shots": [s("w", "story", "a"), s("d", "story", "b"), s("o", "tv", "c")]}))
    assert not own_problems(p2)
    # a brand default (2026-12-02): the hook design may repeat and text cards may be up to 40 %; a copy still fails
    import tempfile
    hook = {"shots": [s("w", "story", "a"), s("d", "story", "b"), s("o", "tv", "c")]}
    assert any("hook" in x for x in own_problems(hook)) and not any("hook" in x for x in own_problems(hook, True))
    txt = lambda n: {"shots": [{"page": "orange", "tr": "cut", "side": "left", "pose": "p.png", "bg": {"kind": "headline"}}] * n
                     + [{"page": "dark", "tr": "cut", "side": "left", "pose": "q.png", "bg": {"kind": "clip", "path": None}}] * (10 - n)}
    assert own_problems(txt(4), True) == [] and own_problems(txt(5), True) and own_problems(txt(4))
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "01-brand").mkdir()
        assert brand_default({"workspace": t}) is None
        (Path(t) / "01-brand" / "x-code-mode-default.md").write_text("x")
        assert brand_default({"workspace": t}).name == "x-code-mode-default.md"
    print("selftest ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        sys.exit(__doc__)
    if a[0] == "--selftest":
        selftest()
    elif a[0] == "build":
        build(a[1])
    elif a[0] == "pick":
        pick(a[1], a[a.index("--mode") + 1] if "--mode" in a else "brand-video-render",
             a[a.index("--post") + 1] if "--post" in a else None, "--record" in a, int(a[a.index("--top") + 1]) if "--top" in a else 4)
    elif a[0] == "check":
        sys.exit(check(a[1], a[2] if len(a) > 2 else None))
    else:
        sys.exit(__doc__)
