#!/usr/bin/env python3
"""Check the programs a client's PC needs, and install the missing ones only after a yes. Stdlib only.

  python tools_check.py [<workspace>] [--tier core|video|all]            check; prints the install command for each missing program
  python tools_check.py [<workspace>] [--tier ...] --install             show the install PLAN (what, how big); runs nothing
  python tools_check.py [<workspace>] [--tier ...] --install --yes       run the plan, then check again
  python tools_check.py selftest

Tiers (the client installs only what they buy):
  core   every client: Python 3.10+, ffmpeg + ffprobe, curl, Pillow
  video  reel editing and the premium edit: uv, Node.js (+ npm), and the brand-edit packages (faster-whisper and others, in a uv environment)
  all    core + video + optional (yt-dlp for downloading reference reels, OCR for reading text on images)
Without --tier: "video" if the workspace's routine.json plans reels or stories, else "core".
Exit 0 = every tool of the chosen tier is present, 2 = something is missing.
Installs: Windows with winget only (package ids checked 2026-11-15); Python packages with pip. Anything else prints the download page.
--yes must come from the client after they have seen the plan. Other skills' environments (SEO, NotebookLM, scraping) are set up by those skills on first use.
After winget installs, a new terminal may be needed; this script re-reads the PATH from Windows before it checks again.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

# name -> (tier, check kind/arg, install spec, shown command, download page)
# install spec: ("winget", id) | ("pip", package) | None (comes with another entry)
TOOLS = [
    ("python >= 3.10", "core", ("py", None), ("winget", "Python.Python.3.12"), "winget install Python.Python.3.12", "https://www.python.org/downloads/"),
    ("ffmpeg", "core", ("exe", "ffmpeg"), ("winget", "Gyan.FFmpeg"), "winget install Gyan.FFmpeg   (open a new terminal afterwards)", "https://www.gyan.dev/ffmpeg/builds/"),
    ("ffprobe", "core", ("exe", "ffprobe"), None, "comes with ffmpeg (same command)", "https://www.gyan.dev/ffmpeg/builds/"),
    ("curl", "core", ("exe", "curl"), ("winget", "cURL.cURL"), "built into Windows 10/11; if missing: winget install cURL.cURL", "https://curl.se/windows/"),
    ("Pillow (python image library)", "core", ("mod", "PIL"), ("pip", "pillow"), "python -m pip install pillow", "https://pypi.org/project/pillow/"),
    ("uv", "video", ("exe", "uv"), ("winget", "astral-sh.uv"), "winget install astral-sh.uv   (open a new terminal afterwards)", "https://docs.astral.sh/uv/"),
    ("node", "video", ("exe", "node"), ("winget", "OpenJS.NodeJS.LTS"), "winget install OpenJS.NodeJS.LTS", "https://nodejs.org/"),
    ("npm", "video", ("exe", "npm"), None, "comes with Node.js (same command)", "https://nodejs.org/"),
    ("brand-edit packages (uv environment)", "video", ("venv", None), ("uvsync", None), "uv sync in brand-edit/engine (about several hundred MB)", "https://docs.astral.sh/uv/"),
    ("yt-dlp (reference-reel download)", "optional", ("exe", "yt-dlp"), ("winget", "yt-dlp.yt-dlp"), "winget install yt-dlp.yt-dlp", "https://github.com/yt-dlp/yt-dlp"),
    ("OCR (reads text on images)", "optional", ("mod", "rapidocr_onnxruntime"), ("pip", "rapidocr-onnxruntime"), "python -m pip install rapidocr-onnxruntime", "https://pypi.org/project/rapidocr-onnxruntime/"),
]
ORDER = {"core": ("core",), "video": ("core", "video"), "all": ("core", "video", "optional")}
VENV_ROOT = Path.home() / ".claude-video-skills-data" / "leadgenman-produce-venv"  # the path brand-edit's doctor and docs already use


def engine_dir():
    here = Path(__file__).resolve()
    for p in (here.parents[2] / "brand-edit" / "engine", here.parents[3] / "1 Booster Phase 1 - Organic Social" / "brand-edit" / "engine"):
        if (p / "pyproject.toml").exists():
            return p
    return None


def venv_python():
    py = VENV_ROOT / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return py if py.exists() else None


def present(kind, arg):
    if kind == "py":
        return sys.version_info >= (3, 10), f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    if kind == "exe":
        p = shutil.which(arg)
        return bool(p), p or ""
    if kind == "venv":
        py = venv_python()
        if not py:
            return False, ""
        r = subprocess.run([str(py), "-c", "import numpy, rapidfuzz, faster_whisper"], capture_output=True)
        return r.returncode == 0, str(VENV_ROOT)
    return importlib.util.find_spec(arg) is not None, ""


def default_tier(ws):
    for rel in ("_system/routine.json", "routine.json"):
        try:
            c = json.loads((Path(ws) / rel).read_text(encoding="utf-8-sig")).get("counts", {})
            return "video" if (c.get("reels") or 0) + (c.get("stories") or 0) > 0 else "core"
        except (OSError, ValueError, AttributeError):
            continue
    return "core"


def refresh_path():
    """Windows: re-read the machine and user PATH so programs winget just installed are found without a new terminal."""
    if os.name != "nt":
        return
    try:
        import winreg
        parts = []
        for root, sub in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"), (winreg.HKEY_CURRENT_USER, "Environment")):
            with winreg.OpenKey(root, sub) as k:
                parts.append(os.path.expandvars(winreg.QueryValueEx(k, "Path")[0]))
        os.environ["PATH"] = ";".join(parts + [os.environ.get("PATH", "")])
    except OSError:
        pass


def scan(tier):
    """[(entry, ok, detail)] for the tier."""
    return [(e, *present(*e[2])) for e in TOOLS if e[1] in ORDER[tier]]


def build_plan(rows):
    """Install steps for the missing entries, one per package (ffmpeg and ffprobe share one)."""
    steps, seen = [], set()
    for e, ok, _ in rows:
        if ok or e[3] is None or e[3] in seen:
            continue
        seen.add(e[3])
        steps.append((e[0], e[3]))
    # the uv environment needs uv first: keep it last
    return sorted(steps, key=lambda s: s[1][0] == "uvsync")


def step_cmd(spec):
    kind, arg = spec
    if kind == "winget":
        return ["winget", "install", "-e", "--id", arg, "--accept-package-agreements", "--accept-source-agreements", "--silent"], None
    if kind == "pip":
        return [sys.executable, "-m", "pip", "install", arg], None
    d = engine_dir()
    if d is None:
        return None, "brand-edit is not installed (run /sync-skills), so its packages cannot be set up"
    env = dict(os.environ, UV_PROJECT_ENVIRONMENT=os.environ.get("UV_PROJECT_ENVIRONMENT") or str(VENV_ROOT))
    return (["uv", "sync"], d, env), None


def execute(steps, runner=subprocess.run):
    """Run the plan. Returns [(name, ok, note)]. Nothing is run if winget is needed and absent."""
    out = []
    for name, spec in steps:
        if spec[0] == "winget" and (os.name != "nt" or not shutil.which("winget")):
            out.append((name, False, "winget not available on this PC: use the download page"))
            continue
        cmd, err = step_cmd(spec)
        if err:
            out.append((name, False, err))
            continue
        if isinstance(cmd, tuple):
            argv, cwd, env = cmd
            r = runner(argv, cwd=str(cwd), env=env)
        else:
            r = runner(cmd)
        out.append((name, r.returncode == 0, f"exit {r.returncode}"))
        refresh_path()
    return out


def show(rows, tier):
    missing = 0
    print(f"PC tools, tier: {tier}  (python: {sys.executable})")
    for (name, t, _k, _spec, cmd, url), ok, detail in rows:
        if ok:
            print(f"OK    {name}" + (f" - {detail}" if detail else ""))
        else:
            missing += t != "optional"
            print(f"{'MISS' if t != 'optional' else '--  '}  {name} [{t}]\n        install: {cmd}\n        no winget: {url}")
    print("note: other skills' environments (SEO, NotebookLM, scraping) are set up by those skills on first use")
    return missing


def _selftest():
    rows = [(e, False, "") for e in TOOLS if e[1] in ORDER["video"]]
    plan = build_plan(rows)
    names = [n for n, _ in plan]
    assert sum(1 for _, s in plan if s == ("winget", "Gyan.FFmpeg")) == 1, "ffmpeg and ffprobe are one package"
    assert not any("ffprobe" in n or n == "npm" for n in names), "derived tools are not separate steps"
    assert plan[-1][1][0] == "uvsync", "the uv environment goes last, after uv itself"
    assert build_plan([(e, True, "") for e in TOOLS]) == [], "nothing to do when all present"
    calls = []

    class R:
        returncode = 0
    ran = execute([("pillow", ("pip", "pillow"))], runner=lambda *a, **k: (calls.append(a[0]), R())[1])
    assert calls == [[sys.executable, "-m", "pip", "install", "pillow"]] and ran == [("pillow", True, "exit 0")]
    cmd, _ = step_cmd(("winget", "yt-dlp.yt-dlp"))
    assert cmd[:4] == ["winget", "install", "-e", "--id"] and "--accept-package-agreements" in cmd
    # without --yes nothing runs: the main path only calls execute() when --yes is present (checked in main)
    print("selftest ok")


def main():
    a = sys.argv[1:]
    if a[:1] == ["selftest"]:
        return _selftest()
    tier = a[a.index("--tier") + 1] if "--tier" in a else None
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] != "--tier")]
    tier = tier or (default_tier(pos[0]) if pos else "core")
    if tier not in ORDER:
        sys.exit(__doc__)
    rows = scan(tier)
    missing = show(rows, tier)
    if "--install" in a:
        plan = build_plan(rows)
        if not plan:
            print("INSTALL: nothing to install for this tier.")
        elif "--yes" not in a:
            print("\nINSTALL PLAN (nothing has been run; the client must say yes, then add --yes):")
            for name, (kind, arg) in plan:
                print(f"  - {name}: {kind}" + (f" {arg}" if arg else "") + ("   (downloads several hundred MB)" if kind == "uvsync" else ""))
            sys.exit(2 if missing else 0)
        else:
            print("\nINSTALLING (the client said yes):")
            for name, ok, note in execute(plan):
                print(f"  {'OK  ' if ok else 'FAIL'} {name} - {note}")
            print("\nChecking again:")
            missing = show(scan(tier), tier)
    print("TOOLS READY" if not missing else f"TOOLS MISSING: {missing} required program(s) for the {tier} tier")
    sys.exit(2 if missing else 0)


if __name__ == "__main__":
    main()
