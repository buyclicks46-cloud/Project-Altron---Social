"""The pass slip and the three locked doors (docs/quality-agents-plan.md, section 6).

A checker agent ends its answer with a PASS SLIP block. The SubagentStop hook (not the maker) saves the verdict and the sha1
of the exact files in <client>/_system/checks/. When a file changes later, its slip is void. guard.py and gateway.py ask
this file whether a door may open.

  pass_slip.py check  <client> <file> [file ...] --checker NAME [--look LOOK]      exit 0 = valid slip, 2 = not
  pass_slip.py accept <client> --reason "..." <file> [file ...]                    the OWNER's "my change, accept it" (guard asks)
  pass_slip.py hook                                                                SubagentStop hook: JSON on stdin
  pass_slip.py selftest

THE SWITCH, one setting per brand: _system/harness.json  {"checks_on": ["foundation-checker"]}
A door asks for a slip only when the checker that writes that slip is named there. No list, or an empty one = every door is
open. A name the pipeline map does not know, or a file that cannot be read = the doors stay shut and say why.
Which checker belongs to which step, and to the paid and posting doors, is in conductor/references/pipeline-map.json
(run[].checker and door_checks), so the order of work stays in one place. door_checks.whole: every step outside that checker's
own steps needs its last look at all the files together, not only the look after each step.
"""
import functools
import hashlib
import itertools
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import guard  # noqa: E402

BLOCK = """PASS SLIP
client: <full path of the client folder>
check: <step name or post id>
look: step | whole | plan | stills | final | words
files:
- <each file you checked, path inside the client folder>
verdict: PASS | FAIL"""
LOOKS = {"step", "whole", "plan", "stills", "final", "words"}
IMAGE_KINDS = {"t2i", "i2i", "i2v", "t2v", "r2v", "v2v"}
MEDIA = {".mp4", ".mov", ".png", ".jpg", ".jpeg", ".webp"}
VIDEO = {".mp4", ".mov"}
TAIL = 2_000_000  # bytes of transcript read from the end


class Refuse(Exception):
    """A door stays shut. The message is plain words for the owner."""


# ---------- finding files and the client ----------
def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield str(k)
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)


def words(text):
    """Everything in a command, a JSON value or a sentence that may be a path (quoted, unquoted, with or without spaces)."""
    text = text.replace('\\"', '"').replace("\\\\", "\\").replace("file:///", "")
    out = [text.strip()] if len(text) < 400 else []
    out += re.findall(r'"([^"\n]+)"', text) + re.findall(r"'([^'\n]+)'", text)
    for m in re.findall(r"(?:[A-Za-z]:[\\/]|/[A-Za-z]/)[^\"'<>|\n]+", text):  # a path with spaces and no quotes: try it word by word
        part = m[:300].split(" ")
        out += [" ".join(part[:n]).rstrip(".,;:)`*") for n in range(1, min(len(part), 12) + 1)]
    out += [x.split("=", 1)[-1].lstrip("@") for x in guard.tokens(text)] + [x.split("=", 1)[-1].lstrip("@") for x in out]
    return dict.fromkeys(re.sub(r"^/([A-Za-z])/", r"\1:/", w) for w in out if w and len(w) < 400)


def bases(text, cwd):
    """The folders a relative path may start from: the session's, and any folder the command moves into."""
    out = [cwd]
    for m in re.finditer(r"(?:^|[;&|\n(]\s*)(?:cd|pushd|Set-Location|sl)\s+(?:/d\s+)?(\"[^\"]+\"|'[^']+'|[^\s;&|]+)", text, re.I):
        out.append((out[-1] / re.sub(r"^/([A-Za-z])/", r"\1:/", m.group(1).strip("\"'"))).resolve())
    return out


