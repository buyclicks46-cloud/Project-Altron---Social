"""Build the voice cookbook (layer 9; owner, 2026-11-23): _system/edit-asset-intelligence/edit-asset-voice-intelligence.docx.
Voices are not library files: they come from providers (Sarvam, ElevenLabs), a client's own clone, or a recording. This cookbook lists the routes,
both providers' voices with what is known about each (ElevenLabs: its own labels; Sarvam: no labels exist, only what was heard in real runs),
the clone recipe's findings, the pronunciation fixes, and per brand: the voice the tools will use (_system/providers.json, which every tool
reads), what 01-brand/{slug}-brand-audio.md says was approved, and a warning when the two disagree.
Sources: /brand-audio references/sarvam-speakers.json, each client's 01-brand/audio/voice-options.json + samples/, _system/providers.json,
01-brand/*-brand-audio.md, /voice-profile-build references (clone-recipe.md, pronunciation-seed.json). Re-run after /brand-audio changes.
Usage: python build_voice_master.py [--workspace <client folder> ...] [--selftest]   (default: every client under ALTRON_CLIENTS)"""
import argparse, datetime, json, os, re, shutil, sys
from pathlib import Path
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Inches, Pt, Twips

HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import assetlib
from build_sfx_master import heading, para, table, page_break, footer, GREY

P1 = HERE.parents[1]                                                   # phase folder on D:, skills folder on C:
SARVAM = P1 / "brand-audio" / "references" / "sarvam-speakers.json"
VPB = P1 / "voice-profile-build" / "references"
OUT = assetlib.LIB / "edit-asset-intelligence" / "edit-asset-voice-intelligence.docx"
CLIENTS = Path(os.environ["ALTRON_CLIENTS"]) if os.environ.get("ALTRON_CLIENTS") else None  # folder holding the client folders
MODE_VOICE = [("brand-video-render", "voiceover: brand voice (clone or library) read by code; no one on screen"),
              ("brand-video-footage", "voiceover over the client's clips: brand voice or the client's own recording"),
              ("talking-head-render", "the brand voice drives the AI avatar's lip-sync: the voice file is finished first, then the clip is made from it"),
              ("talking-head-footage", "the speaker's own filmed voice; a cloned or library voice only for pick-ups or translations")]
ROUTES = [("1 Clone the client's own voice", "/voice-profile-build records 12-15 s, with written consent; /voiceover-render voices scripts with it (Sarvam, or ElevenLabs on a paid plan)", "client's real voice; consent file required"),
          ("2 Library voice", "/brand-audio suggests ElevenLabs voices by their own labels and Sarvam speakers by listening; the owner picks after free previews", "fast; no consent needed (no person's voice copied)"),
          ("3 Owner records", "the owner records the lines; the edit uses the file as the voice layer", "most natural; needs the owner's time")]


def name_of(v):
    return (v.get("name") or "").split(" - ")[0].strip()


def brand_voice(ws):
    """(in use from providers.json, approved line from brand-audio.md, status, conflict?)"""
    prov = {}
    pf = ws / "_system" / "providers.json"
    if pf.is_file():
        prov = json.loads(pf.read_text(encoding="utf-8")).get("voice") or {}
    md = next(iter(sorted((ws / "01-brand").glob("*-brand-audio.md"))), None)
    approved, status = "", ""
    if md:
        t = md.read_text(encoding="utf-8")
        m = re.search(r"^status:\s*(.+)$", t, re.M); status = m.group(1).strip() if m else ""
        m = re.search(r"## Voice in use\s*\n+(.+)", t); approved = m.group(1).strip() if m else ""
    in_use = f"{prov.get('provider', '?')} {prov.get('name') or prov.get('speaker') or prov.get('voice_id') or '?'} ({prov.get('status', '?')}, saved {prov.get('saved', '?')})" if prov else "not set"
    pname = (prov.get("name") or prov.get("speaker") or "").lower()
    conflict = bool(prov and approved and pname and pname not in approved.lower())
    return in_use, approved, status, conflict


