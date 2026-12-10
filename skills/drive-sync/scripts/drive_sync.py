#!/usr/bin/env python3
"""Drive copy for a brand: the computer folder stays the master, Google Drive holds the copy people read and comment on.
Calls Google Drive / Google Docs through the Composio CLI (one Google sign-in per PC). Never shares anything.

  python drive_sync.py status  <workspace>
  python drive_sync.py init    <workspace> [--name Eligoo]
  python drive_sync.py sheet   <workspace> --id <sheetId> --month YYYY-MM [--name "Eligoo Content Archive - December 2026"]
  python drive_sync.py reel-doc <workspace> (--post reel-01 | --all)
  python drive_sync.py doc     <workspace> --drawer "04 Approvals" --title "..." --md-file path [--key delivery]
  python drive_sync.py file    <workspace> --drawer "03 Creatives to review" --path file [--name N]   (up to 5 MB)

Exit codes: 0 ok, 3 not connected or no Drive folder yet (callers carry on and say so in one line), 1 a call failed.
Registry: <workspace>/_system/drive.json (ids only, no keys).
"""
import argparse, datetime, glob, hashlib, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

DRAWERS = ["01 Plan", "02 Reel scripts", "03 Creatives to review", "04 Approvals", "05 Brand", "06 Reports"]
CLI = shutil.which("composio") or "composio"


class Skip(Exception):
    """Not connected or no folder yet: callers carry on."""


# ------------------------------------------------------------------ composio
def run(slug, payload):
    f = Path(tempfile.gettempdir()) / "drive_sync_payload.json"
    f.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    shell = CLI.lower().endswith((".cmd", ".bat")) or CLI == "composio"
    r = subprocess.run([CLI, "execute", slug, "-d", "@" + str(f)], capture_output=True, text=True, encoding="utf-8", shell=shell and sys.platform == "win32")
    if "{" not in r.stdout:
        raise SystemExit(f"{slug}: no answer from Composio. {r.stderr.strip()[:300]}")
    out = json.loads(r.stdout[r.stdout.index("{"):])
    if not out.get("successful"):
        raise SystemExit(f"{slug} failed: {out.get('error')}")
    return out.get("data") or {}


def linked(toolkit):
    shell = CLI == "composio" and sys.platform == "win32"
    r = subprocess.run([CLI, "link", toolkit, "--list"], capture_output=True, text=True, encoding="utf-8", shell=shell)
    try:
        d = json.loads(r.stdout[r.stdout.index("{"):])
        return any(i.get("status") == "ACTIVE" for i in d.get("items", []))
    except Exception:
        return False


def need_connection():
    missing = [t for t in ("googledrive", "googledocs") if not linked(t)]
    if missing:
        raise Skip("Google is not connected for " + ", ".join(missing) + ". Run: composio link <toolkit> and approve in the browser.")


# ------------------------------------------------------------------ registry
def paths(ws):
    ws = Path(ws)
    return ws, ws / "_system" / "drive.json"


def load(ws):
    _, p = paths(ws)
    if not p.exists():
        raise Skip("No Drive folder for this brand yet. Run: python drive_sync.py init <workspace>")
    d = json.loads(p.read_text(encoding="utf-8"))
    d.setdefault("docs", {})
    for k, v in (d.pop("reel_docs", None) or {}).items():  # first version of the file
        d["docs"].setdefault(f"reel:{k}", {"id": v["id"], "drawer": v.get("folder", "02 Reel scripts"), "hash": None})
    d.setdefault("sheets", {}); d.setdefault("files", {})
    return d


def save(ws, d):
    _, p = paths(ws)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")


def sha(s):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()


def drawer_id(d, name):
    if name not in d["folders"]:
        raise SystemExit(f"unknown drawer {name!r}; use one of {list(d['folders'])}")
    return d["folders"][name]


# ------------------------------------------------------------------ markdown helpers
def flatten_tables(md):
    """Several tables in one Google Doc write can fail (400). Turn table rows into bullet lines."""
    out = []
    for line in md.splitlines():
        s = line.strip()
        if s.startswith("|") and s.endswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            out.append("- " + "  ·  ".join(c for c in cells if c))
        else:
            out.append(line)
    return "\n".join(out)


