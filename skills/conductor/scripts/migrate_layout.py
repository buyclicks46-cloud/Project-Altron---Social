#!/usr/bin/env python3
"""Move an older client folder (flat root, {slug}_brain/, outputs/) into the six-folder layout in
references/client-layout.json.

    python migrate_layout.py <client folder> [--slug S] [--client-files]          # dry run: prints the plan, moves nothing
    python migrate_layout.py <client folder> [--slug S] [--client-files] --apply  # does it
    python migrate_layout.py <client folder> --undo                               # puts everything back

--client-files also moves every other loose file and folder in the root (the client's own PDFs, videos, sheets)
into 00-client-files/. Without it those stay where they are and are listed.
Nothing is ever overwritten or deleted: a move whose destination exists is skipped and reported.
Every move, and the original text of every pointer file edited, is recorded in _system/layout-migration.json.
"""
import json
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rewrite_paths as RP  # noqa: E402

L = json.loads((HERE.parent / "references" / "client-layout.json").read_text(encoding="utf-8"))
FOLDERS = set(L["folders"])
KINDS = L["creative_kinds"]
LOG = "_system/layout-migration.json"
# files that hold paths to other files; their text is updated after the move
POINTERS = ["01-brand/style-references/_brand_context.json", "_system/routine.json", "_system/*/render.json", "_system/render/*/render.json",
            "02-content-plan/*-content-calendar.json"]


def slug_of(ws, given):
    if given:
        return given
    return re.sub(r"[^a-z0-9]+", "-", ws.name.lower()).strip("-")


def plan_moves(ws, slug, client_files):
    moves, left, seen = [], [], set()

    def add(src, dst):
        if src.as_posix() in seen:
            return
        seen.add(src.as_posix())
        moves.append((src.relative_to(ws).as_posix(), dst.replace("\\", "/")))

    def by_stem(p):
        m = re.match(r"^" + re.escape(slug) + r"-(.+?)(\.[A-Za-z0-9]+)$", p.name)
        if not m:
            return None
        stem = m.group(1)
        if stem in L["files"]:
            return "%s/%s" % (L["files"][stem], p.name)
        if stem.endswith("-insights-log"):
            return "_system/logs/" + p.name
        return None

    # loose files in the root
    for p in sorted(ws.iterdir()):
        if p.is_file():
            d = by_stem(p)
            if d:
                add(p, d)
            elif p.name in L["workspace_files"]:
                add(p, "%s/%s" % (L["workspace_files"][p.name], p.name))
    # whole folders
    for name, dst in (("style-references", "01-brand/style-references"), ("scrape", "_system/scrape"), ("logo", "00-client-files/logo")):
        if (ws / name).is_dir():
            add(ws / name, dst)
    # the old brain folder
    brain = ws / ("%s_brain" % slug)
    if brain.is_dir():
        for p in sorted(brain.iterdir()):
            d = by_stem(p) if p.is_file() else None
            if d:
                add(p, d)
            else:
                left.append(p.relative_to(ws).as_posix())
    # outputs/
    out = ws / "outputs"
    if out.is_dir():
        for p in sorted(out.iterdir()):
            n = p.name
            if p.is_dir() and n == "prompts":
                for q in sorted(p.iterdir()):
                    (add(q, "03-creatives/poster/" + q.name) if q.name.startswith("poster_") else left.append(q.relative_to(ws).as_posix()))
            elif p.is_dir() and n in ("render", "edit", "produce"):
                add(p, "_system/" + n)
            elif p.is_dir() and (n == "REVIEW" or n.startswith("REVIEW - ")):
                add(p, "04-delivery/" + n)
            elif p.is_file() and any(n.startswith(k + "_") for k in KINDS):
                kind = next(k for k in KINDS if n.startswith(k + "_"))
                add(p, "03-creatives/%s/%s" % (kind, n))
            else:
                left.append(p.relative_to(ws).as_posix())
    # everything else that is loose in the root
    rest = []
    for p in sorted(ws.iterdir()):
        if p.name in FOLDERS or p.name.startswith(".") or p.name in ("outputs", "%s_brain" % slug) or p.as_posix() in seen:
            continue
        rest.append(p)
    for p in rest:
        if client_files:
            add(p, "00-client-files/" + p.name)
        else:
            left.append(p.name)
    return moves, left


def resolve(ws, moves):
    ok, skipped = [], []
    taken = set()
    for src, dst in moves:
        d = ws / dst
        if d.exists() or dst in taken:
            skipped.append((src, dst, "destination already exists"))
        else:
            taken.add(dst)
            ok.append((src, dst))
    return ok, skipped


