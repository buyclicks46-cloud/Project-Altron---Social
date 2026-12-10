#!/usr/bin/env python3
"""Free check that a client's provider keys are present and accepted. Stdlib only. Never prints a key.

  python connect_check.py <workspace>          table of green/red per provider; exit 0 = ready, 2 = not ready.
                                               READY writes _system/connections.json (names and status only, no keys), the file the
                                               conductor looks for to know this client's accounts are connected; NOT READY removes it.
  python connect_check.py <workspace> --init   new client: create the workspace folder if missing, its six folders (from the conductor's
                                               client-layout.json) and _system/.env as a blank template (only if no key file exists yet).
                                               Never overwrites anything.

Required, in every client:
  APIFY_TOKEN, SARVAM_API_KEY   fixed providers (competitor data; Tamil / Indian-language voice and transcripts)
  OPENAI_API_KEY                fixed provider for English transcription; not required if providers.json "transcribe"
                                sets "english": "local" (the slower local model)
  the render platform's key     the client's choice, read from providers.json "render" (provider, access, credentials_env):
                                fal.ai -> FAL_KEY; Higgsfield or another API -> the variable name recorded in credentials_env;
                                a connector (access "mcp", e.g. Muapi) or "manual" -> no key, checked in the session instead;
                                no render section yet -> not chosen: does not block (the render skills stop on their own until /render-provider runs).
Optional, required only when chosen:
  ELEVENLABS_API_KEY            voiceover and sound effects; required when providers.json "voice" provider is "elevenlabs",
                                otherwise tested if present and never blocking (added 2026-11-19)
fal, Apify, OpenAI and ElevenLabs keys are tested with a call that costs nothing. Sarvam and other render platforms have no free key test:
they are confirmed by the first real call.
"""
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eligoo_secrets import FILES, find_secret, secret_source  # noqa: E402
from providers_config import avatar_problem, load_section  # noqa: E402

FIXED = [("APIFY_TOKEN", "Apify: competitor and profile data"), ("SARVAM_API_KEY", "Sarvam: Tamil / Indian-language voice and transcripts")]
OPENAI = ("OPENAI_API_KEY", "OpenAI: English transcription")
ELEVENLABS = ("ELEVENLABS_API_KEY", "ElevenLabs: voiceover and sound effects")

TEMPLATE = """# This client's own provider keys. Paste each key after the = sign and save. Never email, zip or share this file.
# Do not put a space around the = sign. Leave a line blank if you do not use that provider.

# --- Fixed for every client ---
# Apify, reads competitor and profile data. Sign up at https://console.apify.com (Settings > API & Integrations). Set a monthly limit there.
APIFY_TOKEN=
# Sarvam, Tamil and other Indian-language voice and transcripts. Sign up at https://www.sarvam.ai and create an API key in its dashboard.
SARVAM_API_KEY=
# OpenAI, English transcription. Sign up at https://platform.openai.com. (Not needed if this client's transcribe setting is "english": "local".)
OPENAI_API_KEY=

# --- Optional ---
# ElevenLabs, voiceover and sound effects. Sign up at https://elevenlabs.io (Developers > API keys). Needed when this client's voice is ElevenLabs.
ELEVENLABS_API_KEY=

# --- Render platform: the client's choice. Fill in the one they use. ---
# fal.ai, images and video. Sign up at https://fal.ai (Dashboard > Keys). Set a spend limit there.
FAL_KEY=
# Higgsfield or another platform with an API: add the variable name its docs give, for example
#   HIGGSFIELD_API_KEY=
# and /render-provider records the same name in this client's render settings (credentials_env).
# A platform that connects as a connector (for example Muapi) or one the client runs by hand needs no key here.
"""


def status(url, headers, body=False):
    try:
        c = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30).status
        return (c, "") if body else c
    except urllib.error.HTTPError as e:
        return (e.code, e.read(2000).decode("utf-8", "replace")) if body else e.code
    except Exception:
        return (0, "") if body else 0


def test(name, key):
    """(ok, note) for a key that is present. Free calls only."""
    if name == "FAL_KEY":  # a job id that cannot exist: 404 = key accepted, 401 = rejected
        c = status("https://queue.fal.run/fal-ai/gpt-image-2/requests/00000000-0000-0000-0000-000000000000/status", {"Authorization": f"Key {key}"})
        return c in (200, 404), f"HTTP {c}" + ("" if c in (200, 404) else " (401 = invalid or revoked)")
    if name == "APIFY_TOKEN":
        c = status("https://api.apify.com/v2/users/me", {"Authorization": f"Bearer {key}"})
        return c == 200, f"HTTP {c}"
    if name == "OPENAI_API_KEY":  # listing models is free
        c = status("https://api.openai.com/v1/models", {"Authorization": f"Bearer {key}"})
        return c == 200, f"HTTP {c}" + ("" if c == 200 else " (401 = invalid or revoked)")
    if name == "ELEVENLABS_API_KEY":  # listing voices is free and is what /brand-audio needs first (voices_read)
        c, txt = status("https://api.elevenlabs.io/v2/voices?page_size=1", {"xi-api-key": key}, body=True)
        if c == 200:
            return True, "HTTP 200"
        if "api_key_id_used_as_api_key" in txt:
            return False, f"HTTP {c} (this is the key's ID, not the key: paste the key that starts with sk_)"
        if "missing_permissions" in txt:
            m = re.search(r"permission (\w+)", txt)
            return False, (f"HTTP {c} (key is valid but restricted: turn on {m.group(1) if m else 'the missing permission'}; "
                           "voice work needs Voices, Text to Speech, Speech to Text and Sound Effects)")
        return False, f"HTTP {c} (401 = invalid or revoked)"
    return True, "present; confirmed on first use"


