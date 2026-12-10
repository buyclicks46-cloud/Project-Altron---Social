#!/usr/bin/env python3
"""H4 save check: runs AFTER every step and says PASS or FAIL for the files the step was meant to write.

  validate_output.py <ws> --step <skill> [--no-log] [--json]
  validate_output.py selftest

Exit 0 = PASS, 2 = FAIL. One line goes into the black box (step "savecheck/<skill>", OK or FAILED + reason in plain words).
The doctor shows a FAILED save check as red until a later save check of the same step passes.

Nothing is written by hand per skill: the files a step must write, and the keys each must hold, come from
conductor/references/pipeline-map.json (generated from skill-contracts.json), after the brand's profile (skipped writes,
swapped producers, ignored keys). Same rule as the conductor for "key present", same placeholder patterns as the pre-flight.

  1 file written     every file the step owns exists and is not empty
  2 readable         a .json file parses
  3 contract keys    every key the contract lists is in the file (a missing section or key = FAIL)
  4 no placeholder   no {slug}, TODO, TBD, [INSERT ...] left in the file
  5 empty values     a required JSON key that is present but null or "" is a NOTE, not a FAIL (some are empty on purpose)
A step with no files of its own in the map (a check, a service) passes with a note: there is nothing to check it against.
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ledger  # noqa: E402
import preflight_check as pf  # noqa: E402

MAX_FILES = 40   # shortcut: an artifact with many files (one per post) is checked up to 40 of them; upgrade if one per day is ever needed


def find_values(node, parts):
    """Values at a dotted key. Looked for from the top first, then inside any nested object or list, so `color_control`
    is found under `visual_defaults`. Returns [] when the key is absent. A superset of the conductor's key_present."""
    if not parts:
        return [node]
    if isinstance(node, list):
        return [v for x in node for v in find_values(x, parts)]
    if not isinstance(node, dict):
        return []
    if parts[0] in node:
        hit = find_values(node[parts[0]], parts[1:])
        if hit:
            return hit
    return [v for x in node.values() if isinstance(x, (dict, list)) for v in find_values(x, parts)]


def owned_artifacts(ps, pm, ws, slug, skill):
    A = pm["artifacts"]
    have = {aid: ps.files_for(str(ws), slug, a["path"]) for aid, a in A.items()}
    prof = ps.pick_profile(have, None)
    skip = set(prof.get("skip_writes", [])) if prof else set()
    ignore = set(prof.get("ignore_keys", [])) if prof else set()
    mine = [aid for aid, a in A.items() if ps.producer_for(aid, a, A, prof) == skill and aid not in skip]
    skipped = bool(prof and skill in prof.get("skip_skills", []))
    return A, have, mine, ignore, skipped


def run(ws, skill, log=True):
    ws = Path(ws).resolve()
    if not ws.is_dir():
        sys.exit(f"workspace not found: {ws}")
    slug = ledger.client_slug(ws)
    ps = pf._load("conductor", "pipeline_status.py")
    pm = ps.load_map()
    A, have, mine, ignore, skipped = owned_artifacts(ps, pm, ws, slug, skill)
    R = pf.Report()
    out_files = []
    if skipped:
        R.ok("skipped", "this brand's profile skips this skill, so it writes nothing")
    elif not mine:
        R.warn(f"'{skill}' owns no files in the pipeline map", "nothing to check it against")
    for aid in ([] if skipped else mine):
        a = A[aid]
        files = have.get(aid) or []
        shown = a["path"].replace("{slug}", slug)
        if not files:
            R.stop(f"file not written: {shown}", f"Re-run {skill}. It said it finished, but this file is not on disk.")
            continue
        bad_here = 0
        for f in files[:MAX_FILES]:
            p = Path(f)
            rel = p.resolve().relative_to(ws).as_posix()
            out_files.append(rel)
            text = p.read_text(encoding="utf-8", errors="ignore")
            if not text.strip():
                R.stop(f"{rel} is empty", f"Re-run {skill}.")
                bad_here += 1
                continue
            if ps.NOT_NEEDED.match(text[:300]) and p.suffix == ".md":
                continue   # the step wrote "status: not_needed (reason)" on purpose; the conductor counts that as done
            if p.suffix == ".json":
                try:
                    node = json.loads(text.lstrip("﻿"))
                except ValueError:
                    R.stop(f"{rel} is not valid JSON", f"Re-run {skill}. Do not repair the file by hand.")
                    bad_here += 1
                    continue
            else:
                node = None
            keys = [k for k in a["keys"] if k not in ignore]
            miss = [k for k in keys if not (find_values(node, k.split(".")) if node is not None else ps.key_present(str(p), k))]
            if miss:
                R.stop(f"{rel} is missing {len(miss)} required field(s): {', '.join(miss[:12])}{' ...' if len(miss) > 12 else ''}",
                       f"Re-run {skill} so it asks or writes the missing part. Do not fill the file by hand.")
                bad_here += 1
            for i, line in enumerate(text.splitlines(), 1):
                m = pf.PLACE_CS.search(line) or pf.PLACE_CI.search(line)
                if m:
                    R.stop(f"{rel} still has a placeholder (line {i}: \"{m.group(0)[:40]}\")", f"Re-run {skill} so the real value is written.")
                    bad_here += 1
                    break
            if node is not None:
                blank = [k for k in keys if k not in miss and (lambda v: bool(v) and all(x is None or x == "" for x in v))(find_values(node, k.split(".")))]
                if blank:
                    R.warn(f"{rel}: {len(blank)} required field(s) are empty: {', '.join(blank[:5])}{' ...' if len(blank) > 5 else ''}",
                           "fine if the client has nothing to put there; otherwise ask again")
        if not bad_here:
            R.ok(a["path"].replace("{slug}", slug), f"{min(len(files), MAX_FILES)} file(s) written and complete")
    stops = [r for r in R.rows if r[0] == "stop"]
    status = "FAIL" if stops else "PASS"
    out = {"skill": skill, "client": slug, "status": status, "rows": R.rows, "files": out_files,
           "stops": [{"what": r[1], "fix": r[2]} for r in stops],
           "notes": [r[1] + (f" ({r[2]})" if r[2] else "") for r in R.rows if r[0] == "warn"]}
    if log and (ws / "_system").is_dir():
        reason = "; ".join(r[1] for r in stops[:3]) if stops else ("; ".join(out["notes"][:2]) or "all required files and fields present")
        ledger.append(ws, {"run": ledger.new_run(), "step": f"savecheck/{skill}", "skill_version": ledger.skill_version(skill), "event": "end",
                           "status": "FAILED" if stops else "OK", "reason": ledger.scrub(reason)[:400],
                           "files": [ledger.file_entry(ws, f) for f in out_files], "cost_usd": 0.0})
    return out


