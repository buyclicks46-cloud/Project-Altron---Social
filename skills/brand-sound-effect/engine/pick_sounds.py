#!/usr/bin/env python3
"""STEPS 2-3 - for every moment: search the whole sound pool (all pickable sounds in the edit-asset library), LISTEN with earshot, pick the best one.
If no library sound passes the listening check: search Openverse (free sounds), listen again; then, only with --elevenlabs <client folder> and that
client's sound settings allowing it, ElevenLabs sound generation (paid), listened to too; last resort: a code-made sound from earshot's bank.
A moment where nothing passes stays EMPTY (less is better).

Run with the torch venv (soundeffects-venv: transformers + numpy; CLAP text model):
  python pick_sounds.py --moments work/moments.json --context <client>/style-references/_brand_context.json --workdir work
        [--dont "neon,glow"] [--guidelines <brand-guidelines.md>] [--per-moment 3] [--rights cc0-author-claim]
        [--no-openverse] [--no-generate] [--no-listen] [--licenses cc0,pdm]
Env: EARSHOT_PY (earshot venv python), EDIT_ASSET_LIBRARY (library folder), HF_HOME (CLAP model cache).
Writes in <workdir>: picks.json (everything, incl. rejected candidates), events.json + picked-library.json (for build_sfx_track.py).
"""
import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np

import pool as P
_HERE = Path(__file__).resolve()
for _p in (_HERE.parents[2] / "conductor" / "scripts", _HERE.parents[3] / "0 Pillars" / "conductor" / "scripts"):
    if (_p / "reel_modes.py").exists():
        sys.path.insert(0, str(_p))
        break
import reel_modes as RM   # noqa: E402  (the 4 reel mode names + old numbers; docs/reel-modes-v2.md)

