#!/usr/bin/env python3
"""Format checks with a yes/no answer, read from conductor/references/formats.json (the one shared settings file).

  formats_check.py copy  <calendar.json | fl-NN.json> ...      copy rules: hook length, hashtags, emojis, carousel slides ...
                                                               when the audience profile lists behaviours, each new post names one
                                                               when the content strategy has an Angle Map, each new post names one angle and one stage
                                                               no new post may be for a later stage than the strategy's Current stage
                                                               a reel length approved in performance feedback is enforced on
                                                               every reel (words, and the finished file once it exists)
                                                               every reel dated from 2026-12-03 has all five hook layers and a
                                                               lead that differs from the reel before it (hook-checks.md section 6)
  formats_check.py fresh <client folder> [--save]              no repeats: this month vs earlier months + fast-lane posts
  formats_check.py fresh <client folder> --post <fl-NN.json>   one fast-lane post vs the calendar, history, other fast-lane posts
  formats_check.py zones <image|video> ... --format reel|story|carousel|poster|cover [--every 0.5]
                                                               reads the words in the finished file; text in a covered zone FAILS
  formats_check.py opening <reel.mp4> ...                      first 3 s of a finished reel: frozen start or late sound FAILS;
                                                               writes {name}_opening.jpg for the eye check (hook-checks.md)
  formats_check.py selftest

Exit 0 = PASS, 2 = FAIL, 3 = BLOCKED (zones only: the text reader is not installed).
`zones` needs the text reader: run it with ~/.claude-video-skills-data/ocr-venv/Scripts/python.exe
(RapidOCR, installed 2026-11-26; reinstall: uv venv <that folder> --python 3.10, then uv pip install rapidocr_onnxruntime).
`copy` and `fresh` need only plain Python. `fresh --save` keeps this month's calendar in 02-content-plan/history/ once it
passes, so next month has something to compare against (the calendar file itself is overwritten every month).
"""
import argparse
import json
import re
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parents[2] if (HERE.parents[2] / "0 Pillars").exists() else HERE.parents[1]   # D: has phase folders, C: is flat
FORMATS = next((p for p in (SKILLS / "0 Pillars" / "conductor" / "references" / "formats.json",
                            SKILLS / "conductor" / "references" / "formats.json") if p.exists()), None)
OCR_PY = str(Path.home() / ".claude-video-skills-data" / "ocr-venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python"))
EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF\uFE0F]")
NUMBERED = re.compile(r"^\s*(?:(?:step|tip|sign|point|reason|rule|mistake|day|no\.?)\s*\d+|#?\d+\s*[.:)\-])", re.I)


def load_formats():
    if not FORMATS:
        sys.exit("FAIL: conductor/references/formats.json not found")
    return json.loads(FORMATS.read_text(encoding="utf-8"))


def words(s):
    # Tamil letters count as words too; a Tamil ending after a hyphen stays on its word ("video-ல" is one word)
    return re.findall(r"[a-z0-9'஀-௿]+(?:-[஀-௿]+)*", (s or "").lower())


TAMIL = re.compile(r"[஀-௿]")


def script_rules(F, p):
    """The script numbers for this post's language: Tamil / Tanglish scripts use formats.json script.tamil (script-rules.md)."""
    sc = F["script"]
    said = " ".join([str(p.get("hook") or "")] + [str(v) for v in (p.get("script_beats") or {}).values()])
    return {**sc, **sc["tamil"]} if TAMIL.search(said) and "tamil" in sc else sc


