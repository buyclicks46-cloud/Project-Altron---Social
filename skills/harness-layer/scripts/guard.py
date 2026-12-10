"""H5 delete guard: a Claude Code PreToolUse hook. Asks the owner before a tool call deletes or overwrites a client's
brand files, approvals or _system settings.

Usage:
  guard.py            read the hook JSON on stdin; print an "ask" decision when the call touches protected files
  guard.py selftest   offline checks

Protected (only inside a client folder: one that holds _system plus another of the six workspace folders):
  - delete commands (rm, del, rmdir, Remove-Item, rmtree, unlink, git clean ...) on 01-brand, 04-delivery, _system,
    or on the client folder itself / any folder above it
  - Write/Edit on an approval file (name has "approval") or on a settings file directly in _system/ (not health.json)
Pause switch: a shell command that calls Upload-Post's publish endpoints (/api/upload, /api/upload_*) for a client whose
_system/harness.json says paused (or cannot be read) is DENIED, not asked. Status and analytics calls still pass.
Machinery folders are free to clean: _system/cache, _system/render, _system/scrape (delete only).
Posting is spotted on every route: Upload-Post, Meta's own publish calls (also inside a script that is run), Composio (command
line and connector) and HeyGen's social publishing.
Pass slips (pass_slip.py, docs/quality-agents-plan.md): nobody writes in _system/checks/ by hand (denied). Two of the three
locked doors are asked from here, for brands that switched a checker on in _system/harness.json "checks_on": starting a step
(the Skill tool, and a /skill typed by a person) and posting. The third, paid pictures, is in gateway.py.
Fails open: any error lets the call through, so a broken guard never blocks the session. A door that is switched on fails shut.
Limits (shortcut: text scan, upgrade if a bypass shows up): a delete hidden in a script file, an overwrite by shell
redirect (>) outside _system/checks and harness.json, a posting call hidden in a module a script imports, or posting by hand in
a browser, is not seen. "ask" needs a person; an unattended run treats it as a refusal.
"""
import json
import os
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # pass_slip.py sits here; it is imported only when it is needed
LAYOUT = {"00-client-files", "01-brand", "02-content-plan", "03-creatives", "04-delivery", "_system"}
DELETE = re.compile(r"(?<![\w-])(rm|del|erase|rmdir|rd|ri|unlink|Remove-Item|rmtree|shred)(?![\w-])|os\.(remove|unlink)|git\s+clean", re.I)
FREE_TO_DELETE = {"cache", "render", "scrape"}
WRITE_TOOLS = {"Write", "Edit", "NotebookEdit"}
SHELL_TOOLS = {"Bash", "PowerShell"}


def client_root(p):
    """The client folder that p sits in or is, else None."""
    for d in [p, *p.parents]:
        try:
            if (d / "_system").is_dir() and len(LAYOUT & {x.name for x in d.iterdir() if x.is_dir()}) >= 2:
                return d
        except OSError:
            continue
    return None


def above_client(p):
    """True when p is a folder that holds a client folder (deleting it deletes the client)."""
    try:
        return p.is_dir() and any(client_root(c) == c for c in p.iterdir() if c.is_dir())
    except OSError:
        return False


def protected_for_delete(p):
    root = client_root(p)
    if root is None:
        return above_client(p)
    if p == root:
        return True
    rel = p.relative_to(root).parts
    if rel[0] in ("01-brand", "04-delivery"):
        return True
    return rel[0] == "_system" and not (len(rel) > 1 and rel[1] in FREE_TO_DELETE)


def protected_for_write(p):
    root = client_root(p)
    if root is None:
        return False
    rel = p.relative_to(root).parts
    if "approval" in p.name.lower():
        return True
    return len(rel) == 2 and rel[0] == "_system" and p.name != "health.json"


def tokens(cmd):
    try:
        t = shlex.split(cmd, posix=False)
    except ValueError:
        t = cmd.split()
    return [x.strip("'\";,()") for x in t]