def pointer_files(ws):
    out = []
    for pat in POINTERS:
        out += [p for p in ws.glob(pat) if p.is_file()]
    return sorted(set(out))


def update_pointers(ws, ok):
    """Rewrite paths inside the few files that record where other files are. Returns {rel: original text}."""
    dirs = sorted({(s, d) for s, d in ok if (ws / d).is_dir()}, key=lambda x: -len(x[0]))
    files = sorted({(s, d) for s, d in ok if d.startswith("00-client-files/") and (ws / d).is_file()}, key=lambda x: -len(x[0]))
    edits = {}
    for p in pointer_files(ws):
        t = p.read_text(encoding="utf-8", errors="ignore")
        new, _ = RP.rewrite(t)
        for s, d in dirs:    # a moved folder: only "<folder>/..." is a path, never a bare word like the key "logo"
            new = re.sub(r"(?<![\w/\-.])" + re.escape(s) + r"(?=/)", d, new)
        for s, d in files:   # a moved client file: only a whole quoted value
            new = re.sub(r"(?<=[\"'])" + re.escape(s) + r"(?=[\"'])", d, new)
        if new != t:
            edits[p.relative_to(ws).as_posix()] = t
            p.write_text(new, encoding="utf-8")
    return edits


def tidy(ws, slug):
    for name in ("outputs", "%s_brain" % slug):
        p = ws / name
        if p.is_dir() and not any(p.iterdir()):
            p.rmdir()


def undo(ws):
    f = ws / LOG
    if not f.exists():
        sys.exit("no migration log at %s - nothing to undo" % f)
    log = json.loads(f.read_text(encoding="utf-8"))
    for rel, text in log.get("edits", {}).items():
        (ws / rel).write_text(text, encoding="utf-8")
    for src, dst in reversed(log["moves"]):
        s, d = ws / src, ws / dst
        if d.exists() and not s.exists():
            s.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(d), str(s))
    f.rename(f.with_suffix(".undone.json"))
    print("undone: %d moves put back" % len(log["moves"]))


def main():
    a = sys.argv[1:]
    if not a or a[0].startswith("-"):
        sys.exit(__doc__)
    ws = Path(a[0]).resolve()
    if not ws.is_dir():
        sys.exit("not a folder: %s" % ws)
    if "--undo" in a:
        return undo(ws)
    slug = slug_of(ws, a[a.index("--slug") + 1] if "--slug" in a else None)
    moves, left = plan_moves(ws, slug, "--client-files" in a)
    ok, skipped = resolve(ws, moves)
    brain_seen = (ws / ("%s_brain" % slug)).is_dir() or any(p.name.startswith(slug + "-") for p in ws.iterdir())
    print("client: %s   slug: %s%s" % (ws.name, slug, "" if brain_seen else "   (!) no file starts with this slug - pass --slug if it is wrong"))
    by = {}
    for s, d in ok:
        by.setdefault(d.split("/")[0], []).append((s, d))
    for k in sorted(by):
        print("\n%s  (%d)" % (k, len(by[k])))
        for s, d in by[k][:12]:
            print("   %-58s -> %s" % (s[:58], d))
        if len(by[k]) > 12:
            print("   ... and %d more" % (len(by[k]) - 12))
    if skipped:
        print("\nSKIPPED (%d):" % len(skipped))
        for s, d, why in skipped:
            print("   %s -> %s: %s" % (s, d, why))
    if left:
        print("\nLEFT WHERE IT IS (%d):" % len(left))
        for x in left[:40]:
            print("   " + x)
        if len(left) > 40:
            print("   ... and %d more" % (len(left) - 40))
        if "--client-files" not in a:
            print("   (add --client-files to move the client's own loose files into 00-client-files/)")
    if "--apply" not in a:
        print("\nDRY RUN: %d moves planned, nothing changed. Add --apply to do it." % len(ok))
        return
    if (ws / LOG).exists():
        sys.exit("%s already exists: this folder was migrated before. Use --undo first if you want to redo it." % LOG)
    for d in sorted(FOLDERS):
        (ws / d).mkdir(exist_ok=True)
    done = []
    for s, d in ok:
        (ws / d).parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(ws / s), str(ws / d))
        done.append([s, d])
    edits = update_pointers(ws, ok)
    tidy(ws, slug)
    (ws / "_system").mkdir(exist_ok=True)
    (ws / LOG).write_text(json.dumps({"slug": slug, "moves": done, "edits": edits}, indent=1, ensure_ascii=False), encoding="utf-8")
    print("\nDONE: %d moves, %d pointer file(s) updated. Log: %s   (undo: --undo)" % (len(done), len(edits), LOG))


if __name__ == "__main__":
    main()
