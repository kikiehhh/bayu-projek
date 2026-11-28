#!/usr/bin/env python3
"""Pick the next ready episode (video in GitHub release "drama-queue", metadata in
drama_auto/meta/<ep>.json), respect episodes_per_day (WITA), and upload it via drama_publish.py."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
A = ROOT / "drama_auto"
WITA = timezone(timedelta(hours=8))
QUEUE_TAG = "drama-queue"


def gh(*args, check=True) -> str:
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"gh {' '.join(args[:2])} failed: {r.stderr[:300]}")
    return r.stdout


def main() -> int:
    cfg = json.loads((A / "config.json").read_text())
    pub = json.loads((A / "published.json").read_text()) if (A / "published.json").exists() else {"videos": []}
    done = {v["episode_id"] for v in pub["videos"]}
    today = datetime.now(WITA).strftime("%Y-%m-%d")
    n_today = sum(1 for v in pub["videos"] if v.get("published_wita", "").startswith(today))
    ev = os.environ.get("EVENT", "")
    if not cfg.get("upload_enabled") or not cfg.get("enabled", True):
        print("Uploads are switched off in drama_auto/config.json"); return 0
    import drama_publish
    w = ROOT / "drama_out" / "publish"
    w.mkdir(parents=True, exist_ok=True)

    def _thumb(e):
        try:
            gh("release", "download", QUEUE_TAG, "-p", f"{e}_thumb.png", "-D", str(w), "--clobber")
            return w / f"{e}_thumb.png"
        except SystemExit:
            return None
    try:
        drama_publish.retry_thumbnails(_thumb)
    except SystemExit as e:
        print("thumbnail retry skipped:", e)
    pub = json.loads((A / "published.json").read_text())
    if ev == "schedule":
        # Slot-aware catch-up: GitHub cron is often late or dropped, so the workflow also fires hourly.
        # Publish only if a configured slot (WITA) has already passed and has no episode yet.
        now = datetime.now(WITA)
        slots = cfg.get("publish_slots_wita") or ["11:00", "19:00"]
        due = sum(1 for sl in slots if (now.hour, now.minute) >= tuple(int(x) for x in sl.split(":")))
        due = min(due, int(cfg.get("episodes_per_day", 2)))
        if n_today >= due:
            print(f"{n_today} episode(s) published today, {due} slot(s) due -> nothing to do."); return 0
    assets = {a["name"] for a in json.loads(gh("release", "view", QUEUE_TAG, "--json", "assets") or "{}").get("assets", [])}
    ep = os.environ.get("EPISODE", "").strip()
    if not ep:
        ready = sorted(m.stem for m in (A / "meta").glob("ep*.json") if f"{m.stem}.mp4" in assets and m.stem not in done)
        if not ready:
            print("No ready episode in the queue (produce job has not finished one yet)."); return 0
        ep = ready[0]
    if ep in done:
        print(f"{ep} already published."); return 0
    if f"{ep}.mp4" not in assets:
        raise SystemExit(f"{ep}.mp4 not found in release {QUEUE_TAG}")
    pats = ["-p", f"{ep}.mp4"] + (["-p", f"{ep}_thumb.png"] if f"{ep}_thumb.png" in assets else [])
    gh("release", "download", QUEUE_TAG, *pats, "-D", str(w), "--clobber")
    args = ["--video", str(w / f"{ep}.mp4"), "--meta", str(A / "meta" / f"{ep}.json")]
    if (w / f"{ep}_thumb.png").exists():
        args += ["--thumb", str(w / f"{ep}_thumb.png")]
    rc = drama_publish.main(args)
    # mark the episode log
    logf = A / "episodes_log.json"
    if logf.exists():
        log = json.loads(logf.read_text())
        pub = json.loads((A / "published.json").read_text())
        urls = {v["episode_id"]: v["url"] for v in pub["videos"]}
        for e in log.get("episodes", []):
            if e.get("id") in urls:
                e["status"] = "published"; e["url"] = urls[e["id"]]
        logf.write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
