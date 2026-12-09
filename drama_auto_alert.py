#!/usr/bin/env python3
"""Surface problems of the Bayu Vlog automation as a GitHub issue (label 'drama-yt-alert') so the owner/Loki sees them.
One open issue per topic: later problems are added as a comment (at most once per ~20 h). Never writes secrets.
Usage: python drama_auto_alert.py --topic "produce failed" --body "text" | --body-file f.txt   (needs GH_TOKEN, issues: write)"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

LABEL = "drama-yt-alert"


def gh(*a, inp=None):
    r = subprocess.run(["gh", *a], capture_output=True, text=True, input=inp)
    return r.returncode, r.stdout, r.stderr


def alert(topic: str, body: str) -> int:
    run = ""
    if os.environ.get("GITHUB_RUN_ID"):
        run = f"\n\nRun: {os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ.get('GITHUB_REPOSITORY', '')}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    when = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M WITA")
    text = f"{body.strip()}{run}\n\n_{when}_"
    gh("label", "create", LABEL, "--color", "d93f0b", "--description", "Drama automation needs attention", "--force")
    rc, out, _ = gh("issue", "list", "--label", LABEL, "--state", "open", "--json", "number,title,updatedAt", "--limit", "50")
    issues = json.loads(out or "[]") if rc == 0 else []
    try:
        import drama_series
        _series = drama_series.info()["series"]
    except Exception:  # noqa
        _series = "Bayu Vlog"
    title = f"[{_series}] {topic}"[:120]
    for i in issues:
        if i["title"] == title:
            upd = datetime.fromisoformat(i["updatedAt"].replace("Z", "+00:00"))
            if datetime.now(timezone.utc) - upd < timedelta(hours=20):
                print(f"issue #{i['number']} already open and fresh -> no new comment")
                return 0
            rc, _, err = gh("issue", "comment", str(i["number"]), "--body-file", "-", inp=text)
            print(f"commented on issue #{i['number']}" if rc == 0 else f"comment failed: {err[:200]}")
            return rc
    rc, out, err = gh("issue", "create", "--title", title, "--label", LABEL, "--body-file", "-", inp=text)
    print(out.strip() if rc == 0 else f"issue create failed: {err[:200]}")
    return rc


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", required=True)
    ap.add_argument("--body", default="")
    ap.add_argument("--body-file", default="")
    a = ap.parse_args()
    body = a.body or (open(a.body_file, encoding="utf-8").read() if a.body_file else "(no details)")
    sys.exit(alert(a.topic, body))
