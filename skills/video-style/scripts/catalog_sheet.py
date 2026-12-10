"""Draw the scene-type catalogue for the owner's review, and finalize the approved video style.

Usage:
  python catalog_sheet.py <workspace>                                   # draft -> catalog.jpg for review
  python catalog_sheet.py <workspace> --finalize --approved-by "<who, how>"
  python catalog_sheet.py <workspace> --refresh                        # re-measure an approved style (counts, sound, modes); approval kept
  python catalog_sheet.py <workspace> --refresh --only <mode>           # the same for one reel mode: every other mode and number stays as approved

Reel modes (v2, 2026-11-23, docs/reel-modes-v2.md): every reference reel is tagged brand-video-render / brand-video-footage /
talking-head-render / talking-head-footage (a filmed speaker: measured; an AI avatar presenter: only by the session's sort in step 3d),
plus layout split/full for a talking head, and video_style.json gets `modes`: per mode the reels, evidence ok/thin (fewer than
4 reels in its style group = thin; groups: reel_modes.py GROUPS, the two talking modes share one; full AI videos are set aside, owner 2026-12-03), pacing, sound and scene types used, and the HOME SHOT the reel keeps returning to: the speaker for a talking head,
the client's footage for brand-video-footage, and for brand-video-render the brand's own files (mascot if it has character images,
else one recurring scene of the brand world, else a plain brand-colour card). `home_override` in the draft wins.
Old numbers (1.1, 1.2, 2.1, 2.2) in a draft or an approved style are read and rewritten in the new names (upgrade_modes).

Reads 01-brand/style-references/video/video_style.draft.json (written by the session in /video-style step 5, grouping).
Review: checks the draft has every required field, then MEASURES each scene type from the animations it lists (count,
seen_in, duration_s, and its sound: how many of its animations carry a sound effect, which role, how long it rings; from
_breakdown/{NN}/shots.json after sound_map.py) and writes those numbers into the draft, then draws catalog.jpg: one row per
scene type, up to 4 example frames.
Finalize (only after the owner approved): copies each type's example frames into scenes/{id}/, points the paths there,
records the approval, writes video_style.json and redraws catalog.jpg from it. The draft file is kept for the record.
Exit 0 = ok, 2 = the draft is missing fields (listed).
"""
import json
import re
import shutil
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

_HERE = Path(__file__).resolve()
for _p in (_HERE.parents[2] / "conductor" / "scripts", _HERE.parents[3] / "0 Pillars" / "conductor" / "scripts"):
    if (_p / "reel_modes.py").exists():
        sys.path.insert(0, str(_p))
        break
import reel_modes as RM   # noqa: E402  (the 4 reel mode names + old numbers; docs/reel-modes-v2.md)

REQUIRED_TOP = ["brand", "sources", "pacing", "captions", "rhythm_rules", "rules", "scene_types", "do_not", "hooks"]
REQUIRED_HOOK = ["source", "opening_shot", "text_on_screen", "first_cut_s", "scene_type"]
REQUIRED_RULE = ["n", "rule", "seen_in"]
REQUIRED_TYPE = ["id", "name", "what", "use_when", "composition", "text", "motion", "recipe", "colour",
                 "fits_formats", "fits_modes", "animations"]
THUMB_W, THUMB_H, LABEL_W, MAX_EX = 160, 284, 300, 4


def library(vdir):
    """animation id -> its shot row from shots.json (with sound roles once sound_map.py ran)."""
    out = {}
    for sf in sorted((vdir / "_breakdown").glob("*/shots.json")):
        for s in json.loads(sf.read_text(encoding="utf-8")).get("shots", []):
            if s.get("id"):
                out[s["id"]] = s
    return out


