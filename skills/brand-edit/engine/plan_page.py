"""The edit plan page for pro-edit: every beat of the script with 3 design options from the brand's approved video style.

Usage: python plan_page.py <plan.json> --workspace <client folder> [--out <page.html>] [--auto-pick]
  --auto-pick: no one is asked. One option per beat is chosen by rule (owner's logged picks, else the plan's suggestion,
  else the home shot; leaning toward the reel template in plan "template" and away from the last 2 reels' picks), saved as Claude's picks (<plan>_auto-picks.txt + the picks log, never counted as the owner's lesson),
  and the page is drawn with those picks marked, for the review pack.

plan.json (written by the session in pro-edit step 3):
  {"title": "...", "clip": "<the cut video>", "source": "...", "reel_mode": "talking-head-footage",   (old numbers 1.1-2.2 are read too)
   "template": "R33" (optional: the reel template from reel_templates.py pick),
   "beats": [{"n": 1, "start": 0.0, "end": 1.9, "script": "the words of this beat", "camera": "medium shot",
              "seen_in": "why these options: what the reference reels do at a line like this, with counts",
              "suggested": "A",
              "options": [{"key": "A", "title": "...", "scene_type": "<id in video_style.json>", "kind": "cutaway|overlay|aroll",
                           "recipe": "how it is built, one or two sentences", "ref": "V10-A02", "rules": [13],
                           "repeat_ok": true (optional: a style rule wants this type on every item, e.g. a name card per list item)}, ...3 options]}]}
  Old plans only (3D was removed on 2026-12-03, never plan a new one): an option could be a 3D world shot: {"key": "B", "title": "...", "kind": "cutaway", "world": "W03", "recipe": "..."}
  (no scene_type or ref; the shot must be in video/world/video_world.json and fit reel_mode).
Checks before writing: 3 options per beat, at least one 'aroll' (stay on the speaker) option per beat, every ref is in the
animation library, every scene type is in video_style.json (and fits reel_mode when given), every rule number exists.
The page: a coloured beat timeline, per beat the 3 options (reference frame, scene type, recipe, ref, how often the
reference reels use it), the script with the clip playing that beat, the reason, and a note box. 'Use this' marks a pick;
picks and notes stay in the browser; 'Copy plan' copies the whole plan as text to paste back into the chat.
Exit 0 = written, 2 = the plan has problems (listed).
"""
import html
import json
import os
import re
import time
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
for _p in (_HERE.parents[2] / "conductor" / "scripts", _HERE.parents[3] / "0 Pillars" / "conductor" / "scripts"):
    if (_p / "reel_modes.py").exists():
        sys.path.insert(0, str(_p))
        break
import reel_modes as RM   # noqa: E402  (the 4 reel mode names + old numbers; docs/reel-modes-v2.md)

KINDS = {"aroll": "Speaker + captions", "overlay": "Overlay on the speaker", "cutaway": "Cut-away scene"}
# 'aroll' = the HOME SHOT of the reel mode (video_style.json modes[mode].home); labels follow the mode (added 2026-11-19)
MODE_KINDS = {   # reel modes v2 (2026-11-23): split or full screen is a per-beat choice inside talking-head-footage
    "talking-head-footage": {"aroll": "Speaker + captions (full or split screen)", "overlay": "Card or overlay on the speaker", "cutaway": "Full-frame cut-away"},
    "talking-head-render": {"aroll": "AI presenter + captions", "overlay": "Card on the presenter", "cutaway": "Cut-away scene"},
    "brand-video-footage": {"aroll": "Your footage + captions", "overlay": "Overlay on your footage", "cutaway": "Cut-away scene"},
    "brand-video-render": {"aroll": "Home scene", "overlay": "Overlay on the home scene", "cutaway": "Cut-away scene"},
}


