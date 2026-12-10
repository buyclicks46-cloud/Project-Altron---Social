#!/usr/bin/env python3
"""One provider file per client: <workspace>/_system/providers.json. Stdlib only. Never holds a key (keys: eligoo_secrets.py).

  {"version": 1, "render": {...}, "scrape": {...}, "voice": {...}, "transcribe": {...}, "sound": {...}, "avatar": {...}}

  render  what used to be render-provider.json   (platform, models, field names)
  scrape  what used to be scrape-provider.json   (adapters per job)
  voice   what used to be routine.json "voice"   (Sarvam / minimax / elevenlabs settings; "provider": "elevenlabs" makes
          connect_check require ELEVENLABS_API_KEY)
  transcribe  speech-to-text routing for brand-edit (English engine and model, Sarvam mode, the client's speech language)
  sound   sound-effect sources set by /brand-audio (2026-11-19): {"elevenlabs": true/false} lets brand-sound-effect generate
          a sound the library and Openverse could not fill (paid, ElevenLabs credits)
  avatar  the AI presenter of talking-head-render reels (2026-12-03): {"provider": "heygen", "access": "mcp", "presenter":
          {"name", "avatar_id", "kind": "stock|invented|real_person", "consent"}, "lipsync": {"en": "pass|fail"}}.
          Written by render-provider/scripts/avatar_clip.py; a real person's face needs their consent file

Readers call load_section(ws, name). If providers.json has no such section the old file is read instead
(_system/ first, then the workspace root of an unmigrated flat client), so nothing breaks before migration.

  python providers_config.py show <workspace>              which section comes from where
  python providers_config.py migrate <workspace> [--dry-run]
  python providers_config.py selftest
"""
import json
import os
import sys
from datetime import date
from pathlib import Path

SECTIONS = ("render", "scrape", "voice", "transcribe", "sound", "avatar")
CONSENT_FIELDS = ("owner", "relationship", "permitted_uses", "confirmed_by", "confirmed_on")
LEGACY_FILE = {"render": "render-provider.json", "scrape": "scrape-provider.json"}
LEGACY_DIRS = ("_system", ".")


def providers_path(ws):
    return Path(ws) / "_system" / "providers.json"


def _read_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def load_providers(ws):
    """The providers.json dict, or {} if absent or unreadable."""
    d = _read_json(providers_path(ws))
    return d if isinstance(d, dict) else {}


def _legacy(ws, section):
    """(data, path) from the old file, or (None, None). Only render, scrape and voice ever had one."""
    if section not in LEGACY_FILE and section != "voice":
        return None, None
    for d in LEGACY_DIRS:
        name = LEGACY_FILE.get(section, "routine.json")
        p = Path(ws) / d / name
        data = _read_json(p) if p.is_file() else None
        if section == "voice":
            data = data.get("voice") if isinstance(data, dict) else None
        if isinstance(data, dict) and data:
            return data, p
    return None, None


def load_section(ws, section):
    """(data, source) where source is the file it came from, or (None, None) if the client has no such settings."""
    assert section in SECTIONS, section
    data = load_providers(ws).get(section)
    if isinstance(data, dict) and data:
        return data, str(providers_path(ws))
    return _legacy(ws, section)


def save_section(ws, section, data):
    assert section in SECTIONS, section
    p = providers_path(ws)
    p.parent.mkdir(parents=True, exist_ok=True)
    allp = load_providers(ws)
    allp.setdefault("version", 1)
    allp[section] = data
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(allp, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, p)
    return p


def avatar_problem(ws):
    """Why this client's AI presenter may not be used, in plain words; None = usable. The one place the consent rule lives."""
    pr = (load_section(ws, "avatar")[0] or {}).get("presenter") or {}
    if not pr.get("avatar_id"):
        return "no AI presenter saved for this brand yet: /render-provider, 'Setting up an AI presenter'"
    if pr.get("kind") not in ("stock", "invented", "real_person"):
        return f"presenter kind {pr.get('kind')!r} is not stock, invented or real_person (a brand mascot is never a presenter)"
    if pr["kind"] == "real_person":
        c = _read_json(Path(ws) / (pr.get("consent") or "_none_"))
        missing = [k for k in CONSENT_FIELDS if not str((c if isinstance(c, dict) else {}).get(k) or "").strip()]
        if missing or c.get("avatar_id") != pr["avatar_id"]:
            return f"no complete consent on file for {pr.get('name')}'s face ({', '.join(missing) or 'it is for another face'}): ask the person, then save it"
    return None


