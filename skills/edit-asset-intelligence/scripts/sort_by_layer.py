"""Put the one sorted library folder into its final shape (moves files inside it; no copies, no deletes; updates manifest.json):
    1 Usable on this PC\\<Now|Later>\\<12-layer folder>\\<original sub-path>
    2 Not usable (needs Adobe)\\<original sub-path>
    3 Processable\\<original sub-path>
  python sort_by_layer.py            dry run: table, nothing moved
  python sort_by_layer.py --apply    move + update manifest
Understands every earlier layout (flat, Now\\<group>\\<layer8>, <group>\\<layer8>). Idempotent. Rules and the Now set: layers.py. Batch folder: edit_config.json intake_root + intake_batch."""
import argparse, collections, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from layers import layer_of, phase_of, LAYERS, PHASES
G1 = "1 Usable on this PC"
OLD8 = {"0 Not in the 8 layers (check)", "1 Base", "2 Grade", "3 Transition", "4 Overlay & VFX", "5 Brand graphics", "6 Captions (fonts)", "7 Voice", "8 SFX & ambience"}

def original_subpath(parts, group):
    """parts = path relative to the batch folder -> the file's ORIGINAL sub-path (as in the download), whatever wrapper folders were added in earlier layouts."""
    p = list(parts)
    if group == G1 and len(p) > 3 and p[0] == G1 and p[1] in PHASES and p[2] in LAYERS: return Path(*p[3:])   # final layout: <group>/<Now|Later>/<layer>/<original>
    if p and p[0] in PHASES: p = p[1:]                    # earlier layout: <Now|Later>/<group>/...
    if p and p[0] == group: p = p[1:]
    if p and p[0] in OLD8: p = p[1:]                      # earlier 8-layer folder
    if p and p[0] in PHASES: p = p[1:]                    # the download's own Now/Later folder: the layer folder replaces it
    return Path(*p)

def run(batch, apply=False):
    batch = Path(batch); mf = json.loads((batch / "manifest.json").read_text(encoding="utf-8")); plan, table, missing = [], collections.Counter(), []
    for f in mf["files"]:
        d = Path(f["dest"])
        if not d.exists(): missing.append(f); continue
        group = f["group"]; rest = original_subpath(d.relative_to(batch).parts, group)
        if group == G1: layer = layer_of(rest); phase = phase_of(layer); new = batch / group / phase / layer / rest; key = (group, phase, layer)
        else: layer = phase = None; new = batch / group / rest; key = (group, "", "")
        table[key] += 1
        if new != d: plan.append((f, d, new, layer, phase))
    for grp in sorted({k[0] for k in table}):
        print(f"{grp}  ({sum(v for k, v in table.items() if k[0] == grp)} files)")
        for ph in PHASES:
            ls = [(l, table[(grp, ph, l)]) for l in LAYERS if table[(grp, ph, l)]]
            if ls: print(f"   {ph}"); [print(f"      {l:26} {n:5}") for l, n in ls]
    if missing: print(f"NOTICE: {len(missing)} file(s) you deleted from the library, e.g. {Path(missing[0]['dest']).name}. --apply records them in manifest['deleted_by_user']; /sort-downloads will not copy them back.")
    on_disk = sum(1 for p in batch.rglob("*") if p.is_file()) - 2   # manifest.json, ANALYSIS.md
    print(f"files in manifest: {len(mf['files'])} | on disk (minus manifest/analysis): {on_disk} | to move: {len(plan)}")
    if not apply: print("dry run: nothing moved. Add --apply."); return
    moved = {}
    import datetime
    if missing: mf["deleted_by_user"] = mf.get("deleted_by_user", []) + [dict(f, deleted_noticed=datetime.date.today().isoformat()) for f in missing]; mf["files"] = [f for f in mf["files"] if f not in missing]
    for f, old, new, layer, phase in plan:
        new.parent.mkdir(parents=True, exist_ok=True)
        if new.exists(): print("target exists, skipped:", new); continue
        os.replace(old, new); moved[str(old)] = str(new); f["dest"] = str(new)
        if layer: f["layer"] = layer; f["phase"] = phase
        else: f.pop("layer", None); f.pop("phase", None)
    for d in mf.get("duplicates_skipped", []):
        if d.get("same_as") in moved: d["same_as"] = moved[d["same_as"]]
    for d in sorted((x for x in batch.rglob("*") if x.is_dir()), reverse=True):
        try: d.rmdir()
        except OSError: pass
    mf["layout"] = "1 Usable\\Now|Later\\12 layers | 2 Not usable | 3 Processable"; mf.pop("sorted_by_layer", None); mf.pop("phases", None)
    (batch / "manifest.json").write_text(json.dumps(mf, indent=1), encoding="utf-8"); print(f"moved {len(moved)} files; manifest updated.")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--batch"); ap.add_argument("--apply", action="store_true"); a = ap.parse_args()
    if a.batch: b = a.batch
    else:
        from assetlib import CFG; b = str(Path(CFG["intake_root"]) / CFG["intake_batch"])
    run(b, a.apply)
