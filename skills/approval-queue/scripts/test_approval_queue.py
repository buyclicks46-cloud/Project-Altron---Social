"""Self-check for approval_queue.py. Run: python test_approval_queue.py  (exit 0 = all pass)."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "approval_queue.py")


def run(ws, *args, expect=0):
    r = subprocess.run([sys.executable, SCRIPT, args[0], "--workspace", ws, *args[1:]],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == expect, "%s -> exit %s (wanted %s)\n%s%s" % (args, r.returncode, expect, r.stdout, r.stderr)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return r.stdout


def main():
    with tempfile.TemporaryDirectory() as tmp:
        ws = os.path.join(tmp, "acme")
        os.makedirs(os.path.join(ws, "03-creatives"))
        os.makedirs(os.path.join(ws, "02-content-plan"))
        cal = {"month": "November 2026", "posts": [
            {"id": "poster-01", "type": "poster", "scheduled_date": "2026-11-03", "title": "A", "hook": "h1",
             "caption": "c1", "hashtags": ["#a"]},
            {"id": "reel-01", "type": "reel", "scheduled_date": "2026-11-27", "title": "B", "hook": "h2",
             "caption": "c2", "hashtags": []}]}
        json.dump(cal, open(os.path.join(ws, "02-content-plan", "acme-content-calendar.json"), "w"))
        open(os.path.join(ws, "03-creatives", "p1.png"), "wb").write(b"png-1")
        open(os.path.join(ws, "03-creatives", "r1.mp4"), "wb").write(b"mp4-1")

        r = run(ws, "init")
        assert r["batch"] == "2026-11" and sorted(r["posts_added"]) == ["poster-01", "reel-01"]
        assert run(ws, "init")["posts_added"] == [], "init must be idempotent"

        # the monthly owner gate comes first: no review and no release before it
        run(ws, "send-review", "--batch", "2026-11", expect=2)
        run(ws, "set-asset", "--batch", "2026-11", "--post", "poster-01", "--path", "03-creatives/p1.png")
        run(ws, "set-asset", "--batch", "2026-11", "--post", "reel-01", "--path", "03-creatives/r1.mp4")
        run(ws, "send-review", "--batch", "2026-11", expect=2)
        run(ws, "calendar", "--batch", "2026-11", "--decision", "approve", expect=2)           # needs --by
        run(ws, "calendar", "--batch", "2026-11", "--decision", "approve", "--by", "owner",
            "--release-on-client-approval")
        assert run(ws, "send-review", "--batch", "2026-11")["sent"] == ["poster-01", "reel-01"]

        # vague approval is never approval
        out = run(ws, "ingest", "--batch", "2026-11", "--by", "client", "--text", "looks good to me")
        assert out["applied"] == [] and out["unresolved"], out
        # numbered grammar: order = by scheduled date
        out = run(ws, "ingest", "--batch", "2026-11", "--by", "client",
                  "--text", "approve 1; change 2: make the hook shorter")
        assert {(x["post"], x["action"]) for x in out["applied"]} == {("poster-01", "approve"), ("reel-01", "change")}
        # not releasable while changes are open on the other post, but the approved post is releasable
        assert run(ws, "check-release", "--batch", "2026-11", "--post", "poster-01")["ok"] is True
        assert run(ws, "check-release", "--batch", "2026-11", "--post", "reel-01", expect=1)["ok"] is False

        # tamper with the approved asset: approval is voided
        open(os.path.join(ws, "03-creatives", "p1.png"), "wb").write(b"png-EDITED")
        r = run(ws, "check-release", "--batch", "2026-11", "--post", "poster-01", expect=1)
        assert "changed" in r["reason"]
        run(ws, "set-asset", "--batch", "2026-11", "--post", "poster-01", "--path", "03-creatives/p1.png")
        st = run(ws, "status", "--batch", "2026-11", "--json")
        assert st["posts"]["2026-11"]["poster-01"] == "in_review", st

        # revision loop: changes_requested -> revised -> in_review (round 1) -> approve
        run(ws, "revised", "--batch", "2026-11", "--post", "reel-01")
        run(ws, "send-review", "--batch", "2026-11", "--posts", "reel-01")
        run(ws, "approve", "--batch", "2026-11", "--post", "reel-01", "--by", "client")
        assert run(ws, "check-release", "--batch", "2026-11", "--post", "reel-01")["ok"] is True

        # kill switch outranks everything
        run(ws, "pause", "--note", "client asked to hold")
        r = run(ws, "check-release", "--batch", "2026-11", "--post", "reel-01", expect=1)
        assert "paused" in r["reason"]
        run(ws, "resume")

        # mark scheduled only through the gate; terminal state is final
        run(ws, "mark", "--batch", "2026-11", "--post", "reel-01", "--to", "scheduled", "--route", "browser",
            "--scheduled-at", "2026-11-27T10:00:00+05:30")
        run(ws, "mark", "--batch", "2026-11", "--post", "reel-01", "--to", "published", "--route", "browser")
        run(ws, "mark", "--batch", "2026-11", "--post", "reel-01", "--to", "failed", "--route", "browser", expect=2)

        # an owner who did not enable release-on-client-approval blocks release
        run(ws, "calendar", "--batch", "2026-11", "--decision", "approve", "--by", "owner")
        run(ws, "approve", "--batch", "2026-11", "--post", "poster-01", "--by", "client")
        r = run(ws, "check-release", "--batch", "2026-11", "--post", "poster-01", expect=1)
        assert "release-on-client-approval" in r["reason"]
        # manual route: the operator publishes an approved post by hand; the queue records it and blocks a re-post
        run(ws, "mark", "--batch", "2026-11", "--post", "poster-01", "--to", "published", "--route", "ig-fb-publish",
            "--request-id", "r1")
        assert run(ws, "check-release", "--batch", "2026-11", "--post", "poster-01", expect=1)["status"] == "published"

        pack = run(ws, "review-pack", "--batch", "2026-11")
        assert isinstance(pack, str) and "Content review" in pack
    print("approval_queue: all checks passed")


if __name__ == "__main__":
    main()