# Built-in scene types: offered in their modes whether or not the brand's video style learned them (owner, 2026-12-16).
# A style that learned its own type with the same id wins (measured timings, example shots).
BUILT_IN = {"text-behind-speaker": {"id": "text-behind-speaker", "name": "Big words behind the speaker", "built_in": True,
                                    "fits_modes": ["talking-head-footage", "talking-head-render"],
                                    "use_when": "a hook, a key word or a number the speaker says; one impact word per beat",
                                    "build_with": "Remotion premium template (pro-edit 'Text behind the speaker')"}}


def scene_types(style):
    """The style's scene types by id, plus the built-in ones it does not have."""
    return {**BUILT_IN, **{t["id"]: t for t in style.get("scene_types", [])}}


def _mode(m):
    """Any stored mode (old number or new name) -> the new name; an unknown one -> None (never crashes on an old log line)."""
    try:
        return RM.norm(m)
    except ValueError:
        return None


def slug_of(style, ws):
    return (style.get("brand") or ws.name).lower()


def picks_log(ws, style):
    return ws / "_system" / "logs" / f"{slug_of(style, ws)}-plan-picks.jsonl"


def learned(ws, style, mode):
    """What the owner picked before in this reel mode: per scene type [times offered, times picked]."""
    lp = picks_log(ws, style)
    stats = {}
    if not lp.exists():
        return stats
    for line in lp.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("event") != "pick" or (mode and _mode(r.get("reel_mode")) != mode) or r.get("picked_by", "owner") != "owner":
            continue   # only the owner's own picks teach
        for st_ in r.get("offered", []):
            stats.setdefault(st_, [0, 0])[0] += 1
        if r.get("picked_scene_type"):
            stats.setdefault(r["picked_scene_type"], [0, 0])[1] += 1
    return stats