def required(ws):
    """(required [(env, what)], notes [str], render_platform) from the fixed list and the client's render settings."""
    req = list(FIXED)
    if (load_section(ws, "transcribe")[0] or {}).get("english") != "local":
        req.append(OPENAI)
    if ((load_section(ws, "voice")[0] or {}).get("provider") or "").lower() == "elevenlabs":
        req.append(ELEVENLABS)
    notes, r = [], load_section(ws, "render")[0] or {}
    platform = (r.get("provider") or "").lower() or None
    envs = [e.strip() for e in str(r.get("credentials_env") or "").split(",") if e.strip()]
    if not r:
        notes.append("render platform not chosen yet: /render-provider records it; its key goes in the same file (FAL_KEY for fal.ai, or the name its docs give)")
    elif r.get("access") == "manual" or platform == "manual":
        notes.append("render platform: manual (the client runs the renders themselves): no key needed")
    elif envs:
        req += [(e, f"render platform: {platform or 'custom'}") for e in envs]
    elif r.get("access") == "mcp":
        notes.append(f"render platform {platform or ''} connects as a connector: verify it in the session (references/connectors.md), no key here")
    else:
        notes.append(f"render platform {platform or ''} has no credentials_env recorded: /render-provider must set it")
    av = load_section(ws, "avatar")[0]
    if av:  # optional, never blocks other work: avatar_clip.py refuses the clip itself
        notes.append(f"AI presenter ({av.get('provider')}) connects as a connector: verify it in the session (references/connectors.md), no key here")
        if avatar_problem(ws):
            notes.append(f"AI presenter not usable: {avatar_problem(ws)}")
    return req, notes, platform


SIX = ["00-client-files", "01-brand", "02-content-plan", "03-creatives", "04-delivery", "_system"]


def layout_folders():
    """The client folder list from the conductor's client-layout.json (the one source); built-in six if it is not installed."""
    here = Path(__file__).resolve()
    for p in (here.parents[2] / "conductor", here.parents[3] / "0 Pillars" / "conductor"):
        f = p / "references" / "client-layout.json"
        if f.is_file():
            return list(json.loads(f.read_text(encoding="utf-8"))["folders"])
    return SIX


def init_workspace(ws):
    """New client: make the workspace and its six folders (same set brand-onboarding-ig expects), then the blank key file.
    Idempotent: existing folders and files are never touched or overwritten."""
    made = [d for d in layout_folders() if not (ws / d).is_dir()]
    for d in layout_folders():
        (ws / d).mkdir(parents=True, exist_ok=True)
    if made:
        print(f"workspace {ws}: created {', '.join(made)}")
    have = [f for f in FILES if (ws / f).exists()]
    if have:
        print(f"key file already exists ({', '.join(have)}); not touched. Edit it, then run the check.")
    else:
        (ws / "_system" / ".env").write_text(TEMPLATE, encoding="utf-8")
        print(f"created {ws / '_system' / '.env'} (blank template). The client pastes the keys, saves, then runs the check.")
    print(f"slug = folder name: {ws.name}")


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(a) != 1:
        sys.exit(__doc__)
    ws = Path(a[0]).resolve()
    if "--init" in sys.argv:
        init_workspace(ws)
        return
    if not ws.is_dir():
        sys.exit(f"workspace not found: {ws}. New client? Run with --init first.")
    req, notes, platform = required(ws)
    bad, result = 0, {}
    for name, what in req:
        key = find_secret(name, ws)
        if not key:
            ok, note = False, "missing"
        else:
            ok, note = test(name, key)
            note += f" [{secret_source(name, ws)}]"
        result[name] = "ok" if ok and key else ("missing" if not key else "rejected")
        if not ok:
            bad += 1
        print(f"{'OK  ' if ok else 'FAIL'} {name:18} {what} - {note}")
    if ELEVENLABS not in req:  # optional: tested when present, never blocks
        key = find_secret(ELEVENLABS[0], ws)
        if key:
            ok, note = test(ELEVENLABS[0], key)
            result[ELEVENLABS[0]] = "ok" if ok else "rejected"
            print(f"{'OK  ' if ok else 'WARN'} {ELEVENLABS[0]:18} {ELEVENLABS[1]} (optional) - {note} [{secret_source(ELEVENLABS[0], ws)}]")
        else:
            notes.append("ElevenLabs not set (optional; required when this client's voice provider is elevenlabs)")
    for n in notes:
        print(f"--   {n}")
    marker = ws / "_system" / "connections.json"
    if bad:
        marker.unlink(missing_ok=True)  # a stale READY must not outlive a broken key
    else:
        marker.parent.mkdir(exist_ok=True)
        marker.write_text(json.dumps({"ready": True, "checked": date.today().isoformat(), "render_platform": platform, "providers": result}, indent=1) + "\n", encoding="utf-8")
    print("READY" if not bad else f"NOT READY: {bad} required provider(s) need attention")
    sys.exit(2 if bad else 0)


if __name__ == "__main__":
    main()
