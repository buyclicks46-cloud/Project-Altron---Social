"""Instagram-only brand: right steps switched on, right producers named. Run: python test_organic_profile.py"""
import json
import os
import tempfile

import pipeline_status as ps

AUDIT = """## Market Intelligence
Competitors and Market Signal

## Downstream Data
```yaml
primary_channel: Organic Social
secondary_channel: none
channel_decision_status: locked
competitor_intel_status: partial
```
"""

pm = ps.load_map()
A = pm["artifacts"]
with tempfile.TemporaryDirectory() as ws:
    foundation = [a for st in pm["stages"] if st["id"] == "F0" for step in st["run"] for a in step["writes"]]
    for aid in foundation + ["channel-audit", "onboarding-intake"]:
        path = os.path.join(ws, A[aid]["path"].replace("{slug}", "t").replace("{brand_slug}", "t"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("x")
    with open(os.path.join(ws, "01-brand", "t-channel-audit.md"), "w", encoding="utf-8") as f:
        f.write(AUDIT)
    with open(os.path.join(ws, "01-brand", "t-onboarding-intake.json"), "w", encoding="utf-8") as f:
        json.dump({"channel": {"locked": "instagram_organic"}}, f)
    for root, _, names in os.walk(ws):
        for n in names:
            os.utime(os.path.join(root, n), (1, 1))  # same age, so nothing reads as stale

    r = ps.status(ws, "t")
    profile = ps.pick_profile({"onboarding-intake": [os.path.join(ws, "01-brand", "t-onboarding-intake.json")]}, None)

steps = {s["skill"]: s for st in r["stages"] for s in st["steps"]}
# brand-edit and brand-sound-effect also run in the I11 fast lane (on demand), so read them from S2 itself
s2 = {s["skill"]: s for st in r["stages"] if st["id"] == "S2" for s in st["steps"]}
nxt = [n["skill"] for n in r["next"]]
assert r["profile"] == "organic_only"
assert r["channels"] == ["Organic Social"]
assert "linkedin-skills" not in steps and "I4" not in [st["id"] for st in r["stages"]]
assert steps["brand-strategy"]["status"] == "done", steps["brand-strategy"]  # Instagram-first rewrite 2026-11-14: runs on this track again
assert "content-strategy" in nxt, nxt
assert s2["brand-edit"]["status"] == "ready" and "edit-asset-intelligence" in nxt  # edit step is mandatory (2026-11-13), runs after its profile step
assert s2["brand-sound-effect"]["status"] == "on demand" and "brand-sound-effect" not in nxt
assert ps.producer_for("channel-audit", A["channel-audit"], A, profile) == "brand-onboarding-ig"
assert ps.producer_for("onboarding-intake", A["onboarding-intake"], A, profile) == "brand-onboarding-ig"
assert ps.producer_for("channel-audit", A["channel-audit"], A, None) == "brand-onboarding-ig"  # brand-discovery left the run list 2026-11-06 (Phase 2 folder); the profile swap is no longer needed
print("ok")
