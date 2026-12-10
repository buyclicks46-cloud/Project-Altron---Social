"""Pick a brand's heading + body fonts from the Google Fonts master (FontLibrary/font-master.json, built by build_font_master.py). Google data only. No Claude tokens.
Heading = any font the master rates good for a headline (clean strong sans/serif qualify, not only display faces), body = good for a body paragraph at phone size.
Every pair is checked against the master's avoid-pairing rules (hard clash = never offered, soft = same build, marked). Feel comes from Google's 0-100 tags (missing = not rated, never 0).
Usage:
  python pick_fonts.py --context <client>/style-references/_brand_context.json [--pairs 5] [--want playful,warm] [--fetch <client>/fonts] [--write [--choice N]]
  python pick_fonts.py --axes energy=6,register=5,tone=6,time=7 ...   (onboarding: no _brand_context.json yet, axes estimated from the intake)
  python pick_fonts.py --context ... --lock "Fredoka + Nunito Sans" --fetch <client>/00-client-files/fonts --write   (brand-visual: write the owner's onboarding choice)
--fetch copies the picked families' font files and licence from the local Google Fonts repo (no download). --write stores pairing N (default 1) in brand_ruleset.typography.
Brand axes (0-10, from _brand_context.json personality_axes): energy calm->high, register accessible->premium, tone casual->formal, time trendy->timeless."""
import argparse, json, math, os, shutil, sys
from pathlib import Path
LIB = Path(os.environ.get("FONT_LIBRARY", str(Path(__file__).resolve().parents[3] / "Master Assets" / "Font Assets")))
WORDS = ["calm", "energetic", "casual", "premium", "playful", "formal", "retro", "modern", "soft", "bold"]
OPP = {"calm": "energetic", "energetic": "calm", "casual": "premium", "premium": "casual", "playful": "formal", "formal": "playful", "retro": "modern", "modern": "retro", "soft": "bold", "bold": "soft"}

def wanted(ax, want=""):
    """feel word -> weight, graded by how far each axis sits from the middle (5)"""
    W = {}
    def lean(axis, hi, lo):
        d = (ax[axis] - 5) / 5
        if abs(d) >= .2: W[hi if d > 0 else lo] = W.get(hi if d > 0 else lo, 0) + abs(d)
    lean("energy", "energetic", "calm"); lean("register", "premium", "casual"); lean("tone", "formal", "playful"); lean("time", "retro", "modern")
    if ax["energy"] >= 6: W["bold"] = (ax["energy"] - 5) / 5
    for w in filter(None, (x.strip() for x in want.split(","))):
        if w in ("warm", "cool"): print(f"note: '{w}' is not rated by Google Fonts; ignored", file=sys.stderr); continue
        if w not in WORDS: sys.exit(f"unknown feel word '{w}'; use: {', '.join(WORDS)}")
        W[w] = W.get(w, 0) + 1.0
    if ax["time"] > 5: W.pop("retro", None)                                       # a timeless brand is not automatically retro
    return W

def lean_of(v, w, role):
    """-1..1 toward word w. Own score counts either way; the opposite word counts only when high. None = not rated."""
    s = v["word_scores"].get(role, {}); ev = []
    if w in s: ev.append((s[w] - 50) / 50)
    if OPP[w] in s and s[OPP[w]] > 50: ev.append(-(s[OPP[w]] - 50) / 50)
    return sum(ev) / len(ev) if ev else None

def clash(a, b):
    h = [f"{a['family']} avoids {c}" for c in a["avoid"] if c in b["pair_class"]] + [f"{b['family']} avoids {c}" for c in b["avoid"] if c in a["pair_class"]]
    if h: return "hard", "; ".join(h)
    same = set(a["build"]) & set(b["build"])
    return ("soft", "same build: " + ", ".join(sorted(same))) if same else (None, "")