def measure(style, lib):
    """Write the measured numbers of every scene type from the animations it lists."""
    for t in style["scene_types"]:
        rows = [lib[a] for a in t.get("animations", []) if a in lib]
        if not rows:
            continue
        durs = sorted(r["dur"] for r in rows)
        t["count"], t["seen_in"] = len(rows), len({r["id"][:3] for r in rows})
        t["duration_s"] = [durs[0], round(statistics.median(durs), 2), durs[-1]]
        roles, rings = Counter(), []
        for r in rows:
            for snd in [r.get("sound")] + [m.get("sound") for m in r.get("moves", [])]:
                if (snd or {}).get("role"):
                    roles[snd["role"]] += 1
                    if snd.get("ring_ms") is not None:
                        rings.append(snd["ring_ms"])
        with_fx = sum(1 for r in rows if any((x or {}).get("role") for x in [r.get("sound")] + [m.get("sound") for m in r.get("moves", [])]))
        t["sound"] = {"share_with_effect": round(with_fx / len(rows), 2), "roles": dict(roles.most_common()),
                      "ring_ms": int(statistics.median(rings)) if rings else None,
                      "effects_per_animation": round(sum(roles.values()) / len(rows), 2)}
        if not t.get("examples"):
            t["examples"] = [r["frame"] for r in rows[:MAX_EX]]


def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


MODES = RM.ORDER
SIBLING = RM.SIBLING   # modes that share a rhythm (no speaker / speaker)
TALKING = RM.GROUPS["talking"]["modes"]   # one group: a talking video teaches the filmed speaker and the AI presenter alike (owner, 2026-12-03)
THIN = RM.ENOUGH   # a reel mode with fewer reference reels than this is marked thin: plans say so and lean on the owner's picks
IMG = (".png", ".jpg", ".jpeg", ".webp")


def type_role(t):
    """What a scene type is to the mode logic, from its own fields (works for any brand's type names):
    split = speaker under a card (layout split; old files: fits only 2.1); face = speaker on screen (fits only talking modes);
    footage = real footage (build_with mentions client footage or b-roll); else graphic (fits every mode as a post layer)."""
    raw = {str(x) for x in t.get("fits_modes", [])}
    fm = set(RM.norm_list(raw))
    if fm and fm <= {"talking-head-render", "talking-head-footage"}:
        return "split" if (t.get("layout") == "split" or raw == {"2.1"}) else "face"
    if "footage" in t.get("build_with", "").lower() or "b-roll" in t.get("build_with", "").lower():
        return "footage"
    return "graphic"


def brand_home_1_1(ws, style):
    """The brand-video-render (no person) home shot comes from the brand's own files, never from the references:
    a mascot when the brand has character images, else a recurring scene of the brand world (/brand-visual's world_concept),
    else a plain brand-colour card with the key words in the brand fonts."""
    cdir = ws / "00-client-files" / "characters"
    imgs = [p for p in cdir.rglob("*") if p.suffix.lower() in IMG] if cdir.exists() else []
    if imgs:
        mt = next((t["id"] for t in style["scene_types"] if "brand-video-render" in RM.norm_list(t.get("fits_modes", [])) and
                   any(w in f"{t['name']} {t['what']}".lower() for w in ("mascot", "character"))), None)
        return {"kind": "mascot", "files": "00-client-files/characters/", "scene_type": mt,
                "label": "the brand's mascot presenting (character sheets and owner poses, never redrawn)"}
    ctx = ws / "01-brand" / "style-references" / "_brand_context.json"
    world = None
    if ctx.exists():
        world = (json.loads(ctx.read_text(encoding="utf-8")).get("aesthetic_dna") or {}).get("world_concept")
    if world:
        return {"kind": "brand-world", "concept": world, "scene_type": None,
                "label": "one recurring scene of the brand world, the same place each time: " + world}
    return {"kind": "brand-card", "scene_type": None, "label": "a plain card in the brand colours with the key words in the brand fonts"}


