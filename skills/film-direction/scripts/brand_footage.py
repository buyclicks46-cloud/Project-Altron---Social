#!/usr/bin/env python
"""Real · Brand footage (reel_mode brand-video-footage): the film-direction module for this kind.

Its plan is pro-edit's Remotion premium plan.json ("Variant: voiceover over b-roll"): cuts, headlines, grades, words, captions.
Each shot between two cuts is one beat. The client's designed end card starts at the plan's "endCardAt" (seconds): it is
the last beat, it is protected (nothing drawn on it) and it may sit still while the voice talks over it (owner, 2026-12-08).
The shared scripts call this module whenever the plan they are given is such a plan, so the commands stay the same:
  python direction.py seed <plan.json> --out direction.json   (calls seed() below)
  python direction.py check|sheet <direction.json>            (calls check() below)
  python check_motion.py <edit.mp4> --plan <plan.json>        (adds end_card_silence below)
  python brand_footage.py --selftest
Read-only on the plan and the video.
"""
import hashlib, json, subprocess, sys
from pathlib import Path
import numpy as np
import brand_rules
from check_motion import RULES, tc

KIND = "brand_footage"
DRAWN = ("headlines", "doodles", "cards", "stats", "pills", "chips", "strikes")   # template layers that would cover the card


CAPTION_TAIL_S = 0.4   # brand-edit premium Captions.tsx: `until = min(next.start, w.end + 0.4)`; change both together

def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def is_plan(path):
    """A Remotion premium plan (has cuts and words), not a presenter plan (shots with bg)."""
    try:
        p = load(path)
    except (OSError, ValueError):
        return False
    return isinstance(p, dict) and "cuts" in p and "words" in p


def shots(path, video_s=None):
    """Shots in the shape of a presenter plan, for check_motion, review_frames and brand rules."""
    p = load(path)
    total, card = float(p["durationInSeconds"]), p.get("endCardAt")
    end = float(card) if card else total
    at = lambda key: [float(x["at"]) for x in p.get(key) or []]
    dis, burn = at("dissolves"), at("burns")
    near = lambda t, xs: any(abs(t - x) <= 0.05 for x in xs)
    bounds = [0.0] + sorted(float(c) for c in p["cuts"] if 0 < c < end - 1e-6) + [end]
    out = [dict(start=round(a, 3), end=round(b, 3), tr="dissolve" if near(a, dis) else "burn" if near(a, burn) else "cut", bg=dict(kind="footage"))
           for a, b in zip(bounds, bounds[1:])]
    if card:
        out.append(dict(start=round(end, 3), end=round(total, 3), tr="cut", bg=dict(kind="end", protected=True)))
    return out


def tail(path):
    """Seconds at the end that the still-picture rule skips: the protected end card (measured by end_card_silence instead)."""
    p = load(path)
    return float(p["durationInSeconds"]) - float(p["endCardAt"]) if p.get("endCardAt") else 0.5


def _sha(p):
    return hashlib.sha1(json.dumps([p.get("cuts"), p.get("endCardAt"), p.get("durationInSeconds")]).encode()).hexdigest()[:12]


def _over(a, b, s, e):
    return min(b, e) - max(a, s)


def seed(path):
    p, S = load(path), shots(path)
    beats = []
    for i, s in enumerate(S):
        card = s["bg"].get("protected", False)
        line = " ".join(w["text"] for w in p["words"] if _over(w["start"], w["end"], s["start"], s["end"]) > 0.05)
        on_screen = " / ".join(" ".join(l["text"] for l in h["lines"]) for h in p.get("headlines") or [] if _over(h["start"], h["end"], s["start"], s["end"]) > 0.1)
        beats.append(dict(n=i + 1, start=s["start"], end=s["end"], line=line, build=s["bg"]["kind"], source="", on_screen=on_screen,
                          hero="the client's own end card" if card else "", hero_at="full", enter=s["tr"],
                          hold=dict(type="none" if card else "clip", amount="", dir="", what=""), carries="none" if card else "",
                          protected=card, mascot=dict(side="none", pose="none")))
    post = next((x.name[len("premium-"):] for x in Path(path).resolve().parents if x.name.startswith("premium-")), Path(path).resolve().parent.name)
    return dict(post_id=post, kind=KIND, plan=str(path), sb=_sha(p), beats=beats)


