"""Build the pipeline tracker page from live pipeline_status.py output.

    python build_dashboard.py --workspace <brand dir> [--slug <slug>] [--out tracker.html]

Then publish --out with the Artifact tool (same file path = same URL). Stdlib only.
"""
import argparse
import datetime
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

ap = argparse.ArgumentParser()
ap.add_argument("--workspace", required=True)
ap.add_argument("--slug")
ap.add_argument("--out", default="pipeline-tracker.html")
a = ap.parse_args()

cmd = [sys.executable, "-I", os.path.join(HERE, "pipeline_status.py"), "--workspace", a.workspace, "--json"]
if a.slug:
    cmd += ["--slug", a.slug]
raw = subprocess.run(cmd, capture_output=True, check=True).stdout
try:
    data = json.loads(raw.decode("utf-8"))
except UnicodeDecodeError:
    data = json.loads(raw.decode("cp1252"))
data.pop("workspace", None)  # local path stays out of a shareable page

with open(os.path.join(HERE, "dashboard_template.html"), encoding="utf-8") as f:
    html = f.read()
payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace("�", "-")  # status script emits U+FFFD for its em dashes
stamp = datetime.datetime.now().strftime("%d %b %Y, %H:%M")
with open(a.out, "w", encoding="utf-8") as f:
    f.write(html.replace("__DATA__", payload).replace("__STAMP__", stamp))
print("wrote", a.out, len(data["stages"]), "stages")