def paths_in(text, cwd, must_exist=True, ends=("",), has=""):
    out, bs = [], bases(text, cwd)
    for w in words(text):
        if w.startswith("-") or "://" in w or has not in w.lower() or not w.lower().endswith(ends) or not re.search(r"[\\/.]", w):
            continue
        for b in bs:
            try:
                if not must_exist or os.path.exists(b / w):
                    out.append((b / w).resolve())
            except (OSError, ValueError):
                pass
    return list(dict.fromkeys(out))


@functools.lru_cache(maxsize=4096)
def _root(p):
    return guard.client_root(p)


def transcript(path, tail=TAIL):
    """The last entries of a session file, newest first."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - tail))
            raw = f.read().decode("utf-8", "replace").splitlines()
    except (OSError, TypeError):
        return
    for line in reversed(raw):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict):
            yield d


def past_inputs(path):
    """What was typed and what the tools were given, newest first (never a tool's output: that is other people's text)."""
    for d in transcript(path):
        c = (d.get("message") or {}).get("content") if isinstance(d.get("message"), dict) else None
        if isinstance(c, str) and d.get("type") == "user":
            yield c
        for x in reversed(c if isinstance(c, list) else []):
            if isinstance(x, dict) and x.get("type") == "tool_use":
                yield x.get("name", "") + "\n" + "\n".join(strings(x.get("input")))
            elif isinstance(x, dict) and x.get("type") == "text" and d.get("type") == "user":
                yield x.get("text", "")


def find_clients(h):
    """Client folders this call is about: named in the call, else the session's folder, else the last one worked on."""
    cwd = Path(h.get("cwd") or os.getcwd()).resolve()
    text = "\n".join(strings([h.get("tool_input"), h.get("command_args")]))
    found = [r for r in map(_root, paths_in(text, cwd)) if r]
    if not found and _root(cwd):
        found = [_root(cwd)]
    if not found:
        for t in itertools.islice(past_inputs(h.get("transcript_path")), 400):
            found = [r for r in map(_root, paths_in(t, cwd)) if r]
            if found:
                break
    return list(dict.fromkeys(found))


# ---------- the map and the switch ----------
@functools.lru_cache(maxsize=1)
def _ps():
    import preflight_check as pf
    return pf._load("conductor", "pipeline_status.py")


@functools.lru_cache(maxsize=1)
def pipeline():
    return _ps().load_map()


def steps(skill=None):
    return [s for st in pipeline()["stages"] for s in st["run"] if skill in (None, s["skill"])]


def known_checkers():
    return {s["checker"] for s in steps() if s.get("checker")} | {d["checker"] for d in pipeline().get("door_checks", {}).values()}


def checks_on(ws):
    """The checkers switched on for this brand. Empty for every brand that has not switched one on."""
    p = Path(ws) / "_system" / "harness.json"
    if not p.is_file():
        return set()
    try:
        on = (json.loads(p.read_text(encoding="utf-8-sig")) or {}).get("checks_on") or []
    except (ValueError, OSError, AttributeError):
        raise Refuse(f'LOCKED: {p} cannot be read, so I cannot tell which checks are on. Fix it (JSON like {{"paused": false}}).')
    if not isinstance(on, list):
        raise Refuse(f'LOCKED: "checks_on" in {p} must be a list, like ["foundation-checker"].')
    bad = set(map(str, on)) - known_checkers() if on else set()
    if bad:
        raise Refuse(f"LOCKED: \"checks_on\" in {p} names {', '.join(sorted(bad))}, which no step uses. "
                     f"Names that work: {', '.join(sorted(known_checkers()))}.")
    return set(on)