def posts_in(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return d.get("posts", []) if isinstance(d, dict) and "posts" in d else [d]


def texts(p):
    """Every piece of copy a post carries, for the emoji check."""
    out = [p.get(k) or "" for k in ("hook", "body", "cta", "caption", "hook_on_screen")]
    out += [str(v) for v in (p.get("script_beats") or {}).values()]
    out += [f"{s.get('headline', '')} {s.get('body', '')}" for s in p.get("slides") or []]
    return [t for t in out if isinstance(t, str)]


# ---------------------------------------------------------------- copy
def approved_length(file):
    """(seconds, client folder) from the newest owner-approved '- Reel length: N s' line in the Performance Feedback of the
    content strategy next to this post file or one folder up; (None, None) when there is none."""
    for d in list(Path(file).resolve().parents)[:2]:
        for cs in sorted(d.glob("*-content-strategy.md")):
            found = []
            for sec in cs.read_text(encoding="utf-8").split("## Performance Feedback")[1:]:
                sec = re.sub(r"(?ms)^### Proposed, not approved.*?(?=^##|\Z)", "", sec)   # turned down: not a rule
                found += re.findall(r"(?mi)^\s*-\s*reel length:\s*(\d+)\s*s\b", sec)
            if found:
                return int(found[-1]), d.parent
    return None, None


def behaviour_ids(file):
    """IDs of the audience profile's 'What owners actually do' table for the client this post file belongs to; empty set = no table."""
    for d in list(Path(file).resolve().parents)[:3]:
        for icp in sorted(d.glob("01-brand/*-icp.md")) or sorted(d.glob("*-icp.md")):
            part = icp.read_text(encoding="utf-8").partition("### What owners actually do")[2].split("\n### ")[0]
            return set(re.findall(r"(?m)^\|\s*(B\d+)\s*\|", part))
    return set()


def angle_ids(file):
    """IDs of the content strategy's Angle Map next to this post file (or one folder up); empty set = no map."""
    for d in list(Path(file).resolve().parents)[:2]:
        for cs in sorted(d.glob("*-content-strategy.md")):
            part = cs.read_text(encoding="utf-8").partition("## Angle Map")[2].split("\n## ")[0]
            return set(re.findall(r"(?m)^\|\s*(A\d+)\s*\|", part))
    return set()


STAGES = ("awareness", "consideration", "conversion")


def current_stage(file):
    """The content strategy's '**Current stage:** X' line next to this post file (or one folder up); None when it has none."""
    for d in list(Path(file).resolve().parents)[:2]:
        for cs in sorted(d.glob("*-content-strategy.md")):
            m = re.findall(r"(?mi)^\*\*current stage:\*\*\s*(awareness|consideration|conversion)", cs.read_text(encoding="utf-8"))
            return m[-1].lower() if m else None
    return None


def stage_issue(p, now):
    """No new post for a stage later than the account's current one. Finished posts are left alone."""
    if not now or (p.get("build") or {}).get("final"):
        return None
    v = p.get("funnel_stage")
    if v not in STAGES:
        return f"{p.get('id', '?')}: needs funnel_stage (the account is at {now})"
    if STAGES.index(v) > STAGES.index(now):
        return f"{p.get('id', '?')}: {v} post, but the account is at {now} (content strategy, Current stage)"
    return None


def angle_issue(p, ids):
    """A new post names exactly one angle, or 'none: why'. Finished posts are left alone."""
    if not ids or (p.get("build") or {}).get("final"):
        return None
    v = str(p.get("angle") or "").strip()
    if not (v in ids or (v.lower().startswith("none:") and len(v) > 12)):
        return f"{p.get('id', '?')}: needs exactly one angle (one of {', '.join(sorted(ids))}, or 'none: why')"
    if p.get("funnel_stage") not in ("awareness", "consideration", "conversion"):
        return f"{p.get('id', '?')}: needs funnel_stage (awareness, consideration or conversion)"
    return None


def behaviour_issue(p, ids):
    """A new post names the behaviour it shows (B1..), or 'none: why'. Finished (built) posts are left alone."""
    if not ids or (p.get("build") or {}).get("final"):
        return None
    v = str(p.get("behaviour") or "").strip()
    named = re.findall(r"\bB\d+\b", v)
    if v.lower().startswith("none:") and len(v) > 12:
        return None
    if not named or not set(named) <= ids:
        return f"{p.get('id', '?')}: no audience behaviour (set behaviour to one of {', '.join(sorted(ids))}, or 'none: why')"
    return None


def seconds_of(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout)


def copy_issues(p, F, approved=None, ws=None):
    c, t, pid, bad = F["copy"], p.get("type", "?"), p.get("id", "?"), []
    sc, reel = script_rules(F, p), t == "reel"
    exact = str(p.get("script_option") or "").startswith("exact")   # the owner asked for the source's words
    n = len((p.get("hook") or "").split())
    top = sc["spoken_hook_max_words"] if reel else c["hook_max_words"]   # a reel's hook is spoken
    if n > top and not exact:
        bad.append(f"hook is {n} words (max {top})")
    m = len((p.get("hook_on_screen") or "").split())
    if m > c["hook_max_words"] and not exact:
        bad.append(f"on-screen hook is {m} words (max {c['hook_max_words']})")
    if any(EMOJI.search(x) for x in texts(p)):
        bad.append("emoji in the copy (none allowed)")
    tags = p.get("hashtags") or []
    tags = tags.split() if isinstance(tags, str) else tags
    want = c["hashtags"].get(t)
    if want is not None and len(tags) != want:
        bad.append(f"{len(tags)} hashtags (a {t} needs exactly {want})")
    if not c["hashtags_in_caption"] and "#" in (p.get("caption") or ""):
        bad.append("hashtag inside the caption (they go in the hashtags field)")
    if t == "carousel":
        sl = p.get("slides") or []
        if len(sl) != c["carousel_slides"]:
            bad.append(f"{len(sl)} slides (needs {c['carousel_slides']})")
        if sl and (sl[-1].get("body") or "").strip():
            bad.append("last slide has body copy (it is the CTA only)")
        num = [s.get("n") for s in sl if NUMBERED.match(s.get("headline") or "")]
        if num:
            bad.append(f"numbered prefix on slide(s) {num} (each slide is a standalone line)")
    script = " ".join(str(v) for v in (p.get("script_beats") or {}).values())
    if c["banned_transition"] in script.lower():
        bad.append(f"'{c['banned_transition']}' between beats (use but / therefore)")
    if reel and not exact:
        bad += script_issues(p.get("script_beats") or {}, sc)
        if str(p.get("created") or "") >= sc.get("flow_checks_from", "9999"):   # scripts written before the speaker moves are exempt
            bad += flow_issues(p.get("script_beats") or {}, sc)
        # owner-approved performance feedback covers every reel; the base covers own reels only (a repurposed reel
        # otherwise keeps its source's length, script-rules.md)
        # a faithful repost follows its source's length, over performance feedback (owner 2026-11-28)
        secs = None if faithful(p) else approved or p.get("max_seconds")
        if not secs and not (p.get("repurpose_of") or p.get("fastlane") or str(pid).startswith("fl-")):
            secs = sc["main_reel_max_seconds"]
        if secs:
            said = sum(len(words(str(v))) for v in (p.get("script_beats") or {}).values())
            top_words = int(secs * sc["speaking_wpm"] / 60)
            if said > top_words:
                bad.append(f"script is {said} words (max {top_words} for {secs} s; drop a point)")
            final = (p.get("build") or {}).get("final")   # words only estimate the length: also measure a finished reel
            if (approved or p.get("max_seconds")) and ws and final and (Path(ws) / final).is_file():
                real = seconds_of(Path(ws) / final)
                if real > secs + 0.5:
                    bad.append(f"finished reel is {real:.1f} s (max {secs} s)")
    if t == "poster":
        s = len([x for x in re.split(r"(?<=[.!?])\s+", (p.get("body") or "").strip()) if x])
        if s > c["poster_body_max_sentences"]:
            bad.append(f"poster body is {s} sentences (max {c['poster_body_max_sentences']})")
    return [f"{pid}: {b}" for b in bad]


def script_issues(beats, sc):
    """Sentence shape of a spoken script (script-rules.md rule 1): not choppy, not one long breath."""
    lens = [len(words(x)) for v in beats.values() for x in re.split(r"(?<=[.!?])\s+", str(v)) if words(x)]
    if len(lens) < sc["min_sentences"]:
        return []
    mid, bad = statistics.median(lens), []
    if mid < sc["median_words_min"]:
        bad.append(f"script is choppy: middle sentence {mid:g} words (needs {sc['median_words_min']} or more; script-rules.md)")
    if mid > sc["median_words_max"]:
        bad.append(f"sentences too long: middle sentence {mid:g} words (max {sc['median_words_max']}; script-rules.md)")
    long = sum(x > sc["long_sentence_words"] for x in lens)
    if long > max(1, sc["long_share_max"] * len(lens)):
        bad.append(f"{long} of {len(lens)} sentences are over {sc['long_sentence_words']} words (script-rules.md)")
    if "english_share_min" in sc:   # Tamil scripts: tech words in English, the rest in Tamil
        ws = [w for v in beats.values() for w in words(str(v))]
        eng = sum(bool(re.match(r"[a-z]", w)) for w in ws) / len(ws)   # numbers are neither: counted as Tamil, as in the study
        if not sc["english_share_min"] <= eng <= sc["english_share_max"]:
            bad.append(f"{eng:.0%} of the words are English (Tamil scripts need {sc['english_share_min']:.0%} to "
                       f"{sc['english_share_max']:.0%}; script-rules.md Tamil)")
    return bad


DEFINITION = re.compile(r"\bthe \w+(?: of the \w+)? is (?:for|where|when)\b|\bis defined as\b", re.I)


def flow_issues(beats, sc):
    """Speaker moves (script-rules.md, owner 2026-12-01): pieces between commas long enough to breathe, points told as scenes."""
    text = " ".join(str(v) for v in beats.values())
    pieces = [len(words(x)) for x in re.split(r"[,.!?;:]", text) if words(x)]
    bad = []
    if len(pieces) >= sc["min_sentences"] and statistics.median(pieces) < sc["piece_words_min"]:
        bad.append(f"script is broken into short bits: middle piece between commas {statistics.median(pieces):g} words "
                   f"(needs {sc['piece_words_min']} or more; script-rules.md speaker moves)")
    d = len(DEFINITION.findall(text))
    if d > sc["definition_sentences_max"]:
        bad.append(f"{d} points are told as definitions ('the X is for…'); tell each as a small scene (script-rules.md move 5)")
    return bad


def cmd_copy(files, F):
    bad = [i for f in files for a, ws in [approved_length(f)] for p in posts_in(f) for i in copy_issues(p, F, a, ws)]
    bad += [i for f in files for ids in [behaviour_ids(f)] for p in posts_in(f) for i in [behaviour_issue(p, ids)] if i]
    bad += [i for f in files for ids in [angle_ids(f)] for p in posts_in(f) for i in [angle_issue(p, ids)] if i]
    bad += [i for f in files for now in [current_stage(f)] for p in posts_in(f) for i in [stage_issue(p, now)] if i]
    bad += [i for f in files for around in [reels_around(f)] for p in posts_in(f) for i in layer_issues(p, around, F["opening"])]
    for b in bad:
        print("FAIL", b)
    print("copy check:", "FAIL" if bad else "PASS", f"({sum(len(posts_in(f)) for f in files)} posts)")
    return 2 if bad else 0


def is_repost(p):
    return bool(str(p.get("id", "")).startswith("fl-") or p.get("fastlane") or p.get("repurpose_of"))


def faithful(p):
    return is_repost(p) and p.get("fidelity") == "faithful"


# ---------------------------------------------------------------- fresh
def keys(p):
    """What may not repeat: hook first 4 words, caption first 3 words, the full CTA (3+ words; a one-word CTA such as
    'Follow' comes from the brand's CTA policy and repeats by design), the title."""
    hw, cw, aw = words(p.get("hook")), words(p.get("caption")), words(p.get("cta"))
    return {"hook opening": " ".join(hw[:4]) if len(hw) >= 4 else "",
            "caption opening": " ".join(cw[:3]) if len(cw) >= 3 else "",
            "CTA": " ".join(aw) if len(aw) >= 3 else "",
            "title": " ".join(words(p.get("title")))}


def month_of(d):
    m = re.search(r"(\d{4})-(\d{2})", json.dumps(d.get("posts", [{}])[0].get("scheduled_date", "")))
    if m:
        return f"{m[1]}-{m[2]}"
    import datetime
    try:
        return datetime.datetime.strptime(d.get("month", ""), "%B %Y").strftime("%Y-%m")
    except ValueError:
        return "unknown"


def cmd_fresh(ws, F, save=False, post=None):
    plan = Path(ws) / "02-content-plan"
    cal = next(iter(sorted(plan.glob("*-content-calendar.json"))), None)
    older = []
    if post:   # one fast-lane post against this month's calendar, the history and the other fast-lane posts
        post = Path(post).resolve()
        cur = {"posts": posts_in(post)}
        month = "none"
        if cal:
            older += [(f"calendar/{p.get('id')}", p) for p in posts_in(cal)]
        save = False
    elif not cal:
        print("fresh check: PASS (no calendar yet, nothing to compare)")
        return 0
    else:
        cur = json.loads(cal.read_text(encoding="utf-8"))
        month = month_of(cur)
    hist = plan / "history"
    for h in sorted(hist.glob("*.json")) if hist.exists() else []:
        if not h.stem.endswith(month):
            older += [(f"{h.stem[-7:]}/{p.get('id')}", p) for p in posts_in(h)]
    for f in sorted((plan / "fastlane").glob("fl-*.json")) if (plan / "fastlane").exists() else []:
        if re.fullmatch(r"fl-\d+", f.stem) and f.resolve() != post:
            older += [(f"fastlane/{f.stem}", p) for p in posts_in(f)]
    seen, bad = {}, []
    for tag, p in older:
        for k, v in keys(p).items():
            if v:
                seen.setdefault((k, v), tag)
    mine = {}
    for p in cur.get("posts", []):
        for k, v in keys(p).items():
            if not v:
                continue
            if (k, v) in seen:
                bad.append(f"{p.get('id')}: same {k} as {seen[(k, v)]} ('{v}')")
            if (k, v) in mine:
                bad.append(f"{p.get('id')}: same {k} as {mine[(k, v)]} this month ('{v}')")
            mine.setdefault((k, v), p.get("id"))
    for b in bad:
        print("FAIL", b)
    print("fresh check:", "FAIL" if bad else "PASS", f"({len(cur.get('posts', []))} posts against {len(older)} earlier)")
    if save and not bad:
        hist.mkdir(exist_ok=True)
        out = hist / f"{cal.stem}-{month}.json"
        out.write_text(cal.read_text(encoding="utf-8"), encoding="utf-8")
        print("saved", out)
    return 2 if bad else 0


# ---------------------------------------------------------------- zones
def zone_boxes(F, fmt, w, h):
    """Covered and secondary boxes, scaled to the file's real size."""
    Z, C = F["safe_zones"][fmt], F["canvas"][fmt]
    if fmt == "poster":
        q = Z["covered_pct"]
        cov = [("top margin", (0, 0, w, h * q["top"])), ("bottom margin", (0, h * (1 - q["bottom"]), w, h)),
               ("left margin", (0, 0, w * q["left"], h)), ("right margin", (w * (1 - q["right"]), 0, w, h))]
        return cov, []
    sx, sy = w / C["w"], h / C["h"]
    sc = lambda b: (b[0] * sx, b[1] * sy, b[2] * sx, b[3] * sy)
    return ([(z["name"], sc(z["box"])) for z in Z.get("covered", [])],
            [(z["name"], sc(z["box"])) for z in Z.get("secondary", [])])


def overlap(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return ix * iy / max(1, (a[2] - a[0]) * (a[3] - a[1]))


def frames(path, every, tmp):
    if Path(path).suffix.lower() not in (".mp4", ".mov", ".webm", ".mkv"):
        return [(None, path)]
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"fps=1/{every}", str(Path(tmp) / "f%04d.png")], check=True)
    return [((i) * every, str(f)) for i, f in enumerate(sorted(Path(tmp).glob("f*.png")))]