def build(workspaces):
    sv = json.loads(SARVAM.read_text(encoding="utf-8"))
    pron = json.loads((VPB / "pronunciation-seed.json").read_text(encoding="utf-8")) if (VPB / "pronunciation-seed.json").exists() else {}
    recipe = (VPB / "clone-recipe.md").read_text(encoding="utf-8") if (VPB / "clone-recipe.md").exists() else ""
    findings = [[c.strip() for c in row.strip().strip("|").split("|")] for row in recipe.splitlines()
                if row.startswith("|") and not row.startswith("|---") and not row.startswith("| Finding")]
    doc = Document(); sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE; sec.page_width, sec.page_height = Twips(16838), Twips(11906)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"): setattr(sec, side, Inches(0.5))
    doc.styles["Normal"].font.name = "Arial"; doc.styles["Normal"].font.size = Pt(9)
    footer(sec)
    today = datetime.date.today().strftime("%d %b %Y").lstrip("0")
    heading(doc, "Edit Asset Intelligence: Layer 9 Voice", 0)
    para(doc, "The spoken voice of every reel and story. Not stored in the edit library: it comes from a provider voice, the client's own clone, or a "
              f"recording. Built {today} by build_voice_master.py. Nothing here describes a voice from its name: only from the provider's own labels "
              "or from what was heard in a real run.", color=GREY)
    heading(doc, "1. Voice in each reel mode", 1)
    table(doc, ["Mode", "What the voice layer is"], [list(r) for r in MODE_VOICE], [3400, 11998], first_bold=True)
    heading(doc, "2. Routes to a brand voice (/brand-audio)", 1)
    table(doc, ["Route", "How", "Trade-off"], [list(r) for r in ROUTES], [3000, 8200, 4198], first_bold=True)
    found = [ws for ws in workspaces if (ws / "01-brand" / "audio" / "voice-options.json").is_file()]
    heading(doc, "3. ElevenLabs voices (the account's library, with ElevenLabs' own labels)", 1)
    if found:
        vo = json.loads((found[0] / "01-brand" / "audio" / "voice-options.json").read_text(encoding="utf-8"))
        samples = {p.name.lower() for ws in found for p in (ws / "01-brand" / "audio" / "samples").glob("*.mp3")}
        rows = []
        for v in sorted(vo.get("elevenlabs") or [], key=lambda v: ((v.get("labels") or {}).get("language") or "zz", name_of(v))):
            lb = v.get("labels") or {}
            prev = "yes" if any(name_of(v).lower() in s for s in samples) else ""
            rows.append([name_of(v), lb.get("gender", ""), lb.get("age", ""), lb.get("language", ""), lb.get("descriptive", ""),
                         lb.get("use_case", ""), v.get("category", ""), (v.get("description") or "")[:150], prev, v.get("voice_id", "")])
        table(doc, ["Voice", "Gender", "Age", "Lang", "Tone", "Use case", "Category", "Its own description", "Preview on disk", "Voice ID"],
              rows, [1300, 700, 700, 550, 1000, 1300, 1000, 5048, 800, 3000])
        para(doc, f"{len(rows)} voices, read from {found[0].name}'s voice-options.json (made {vo.get('made', '?')}; tier {vo.get('elevenlabs_tier', '?')}). "
                  "Previews are ElevenLabs' own stock lines, free. Model used: eleven_multilingual_v2.", size=8, color=GREY)
    else:
        para(doc, "No voice-options.json found: run /brand-audio for a client to list the account's voices.")
    page_break(doc)
    heading(doc, f"4. Sarvam speakers ({sv.get('model')}, {len(sv.get('speakers', []))} voices)", 1)
    para(doc, sv.get("note", ""), size=8, color=GREY)
    tried = sv.get("tried", {})
    table(doc, ["Speaker", "Heard in a real run"], [[s, tried.get(s, "")] for s in sorted(sv.get("speakers", []), key=lambda s: (s not in tried, s))],
          [2400, 12998], first_bold=True)
    para(doc, f"Languages: {', '.join(sv.get('languages', []))}. Pace {sv.get('pace', ['?', '?'])[0]} to {sv.get('pace', ['?', '?'])[1]}. "
              "Captions for Tamil speech come from Sarvam transcription (translit + translate), never local Whisper alone.", size=8, color=GREY)
    heading(doc, "5. Clone recipe (what the 2026-11-09 benchmark found)", 1)
    if findings:
        table(doc, ["Finding", "What we do"], [f[:2] for f in findings], [7700, 7698])
    para(doc, "Reference clip: 12-15 s of one speaker, no music, peak -3 dB. Never promise 'sounds exactly like'; report measurements only. "
              "Written consent from the person is required before any clone.", size=8, color=GREY)
    heading(doc, "6. Pronunciation fixes (starting list)", 1)
    table(doc, ["Word as written", "Spelling sent to the voice"], [[k, v] for k, v in pron.items() if not k.startswith("_")], [5000, 10398])
    para(doc, "A client's own pronunciation.json wins over this list. Judge by ear: transcription cannot confirm English words.", size=8, color=GREY)
    heading(doc, "7. Pace", 1)
    para(doc, "Speak at about 215 words a minute (conductor/references/script-rules.md). Over about 230 in one scene, or 220 in total, a point is dropped or the scene gets longer "
              "before anything is rendered (found live on fl-01: 90 words in 28 s). ElevenLabs speed 0.7-1.2; Sarvam pace 0.5-2.0 (clone default 1.2).")
    page_break(doc)
    heading(doc, "8. Per brand: the voice in use", 1)
    rows, warn = [], []
    for ws in workspaces:
        if not (ws / "_system" / "providers.json").is_file() and not list((ws / "01-brand").glob("*-brand-audio.md")):
            continue
        in_use, approved, status, conflict = brand_voice(ws)
        rows.append([ws.name, in_use, approved[:160] or "-", status or "-", "MISMATCH" if conflict else "ok"])
        if conflict:
            warn.append(ws.name)
    if rows:
        table(doc, ["Brand", "Voice the tools will use (_system/providers.json)", "Approved voice (brand-audio.md)", "Brand-audio status", "Check"],
              rows, [1600, 4300, 5200, 2700, 1598])
    for b in warn:
        para(doc, f"{b}: the tools will voice with a different voice than the one approved in brand-audio.md. Fix: /brand-audio 'use <approved voice>' "
                  "(saves it to providers.json with status approved).", bold=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        made = datetime.date.fromtimestamp(OUT.stat().st_mtime)
        old = OUT.parent / "_old" / f"{OUT.stem}-{made.isoformat()}{OUT.suffix}"
        if made != datetime.date.today() and not old.exists():
            old.parent.mkdir(exist_ok=True); shutil.move(str(OUT), str(old))
    doc.save(OUT)
    return len(rows), warn


def _selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        ws = Path(td); (ws / "_system").mkdir(); (ws / "01-brand").mkdir()
        (ws / "_system" / "providers.json").write_text(json.dumps({"voice": {"provider": "elevenlabs", "name": "Liam", "status": "provisional"}}), encoding="utf-8")
        (ws / "01-brand" / "x-brand-audio.md").write_text("status: approved\n\n## Voice in use\nElevenLabs Kathiravan (id) approved\n", encoding="utf-8")
        assert brand_voice(ws)[3] is True
        (ws / "_system" / "providers.json").write_text(json.dumps({"voice": {"provider": "elevenlabs", "name": "Kathiravan"}}), encoding="utf-8")
        assert brand_voice(ws)[3] is False
    assert name_of({"name": "Velan - Real & Friendly"}) == "Velan"
    print("build_voice_master selftest OK")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workspace", action="append"); ap.add_argument("--selftest", action="store_true"); a = ap.parse_args()
    if a.selftest:
        _selftest(); sys.exit()
    ws = [Path(w) for w in a.workspace] if a.workspace else ([p for p in CLIENTS.iterdir() if p.is_dir()] if CLIENTS and CLIENTS.exists() else [])
    n, warn = build(ws)
    print(f"voice: {n} brand(s) listed, mismatches: {warn or 'none'} -> {OUT}")
