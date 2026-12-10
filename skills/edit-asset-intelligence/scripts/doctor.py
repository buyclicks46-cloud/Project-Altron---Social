"""Preflight for the edit pipeline. Stdlib only; run with any Python:  python doctor.py [--client <client folder>] [--json]
Reads every path from ../edit_config.json (env overrides apply). Exit code 1 if any FAIL. WARN = works but degraded / not ready for a later task."""
import argparse, json, os, shutil, sqlite3, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); import assetlib as AL

ap = argparse.ArgumentParser(); ap.add_argument("--client"); ap.add_argument("--json", action="store_true"); A = ap.parse_args()
R = []  # (level, area, msg)
def rec(level, area, msg): R.append((level, area, msg))
def run(cmd, t=30):
    try: o = subprocess.run(cmd, capture_output=True, text=True, timeout=t); return o.returncode, (o.stdout or "") + (o.stderr or "")
    except Exception as e: return -1, str(e)

# --- ffmpeg / ffprobe
for k in ("ffmpeg", "ffprobe"):
    exe = shutil.which(AL.CFG[k]) or AL.CFG[k]
    rc, out = run([exe, "-version"])
    rec("PASS" if rc == 0 else "FAIL", k, out.splitlines()[0][:80] if rc == 0 else f"not runnable: {out[:80]}")
rc, out = run([AL.CFG["ffmpeg"], "-hide_banner", "-encoders"])
rec("PASS" if "libx264" in out else "WARN", "ffmpeg", "libx264 encoder " + ("present" if "libx264" in out else "MISSING"))

# --- GPU
rc, out = run(["nvidia-smi", "--query-gpu=name,memory.total,memory.used,driver_version", "--format=csv,noheader,nounits"])
vram_mb = 0
if rc == 0 and out.strip():
    name, tot, used, drv = [x.strip() for x in out.splitlines()[0].split(",")]; vram_mb = int(tot)
    rec("PASS", "gpu", f"{name}, {tot} MiB VRAM ({used} used), driver {drv}")
    rec("PASS" if vram_mb >= 8192 else "WARN", "gpu", f"Task 7 (Audio Studio MCP) needs >= 8192 MiB: {'ok' if vram_mb >= 8192 else 'NOT met, skip Task 7'}")
else:
    rec("WARN", "gpu", "nvidia-smi not available: CPU only")

# --- Python + venvs  (python, [modules that must import], [modules that are nice to have])
PROBE = "import importlib.util as u,json,sys;m=json.loads(sys.argv[1]);r={x:bool(u.find_spec(x)) for x in m};c=None\nif r.get('torch'):\n import torch;c=[torch.__version__,torch.cuda.is_available()]\nprint(json.dumps([sys.version.split()[0],r,c]))"
ENVS = {
    "system":   (sys.executable, [], []),
    "vision":   (AL.CFG["vision_python"], ["torch", "transformers", "numpy", "PIL"], ["librosa", "soundfile", "open_clip", "sqlite_vec"]),
    "sfx":      (AL.CFG["sfx_python"], ["torch", "whisper", "librosa", "soundfile", "numpy", "scipy"], ["pyloudnorm"]),
    "produce":  (AL.CFG["produce_python"], ["faster_whisper", "numpy", "openai"], []),
}
for env, (py, need, nice) in ENVS.items():
    if not Path(py).exists(): rec("FAIL", f"venv:{env}", f"missing {py}"); continue
    rc, out = run([py, "-I", "-c", PROBE, json.dumps(need + nice)])
    if rc != 0: rec("FAIL", f"venv:{env}", f"probe failed: {out[-120:]}"); continue
    ver, mods, cuda = json.loads(out.strip().splitlines()[-1])
    miss = [m for m in need if not mods[m]]; opt = [m for m in nice if not mods[m]]
    rec("FAIL" if miss else "PASS", f"venv:{env}", f"python {ver}; missing required: {miss or 'none'}; missing optional: {opt or 'none'}")
    if cuda: rec("PASS" if cuda[1] else "WARN", f"venv:{env}", f"torch {cuda[0]} cuda_available={cuda[1]}" + ("" if cuda[1] else " (CPU build or no usable GPU: embedding runs on CPU)"))