def first(ws, pattern):
    hits = sorted(glob.glob(str(Path(ws) / pattern)))
    return Path(hits[-1]) if hits else None


def mentions(path, needle, word=None):
    if not path or not Path(path).exists():
        return False
    for line in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
        if needle in line and (word is None or re.search(word, line, re.I)):
            return True
    return False


# ------------------------------------------------------------------ commands
def cmd_status(a):
    ok = {t: linked(t) for t in ("googledrive", "googledocs")}
    print("Google Drive:", "connected" if ok["googledrive"] else "NOT connected", "| Google Docs:", "connected" if ok["googledocs"] else "NOT connected")
    _, p = paths(a.workspace)
    print("Drive folder:", f"yes ({p})" if p.exists() else "none yet (run init)")
    if not all(ok.values()):
        raise Skip("Run: composio link googledrive ; composio link googledocs (approve each in the browser).")


def cmd_init(a):
    need_connection()
    ws, p = paths(a.workspace)
    if p.exists():
        print("already set up:", p); return
    name = a.name or ws.name.title()
    found = run("GOOGLEDRIVE_FIND_FOLDER", {"name_exact": name, "page_size": 20}).get("files", [])
    root = found[0] if found else run("GOOGLEDRIVE_CREATE_FOLDER", {"name": name})
    rid = root["id"]
    folders = {}
    for dn in DRAWERS:
        hit = run("GOOGLEDRIVE_FIND_FOLDER", {"name_exact": dn, "parent_id": rid, "page_size": 5}).get("files", [])
        folders[dn] = (hit[0] if hit else run("GOOGLEDRIVE_CREATE_FOLDER", {"name": dn, "parent_id": rid}))["id"]
    save(a.workspace, {"brand": ws.name.lower(), "created": datetime.date.today().isoformat(),
                       "note": "Drive is the copy for people; the computer folder stays the master. Ids only, no keys.",
                       "root_folder": {"name": name, "id": rid, "url": f"https://drive.google.com/drive/folders/{rid}"},
                       "folders": folders, "sheets": {}, "docs": {}, "files": {}})
    print(f"created '{name}' with {len(DRAWERS)} drawers: https://drive.google.com/drive/folders/{rid}")


def put_doc(ws, d, key, drawer, title, md):
    """Create the Doc in its drawer, or replace its text when the copy changed. Returns 'created' | 'updated' | 'unchanged'."""
    h = sha(md)
    cur = d["docs"].get(key)
    if cur and cur.get("hash") == h and cur.get("title") == title:
        return "unchanged", cur["id"]
    if cur:
        run("GOOGLEDOCS_UPDATE_DOCUMENT_MARKDOWN", {"id": cur["id"], "markdown": md})
        if cur.get("title") != title:
            run("GOOGLEDRIVE_UPDATE_FILE_METADATA_PATCH", {"fileId": cur["id"], "title": title})
        cur.update(hash=h, title=title); save(ws, d)
        return "updated", cur["id"]
    made = run("GOOGLEDOCS_CREATE_DOCUMENT_MARKDOWN", {"title": title, "markdown_text": md})
    did = made.get("documentId") or made.get("id") or (made.get("response_data") or {}).get("documentId")
    if not did:
        raise SystemExit("Doc created but no id came back: " + json.dumps(made)[:300])
    run("GOOGLEDRIVE_MOVE_FILE", {"file_id": did, "add_parents": drawer_id(d, drawer)})
    d["docs"][key] = {"id": did, "title": title, "drawer": drawer, "hash": h}
    save(ws, d)
    return "created", did


def cmd_doc(a):
    need_connection(); d = load(a.workspace)
    md = flatten_tables(Path(a.md_file).read_text(encoding="utf-8"))
    key = a.key or "doc:" + re.sub(r"\W+", "-", a.title.lower()).strip("-")
    what, did = put_doc(a.workspace, d, key, a.drawer, a.title, md)
    if a.public:  # owner rule 2026-11-20: free giveaway Docs (ManyChat) are view-only for anyone with the link; never edit rights
        run("GOOGLEDRIVE_ADD_FILE_SHARING_PREFERENCE", {"file_id": did, "role": "reader", "type": "anyone"})
        d["docs"][key]["public"] = "anyone with the link, view only"; save(a.workspace, d)
    print(f"{what}{' (public, view only)' if a.public else ''}: {a.title} -> https://docs.google.com/document/d/{did}/edit")


