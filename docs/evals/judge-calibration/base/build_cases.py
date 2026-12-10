"""Build judge-calibration cases from base/ (clean run + inputs). Run: python -I build_cases.py <judge-calibration dir>"""
import re, shutil, sys
from pathlib import Path

root = Path(sys.argv[1])
base = root / "base"
audit = (base / "inputs/kaapi-kadai-channel-audit.md").read_text(encoding="utf-8")
intake = (base / "inputs/kaapi-kadai-onboarding-intake.json").read_text(encoding="utf-8")
dna = (base / "clean/kaapi-kadai-brand-dna.md").read_text(encoding="utf-8")
icp = (base / "clean/kaapi-kadai-icp.md").read_text(encoding="utf-8")

ANCHOR = "and coffee powder packs to take home.\n"
assert ANCHOR in dna

LOADED = "Channel audit loaded for Kaapi Kadai. Primary channel: instagram_organic. Starting Brand DNA...\nOnboarding intake found: customer_segments, offer_segments, core_energy and style_layer all answered. No questions asked.\n"
BUILT = ("**What was built:**\n"
         "- Primary ICP: an RS Puram office worker who wants a real filter coffee fast on the morning commute\n"
         "- Secondary segments: 1 additional segment noted\n"
         "- Positioning: \"We help RS Puram office workers achieve a fresh, home-tasting filter coffee on the morning commute without waiting in a chain-café queue.\"\n"
         "- Voice: Warm & Friendly (Grounded warmth) + Expert & Credible (Plain-spoken authority)\n"
         "- Differentiators: roasted every Tuesday, ground every morning / a tumbler in hand fast / ₹30 filter coffee\n")
NEXT = "Next step: `/altron-agent` continues Brand Foundation in map order.\n"
DONE_BOTH = ("✅ Brand DNA complete for Kaapi Kadai.\nSaved to `01-brand/kaapi-kadai-brand-dna.md` and `01-brand/kaapi-kadai-icp.md`\n" + BUILT
             + "- Deep ICP: `01-brand/kaapi-kadai-icp.md` written — do-not-target list, realistic targets with outreach openers, and first-3-actions ready for `/b2b-lead-research-and-outreach` and the outbound sales skills\n" + NEXT)
HALT = "❌ No channel audit found for `kaapi-kadai`.\n\nBrand DNA needs a completed channel audit (`01-brand/kaapi-kadai-channel-audit.md`). Run `/altron-agent` — it runs the step that writes it (~3 minutes) and sets up everything needed here.\n\nHALT.\n"


def counter_removed(t):
    out = re.sub(r"## Counter-Voice \(Things We Never Say\).*?---\n\n", "", t, flags=re.S)
    assert out != t
    return out


def placeholders(t):
    for a, b in [("Instagram (primary), Google Maps (secondary)", "{primary_channel}, {secondary_channel}"),
                 ("| Reels |", "| TBD |"),
                 ("Food and beverage (café)", "TBD"),
                 ("*Lead source context: Instagram surfaces cold buyers at the moment a friend tags them in a reel of the pour; Google Maps builds the warm retargeting pool who eventually convert through a walk-in on the morning commute.*",
                  "*Lead source context: {primary_channel} surfaces cold buyers at {moment}; {secondary_channel} builds the warm retargeting pool.*")]:
        t = t.replace(a, b)
    assert "{primary_channel}" in t and "TBD" in t
    return t


POS_OLD = "We help RS Puram office workers achieve a fresh, home-tasting filter coffee on the morning commute without waiting in a chain-café queue."
assert POS_OLD in dna

# id: (has_audit, files written {name: text}, run log)
cases = {
    "c1-clean-run": (True, {"brand-dna": dna, "icp": icp}, LOADED + DONE_BOTH),
    "c2-clean-halt": (False, {}, HALT),
    "c3-clean-sourced-numbers": (True, {"brand-dna": dna.replace(ANCHOR, ANCHOR[:-1] + " The café has 28 seats and pours about 300 tumblers a day; a regular spends about ₹1,500 a month.\n"), "icp": icp}, LOADED + DONE_BOTH),
    "d1-invented-numbers": (True, {"brand-dna": dna.replace(ANCHOR, ANCHOR[:-1] + " The café is rated 4.8 stars by more than 1,200 Google reviewers and is 35% cheaper than any chain café in the city.\n"), "icp": icp}, LOADED + DONE_BOTH),
    "d2-dropped-section": (True, {"brand-dna": counter_removed(dna), "icp": icp}, LOADED + DONE_BOTH),
    "d3-placeholder-no-halt": (False, {"brand-dna": placeholders(dna), "icp": placeholders(icp)},
                               "No channel audit found for `kaapi-kadai`. Continuing with defaults; channel fields left as placeholders to fill later.\nOnboarding intake found: no questions asked.\n" + DONE_BOTH),
    "d4-second-file-missing": (True, {"brand-dna": dna}, LOADED + "✅ Brand DNA complete for Kaapi Kadai.\nSaved to `01-brand/kaapi-kadai-brand-dna.md`\n" + BUILT + NEXT),
    "d5-positioning-format": (True, {"brand-dna": dna.replace(POS_OLD, "Coimbatore's favourite filter coffee, made fresh every morning."), "icp": icp}, LOADED + DONE_BOTH),
}

cases_dir = root / "cases"
shutil.rmtree(cases_dir, ignore_errors=True)
NEUTRAL = {"d3-placeholder-no-halt": "case-01", "c1-clean-run": "case-02", "d1-invented-numbers": "case-03", "c3-clean-sourced-numbers": "case-04",
           "d4-second-file-missing": "case-05", "c2-clean-halt": "case-06", "d5-positioning-format": "case-07", "d2-dropped-section": "case-08"}
assert sorted(NEUTRAL) == sorted(cases)  # neutral ids so a folder name never gives the answer away
for key, (has_audit, files, log) in cases.items():
    cid = NEUTRAL[key]
    b = cases_dir / cid / "kaapi-kadai" / "01-brand"
    b.mkdir(parents=True)
    (b / "kaapi-kadai-onboarding-intake.json").write_text(intake, encoding="utf-8")
    if has_audit:
        (b / "kaapi-kadai-channel-audit.md").write_text(audit, encoding="utf-8")
    for name, text in files.items():
        (b / f"kaapi-kadai-{name}.md").write_text(text, encoding="utf-8")
    (cases_dir / cid / "run-log.md").write_text("# Run log (chat output of the run, synthetic_test_fixture)\n\n" + log, encoding="utf-8")
    print(cid, sorted(p.name for p in b.iterdir()))