def study_gaps(vdir):
    """Step 4 is one study row per animation (owner, 2026-11-20: a catalogue built from reel-level notes was rejected).
    Every fetched reel needs _breakdown/NN/study.md with a row for each shot in its shots.json, unless step 3d marked it a duplicate or a full AI video (no edit style is learned from those)."""
    src = json.loads((vdir / "_source" / "sources.json").read_text(encoding="utf-8"))
    rm = vdir / "_breakdown" / "reel_modes.json"
    dup = {k for k, v in (json.loads(rm.read_text(encoding="utf-8")).items() if rm.exists() else []) 
           if "duplicate" in str(v.get("why", "")) or RM.group_of(v.get("mode"), v.get("build")) == "full-ai"}
    out = []
    for r in src["reels"]:
        n = f"{r['n']:02d}"
        if r.get("status") != "ok" or n in dup or not (vdir / "_breakdown" / n / "shots.json").exists():
            continue
        shots = json.loads((vdir / "_breakdown" / n / "shots.json").read_text(encoding="utf-8"))["shots"]
        sf = vdir / "_breakdown" / n / "study.md"
        rows = {m.group(1) for m in re.finditer(r"^\|\s*(V\d\d-A\d\d)\s*\|", sf.read_text(encoding="utf-8"), re.M)} if sf.exists() else set()
        missing = [s["id"] for s in shots if s["id"] not in rows]
        if missing:
            out.append(f"reel {n}: study.md has no row for {len(missing)} of {len(shots)} animations (e.g. {', '.join(missing[:3])}); write one row per animation (step 4)")
    return out


def use_source(m, by_mode, everyone):
    """Which reference reels a mode should use: own group -> sibling -> own + sibling pooled -> all reels. (source, reels, why)"""
    sib, own = SIBLING[m], by_mode[m]
    if m in TALKING:
        both = sorted(own + by_mode[sib])
        return ("own", both, f"{len(both)} talking videos (filmed speakers and AI presenters are one group)") if len(both) >= THIN else \
               ("all reels", everyone, f"only {len(both)} talking videos; every reference reel is used")
    if len(own) >= THIN:
        return "own", own, f"{len(own)} reels of this mode"
    if len(by_mode[sib]) >= THIN:
        return f"sibling {sib}", by_mode[sib], f"only {len(own)} reels of {m}; {sib} shares its rhythm ({len(by_mode[sib])} reels)"
    if len(own) + len(by_mode[sib]) >= THIN:
        return f"{m} + {sib} pooled", sorted(own + by_mode[sib]), f"{m} and {sib} together have {len(own) + len(by_mode[sib])} reels"
    return "all reels", everyone, f"{m} and its sibling {sib} have too few reels; every reference reel is used"


def _selftest_use_source():
    bm = {"brand-video-render": ["01", "02", "03", "04"], "brand-video-footage": ["05"], "talking-head-render": ["06"], "talking-head-footage": ["07", "08", "09"]}
    allr = sorted(r for v in bm.values() for r in v)
    assert use_source("brand-video-render", bm, allr)[0] == "own"
    assert use_source("brand-video-footage", bm, allr)[0] == "sibling brand-video-render"
    assert use_source("talking-head-footage", bm, allr)[:2] == use_source("talking-head-render", bm, allr)[:2] == ("own", ["06", "07", "08", "09"])
    bm["talking-head-render"] = []
    assert use_source("talking-head-footage", bm, allr)[0] == "all reels"
    st = {"scene_types": [{"id": "s", "fits_modes": ["2.1"]}, {"id": "f", "fits_modes": ["2.1", "2.2"]}, {"id": "g", "fits_modes": ["1.1", "1.2", "2.1", "2.2"]}],
          "home_override": {"2.1": {"label": "split"}, "2.2": {"label": "full"}}}
    upgrade_modes(st)
    assert [type_role(t) for t in st["scene_types"]] == ["split", "face", "graphic"] and st["scene_types"][0]["layout"] == "split"
    assert st["scene_types"][2]["fits_modes"] == MODES
    assert st["home_override"] == {"talking-head-footage": {"label": "full"}}
    print("use_source selftest ok")