def pick(fams, W, pairs=5, allow_script=False, build=None, skip=()):
    want = sorted(W, key=lambda w: -W[w]); body_want = [w for w in want if w not in ("bold", "energetic")]   # body copy is never bold/loud
    fit = lambda v, ws, role: sum(W[w] * l for w in ws if (l := lean_of(v, w, role)) is not None)
    score = lambda v, ws, role: fit(v, ws, role) + 0.1 * (v["quality"] or 3) - 0.03 * math.log((v["popularity"] or 1500) + 1)   # brand feel first; Google quality + popularity break ties
    rated = lambda v, ws, role: sum(W[w] for w in ws if lean_of(v, w, role) is not None) / (sum(W[w] for w in ws) or 1)
    J = lambda v, j: v["jobs"][j]
    heads = [v for v in fams.values() if v["word_scores"].get("heading") and J(v, "poster_headline") == "good" and J(v, "reel_hook") != "poor" and J(v, "carousel_title") != "poor"
             and (allow_script or "script" not in v["pair_class"]) and v["family"] not in skip
             and (build in v["build"] if build else rated(v, want, "heading") >= .5 and (not want or lean_of(v, want[0], "heading") is not None))]   # the brand's main feel word must be rated by Google; with --build (the logo's Google build class) the build is the evidence and feel only sorts
    bodies = [v for v in fams.values() if v["word_scores"].get("body") and J(v, "carousel_body") == "good" and J(v, "reel_captions") != "poor" and v["category"] in ("Sans Serif", "Serif")]
    if not heads or not bodies: sys.exit(f"pool too thin: {len(heads)} heading / {len(bodies)} body candidates")
    heads.sort(key=lambda v: -score(v, want, "heading")); bodies.sort(key=lambda v: -score(v, body_want, "body"))
    out, used_body, seen = [], {}, set()
    for h in heads:
        if J(h, "carousel_body") == "poor" and sum(J(p["heading"], "carousel_body") == "poor" for p in out) >= 2: continue   # at most 2 headline-only faces; the rest are clean text faces that also set small text
        if any(h["family"].startswith(p["heading"]["family"]) or p["heading"]["family"].startswith(h["family"]) for p in out): continue   # no Playfair Display + Playfair Display SC twice
        for b in bodies:
            if b["family"] == h["family"] or used_body.get(b["family"], 0) >= 2 or frozenset((h["family"], b["family"])) in seen: continue
            kind, why = clash(h, b)
            if kind == "hard": continue
            out.append(dict(heading=h, body=b, clash=kind, clash_why=why, score=round(score(h, want, "heading") + score(b, body_want, "body") - (.3 if kind else 0), 3)))
            used_body[b["family"]] = used_body.get(b["family"], 0) + 1; seen.add(frozenset((h["family"], b["family"]))); break
        if len(out) == pairs: break
    return want, body_want, out, len(heads), len(bodies)

def card(v, role, ws):
    return dict(family=v["family"], role=role, category=v["category"], personality=v["personality"], weights=v["weights"], variable=bool(v["axes"]), jobs=v["jobs"],
                matched=[w for w in ws if (lean_of(v, w, role) or 0) > 0], clashes=[w for w in ws if (lean_of(v, w, role) or 0) < 0], not_rated=[w for w in ws if lean_of(v, w, role) is None],
                word_scores={w: v["word_scores"][role].get(w) for w in ws}, folder=v["folder"], source=f"Google Fonts ({v['license']})")

def caption_of(p):
    src = p["heading"] if p["heading"]["jobs"]["reel_captions"] == "good" else p["body"]
    return dict(family=src["family"], weight=700 if 700 in src["weights"] else max(src["weights"]), note="short on-screen text; rated good/OK for reel captions in the font master")

BIG = ("poster_headline", "poster_price", "carousel_title", "carousel_steps", "story_big_words", "reel_hook"); LABEL = ("poster_cta", "story_sticker")
RANK = ["good", "OK", "poor", "not rated"]
def job_fonts(fams, heading, body, caption):
    """each text job of each format -> the brand font the master rates best for it (the usual role wins a tie or when it is good)"""
    cap = caption["family"]; out = {}
    for j in fams[heading]["jobs"]:
        order = [heading, body, cap] if j in BIG else [cap, body, heading] if j in LABEL or j == "reel_captions" else [body, cap, heading]
        if j == "poster_price" and any(fams[x]["glyphs"].get("rupee") for x in order): order = [x for x in order if fams[x]["glyphs"].get("rupee")]   # a price font must have the rupee sign when one of the brand fonts does
        f = order[0] if fams[order[0]]["jobs"][j] == "good" else min(order, key=lambda x: RANK.index(fams[x]["jobs"][j]))
        ws = fams[f]["weights"]; w = 700 if j in BIG else caption["weight"] if j in LABEL or j == "reel_captions" else 400
        out[j] = dict(family=f, weight=min(ws, key=lambda x: abs(x - w)), rating=fams[f]["jobs"][j])
    return out

