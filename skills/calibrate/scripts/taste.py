#!/usr/bin/env python
"""A brand's taste and rules, in one file: 01-brand/{slug}-calibration.md. Makers read it before they make; the approval box writes it.

  python taste.py read   <brand folder> --area poster[,hook]      what the maker must follow
  python taste.py add    <brand folder> --area poster --text "..." --post poster-01 --words "their words" [--always]
  python taste.py again  <brand folder> T-001 --post poster-02 --words "..."      said again: trying -> fixed
  python taste.py rule   <brand folder> --area poster --text "..." --post poster-01 --words "..."   checkers enforce it
  python taste.py remove <brand folder> T-001 --why "..."         T- or R-; kept in the file, no longer used
  python taste.py list   <brand folder>
  python taste.py --selftest

Status in the heading: active (a rule, checkers enforce it), taste-trying, taste-fixed (guide the maker only, no checker reads
them), removed/retired. Motion rules are /calibrate's and film-direction's: read here never prints them.
"""
import argparse, re, sys, tempfile
from datetime import date
from pathlib import Path

AREAS = "poster carousel reel story script caption hook cover voice sound motion topics all".split()
HEADER = """# Calibration rules: {brand}

The owner's corrections on past work. "active" rules are followed by the makers and enforced by the checkers. "taste-trying" and "taste-fixed" entries only guide the makers: no checker ever fails a post on taste. Written by /calibrate and by the "anything to change?" box at approval. Nothing is deleted.
"""


def brand_file(ws):
    brand = Path(ws) / "01-brand"
    if not brand.is_dir():
        raise SystemExit(f"no 01-brand folder in {ws}: give the brand's own folder")
    for pat in ("*-calibration.md", "*-brand-dna.md"):
        found = sorted(brand.glob(pat))
        if found:
            slug = found[0].name[: -len(pat) + 1]
            break
    else:
        slug = Path(ws).resolve().name.lower().replace(" ", "-")
    return brand / f"{slug}-calibration.md"


def entries(text):
    for block in re.split(r"(?m)^## ", text)[1:]:
        head, *body = block.splitlines()
        parts = [x.strip() for x in head.split("|")]
        if len(parts) >= 3:
            fields = dict(m.groups() for line in body if (m := re.match(r"- ([A-Za-z ]+?):\s*(.*)", line)))
            yield {"id": parts[0], "title": parts[1], "status": parts[-1].lower(), **{k.lower(): v for k, v in fields.items()}}


def one_line(s):
    return " ".join(s.replace("|", "/").split())


def append(path, prefix, status, text, fields):
    old = path.read_text(encoding="utf-8") if path.exists() else HEADER.format(brand=path.name.split("-calibration")[0].title())
    n = max([int(m) for m in re.findall(rf"(?m)^## {prefix}-(\d+)", old)], default=0) + 1
    eid = f"{prefix}-{n:03d}"
    block = f"## {eid} | {' '.join(one_line(text).split()[:11])} | {status}\n" + "".join(f"- {k}: {one_line(v)}\n" for k, v in fields)
    path.write_text(old.rstrip("\n") + "\n\n" + block, encoding="utf-8")
    return eid


def change(path, eid, status, line):
    """New status in the heading of one entry, and one more line under it."""
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    blocks = re.split(r"(?m)^(?=## )", text)
    for i, b in enumerate(blocks):
        if b.startswith(f"## {eid} |"):
            head, _, body = b.partition("\n")
            tail = "\n\n" if i + 1 < len(blocks) else "\n"
            blocks[i] = head.rsplit("|", 1)[0] + f"| {status}\n" + body.rstrip("\n") + f"\n- {line}" + tail
            path.write_text("".join(blocks), encoding="utf-8")
            return
    raise SystemExit(f"no entry {eid} in {path}")


def areas(s):
    got = [a.strip().lower() for a in s.split(",") if a.strip()]
    if not got or not set(got) <= set(AREAS):
        raise SystemExit(f"--area must be from: {' '.join(AREAS)}")
    return got


def add(ws, area, text, post, words, always=False):
    today = date.today().isoformat()
    return append(brand_file(ws), "T", "taste-fixed" if always else "taste-trying", text,
                  [("Preference", text), ("Area", ", ".join(areas(area))), ("From", f'{today}, {post}: "{words}"')])


def again(ws, eid, post, words):
    path = brand_file(ws)
    e = next((x for x in entries(path.read_text(encoding="utf-8") if path.exists() else "") if x["id"] == eid), None)
    if not e or not e["status"].startswith("taste-"):
        raise SystemExit(f"{eid} is not a live taste entry")
    change(path, eid, "taste-fixed", f'Repeated: {date.today().isoformat()}, {one_line(post)}: "{one_line(words)}"')