PUBLISH_CALL = re.compile(r"upload-post\.com/api/upload(_\w+)?(?![\w/])", re.I)  # not .../uploadposts/status
META_POST = re.compile(r"media_publish|publish_video_to_social", re.I)
GRAPH_EDGE = re.compile(r"(graph\.(facebook|instagram)\.com|PROXY_EXECUTE)[\s\S]{0,300}?/(photos|videos|feed|video_reels|video_stories|photo_stories)\b", re.I)
SENDS = re.compile(r"\bPOST\b|\s-(d|F)\s|--data|--form|data=|\.post\(")
COMPOSIO_POST = re.compile(r"INSTAGRAM_(POST_IG_USER_MEDIA|CREATE_(MEDIA|CAROUSEL|POST)|PUBLISH)\w*|FACEBOOK_CREATE_\w*POST\b")
RUNS = re.compile(r"execute|\brun", re.I)
INTERPRETER = re.compile(r"(?<![\w-])(python[0-9.]*|py|node|bun|deno|uv|bash|sh|pwsh|powershell)(?![\w-])", re.I)
READS = re.compile(r"^\s*(cat|head|tail|less|grep|rg|ls|dir|wc|diff|stat|file|find|sed|type|gc|Get-Content|Select-String|Get-ChildItem|sls|gci)\b", re.I)
WRITES = re.compile(r"(?<![0-9&])>(?!&|\s*/dev/null)|\s-(i|exec|delete)\b")
CHANGES = re.compile(r">|\b(tee|cp|mv|copy|move|ln|touch)\b|sed\s+-i|(Set|Add)-Content|Out-File|(Copy|Move|New)-Item|write|dump", re.I)


def is_post(text):
    """True when this text puts something on a social account."""
    return bool(PUBLISH_CALL.search(text) or META_POST.search(text) or (GRAPH_EDGE.search(text) and SENDS.search(text))
                or (COMPOSIO_POST.search(text) and RUNS.search(text)))


def acting(cmd):
    """The command without the parts that only read (cat, grep, ls ...)."""
    return "\n".join(s for s in re.split(r"[;|\n]|&&", cmd) if not READS.match(s) or WRITES.search(s))


def scripts_run(cmd, cwd):
    """Text of the script files a command runs, so a publish call inside one is seen. This skill's own scripts are left out."""
    import pass_slip
    if not INTERPRETER.search(cmd):
        return ""
    files = [p for p in pass_slip.paths_in(cmd, cwd, ends=(".py", ".js", ".mjs", ".sh", ".ps1")) if p.is_file()
             and p.parent.parent.name != "harness-layer" and p.stat().st_size < 1_000_000]
    return "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in files)


def in_checks(p):
    root = client_root(p)
    return root is not None and p.relative_to(root).parts[:2] == ("_system", "checks")


SLIP_RULE = "Pass slips are written by the checker's own hook, never by hand. To keep a change you made yourself, use pass_slip.py accept."


def slip_guard(tool, inp, cwd):
    """Keeps _system/checks/ and the switch out of the maker's hands."""
    if tool in WRITE_TOOLS:
        f = inp.get("file_path") or inp.get("notebook_path")
        return ("deny", SLIP_RULE) if f and in_checks((cwd / f).resolve()) else None
    cmd = acting(inp.get("command") or "") if tool in SHELL_TOOLS else ""
    if re.search(r"pass_slip(\.py)?[\"']?\s+hook\b|pass_slip[\s\S]*\b(save|write_slips|hook)\(", cmd):
        return "deny", SLIP_RULE
    if re.search(r"pass_slip(\.py)?[\"']?\s+accept\b|pass_slip[\s\S]*\baccept\(", cmd):
        return "ask", "This records YOUR yes: these files pass without a checker, as they are now. Allow only if you said \"my change, accept it\"."
    if not re.search(r"checks|harness\.json", cmd, re.I):
        return None
    import pass_slip
    if any(map(in_checks, pass_slip.bases(cmd, cwd) + pass_slip.paths_in(cmd, cwd, False, has="checks"))) or re.search(r"\$\w+[}\"']*[\\/]_system[\\/]+checks", cmd):
        return "deny", SLIP_RULE
    lines = "\n".join(s for s in cmd.splitlines() if CHANGES.search(s) or re.match(r"\s*(cd|pushd|Set-Location)\b", s))
    if any(map(protected_for_write, pass_slip.paths_in(lines, cwd, False, ends=("harness.json",)))):
        return "ask", "This changes a client's switches (_system/harness.json: pause, and which checks are on). Allow only if you said so."
    return None


def door(fn, *args):
    """('deny', why) when a pass-slip door is shut, else None."""
    import pass_slip
    try:
        fn(*args)
    except pass_slip.Refuse as e:
        return "deny", str(e)
    except (Exception, SystemExit) as e:  # only reached when a check is on: a lock that cannot read its map stays shut
        return "deny", f"LOCKED: the lock could not do its work ({e}). Run /sync-skills, or empty \"checks_on\" in _system/harness.json."


