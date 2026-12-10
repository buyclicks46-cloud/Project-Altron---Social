"""A step that wrote `status: not_needed` counts as done, so the chain moves on. Run: python test_not_needed.py

video-style writes one line `status: not_needed (...)` into its .md when the Format Lock has nothing for them.
Without this rule its other output (the JSON) never exists, the step stays "ready" forever and blocks content-writer.
"""
import json
import os
import tempfile

import pipeline_status as ps

AUDIT = "## Market Intelligence\nx\n\n## Downstream Data\n```yaml\nprimary_channel: Organic Social\nsecondary_channel: none\nchannel_decision_status: locked\ncompetitor_intel_status: partial\n```\n"

pm = ps.load_map()
A = pm["artifacts"]


def put(ws, aid, text="x"):
    path = os.path.join(ws, A[aid]["path"].replace("{slug}", "t").replace("{brand_slug}", "t"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def run(video_style_text):
    with tempfile.TemporaryDirectory() as ws:
        for st in pm["stages"]:
            if st["id"] == "F0":
                for step in st["run"]:
                    for a in step["writes"]:
                        put(ws, a)
        put(ws, "channel-audit", AUDIT)
        for st in pm["stages"]:          # every I1 step before content-writer is done, except video-style, which the case sets
            if st["id"] == "I1":
                for step in st["run"]:
                    if step["skill"] not in ("video-style", "content-writer"):
                        for a in step["writes"]:
                            put(ws, a)
        if video_style_text is not None:
            put(ws, "video-style", video_style_text)
        with open(os.path.join(ws, "01-brand", "t-onboarding-intake.json"), "w", encoding="utf-8") as f:
            json.dump({"channel": {"locked": "instagram_organic"}}, f)
        for root, _, names in os.walk(ws):
            for n in names:
                os.utime(os.path.join(root, n), (1, 1))
        r = ps.status(ws, "t")
    steps = {s["skill"]: s for st in r["stages"] for s in st["steps"]}
    return steps["video-style"], [n["skill"] for n in r["next"]]


vs, nxt = run("status: not_needed (no reels or stories in the Format Lock, 2026-11-13)\n")
assert vs["status"] == "done" and "not needed" in vs["label"], vs
assert "video-style" not in nxt and "content-writer" in nxt, nxt          # the chain moves on

vs, nxt = run(None)                                                       # never run
assert vs["status"] == "ready" and "video-style" in nxt and "content-writer" not in nxt, (vs, nxt)

vs, nxt = run("# Brand: video style\nstatus: approved\n(JSON missing)\n")  # approved but the machine copy is missing: still not done
assert vs["status"] == "ready", vs

vs, nxt = run("# notes\nthe phrase status: not_needed appears later in a long file\n" + "x" * 400 + "\nstatus: not_needed\n")  # only the opening lines count
assert vs["status"] == "ready", vs
print("ok")
