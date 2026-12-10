"""Assemble the month's review folder and run report. Spend-free; run it last, after qa_check.py.

Usage: python review_pack.py <workspace>
Writes  04-delivery/REVIEW - {Month YYYY}/  with the numbered finished assets, captions-and-hashtags.txt, qa-report.md,
contact-sheet.jpg, verifier-report.md (if the session saved one), RUN-REPORT.md and STATUS.json. Nothing is published; the folder is what the owner (or the client) approves.

STATUS.json "state": awaiting_review | blocked_qa | blocked_verifier | awaiting_render_approval. A scheduled run notifies the owner with
this state and the folder path, then stops.
"""
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from rr_common import CREATIVES, DELIVERY, SYSTEM, load_routine, log, post_ids, workspace


def run_checks(ws, name):
    p = subprocess.run([sys.executable, str(Path(__file__).with_name(name)), str(ws)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    ws = workspace(a[0])
    r = load_routine(ws)
    slug = r["slug"]
    cal = post_ids(ws, slug)
    month = cal.get("month", time.strftime("%B %Y"))
    out = ws / CREATIVES
    rev = ws / DELIVERY / f"REVIEW - {month}"
    if rev.exists():
        shutil.rmtree(rev)
    rev.mkdir(parents=True)

    qa_rc, qa_out = run_checks(ws, "qa_check.py")

    # numbered assets in calendar order
    n, copied = 0, []
    for post in sorted(cal.get("posts", []), key=lambda p: p.get("scheduled_date", "")):
        kind, pid = post["type"], post["id"]
        if kind == "poster":
            files = sorted((out / "poster").glob(f"poster_{pid}_*.png"))
        elif kind == "carousel":
            files = sorted((out / "carousel").glob(f"carousel_{pid}_*_slide*.png"))
        else:
            files = sorted((out / kind).glob(f"{kind}_{pid}_*_final*.mp4"))
        n += 1
        for f in files:
            label = re.sub(r"^.*?_slide(\d)\.png$", r"slide \1.png", f.name) if kind == "carousel" else f.suffix
            tag = " (Tamil)" if f.stem.endswith("_ta") else ""
            dest = rev / (f"{n} {kind.capitalize()} - {post.get('title', pid)} - {label}" if kind == "carousel" else f"{n} {kind.capitalize()} - {post.get('title', pid)}{tag}{f.suffix}")
            shutil.copyfile(f, dest)
            copied.append((post, dest.name))
        if not files:
            copied.append((post, None))

    # captions
    lines = [f"{r['brand_name']} - captions and hashtags - {month}", ""]
    for post in cal.get("posts", []):
        lines.append(f"== {post['type'].upper()} ({post['id']}, planned {post.get('scheduled_date', '?')}) ==")
        if post.get("caption"):
            lines += [post["caption"], " ".join(post.get("hashtags", []))]
        else:
            lines.append("(no caption: add a link sticker if needed)")
        lines.append("")
    (rev / "captions-and-hashtags.txt").write_text("\n".join(lines), encoding="utf-8")
    for name in ("qa-report.md", "verifier-report.md", "contact-sheet.jpg"):
        if (ws / DELIVERY / "REVIEW" / name).exists():
            shutil.copyfile(ws / DELIVERY / "REVIEW" / name, rev / name)
    # content-verifier + visual-checker reports (saved by the session in runbook step 8): rows "{id} | FLAG | yes" are blocking
    vp = ws / DELIVERY / "REVIEW" / "verifier-report.md"
    verifier_text = vp.read_text(encoding="utf-8") if vp.exists() else None
    verifier_blocking = re.findall(r"^(\S+) \| FLAG \| yes\s*$", verifier_text or "", re.M)
    # visual-checker reports appended to the same file: a FAIL slip is advice for the owner, it never blocks (owner, 2026-12-08)
    picture_notes = re.findall(r"^check: (\S+)\s*\nlook: \S+\s*\nfiles:\s*\n(?:- .*\n)*verdict: FAIL", verifier_text or "", re.M)

    # job counts + approvals from the manifests and the routine log
    jobs = {"t2i": 0, "i2i": 0, "i2v": 0}
    for mp in (ws / SYSTEM / "render").glob("*/render.json"):
        m = json.loads(mp.read_text(encoding="utf-8"))
        for it in m["items"]:
            for im in it.get("images", []):
                if im.get("job"):
                    jobs[im["op"]] += 1
            if (it.get("clip") or {}).get("job"):
                jobs["i2v"] += 1
    tts = sum(len(list(d.glob("scene*.*"))) for d in (ws / SYSTEM / "render").glob("vo*") if d.is_dir())  # voice lines on disk, all languages and providers
    approvals = []
    lp = ws / SYSTEM / "logs" / f"{slug}-routine-log.jsonl"
    if lp.exists():
        for ln in lp.read_text(encoding="utf-8").splitlines():
            e = json.loads(ln)
            if e["event"] == "approval":
                approvals.append(f"{e['t']}: {e['approved_by']}")

    missing = [p["id"] for p, d in copied if d is None]
    state = "awaiting_review"
    if verifier_blocking:
        state = "blocked_verifier"
    if missing or qa_rc:
        state = "blocked_qa"
    report = [f"# Run report - {r['brand_name']} - {month}", "", f"State: **{state}**", "",
              "## What is in this folder", ""] + [f"- {d}" if d else f"- **MISSING**: {p['id']} has no finished file" for p, d in copied] + \
             ["- captions-and-hashtags.txt", "- qa-report.md, contact-sheet.jpg", "",
              "## What it cost (job counts; fal reports no balance, check the dashboard for money)", "",
              f"- images: {jobs['t2i']} generated + {jobs['i2i']} edited; video clips: {jobs['i2v']}; voice lines on disk: {tts}",
              "- approvals on record: " + ("; ".join(approvals) if approvals else "none this run"), "",
              "## Needs a human before posting", ""]
    for ln in qa_out.splitlines():
        if ln.strip().startswith("BLOCK"):
            report.append("- " + ln.strip()[6:])
    for pid in verifier_blocking:
        report.append(f"- verifier flagged {pid} (see verifier-report.md)")
    for pid in picture_notes:
        report.append(f"- picture check has notes on {pid}, advice only (see verifier-report.md)")
    if verifier_text is None:
        report.append("- the content-verifier did not run this month: check the copy against the brand files by hand")
    if state == "awaiting_review":
        report.append("- nothing blocking: open contact-sheet.jpg, watch the two videos, then approve")
    report.append("- anything to change? Say it in the chat with the post number; it is remembered for next month (leave it if not)")
    report += ["", "Sound effects come from a library whose rights are unverified: check before paid promotion.",
               "Publishing is manual. This run never posts anything."]
    (rev / "RUN-REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    (rev / "STATUS.json").write_text(json.dumps({"state": state, "month": month, "folder": rev.as_posix(), "jobs": jobs, "voice_lines": tts,
                                                 "qa_blocking": bool(qa_rc), "missing": missing,
                                                 "verifier": "not_run" if verifier_text is None else ("blocking" if verifier_blocking else "ok"),
                                                 "verifier_blocking": verifier_blocking}, indent=1), encoding="utf-8")
    log(ws, slug, "review_pack", state=state, folder=rev.as_posix())
    print(f"review pack: {rev}\nstate: {state}")
    sys.exit(0 if state == "awaiting_review" else 3)


if __name__ == "__main__":
    main()
