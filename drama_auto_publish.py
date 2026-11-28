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


def publish_short(cfg, pub, want, ev, today, w) -> int:
    """Upload the oldest ready Short whose source episode is already public (one per WITA day, from the short slot on)."""
    import drama_publish
    n_short = sum(1 for v in pub["videos"] if str(v.get("episode_id", "")).startswith("short_")
                  and v.get("published_wita", "").startswith(today))
    if ev == "schedule":
        now = datetime.now(WITA)
        sl = tuple(int(x) for x in str(cfg.get("short_slot_wita", "18:00")).split(":"))
        if (now.hour, now.minute) < sl or n_short >= int(cfg.get("shorts_per_day", 1)):
            return 0
    done = {v["episode_id"] for v in pub["videos"]}
    urls = {v["episode_id"]: v["url"] for v in pub["videos"]}
    assets = {a["name"] for a in json.loads(gh("release", "view", QUEUE_TAG, "--json", "assets") or "{}").get("assets", [])}
    cands = sorted(m.stem for m in (A / "meta").glob("short_ep*.json") if f"{m.stem}.mp4" in assets and m.stem not in done)
    if want.startswith("short_"):
        cands = [c for c in cands if c == want]
    cands = [c for c in cands if json.loads((A / "meta" / f"{c}.json").read_text()).get("source_episode") in urls]
    if not cands:
        print("No Short ready (or its source episode is not published yet).")
        return 0
    sid = cands[0]
    meta = json.loads((A / "meta" / f"{sid}.json").read_text())
    meta["description"] = meta["description"].replace("{FULL_URL}", urls[meta["source_episode"]])
    mp = w / f"{sid}.meta.json"
    mp.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    gh("release", "download", QUEUE_TAG, "-p", f"{sid}.mp4", "-D", str(w), "--clobber")
    print(f"Publishing Short {sid} (source {meta['source_episode']})")
    return drama_publish.main(["--video", str(w / f"{sid}.mp4"), "--meta", str(mp)])


def main() -> int:
    cfg = json.loads((A / "config.json").read_text())
    pub = json.loads((A / "published.json").read_text()) if (A / "published.json").exists() else {"videos": []}
    done = {v["episode_id"] for v in pub["videos"]}
    today = datetime.now(WITA).strftime("%Y-%m-%d")
    n_today = sum(1 for v in pub["videos"] if v.get("published_wita", "").startswith(today)
                  and not str(v.get("episode_id", "")).startswith("short_"))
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
    want = os.environ.get("EPISODE", "").strip()
    rc_short = 0
    if want == "short" or want.startswith("short_") or ev == "schedule":
        try:
            rc_short = publish_short(cfg, pub, want, ev, today, w)
        except (SystemExit, Exception) as e:  # noqa  (a Short problem must never block the episode upload)
            print("short publish problem:", type(e).__name__, e)
            rc_short = 1
        if want == "short" or want.startswith("short_"):
            return rc_short
        pub = json.loads((A / "published.json").read_text())
    if ev == "schedule":
        # Slot-aware catch-up: GitHub cron is often late or dropped, so the workflow also fires hourly.
        # Publish only if a configured slot (WITA) has already passed and has no episode yet.
        now = datetime.now(WITA)
        slots = cfg.get("publish_slots_wita") or ["06:00", "19:00"]
        due = sum(1 for sl in slots if (now.hour, now.minute) >= tuple(int(x) for x in sl.split(":")))
        due = min(due, int(cfg.get("episodes_per_day", 2)))
        if n_today >= due:
            print(f"{n_today} episode(s) published today, {due} slot(s) due -> nothing to do."); return 0
    assets = {a["name"] for a in json.loads(gh("release", "view", QUEUE_TAG, "--json", "assets") or "{}").get("assets", [])}
    ep = os.environ.get("EPISODE", "").strip()
    if ep.startswith("short"):
        ep = ""
    if not ep:
        ready = sorted(m.stem for m in (A / "meta").glob("ep*.json") if f"{m.stem}.mp4" in assets and m.stem not in done)
        if not ready:
            print("No ready episode in the queue (produce job has not finished one yet).")
            if ev == "schedule" and cfg.get("alert_on_failure", True):
                try:
                    import drama_auto_alert
                    drama_auto_alert.alert("Slot upload kosong: tidak ada episode siap",
                                           "Jam upload sudah lewat tapi antrean drama-queue kosong. Cek job produce "
                                           "(kuota suara Gemini / render gagal).")
                except Exception as e:  # noqa
                    print("alert failed:", type(e).__name__)
            return 0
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