EARSHOT_DEFAULT = str(Path.home() / ".claude-video-skills-data" / "earshot" / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
HF_DEFAULT = str(Path.home() / ".claude-vision-data" / "hf")
MAX_MS = {"cut": 1800, "ui": 800, "accent": 2500, "shutter": 1500, "hit": 3500, "build": 5000}
OK_VERDICTS = ("strong", "plausible")
HERE = Path(__file__).resolve().parent
HOOK_MS = 1000      # a hit this early is the hook's: it gets a second sound under it


def reuse_penalty(n):
    """A sound already used n times: every further use costs more, so the picks rotate instead of sticking to one (fl-14 had one camera click 12 times)."""
    return 0.6 + 0.15 * (n - 1) if n else 0.0


def earshot_py():
    p = os.environ.get("EARSHOT_PY") or EARSHOT_DEFAULT
    if not Path(p).exists():
        sys.exit(f"blocked_missing_dependency: earshot python not found at {p} (set EARSHOT_PY to the earshot repo's .venv python)")
    return p


def clap_text(queries):
    """CLAP text embeddings (same model as the library analysis); None if the model cannot load (then the semantic term is skipped, with a warning)."""
    try:
        if not os.environ.get("HF_HOME") and Path(HF_DEFAULT).exists():
            os.environ["HF_HOME"] = HF_DEFAULT
        import torch
        from transformers import ClapModel, ClapProcessor
        name = "laion/clap-htsat-unfused"
        model, proc = ClapModel.from_pretrained(name).eval(), ClapProcessor.from_pretrained(name)
        with torch.no_grad():
            o = model.get_text_features(**proc(text=list(queries), return_tensors="pt", padding=True))
        e = o if torch.is_tensor(o) else o.pooler_output
        return (e / e.norm(dim=-1, keepdim=True)).numpy()
    except Exception as ex:
        print(f"WARN: CLAP text model unavailable ({str(ex)[:80]}); ranking without the semantic term", file=sys.stderr)
        return None


def listen(items, wd, tag):
    """Batch every candidate through earshot (one model load). items: [{id,file,query,realness?}] -> {id: result}"""
    if not items:
        return {}
    inp, outp = Path(wd) / f"listen_{tag}_in.json", Path(wd) / f"listen_{tag}_out.json"
    inp.write_text(json.dumps(items, indent=1), encoding="utf-8")
    r = subprocess.run([earshot_py(), str(HERE / "listen.py"), str(inp), str(outp)], capture_output=True, text=True)
    if r.returncode != 0 or not outp.exists():
        sys.exit(f"blocked_tool_error: earshot listening failed\n{(r.stderr or r.stdout)[-600:]}")
    return json.loads(outp.read_text(encoding="utf-8"))


def accepted(res):
    return bool(res) and "error" not in res and res.get("verdict") in OK_VERDICTS and res.get("clip_frac", 0) < 0.001 and res.get("dur_ms", 0) >= 40


def listen_bonus(res):
    b = 0.12 * min(max(res.get("z", 0), 0), 5)
    if str(res.get("real", "")).startswith("code") or "synth" in str(res.get("real", "")).lower():
        b -= 0.3
    return b


def dur_fit(role, dur, style_ring=None):
    """Inside the role's window, or (with a learned video style) near how long that role rings in the reference reels."""
    lo, hi = P.ROLE_DUR.get(role, (0.1, 5))
    if style_ring:   # learned: a sound far longer than the references' is the explosion-on-a-text-pop mistake, so it costs more
        lo, hi = max(lo, style_ring[0] / 1000 * 0.5), min(hi, max(style_ring[-1] / 1000 * 3, lo + 0.2))
        return 0.0 if lo <= dur <= hi else -0.4 - 0.4 * min(3.0, float(np.log2(max(dur / hi, lo / max(dur, 1e-3)))))
    return 0.0 if lo <= dur <= hi else -0.4


def style_sound(path, mode=None):
    """The sound map learned by /video-style (video_style.json): per role how often it is used and how long it rings.
    With a reel mode: the map /video-style chose for it (modes[mode].use: own reels, else the sibling mode, else pooled, else all
    reels; shared intelligence 2026-11-19), else that mode's own map when it has enough reference reels, else the overall map."""
    if not path or not Path(path).exists():
        return None, "none"
    st = json.loads(Path(path).read_text(encoding="utf-8"))
    mode = RM.norm(mode)
    m = RM.mode_block(st.get("modes"), mode)
    use = m.get("use") or {}
    if mode and (use.get("sound") or {}).get("roles"):
        return use["sound"]["roles"], f"reel mode {mode}: {use.get('from')} ({use.get('why')})"
    if mode and m.get("evidence") == "ok" and (m.get("sound") or {}).get("roles"):
        return m["sound"]["roles"], f"reel mode {mode}"
    why = f"overall (mode {mode} has few reference reels)" if mode else "overall"
    return (st.get("sound_map") or {}).get("roles") or None, why


def rank_pool(moment, pl, bp, qvec, used, prev_type, rights, ring=None, ab=None):
    R, tw, mw = bp["R"], bp["tw"], bp["mw"]
    types = P.role_types(R, moment["role"])
    cands = [c for c in pl if c["type"] in types and c["type"] not in bp["avoid"] and tw.get(c["type"], 0) >= R["min_type_weight"]
             and (not rights or c["rights"] == rights)]
    if not cands:                                                    # the brand rules are too strict for this role: relax the weight floor, never the DON'T list
        cands = [c for c in pl if c["type"] in types and c["type"] not in bp["avoid"] and (not rights or c["rights"] == rights)]
    if not cands:
        return []
    sem = np.zeros(len(cands))
    if qvec is not None:
        cos = np.array([float(c["emb"] @ qvec) for c in cands])
        sem = (cos - cos.mean()) / (cos.std() + 1e-6)
    out = []
    srcs = {c.get("source", "built-in") for c in cands}
    for c, s in zip(cands, sem):
        base = tw[c["type"]] * c["conf"] + 0.5 * (mw.get(c["mood"], 0) + 0.5 * mw.get(c["mood2"], 0))
        score = base + 0.35 * float(s) + dur_fit(moment["role"], c["dur"], ring)
        if c.get("pack") == "reel-harvest":
            score += 0.25                                             # owner 2026-11-20: sounds the reference reels use now are preferred when they fit
        score += P.ab_bonus(ab, moment["role"], c, srcs)               # built-in vs competitor A/B record (2026-11-23)
        score -= reuse_penalty(used[c["id"]])                         # vary the sounds: never the same file twice if there is another way
        if c["type"] == prev_type:
            score -= 0.15
        out.append((score, c))
    return sorted(out, key=lambda t: -t[0])


def mmr_top(ranked, k, lam=0.7):
    """Top k that are good AND different from each other (so the three candidates are not three near-identical sounds)."""
    if not ranked:
        return []
    sc = np.array([s for s, _ in ranked])
    sc = (sc - sc.min()) / (np.ptp(sc) + 1e-9)
    chosen, rest = [], list(range(len(ranked)))
    while rest and len(chosen) < k:
        best = max(rest, key=lambda i: lam * sc[i] - (1 - lam) * max((float(ranked[i][1]["emb"] @ ranked[j][1]["emb"]) for j in chosen), default=0.0))
        chosen.append(best)
        rest.remove(best)
    return [ranked[i] for i in chosen]


def licence_of(c):
    if c.get("source") == "openverse":
        return f"{c['license'].upper()} {c.get('license_version') or ''}".strip() + " (Openverse)"
    if c.get("source") == "generated":
        return "generated in code (earshot bank)"
    if c.get("source") == "elevenlabs":
        return "generated by ElevenLabs on the client's account (its terms)"
    return {"cc0-author-claim": "CC0 (pack author's claim)"}.get(c["rights"], c["rights"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--moments", required=True)
    ap.add_argument("--context", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--dont", default="")
    ap.add_argument("--guidelines")
    ap.add_argument("--per-moment", type=int, default=3)
    ap.add_argument("--rights", help="only library sounds with this rights_status (default: all)")
    ap.add_argument("--licenses", default="cc0,pdm", help="Openverse licences allowed (add 'by' for CC-BY)")
    ap.add_argument("--no-openverse", action="store_true")
    ap.add_argument("--no-generate", action="store_true")
    ap.add_argument("--elevenlabs", metavar="WORKSPACE", help="the client folder: allows ElevenLabs sound generation (paid) for moments the library and Openverse could not fill, when its sound settings say elevenlabs: true")
    ap.add_argument("--no-listen", action="store_true", help="skip earshot (dry ranking only; nothing is verified by listening)")
    ap.add_argument("--style", help="the brand's video_style.json: sounds ring about as long as that role does in the reference reels")
    ap.add_argument("--mode", help="reel mode (brand-video-render, brand-video-footage, talking-head-render, talking-head-footage; old 1.1-2.2 read too): use that mode's sound map; default: the reel_mode moments.py stored")
    a = ap.parse_args()
    mode = a.mode or json.loads(Path(a.moments).read_text(encoding="utf-8")).get("reel_mode")
    learned, which = style_sound(a.style, mode)
    if a.style:
        print(f"video style sound map ({which}): {learned or 'none in this style (re-run /video-style with sound_map.py)'}")

    wd = Path(a.workdir)
    wd.mkdir(parents=True, exist_ok=True)
    M = json.loads(Path(a.moments).read_text(encoding="utf-8"))
    moments = M["moments"]
    ctx = json.loads(Path(a.context).read_text(encoding="utf-8"))
    bp = P.brand_profile(ctx, a.dont, a.guidelines)
    pl = P.pickable_pool(bp["R"], None, bp["slug"], RM.norm(mode) if mode else None)
    ab = P.ab_stats(bp["slug"], RM.norm(mode) if mode else None)
    print(f"pool: {len(pl)} pickable sounds | brand {bp['slug'] or '?'} energy {bp['energy']} | blocked types: {bp['avoid'] or 'none'}")

    qvecs = clap_text([P.ROLE_TEXT[m["role"]] + (f" ({m['label']})" if m.get("label") and m["source"] == "manual" else "") for m in moments])
    used, prev_type, state = Counter(), None, {}
    for i, m in enumerate(moments):                                   # --- step 2: library candidates per moment
        ring = ((learned or {}).get(m["role"]) or {}).get("ring_ms") or None
        ranked = rank_pool(m, pl, bp, None if qvecs is None else qvecs[i], used, prev_type, a.rights, ring if ring and len(ring) == 3 else None, ab)
        top = mmr_top(ranked, a.per_moment)
        state[m["id"]] = dict(moment=m, cands=[dict(source="library", score=round(s, 3), id=c["id"], name=c["name"], file=c["path"], type=c["type"], dur_ms=int(c["dur"] * 1000),
                                                    sync_ms=c["sync_ms"], rights=c["rights"], pack=c["pack"]) for s, c in top], notes=[])
        if top:
            used[top[0][1]["id"]] += 1
            prev_type = top[0][1]["type"]
    # --- step 3: listen to every candidate (one earshot run)
    def run_listen(tag, getter):
        items = []
        for mid, st in state.items():
            for k, c in enumerate(getter(st)):
                c["lid"] = f"{mid}.{tag}{k}"
                items.append(dict(id=c["lid"], file=c["file"], query=P.ROLE_TEXT[st["moment"]["role"]], realness=(tag != "g")))
        res = listen(items, wd, tag) if items and not a.no_listen else {}
        for st in state.values():
            for c in getter(st):
                c["listen"] = res.get(c["lid"], {} if a.no_listen else {"error": "not listened"})
        return len(items)

    n = run_listen("L", lambda st: [c for c in st["cands"] if c["source"] == "library"])
    print(f"listened to {n} library candidates")

    def best(st):
        ok = [c for c in st["cands"] if (a.no_listen or accepted(c.get("listen")))]
        return max(ok, key=lambda c: c["score"] + (0 if a.no_listen else listen_bonus(c["listen"]))) if ok else None

    need_ov = [mid for mid, st in state.items() if best(st) is None]
    if need_ov and not a.no_openverse and not a.no_listen:             # --- fallback 1: Openverse
        import openverse
        for mid in need_ov:
            st = state[mid]
            role = st["moment"]["role"]
            try:
                found = openverse.fetch(role, wd / "candidates" / mid, a.licenses, 6000 if role == "build" else 2000, a.per_moment)
            except Exception as ex:
                st["notes"].append(f"Openverse failed: {str(ex)[:80]}")
                found = []
            for f in found:
                st["cands"].append(dict(source="openverse", score=0.0, name=f["title"], file=f["file"], license=f["license"], license_version=f.get("license_version"),
                                        license_url=f.get("license_url"), page=f.get("page"), creator=f.get("creator"), dur_ms=f.get("duration_ms"), search_term=f.get("search_term")))
        print(f"Openverse searched for {len(need_ov)} moment(s) the library could not fill")
        run_listen("O", lambda st: [c for c in st["cands"] if c["source"] == "openverse"])
    need_el = [mid for mid, st in state.items() if best(st) is None]
    if need_el and a.elevenlabs and not a.no_listen:                  # --- fallback 2: ElevenLabs sound generation (paid, opt-in)
        import el_sound
        if not el_sound.allowed(a.elevenlabs):
            print("ElevenLabs generation skipped: this client's sound settings do not allow it (/brand-audio sets them)")
        else:
            for mid in need_el:
                st = state[mid]
                role = st["moment"]["role"]
                ring = ((learned or {}).get(role) or {}).get("ring_ms")
                ms = ring[1] if ring and len(ring) == 3 else min(MAX_MS.get(role, 1500), 1500)
                try:
                    info = el_sound.generate(role, wd / "candidates" / mid / f"el_{role}.wav", a.elevenlabs, ms)
                    st["cands"].append(dict(source="elevenlabs", score=0.0, name=f"ElevenLabs: {info['prompt']}", file=info["file"]))
                except Exception as ex:
                    st["notes"].append(f"ElevenLabs failed: {str(ex)[:80]}")
            run_listen("E", lambda st: [c for c in st["cands"] if c["source"] == "elevenlabs"])
            print(f"ElevenLabs generated a sound for {len(need_el)} moment(s) (paid, ElevenLabs credits)")
    need_gen = [mid for mid, st in state.items() if best(st) is None]
    if need_gen and not a.no_generate and not a.no_listen:             # --- fallback 3: a code-made sound
        for mid in need_gen:
            st = state[mid]
            role = st["moment"]["role"]
            out = wd / "candidates" / mid / f"gen_{role}.wav"
            r = subprocess.run([earshot_py(), str(HERE / "gen_sound.py"), "--role", role, "--out", str(out)], capture_output=True, text=True, cwd=str(HERE))
            if r.returncode == 0 and out.exists():
                info = json.loads(r.stdout.strip().splitlines()[-1])
                st["cands"].append(dict(source="generated", score=0.0, name=info["bank_id"], file=str(out), bank_id=info["bank_id"]))
            else:
                st["notes"].append(f"could not generate: {(r.stderr or r.stdout)[-80:]}")
        run_listen("g", lambda st: [c for c in st["cands"] if c["source"] == "generated"])
        print(f"generated a code-made sound for {len(need_gen)} moment(s)")

    # --- choose, vary, write
    picks, skipped, events, lib, used_ids = [], list(M.get("skipped", [])), [], {}, Counter()
    last_id = None
    for mid in sorted(state, key=lambda k: state[k]["moment"]["at_ms"]):
        st = state[mid]
        m = st["moment"]
        ok = [c for c in st["cands"] if (a.no_listen or accepted(c.get("listen")))]
        ok.sort(key=lambda c: -(c["score"] + (0 if a.no_listen else listen_bonus(c["listen"])) - reuse_penalty(used_ids[c.get("id")])
                                 - (0.6 if c.get("id") and c["id"] == last_id else 0)      # never twice in a row if there is another way
                                 + (0.2 if c["source"] == "library" else 0)))
        if not ok:
            seen = [f"{c['name'][:28]} ({c.get('listen', {}).get('verdict', '?')}, z {c.get('listen', {}).get('z', '?')})" for c in st["cands"][:3]]
            skipped.append(dict(id=mid, at_ms=m["at_ms"], role=m["role"], label=m["label"], reason="no sound passed listening: " + "; ".join(seen) if seen else "no candidate found"))
            picks.append(dict(moment=m, chosen=None, candidates=st["cands"], notes=st["notes"]))
            continue
        c = ok[0]
        last_id = c.get("id")
        if last_id:
            used_ids[last_id] += 1
        key = f"{mid}_{m['role']}"

        def entry(c):
            typ, sync = c.get("type"), c.get("sync_ms")
            return {"file": os.path.abspath(c["file"]), "gain_db": P.gain_for(bp, typ or ("whoosh" if m["role"] == "cut" else "impact")),
                    "rights": licence_of(c), "sync_ms": sync, "align": (None if sync is not None else "end" if m["role"] == "build" else "peak" if m["role"] in ("hit", "ui", "shutter") else None),
                    "max_ms": MAX_MS.get(m["role"], 3000), "source": c["source"], "asset_id": c.get("id"), "title": c["name"],
                    "credit": (f"{c.get('creator') or 'unknown'} - {c['name']} ({c.get('page')})" if c["source"] == "openverse" else None),
                    "license_url": c.get("license_url")}

        lib[key] = entry(c)
        ev = dict(sfx=key, at_ms=m["at_ms"], moment=mid, role=m["role"], label=m["label"], **({"side": m["side"]} if m.get("side") else {}))
        under = next((x for x in ok[1:] if x["file"] != c["file"]), None) if m["role"] == "hit" and m["at_ms"] <= HOOK_MS else None
        if under:                                                     # the hook's hit is two sounds in one: the pick plus a second that also passed listening
            lib[key + "_under"] = entry(under)
            ev["under"] = key + "_under"
        events.append(ev)
        picks.append(dict(moment=m, chosen=dict(key=key, source=c["source"], name=c["name"] + (f" + {under['name']} under it" if under else ""), file=c["file"],
                                                 asset_id=c.get("id"), type=c.get("type"), licence=licence_of(c) + (f" + {licence_of(under)}" if under else ""), sync_ms=c.get("sync_ms"), earshot=c.get("listen")), candidates=st["cands"], notes=st["notes"]))
    (wd / "picks.json").write_text(json.dumps(dict(brand=bp["slug"], pool=len(pl), picks=picks, skipped=skipped), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    (wd / "events.json").write_text(json.dumps(events, indent=1, ensure_ascii=False), encoding="utf-8")
    (wd / "picked-library.json").write_text(json.dumps(lib, indent=1, ensure_ascii=False), encoding="utf-8")
    for p in picks:
        c, m = p["chosen"], p["moment"]
        print(f"{m['id']} {P.mmss(m['at_ms'])} {m['role']:<8} -> " + (f"{c['source']:<9} {c['name'][:34]:<34} z {c['earshot'].get('z') if c['earshot'] else '-'}  {c['licence']}" if c else "EMPTY (see skipped)"))
    print(f"{len(events)} placed, {len(skipped)} skipped -> {wd}")


if __name__ == "__main__":
    main()