def migrate(ws, dry=False):
    """Copy each old file's settings into providers.json. Old render/scrape files are renamed *.migrated-<date>
    (reversible); routine.json is left alone (its voice block is copied, and providers.json wins from then on)."""
    report = []
    stamp = date.today().isoformat()
    for section in SECTIONS:
        if isinstance(load_providers(ws).get(section), dict) and load_providers(ws).get(section):
            report.append((section, "already in providers.json"))
            continue
        data, src = _legacy(ws, section)
        if not data:
            report.append((section, "nothing to migrate"))
            continue
        report.append((section, f"{'would copy' if dry else 'copied'} from {src}"))
        if dry:
            continue
        save_section(ws, section, data)
        if section in LEGACY_FILE:
            os.replace(src, str(src) + f".migrated-{stamp}")
    return report


def _selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        ws = Path(t)
        assert load_section(ws, "render") == (None, None)
        (ws / "render-provider.json").write_text('{"provider": "fal"}')       # unmigrated flat client
        (ws / "routine.json").write_text('{"slug": "x", "voice": {"provider": "sarvam"}}')
        assert load_section(ws, "render")[0] == {"provider": "fal"}
        assert load_section(ws, "voice")[0] == {"provider": "sarvam"}
        assert load_section(ws, "avatar") == load_section(ws, "transcribe") == (None, None), "routine.json is not another section's settings"
        (ws / "_system").mkdir()
        (ws / "_system" / "scrape-provider.json").write_text('{"jobs": {}, "version": 1, "adapters": {"a": 1}}')
        assert load_section(ws, "scrape")[0]["adapters"] == {"a": 1}
        dry = migrate(ws, dry=True)
        assert not providers_path(ws).exists() and len(dry) == len(SECTIONS)
        migrate(ws)
        assert load_providers(ws)["render"] == {"provider": "fal"} and load_providers(ws)["voice"] == {"provider": "sarvam"}
        assert not (ws / "render-provider.json").exists() and (ws / f"render-provider.json.migrated-{date.today().isoformat()}").exists()
        assert (ws / "routine.json").exists(), "routine.json must stay"
        assert load_section(ws, "render")[1].endswith("providers.json")
        save_section(ws, "voice", {"provider": "minimax"})
        assert load_section(ws, "voice")[0] == {"provider": "minimax"} and load_providers(ws)["render"], "save keeps other sections"
        assert {s for s, m in migrate(ws) if m == "already in providers.json"} == {"render", "scrape", "voice"}, "migrate twice is harmless, and only real old settings were copied"
        assert "no AI presenter" in avatar_problem(ws)
        pr = {"name": "A", "avatar_id": "id1", "kind": "stock"}
        save_section(ws, "avatar", {"presenter": pr}); assert avatar_problem(ws) is None
        save_section(ws, "avatar", {"presenter": dict(pr, kind="mascot")}); assert "mascot" in avatar_problem(ws)
        save_section(ws, "avatar", {"presenter": dict(pr, kind="real_person", consent="_system/c.json")}); assert "consent" in avatar_problem(ws)
        c = dict.fromkeys(CONSENT_FIELDS, "x")
        (ws / "_system" / "c.json").write_text(json.dumps(dict(c, avatar_id="other"))); assert "another face" in avatar_problem(ws)
        (ws / "_system" / "c.json").write_text(json.dumps(dict(c, avatar_id="id1"))); assert avatar_problem(ws) is None
    print("selftest ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["selftest"]:
        _selftest()
    elif len(a) >= 2 and a[0] == "show":
        for s in SECTIONS:
            d, src = load_section(a[1], s)
            print(f"{s:7} {'(none)' if d is None else src}")
    elif len(a) >= 2 and a[0] == "migrate":
        for s, msg in migrate(a[1], dry="--dry-run" in a):
            print(f"{s:7} {msg}")
    else:
        sys.exit(__doc__)