def check(dr, plan=None):
    """Plan-time rules for a Brand footage direction sheet (before the Remotion render)."""
    brand = brand_rules.load(plan) if plan else []
    r = brand_rules.loosened(json.loads(RULES.read_text(encoding="utf-8")), brand)
    k, d, fr, B, out = r["kinds"][KIND], r["direction"], r["core"]["frozen_run"], dr["beats"], []

    def missing(b):
        return [why for why, ok in (("hero missing", bool(str(b.get("hero", "")).strip())),
                                    ("hero is only the on-screen words", b.get("protected") or str(b.get("hero", "")).strip() != str(b.get("on_screen", "")).strip()),
                                    ("hold type unknown", (b.get("hold") or {}).get("type") in d["hold_types"]),
                                    ("carries missing (write what carries from the previous shot, or none)", b["n"] == 1 or bool(str(b.get("carries", "")).strip()))) if not ok]
    bad = [f"beat {b['n']}: " + ", ".join(m) for b in B if (m := missing(b))]
    out.append(dict(rule="complete", ok=not bad, measured=f"{len(bad)} of {len(B)} beats incomplete", evidence=bad[:8]))

    fl = k["flash_shot"]
    short = [b for b in B if b["end"] - b["start"] < fl["min_s"] - 1e-6]
    out.append(dict(rule="flash_shot", ok=not short, measured=f"{len(short)} shots shorter than {fl['min_s']} s",
                    evidence=[f"beat {b['n']} ({tc(b['start'])}, {b['end'] - b['start']:.2f} s)" for b in short[:8]]))

    alive = set(d["live_hold_types"]) | {"push", "pan", "drift", "bob"}   # a clip moves by itself; the planner writes none for a still photo
    dead = [b for b in B if not b.get("protected") and (b.get("hold") or {}).get("type") not in alive and b["end"] - b["start"] > d["enter_s"] + fr["max_s"]]
    span = sum(b["end"] - b["start"] for b in B if not b.get("protected")) or 1
    secs = sum(b["end"] - b["start"] - d["enter_s"] for b in dead)
    worst = max((b["end"] - b["start"] - d["enter_s"] for b in dead), default=0)
    out.append(dict(rule="live_hold", ok=secs / span <= fr["max_share"] and worst <= fr["hard_max_s"],
                    measured=f"{len(dead)} shots marked still = {secs / span:.0%} of the reel before the end card, longest {worst:.2f} s",
                    evidence=[f"beat {b['n']} ({tc(b['start'])}, {b['end'] - b['start']:.2f} s): {(b.get('hold') or {}).get('type')}" for b in dead[:8]]))

    if plan:
        p, sp = load(plan), shots(plan)
        off = [f"beat {b['n']}: sheet {tc(b['start'])} to {tc(b['end'])}, plan {tc(s['start'])} to {tc(s['end'])}" for b, s in zip(B, sp)
               if abs(b["start"] - s["start"]) > .01 or abs(b["end"] - s["end"]) > .01]
        changed = [] if dr.get("sb") == _sha(p) else ["the plan's cuts or end card changed after the sheet was written (seed again)"]
        out.append(dict(rule="matches_plan", ok=len(sp) == len(B) and not off and not changed,
                        measured=f"direction has {len(B)} beats, plan has {len(sp)} shots", evidence=(changed + off)[:8]))
        card = p.get("endCardAt")
        if card:   # pro-edit: the client's card carries its own text and phone number; nothing of ours may sit on it
            card, cover = float(card), []
            cover += [f"{key[:-1]} {tc(x['start'])} to {tc(x['end'])} runs onto the card" for key in DRAWN for x in p.get(key) or [] if x["end"] > card + .05]
            W = sorted(p["words"], key=lambda w: w["start"])   # Captions.tsx keeps a word on screen until the next word starts or 0.4 s after its end
            shown = [min(W[i + 1]["start"] if i + 1 < len(W) else 1e9, w["end"] + CAPTION_TAIL_S) for i, w in enumerate(W)]
            cover += [f"caption word '{w['text']}' on screen {tc(w['start'])} to {tc(u)}" for w, u in zip(W, shown) if u > card + .05 and p.get("captions", {}).get("enabled", True)]
            cover += [f"grade {tc(g['start'])} to {tc(g['end'])}" for g in p.get("grades") or [] if g["end"] > card + .05]
            out.append(dict(rule="end_card_clear", ok=not cover, measured=f"end card from {tc(card)}: {len(cover)} things drawn on it", evidence=cover[:8]))
        out += brand_rules.measure(brand, sp)
    return out