# ---------- slips ----------
def sha1(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def inside(ws, f):
    """Path of an existing file, relative to the client folder."""
    p = (Path(ws) / f).resolve()
    if not p.is_file():
        raise Refuse(f"no such file: {p}")
    try:
        return p.relative_to(ws).as_posix()
    except ValueError:
        raise Refuse(f"{p} is outside the client folder {ws}")


def save(ws, name, rec):
    import ledger
    d = ws / "_system" / "checks"
    d.mkdir(parents=True, exist_ok=True)
    rec = {"time": datetime.now().astimezone().isoformat(timespec="seconds"), "at": time.time(), **rec}
    f = d / (re.sub(r"[^\w.-]+", "-", name) + ".json")
    f.write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
    ok = rec["verdict"] != "FAIL"
    ledger.append(ws, {"run": os.environ.get("ELIGOO_RUN", "check"), "step": f"check/{rec['check']}-{rec['look']}", "event": "end",
                       "status": "OK" if ok else "FAILED", "files": [{"path": x["path"], "sha1": x["sha1"][:12]} for x in rec["files"]],
                       "reason": ledger.scrub(rec.get("reason") or ("" if ok else f"{rec['checker']} said FAIL"))[:300]})
    return f


def covered(ws, rel, checker, look=None, repair=None):
    """'' when the file, as it is now, has a valid slip; else why not. The newest slip for this exact content decides.
    repair = the step that is starting: a FAIL of its own check, or of the whole look, does not keep it from repairing."""
    now, best, older = sha1(ws / rel), None, False
    for f in (ws / "_system" / "checks").glob("*.json"):
        try:
            s = json.loads(f.read_text(encoding="utf-8"))
            owner = s["verdict"] == "ACCEPTED"
            if not owner and (s["checker"] != checker or (look and s["look"] != look)):
                continue
            for x in s["files"]:
                if x["path"].lower() == rel.lower():
                    if x["sha1"] != now:
                        older = True
                    elif best is None or s["at"] > best["at"]:
                        best = s
        except (OSError, ValueError, KeyError, TypeError):
            continue  # a damaged slip opens nothing
    if best and (best["verdict"] in ("PASS", "ACCEPTED") or repair and (best["check"] == repair or best["look"] == "whole")):
        return ""
    if best:
        return f"{checker} looked at it and said FAIL"
    return "it changed after it was checked, so its slip is void" if older else "it has no pass slip"


def how(ws, checker, look, files):
    names = " ".join(f'"{f}"' for f in files)
    return (f"\nTo open it: let the {checker} agent look at {'it' if len(files) == 1 else 'them'} (look: {look}). Or, when you changed it yourself, "
            f"say \"my change, accept it\": python -I \"{(HERE / 'pass_slip.py').as_posix()}\" accept \"{ws.as_posix()}\" --reason \"...\" {names}")


# ---------- door 1: starting the next step ----------
def door_start(ws, skill):
    """Raise Refuse when a file this step reads was not passed by its checker (only for checkers that are on)."""
    on = checks_on(ws)
    todo = steps(skill.split(":")[-1])
    if not on or not todo:
        return
    import ledger
    ps, A, slug = _ps(), pipeline()["artifacts"], ledger.client_slug(ws)
    have = {a: ps.files_for(str(ws), slug, v["path"]) for a, v in A.items()}
    prof = ps.pick_profile(have, None)
    waive = set(prof.get("waive_needs", [])) if prof else set()
    bad, whole = {}, pipeline().get("door_checks", {}).get("whole", {})
    def last(c):  # the checker's last look at everything, asked of every step that is not one of its own
        return whole["look"] if c == whole.get("checker") and c != todo[0].get("checker") else None
    for a in dict.fromkeys(x for s in todo for x in s["needs"] + s["uses"]):
        maker = ps.producer_for(a, A[a], A, prof)
        checker = next((s["checker"] for s in steps(maker) if s.get("checker")), None)
        # shortcut: files made per post ({post_id} in the name) are not asked for here; the paid and posting doors cover them
        if a in waive or maker == todo[0]["skill"] or checker not in on or re.search(r"\{(?!slug|brand_slug)", A[a]["path"]):
            continue
        for f in have[a]:
            rel = Path(f).resolve().relative_to(ws).as_posix()
            why = covered(ws, rel, checker, last(checker), None if last(checker) else todo[0]["skill"])
            if why:
                bad.setdefault(checker, {})[rel] = why
    if bad:
        raise Refuse(f"LOCKED: {skill} cannot start for {ws.name}. " + "; ".join(f"{r}: {w}" for b in bad.values() for r, w in b.items()) + "."
                     + "".join(how(ws, c, last(c) or "step", list(b)) for c, b in bad.items()))


# ---------- door 2: a paid picture or video call ----------
def door_paid(ws, kind, plan=None):
    """Raise Refuse when the design plan behind a paid picture or video was not passed."""
    ws = Path(ws).resolve()
    on = checks_on(ws) if kind in IMAGE_KINDS else set()
    d = pipeline().get("door_checks", {}).get("paid") if on else None
    if not d or d["checker"] not in on:
        return
    if not plan:
        raise Refuse(f"LOCKED: no design plan is named for this paid {kind} call, so I cannot tell if it was checked. "
                     "Set ELIGOO_PLAN to the post's design file (path inside the client folder) and run it again.")
    rel = inside(ws, plan)
    why = covered(ws, rel, d["checker"], d["look"])
    if why:
        raise Refuse(f"LOCKED: no money is spent. {rel}: {why}." + how(ws, d["checker"], d["look"], [rel]))


# ---------- door 3: posting ----------
def approved(ws, digest):
    """The owner's yes: an approval file naming this exact file, or the month's delivery file marked approved."""
    yes = re.compile(r"^\W*status\W*✅ APPROVED", re.I | re.M)
    for f in (ws / "04-delivery").rglob("*.md"):
        # shortcut: a month's delivery file names no sha1, so it approves every file in it; give it sha1s when that is too loose
        if "approval" in f.name.lower() or f.name.endswith("-client-delivery.md"):
            t = f.read_text(encoding="utf-8", errors="ignore")
            if yes.search(t) and ("approval" not in f.name.lower() or digest in t):
                return True
    return False


def post_files(text, ws, cwd):
    """The client's picture and video files a call names, directly or by fast-lane post id."""
    out = [p for p in paths_in(text, cwd) + paths_in(text, ws) if p.suffix.lower() in MEDIA and p.is_file() and _root(p) == ws]
    for pid in dict.fromkeys(re.findall(r"\bfl-\d+\b", text) if not out else []):
        try:
            final = (json.loads((ws / f"02-content-plan/fastlane/{pid}.json").read_text(encoding="utf-8")).get("build") or {}).get("final")
        except (OSError, ValueError, AttributeError):
            continue
        out += [(ws / f).resolve() for f in (final if isinstance(final, list) else [final]) if f]
    return list(dict.fromkeys(out))


def door_post(h, ws, is_post):
    """Raise Refuse unless every file being posted has a valid final slip and the owner's yes. is_post(text) spots a posting call."""
    on = checks_on(ws)
    d = pipeline().get("door_checks", {}).get("post") if on else None
    if not d or d["checker"] not in on:
        return
    cwd = Path(h.get("cwd") or os.getcwd()).resolve()
    text = "\n".join(strings(h.get("tool_input")))
    files = post_files(text, ws, cwd)
    if not files and re.search(r"creation_id", text):  # the second half of a post names no file: use the upload just before it
        files = next((f for t in past_inputs(h.get("transcript_path")) if is_post(t) for f in [post_files(t, ws, cwd)] if f), [])
    if not files:
        raise Refuse(f"LOCKED: nothing is posted for {ws.name}. I cannot see which file this call posts. "
                     "Name the finished file from the client folder in the call (not only a web link).")
    video = [f for f in files if f.suffix.lower() in VIDEO]
    bad, need = {}, []
    for f in files:
        rel = inside(ws, f)
        why = covered(ws, rel, d["checker"], d["look"])
        if why:
            bad[rel] = why
        if (not video or f in video) and not approved(ws, sha1(f)):  # a reel's cover needs the slip, the video needs your yes too
            need.append(rel)
    if bad:
        raise Refuse(f"LOCKED: nothing is posted for {ws.name}. " + "; ".join(f"{r}: {w}" for r, w in bad.items()) + "." + how(ws, d["checker"], d["look"], list(bad)))
    if need:
        raise Refuse(f"LOCKED: nothing is posted for {ws.name}. Checked, but your yes for this exact file is not on record: {', '.join(need)}.")


# ---------- writing the slip (SubagentStop hook) ----------
def parse(text):
    """Every PASS SLIP block in a checker's answer."""
    out = []
    for part in re.split(r"(?im)^[\W_]*PASS SLIP[\W_]*$", text or "")[1:]:
        s, files = {}, []
        for line in part.splitlines():
            m = re.match(r"^[\s*`]*(client|check|look|verdict|files)[*`]*\s*:[\s*`]*(.*?)[\s*`]*$", line, re.I)
            f = re.match(r"^\s*[-*]\s+`?(.+?)`?\s*$", line)
            if m:
                s.setdefault(m.group(1).lower(), m.group(2))
                if m.group(1).lower() == "verdict":
                    break
            elif f and "files" in s:
                files.append(f.group(1))
        out.append({**s, "files": files})
    return out


def started(path):
    """When the checker was (last) given its job, as seconds."""
    for d in transcript(path, 1 << 30):  # whole file: a checker that opens many pictures pushes its job line past TAIL
        c = (d.get("message") or {}).get("content") if d.get("type") == "user" and isinstance(d.get("message"), dict) else None
        if c and not d.get("isMeta") and (isinstance(c, str) or any(isinstance(x, dict) and x.get("type") == "text" for x in c)):
            try:
                return datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).timestamp()
            except (KeyError, ValueError):
                return None
    return None


