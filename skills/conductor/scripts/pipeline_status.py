"""Where is this brand in the pipeline, and what runs next?

Reads references/pipeline-map.json (generated from the production map + skill contracts —
never edit it by hand) and looks at the brand workspace on disk. Stdlib only.

    python pipeline_status.py                      # workspace = current folder, slug = its name
    python pipeline_status.py --workspace <dir> [--slug <slug>] [--json]
    python pipeline_status.py --writes <artifact>  # which skill produces an artifact
    python pipeline_status.py --preflight <skill>  # READY or STOPPED for that step (shared check in harness-layer); exit 2 = STOPPED
    python pipeline_status.py --savecheck <skill>  # after the step: PASS or FAIL on the files it owns (harness-layer H4); exit 2 = FAIL

Exit 0 always for the status report (not a gate); only --preflight exits 2. Statuses:
  done     every artifact the step writes exists (and none of its inputs is newer)
  stale    done, but an input it read changed after it ran — re-run it
  ready    every HARD input exists — this step can run now
  blocked  a HARD input is missing — the report names the file
"""
import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.join(HERE, "..", "references", "pipeline-map.json")
PROFILES = os.path.join(HERE, "..", "references", "profiles.json")
PLACEHOLDER = re.compile(r"\{[^}]+\}")
ADDED_LATER = {"layer-table", "brand-tags"}  # the image table; a brand whose other outputs predate it gets a warning, not a re-run
TABLE_START = 1793811600  # 2026-11-04 22:30 IST, when the table shipped
# A step with nothing to do for this brand (video-style with no reels or stories) writes one line
# `status: not_needed (reason)` at the top of its .md instead of its full output. That counts as done, so the chain moves on.
NOT_NEEDED = re.compile(r"\A(?:#[^\n]*\n)?\s*status:\s*not_needed\b", re.I)

sys.path.insert(0, os.path.join(HERE, "..", "..", "scrape-provider", "scripts"))
try:
    from scrape_job import get_secret as _scrape_secret  # reuse scrape-provider's own lookup, don't fork it
except ImportError:
    _scrape_secret = None


def load_map():
    with open(MAP, encoding="utf-8") as f:
        return json.load(f)


def pick_profile(have, forced):
    """A profile (references/profiles.json) selected by --profile, or by an intake key on disk. None = full map."""
    try:
        with open(PROFILES, encoding="utf-8") as f:
            profiles = json.load(f).get("profiles", [])
    except (OSError, ValueError):
        return None
    intake = {}
    if have.get("onboarding-intake"):
        try:
            intake = json.loads(read(have["onboarding-intake"][0]))
        except ValueError:
            pass
    for p in profiles:
        if forced == p["id"]:
            return p
        w = p.get("when", {})
        node = intake
        for part in w.get("intake_key", "").split("."):
            node = node.get(part) if isinstance(node, dict) else None
        if w.get("intake_key") and node in w.get("in", []):
            return p
    return None


def producer_for(aid, art, artifacts, profile):
    """Who writes this artifact for this brand, after the profile's producer swap and extra writes."""
    swap = profile.get("replace_producer", {}) if profile else {}
    for src, more in (profile.get("extra_writes", {}) if profile else {}).items():
        if aid in more:
            return swap.get(src) or artifacts[src]["producer"]
    return swap.get(aid, art["producer"])


def files_for(ws, slug, path):
    pat = PLACEHOLDER.sub("*", path.replace("{slug}", slug).replace("{brand_slug}", slug))
    return sorted(glob.glob(os.path.join(ws, pat)))


def yaml_block(text):
    """Flat `key: value` pairs from the last ```yaml block (enough for the Downstream Data / goal-plan blocks)."""
    blocks = re.findall(r"```ya?ml\s*\n(.*?)```", text, re.S)
    out = {}
    for line in (blocks[-1] if blocks else "").splitlines():
        m = re.match(r"^([A-Za-z_][\w]*):\s*(.*?)\s*$", line)
        if m:
            v = m.group(2).strip().strip("'\"")
            if v.startswith("[") and v.endswith("]"):
                v = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
            out[m.group(1)] = v
    return out


