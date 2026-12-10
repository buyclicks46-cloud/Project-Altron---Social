"""The image table gate: a new brand without the table is not done with /brand-visual; an older brand only gets a warning.
Run: python test_layer_table_gate.py"""
import os, tempfile, time
import pipeline_status as ps

def brand(root, age_days, table):
    ws = os.path.join(root, "acme"); refs = os.path.join(ws, "01-brand", "style-references"); os.makedirs(refs)
    files = ["01-brand/acme-brand-dna.md", "01-brand/acme-brand-guidelines.md", "01-brand/acme-visual-identity.md", "01-brand/style-references/_brand_context.json"]
    if table: files += ["01-brand/style-references/layer_tags.json", "01-brand/style-references/_brand_tags.json"]
    old = time.time() - age_days * 86400
    for f in files:
        p = os.path.join(ws, f); open(p, "w").write("{}" if f.endswith(".json") else "x")
        if not f.endswith(("layer_tags.json", "_brand_tags.json")): os.utime(p, (old, old))
    return ws

def visual(r):
    return next(s["status"] for st in r["stages"] for s in st["steps"] if s["skill"] == "brand-visual")

with tempfile.TemporaryDirectory() as d:
    r = ps.status(brand(d, 0, False), "acme"); assert visual(r) == "ready", visual(r)                                    # new brand, no table: must run
    assert not any("image table" in n for n in r["notes"])
with tempfile.TemporaryDirectory() as d:
    r = ps.status(brand(d, 0, True), "acme"); assert visual(r) == "done", visual(r)                                      # new brand with table: done
with tempfile.TemporaryDirectory() as d:
    r = ps.status(brand(d, 400, False), "acme"); assert visual(r) == "done", visual(r)                                   # older brand, no table: not blocked
    assert any("image table" in n for n in r["notes"]), r["notes"]
with tempfile.TemporaryDirectory() as d:
    r = ps.status(brand(d, 400, True), "acme"); assert visual(r) == "done", visual(r)                                    # a table added later does not make the step stale
    assert not any("image table" in n for n in r["notes"])
print("check OK")
