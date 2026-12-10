"""Privacy scan for the brand-dashboard. Exit code 1 when anything that must not reach a client page is found.

    python privacy_scan.py data  <data.json>      strict: no emails, phone numbers, file paths, or free text in the numbers file
    python privacy_scan.py page  <dashboard.html>  the built page: no emails, no file paths, no secrets (phones only warn: a client's own public contact number may appear in their captions)
"""
import json
import re
import sys

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<!\d)(?:\+?\d[\d\s().-]{8,}\d)(?!\d)")
PATH = re.compile(r"(?:(?<![A-Za-z])[A-Za-z]:\\|(?<![A-Za-z])[A-Za-z]:/(?!/)|/Users/|/home/|\\\\)[^\s\"']{3,}")
SECRET = re.compile(r"(?:api[_-]?key|secret|token|password)\s*[:=]\s*\S{6,}", re.I)
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}(T[\d:]+)?$")


def walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from walk(v, path + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk(v, path + "[%d]" % i)
    elif isinstance(o, str):
        yield path, o


def scan_data(d):
    bad = []
    for p, s in walk(d):
        if p.endswith("/note"):       # our own short reason text for a null; still checked for the patterns below
            pass
        elif len(s) > (200 if p.startswith("/groups/health/problems") else 60) and not DATE.match(s):  # the doctor's own plain-words messages (capped at 200 in sync_workflow); emails, phones and paths are still checked below
            bad.append((p, "free text (%d chars)" % len(s)))
        if EMAIL.search(s):
            bad.append((p, "email"))
        if PHONE.search(s) and not DATE.match(s):
            bad.append((p, "phone-like number"))
        if PATH.search(s):
            bad.append((p, "file path"))
    return bad


def scan_page(text):
    bad, warn = [], []
    # ignore the embedded logo / thumbnails / bundle: look only at what a person reads and the data blocks
    body = re.sub(r"data:[a-z/+.-]+;base64,[A-Za-z0-9+/=]+", "data:", text)
    body = re.sub(r"<script>\s*(?:!function|\(\(\)|var [A-Za-z_$]{1,2}=)[\s\S]*?</script>", "<script>bundle</script>", body)
    for m in EMAIL.finditer(body):
        bad.append(("page", "email " + m.group(0)))
    for m in PATH.finditer(body):
        s = m.group(0)
        if not s.startswith(("//", "http")):
            bad.append(("page", "file path " + s[:40]))
    for m in SECRET.finditer(body):
        bad.append(("page", "secret-like text"))
    for m in PHONE.finditer(body):
        if not DATE.match(m.group(0).strip()):
            warn.append(("page", "phone-like number " + m.group(0)[:20]))
    return bad, warn


if __name__ == "__main__":
    mode, path = sys.argv[1], sys.argv[2]
    if mode == "data":
        bad = scan_data(json.load(open(path, encoding="utf8"))); warn = []
    else:
        bad, warn = scan_page(open(path, encoding="utf8").read())
    for w in warn:
        print("WARN ", *w)
    for b in bad:
        print("FAIL ", *b)
    print("privacy scan:", "FAILED (%d)" % len(bad) if bad else "clean", "| %d warning(s)" % len(warn) if warn else "")
    sys.exit(1 if bad else 0)