def record(plan, picks_text, ws, style, fixes_text=None, by="owner"):
    """The learning: the owner's copied plan (and an optional numbered fix list) become lines of the brand's picks log."""
    chosen, notes, cur = {}, {}, None
    for line in picks_text.splitlines():
        m = re.match(r"\s*Beat (\d+)", line)
        if m:
            cur = int(m.group(1))
        m = re.match(r"\s*Pick: (\w)", line)
        if m and cur is not None:
            chosen[cur] = m.group(1)
        m = re.match(r"\s*Note: (.*)", line)
        if m and cur is not None:
            notes[cur] = m.group(1).strip()
    lp = picks_log(ws, style)
    lp.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for b in plan["beats"]:
        key = chosen.get(b["n"])
        o = next((x for x in b["options"] if x["key"] == key), None)
        rows.append({"event": "pick", "date": time.strftime("%Y-%m-%d"), "plan": plan["title"], "reel_mode": _mode(plan.get("reel_mode")),
                     "beat": b["n"], "script": b["script"], "suggested": b.get("suggested"), "picked": key,
                     "picked_scene_type": (o or {}).get("scene_type") or ("world:" + o["world"] if (o or {}).get("world") else "home" if (o or {}).get("kind") == "aroll" else None),
                     "picked_kind": (o or {}).get("kind"), "followed_suggestion": key == b.get("suggested"), "picked_by": by,
                     "offered": [x.get("scene_type") or "home" for x in b["options"]], "note": notes.get(b["n"], "")})
    for line in (fixes_text or "").splitlines():
        m = re.match(r"\s*(\d+)[.)]\s*(.+)", line)
        if m:
            rows.append({"event": "fix", "date": time.strftime("%Y-%m-%d"), "plan": plan["title"], "reel_mode": _mode(plan.get("reel_mode")),
                         "n": int(m.group(1)), "fix": m.group(2).strip()})
    with lp.open("a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    picked = sum(1 for r in rows if r["event"] == "pick" and r["picked"])
    followed = sum(1 for r in rows if r["event"] == "pick" and r.get("followed_suggestion"))
    print(f"recorded {picked} picks ({followed} followed the suggestion), {sum(1 for r in rows if r['event'] == 'fix')} fixes -> {lp}")




def template_mix(ws, tid):
    """The scene-type mix of the reel template picked for this reel (engine/reel_templates.py pick), {} without one."""
    p = ws / "01-brand" / "style-references" / "video" / "reel_templates.json"
    if not tid or not p.exists():
        return {}
    return next((t["mix"] for t in json.loads(p.read_text(encoding="utf-8"))["templates"] if t["id"] == tid), {})


def recent_types(ws, style, mode, title):
    """Scene types picked (by anyone) in the last 2 other plans of this reel mode: {type: times}."""
    lp = picks_log(ws, style)
    if not lp.exists():
        return {}
    plans = []
    for line in lp.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("event") == "pick" and _mode(r.get("reel_mode")) == mode and r.get("plan") != title:
            if not plans or plans[-1][0] != r["plan"]:
                plans.append((r["plan"], []))
            plans[-1][1].append(r.get("picked_scene_type"))
    out = {}
    for _, ts in plans[-2:]:
        for t in ts:
            if t and t != "home":
                out[t] = out.get(t, 0) + 1
    return out


def auto_pick(plan, ws, style):
    """No human in the loop (owner, 2026-11-19): one option per beat, chosen by rule, same answer every run.
    Order: the owner's logged pick rate for that scene type in this reel mode (only once it was offered 3+ times),
    else the plan's own suggestion, else the home shot. Without owner history, an option gets +0.3 x its share of the reel
    template's mix (plan "template", from reel_templates.py pick) and -0.1 per use in the last 2 reels (max -0.3). A non-home type the owner passed over 3+ times with no pick is skipped,
    and the same non-home type is not used on two beats in a row. The home shot is always offered, so a pick always exists."""
    mode = RM.norm(plan.get("reel_mode"))
    stats = learned(ws, style, mode)
    mix = template_mix(ws, plan.get("template"))
    worn = recent_types(ws, style, mode, plan.get("title"))
    chosen, why, prev = {}, {}, None
    for b in plan["beats"]:
        best = None
        for o in b["options"]:
            key = o.get("scene_type") or ("world:" + o["world"] if o.get("world") else "home")
            home = o.get("kind") == "aroll"
            off, got = stats.get(key, [0, 0])
            if not home and ((off >= 3 and got == 0) or (key == prev and not o.get("repeat_ok"))):
                continue   # the owner keeps passing it over, or the same type as the beat before (unless a style rule asks for it: repeat_ok)
            if off >= 3:
                score, reason = got / off, f"the owner picked it {got} of {off} times in mode {mode}"
            elif o["key"] == b.get("suggested"):
                score, reason = 0.5, "the plan's suggestion (no owner history for it yet)"
            elif home:
                score, reason = 0.3, "the home shot (safe default)"
            else:
                score, reason = 0.2, "an alternative"
            if off < 3 and not home:   # variety (owner, 2026-11-26): lean on this reel's template, away from what the last 2 reels used
                if key in mix:
                    score += 0.3 * mix[key]
                    reason += f"; in template {plan.get('template')} ({mix[key]:.0%} of it)"
                if worn.get(key):
                    score -= min(0.3, 0.1 * worn[key])
                    reason += f"; used {worn[key]}x in the last 2 reels"
            if best is None or score > best[0]:
                best = (score, o, reason)
        chosen[b["n"]] = best[1]["key"]
        why[b["n"]] = best[2]
        prev = None if best[1].get("kind") == "aroll" else (best[1].get("scene_type") or ("world:" + best[1]["world"] if best[1].get("world") else "home"))
    return chosen, why


def auto_text(plan, chosen, why):
    """The picks in the same text the plan page's Copy plan button makes, so record() reads it the same way."""
    lines = [f"EDIT PLAN: {plan['title']} ({len(plan['beats'])} beats) [chosen automatically]"]
    for b in plan["beats"]:
        o = next(x for x in b["options"] if x["key"] == chosen[b["n"]])
        lines.append(f"Beat {b['n']} ({b['start']:.1f}-{b['end']:.1f} s) \"{b['script']}\"")
        lines.append(f"  Pick: {o['key']} · {o['title']} ({o['kind']}{', ' + o['scene_type'] if o.get('scene_type') else ''}"
                     f"{', 3D world ' + o['world'] if o.get('world') else ''}{', ref ' + o['ref'] if o.get('ref') else ''})")
        lines.append(f"  Note: auto: {why[b['n']]}")
    return "\n".join(lines)


def rel(target, page_dir):
    try:
        return Path(os.path.relpath(target, page_dir)).as_posix()
    except ValueError:            # another drive: absolute file URL
        return Path(target).resolve().as_uri()


def problems(plan, style, lib, world=None):
    world = world or {}
    types = scene_types(style)
    rules = {r["n"] for r in style.get("rules", [])}
    mode = RM.norm(plan.get("reel_mode"))
    # owner, 2026-11-20: each reel mode shows examples from its own group's reels (or what that mode borrows when thin), so a
    # mascot reel's board never shows a talking head. use.refs = scene type -> animation ids, written by video-style catalog_sheet.py
    use_refs = (RM.mode_block(style.get("modes"), mode).get("use") or {}).get("refs") or {}
    allowed = {a for v in use_refs.values() for a in v}
    out = []
    for b in plan.get("beats", []):
        tag = f"beat {b.get('n', '?')}"
        opts = b.get("options", [])
        if len(opts) != 3:
            out.append(f"{tag}: needs exactly 3 options, has {len(opts)}")
        if not any(o.get("kind") == "aroll" for o in opts):
            out.append(f"{tag}: one option must be 'aroll' (stay on the home shot of this reel mode)")
        for o in opts:
            if o.get("kind") not in KINDS:
                out.append(f"{tag} {o.get('key')}: kind must be one of {list(KINDS)}")
            if o.get("ref") and o["ref"] not in lib:
                out.append(f"{tag} {o.get('key')}: ref {o['ref']} is not in the animation library")
            elif o.get("ref") and allowed and o["ref"] not in allowed:
                pick = ", ".join(use_refs.get(o.get("scene_type"), [])[:4]) or "none of this type in the group: pick another scene type"
                out.append(f"{tag} {o.get('key')}: ref {o['ref']} is from another reel group than mode {mode}; use one of: {pick}")
            if o.get("world"):   # a 3D world shot (2026-11-20): checked against video_world.json instead of the style
                w = world.get(o["world"])
                if not w:
                    out.append(f"{tag} {o.get('key')}: world shot {o['world']} is not in an approved video_world.json")
                elif mode and mode not in RM.norm_list(w.get("fits_modes", [])):
                    out.append(f"{tag} {o.get('key')}: world shot {o['world']} does not fit reel mode {mode}")
                continue
            t = types.get(o.get("scene_type"))
            if o.get("kind") != "aroll" and not t:
                out.append(f"{tag} {o.get('key')}: scene type {o.get('scene_type')!r} is not in video_style.json")
            if t and mode and mode not in RM.norm_list(t.get("fits_modes", [])):
                out.append(f"{tag} {o.get('key')}: scene type {t['id']} does not fit reel mode {mode}")
            out += [f"{tag} {o.get('key')}: rule {n} is not in the style's rules" for n in o.get("rules", []) if n not in rules]
        for k in ("start", "end", "script"):
            if k not in b:
                out.append(f"{tag}: missing {k}")
    return out


CSS = """
:root{--bg:#f4f5f7;--card:#fff;--line:#e3e6eb;--text:#16181d;--mute:#6b7280;--acc:#2f8cff;--soft:#a8d1ff;--grey:#d9dce2}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:16px}.head{background:var(--card);border-radius:16px;padding:24px;margin-bottom:16px}
h1{font-size:34px;margin:0 0 6px;letter-spacing:-.5px}h1 em{color:var(--acc);font-family:Georgia,serif;font-weight:400}
.meta{color:var(--mute);font-size:13px}.meta b{color:var(--text)}.btns{margin:14px 0}
button{font:inherit;border:1px solid var(--line);background:var(--card);border-radius:999px;padding:6px 14px;cursor:pointer}
button.pick{background:var(--acc);border-color:var(--acc);color:#fff}
.tl{display:flex;gap:3px;margin-top:10px}.tl div{height:30px;border-radius:5px;font-size:12px;display:flex;align-items:center;justify-content:center;cursor:pointer;min-width:18px}
.k-aroll{background:var(--grey)}.k-overlay{background:var(--soft)}.k-cutaway{background:var(--acc);color:#fff}
.legend{font-size:12px;color:var(--mute);margin-top:6px}.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin:0 4px 0 12px}
.beat{background:var(--card);border-radius:16px;padding:20px;margin-bottom:16px;display:grid;grid-template-columns:1fr 360px;gap:20px}
@media(max-width:900px){.beat{grid-template-columns:1fr}}
.beat h2{font-size:20px;margin:0}.beat h2 span{font-size:13px;color:var(--mute);font-weight:400}.chosen{float:right;color:var(--acc);font-size:13px}
textarea{width:100%;min-height:56px;border:1px solid var(--line);border-radius:10px;padding:10px;font:inherit;margin:10px 0}
.opts{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}@media(max-width:700px){.opts{grid-template-columns:1fr}}
.opt{border:1.5px solid var(--line);border-radius:12px;padding:10px;display:flex;flex-direction:column;gap:6px}
.opt.on{border-color:var(--acc);background:#f2f8ff}.opt img{width:100%;aspect-ratio:9/16;object-fit:cover;border-radius:8px;background:#ddd}
.opt b{font-size:14px}.tag{color:var(--acc);font-size:12px}.recipe{font-size:13px}.ref{font-size:12px;color:var(--mute)}
.side .label{font-size:11px;letter-spacing:.08em;color:var(--mute);font-weight:600;margin-top:4px}.script{font-size:18px;margin:4px 0 12px}
.side video{width:100%;max-height:420px;border-radius:12px;background:#000}.why{font-size:13px;color:#374151}.cam{font-size:13px;color:var(--acc)}
"""

JS = """
const PLAN = __PLAN__; const KEY = 'edit-plan-' + PLAN.title;
let st = {}; try { st = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) {}
const keep = () => { try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) {} };
const pick = n => (st[n] && st[n].pick) || PLAN.beats.find(b => b.n == n).suggested || null;
function paint() {
  PLAN.beats.forEach(b => {
    const p = pick(b.n); const o = b.options.find(x => x.key === p);
    document.querySelectorAll(`[data-beat="${b.n}"] .opt`).forEach(el => el.classList.toggle('on', el.dataset.key === p));
    document.querySelector(`[data-beat="${b.n}"] .chosen`).textContent = o ? `Chosen: ${o.key} · ${o.title}` : '';
    const seg = document.querySelector(`.tl [data-n="${b.n}"]`); seg.className = 'k-' + (o ? o.kind : 'aroll');
  });
}
document.querySelectorAll('.opt button').forEach(btn => btn.onclick = () => {
  const n = btn.closest('[data-beat]').dataset.beat; st[n] = st[n] || {}; st[n].pick = btn.closest('.opt').dataset.key; keep(); paint(); });
document.querySelectorAll('textarea').forEach(ta => { const n = ta.closest('[data-beat]').dataset.beat;
  ta.value = (st[n] && st[n].note) || ''; ta.oninput = () => { st[n] = st[n] || {}; st[n].note = ta.value; keep(); }; });
document.querySelectorAll('.side video').forEach(v => { const s = +v.dataset.start, e = +v.dataset.end;
  v.addEventListener('play', () => { if (v.currentTime < s || v.currentTime >= e) v.currentTime = s; });
  v.addEventListener('timeupdate', () => { if (v.currentTime >= e) { v.pause(); v.currentTime = s; } });
  v.addEventListener('loadedmetadata', () => { v.currentTime = s; }); });
document.querySelectorAll('.tl div').forEach(d => d.onclick = () => document.querySelector(`[data-beat="${d.dataset.n}"]`).scrollIntoView({behavior: 'smooth'}));
document.getElementById('copy').onclick = () => {
  const lines = [`EDIT PLAN: ${PLAN.title} (${PLAN.beats.length} beats)`];
  PLAN.beats.forEach(b => { const o = b.options.find(x => x.key === pick(b.n)); const note = (st[b.n] && st[b.n].note || '').trim();
    lines.push(`Beat ${b.n} (${b.start.toFixed(1)}-${b.end.toFixed(1)} s) "${b.script}"`);
    lines.push(o ? `  Pick: ${o.key} · ${o.title} (${o.kind}${o.scene_type ? ', ' + o.scene_type : ''}${o.world ? ', 3D world ' + o.world : ''}${o.ref ? ', ref ' + o.ref : ''})` : '  Pick: none');
    if (note) lines.push(`  Note: ${note}`); });
  const text = lines.join('\\n');
  (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(() => alert('Plan copied: paste it into the chat.'),
    () => { const t = document.createElement('textarea'); t.value = text; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove(); alert('Plan copied: paste it into the chat.'); });
};
paint();
"""


def main():
    a = sys.argv[1:]
    if not a or "--workspace" not in a:
        sys.exit(__doc__)
    plan_p = Path(a[0])
    ws = Path(a[a.index("--workspace") + 1])
    plan = json.loads(plan_p.read_text(encoding="utf-8"))
    vdir = ws / "01-brand" / "style-references" / "video"
    style = json.loads((vdir / "video_style.json").read_text(encoding="utf-8"))
    if "--record" in a:
        picks = Path(a[a.index("--record") + 1]).read_text(encoding="utf-8-sig")
        fixes = Path(a[a.index("--fixes") + 1]).read_text(encoding="utf-8-sig") if "--fixes" in a else None
        record(plan, picks, ws, style, fixes, by="claude" if "--auto" in a else "owner")
        return
    lib = {p.name for p in (vdir / "animations").iterdir() if p.is_dir()} if (vdir / "animations").exists() else set()
    wj = vdir / "world" / "video_world.json"
    wdoc = json.loads(wj.read_text(encoding="utf-8")) if wj.exists() else {}
    world = {s["id"]: s for s in wdoc.get("shots", []) if s.get("status", "approved") == "approved"} if wdoc.get("approved") else {}   # pending shots are never offered
    bad = problems(plan, style, lib, world)
    if bad:
        print("plan has problems:")
        for b in bad:
            print("  -", b)
        sys.exit(2)
    mode = RM.norm(plan.get("reel_mode"))
    auto = "--auto-pick" in a
    if auto:   # nobody is asked: choose, save the picks as Claude's (never the owner's lesson), then draw the page with them marked
        chosen, why = auto_pick(plan, ws, style)
        pt = plan_p.with_name(plan_p.stem + "_auto-picks.txt")
        pt.write_text(auto_text(plan, chosen, why), encoding="utf-8")
        record(plan, pt.read_text(encoding="utf-8"), ws, style, None, by="claude")
        for b in plan["beats"]:
            b["suggested"] = chosen[b["n"]]
            print(f"  beat {b['n']}: {chosen[b['n']]}  ({why[b['n']]})")
    kinds = MODE_KINDS.get(mode, KINDS)
    minfo = RM.mode_block(style.get("modes"), mode)
    home = (minfo.get("home") or {}).get("label")
    picks = learned(ws, style, mode)
    clip = Path(plan["clip"]) if plan.get("clip") else None     # brand-video-render: planned before anything is generated, so no clip yet
    out = Path(a[a.index("--out") + 1]) if "--out" in a else (clip.with_name(clip.stem + "_edit-plan.html") if clip else plan_p.with_suffix(".html"))
    pdir = out.parent
    clip_src = None
    if clip and clip.exists():
        if clip.suffix.lower() != ".mp4":   # browsers rarely play .mov: a small mp4 preview plays in every browser
            prev = pdir / f"{clip.stem}_plan-preview.mp4"
            if not prev.exists():
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-vf", "scale=-2:960", "-c:v", "libx264", "-preset", "veryfast",
                                "-crf", "26", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(prev)], check=False)
            clip_src = prev if prev.exists() else clip
        else:
            clip_src = clip
    types = scene_types(style)
    total = max(b["end"] for b in plan["beats"])
    e = html.escape
    n_reels = len(style.get("sources", [])) or (style.get("pacing") or {}).get("reels")
    warn = []
    tl = "".join(f'<div data-n="{b["n"]}" style="flex:{max(0.4, b["end"] - b["start"]):.2f}" title="{e(b["script"][:80])}">{b["n"]}</div>' for b in plan["beats"])
    beats = []
    for b in plan["beats"]:
        cards = []
        for o in b["options"]:
            t = types.get(o.get("scene_type"), {})
            img = (rel(vdir / "world" / "shots" / o["world"] / "still.jpg", pdir) if o.get("world")
                   else rel(vdir / "animations" / o["ref"] / "still.jpg", pdir) if o.get("ref") else "")
            seen = (f' · seen in {t["seen_in"]} of {n_reels} reels' if n_reels else f' · seen in {t["seen_in"]} reels') if t.get("seen_in") else ""
            kind_label = kinds[o["kind"]] + (f": {home}" if o["kind"] == "aroll" and mode == "brand-video-render" and home else "")
            label = (e(f'3D world {o["world"]}: {world[o["world"]]["name"]} · {kind_label}') if o.get("world")
                     else e(f'{t["name"]} · {kind_label}') if t else e(kind_label))
            rules = " · rule " + ", ".join(str(n) for n in o.get("rules", [])) if o.get("rules") else ""
            key = o.get("scene_type") or ("world:" + o["world"] if o.get("world") else "home" if o["kind"] == "aroll" else None)
            off, got = picks.get(key, [0, 0])
            you = f"You picked this {got} of {off} times it was offered (mode {mode})" if off else ""
            if off >= 3 and got == 0 and b.get("suggested") == o["key"]:
                warn.append(f"beat {b['n']}: suggested {key}, which the owner has passed over {off} times in mode {mode}")
            cards.append(f'<div class="opt" data-key="{e(o["key"])}">' + (f'<img loading="lazy" src="{e(img)}" alt="{e(o.get("ref", ""))}">' if img else "")
                         + f'<b>{e(o["key"])} · {e(o["title"])}</b><div class="tag">{label}</div>'
                         + f'<div class="recipe">{e(o.get("recipe", ""))}</div><div class="ref">{("Ref " + e(o["ref"])) if o.get("ref") else ""}{e(seen)}{e(rules)}</div>'
                         + (f'<div class="ref" style="color:#2f8cff">{e(you)}</div>' if you else "")
                         + '<button>Use this</button></div>')
        media = (f'<video src="{e(rel(clip_src, pdir))}" data-start="{b["start"]}" data-end="{b["end"]}" controls preload="metadata" playsinline></video>'
                 if clip_src else '<div class="why" style="padding:24px;border:1px dashed #cfd5dd;border-radius:12px">No footage yet: this plan decides what gets made.</div>')
        beats.append(f'<section class="beat" data-beat="{b["n"]}"><div><span class="chosen"></span><h2>Beat {b["n"]} <span>{b["start"]:.1f}-{b["end"]:.1f} s</span></h2>'
                     f'<textarea placeholder="Write your plan for this beat, or pick a design below and change it here."></textarea>'
                     f'<div class="label" style="font-size:11px;color:#6b7280;font-weight:600;letter-spacing:.08em">DESIGN OPTIONS</div><div class="opts">{"".join(cards)}</div></div>'
                     f'<div class="side"><div class="label">SCRIPT</div><div class="script">{e(b["script"])}</div>{media}'
                     f'<div class="label">SEEN IN THE REELS</div><div class="why">{e(b.get("seen_in", ""))}</div>'
                     + (f'<div class="cam">Camera: {e(b["camera"])}</div>' if b.get("camera") else "") + '</div></section>')
    thin = minfo.get("evidence") == "thin"
    use = minfo.get("use") or {}
    note = (f'<div class="meta" style="color:#b45309;margin-top:8px">Few example videos of this type ({len(minfo.get("reels", []))}): '
            + (f"pacing and sound come from {use['from']} ({use['why']}); " if use.get("from") else "")
            + "the cards are learned from every reel. Your picks here teach the next plan; uploading more videos of this type makes it better.</div>") if thin else ""
    if auto:
        note += ('<div class="meta" style="color:#2f8cff;margin-top:8px">Picks were chosen automatically, nobody was asked. '
                 'Change a beat and say so in the fix round: your changes are what the next plan learns from.</div>')
    script = JS.replace("__PLAN__", json.dumps(plan, ensure_ascii=False).replace("</", "<\\/"))
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(plan["title"])} edit plan</title><style>{CSS}</style></head><body><div class="wrap"><div class="head">'
            f'<h1>{e(plan["title"])} <em>edit plan</em></h1><div class="meta">' + (f'<b>Clip</b> {e(clip.name)} · ' if clip else '<b>Stage</b> before anything is made · ')
            + f'<b>Length</b> {total:.1f} s · {len(plan["beats"])} beats'
            + (f' · <b>Source</b> {e(plan["source"])}' if plan.get("source") else "") + f' · <b>Style</b> {e(style.get("brand", ""))} video style'
            + (f' · <b>Reel mode</b> {e(mode)}' if mode else "") + (f' · <b>Home shot</b> {e(home)}' if home else "")
            + '</div>' + note + '<div class="btns"><button id="copy" class="pick">Copy plan</button> <span class="meta">Picks and notes are kept in this browser.</span></div>'
            f'<div class="meta" style="font-weight:600;letter-spacing:.06em">BEAT TIMELINE</div><div class="tl">{tl}</div>'
            f'<div class="legend"><i class="k-aroll"></i>{e(kinds["aroll"])}<i class="k-overlay"></i>{e(kinds["overlay"])}<i class="k-cutaway"></i>{e(kinds["cutaway"])}</div></div>'
            + "".join(beats) + "</div><script>" + script + "</script></body></html>")
    out.write_text(page, encoding="utf-8")
    for w in warn:
        print("  WARN", w)
    print(f"{len(plan['beats'])} beats -> {out}")


def _selftest():
    """Built-in text-behind-speaker: allowed in talking modes with no learned type, refused elsewhere; a learned type wins."""
    beat = lambda st: {"n": 1, "start": 0, "end": 2, "script": "x", "options": [{"key": "A", "kind": "aroll", "title": "t"},
            {"key": "B", "kind": "overlay", "title": "t", "scene_type": st}, {"key": "C", "kind": "overlay", "title": "t", "scene_type": st}]}
    empty = {"scene_types": [], "rules": []}
    assert problems({"reel_mode": "talking-head-footage", "beats": [beat("text-behind-speaker")]}, empty, set()) == []
    assert any("does not fit" in x for x in problems({"reel_mode": "brand-video-render", "beats": [beat("text-behind-speaker")]}, empty, set()))
    assert any("not in video_style" in x for x in problems({"reel_mode": "talking-head-footage", "beats": [beat("nope")]}, empty, set()))
    assert scene_types({"scene_types": [{"id": "text-behind-speaker", "name": "Learned"}]})["text-behind-speaker"]["name"] == "Learned"
    print("plan_page selftest OK")


if __name__ == "__main__":
    _selftest() if sys.argv[1:] == ["--selftest"] else main()