def cmd_zones(files, fmt, every, F):
    try:
        from rapidocr_onnxruntime import RapidOCR
        from PIL import Image
    except ImportError:
        print(f"BLOCKED: the text reader is not installed in this Python. Run with {OCR_PY}")
        return 3
    ocr, fails, notes = RapidOCR(), [], []
    for f in files:
        with tempfile.TemporaryDirectory() as tmp:
            done = set()
            for t, img in frames(f, every, tmp):
                w, h = Image.open(img).size
                cov, sec = zone_boxes(F, fmt, w, h)
                res, _ = ocr(img)
                for box, text, score in res or []:
                    if float(score) < 0.6 or len(re.sub(r"\W", "", text)) < 2:   # skip noise and the lone swipe chevron
                        continue
                    xs, ys = [p[0] for p in box], [p[1] for p in box]
                    b = (min(xs), min(ys), max(xs), max(ys))
                    where = f"{Path(f).name}" + (f" at {t:.1f}s" if t is not None else "")
                    spot = (round(b[0] / 60), round(b[1] / 60))   # same place = same element (a logo read as 'eligo', '-elig@' ...)
                    for name, z in cov:
                        if overlap(b, z) >= 0.25 and (spot, name) not in done:
                            done.add((spot, name))
                            fails.append(f"{where}: '{text}' (y {b[1]:.0f}-{b[3]:.0f}, x {b[0]:.0f}-{b[2]:.0f}) is in the {name}")
                    for name, z in sec:
                        if overlap(b, z) >= 0.5 and (spot, name) not in done:
                            done.add((spot, name))
                            notes.append(f"{where}: '{text}' is in the {name}")
    for x in fails:
        print("FAIL", x)
    for x in notes:
        print("NOTE", x)
    print("zones check:", "FAIL" if fails else "PASS", f"({fmt}, {len(files)} file(s))")
    return 2 if fails else 0