def upgrade_modes(style):
    """Old mode numbers -> the 4 names (2026-11-23), in place: fits_modes of every scene type (a split-only type keeps layout 'split')
    and the home_override keys (old file: the full-screen 2.2 home wins over 2.1)."""
    for t in style.get("scene_types", []):
        raw = {str(x) for x in t.get("fits_modes", [])}
        if raw == {"2.1"}:
            t["layout"] = "split"
        t["fits_modes"] = RM.norm_list(raw)
    ho = style.get("home_override") or {}
    if ho:
        style["home_override"] = {m: RM.mode_block(ho, m) for m in MODES if RM.mode_block(ho, m)}
    return style


def modes_block(style, lib, ws, vdir):
    """Tag each reference reel with its reel mode from what was measured (share of its animations with a speaker, under a card,
    or real footage), then pacing, sound and the scene types used, per mode, and a home shot per mode."""
    role_of = {a: type_role(t) for t in style["scene_types"] for a in t.get("animations", [])}
    type_of = {a: t["id"] for t in style["scene_types"] for a in t.get("animations", [])}
    summ = json.loads((vdir / "_breakdown" / "summary.json").read_text(encoding="utf-8")) if (vdir / "_breakdown" / "summary.json").exists() else {}
    rstat = {f"{r['n']:02d}": r for r in summ.get("reels", [])}
    reels = {}
    for a, row in lib.items():
        reels.setdefault(a[1:3], []).append(a)
    sorted_by_session, build_of = {}, {}   # step 3d: the session's sort, judged from the frames (wins over the measured guess below)
    rm = vdir / "_breakdown" / "reel_modes.json"
    if rm.exists():
        rmj = json.loads(rm.read_text(encoding="utf-8"))
        for k, v in rmj.items():   # old numbers are read too
            try:
                if RM.norm(v.get("mode")):
                    sorted_by_session[k] = RM.norm(v.get("mode"))
            except ValueError:
                pass
        build_of = {k: v.get("build") for k, v in rmj.items() if v.get("build")}
    tagged = {}
    for r, ids in reels.items():
        roles = Counter(role_of.get(a, "graphic") for a in ids)
        n = len(ids)
        face, split, foot = (roles["face"] + roles["split"]) / n, roles["split"] / n, roles["footage"] / n
        measured = "talking-head-footage" if face >= 0.4 else ("brand-video-footage" if foot >= 0.25 else "brand-video-render")
        mode = sorted_by_session.get(r, measured)
        tagged[r] = {"mode": mode, "measured": measured, "sorted_by": "session (step 3d)" if r in sorted_by_session else "measured",
                     **({"layout": "split" if split >= 0.35 else "full"} if RM.MODES[mode]["talking"] else {}),
                     **({"build": build_of[r]} if build_of.get(r) else {}),
                     "face": round(face, 2), "split": round(split, 2), "footage": round(foot, 2)}
    aside = {r for r, x in tagged.items() if RM.group_of(x["mode"], x.get("build")) in (None, "full-ai")}   # full AI and 3D videos teach no edit style

    def stats(rs):
        """Pacing, sound map and scene types of a set of reference reels (one mode, a sibling pair, or all)."""
        ids = [a for r in rs for a in reels[r]]
        dur = sum((rstat.get(r) or {}).get("duration") or 0 for r in rs)
        fx = Counter(x["role"] for a in ids for x in [lib[a].get("sound")] + [q.get("sound") for q in lib[a].get("moves", [])] if (x or {}).get("role"))
        roles = {}   # the sound map of this mode: per role how often, on cuts or on moves, how long it rings (same shape as sound_map.py)
        for role in fx:
            ev = [(kind, x) for a in ids for kind, x in [("cut", lib[a].get("sound"))] + [("move", q.get("sound")) for q in lib[a].get("moves", [])]
                  if (x or {}).get("role") == role]
            rings = sorted(x["ring_ms"] for _, x in ev if x.get("ring_ms") is not None)
            roles[role] = {"count": len(ev), "on_cuts": sum(1 for k, _ in ev if k == "cut"), "on_moves": sum(1 for k, _ in ev if k == "move"),
                           "ring_ms": [rings[len(rings) // 4], int(statistics.median(rings)), rings[3 * len(rings) // 4]] if len(rings) >= 4 else rings}
        vals = lambda k: [rstat[r][k] for r in rs if rstat.get(r, {}).get(k) is not None]
        med = lambda k: round(statistics.median(vals(k)), 2) if vals(k) else None
        eff = round(sum(fx.values()) / dur * 10, 2) if dur else None
        return {"pacing": {"median_shot_s": med("median_shot_s"), "cuts_per_10s": med("cuts_per_10s"), "first_cut_s": med("first_cut_s")},
                "effects_per_10s": eff, "sound_roles": dict(fx.most_common()), "sound": {"effects_per_10s": eff, "roles": roles},
                "types_used": dict(Counter(type_of[a] for a in ids if a in type_of).most_common())}

    out, by_mode = {}, {m: sorted(r for r, x in tagged.items() if x["mode"] == m and r not in aside) for m in MODES}
    for m in MODES:
        rs = by_mode[m]
        if m == "brand-video-render":
            home = brand_home_1_1(ws, style)
        else:
            want = {"talking-head-footage": ("face", "split"), "talking-head-render": ("face",), "brand-video-footage": ("footage",)}[m]
            cands = [t for t in style["scene_types"] if type_role(t) in want and m in RM.norm_list(t.get("fits_modes", []))]
            cands.sort(key=lambda t: (want.index(type_role(t)), -len(t.get("animations", []))))
            fallback = {"brand-video-footage": ("footage", "the client's own footage with captions"),
                        "talking-head-footage": ("footage", "the speaker on camera with captions"),
                        "talking-head-render": ("presenter", "the AI presenter with captions")}[m]
            home = {"kind": "scene_type", "scene_type": cands[0]["id"], "label": cands[0]["name"]} if cands else \
                   {"kind": fallback[0], "scene_type": None, "label": fallback[1]}
            if m == "talking-head-render":   # it borrows the filmed speaker's scene type; the person on screen is still the AI presenter
                home.update(kind=fallback[0], label=fallback[1])
        override = RM.mode_block(style.get("home_override") or {}, m)
        if override:
            home = dict(override, kind=override.get("kind", "owner"))
        out[m] = {"reels": [int(r) for r in rs], "evidence": "ok" if len(rs) + (len(by_mode[SIBLING[m]]) if m in TALKING else 0) >= THIN else "thin", **stats(rs), "home": home}

    # What each mode should USE (owner, 2026-11-20: each group learns from its own reels so it does not drift): own reels when
    # there are enough (4+ in its style group; the two talking modes are one group); else the owner is told once what to upload (SKILL step 3d) and the work
    # goes on with shared intelligence: the sibling (brand-video-render<->brand-video-footage), else own + sibling pooled, else all reels. Pacing, sound AND
    # the card layer (with its example clips, `refs`) all come from the same reels. The own fields above stay as measured.
    everyone = sorted(set(tagged) - aside)
    graphic = {t["id"] for t in style["scene_types"] if type_role(t) == "graphic"}
    fits = {t["id"]: RM.norm_list(t.get("fits_modes", [])) for t in style["scene_types"]}
    for m in MODES:
        src, rs, why = use_source(m, by_mode, everyone)
        s = stats(rs)
        ids = [a for r in rs for a in reels[r]]
        refs = {}
        for a in ids:
            k = type_of.get(a)
            if k and m in fits.get(k, []):
                refs.setdefault(k, []).append(a)
        out[m]["use"] = {"from": src, "why": why, "reels": [int(r) for r in rs], "pacing": s["pacing"], "sound": s["sound"],
                         "cards": {k: v for k, v in s["types_used"].items() if k in graphic and m in fits.get(k, [])},
                         "cards_from": f"{src}: {len(rs)} reels", "refs": refs,
                         **({"caution": f"few example videos ({len(by_mode[m])}): tell the owner once that more would help, never stop for it; "
                                        f"until then this borrows ({src})"} if src != "own" else {})}
    disagree = {r: f"sorted {x['mode']}, measured {x['measured']}" for r, x in tagged.items() if x["mode"] != x["measured"]}
    return {"by_reel": tagged, **out, **({"sort_disagreements": disagree} if disagree else {})}


def problems(style, lib):
    out = [f"missing top-level field: {k}" for k in REQUIRED_TOP if k not in style]
    for r in style.get("rules", []):
        out += [f"rule {r.get('n', '?')}: missing {k}" for k in REQUIRED_RULE if k not in r]
    ns = [r.get("n") for r in style.get("rules", [])]
    out += [f"duplicate rule number: {n}" for n in set(ns) if ns.count(n) > 1]
    for t in style.get("scene_types", []):
        out += [f"scene type {t.get('id', '?')}: missing {k}" for k in REQUIRED_TYPE if k not in t]
        unknown = [a for a in t.get("animations", []) if a not in lib]
        if unknown:
            out.append(f"scene type {t.get('id', '?')}: animations not in the library: {unknown[:6]}")
        if len([a for a in t.get("animations", []) if a in lib]) < 3:
            out.append(f"scene type {t.get('id', '?')}: needs at least 3 animations from the library")
    ids = [t.get("id") for t in style.get("scene_types", [])]
    out += [f"duplicate scene type id: {i}" for i in set(ids) if ids.count(i) > 1]
    for h in style.get("hooks", []):  # read by /hook-writer, joined to competitor hooks by link
        out += [f"hook {h.get('source', '?')}: missing {k}" for k in REQUIRED_HOOK if k not in h]
        if h.get("scene_type") not in ids:
            out.append(f"hook {h.get('source', '?')}: scene_type {h.get('scene_type')!r} is not a scene type id")
    return out


def wrap(text, width):
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return lines + ([cur] if cur else [])


def draw(ws, style, out):
    types = style["scene_types"]
    row_h = THUMB_H + 16
    sheet = Image.new("RGB", (LABEL_W + MAX_EX * THUMB_W, max(1, len(types)) * row_h), (22, 24, 30))
    d, big, small = ImageDraw.Draw(sheet), font(17), font(13)
    for r, t in enumerate(types):
        y = r * row_h
        d.text((10, y + 8), t["name"], fill=(240, 240, 240), font=big)
        d.text((10, y + 32), f"id {t['id']} · {t['count']} shots in {t['seen_in']} reels", fill=(150, 160, 180), font=small)
        dur = t.get("duration_s") or []
        d.text((10, y + 50), f"length {dur} s · {', '.join(t.get('fits_formats', []))}", fill=(150, 160, 180), font=small)
        snd = t.get("sound") or {}
        roles = ", ".join(f"{k} {v}" for k, v in (snd.get("roles") or {}).items()) or "none"
        d.text((10, y + 66), f"sound: {int((snd.get('share_with_effect') or 0) * 100)}% · {roles}", fill=(150, 160, 180), font=small)
        for k, line in enumerate(wrap(t["use_when"], 40)[:9]):
            d.text((10, y + 90 + k * 17), line, fill=(205, 210, 220), font=small)
        for c, rel in enumerate(t["examples"][:MAX_EX]):
            p = ws / rel
            if p.exists():
                im = Image.open(p).convert("RGB")
                im.thumbnail((THUMB_W - 6, THUMB_H - 6))
                sheet.paste(im, (LABEL_W + c * THUMB_W + 3, y + 3))
    sheet.save(out, quality=85)


def main():
    a = sys.argv[1:]
    if a == ["selftest"]:
        return _selftest_use_source()
    if not a:
        sys.exit(__doc__)
    ws = Path(a[0])
    vdir = ws / "01-brand" / "style-references" / "video"
    draft = vdir / "video_style.draft.json"
    lib = library(vdir)
    if "--refresh" in a:   # measured fields only, on the approved style: the approval and every judged field stay as they are
        fp = vdir / "video_style.json"
        style = json.loads(fp.read_text(encoding="utf-8"))
        if not style.get("approved"):
            sys.exit("--refresh works on an approved video_style.json; this one has no approval")
        upgrade_modes(style)
        measure(style, lib)
        summ = vdir / "_breakdown" / "summary.json"
        if summ.exists():
            style["sound_map"] = json.loads(summ.read_text(encoding="utf-8")).get("sound")
        style["modes"] = modes_block(style, lib, ws, vdir)
        if "--only" in a:   # reels studied after the approval would otherwise change the other modes' numbers too
            only = a[a.index("--only") + 1] if a.index("--only") + 1 < len(a) else ""
            if only not in MODES:
                sys.exit(f"--only needs one of {', '.join(MODES)}")
            new, style = style["modes"][only], json.loads(fp.read_text(encoding="utf-8"))
            if any(k[:1].isdigit() for k in style.get("modes") or {}):
                sys.exit("this style still uses the old mode numbers: run a full --refresh first")
            style.setdefault("modes", {})[only] = new
            fp.write_text(json.dumps(style, indent=1, ensure_ascii=False), encoding="utf-8")
            print(f"refreshed only {only}: {len((new.get('use') or {}).get('refs') or {})} scene types with example shots (approval and other modes kept)")
            return
        style["refreshed"] = time.strftime("%Y-%m-%d")
        fp.write_text(json.dumps(style, indent=1, ensure_ascii=False), encoding="utf-8")
        for m in MODES:
            x = style["modes"][m]
            print(f"  mode {m}: {len(x['reels'])} reels ({x['evidence']}), home = {x['home']['label'][:80]}")
        print(f"refreshed measured fields of {fp} (approval kept)")
        return
    style = upgrade_modes(json.loads(draft.read_text(encoding="utf-8")))
    bad = problems(style, lib) + study_gaps(vdir)
    if bad:
        print("draft is not complete:")
        for b in bad:
            print("  -", b)
        sys.exit(2)
    measure(style, lib)
    summ = vdir / "_breakdown" / "summary.json"
    if summ.exists():
        style["sound_map"] = json.loads(summ.read_text(encoding="utf-8")).get("sound")
    style["library"] = "01-brand/style-references/video/animations"
    style["modes"] = modes_block(style, lib, ws, vdir)
    for m in MODES:
        x = style["modes"][m]
        print(f"  mode {m}: {len(x['reels'])} reels ({x['evidence']}), home = {x['home']['label'][:70]}")
    draft.write_text(json.dumps(style, indent=1, ensure_ascii=False), encoding="utf-8")   # the measured numbers go back into the draft

    if "--finalize" in a:
        if "--approved-by" not in a:
            sys.exit("--finalize needs --approved-by \"<who, how>\": only the owner's approval finalizes a style")
        for t in style["scene_types"]:
            tdir = vdir / "scenes" / t["id"]
            tdir.mkdir(parents=True, exist_ok=True)
            new = []
            for rel in t["examples"]:
                src = ws / rel
                if src.exists():
                    dest = tdir / f"{src.parent.name}-{src.name}"
                    shutil.copyfile(src, dest)
                    new.append(dest.relative_to(ws).as_posix())
            t["examples"] = new
        style["approved"] = {"by": a[a.index("--approved-by") + 1], "date": time.strftime("%Y-%m-%d")}
        (vdir / "video_style.json").write_text(json.dumps(style, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"video_style.json written: {len(style['scene_types'])} scene types, approved by {style['approved']['by']}")

    draw(ws, style, vdir / "catalog.jpg")
    print(f"catalog: {vdir / 'catalog.jpg'}")


if __name__ == "__main__":
    main()