def write_slips(agent, text, start):
    """Save every block; a problem in one block raises Refuse before anything is saved."""
    todo = []
    for b in parse(text):
        ws = Path(re.sub(r"^/([A-Za-z])/", r"\1:/", b.get("client", "")) or ".").resolve()
        if _root(ws) != ws:
            raise Refuse(f"client: '{b.get('client', '')}' is not a client folder")
        look, verdict = b.get("look", "").lower(), b.get("verdict", "").upper()
        if not b.get("check") or look not in LOOKS or verdict not in ("PASS", "FAIL") or not b["files"]:
            raise Refuse("the block needs client, check, look, at least one file, and verdict PASS or FAIL")
        rels = [inside(ws, f) for f in b["files"]]
        if start is None:
            raise Refuse("I cannot see when this check began, so I cannot tell if the files changed during it")
        late = [r for r in rels if (ws / r).stat().st_mtime > start]
        if late:
            raise Refuse(f"changed while you were checking: {', '.join(late)}. Read it again as it is now, in a new check")
        todo.append((ws, f"{b['check']}-{look}-{agent}", {"check": b["check"], "look": look, "checker": agent, "verdict": verdict,
                                                 "files": [{"path": r, "sha1": sha1(ws / r)} for r in rels]}))
    if not todo:
        raise Refuse("no PASS SLIP block")
    return [save(*t) for t in todo]