# ---------------------------------------------------------------- opening
LEADS = ("visual", "verbal", "textual", "audio", "narrative")


def reel_date(p):
    """The day a reel goes out, else the day it was written."""
    m = re.search(r"\d{4}-\d{2}-\d{2}", f"{p.get('scheduled_date') or ''} {p.get('created') or ''}")
    return m[0] if m else ""


def reels_around(file):
    """Every reel of the client this post file belongs to (calendar + fast lane), oldest first."""
    plan = Path(file).resolve().parent
    plan = plan.parent if plan.name == "fastlane" else plan
    files = [Path(file)] + sorted(plan.glob("*-content-calendar.json")) + sorted(plan.glob("fastlane/fl-*.json"))
    found = {}
    for f in files:
        if f.suffix == ".json" and not f.stem.endswith("-style-map"):
            for p in posts_in(f):
                if p.get("type") == "reel" and reel_date(p):
                    found.setdefault(p.get("id"), p)
    return sorted(found.values(), key=lambda p: (reel_date(p), str(p.get("id"))))


def layer_issues(p, around, o):
    """The five hook layers and the lead that rotates (hook-checks.md section 6). Reels dated before the rule are exempt."""
    if p.get("type") != "reel" or reel_date(p) < o["layers_from"]:
        return []
    op, bad, pid = p.get("opening") or {}, [], p.get("id", "?")
    gone = [k for k in ("picture", "motion", "on_screen", "sound", "verbal", "narrative", "lead") if not str(op.get(k) or "").strip()]
    if gone:
        bad.append(f"opening has no {', '.join(gone)} (all five hook layers and a lead, hook-checks.md section 6)")
    for k in ("on_screen", "narrative"):
        n = len(str(op.get(k) or "").split())
        if n > o[f"{k}_max_words"]:
            bad.append(f"opening {k} is {n} words (max {o[f'{k}_max_words']})")
    lead = op.get("lead")
    if lead and lead not in LEADS:
        bad.append(f"lead '{lead}' is not one of {', '.join(LEADS)}")
    elif lead:
        before = [r for r in around if (reel_date(r), str(r.get("id"))) < (reel_date(p), str(pid))]
        last = (before[-1].get("opening") or {}).get("lead") if before else None
        if before and not last:
            bad.append(f"the reel before it ({before[-1].get('id')}) has no lead on record: look at its first 3 s and write it")
        if last == lead:
            bad.append(f"lead '{lead}' is the same as the reel before it ({before[-1].get('id')})")
        month = [r for r in around if reel_date(r)[:7] == reel_date(p)[:7]]
        same = sum((r.get("opening") or {}).get("lead") == lead for r in month)
        top = max(2, len(month) // 3)   # shortcut: two are allowed in a month of under 9 reels, a strict third would fail the 3rd reel of every month
        if same > top:
            bad.append(f"lead '{lead}' is on {same} of {len(month)} reels this month (max {top})")
    return [f"{pid}: {b}" for b in bad]


def motion_first_second(path):
    """Mean change between frames over the first second (0-255 grey levels, 10 frames a second, small picture)."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-t", "1.1", "-i", str(path), "-vf", "fps=10,scale=90:160,format=gray",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    f = [raw[i:i + 14400] for i in range(0, len(raw) - 14399, 14400)][:11]
    steps = [sum(abs(x - y) for x, y in zip(a, b)) / 14400 for a, b in zip(f, f[1:])]
    return sum(steps) / len(steps) if steps else 0.0


def sound_start(path):
    """Seconds of silence before the first sound; 99 when there is no audio or the first 3 s are silent."""
    has = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0",
                          str(path)], capture_output=True, text=True, check=True).stdout.strip()
    if not has:
        return 99.0
    log = subprocess.run(["ffmpeg", "-i", str(path), "-t", "3", "-vn", "-af", "silencedetect=n=-35dB:d=0.1", "-f", "null", "-"],
                         capture_output=True, text=True, errors="replace").stderr
    m = re.search(r"silence_start: (-?[\d.]+)", log)
    if not m or float(m[1]) > 0.05:
        return 0.0
    end = re.search(r"silence_end: ([\d.]+)", log)
    return float(end[1]) if end and float(end[1]) < 2.95 else 99.0


def cmd_opening(files, F):
    o, bad = F["opening"], []
    for f in map(Path, files):
        move, start = motion_first_second(f), sound_start(f)
        if move < o["frozen_motion_min"]:
            bad.append(f"{f.name}: frozen start (movement {move:.1f} in the first second, floor {o['frozen_motion_min']})")
        if start > o["sound_start_max_s"]:
            bad.append(f"{f.name}: sound starts late ({'none in the first 3 s' if start > 3 else f'{start:.1f} s'}, "
                       f"max {o['sound_start_max_s']} s)")
        sheet = f.with_name(f.stem + "_opening.jpg")
        times = o["frames_s"]
        cmd = ["ffmpeg", "-v", "error", "-y"]
        for t in times:
            cmd += ["-ss", str(t), "-i", str(f)]
        graph = "".join(f"[{i}:v]trim=end_frame=1,scale=360:-2[v{i}];" for i in range(len(times)))
        graph += "".join(f"[v{i}]" for i in range(len(times))) + f"hstack=inputs={len(times)}"
        subprocess.run(cmd + ["-filter_complex", graph, "-frames:v", "1", str(sheet)], check=True)
        print(f"{f.name}: movement {move:.1f}, sound at {start:.1f} s, sheet {sheet}")
    for b in bad:
        print("FAIL", b)
    print("opening check:", "FAIL" if bad else "PASS (script part only: now answer O1-O7 in hook-checks.md from the sheet)")
    return 2 if bad else 0


# ---------------------------------------------------------------- selftest
def selftest(F):
    ok = True

    def t(name, cond):
        nonlocal ok
        ok &= bool(cond)
        print("ok  " if cond else "FAIL", name)
    good = {"id": "c1", "type": "carousel", "hook": "How to post without surprises", "caption": "A caption.",
            "hashtags": ["#a", "#b", "#c", "#d", "#e"],
            "slides": [{"n": i, "headline": f"Line {i} here", "body": "x" if i < 5 else ""} for i in range(1, 6)]}
    t("clean carousel passes", not copy_issues(good, F))
    bad = dict(good, hook="This hook is far too long to pass the eight word rule", hashtags=["#a"],
               caption="Nice #tag", slides=good["slides"][:4] + [{"n": 5, "headline": "Step 5: buy", "body": "more"}])
    msgs = " | ".join(copy_issues(bad, F))
    for frag in ("hook is", "1 hashtags", "inside the caption", "body copy", "numbered prefix"):
        t(f"bad carousel caught: {frag}", frag in msgs)
    t("emoji caught", copy_issues(dict(good, hook="Hi \U0001F680"), F))
    reel = {"id": "r2", "type": "reel", "hashtags": ["#a"] * 5, "hook": " ".join(["word"] * 17),
            "script_beats": {"a": " ".join([" ".join(["word"] * 14) + "."] * 6)}}
    t("17-word spoken reel hook and 14-word sentences pass", not copy_issues(reel, F))
    t("21-word reel hook caught", "hook is 21" in " ".join(copy_issues(dict(reel, hook=" ".join(["word"] * 21)), F)))
    t("long on-screen hook caught", "on-screen" in " ".join(copy_issues(dict(reel, hook_on_screen=" ".join(["word"] * 9)), F)))
    flow = dict(reel, created="2026-12-01", script_beats={"a": " ".join(["The top is for you, like a post, and it gets views, so then."] * 6)})
    t("comma-broken script caught", "short bits" in " ".join(copy_issues(flow, F)))
    defs = dict(reel, created="2026-12-01", script_beats={"a": "The top of the funnel is for people who do not know you yet and they watch it all. "
                "The middle is for people getting to know you and they follow you after a lesson. " + " ".join([" ".join(["word"] * 14) + "."] * 4)})
    t("definition-style points caught", "definitions" in " ".join(copy_issues(defs, F)))
    t("older scripts exempt from flow checks", not any("definitions" in i for i in copy_issues(dict(defs, created="2026-11-30"), F)))
    chop = dict(reel, script_beats={"a": "One chat. One fix. Done now. Try it. Save time."})
    t("choppy script caught", "choppy" in " ".join(copy_issues(chop, F)))
    long = dict(reel, script_beats={"a": " ".join([" ".join(["word"] * 30) + "."] * 6)})
    t("long sentences caught", "over 25" in " ".join(copy_issues(long, F)))
    t("exact source script skips the shape rules", not copy_issues(dict(chop, script_option="exact (owner asked)"), F))
    ta = "நீங்க leads-அ miss பண்றீங்க, ஆனா problem lead இல்ல, reply தான்."   # 10 words, 5 English
    tam = dict(reel, hook="உங்க enquiries எல்லாம் எங்க போகுது தெரியுமா?", script_beats={"a": " ".join([ta] * 8)})
    t("Tamil script counts Tamil words and uses the Tamil numbers", not copy_issues(tam, F) and len(words(ta)) == 10)
    t("video-ல is one word", words("video-ல பாருங்க") == ["video-ல", "பாருங்க"])
    t("Tamil script in English-number shape still fails choppy",
      "choppy" in " ".join(copy_issues(dict(tam, script_beats={"a": "Lead வருது. Reply இல்ல. Miss ஆகுது. Loss தான். Fix பண்ணுங்க."}), F)))
    t("all-Tamil script fails the English share",
      "English" in " ".join(copy_issues(dict(tam, script_beats={"a": " ".join(["நம்ம எல்லாருக்குமே போதுமான அறிவு இருக்கு ஆனா நம்ம யோசிக்கிறது இல்ல."] * 8)}), F)))
    t("Tamil main reel uses 170 words a minute", "max 113 for 40 s" in " ".join(copy_issues(dict(tam, script_beats={"a": " ".join([ta] * 12)}), F)))
    full = dict(reel, script_beats={"a": " ".join([" ".join(["word"] * 15) + "."] * 10)})   # 150 words
    t("main reel over 40 s caught", "150 words" in " ".join(copy_issues(full, F)))
    t("repurposed reels keep source length",
      not copy_issues(dict(full, repurpose_of="rp-01"), F) and not copy_issues(dict(full, id="fl-09"), F))
    t("performance feedback length wins", not copy_issues(dict(full, max_seconds=60), F))
    fl = dict(full, id="fl-10")
    t("approved length covers repurposed reels", "max 107 for 30 s" in " ".join(copy_issues(fl, F, 30)))
    with tempfile.TemporaryDirectory() as d:
        plan = Path(d) / "02-content-plan"
        (plan / "fastlane").mkdir(parents=True)
        cs = plan / "b-content-strategy.md"
        rows = lambda *x: cs.write_text(chr(10).join(x), encoding="utf-8")
        rows("- Reel length: 99 s", "## Performance Feedback 1", "- Reel length: 45 s", "### Proposed, not approved",
             "- Reel length: 15 s", "## Performance Feedback 2", "### Calendar Adjustments", "- Reel length: 30 s (x)")
        t("newest approved length read", approved_length(plan / "fastlane" / "fl-10.json")[0] == 30
          and approved_length(plan / "b-content-calendar.json")[0] == 30)
        rows("## Performance Feedback 1", "### Proposed, not approved", "- Reel length: 15 s")
        t("turned-down length ignored", approved_length(plan / "fastlane" / "fl-10.json")[0] is None)
    with tempfile.TemporaryDirectory() as d:
        fl = Path(d) / "02-content-plan" / "fastlane"
        fl.mkdir(parents=True)
        op = {"picture": "a", "motion": "b", "on_screen": "Can't watch", "sound": "hit", "verbal": "line", "narrative": "a moment", "lead": "visual"}

        def put(i, day, lead, **more):
            (fl / f"fl-{i}.json").write_text(json.dumps({"id": f"fl-{i}", "type": "reel", "created": f"2026-12-{day:02d}", "opening": {**op, "lead": lead, **more}}))
            return issues(i)

        def issues(i):
            f = fl / f"fl-{i}.json"
            return " | ".join(layer_issues(posts_in(f)[0], reels_around(f), F["opening"]))
        t("reel before the rule is exempt", not put(10, 2, "textual", verbal=""))
        t("five layers and a new lead pass", not put(11, 3, "visual"))
        t("same lead as the reel before caught", "same as the reel before it (fl-11)" in put(12, 4, "visual"))
        t("missing layer caught", "no narrative" in put(12, 4, "audio", narrative=""))
        t("long headline and situation caught", "on_screen is 6" in put(12, 4, "audio", on_screen="a b c d e f")
          and "narrative is 13" in put(12, 4, "audio", narrative="a b c d e f g h i j k l m"))
        t("unknown lead caught", "not one of" in put(12, 4, "music"))
        put(12, 4, "audio")
        put(13, 5, "visual")
        put(14, 6, "verbal")
        t("a lead used too often in a month caught", "3 of 6 reels" in put(15, 7, "visual"))
        put(14, 6, "")
        t("previous reel without a lead caught", "fl-14) has no lead on record" in put(15, 7, "narrative"))
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "01-brand").mkdir()
        (Path(d) / "02-content-plan" / "fastlane").mkdir(parents=True)
        (Path(d) / "01-brand" / "b-icp.md").write_text(chr(10).join(
            ("### What owners actually do", "| ID | Behaviour |", "|---|---|", "| B1 | by hand |", "| B2 | late reply |",
             "### Their words", "| B9 | not a behaviour |")), encoding="utf-8")
        ids = behaviour_ids(Path(d) / "02-content-plan" / "fastlane" / "fl-1.json")
        t("behaviour ids read from the profile", ids == {"B1", "B2"})
        t("post without a behaviour caught", behaviour_issue({"id": "x"}, ids) and behaviour_issue({"behaviour": "B9"}, ids))
        t("named behaviour, reasoned none and built posts pass",
          not behaviour_issue({"behaviour": "B2"}, ids) and not behaviour_issue({"behaviour": "none: company news this week"}, ids)
          and not behaviour_issue({"build": {"final": "a.mp4"}}, ids) and not behaviour_issue({"id": "x"}, set()))
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "02-content-plan").mkdir()
        (Path(d) / "02-content-plan" / "b-content-strategy.md").write_text(chr(10).join(
            ("## Angle Map", "| ID | Angle |", "|---|---|", "| A1 | time |", "| A2 | money |", "### This month's picks",
             "| A1 | awareness |", "## Content Constraints", "| A9 | not an angle |")), encoding="utf-8")
        ids = angle_ids(Path(d) / "02-content-plan" / "b-content-calendar.json")
        t("angle ids read from the content strategy", ids == {"A1", "A2"})
        t("missing or doubled angle caught", angle_issue({"id": "x"}, ids) and angle_issue({"angle": "A1, A2"}, ids))
        t("angle without a stage caught", "funnel_stage" in angle_issue({"angle": "A2"}, ids))
        t("one angle and stage, reasoned none, no map pass", not angle_issue({"angle": "A2", "funnel_stage": "awareness"}, ids)
          and not angle_issue({"angle": "none: festival greeting only", "funnel_stage": "awareness"}, ids) and not angle_issue({"id": "x"}, set()))
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "b-content-strategy.md").write_text("**Current stage:** consideration", encoding="utf-8")
        now = current_stage(Path(d) / "b-content-calendar.json")
        t("current stage read", now == "consideration")
        t("later stage caught", "conversion post" in stage_issue({"funnel_stage": "conversion"}, now))
        t("earlier stage, built post and no line pass", not stage_issue({"funnel_stage": "awareness"}, now)
          and not stage_issue({"funnel_stage": "conversion", "build": {"final": "a.mp4"}}, now) and not stage_issue({}, None))
    t("faithful repost ignores the 30 s feedback length",
      "30 s" not in " ".join(copy_issues(dict(full, id="fl-10", fidelity="faithful", max_seconds=30), F, 30)))
    t("and then caught", copy_issues({"id": "r", "type": "reel", "hook": "x", "hashtags": ["#a"] * 5,
                                      "script_beats": {"a": "We start and then stop."}}, F))
    with tempfile.TemporaryDirectory() as d:
        plan = Path(d) / "02-content-plan"
        (plan / "history").mkdir(parents=True)
        (plan / "fastlane").mkdir()
        old = {"month": "November 2026", "posts": [{"id": "reel-01", "scheduled_date": "2026-11-03",
                                                     "hook": "Your week is full of jobs", "cta": "Follow", "caption": "Busy week again."}]}
        (plan / "history" / "b-content-calendar-2026-11.json").write_text(json.dumps(old))
        (plan / "fastlane" / "fl-01.json").write_text(json.dumps({"id": "fl-01", "hook": "Claude can hear now, finally",
                                                                  "caption": "Sound matters here."}))
        new = {"month": "December 2026", "posts": [
            {"id": "reel-01", "scheduled_date": "2026-12-01", "hook": "Your week is full of meetings", "cta": "Follow", "caption": "New one."},
            {"id": "reel-02", "scheduled_date": "2026-12-02", "hook": "Claude can hear now, sadly", "cta": "Follow", "caption": "Busy week again, yes."}]}
        (plan / "b-content-calendar.json").write_text(json.dumps(new))
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cmd_fresh(d, F, save=True)
        out = buf.getvalue()
        t("repeat vs last month caught", "reel-01: same hook opening as 2026-11/reel-01" in out)
        t("repeat vs fast lane caught", "reel-02: same hook opening as fastlane/fl-01" in out)
        t("caption opening repeat caught", "same caption opening" in out)
        t("one-word CTA allowed to repeat", "same CTA" not in out)
        t("failed month not saved", rc == 2 and not (plan / "history" / "b-content-calendar-2026-12.json").exists())
    with tempfile.TemporaryDirectory() as d:
        import io
        import contextlib
        for name, src in (("still.mp4", "color=c=orange:s=180x320"), ("moving.mp4", "testsrc2=s=180x320")):
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", src, "-f", "lavfi", "-i", "sine=f=440", "-t", "3",
                            "-r", "30", "-pix_fmt", "yuv420p", str(Path(d) / name)], check=True)
        with contextlib.redirect_stdout(io.StringIO()):
            still = cmd_opening([str(Path(d) / "still.mp4")], F)
            moving = cmd_opening([str(Path(d) / "moving.mp4")], F)
        t("frozen opening fails", still == 2)
        t("moving opening with sound passes and makes a sheet", moving == 0 and (Path(d) / "moving_opening.jpg").is_file())
    try:
        from PIL import Image, ImageDraw, ImageFont
        import rapidocr_onnxruntime  # noqa: F401
    except ImportError:
        print("skip zones selftest (text reader not installed in this Python)")
        return ok
    with tempfile.TemporaryDirectory() as d:
        font = ImageFont.truetype("arial.ttf", 64)
        for name, y in (("top.png", 90), ("mid.png", 900)):
            im = Image.new("RGB", (1080, 1920), "white")
            ImageDraw.Draw(im).text((200, y), "Hello safe zone", font=font, fill="black")
            im.save(Path(d) / name)
        import io
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            top = cmd_zones([str(Path(d) / "top.png")], "reel", 0.5, F)
            mid = cmd_zones([str(Path(d) / "mid.png")], "reel", 0.5, F)
        t("text in the reel top bar fails", top == 2)
        t("text in the middle passes", mid == 0)
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("copy").add_argument("files", nargs="+")
    fr = sub.add_parser("fresh")
    fr.add_argument("workspace")
    fr.add_argument("--save", action="store_true")
    fr.add_argument("--post", help="check one fast-lane post file instead of the month's calendar")
    zn = sub.add_parser("zones")
    zn.add_argument("files", nargs="+")
    zn.add_argument("--format", required=True, choices=["reel", "story", "carousel", "poster", "cover"])
    zn.add_argument("--every", type=float, default=0.5, help="seconds between video frames read")
    sub.add_parser("opening").add_argument("files", nargs="+")
    sub.add_parser("selftest")
    a, F = ap.parse_args(), load_formats()
    if a.cmd == "copy":
        sys.exit(cmd_copy(a.files, F))
    if a.cmd == "fresh":
        sys.exit(cmd_fresh(a.workspace, F, a.save, a.post))
    if a.cmd == "opening":
        sys.exit(cmd_opening(a.files, F))
    if a.cmd == "zones":
        sys.exit(cmd_zones(a.files, a.format, a.every, F))
    sys.exit(0 if selftest(F) else 2)


if __name__ == "__main__":
    main()