def fetch(v, repo, dest):
    """copy the family's upright font files + licence from the local Google Fonts repo"""
    src, d = Path(os.environ.get("GOOGLE_FONTS_REPO") or repo).expanduser() / v["folder"], Path(dest) / v["family"].replace(" ", ""); d.mkdir(parents=True, exist_ok=True); got = []
    for f in sorted(src.iterdir()):
        if f.suffix.lower() == ".ttf" and "Italic" not in f.name or f.name.upper() in ("OFL.TXT", "LICENSE.TXT", "UFL.TXT"):
            shutil.copy2(f, d / f.name); got.append(str(d / f.name))
    return got

def demo(fams):
    """self-check: a playful-warm brand and a calm-premium brand get different, clash-free pairings"""
    _, _, playful, _, _ = pick(fams, wanted(dict(energy=8, register=3, tone=2, time=3), "playful"))
    _, _, calm, _, _ = pick(fams, wanted(dict(energy=2, register=9, tone=8, time=8)))
    for ps in (playful, calm):
        assert len(ps) == 5 and all(p["clash"] != "hard" and p["heading"]["family"] != p["body"]["family"] for p in ps)
        assert len({p["heading"]["family"] for p in ps}) == 5
    assert {p["heading"]["family"] for p in playful}.isdisjoint({p["heading"]["family"] for p in calm})
    assert lean_of(playful[0]["heading"], "playful", "heading") > 0 and lean_of(calm[0]["heading"], "calm", "heading") > 0
    jf = job_fonts(fams, "DynaPuff", "Poppins", dict(family="Poppins", weight=700))   # DynaPuff is headline-only: small jobs must fall to Poppins
    assert jf["poster_headline"]["family"] == "DynaPuff" and jf["carousel_body"]["family"] == jf["reel_captions"]["family"] == jf["poster_cta"]["family"] == "Poppins"
    assert jf["poster_headline"]["weight"] == 700 and jf["carousel_body"]["weight"] == 400
    return playful, calm

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--context"); ap.add_argument("--axes"); ap.add_argument("--want", help="extra feel words, comma-separated: " + ",".join(WORDS))
    ap.add_argument("--script", help="kept for old callers: the master is Latin (English) only"); ap.add_argument("--temperature", help="kept for old callers: not rated by Google, ignored")
    ap.add_argument("--allow-script", action="store_true", help="let script/handwriting fonts be the heading (only if the brand asks for that look)")
    ap.add_argument("--pairs", type=int, default=5); ap.add_argument("--fetch"); ap.add_argument("--write", action="store_true"); ap.add_argument("--choice", type=int, default=1)
    ap.add_argument("--build", help="heading must have this Google build class, e.g. Sans/Rounded (read off the logo's letterforms)"); ap.add_argument("--skip", help="heading families already shown, comma-separated (for 'more options')")
    ap.add_argument("--roles", action="store_true", help="only (re)write picks.job_fonts for the fonts already in the context"); ap.add_argument("--lock", help="'Heading Family + Body Family': write this owner-chosen pair instead of picking"); ap.add_argument("--test", action="store_true"); ap.add_argument("--top", type=int, help="old name for --pairs"); a = ap.parse_args()
    doc = json.loads((LIB / "font-master.json").read_text(encoding="utf-8")); fams = doc["families"]
    if a.test:
        pl, ca = demo(fams)
        for n, ps in (("playful-warm", pl), ("calm-premium", ca)): print(n, [f"{p['heading']['family']} + {p['body']['family']}" for p in ps])
        sys.exit(print("PICK_FONTS_TEST_OK"))
    if a.script and a.script != "latin": sys.exit("the font master is Latin (English) only; no other scripts")
    ctx = json.loads(Path(a.context).read_text(encoding="utf-8")) if a.context else {}
    if a.roles:                                                                   # existing brand: refresh only the per-format job map, fonts unchanged
        t = ctx["brand_ruleset"]["typography"]; fam = lambda s: s.split(" (")[0].strip()
        h, b = fam(t["heading"]), fam(t["body"]); cf, cw = t.get("caption", b).rsplit(" ", 1) if t.get("caption", "").split(" ")[-1].isdigit() else (b, 700)
        missing = [x for x in (h, b, cf) if x not in fams]
        if missing: sys.exit(f"not in the Google font master: {missing}")
        t.setdefault("picks", {})["job_fonts"] = jf = job_fonts(fams, h, b, dict(family=cf, weight=int(cw)))
        Path(a.context).write_text(json.dumps(ctx, ensure_ascii=False, indent=2), encoding="utf-8"); sys.exit(print(json.dumps(jf, indent=1)))
    ax = dict(ctx.get("personality_axes") or {})
    if a.axes: ax.update({k: float(v) for k, v in (p.split("=") for p in a.axes.split(","))})
    if not all(k in ax for k in ("energy", "register", "tone", "time")): sys.exit("need energy, register, tone, time (use --context or --axes)")
    W = wanted(ax, ",".join(filter(None, [a.want, a.temperature])))
    if a.lock:                                                                    # the owner's choice from onboarding: use exactly this pair, still checked
        hf, bf = (x.strip() for x in a.lock.split("+"))
        if hf not in fams or bf not in fams: sys.exit(f"--lock: not in the font master: {[x for x in (hf, bf) if x not in fams]}")
        kind, why = clash(fams[hf], fams[bf]); want = sorted(W, key=lambda w: -W[w]); body_want = [w for w in want if w not in ("bold", "energetic")]
        if kind == "hard": print(f"WARNING: owner-chosen pair breaks a hard avoid-pairing rule: {why}", file=sys.stderr)
        ps, nh, nb, a.choice = [dict(heading=fams[hf], body=fams[bf], clash=kind, clash_why=why, score=None)], 1, 1, 1
    else: want, body_want, ps, nh, nb = pick(fams, W, a.top or a.pairs, a.allow_script, a.build, {x.strip() for x in (a.skip or "").split(",") if x.strip()})
    res = dict(axes={k: ax[k] for k in ("energy", "register", "tone", "time")}, wanted_feel=want or ["(none: mid-range brand)"], pool=dict(heading=nh, body=nb),
               pairings=[dict(n=i, heading=card(p["heading"], "heading", want), body=card(p["body"], "body", body_want), caption=caption_of(p), pair_check=p["clash"] or "ok", pair_note=p["clash_why"], score=p["score"])
                         for i, p in enumerate(ps, 1)],
               caution="feel from Google Fonts tags, legibility measured from the font files; the owner chooses one pairing from the rendered sheet")
    if a.fetch:
        for p, r in zip(ps, res["pairings"]): r["files"] = {v["family"]: fetch(v, doc["repo"], a.fetch) for v in (p["heading"], p["body"])}
    if a.write:
        if not a.context: sys.exit("--write needs --context")
        c = res["pairings"][a.choice - 1]
        # heading/body stay STRINGS 'Family (Category: feel, feel), Google Fonts (OFL)': the dashboard (brand_theme.py), meta-dna and older briefs parse that shape
        s = lambda x: f"{x['family']} ({x['category']}: {', '.join(p.lower() for p in x['personality']) or 'untagged'}), {x['source']}"
        ctx.setdefault("brand_ruleset", {})["typography"] = dict(heading=s(c["heading"]), body=s(c["body"]), caption=f"{c['caption']['family']} {c['caption']['weight']}",
            rule=f"Headings in {c['heading']['family']}; body in {c['body']['family']}; short on-screen text in {c['caption']['family']} {c['caption']['weight']}.",
            font_master=str(LIB / "font-master.json"), picks=dict(chosen=a.choice, heading=c["heading"], body=c["body"], caption=c["caption"], pair_check=c["pair_check"], alternates=[f"{r['heading']['family']} + {r['body']['family']}" for r in res["pairings"] if r["n"] != a.choice],
                                                                  job_fonts=job_fonts(fams, c["heading"]["family"], c["body"]["family"], c["caption"]))
                  | ({"font_files": c["files"]} if "files" in c else {}))
        Path(a.context).write_text(json.dumps(ctx, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
