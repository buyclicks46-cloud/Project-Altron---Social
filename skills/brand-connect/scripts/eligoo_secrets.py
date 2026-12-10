#!/usr/bin/env python3
"""The one place Eligoo scripts find a client's API keys. Stdlib only. Never prints a key unless --value is asked for.

  from eligoo_secrets import find_secret, secret_source
  find_secret("FAL_KEY", workspace)         -> the value, or None
  secret_source("FAL_KEY", workspace)       -> "env" or the file it came from (a label, never the value)

  python eligoo_secrets.py --source NAME <workspace>   prints where NAME is found
  python eligoo_secrets.py --value  NAME <workspace>   prints the value (for $(...) into a shell variable only)
  python eligoo_secrets.py selftest

Search order, first hit wins (a client install never falls back to another client's or to Eligoo's keys):
  1. the process environment
  2. <workspace>/_system/.env        the standard place
  3. <workspace>/.env, <workspace>/.env.local   older layouts, still read
  Eligoo's own file ~/.eligoo/secrets.env is read only when the workspace holds _system/eligoo-owned
  (or ELIGOO_INTERNAL=1), so a delivered client install can never spend Eligoo's accounts.
"""
import os
import sys
from pathlib import Path

FILES = ("_system/.env", ".env", ".env.local")
MARKER = "_system/eligoo-owned"
MACHINE = Path.home() / ".eligoo" / "secrets.env"


def _read(f, name):
    try:
        lines = Path(f).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        return None
    for line in lines:
        s = line.strip()
        if s.startswith("export "):
            s = s[7:]
        if s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        if k.strip() == name:
            v = v.strip().strip('"').strip("'")
            if v:
                return v
    return None


def _lookup(name, workspace=None, walk_up=0):
    if os.environ.get(name):
        return os.environ[name], "env"
    dirs = []
    if workspace:
        d = Path(workspace).resolve()
        d = d.parent if d.is_file() else d
        dirs = [d, *list(d.parents)[:walk_up]]
    for d in dirs:
        for rel in FILES:
            v = _read(d / rel, name)
            if v:
                return v, str(d / rel)
    if os.environ.get("ELIGOO_INTERNAL") == "1" or any((d / MARKER).exists() for d in dirs):
        v = _read(MACHINE, name)
        if v:
            return v, str(MACHINE)
    return None, None


def find_secret(name, workspace=None, walk_up=0):
    return _lookup(name, workspace, walk_up)[0]


def secret_source(name, workspace=None, walk_up=0):
    return _lookup(name, workspace, walk_up)[1]


def _selftest():
    import tempfile
    saved = {k: os.environ.pop(k) for k in ("T_KEY", "ELIGOO_INTERNAL") if k in os.environ}
    global MACHINE
    real_machine = MACHINE
    try:
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            ws, other = t / "ws", t / "other"
            (ws / "_system").mkdir(parents=True)
            other.mkdir()
            MACHINE = t / "machine.env"
            MACHINE.write_text("T_KEY=machine\n")
            assert find_secret("T_KEY", ws) is None, "client must not read the machine file"
            (ws / ".env").write_text("# c\nT_KEY=legacy\nEMPTY=\n")
            assert find_secret("T_KEY", ws) == "legacy" and secret_source("T_KEY", ws).endswith(".env")
            assert find_secret("EMPTY", ws) is None, "empty value is missing"
            (ws / "_system" / ".env").write_text('export T_KEY="standard"\n')
            assert find_secret("T_KEY", ws) == "standard", "_system/.env wins over legacy"
            os.environ["T_KEY"] = "fromenv"
            assert find_secret("T_KEY", ws) == "fromenv" and secret_source("T_KEY", ws) == "env"
            del os.environ["T_KEY"]
            assert find_secret("T_KEY", ws / "01-brand" / "x.md", walk_up=2) == "standard", "walk up from a file"
            assert find_secret("T_KEY", other) is None, "another folder is not this client"
            (other / "_system").mkdir()
            (other / MARKER).write_text("")
            assert find_secret("T_KEY", other) == "machine", "eligoo-owned workspace may use the machine file"
        print("selftest ok")
    finally:
        MACHINE = real_machine
        os.environ.update(saved)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["selftest"]:
        _selftest()
    elif len(a) == 3 and a[0] in ("--source", "--value"):
        v, src = _lookup(a[1], a[2], walk_up=3)
        if not v:
            sys.exit(f"{a[1]} not found for {a[2]}")
        print(v if a[0] == "--value" else src)
    else:
        sys.exit(__doc__)