# --- DB
db_path = AL.DB_PATH
if not db_path.exists(): rec("FAIL", "db", f"missing {db_path}")
else:
    c = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    rec("PASS" if c.execute("pragma integrity_check").fetchone()[0] == "ok" else "FAIL", "db", f"integrity_check on {db_path} ({db_path.stat().st_size // 1024} KiB)")
    tabs = [r[0] for r in c.execute("select name from sqlite_master where type='table' order by 1")]
    rec("PASS", "db", "tables: " + ", ".join(f"{t}={c.execute(f'select count(*) from {t}').fetchone()[0]}" for t in tabs))
    paths = c.execute("select asset_id,path from assets").fetchall(); gone = [p for _, p in paths if not Path(p).exists()]
    rec("PASS" if not gone else "FAIL", "db", f"asset files on disk: {len(paths) - len(gone)}/{len(paths)}" + (f"; first missing: {gone[0]}" if gone else ""))
    off = sorted({Path(p).drive.upper() for _, p in paths}); rec("PASS", "db", f"asset drives referenced: {off}")
    rows = dict(c.execute("select rights_status,count(*) from assets group by 1").fetchall())
    rec("WARN" if rows.get("cleared", 0) == 0 else "PASS", "db", f"rights_status: {rows}")
    e = c.execute("select sum(coalesce(mood,'')<>''),sum(coalesce(brand_fit,'')<>''),count(*) from assets").fetchone()
    rec("WARN" if not e[1] else "PASS", "db", f"semantic tags: mood filled {e[0]}/{e[2]}, brand_fit filled {e[1]}/{e[2]}")
    ext = [m for m in ("vec0",) if False]
    c.close()

# --- model files
hf = Path(AL.HF_HOME) / "hub"
for m in AL.CFG["required_models"]["vision_hf_home"]:
    snaps = list((hf / m / "snapshots").glob("*/*")) if (hf / m / "snapshots").exists() else []
    rec("PASS" if snaps else "FAIL", "model", f"{m}: {'cached' if snaps else 'NOT cached'} in {hf}")
wh = Path.home() / ".cache" / "whisper"; pts = sorted(p.name for p in wh.glob("*.pt")) if wh.exists() else []
rec("PASS" if pts else "WARN", "model", f"openai-whisper cache {wh}: {pts or 'empty (downloads on first run)'}")
fw = Path.home() / ".cache" / "huggingface" / "hub"; fws = sorted(p.name for p in fw.glob("models--*whisper*")) if fw.exists() else []
rec("PASS" if fws else "WARN", "model", f"faster-whisper cache {fw}: {fws or 'empty'}")

# --- drives / folders
def drive_of(p): return Path(p).drive + "\\"
for label, p in [("library", AL.LIB), *[(f"asset_root", r) for r in AL.ROOTS]]:
    d = drive_of(p); free = shutil.disk_usage(d).free / 2**30 if os.path.exists(d) else None
    rec("PASS" if Path(p).exists() else "FAIL", "path", f"{label} {p} exists={Path(p).exists()}" + (f"; {d} free {free:.1f} GiB" if free is not None else ""))
    if free is not None and free < 5: rec("WARN", "path", f"{d} under 5 GiB free")
rv = AL.CFG["reserve_root"]
if rv: rec("PASS" if os.path.exists(rv) else "WARN", "path", f"reserve {rv}: {'mounted' if os.path.exists(rv) else 'NOT mounted (core library on D: is unaffected)'}")
if not os.environ.get("EDIT_ASSET_LIBRARY"): rec("WARN", "env", "EDIT_ASSET_LIBRARY not set: using edit_config.json default (fine)")

# --- client folder
if A.client:
    cl = Path(A.client); rec("PASS" if cl.exists() else "FAIL", "client", f"{cl} exists={cl.exists()}")
    if cl.exists():
        for pat, lvl in [("**/style-references/_brand_context.json", "FAIL"), ("**/*-sfx-library.json", "WARN"), ("**/*-edit-asset-profile.json", "WARN")]:
            hits = [h for h in cl.glob(pat) if "exports" not in h.parts]
            rec("PASS" if hits else lvl, "client", f"{pat}: " + (", ".join(str(h.relative_to(cl)) for h in hits) or "none"))

if A.json: print(json.dumps([dict(level=a, area=b, msg=m) for a, b, m in R], indent=1))
else:
    for lvl, area, msg in R: print(f"[{lvl}] {area:<10} {msg}")
    n = {k: sum(1 for r in R if r[0] == k) for k in ("PASS", "WARN", "FAIL")}; print(f"\n{n['PASS']} pass, {n['WARN']} warn, {n['FAIL']} fail")
sys.exit(1 if any(r[0] == "FAIL" for r in R) else 0)