def read(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read()
    except OSError:
        return ""


def key_present(path, key):
    if path.endswith(".json"):
        try:
            node = json.loads(read(path))
        except ValueError:
            return False
        def find(n, parts):  # a key may sit inside a list of records (e.g. content-calendar posts[].caption)
            if not parts:
                return True
            if isinstance(n, list):
                return any(find(x, parts) for x in n)
            return isinstance(n, dict) and (find(n[parts[0]], parts[1:]) if parts[0] in n
                                            else any(find(v, parts) for v in n.values() if isinstance(v, list)))
        return find(node, key.split("."))
    return key.split(".")[-1].lower() in read(path).lower()


def status(ws, slug, forced=None):
    pm = load_map()
    A = pm["artifacts"]
    have = {aid: files_for(ws, slug, a["path"]) for aid, a in A.items()}
    mtime = {aid: min(os.path.getmtime(f) for f in fs) for aid, fs in have.items() if fs}
    newest = {aid: max(os.path.getmtime(f) for f in fs) for aid, fs in have.items() if fs}
    skipped = {aid for aid, fs in have.items() if fs and A[aid]["path"].endswith(".md") and NOT_NEEDED.match(read(fs[0])[:300])}

    audit = yaml_block(read(have["channel-audit"][0])) if have.get("channel-audit") else {}
    plan = yaml_block(read(have["goal-plan"][0])) if have.get("goal-plan") else {}
    locked = audit.get("channel_decision_status") == "locked"
    channels = {c for c in (audit.get("primary_channel"), audit.get("secondary_channel")) if c and c != "none" and locked}
    tracks = set(plan.get("tracks_active") or [])
    profile = pick_profile(have, forced)
    skip = set(profile.get("skip_writes", [])) if profile else set()
    waive = set(profile.get("waive_needs", [])) if profile else set()
    swap = profile.get("replace_producer", {}) if profile else {}
    extra = profile.get("extra_writes", {}) if profile else {}
    ignore = set(profile.get("ignore_keys", [])) if profile else set()
    skip_skills = set(profile.get("skip_skills", [])) if profile else set()
    on_demand_stages = set(profile.get("on_demand_stages", [])) if profile else set()
    on_demand_skills = set(profile.get("on_demand_skills", [])) if profile else set()
    if profile:
        tracks |= set(profile.get("tracks", []))

    notes = []
    if profile:
        notes.append("Profile '%s' active: steps writing %s are skipped; the plan's tracks come from the profile."
                     % (profile["id"], ", ".join(sorted(skip)) or "none"))
    elif not have.get("goal-plan"):
        notes.append("No channel locked in the intake yet — only Brand Foundation can run. The Instagram-organic profile (inbound track) switches on once the intake locks the channel.")
    if have.get("channel-audit") and not locked:
        notes.append("Channel not locked yet (channel_decision_status: %s) — no inbound lane switches on until it is."
                     % (audit.get("channel_decision_status") or "missing"))
    if _scrape_secret and not _scrape_secret("APIFY_TOKEN", ws):
        notes.append("Apify not connected (no APIFY_TOKEN in env or this workspace's .env) — every "
                     "/scrape-provider job fails until it's set. Blocks Brand Discovery's competitor scrape, "
                     "meta-competitor and b2b-lead-research-and-outreach.")

    stages, nxt = [], []
    foundation_done = True
    upstream = set()  # artifacts owned by steps earlier in map order — only these can make a step stale
    # A step can amend a file another step owns (map key "amends": brand-strategy adds the lock lines to the
    # channel audit that onboarding wrote and brand-dna reads). Without this, that edit marks brand-dna stale,
    # and re-running brand-dna never clears it because brand-strategy edits the audit again.
    writers, pos = {}, {}
    for st in pm["stages"]:
        for step in st["run"]:
            pos[id(step)] = len(pos)
            for a in step["writes"] + step.get("amends", []):
                writers.setdefault(a, []).append(step)

    def edited_later(a, here):
        """True when `a` was last changed by a step after `here` in map order: that step's own files are as new as `a`."""
        for other in writers.get(a, []):
            mine = [x for x in other["writes"] if x != a and have.get(x)]
            if pos[id(other)] > here and mine and min(mtime[x] for x in mine) >= newest[a] - 2:
                return True
        return False

    for st in pm["stages"]:
        w = st.get("when", {})
        if st["track"] == "foundation":
            on, why = True, "always"
        elif w.get("after"):
            on, why = False, "on demand, after launch"
        else:
            track = pm["track_alias"].get(st["track"], st["track"])
            on = track in tracks and (not w.get("channel") or bool(channels & set(w["channel"])))
            why = ("track %s %s" % (track, "on" if track in tracks else "off") +
                   (" · channel %s" % ("/".join(sorted(channels & set(w["channel"]))) or "not chosen")
                    if w.get("channel") else ""))
        steps = []
        prev_done = True
        mode = "on_demand" if st["id"] in on_demand_stages else st["mode"]
        for step in st["run"]:
            writes = step["writes"]
            if step["skill"] in skip_skills or (writes and set(writes) <= skip):
                continue
            writes = writes + [x for a in writes for x in extra.get(a, []) if x not in writes]
            late = [a for a in writes if a in ADDED_LATER and not have.get(a)]
            others = [a for a in writes if a not in ADDED_LATER]
            if late and others and all(have.get(a) for a in others) and max(newest[a] for a in others) < TABLE_START:
                notes.append("Older brand with no image table: creative agents work from the brand files alone, without its Pinterest references. Re-run the visual identity step to build the table.")
                writes = others
            needs = [a for a in step["needs"] if a not in waive]
            uses = step["uses"] + [a for a in step["needs"] if a in waive]
            skill = next((swap[a] for a in writes if a in swap), step["skill"])
            missing = [a for a in needs if not have.get(a)]
            not_needed = any(a in skipped for a in writes)
            done = bool(writes) and (all(have.get(a) for a in writes) or not_needed)
            inputs = [a for a in needs + uses if a in upstream and a not in writes and a not in ADDED_LATER  # a table added later is no reason to redo finished work
                      and not edited_later(a, pos[id(step)])]
            own = [w_ for w_ in writes if len(writers.get(w_, [])) == 1] or writes  # a file other steps also write does not date this step's run
            stale = done and any(newest.get(a, 0) > mtime.get(w_, 0) for a in inputs for w_ in own
                                 if w_ not in ADDED_LATER and (have.get(w_) or not not_needed))  # a not-needed step never wrote its other files
            upstream.update(writes)
            keys_missing = []
            for a in needs:
                if have.get(a):
                    keys_missing += ["%s.%s" % (a, k) for k in step["keys"].get(a, [])
                                     if k not in ignore and not key_present(have[a][0], k)]
            s = "stale" if stale else "done" if done else "blocked" if missing else "ready"
            step_on_demand = mode == "on_demand" or step["skill"] in on_demand_skills
            if step_on_demand and s == "ready":
                s = "on demand"
            label = skill + (" (%s)" % step["phase"] if step.get("phase") else "") + (" (not needed)" if not_needed and done else "")
            steps.append(dict(skill=skill, label=label, status=s,
                              missing=[A[a]["path"].replace("{slug}", slug) for a in missing],
                              keys_missing=keys_missing))
            runnable = on and not step_on_demand and s in ("ready", "stale") and (prev_done or mode == "per_post")
            if runnable and (st["track"] == "foundation" or foundation_done):
                nxt.append((st["id"], label, s))
            prev_done = prev_done and s in ("done",)
        if st["track"] == "foundation":
            foundation_done = all(x["status"] == "done" for x in steps)
        if not steps:  # every step skipped by the profile
            continue
        stages.append(dict(id=st["id"], title=st["title"], owner=st["owner"], on=on, why=why, mode=mode,
                           steps=steps, checkpoints=[c for c in st.get("checkpoints", [])
                                                  if not (profile and any(x in c for x in profile.get("drop_checkpoints_containing", [])))]))

    calendar = {}
    if have.get("content-calendar"):
        try:
            posts = json.loads(read(have["content-calendar"][0])).get("posts", [])
        except ValueError:
            posts = []
        for kind in ("poster", "carousel", "reel", "story"):
            ids = [p["id"] for p in posts if p.get("type") == kind]
            briefs = [i for i in ids if files_for(ws, slug, A["%s-brief" % kind]["path"].replace("{post_id}", i))]
            made = [i for i in ids if files_for(ws, slug, A["%s-creative" % kind]["path"].replace("{post_id}", i))]
            if ids:
                calendar[kind] = dict(posts=len(ids), briefed=len(briefs), rendered=len(made),
                                      next=[i for i in ids if i not in made][:1])
                if kind == "reel":  # the edit step (motion graphics) is mandatory for every reel: raw render alone is unfinished
                    edited = [i for i in made if files_for(ws, slug, "03-creatives/reel/%s/reel_%s_*_edit.mp4" % (i, i))
                              or files_for(ws, slug, "03-creatives/reel/%s/reel_%s_*_final.mp4" % (i, i))]
                    calendar[kind].update(edited=len(edited), edit_next=[i for i in made if i not in edited][:1])
    return dict(slug=slug, workspace=os.path.abspath(ws), profile=profile["id"] if profile else None, channels=sorted(channels), tracks=sorted(tracks),
                notes=notes, stages=stages, per_post=calendar,
                next=[dict(stage=a, skill=b, reason=c) for a, b, c in nxt])


MARK = {"done": "✓", "stale": "↻", "ready": "→", "blocked": "✗", "on demand": "·"}


def show(r):
    out = ["Pipeline status — %s  (%s)" % (r["slug"], r["workspace"]),
           "Locked channels: %s · active tracks: %s" % (", ".join(r["channels"]) or "none",
                                                        ", ".join(r["tracks"]) or "none")]
    out += ["! " + n for n in r["notes"]]
    for st in r["stages"]:
        if not st["on"] and not any(s["status"] in ("done", "stale") for s in st["steps"]):
            continue
        out.append("")
        out.append("%s · %s — %s  [%s%s]" % (st["id"], st["title"], st["owner"], "ON" if st["on"] else "off",
                                           " · " + st["why"] if st["why"] else ""))
        for s in st["steps"]:
            line = "  %s %-40s %s" % (MARK.get(s["status"], "?"), s["label"], s["status"])
            if s["missing"]:
                line += " — needs " + ", ".join(s["missing"])
            if s["keys_missing"]:
                line += " — check keys: " + ", ".join(s["keys_missing"][:4])
            out.append(line)
        for c in st["checkpoints"]:
            out.append("    ⏸ " + c)
    if r["per_post"]:
        out.append("")
        out.append("Per-post creative (from the content calendar):")
        for k, v in r["per_post"].items():
            out.append("  %-8s %d posts · %d briefed · %d rendered%s" % (
                k, v["posts"], v["briefed"], v["rendered"], (" · next " + v["next"][0]) if v["next"] else "")
                + ("  · %d edited (motion graphics)%s" % (v["edited"], " · edit next " + v["edit_next"][0] if v["edit_next"] else "")
                   if "edited" in v else ""))
    out.append("")
    if r["next"]:
        out.append("NEXT: " + " | ".join("%s (%s, %s)" % (n["skill"], n["stage"], n["reason"]) for n in r["next"]))
    else:
        out.append("NEXT: nothing runnable — see the blocked lines and notes above.")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workspace", default=".")
    ap.add_argument("--slug")
    ap.add_argument("--profile", help="force a profile id from references/profiles.json (use before any intake file exists)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--writes", metavar="ARTIFACT", help="print which skill produces an artifact id or path")
    ap.add_argument("--preflight", metavar="SKILL", help="run the shared pre-flight check for this step (READY / STOPPED); logs one line in the black box")
    ap.add_argument("--accept-changes", action="store_true", help="with --preflight: accept inputs that changed since the last good run")
    ap.add_argument("--savecheck", metavar="SKILL", help="after a step: PASS / FAIL on the files that skill must have written (shared check in harness-layer); logs one line in the black box")
    a = ap.parse_args()
    ws = a.workspace
    # same rule the skills use: lowercase-hyphen of the brand-named folder ("My Brand" -> "my-brand")
    slug = a.slug or re.sub(r"[^a-z0-9]+", "-", os.path.basename(os.path.abspath(ws)).lower()).strip("-")
    if a.preflight:  # same check every skill runs; lives in harness-layer, not copied here
        sys.path.insert(0, os.path.join(HERE, "..", "..", "harness-layer", "scripts"))
        try:
            import preflight_check
        except ImportError:
            sys.exit("blocked: the harness-layer skill (shared pre-flight check) is not installed. Run /sync-skills.")
        res = preflight_check.run(ws, a.preflight, accept_changes=a.accept_changes)
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(res, indent=1, ensure_ascii=False) if a.json else preflight_check.show(res))
        sys.exit(0 if res["status"] == "READY" else 2)
    if a.savecheck:  # H4: after a step, are the files it owns written and complete? lives in harness-layer
        sys.path.insert(0, os.path.join(HERE, "..", "..", "harness-layer", "scripts"))
        try:
            import validate_output
        except ImportError:
            sys.exit("blocked: the harness-layer skill (save check) is not installed. Run /sync-skills.")
        res = validate_output.run(ws, a.savecheck)
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(res, indent=1, ensure_ascii=False) if a.json else validate_output.show(res))
        sys.exit(0 if res["status"] == "PASS" else 2)
    if a.writes:
        A = load_map()["artifacts"]
        profile = pick_profile({aid: files_for(ws, slug, x["path"]) for aid, x in A.items()}, a.profile)
        hit = [(aid, x) for aid, x in A.items() if a.writes in (aid, x["path"]) or a.writes in x["path"]]
        for aid, x in hit:
            print("%s  %s  <- %s" % (aid, x["path"], producer_for(aid, x, A, profile)))
        sys.exit(0 if hit else 1)
    r = status(ws, slug, a.profile)
    if a.json:
        print(json.dumps(r, indent=1, ensure_ascii=False))
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(show(r))


if __name__ == "__main__":
    main()