def _mode_label(m, build=None, look=None):
    """Reel mode as shown in the client doc (reel modes v2, 2026-11-23; old numbers 1.1-2.2 are read too)."""
    d = Path(__file__).resolve().parents[2] / "conductor" / "scripts"   # same level on D: (0 Pillars) and C: (flat)
    if (d / "reel_modes.py").exists() and str(d) not in sys.path:
        sys.path.insert(0, str(d))
    try:
        import reel_modes as RM
        return RM.label(m, build, look)
    except (ImportError, ValueError):
        return "—"


def reel_md(ws, slug, p):
    b = p["script_beats"]; date = datetime.date.fromisoformat(p["scheduled_date"]); pid = p["id"]
    script = " ".join(b[k] for k in ("hook", "context", "escalation", "turn", "resolution"))
    mode = _mode_label(p.get("reel_mode"), p.get("reel_build"), p.get("talking_look"))
    pat = p.get("hook_pattern", "—") + (f" (hook bank {p['hook_bank_id']})" if p.get("hook_bank_id") else " (repurposed: keeps its source's hook mechanism)" if p.get("repurpose_of") else "")
    src = ""
    if p.get("repurpose_of"):
        src = f"\n## Source reel\n\nRepurposed from {p['repurpose_of']}. Keeps the source's structure and content, in the brand's own words. Structure: {p['framework'].replace('extracted: ', '')}\n"
    sb = first(ws, f"03-creatives/reel/{pid}/reel_{pid}_*.md")
    rendered = first(ws, f"03-creatives/reel/{pid}/reel_{pid}_*.mp4")
    final = first(ws, f"03-creatives/reel/{pid}/reel_{pid}_*final*.mp4")
    delivery = first(ws, f"04-delivery/{slug}-client-delivery.md")
    plog = first(ws, f"04-delivery/{slug}-ig-fb-publish-log.md")
    sfx = first(ws, f"_system/logs/{slug}-sound-effect-log.md")
    edit = first(ws, f"_system/logs/{slug}-brand-edit-log.md")
    qa = p.get("qa_gate") or {}
    status = [f"Copy: written. QA gate {qa.get('result', '—')} ({qa.get('score', '—')}/25).",
              f"Storyboard (/reel-director): {'done' if sb else 'not started'}",
              f"Render (/reel-render): {'done' if rendered else 'not started'}",
              f"Sound effects: {'logged' if mentions(sfx, pid) else 'not started'}",
              f"Edit (/brand-edit): {'logged' if mentions(edit, pid) or final else 'not started'}",
              f"Client approval: {'approved' if mentions(delivery, pid, r'approved') else 'not yet'}",
              f"Posting: {'in the publish log' if mentions(plog, pid) else 'not posted'}"]
    board = ""
    if sb:
        board = "\n## Storyboard\n\n" + flatten_tables(sb.read_text(encoding="utf-8")) + "\n"
    return f"""**Scheduled:** {date.strftime('%A %d %B %Y')}  ·  **Mode:** {mode}  ·  **Post id:** {pid}

**Framework:** {p.get('framework', '—')}  ·  **Hook pattern:** {pat}

## Voiceover script (final copy)

{script}

## The five beats

- **Hook:** {b['hook']}
- **Context:** {b['context']}
- **Escalation:** {b['escalation']}
- **Turn:** {b['turn']}
- **Resolution:** {b['resolution']}

## Caption

{p['caption']}

**Hashtags:** {' '.join(p.get('hashtags', []))}
{src}{board}
## Where this reel stands

""" + "\n".join("- " + s for s in status) + f"""

*Status is read from the files on the computer and refreshed whenever a step finishes.*

## Notes

The master copy of this script lives in the calendar file on the computer and in the month's sheet. If you change a line here, tell Claude so the calendar file and the sheet change with it. A refresh replaces this Doc's text, so settle any open comments first.
"""


