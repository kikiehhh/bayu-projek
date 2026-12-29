#!/usr/bin/env python3
"""Satpam (guard) for one production workflow - runs right after each production run
(workflow_run) and every 10 minutes as fallback, needs no box / Loki.

1. A sole main production job stuck longer than --stuck-min minutes -> request cancellation; wait for a later check to confirm it stopped.
2. Nothing running/queued and the last production run FAILED -> re-dispatch (max --max-retries in 3 hours).
3. When idle, refill the verified episode queue and the paired Short reserve independently.
   Repair blocks and quota cooldowns remain in effect.
Publishing is NOT dispatched here (publish runs only at its slots), so the guard can never double-post.
Uses GH_TOKEN = github.token (GITHUB_TOKEN may trigger workflow_dispatch in the same repo).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from . import drama_score_policy as Score
    from . import drama_voice_identity as VI
else:
    import drama_score_policy as Score
    import drama_voice_identity as VI


def gh(*args, check=True):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"gh {' '.join(args[:3])}: {r.stderr.strip()[:300]}")
    return r.stdout


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def runs(wf, n=30):
    out = gh("run", "list", "-w", wf, "-L", str(n), "--json",
             "databaseId,status,conclusion,createdAt,updatedAt,event,displayTitle,startedAt,headBranch")
    return json.loads(out or "[]")


def completed_production_runs(rows, now):
    """Use the actual voice/render results, never the publish-only wrapper."""
    stages = ("Naskah & Suara", "Render & Fisika")
    # Failures older than the retry window don't need job-role lookups. If idle,
    # the ordinary queue/cooldown checks will decide whether a refill is needed.
    for run in rows:
        if run.get("status") != "completed" or run.get("headBranch") != "main":
            continue
        stamp = ts(run.get("updatedAt"))
        if not stamp:
            raise RuntimeError("satpam: completed run missing timestamp; not dispatching")
        if (now - stamp).total_seconds() >= 3 * 3600:
            continue
        rid = run.get("databaseId")
        if not isinstance(rid, int) or rid <= 0:
            raise RuntimeError("satpam: run ID unavailable; not dispatching")
        shown = json.loads(gh("run", "view", str(rid), "--json", "jobs"))
        jobs = shown.get("jobs") if isinstance(shown, dict) else None
        if not isinstance(jobs, list):
            raise RuntimeError("satpam: cannot verify job roles; not dispatching")
        prod = [j for j in jobs if isinstance(j, dict)
                and isinstance(j.get("name"), str)
                and any(role in j["name"] for role in stages)]
        if not prod:
            raise RuntimeError("satpam: production role is ambiguous; not dispatching")
        statuses = [j.get("conclusion") for j in prod]
        known = {"skipped", "success", "failure", "timed_out", "startup_failure", "cancelled", "neutral"}
        if any(v not in known for v in statuses):
            raise RuntimeError("satpam: production result is ambiguous; not dispatching")
        active_results = [v for v in statuses if v != "skipped"]
        if not active_results:
            continue  # both voice/render skipped, independent of publish success or failure
        # A workflow with task=both can fail only in publication. Retry the
        # production part only if its own job failed or timed out.
        result = next((v for v in ("failure", "timed_out", "startup_failure", "cancelled", "neutral")
                       if v in active_results), "success")
        yield dict(run, conclusion=result)


def reserve_counts(tag, published_json):
    # Mirror the publisher: count only consecutive, unpublished episodes
    # with video and metadata. API failures must never look like an empty queue.
    pub_path = Path(published_json)
    pub = json.loads(pub_path.read_text())
    cfg = json.loads((pub_path.parent / "config.json").read_text())
    assets = json.loads(gh("release", "view", tag, "--json", "assets"))["assets"]
    files = {a["name"] for a in assets if a.get("size", 0) > 0}
    import re
    def number(ep):
        match = re.fullmatch(r"ep(\d+)(?:_fixed)?", ep)
        return int(match[1]) if match else 0
    excluded = set(cfg.get("withdrawn_episodes", []))
    live = [number(v["episode_id"]) for v in pub["videos"] if v["episode_id"] not in excluded]
    scheduled = {v["episode_id"] for v in pub.get("scheduled", [])}
    shorts_done = {v["episode_id"] for v in pub["videos"]}
    minimum = float(cfg.get("episode_min_seconds", 0))
    full = shorts = refillable = 0
    n = max(live, default=0) + 1
    while True:
        eid = f"ep{n:02d}"
        n += 1
        if eid in excluded or eid in scheduled:
            continue
        meta_dir = pub_path.parent / "meta"
        meta = meta_dir / f"{eid}.json"
        if eid + ".mp4" not in files or not meta.is_file():
            break
        hold = meta_dir / "publish_hold" / f"{eid}.json"
        if hold.is_file() and not json.loads(hold.read_text()).get("cleared", False):
            break
        data = Score.read_meta(meta)
        if not (Score.current(data) and VI.current_render(data)):
            break
        if minimum and float(data.get("duration_s") or 0) < minimum:
            break
        full += 1
        sid = f"short_{eid}"
        if sid in shorts_done:
            continue
        smeta = Score.read_meta(meta_dir / f"{sid}.json")
        if (f"{sid}.mp4" in files and smeta.get("source_episode") == eid
                and Score.current(smeta) and VI.same_render_voice(smeta, data)):
            shorts += 1
        elif f"{eid}_marks.json" in files and (pub_path.parent / "episodes" / f"{eid}.json").is_file():
            refillable += 1
    short_target = int(cfg.get("max_short_backlog", 10))
    return full, shorts, refillable, short_target


def all_keys_cooled(cooldown_file, pool):
    try:
        d = json.loads(Path(cooldown_file).read_text())
    except Exception:  # noqa
        return False
    now = time.time()
    # The watchdog receives only 'set'/empty presence markers, never actual
    # credentials. Value-based deduplication would treat all markers as the
    # same key, and a disabled reserve marker would suppress every regular key.
    # Use name eligibility here; actual TTS still deduplicates real values.
    import re
    pat = re.compile(r"^GEMINI_API_KEY(?:_\d+)?$")
    try:
        cfg = json.loads(Path(cooldown_file).with_name("config.json").read_text())
    except (OSError, ValueError):
        cfg = {}
    disabled = set(cfg.get("tts_keys_disabled") or [])
    if os.getenv("DRAMA_GEMINI_USE_RESERVE", "").strip().lower() != "true":
        disabled.update(k.strip() for k in os.getenv(
            "DRAMA_GEMINI_RESERVED_KEYS", "GEMINI_API_KEY_13,GEMINI_API_KEY_14").split(","))
    # The producer supports fallback beyond preferred names, so count every
    # present eligible name including any configured overflow slot.
    live = {k for k, v in os.environ.items() if pat.fullmatch(k)
            and v.strip() and k not in disabled}
    if not live:
        return False
    cooled = {k.split("|", 1)[1] for k, until in d.items()
              if isinstance(until, (int, float)) and until > now
              and k.startswith("gemini-2.5-flash-preview-tts|")}
    return live <= cooled


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workflow", required=True)
    ap.add_argument("--dispatch", nargs="*", default=[], help="-f key=value pairs for a production dispatch")
    ap.add_argument("--stuck-min", type=int, default=340)
    ap.add_argument("--max-retries", type=int, default=3)
    ap.add_argument("--queue-tag", default="")
    ap.add_argument("--published", default="")
    ap.add_argument("--max-backlog", type=int, default=4)
    ap.add_argument("--cooldown", default="")
    ap.add_argument("--pool", default="")
    ap.add_argument("--idle-min", type=int, default=15, help="minutes after the last run before the guard refills")
    ap.add_argument("--retry-only", action="store_true", help="only restart stuck/failed runs, never refill when idle")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    now = datetime.now(timezone.utc)
    rs = runs(a.workflow)
    active = [r for r in rs if r["status"] in ("in_progress", "queued", "waiting", "pending", "requested")]
    report = dict(time=now.isoformat(), active=len(active), action="none")

    def dispatch(why):
        report["action"] = f"dispatch ({why})"
        args = ["workflow", "run", a.workflow]
        for kv in a.dispatch:
            args += ["-f", kv]
        if not a.dry:
            gh(*args)
        print(f"satpam: {why} -> dispatched {a.workflow} {a.dispatch}")

    # A review branch or a concurrent active run must never be cancelled by
    # the production guard. Check the actual job's age, not the whole run:
    # voice + render stages can legitimately exceed the stuck limit in total.
    if len(active) == 1:
        r = active[0]
        start = ts(r.get("startedAt") or r["createdAt"])
        age = (now - start).total_seconds() / 60 if start else 0
        if (r["status"] == "in_progress" and r.get("headBranch") == "main"
                and age > a.stuck_min):
            rid = r["databaseId"]
            shown = json.loads(gh("run", "view", str(rid), "--json", "jobs"))
            jobs = shown.get("jobs") if isinstance(shown, dict) else None
            if not isinstance(jobs, list):
                raise RuntimeError("satpam: cannot verify active job; not cancelling")
            pending = [j for j in jobs if j.get("status") in
                       ("in_progress", "queued", "waiting", "pending", "requested")]
            # Only real production may be cancelled; never an active publishing job.
            if len(pending) == 1:
                j = pending[0]
                started = ts(j.get("startedAt"))
                if (j.get("status") == "in_progress" and started
                        and any(role in j.get("name", "") for role in
                                ("Naskah & Suara", "Render & Fisika"))
                        and (now - started).total_seconds() / 60 > a.stuck_min):
                    print(f"satpam: production job in run {rid} stuck -> request cancellation")
                    if not a.dry:
                        gh("run", "cancel", str(rid))
                    report["action"] = "dry-run cancellation" if a.dry else "cancellation requested; waiting for terminal status"
                    report["run_id"] = rid
                    # Cancellation is asynchronous. The next watchdog check
                    # confirms terminal status and absence of concurrent work.
                    print(json.dumps(report))
                    return 0
    if active:
        print(f"satpam: {len(active)} run(s) active -> chain alive, nothing to do")
        print(json.dumps(report))
        return 0
    done = list(completed_production_runs(rs, now))
    last = done[0] if done else None
    if last and (now - ts(last["updatedAt"])).total_seconds() < a.idle_min * 60 and last["conclusion"] == "success":
        print("satpam: last run finished recently and succeeded -> chain step decides")
        print(json.dumps(report))
        return 0
    if a.queue_tag:
        full, shorts, refillable, target = reserve_counts(a.queue_tag, a.published)
        report.update(full_reserve=full, short_reserve=shorts, short_refillable=refillable)
        if full >= a.max_backlog:
            if shorts < target and refillable and not a.retry_only:
                dispatch("paired Short reserve below target")
            else:
                report["action"] = "backlog full"
                print(f"satpam: {full} episodes, {shorts} paired Shorts waiting -> idle on purpose")
            print(json.dumps(report))
            return 0
    if a.cooldown and a.pool and all_keys_cooled(a.cooldown, [k for k in a.pool.split(",") if k]):
        report["action"] = "tts cooldown"
        print("satpam: every configured TTS key is cooling down -> wait")
        print(json.dumps(report))
        return 0
    if last and last["conclusion"] in ("failure", "timed_out", "startup_failure"):
        recent_fail = [r for r in done if r["conclusion"] in ("failure", "timed_out", "startup_failure")
                       and (now - ts(r["updatedAt"])).total_seconds() < 3 * 3600]
        if len(recent_fail) > a.max_retries:
            report["action"] = "too many failures"
            print(f"satpam: {len(recent_fail)} failures in 3h -> back off (issue alert is raised by the job)")
            print(json.dumps(report))
            return 0
        dispatch(f"retry after {last['conclusion']} run {last['databaseId']}")
    elif a.retry_only:
        print("satpam: nothing stuck or failed (retry-only mode) -> crons drive production")
    else:
        dispatch("idle chain -> next production")
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