def voice_end(video, after, db):
    """Seconds at which the last sound louder than db (RMS over 0.1 s) stops, or None when the file has no sound."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], capture_output=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    if not len(a):
        return None
    w = 800
    loud = [i for i in range(0, len(a) - w + 1, w) if 20 * np.log10(np.sqrt((a[i:i + w] ** 2).mean()) + 1e-9) > db]
    return max([after] + [(i + w) / 8000 for i in loud])


def render_checks(video, video_s, shots_, rules):
    """The protected end card may sit still while the voice talks over it, then at most max_silent_s."""
    card = next((s for s in shots_ if (s.get("bg") or {}).get("protected")), None)
    if not card:
        return []
    k = rules["kinds"][KIND]["end_card"]
    end = voice_end(video, card["start"], k["voice_db"])
    if end is None:
        return [dict(rule="end_card_silence", ok=False, measured="the file has no sound: cannot tell when the voice stops", evidence=[])]
    silent = max(0.0, video_s - end)
    return [dict(rule="end_card_silence", ok=silent <= k["max_silent_s"] + 1e-6,
                 measured=f"end card {tc(card['start'])} to {tc(video_s)}: the voice talks over it until {tc(min(end, video_s))}, then it sits silent {silent:.2f} s (limit {k['max_silent_s']} s)",
                 evidence=[f"{tc(min(end, video_s))} to {tc(video_s)} ({silent:.2f} s)"] if silent > k["max_silent_s"] + 1e-6 else [])]


def selftest():
    import tempfile, wave
    plan = dict(durationInSeconds=10.0, endCardAt=7.0, cuts=[0.08, 1.0, 2.5, 4.0, 5.5], dissolves=[dict(at=2.5)],
                words=[dict(text="come", start=0.1, end=0.9), dict(text="now", start=5.6, end=6.5)],
                headlines=[dict(start=0.1, end=0.9, lines=[dict(text="COME")])], grades=[dict(start=0, end=7.0, filter="x")], captions={})
    with tempfile.TemporaryDirectory() as t:
        pp = Path(t) / "premium-fl-01" / "src" / "plan.json"
        pp.parent.mkdir(parents=True)
        pp.write_text(json.dumps(plan), encoding="utf-8")
        assert is_plan(pp) and not is_plan(Path(t) / "none.json") and tail(pp) == 3.0
        S = shots(pp)
        assert [s["tr"] for s in S][:4] == ["cut", "cut", "cut", "dissolve"] and S[-1]["bg"] == dict(kind="end", protected=True) and len(S) == 7
        dr = seed(pp)
        assert dr["post_id"] == "fl-01" and dr["beats"][1]["on_screen"] == "COME" and dr["beats"][-1]["protected"]
        res = lambda: {r["rule"]: r for r in check(dr, str(pp))}
        assert not res()["complete"]["ok"] and res()["matches_plan"]["ok"] and res()["end_card_clear"]["ok"]
        assert not res()["flash_shot"]["ok"] and "beat 1" in res()["flash_shot"]["evidence"][0]   # the 0.08 s first shot
        for b in dr["beats"][:-1]:
            b.update(hero=f"the room {b['n']}", carries="none")
        assert res()["complete"]["ok"] and res()["live_hold"]["ok"]
        dr["beats"][2]["hold"]["type"] = "none"   # a 1.5 s still photo
        assert not res()["live_hold"]["ok"]
        plan["words"][1]["end"] = 6.7                 # spoken until 6.7 s, but the template keeps it on screen to 7.1 s: onto the card
        pp.write_text(json.dumps(plan), encoding="utf-8")
        assert not res()["end_card_clear"]["ok"]
        plan["cuts"].append(6.0)
        pp.write_text(json.dumps(plan), encoding="utf-8")
        assert not res()["matches_plan"]["ok"]
        wav = Path(t) / "v.wav"   # 8 s of tone (the voice), then 2 s of silence
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(8000)
            w.writeframes((np.r_[np.sin(np.arange(64000) / 3) * 8000, np.zeros(16000)]).astype(np.int16).tobytes())
        rules = dict(kinds={KIND: dict(end_card=dict(voice_db=-40, max_silent_s=1.0))})
        card = [dict(start=7.0, end=10.0, bg=dict(kind="end", protected=True))]
        r = render_checks(wav, 10.0, card, rules)[0]
        assert not r["ok"] and "2.00 s" in r["measured"], r
        assert render_checks(wav, 8.9, card, rules)[0]["ok"] and render_checks(wav, 10.0, card[:0], rules) == []
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        sys.exit(__doc__)
