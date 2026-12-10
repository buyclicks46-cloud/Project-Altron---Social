#!/usr/bin/env python3
"""STEP 6 - the report: final edit paths, a table of every sound placed (time, what it is for, where it came from, licence), the moments skipped and why.

  python report.py --workdir work --manifest "<name> - SFX Track.manifest.json" --out "<name> - SFX Report.md"
Stdlib only.
"""
import argparse
import json
from pathlib import Path


def mmss(ms):
    ms = int(ms)
    return f"{ms // 60000}:{(ms % 60000) // 1000:02d}.{ms % 1000:03d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    wd = Path(a.workdir)
    man = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    picks = json.loads((wd / "picks.json").read_text(encoding="utf-8"))
    qa = json.loads((wd / "qa.json").read_text(encoding="utf-8")) if (wd / "qa.json").exists() else None
    placed = {p["chosen"]["key"]: p["chosen"] for p in picks["picks"] if p.get("chosen")}
    asset = man["sfx_asset_manifest"]

    L = ["# SFX report", ""]
    L += ["## 1. Final edit", f"- SFX track: `{man['output_path']}`"]
    if man.get("mixed_preview_path"):
        L.append(f"- Edit with sounds mixed in: `{man['mixed_preview_path']}`")
    L += [f"- Sounds placed: {man['event_count']} in {man['duration_ms'] / 1000:.1f} s | rights status: {man['rights_status']} | approval: {man['approval_status']}"]
    if qa:
        L.append(f"- Final check: **{'PASS' if qa['passed'] else 'FAIL'}** (mix peak {qa['mix_peak_dbfs']} dBFS, original {qa['original_peak_dbfs']} dBFS, {len(qa['fails'])} fail, {len(qa['warns'])} warn)")
    L += ["", "## 2. Every sound placed", "", "| Time | Moment | For | Sound | Where from | Licence | Heard as | Level vs voice |", "|---|---|---|---|---|---|---|---|"]
    qrows = {r["moment"]: r for r in (qa or {}).get("events", [])}
    for e in sorted(man["event_map"], key=lambda e: e["at_ms"]):
        c = placed.get(e["sfx"], {})
        es = c.get("earshot") or {}
        q = qrows.get(e.get("moment"), {})
        src = {"library": "library (edit-asset library)", "openverse": "Openverse", "generated": "generated (earshot bank)"}.get(c.get("source"), c.get("source", "?"))
        lic = c.get("licence") or asset.get(e["sfx"], {}).get("rights", "?")
        credit = asset.get(e["sfx"], {}).get("credit")
        L.append(f"| {mmss(e['at_ms'])} | {e.get('moment', '')} | {e.get('label', e.get('role', ''))} | {c.get('name', e['sfx'])} | {src} | {lic}{' - ' + credit if credit else ''} "
                 f"| {es.get('verdict', '-')} (z {es.get('z', '-')}) | {str(q.get('below_voice_db')) + ' dB under' if q.get('below_voice_db') is not None else 'no voice there'}{', ducked ' + str(e['duck_db']) + ' dB' if e.get('duck_db') else ''} |")
    L += ["", "## 3. Moments skipped, and why", ""]
    if picks["skipped"]:
        for s in sorted(picks["skipped"], key=lambda s: s.get("at_ms", 0)):
            L.append(f"- {mmss(s.get('at_ms', 0))} {s.get('role') or ''} {s.get('label', '')}: {s['reason']}")
    else:
        L.append("- none")
    if qa and (qa["fails"] or qa["warns"]):
        L += ["", "## 4. Check notes", ""] + [f"- FAIL: {f}" for f in qa["fails"]] + [f"- WARN: {w}" for w in qa["warns"]]
    Path(a.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"report -> {a.out}")


if __name__ == "__main__":
    main()