def cmd_reel_doc(a):
    need_connection(); d = load(a.workspace)
    ws = Path(a.workspace); slug = ws.name.lower()
    cal = json.loads(first(ws, f"02-content-plan/{slug}-content-calendar.json").read_text(encoding="utf-8"))
    reels = [p for p in cal["posts"] if p["type"] == "reel"]
    if a.post:
        reels = [p for p in reels if p["id"] == a.post]
        if not reels:
            raise SystemExit(f"{a.post} is not a reel in the calendar")
    for p in reels:
        what, did = put_doc(a.workspace, d, f"reel:{p['id']}", "02 Reel scripts", f"{p['id']} · {p['title']}", reel_md(ws, slug, p))
        print(f"{what}: {p['id']} -> https://docs.google.com/document/d/{did}/edit")


def cmd_sheet(a):
    need_connection(); d = load(a.workspace)
    run("GOOGLEDRIVE_MOVE_FILE", {"file_id": a.id, "add_parents": drawer_id(d, "01 Plan")})
    if a.name:
        run("GOOGLEDRIVE_UPDATE_FILE_METADATA_PATCH", {"fileId": a.id, "title": a.name})
    d["sheets"][a.month] = {"name": a.name or d["sheets"].get(a.month, {}).get("name"), "id": a.id, "folder": "01 Plan"}
    save(a.workspace, d)
    print(f"filed in 01 Plan: https://docs.google.com/spreadsheets/d/{a.id}/edit")


def cmd_file(a):
    need_connection(); d = load(a.workspace)
    p = Path(a.path)
    if p.stat().st_size > 5 * 1024 * 1024:
        raise SystemExit(f"{p.name} is over 5 MB; the simple upload cannot take it (large videos are not wired yet)")
    key = f"{a.drawer}/{a.name or p.name}"
    if key in d["files"]:
        print("already uploaded:", key); return
    # the upload tool takes the file through --file, not through the JSON body
    f = Path(tempfile.gettempdir()) / "drive_sync_payload.json"
    f.write_text(json.dumps({"folder_to_upload_to": drawer_id(d, a.drawer)}), encoding="utf-8")
    shell = CLI == "composio" and sys.platform == "win32"
    out = subprocess.run([CLI, "execute", "GOOGLEDRIVE_UPLOAD_FILE", "-d", "@" + str(f), "--file", str(p)], capture_output=True, text=True, encoding="utf-8", shell=shell)
    if "{" not in out.stdout:
        raise SystemExit("upload: no answer. " + out.stderr.strip()[:300])
    res = json.loads(out.stdout[out.stdout.index("{"):])
    if not res.get("successful"):
        raise SystemExit("upload failed: " + str(res.get("error")))
    fid = (res.get("data") or {}).get("id") or ((res.get("data") or {}).get("response_data") or {}).get("id")
    if fid and a.name and a.name != p.name:  # the upload keeps the local file name; rename to the asked one
        run("GOOGLEDRIVE_UPDATE_FILE_METADATA_PATCH", {"fileId": fid, "title": a.name})
    d["files"][key] = {"id": fid, "drawer": a.drawer}; save(a.workspace, d)
    print(f"uploaded: {key} -> {fid}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("status", "init", "sheet", "reel-doc", "doc", "file"):
        s = sub.add_parser(name); s.add_argument("workspace")
        if name == "init": s.add_argument("--name")
        if name == "sheet": s.add_argument("--id", required=True); s.add_argument("--month", required=True); s.add_argument("--name")
        if name == "reel-doc": g = s.add_mutually_exclusive_group(required=True); g.add_argument("--post"); g.add_argument("--all", action="store_true")
        if name == "doc": s.add_argument("--drawer", required=True); s.add_argument("--title", required=True); s.add_argument("--md-file", required=True); s.add_argument("--key"); s.add_argument("--public", action="store_true", help="free giveaway Doc: anyone with the link can view")
        if name == "file": s.add_argument("--drawer", required=True); s.add_argument("--path", required=True); s.add_argument("--name")
    a = ap.parse_args()
    try:
        {"status": cmd_status, "init": cmd_init, "sheet": cmd_sheet, "reel-doc": cmd_reel_doc, "doc": cmd_doc, "file": cmd_file}[a.cmd](a)
    except Skip as e:
        print("SKIPPED (not blocking):", e); sys.exit(3)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