def start_guard(h, skill):
    """Door 1: a step starts only when the files it reads were passed."""
    import pass_slip
    return next(filter(None, (door(pass_slip.door_start, ws, skill) for ws in pass_slip.find_clients(h))), None)


def paused_reason(root):
    """Why this client is paused, '' when not; an unreadable switch counts as paused."""
    p = root / "_system" / "harness.json"
    if not p.is_file():
        return ""
    try:
        h = json.loads(p.read_text(encoding="utf-8-sig"))
    except (ValueError, OSError):
        return "_system/harness.json cannot be read"
    return (h.get("reason") or "no reason written") if isinstance(h, dict) and h.get("paused") is True else ""


def post_guard(h, tool, inp, cwd):
    """Pause switch and door 3, for every way of posting."""
    import pass_slip
    if tool in SHELL_TOOLS:
        cmd = acting(inp.get("command") or "")
        text = cmd + "\n" + scripts_run(cmd, cwd)
    else:
        text = tool + "\n" + "\n".join(pass_slip.strings(inp))
    if not is_post(text):
        return None
    for r in pass_slip.find_clients(h):
        why = paused_reason(r)
        if why:
            return "deny", f"PAUSED: {r.name} is paused ({why}), so nothing is published. Set \"paused\": false in {r / '_system' / 'harness.json'} to resume."
        res = door(pass_slip.door_post, h, r, is_post)
        if res:
            return res
    return None


def judge(h):
    """Return (decision, reason): 'deny' or 'ask' with a plain-words reason, else None."""
    tool, inp = h.get("tool_name"), h.get("tool_input") or {}
    cwd = Path(h.get("cwd") or os.getcwd())
    if h.get("hook_event_name") == "UserPromptExpansion":
        return start_guard(h, h.get("command_name") or "")
    if tool == "Skill":
        return start_guard(h, inp.get("skill") or "")
    if tool in SHELL_TOOLS or (tool or "").startswith("mcp__"):
        res = post_guard(h, tool, inp, cwd.resolve())
        if res:
            return res
    res = slip_guard(tool, inp, cwd.resolve())
    if res:
        return res
    if tool in WRITE_TOOLS:
        f = inp.get("file_path") or inp.get("notebook_path")
        if f:
            p = (cwd / f).resolve()
            if protected_for_write(p):
                return "ask", f"This changes a protected file: {p}. Approvals and _system settings should change only when you say so."
    elif tool in SHELL_TOOLS:
        cmd = inp.get("command") or ""
        if DELETE.search(cmd):
            for t in tokens(cmd):
                if not t or t.startswith("-") or not re.search(r"[\\/.]|^[\w-]+$", t):
                    continue
                try:
                    p = (cwd / t).resolve()
                except (OSError, ValueError):
                    continue
                if protected_for_delete(p):
                    return "ask", f"This command deletes inside a client's brand files, approvals or _system settings: {p}. Allow only if you meant it."
    return None