def hook(h):
    """Returns the hook's answer (a dict) or None. Silent for every agent that is not a checker."""
    agent = h.get("agent_type") or ""
    if agent not in known_checkers() | {"content-verifier"}:
        return None
    try:
        write_slips(agent, h.get("last_assistant_message"), started(h.get("agent_transcript_path")))
    except Refuse as e:
        clients = find_clients({"cwd": h.get("cwd"), "tool_input": h.get("last_assistant_message"), "transcript_path": h.get("agent_transcript_path")})
        try:
            on = any(agent in checks_on(c) for c in clients)
        except Refuse:
            on = True
        if on and not h.get("stop_hook_active"):
            return {"decision": "block", "reason": f"Your check was not saved: {e}. End your answer with this block, filled in truthfully:\n{BLOCK}"}
    return None


def accept(ws, reason, files):
    rels = [inside(ws, f) for f in files]
    return save(ws, f"owner-{datetime.now():%Y%m%d-%H%M%S-%f}", {"check": "owner", "look": "any", "checker": "owner", "verdict": "ACCEPTED", "reason": reason,
                                                                "files": [{"path": r, "sha1": sha1(ws / r)} for r in rels]})


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check"); c.add_argument("ws"); c.add_argument("files", nargs="+"); c.add_argument("--checker", required=True); c.add_argument("--look")
    a = sub.add_parser("accept"); a.add_argument("ws"); a.add_argument("files", nargs="+"); a.add_argument("--reason", required=True)
    sub.add_parser("hook"); sub.add_parser("selftest")
    a = ap.parse_args()
    if a.cmd == "selftest":
        return selftest()
    if a.cmd == "hook":
        try:
            res = hook(json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}"))
        except (Exception, SystemExit):
            return  # no slip is saved, so a switched-on door stays shut; the session itself is never broken
        if res:
            print(json.dumps(res))
        return
    ws = Path(a.ws).resolve()
    if _root(ws) != ws:
        sys.exit(f"not a client folder: {ws}")
    try:
        if a.cmd == "accept":
            print(f"accepted by the owner: {accept(ws, a.reason, a.files)}")
            return
        bad = {f: w for f in a.files for w in [covered(ws, inside(ws, f), a.checker, a.look)] if w}
    except Refuse as e:
        sys.exit(str(e))
    for f in a.files:
        print(f"{'NO SLIP' if f in bad else 'VALID'}  {f}{': ' + bad[f] if f in bad else ''}")
    sys.exit(2 if bad else 0)


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        ws = Path(t).resolve() / "My Client"
        for s in ("_system", "01-brand", "03-creatives", "04-delivery"):
            (ws / s).mkdir(parents=True)
        (ws / "01-brand/x-onboarding-intake.json").write_text("{}")
        audit, plan, reel = ws / "01-brand/x-channel-audit.md", ws / "03-creatives/plan.md", ws / "03-creatives/r_final.mp4"
        for f in (audit, plan, reel):
            f.write_text("v1 " + f.name)
        tr = Path(t) / "agent.jsonl"
        tr.write_text(json.dumps({"type": "user", "timestamp": datetime.fromtimestamp(time.time() + 1).astimezone().isoformat(), "message": {"content": "check"}}))
        long = Path(t) / "long.jsonl"
        long.write_text(tr.read_text() + chr(10) + json.dumps({"type": "assistant", "x": "p" * (TAIL + 10)}))
        assert started(long) == started(tr) is not None  # a long check still knows when it began

        def slip(agent, look, f, verdict="PASS", check="s1"):
            return hook({"agent_type": agent, "agent_transcript_path": str(tr), "cwd": t, "last_assistant_message":
                         f"Report.\n\n**PASS SLIP**\nclient: {ws}\ncheck: {check}\nlook: {look}\nfiles:\n- {f.relative_to(ws).as_posix()}\n"
                         f"- 01-brand/x-onboarding-intake.json\nverdict: {verdict}\n"})

        def shut(fn, *a):
            try:
                fn(*a)
            except Refuse as e:
                return str(e)
            return ""
        def on(*names):
            (ws / "_system/harness.json").write_text(json.dumps({"paused": False, "checks_on": list(names)}))
        post = {"cwd": str(ws), "tool_input": {"command": 'publish "03-creatives/r_final.mp4"'}}
        doors = [(door_start, ws, "brand-dna"), (door_paid, ws, "t2i", "03-creatives/plan.md"), (door_post, post, ws, bool)]

        # nothing switched on: every door is open, with no harness.json and with an empty list
        assert not any(shut(*d) for d in doors)
        on()
        assert not any(shut(*d) for d in doors)
        # one switched on: only its own door shuts
        on("foundation-checker")
        assert "no pass slip" in shut(*doors[0]) and not shut(*doors[1]) and not shut(*doors[2])
        on("foundation-checker", "visual-checker")
        assert all(shut(*d) for d in doors)
        # a valid slip opens; posting also needs the owner's yes for this exact file
        assert slip("foundation-checker", "step", audit) is None and slip("visual-checker", "plan", plan) is None
        assert not shut(*doors[0]) and not shut(*doors[1])
        slip("visual-checker", "stills", reel)
        assert "no pass slip" in shut(*doors[2])                      # wrong look
        slip("visual-checker", "final", reel)
        assert "your yes" in shut(*doors[2])
        (ws / "04-delivery/fl-1-approval.md").write_text(f"status: ✅ APPROVED\nasset: x sha1 {sha1(reel)}", encoding="utf-8")
        assert not shut(*doors[2])
        # a changed file voids the slip; the owner can accept it; a later FAIL shuts it again
        for f in (audit, plan, reel):
            f.write_text("v2 " + f.name)
        assert all("void" in shut(*d) for d in doors)
        accept(ws, "my change", ["01-brand/x-channel-audit.md", "03-creatives/plan.md"])
        assert not shut(*doors[0]) and not shut(*doors[1])
        time.sleep(0.02)
        slip("foundation-checker", "step", audit, "FAIL")
        assert "said FAIL" in shut(*doors[0])
        # another checker's slip, a damaged slip, a file changed during the check: none of them opens a door
        slip("visual-checker", "step", audit)
        (ws / "_system/checks/bad.json").write_text("{x")
        assert "said FAIL" in shut(*doors[0])
        audit.write_text("v3")
        os.utime(audit, (time.time() + 60,) * 2)
        assert "changed while" in slip("foundation-checker", "step", audit)["reason"] and "void" in shut(*doors[0])
        # the whole look: a step after the Foundation needs it, a Foundation step does not
        dash, msg = (door_start, ws, "brand-dashboard"), (door_start, ws, "brand-strategy")
        os.utime(audit, (time.time() - 60,) * 2)
        on("foundation-checker")
        slip("foundation-checker", "step", audit)
        assert not shut(*doors[0]) and "look: whole" in shut(*dash)
        slip("foundation-checker", "whole", audit)
        assert not shut(*doors[0]) and not shut(*dash)
        # a FAIL keeps others out, never the step that has to repair it
        time.sleep(0.02)
        slip("foundation-checker", "step", audit, "FAIL", "brand-strategy")
        assert "said FAIL" in shut(*doors[0]) and not shut(*msg)
        time.sleep(0.02)
        slip("foundation-checker", "whole", audit, "FAIL", "foundation")
        assert not shut(*doors[0]) and "said FAIL" in shut(*dash)
        # no block: the checker is asked once; another agent, or a checker that is off, is left alone
        none = {"agent_type": "foundation-checker", "agent_transcript_path": str(tr), "cwd": str(ws), "last_assistant_message": "fine"}
        assert hook(none)["decision"] == "block" and hook({**none, "stop_hook_active": True}) is None and hook({**none, "agent_type": "Explore"}) is None
        on()
        assert hook(none) is None
        # a typing mistake or a broken file never means "off"
        on("fundation-checker")
        assert all("names fundation-checker" in shut(*d) for d in doors)
        (ws / "_system/harness.json").write_text("{x")
        assert all("cannot be read" in shut(*d) for d in doors)
        # the client is found from the files in the call, or from earlier calls, when the chat sits in another folder
        far = {"cwd": t, "tool_input": {"args": f'for "{ws.as_posix()}/01-brand"'}}
        assert find_clients(far) == [ws]
        talk = Path(t) / "talk.jsonl"
        talk.write_text(json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "input": {"file_path": str(audit)}}]}}) + "\n")
        assert find_clients({"cwd": t, "tool_input": {"skill": "brand-dna"}, "transcript_path": str(talk)}) == [ws] and find_clients({"cwd": t}) == []
    print("pass_slip selftest OK")


if __name__ == "__main__":
    main()
