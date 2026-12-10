"""A file edited by a later step does not make earlier steps stale. Run: python test_shared_artifact.py

brand-strategy adds the lock lines to the channel audit that onboarding wrote and brand-dna / brand-visual read.
Before the fix that edit marked brand-dna and brand-visual stale, and the audit's older date marked brand-strategy
stale too: re-running any of them never cleared it. A real change to the audit (onboarding re-run) must still count.
"""
import json
import os
import tempfile

import pipeline_status as ps
from test_not_needed import AUDIT, pm, put


def run(times):
    with tempfile.TemporaryDirectory() as ws:
        paths = {}
        for st in pm["stages"]:
            if st["id"] == "F0":
                for step in st["run"]:
                    for a in step["writes"]:
                        paths[a] = put(ws, a)
        paths["channel-audit"] = put(ws, "channel-audit", AUDIT)
        with open(os.path.join(ws, "01-brand", "t-onboarding-intake.json"), "w", encoding="utf-8") as f:
            json.dump({"channel": {"locked": "instagram_organic"}}, f)
        for root, _, names in os.walk(ws):
            for n in names:
                os.utime(os.path.join(root, n), (100, 100))
        for a, t in times.items():
            for p in ps.files_for(ws, "t", pm["artifacts"][a]["path"]):
                os.utime(p, (t, t))
        r = ps.status(ws, "t")
    return {s["skill"]: s["status"] for st in r["stages"] for s in st["steps"]}


VISUAL = {a: 210 for a in ("brand-context", "brand-guidelines", "brand-tags", "layer-table", "visual-identity")}
# the run order of this brand: dna at 200, visual at 210, then brand-strategy edits the audit and writes its file at 300
s = run({"brand-dna": 200, "icp": 200, **VISUAL, "brand-strategy": 300, "channel-audit": 300})
for k in ("brand-dna", "brand-visual", "brand-strategy"):
    assert s[k] == "done", (k, s[k])

# onboarding re-run later: the audit is newer than brand-strategy's own file, so it is a real change
s = run({"brand-dna": 200, "icp": 200, **VISUAL, "brand-strategy": 300, "channel-audit": 400})
assert s["brand-dna"] == "stale", s["brand-dna"]
print("ok")