def main():
    try:
        h = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
        res = judge(h)
    except Exception:
        return
    if res and h.get("hook_event_name") == "UserPromptExpansion":
        print(json.dumps({"decision": "block", "reason": res[1]}))
    elif res:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": res[0], "permissionDecisionReason": res[1]}}))


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        ws = Path(d).resolve() / "client"
        for s in ("_system/cache", "_system/logs", "01-brand", "04-delivery"):
            (ws / s).mkdir(parents=True)

        def run(tool, **inp):
            return judge({"tool_name": tool, "tool_input": inp, "cwd": str(ws)})
        cases = [
            ("rm brand file", run("Bash", command="rm 01-brand/x-brand-dna.md"), True),
            ("rm -rf client folder", run("Bash", command=f'rm -rf "{ws}"'), True),
            ("rm folder above client", run("Bash", command=f'rm -rf "{ws.parent}"'), True),
            ("Remove-Item approval", run("PowerShell", command="Remove-Item .\\04-delivery\\fastlane\\fl-01-approval.md"), True),
            ("rm cache is free", run("Bash", command="rm -rf _system/cache"), False),
            ("rm black box is not free", run("Bash", command="rm _system/logs/x-runs.jsonl"), True),
            ("ls is harmless", run("Bash", command="ls 01-brand"), False),
            ("rm outside a client", run("Bash", command=f'rm "{Path(d) / "other.txt"}"'), False),
            ("write approval", run("Write", file_path="04-delivery/fl-01-approval.md"), True),
            ("write providers.json", run("Edit", file_path="_system/providers.json"), True),
            ("write health.json ok", run("Write", file_path="_system/health.json"), False),
            ("write brand file ok", run("Write", file_path="01-brand/x-brand-dna.md"), False),
            ("write log subfolder ok", run("Write", file_path="_system/logs/a.txt"), False),
        ]
        pub = 'curl -X POST https://api.upload-post.com/api/upload_photos -F "user=x"'
        hj = ws / "_system" / "harness.json"
        res = {}
        for label, body in (("none", None), ("off", '{"paused": false}'), ("on", '{"paused": true, "reason": "t"}'), ("bad", "{x")):
            hj.unlink(missing_ok=True) if body is None else hj.write_text(body)
            res[label] = (run("Bash", command=pub), run("Bash", command="curl https://api.upload-post.com/api/uploadposts/status?request_id=1"))
        cases += [
            ("publish, no switch: allowed", res["none"][0], False),
            ("publish, paused false: allowed", res["off"][0], False),
            ("publish, paused: denied", res["on"][0] and res["on"][0][0] == "deny", True),
            ("publish, unreadable switch: denied", res["bad"][0] and res["bad"][0][0] == "deny", True),
            ("status check while paused: allowed", res["on"][1], False),
        ]
        (ws / "_system" / "checks").mkdir()
        (ws / "post.py").write_text('call(f"{GRAPH}/media_publish")')
        (ws / "04-delivery" / "r.mp4").write_text("v")
        ig = {"tools": [{"tool_slug": "INSTAGRAM_POST_IG_USER_MEDIA", "arguments": {"video_file": str(ws / "04-delivery" / "r.mp4")}}]}
        composio = "mcp__x__COMPOSIO_MULTI_EXECUTE_TOOL"

        def deny(r):
            return bool(r) and r[0] == "deny"
        hj.write_text('{"paused": true}')
        for label, got in (("Meta script", run("Bash", command="python post.py fl-1 --go")), ("Composio connector", run(composio, **ig)),
                           ("Composio command", run("Bash", command="composio execute INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH -d '{}'")),
                           ("HeyGen social", run("mcp__y__publish_video_to_social", video_id="1")),
                           ("Meta curl", run("Bash", command="curl -X POST https://graph.facebook.com/v21.0/1/photos -F url=x"))):
            cases.append((f"paused, {label}: denied", deny(got), True))
        hj.write_text('{"checks_on": ["visual-checker"]}')
        cases += [
            ("posting lock on, no slip: denied", deny(run(composio, **ig)), True),
            ("posting lock on, reading the script: allowed", run("Bash", command="grep -n media_publish post.py"), False),
            ("posting lock on, reading insights: allowed", run("Bash", command="curl https://graph.facebook.com/v21.0/1/insights"), False),
            ("write a slip: denied", deny(run("Write", file_path="_system/checks/a-final.json")), True),
            ("write a slip by shell: denied", deny(run("Bash", command="echo x > _system/checks/a.json")), True),
            ("write a slip from inside the folder: denied", deny(run("Bash", command=f'cd "{ws}/_system/checks" && cp ../a.json b.json')), True),
            ("read a slip: allowed", run("Bash", command="cat _system/checks/a.json"), False),
            ("play the checker's hook: denied", deny(run("Bash", command='echo {} | python -I "x/pass_slip.py" hook')), True),
            ("owner accept: asks", (run("Bash", command='python -I x/pass_slip.py accept . --reason r a') or [0])[0] == "ask", True),
            ("switch changed by shell: asks", (run("Bash", command="echo {} > _system/harness.json") or [0])[0] == "ask", True),
            ("switch read: allowed", run("Bash", command="cat _system/harness.json"), False),
        ]
        hj.unlink(missing_ok=True)
        cases.append(("nothing switched on, posting: allowed", run(composio, **ig), False))
        bad = [n for n, got, want in cases if bool(got) != want]
        for n, got, want in cases:
            print(("ok   " if bool(got) == want else "FAIL ") + n)
        sys.exit(f"selftest FAILED: {bad}" if bad else 0)


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["selftest"] else main()