def show(res):
    lines = [f"SAVE CHECK {res['skill']} for {res['client']}: {res['status']}"]
    for lvl, name, d in res["rows"]:
        tag = {"ok": "  ok     ", "stop": "  FAIL   ", "warn": "  note   "}[lvl]
        lines.append(tag + name + (f"  -> {d}" if d and lvl != "ok" else (f"  [{d}]" if d else "")))
    return "\n".join(lines)


def selftest():
    fails = []

    def t(name, cond):
        print(("PASS " if cond else "FAIL ") + name)
        if not cond:
            fails.append(name)

    t("find_values: nested key", find_values({"a": {"b": ""}}, ["a", "b"]) == [""])
    t("find_values: through a list", find_values({"posts": [{"c": 1}, {"c": None}]}, ["c"]) == [1, None])
    t("find_values: absent key finds nothing", find_values({"a": 1}, ["b"]) == [])
    t("find_values: key one level down is found", find_values({"visual_defaults": {"color_control": "B"}}, ["color_control"]) == ["B"])
    t("find_values: null section hides its keys", find_values({"brand_personality": None}, ["brand_personality", "core_energy"]) == [])
    with tempfile.TemporaryDirectory() as td:
        ws = Path(td) / "Demo"
        (ws / "_system").mkdir(parents=True)
        (ws / "01-brand").mkdir()
        r = run(ws, "brand-onboarding-ig", log=False)
        t("nothing written -> FAIL", r["status"] == "FAIL" and any("file not written" in s["what"] for s in r["stops"]))
        intake = ws / "01-brand" / "demo-onboarding-intake.json"
        intake.write_text("{broken")
        r = run(ws, "brand-onboarding-ig", log=False)
        t("broken JSON -> FAIL", any("not valid JSON" in s["what"] for s in r["stops"]))
        full = {}   # a complete intake built from the contract itself, minus the brand personality, plus one placeholder
        for k in pf._load("conductor", "pipeline_status.py").load_map()["artifacts"]["onboarding-intake"]["keys"]:
            if not k.startswith("brand_personality"):
                node = full
                *head, last = k.split(".")
                for h in head:
                    node = node.setdefault(h, {})
                node[last] = "TODO" if k == "goals.primary_goal" else "x"
        intake.write_text(json.dumps(full))
        r = run(ws, "brand-onboarding-ig", log=False)
        miss = " ".join(s["what"] for s in r["stops"])
        t("missing brand_personality -> FAIL (the onboarding failure)", "brand_personality.core_energy" in miss and "3 required" not in miss)
        t("placeholder left -> FAIL", "placeholder" in miss)
        r = run(ws, "brand-onboarding-ig", log=True)
        t("FAILED line in the black box", any(x.get("step") == "savecheck/brand-onboarding-ig" and x.get("status") == "FAILED" for x in ledger.read_lines(ws)))
        r = run(ws, "no-such-skill", log=False)
        t("unknown skill passes with a note", r["status"] == "PASS" and r["notes"])
    print("SELFTEST " + ("OK" if not fails else f"FAILED: {fails}"))
    sys.exit(1 if fails else 0)


def main():
    if sys.argv[1:2] == ["selftest"]:
        return selftest()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ws")
    ap.add_argument("--step", required=True)
    ap.add_argument("--no-log", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    res = run(a.ws, a.step, not a.no_log)
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False) if a.json else show(res))
    sys.exit(0 if res["status"] == "PASS" else 2)


if __name__ == "__main__":
    main()
