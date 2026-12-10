"""Approval gate for a scheduled run. Counts what is about to be spent and answers ALLOW or NEEDS_APPROVAL. Spend-free.

Usage: python gate.py <workspace> render [--approved-by "<who, how>"]   # reads every _system/render/*/render.json that still has planned jobs
       (--approved-by records a HUMAN yes for exactly the jobs counted now; a routine may only pass it after the owner replied)
       python gate.py <workspace> publish     # publishing is never automatic

Exit 0 = ALLOW, 4 = NEEDS_APPROVAL (stop, write the request to the review folder, notify, wait for a human 'yes').
A cap can only be raised by the owner editing _system/routine.json; the routine never edits its own caps.
"""
import json
import sys
from pathlib import Path

from rr_common import SYSTEM, load_routine, log, workspace


def pending_jobs(ws):
    jobs = {"t2i": 0, "i2i": 0, "i2v": 0, "tts": 0}
    packs = []
    for mp in sorted((ws / SYSTEM / "render").glob("*/render.json")):
        m = json.loads(mp.read_text(encoding="utf-8"))
        n = {"t2i": 0, "i2i": 0, "i2v": 0}
        for it in m["items"]:
            for im in it.get("images", []):
                if im.get("status") != "done" and not Path(im["file"]).exists():
                    n[im["op"]] += 1
            c = it.get("clip")
            if c and c.get("status") != "done" and not Path(c["file"]).exists():
                n["i2v"] += 1
            if m["kind"] == "reel" and it.get("vo_en"):
                jobs["tts"] += 1 if not (ws / SYSTEM / "render" / "vo" / f"{it['id']}.mp3").exists() else 0
        if any(n.values()):
            packs.append({"stem": m["stem"], **n})
        for k in n:
            jobs[k] += n[k]
    return jobs, packs


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    ws = workspace(a[0])
    r = load_routine(ws)
    slug, what = r["slug"], a[1]
    if what == "publish":
        mode = r["approvals"].get("publish", "manual")
        print("NEEDS_APPROVAL: publishing is manual. The routine prepares a review folder and stops." if mode == "manual" else
              "REFUSED: routine.json asks for automatic publishing, which this runner never does.")
        log(ws, slug, "gate", what="publish", result="NEEDS_APPROVAL")
        sys.exit(4)
    jobs, packs = pending_jobs(ws)
    caps = r["caps"]["max_jobs"]
    over = {k: (jobs[k], caps.get(k, 0)) for k in jobs if jobs[k] > caps.get(k, 0)}
    mode = r["approvals"].get("render", "ask")
    total = sum(jobs.values())
    print(f"pending render jobs: {json.dumps(jobs)}  across {len(packs)} pack(s)")
    for p in packs:
        print(f"  {p['stem']}: t2i {p['t2i']}, i2i {p['i2i']}, i2v {p['i2v']}")
    if total == 0:
        res = "ALLOW"
        print("ALLOW: nothing left to render")
    elif over:
        res = "NEEDS_APPROVAL"
        print("NEEDS_APPROVAL: over the cap for " + ", ".join(f"{k} ({v[0]} > {v[1]})" for k, v in over.items()))
    elif mode == "standing-cap":
        res = "ALLOW"
        print(f"ALLOW: inside the owner's standing cap {json.dumps(caps['max_jobs'])}")
    else:
        res = "NEEDS_APPROVAL"
        print("NEEDS_APPROVAL: this brand is set to 'ask' (routine.json approvals.render)")
    if res == "NEEDS_APPROVAL" and "--approved-by" in a:
        who = a[a.index("--approved-by") + 1]
        res = "ALLOW"
        print(f"ALLOW: human approval recorded for exactly these jobs ({who})")
        log(ws, slug, "approval", what="render", approved_by=who, jobs=jobs)
    log(ws, slug, "gate", what="render", result=res, jobs=jobs, over=over, mode=mode)
    sys.exit(0 if res == "ALLOW" else 4)


if __name__ == "__main__":
    main()