def rule(ws, area, text, post, words):
    today, got = date.today().isoformat(), areas(area)
    if "motion" in got:  # film-direction needs a Check line, which only /calibrate writes
        raise SystemExit("a motion rule needs a measured check: save it as taste, or use /calibrate")
    return append(brand_file(ws), "R", "active", text,
                  [("Rule", text), ("Applies to", f"both; {', '.join(got)}"), ("From", f'{today}, owner correction on {post}: "{words}"'),
                   ("Approved", f"{today}, owner, approval box")])


def remove(ws, eid, why):
    today = date.today().isoformat()
    change(brand_file(ws), eid, f"removed {today}" if eid.startswith("T") else f"retired {today}", f"Removed: {today}, {one_line(why)}")


def read(ws, area):
    want, path = set(areas(area)), brand_file(ws)
    es = list(entries(path.read_text(encoding="utf-8"))) if path.exists() else []
    out = [f"RULE {e['id']} (applies to {e.get('applies to', 'all')}): {e.get('rule', e['title'])}"
           for e in es if e["status"] == "active" and "motion" not in e.get("applies to", "").lower()]
    for status, label in (("taste-fixed", "TASTE, follow"), ("taste-trying", "TASTE, trying: follow unless it clashes with this post")):
        for e in es:
            mine = {a.strip() for a in e.get("area", "").split(",")}
            if e["status"] == status and ("all" in want or "all" in mine or mine & want):
                out.append(f"{label} {e['id']} ({e.get('area')}): {e.get('preference', e['title'])}")
    return "\n".join(out) or "none"


def selftest():
    with tempfile.TemporaryDirectory() as t:
        ws = Path(t)
        (ws / "01-brand").mkdir()
        (ws / "01-brand/acme-brand-dna.md").write_text("x")
        assert read(ws, "poster") == "none"
        a = add(ws, "poster,carousel", "Keep the logo small", "poster-01", "logo too big")
        assert a == "T-001" and brand_file(ws).name == "acme-calibration.md"
        assert "trying" in read(ws, "poster") and read(ws, "voice") == "none"
        b = add(ws, "reel", "Faster | cuts\nplease", "reel-01", "slow", always=True)
        again(ws, a, "poster-02", "still big")                       # the done-when of step 1
        assert "TASTE, follow T-001" in read(ws, "poster") and "trying" not in read(ws, "poster")
        assert "Faster / cuts please" in read(ws, "reel") and b == "T-002"
        r = rule(ws, "poster", "Never write a price", "poster-02", "never a price")
        assert r == "R-001" and "RULE R-001" in read(ws, "voice")
        remove(ws, a, "changed my mind")
        remove(ws, r, "prices are back")
        assert read(ws, "poster") == "none" and "Repeated:" in brand_file(ws).read_text(encoding="utf-8")
        assert add(ws, "hook", "Ask a question", "reel-02", "q") == "T-003"      # numbers are never reused
        for bad in (lambda: again(ws, a, "p", "w"), lambda: add(ws, "banner", "x", "p", "w"), lambda: remove(ws, "T-099", "x"),
                    lambda: rule(ws, "motion", "No shot over 2 seconds", "p", "w")):
            try:
                bad()
                raise AssertionError("should have refused")
            except SystemExit:
                pass
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "film-direction/scripts"))
        try:
            import brand_rules  # the motion checks must keep reading the same file
            assert brand_rules.parse(brand_file(ws).read_text(encoding="utf-8")) == []
        except ImportError:
            pass
    print("taste selftest OK")


def main():
    if sys.argv[1:2] == ["--selftest"]:
        return selftest()
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices="read add again rule remove list".split())
    ap.add_argument("ws")
    ap.add_argument("id", nargs="?")
    for flag in ("area", "text", "post", "words", "why"):
        ap.add_argument(f"--{flag}")
    ap.add_argument("--always", action="store_true")
    a = ap.parse_args()

    def need(*names):
        missing = [n for n in names if not getattr(a, n)]
        if missing:
            ap.error(f"{a.cmd} needs {', '.join(missing)}")
        return [getattr(a, n) for n in names]
    if a.cmd == "read":
        print(read(a.ws, *need("area")))
    elif a.cmd == "add":
        print(add(a.ws, *need("area", "text", "post", "words"), always=a.always))
    elif a.cmd == "again":
        again(a.ws, *need("id", "post", "words"))
        print(f"{a.id} is now fixed")
    elif a.cmd == "rule":
        print(rule(a.ws, *need("area", "text", "post", "words")))
    elif a.cmd == "remove":
        remove(a.ws, *need("id", "why"))
        print(f"{a.id} removed")
    else:
        path = brand_file(a.ws)
        for e in entries(path.read_text(encoding="utf-8") if path.exists() else ""):
            print(f"{e['id']} [{e['status']}] {e.get('area') or e.get('applies to', '')}: {e.get('preference') or e.get('rule', e['title'])}")


if __name__ == "__main__":
    main()
