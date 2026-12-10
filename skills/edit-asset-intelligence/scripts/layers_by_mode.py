"""Which reel layers a reel mode may use right now (rule: references/layers-by-mode.json, owner 2026-11-23). Stdlib only.
  python layers_by_mode.py <mode>      prints the yes/no list for that mode (old numbers 1.1-2.2 are read too)
  python layers_by_mode.py --selftest
In code: from layers_by_mode import allowed, settings, check   (check(mode, ["grade", "overlay"]) -> list of refusals)"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
RULES = HERE.parents[1] / "references" / "layers-by-mode.json"
for _p in (HERE.parents[2] / "conductor" / "scripts", HERE.parents[3] / "0 Pillars" / "conductor" / "scripts"):
    if (_p / "reel_modes.py").exists():
        sys.path.insert(0, str(_p))
        break
import reel_modes as RM   # noqa: E402


def rules():
    return json.loads(RULES.read_text(encoding="utf-8"))


def allowed(mode, r=None):
    """layer -> True/False for this mode now: the table, with Group B (grade, transition, overlay, vfx) off while group_b_live is false."""
    r = r or rules()
    row = dict(r["table"][RM.norm(mode)])
    if not r.get("group_b_live"):
        for k in r["group_b"]:
            row[k] = False
    for k in r.get("live_exceptions", {}).get(RM.norm(mode), []):   # owner exceptions (2026-11-24: transitions in brand-video-render)
        row[k] = True
    return row


def settings(mode, r=None):
    """How much of each 'yes' layer (draft numbers until the owner's tests); {} when none."""
    return dict((r or rules()).get("settings", {}).get(RM.norm(mode), {}))


def check(mode, layers, r=None):
    """Refusals (plain sentences) for the layers a plan wants to use in this mode; [] = all fine."""
    r = r or rules()
    if not mode:
        return [f"no reel_mode given: layers {', '.join(layers)} need one (old numbers 1.1-2.2 are fine)"] if layers else []
    m, row = RM.norm(mode), allowed(mode, r)
    out = []
    for k in layers:
        if row.get(k):
            continue
        why = "never used in render modes" if not r["table"][m].get(k) else "switched off until the owner's tests (group_b_live false)"
        out.append(f"layer '{k}' is off for {m}: {why}")
    return out


def _selftest():
    r = rules()
    assert set(r["table"]) == set(RM.MODES), "table must list exactly the 4 modes"
    for m, row in r["table"].items():
        for k in r["group_b"]:
            assert row[k] == RM.group_b_allowed(m), (m, k, "table and reel_modes disagree")
    on = dict(r, group_b_live=True)
    assert allowed("1.2", on)["overlay"] and not allowed("1.1", on)["overlay"] and not allowed("talking-head-render", on)["grade"]
    off = dict(r, group_b_live=False, live_exceptions={})
    assert not any(allowed(m, off)[k] for m in RM.MODES for k in r["group_b"])
    assert all(allowed(m, off)[k] for m in RM.MODES for k in ("base", "motion_graphics", "captions", "brand_lock", "voice", "sfx"))
    assert check("2.2", ["overlay"], on) == [] and "never used" in check("1.1", ["grade"], on)[0] and "switched off" in check("2.1", ["grade"], off)[0]
    assert check(None, []) == [] and "no reel_mode" in check(None, ["grade"])[0]
    assert settings("talking-head-footage", r)["overlay"]["keep_face_clear"]
    ex = dict(r, group_b_live=False, live_exceptions={"brand-video-render": ["transition"]})
    assert allowed("1.1", ex)["transition"] and not allowed("1.1", ex)["overlay"] and not allowed("2.1", ex)["transition"]
    print("layers_by_mode selftest OK (group_b_live =", r.get("group_b_live"), ")")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        _selftest()
    elif len(sys.argv) == 2:
        for k, v in allowed(sys.argv[1]).items():
            print(f"{k:<16} {'yes' if v else 'no'}")
    else:
        sys.exit(__doc__)
