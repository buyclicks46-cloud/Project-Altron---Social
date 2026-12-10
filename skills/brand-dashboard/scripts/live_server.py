#!/usr/bin/env python3
"""Keep the live brand dashboards of your clients current on your own computer.

    python live_server.py --config live-clients.json            # sync every few minutes and serve on http://127.0.0.1:8765
    python live_server.py --config live-clients.json --once     # one sync, then exit (for testing or a scheduled task)

live-clients.json:
    {"port": 8765, "every_minutes": 5, "root": "D:/.../live-dashboard",
     "clients": [{"workspace": "D:/.../clients/your-client", "workflow_url": "how-we-work.pdf"}]}

Every sync runs build_dashboard.py for each client, which writes <root>/<slug>/index.html and data.json. The page reads
data.json every minute, so an open browser tab updates without a reload. If a sync fails, the last good data.json stays
in place (the page shows the time of the last good sync) and the error goes to <root>/sync.log; the next round tries again.
Only this computer can open it (127.0.0.1). Stdlib only.
"""
import argparse
import datetime
import functools
import html
import http.server
import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build_dashboard.py"


def slug_of(ws):
    return re.sub(r"[^a-z0-9]+", "-", Path(ws).name.lower()).strip("-")


class Log:
    def __init__(self, path):
        self.path, self.lock = path, threading.Lock()

    def __call__(self, msg):
        line = "%s  %s" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
        print(line, flush=True)
        with self.lock:
            try:
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(line + "\n")
            except OSError:
                pass


def sync_all(cfg, root, log):
    """One round. A failure for one client never stops the others and never touches that client's last good files."""
    ok = 0
    for c in cfg["clients"]:
        ws = c["workspace"]
        slug = c.get("slug") or slug_of(ws)
        cmd = [sys.executable, "-I", str(BUILD), "--workspace", ws, "--out-dir", str(root / slug)]
        if c.get("workflow_url"):
            cmd += ["--workflow-url", c["workflow_url"]]
        for k, flag in (("brand_name", "--brand-name"), ("theme", "--theme")):
            if c.get(k):
                cmd += [flag, c[k]]
        if c.get("demo"):
            cmd.append("--demo")
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
            if r.returncode:
                raise RuntimeError((r.stderr or r.stdout).strip().splitlines()[-1][:200] if (r.stderr or r.stdout).strip() else "exit %d" % r.returncode)
            ok += 1
            log("sync OK    %s  %s" % (slug, (r.stdout.strip().splitlines() or [""])[-1][-110:]))
        except Exception as e:  # keep serving the last good numbers
            log("sync FAILED %s  %s  (keeping the last good data)" % (slug, e))
    write_index(cfg, root)
    return ok


def write_index(cfg, root):
    rows = "".join('<li><a href="%s/">%s</a></li>' % (slug_of(c["workspace"]) if not c.get("slug") else c["slug"], html.escape(Path(c["workspace"]).name)) for c in cfg["clients"])
    (root / "index.html").write_text('<!doctype html><meta charset="utf-8"><title>Live dashboards</title><style>body{font:16px system-ui;margin:40px;max-width:520px}a{display:block;padding:10px 0}</style>'
                                     "<h1>Live dashboards</h1><ul>%s</ul>" % rows, encoding="utf-8")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a, **k):
        pass

    def end_headers(self):                                # a browser must never show a stale data.json
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args()
    cfg = json.loads(Path(a.config).read_text(encoding="utf-8"))
    root = Path(cfg.get("root") or Path(a.config).resolve().parent)
    root.mkdir(parents=True, exist_ok=True)
    log = Log(root / "sync.log")
    every = max(1, int(cfg.get("every_minutes", 5))) * 60
    port = int(cfg.get("port", 8765))
    log("started: %d client(s), every %d min, root %s" % (len(cfg["clients"]), every // 60, root))
    sync_all(cfg, root, log)
    if a.once:
        return

    def loop():
        while True:
            time.sleep(every)
            try:
                sync_all(cfg, root, log)
            except Exception as e:
                log("sync round crashed: %s" % e)
    threading.Thread(target=loop, daemon=True).start()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Quiet, directory=str(root)))
    log("serving http://127.0.0.1:%d/  (this computer only)" % port)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        log("stopped")


if __name__ == "__main__":
    main()
