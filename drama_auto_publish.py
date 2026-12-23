#!/usr/bin/env python3
"""Pick the next ready episode (video in GitHub release "drama-queue", metadata in
drama_auto/meta/<ep>.json), respect episodes_per_day (WITA), and upload it via drama_publish.py."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import drama_auto_number as EN
import drama_voice_identity as VI
from tools import drama_score_policy as Score

ROOT = Path(__file__).resolve().parent
A = ROOT / "drama_auto"
WITA = timezone(timedelta(hours=8))
import drama_series as _SER
QUEUE_TAG = _SER.queue_tag()

# Replacement assets (ep03_fixed.mp4 etc.) are only for the replace-live path.
# They must not sort ahead of the next unpublished episode (ep03_fixed < ep04).
_REPLACED_SUFFIXES = ("_fixed", "_repaired", "_replaced")


def base_episode_id(epid: str) -> str:
    """ep03_fixed -> ep03; unchanged for a normal episode id."""
    for suf in _REPLACED_SUFFIXES:
        if epid.endswith(suf) and len(epid) > len(suf):
            return epid[:-len(suf)]
    return epid


def publish_hold_path(meta_dir: Path, episode: str) -> Path:
    return meta_dir / "publish_hold" / f"{base_episode_id(episode)}.json"


def has_publish_hold(meta_dir: Path, episode: str) -> bool:
    path = publish_hold_path(meta_dir, episode)
    try:
        return not json.loads(path.read_text()).get("cleared", False)
    except FileNotFoundError:
        return False
    except (ValueError, TypeError, AttributeError):
        # Invalid hold records fail closed.
        return True


def record_publish_hold(episode: str, report_path: Path) -> None:
    """Tell the normal gated producer to repair the rejected asset, without approving any upload."""
    try:
        report = json.loads(report_path.read_text())
    except (OSError, ValueError):
        report = {}
    # Keep only the structured scene repair hints; no raw report, file paths or credentials.
    scenes = []
    for scene in report.get("scenes", []):
        if not isinstance(scene.get("si"), int):
            continue
        issues = []
        for issue in scene.get("issues", []):
            issues.append({k: str(issue.get(k, ""))[:100] for k in ("kind", "severity", "fix")})
        if issues:
            scenes.append({"si": scene["si"], "issues": issues})
    path = publish_hold_path(A / "meta", episode)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"episode": base_episode_id(episode), "scenes": scenes}) + "\n")
    tmp.replace(path)


def story_revision_current(meta, episodes_dir=None):
    if not isinstance(meta, dict):
        return False
    candidate = meta.get("source_episode") or meta.get("episode_id") or ""
    if not isinstance(candidate, str):
        return False
    base = base_episode_id(candidate.removeprefix("short_"))
    if not re.fullmatch(r"ep[0-9]+", base):
        return not meta.get("story_revision")
    episode = (Path(episodes_dir) if episodes_dir is not None else A / "episodes") / f"{base}.json"
    if not episode.is_file():
        return not meta.get("story_revision")
    try:
        source = json.loads(episode.read_text(encoding="utf-8"))
        if source.get("owner_review_required") is True:return False
        revision = source.get("story_revision")
    except (ValueError, OSError, AttributeError):
        return False
    return not revision or meta.get("story_revision") == revision


def production_meta_current(meta, medium=None):
    """Require locked voice, approved score, and the current story revision."""
    return story_revision_current(meta) and VI.current_render(meta) and Score.current(meta, medium)


def short_meta_current(sid, meta, meta_dir):
    src = meta.get("source_episode")
    if not isinstance(src, str) or not re.fullmatch(r"ep[0-9]+", src) or sid != "short_" + src:
        return False
    parent = Score.read_meta(Path(meta_dir) / f"{src}.json")
    return (production_meta_current(meta) and production_meta_current(parent)
            and VI.same_render_voice(meta, parent))


def ready_episode_ids(meta_dir: Path, assets, done) -> list[str]:
    """Sorted episode ids that have queue video + meta and are not yet published.

    Drops *_fixed / replaced ids whose base episode is already in published.json,
    so a leftover ep03_fixed cannot block ep04.
    Also drops withdrawn ids (ep10/ep11 were deleted from YouTube on purpose).
    """
    assets = set(assets)
    done = set(done)
    ready = []
    for m in meta_dir.glob("ep*.json"):
        epid = m.stem
        if f"{epid}.mp4" not in assets or epid in done or EN.is_withdrawn(epid):
            continue
        base = base_episode_id(epid)
        if not production_meta_current(Score.read_meta(m)):
            continue
        if has_publish_hold(meta_dir, base):
            continue
        if base != epid and (base in done or EN.is_withdrawn(base)):
            continue
        ready.append(epid)
    return sorted(ready)


def first_successful_publish(ready: list[str], attempt) -> str | None:
    """Call attempt(ep) for each candidate. attempt returns 'uploaded' or 'skipped'.

    If drama_publish skips (same title already on the channel), continue to the
    next ready episode instead of stopping.
    """
    last = None
    for ep in ready:
        last = ep
        result = attempt(ep)
        if result == "awaiting_drive":
            return None
        if result in ("uploaded", "scheduled"):
            return ep
        print(f"{ep} was not uploaded (duplicate title or already on the channel); trying next ready episode.")
    if last:
        print("No ready episode could be uploaded (all skipped as duplicates).")
    return None


def _mark_episode_log(pub) -> None:
    logf = A / "episodes_log.json"
    if not logf.exists():
        return
    log = json.loads(logf.read_text())
    withdrawn = EN.withdrawn_ids(pub=pub)
    live = {v["episode_id"]: v["url"] for v in pub.get("videos", [])
            if v.get("episode_id") not in withdrawn and v.get("video_id") and v.get("url")}
    for e in log.get("episodes", []):
        epid = e.get("id")
        if not epid:
            continue
        if epid in withdrawn:
            e["status"] = "withdrawn"
            e.pop("url", None)
            e.pop("public_episode", None)
        else:
            e["public_episode"] = EN.public_eps_number(epid, pub=pub)
            if epid in live:
                e["status"] = "published"
                e["url"] = live[epid]
    logf.write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n")


def drive_archive_check(ep, cfg, video=None):
    """Return a reason to hold a full episode, or None when its Drive receipt is fresh."""
    first = cfg.get("drive_archive_from_internal")
    if not first or EN.internal_eps_number(ep) < first:
        return None
    receipt = A / "drive_archive" / f"{ep}.json"
    try:
        data = json.loads(receipt.read_text())
        if data["folder_id"] != cfg["drive_archive_folder_id"]:
            return "Drive receipt points to another folder"
        archived = datetime.fromisoformat(data["archived_at"])
        if not archived.tzinfo:
            return "Drive receipt needs an archive time with a timezone"
        age = datetime.now(timezone.utc) - archived
        if age < timedelta(0) or age >= timedelta(days=7):
            return "Drive receipt is outside the seven-day review window"
        items = {"video": video, "metadata": A / "meta" / f"{ep}.json"}
        for label, path in items.items():
            entry = data[label]
            if not entry["drive_id"] or len(entry["sha256"]) != 64:
                return f"Drive receipt is missing the {label} file ID or SHA-256"
            if path is not None:
                with path.open("rb") as file:
                    if hashlib.file_digest(file, "sha256").hexdigest() != entry["sha256"]:
                        return f"Drive copy of the {label} does not match the release file"
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return "Drive backup is missing or its receipt is invalid"
    return None


def archive_review_package(ep, cfg, video, meta):
    if not cfg.get("drive_archive_from_internal") or EN.internal_eps_number(ep) < cfg["drive_archive_from_internal"]:
        return None
    if not all(os.environ.get(f"LOKI_GDRIVE_{part}") for part in ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN")):
        return drive_archive_check(ep, cfg, video) or "Drive review automation needs LOKI_GDRIVE OAuth"
    from release import archive, digest, session_for

    try:
        session, _ = session_for("LOKI_GDRIVE")
        folder = cfg["drive_archive_folder_id"]
        rows = {
            label: archive(session, path, mime, folder, review=True)
            for label, path, mime in (("video", video, "video/mp4"), ("metadata", meta, "application/json"))
        }
        timestamp = max(datetime.fromisoformat(row["createdTime"].replace("Z", "+00:00")) for row in rows.values())
        if datetime.now(timezone.utc) - timestamp < timedelta(hours=2):
            return "Drive review package is still in its two-hour review window"
        receipt = {
            "folder_id": folder, "archived_at": timestamp.isoformat(),
            "video": {"drive_id": rows["video"]["id"], "sha256": digest(video, "sha256")},
            "metadata": {"drive_id": rows["metadata"]["id"], "sha256": digest(meta, "sha256")},
        }
        path = A / "drive_archive" / f"{ep}.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(receipt, indent=2) + "\n")
        return drive_archive_check(ep, cfg, video)
    except (Exception, SystemExit) as exc:
        return f"Drive review archive failed ({type(exc).__name__})"


def media_seconds(video: Path) -> float:
    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
        text=True,
    )
    return float(raw.strip())


def attempt_upload(ep, assets, w, publish_main=None, *, publish_at=None) -> str:
    """Download the queue asset and call drama_publish. Return 'uploaded' or 'skipped'."""
    import drama_publish
    if publish_main is None:
        publish_main = drama_publish.main
    if f"{ep}.mp4" not in assets:
        raise SystemExit(f"{ep}.mp4 not found in release {QUEUE_TAG}")
    pats = ["-p", f"{ep}.mp4"] + (["-p", f"{ep}_thumb.png"] if f"{ep}_thumb.png" in assets else [])
    gh("release", "download", QUEUE_TAG, *pats, "-D", str(w), "--clobber")
    video = w / f"{ep}.mp4"
    if not production_meta_current(Score.read_meta(A / "meta" / f"{ep}.json"), video):
        record_publish_hold(ep, w / "__missing_score_report.json")
        raise SystemExit(f"{ep}: queue video lacks current score and locked voice proof; not uploading.")
    # t790u: vision reviewer after satpam, before every upload (including scheduled GHA slots)
    try:
        cfg = json.loads((A / "config.json").read_text())
    except Exception:
        cfg = {}
    minimum = float(cfg.get("episode_min_seconds", 0))
    if minimum:
        duration = media_seconds(video)
        if duration < minimum:
            raise SystemExit(f"{ep}: durasi {duration:.1f}s kurang dari {minimum:g}s; tunggu render naskah revisi.")
    if cfg.get("review_enabled", True):
        import drama_auto_review as RV
        marks = None
        if f"{ep}_marks.json" in assets:   # spoken-line timeline -> speaker-aware frame sampling
            try:
                gh("release", "download", QUEUE_TAG, "-p", f"{ep}_marks.json", "-D", str(w), "--clobber")
                marks = json.loads((w / f"{ep}_marks.json").read_text())
            except (SystemExit, Exception) as e:  # noqa
                print("marks download skipped:", type(e).__name__)
        gate = RV.gate_upload(ep, video, cfg, marks=marks, log=print)
        if gate == "defer":
            RV._alert(f"Peninjau video menunda {ep}",
                      "API peninjau video sedang down/kuota. Episode TIDAK di-upload buta; slot ini ditunda.", cfg)
            raise SystemExit(f"vision reviewer unavailable for {ep}; not uploading blind")
        if gate == "block":
            record_publish_hold(ep, video.with_name(f"{video.stem}_review.json"))
            RV._alert(f"Peninjau video menahan {ep}",
                      "Peninjau AI menolak episode ini setelah satpam. Tidak di-upload. Cek file *_review.json.", cfg)
            raise SystemExit(f"vision reviewer blocked {ep}; not uploading")
    meta = A / "meta" / f"{ep}.json"
    archive_issue = archive_review_package(ep, cfg, video, meta)
    if archive_issue:
        print(f"{ep}: {archive_issue}; holding public release.")
        return "awaiting_drive"
    args = ["--video", str(video), "--meta", str(meta)]
    if publish_at:
        args += ["--publish-at", publish_at.isoformat()]
    if (w / f"{ep}_thumb.png").exists():
        args += ["--thumb", str(w / f"{ep}_thumb.png")]
    pub_path = A / "published.json"
    before = set()
    if pub_path.exists():
        before = {v["episode_id"] for v in json.loads(pub_path.read_text()).get("videos", [])}
    rc = publish_main(args)
    pub = json.loads(pub_path.read_text()) if pub_path.exists() else {"videos": []}
    after = {v["episode_id"] for v in pub.get("videos", [])}
    if ep in after - before:
        _mark_episode_log(pub)
        return "uploaded"
    if any(v["episode_id"] == ep for v in pub.get("scheduled", [])):
        return "scheduled"
    skipped = getattr(drama_publish, "SKIPPED_DUPLICATE", 10)
    if rc in (0, skipped):
        return "skipped"
    raise SystemExit(f"drama_publish failed for {ep} (exit {rc})")


def _slot_gated(ev: str) -> bool:
    """True for cron runs and for the main-branch scheduler kick (GATED=true).
    Manual workflow_dispatch with a specific episode id stays immediate."""
    if ev == "schedule":
        return True
    return os.environ.get("GATED", "").strip().lower() in ("1", "true", "yes")


def gh(*args, check=True) -> str:
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"gh {' '.join(args[:2])} failed: {r.stderr[:300]}")
    return r.stdout


def _prepare_short_from_today(cfg,pub,w,today,want,assets):
    """Create a Short only AFTER the full has a verified current public ledger row.
    Zero TTS, no older source, no wrong-version replacement. If evidence is missing hold.
    """
    from drama_auto_produce import make_episode_short
    rows=[v for v in pub.get("videos",[]) if re.fullmatch(r"ep[0-9]+",str(v.get("episode_id","")))
          and str(v.get("published_wita","")).startswith(today) and v.get("video_id") and v.get("url")]
    if len(rows)!=1:return None
    source=rows[0]["episode_id"];sid="short_"+source
    if want.startswith("short_") and want!=sid:return None
    if any(v.get("episode_id")==sid for v in pub.get("videos",[])):return None
    if has_publish_hold(A/"meta",source) or bayu_followup_release_hold(cfg,pub,sid):return None
    full=w/f"{source}.mp4";marks=w/f"{source}_marks.json";script=A/"episodes"/f"{source}.json"
    if full.name not in assets or marks.name not in assets or not script.is_file():return None
    parent=Score.read_meta(A/"meta"/f"{source}.json")
    if not production_meta_current(parent):return None
    gh("release","download",QUEUE_TAG,"-p",full.name,"-p",marks.name,"-D",str(w),"--clobber")
    if not production_meta_current(parent,full):return None
    proof={k:parent[k] for k in ("voice_identity_policy","voice_contract_sha256","voice_takes_sha256","voice_identity_lines") if k in parent}
    sp=make_episode_short(source,source,json.loads(script.read_text()),EN.public_eps_number(source,cfg=cfg,pub=pub),
                          cfg,full,marks,True,proof)
    if not sp:return None
    gh("release","upload",QUEUE_TAG,str(sp),"--clobber")
    return sid


def publish_short(cfg, pub, want, ev, today, w) -> int:
    """Upload the oldest ready Short whose source episode is already public (one per WITA day, from the short slot on)."""
    import drama_publish
    n_short = sum(1 for v in pub["videos"] if str(v.get("episode_id", "")).startswith("short_")
                  and v.get("published_wita", "").startswith(today))
    explicit = want == "short" or want.startswith("short_")
    if n_short >= int(cfg.get("shorts_per_day", 2)):
        return 0
    if _slot_gated(ev):
        now = datetime.now(WITA)
        sl = tuple(int(x) for x in str(cfg.get("short_slot_wita", "18:00")).split(":"))
        # Window until short_window_end_wita (default 21:00): catch-ups after the slot still work;
        # late kicks cannot post the next day's Short early. t871u: Bayu 06:30-12:00 WITA.
        end = tuple(int(x) for x in str(cfg.get("short_window_end_wita", "21:00")).split(":"))
        if ((now.hour, now.minute) < sl or (now.hour, now.minute) >= end
                or n_short >= int(cfg.get("shorts_per_day", 1))):
            return 0
    done = {v["episode_id"] for v in pub["videos"]}
    urls = {v["episode_id"]: v["url"] for v in pub["videos"]}
    assets = {a["name"] for a in json.loads(gh("release", "view", QUEUE_TAG, "--json", "assets") or "{}").get("assets", [])}
    cands = sorted(m.stem for m in (A / "meta").glob("short_ep*.json")
                   if f"{m.stem}.mp4" in assets and m.stem not in done and not EN.is_withdrawn(m.stem)
                   and short_meta_current(m.stem, Score.read_meta(m), A / "meta"))
    if want.startswith("short_"):
        cands = [c for c in cands if c == want]
    cands = [c for c in cands if json.loads((A / "meta" / f"{c}.json").read_text()).get("source_episode") in urls]
    kept = []
    for c in cands:
        hold = bayu_followup_release_hold(cfg, pub, c)
        if hold:
            print(hold)
        else:
            kept.append(c)
    cands = kept
    if cfg.get("short_same_day") or (_slot_gated(ev) and not (want == "short" or want.startswith("short_"))):
        pub_day = {v["episode_id"]: str(v.get("published_wita", ""))[:10] for v in pub["videos"]}
        held = []
        kept = []
        for c in cands:
            src = json.loads((A / "meta" / f"{c}.json").read_text()).get("source_episode")
            if pub_day.get(src, "") == today:
                held.append(c)
            else:
                kept.append(c)
        if cfg.get("short_same_day"):
            # t871u: the Short is cut from TODAY's episode and goes out 30 min after it (links to the full episode).
            if kept:
                print(f"Short(s) {kept} skipped: only the Short of today's episode goes out at the Short slot.")
            cands = held
        else:
            if held:
                print(f"Holding Short(s) {held} until tomorrow: source episode published today ({today}).")
            cands = kept
    if not cands:
        sid=_prepare_short_from_today(cfg,pub,w,today,want,assets)
        if sid:cands=[sid]
        else:
            print("No Short from today's verified full with a complete climax; holding.")
            return 0
    sid = cands[0]
    meta = json.loads((A / "meta" / f"{sid}.json").read_text())
    if not short_meta_current(sid, meta, A / "meta"):
        raise SystemExit(f"{sid}: source voice proof changed; not uploading.")
    meta["description"] = meta["description"].replace("{FULL_URL}", urls[meta["source_episode"]])
    short_video = w / f"{sid}.mp4"
    gh("release", "download", QUEUE_TAG, "-p", f"{sid}.mp4", "-D", str(w), "--clobber")
    if ((meta.get('window') or {}).get('selection') != 'complete-climax-reaction-v2'
            or (meta.get('window') or {}).get('layout') != 'safe-rows-v1'
            or not production_meta_current(meta, short_video)
            or not 7.9 <= media_seconds(short_video) <= 59.2):
        # Recut only from the verified, current full, never from a piano-bearing master.
        from drama_auto_short import make_short
        source = meta["source_episode"]
        full = w / f"{source}.mp4"
        marks = w / f"{source}_marks.json"
        script = json.loads((A / "episodes" / f"{source}.json").read_text())
        gh("release", "download", QUEUE_TAG, "-p", full.name, "-p", marks.name, "-D", str(w), "--clobber")
        if not production_meta_current(Score.read_meta(A / "meta" / f"{source}.json"), full):
            raise SystemExit(f"{sid}: no verified current full for Short recut; not uploading.")
        meta["window"] = make_short(script, EN.public_eps_number(source, cfg=cfg, pub=pub),
                                    full, marks, short_video)
        if not 7.9 <= media_seconds(short_video) <= 59.2:
            raise SystemExit(f"{sid}: potongan klimaks tidak sesuai durasi aman.")
        meta.update(Score.stamp(short_video))
    mp = w / f"{sid}.meta.json"
    mp.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    print(f"Publishing Short {sid} (source {meta['source_episode']})")
    return drama_publish.main(["--video", str(w / f"{sid}.mp4"), "--meta", str(mp)])


def replace_live(cfg, pub, epid, asset_name, ev) -> int:
    """Delete the live YouTube video for epid and upload asset_name from the queue in its place.

    Used to swap a broken published episode (e.g. ep03) with a verified ep03_fixed.mp4.
    Keeps episode_id so the next unpublished episode (Ep.4) still goes out at its slot.
    """
    import drama_audio_qa as QA
    import drama_publish
    recs = [v for v in pub["videos"] if v.get("episode_id") == epid]
    if not recs:
        raise SystemExit(f"replace: {epid} is not in published.json")
    rec = recs[-1]
    old_id = rec.get("video_id") or ""
    # The owner removed this specific video. Never delete anything on this route.
    bayu21 = epid == "ep23"
    if bayu21:
        if old_id != "NTg7xzqUY2o" or len(recs) != 1 or asset_name != "ep23_fixed.mp4":
            raise SystemExit("Bayu 21 replacement: unexpected original or candidate; no upload")
        if any(v.get("episode_id") == epid for v in pub.get("scheduled", [])):
            raise SystemExit("Bayu 21 replacement: a publication is already pending")
    w = ROOT / "drama_out" / "publish"
    w.mkdir(parents=True, exist_ok=True)
    assets = {a["name"] for a in json.loads(gh("release", "view", QUEUE_TAG, "--json", "assets") or "{}").get("assets", [])}
    if asset_name not in assets:
        raise SystemExit(f"replace: {asset_name} is not in release {QUEUE_TAG}")
    gh("release", "download", QUEUE_TAG, "-p", asset_name, "-D", str(w), "--clobber")
    video = w / asset_name
    if not video.exists():
        raise SystemExit(f"replace: failed to download {asset_name}")
    asset_meta = Score.read_meta(A / "meta" / f"{Path(asset_name).stem}.json")
    if not production_meta_current(asset_meta, video):
        raise SystemExit(f"replace: {asset_name} does not match the verified no-legacy-score render.")
    gaps = QA.silence_scan(video, min_gap=QA.SILENCE_MAX_GAP)
    if gaps:
        raise SystemExit("replace: refusing to upload, silence/hiss gaps >3s: " + QA.format_gaps(gaps))
    print(f"replace scan OK: no silence/hiss gap >{QA.SILENCE_MAX_GAP}s in {asset_name}")
    meta_path = A / "meta" / f"{epid}.json"
    if not meta_path.exists():
        raise SystemExit(f"replace: missing {meta_path}")
    tok = drama_publish.access_token()
    ch = drama_publish.channel_guard(tok, cfg["channel_id"])
    print("Channel guard OK:", ch.get("id"), ch.get("snippet", {}).get("title"))
    if bayu21:
        if drama_publish.video_exists(tok, old_id):
            raise SystemExit("Bayu 21 replacement: original still exists; nothing was deleted")
        if cfg.get("privacy", "public") != "public" or not cfg.get("review_enabled", True):
            raise SystemExit("Bayu 21 replacement: public destination and independent QA required")
        if media_seconds(video) < max(300, float(cfg.get("episode_min_seconds", 0))):
            raise SystemExit("Bayu 21 replacement: duration below minimum")
        marks_name = "ep23_fixed_marks.json"
        if marks_name not in assets:
            raise SystemExit("Bayu 21 replacement: missing checked timeline")
        gh("release", "download", QUEUE_TAG, "-p", marks_name, "-D", str(w), "--clobber")
        marks = json.loads((w / marks_name).read_text())
        if not marks:
            raise SystemExit("Bayu 21 replacement: empty timeline")
        episode = json.loads((A / "episodes" / "ep23.json").read_text())
        import drama_auto_review as RV
        if RV.gate_upload("ep23_fixed", video, cfg, ep=episode, marks=marks, log=print) != "ok":
            raise SystemExit("Bayu 21 replacement: independent visual QA did not pass")
    elif old_id:
        if drama_publish.video_exists(tok, old_id):
            print(f"Deleting live {epid} {old_id} ...")
            drama_publish.delete_video(tok, old_id)
        else:
            print(f"Live {old_id} already gone")
        if drama_publish.video_exists(tok, old_id):
            raise SystemExit(f"delete did not take: {old_id} still exists")
        print(f"Confirmed gone: {old_id}")
    privacy = cfg.get("privacy", "public")
    new_id = drama_publish.upload(tok, video, json.loads(meta_path.read_text()), privacy)
    url = f"https://youtu.be/{new_id}"
    print(f"UPLOADED {url}")
    if bayu21:
        # Keep the prior ledger until YouTube verifies the distinct public ID.
        st, payload, _ = drama_publish.http(
            "GET", f"https://www.googleapis.com/youtube/v3/videos?part=snippet,status&id={new_id}", tok)
        items = (payload or {}).get("items", []) if st == 200 else []
        if (new_id == old_id or len(items) != 1 or items[0].get("id") != new_id
                or items[0].get("snippet", {}).get("channelId") != cfg["channel_id"]
                or items[0].get("status", {}).get("privacyStatus") != "public"):
            raise SystemExit(f"Bayu 21 upload returned {new_id}; verify it before any further upload")
    now = datetime.now(WITA).strftime("%Y-%m-%d %H:%M")
    rec["video_id"] = new_id
    rec["url"] = url
    rec["published_wita"] = now
    rec["replaced_from"] = old_id
    rec["asset"] = asset_name
    # write published.json
    PUB = A / "published.json"
    PUB.write_text(json.dumps(pub, indent=2, ensure_ascii=False) + "\n")
    logf = A / "episodes_log.json"
    if logf.exists():
        log = json.loads(logf.read_text())
        for e in log.get("episodes", []):
            if e.get("id") == epid:
                e["status"] = "published"
                e["url"] = url
        logf.write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n")
    # thumbs may 403; try but don't fail the replace
    thumb = f"{Path(asset_name).stem}_thumb.png"
    if thumb in assets:
        try:
            gh("release", "download", QUEUE_TAG, "-p", thumb, "-D", str(w), "--clobber")
            tp = w / thumb
            if tp.exists():
                st, js, _ = drama_publish.http(
                    "POST", f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={new_id}",
                    tok, raw=tp.read_bytes(),
                    headers={"Content-Type": "image/png"})
                print(f"thumbnail: HTTP {st}")
                rec["thumbnail"] = "ok" if st in (200, 201) else f"HTTP {st}"
        except Exception as e:  # noqa
            print("thumbnail skipped:", type(e).__name__)
    PUB.write_text(json.dumps(pub, indent=2, ensure_ascii=False) + "\n")
    print(f"published.json updated: {epid} -> {url} (Ep.4 slot unchanged)")
    return 0


def start_after_hold(cfg, now=None, fetch=None):
    """Series overlay ordering (Kisah Nicol starts only after Bayu's hospital ep21 airs).
    cfg["start_after"] = {"repo": "kikiehhh/bayu-projek", "episode": "ep21", "lead_hours": 6}
    Returns a hold message, or "" when uploads may proceed. Fails closed (holds) when the other repo's
    published.json cannot be read. Once this series has published anything (except cfg start_after.exempt ids and Shorts) the gate is skipped."""
    sa = cfg.get("start_after") or {}
    if not sa.get("repo") or not sa.get("episode"):
        return ""
    try:
        own = json.loads((A / "published.json").read_text()) if (A / "published.json").exists() else {}
        exempt = set(sa.get("exempt") or [])  # e.g. a one-off early release (Nicol Eps 1, t886u)
        mine = [v for v in (own.get("videos") or []) + (own.get("scheduled") or [])
                if v.get("episode_id") not in exempt and not str(v.get("episode_id", "")).startswith("short_")]
        if mine:
            return ""
    except Exception:  # noqa
        pass
    now = now or datetime.now(WITA)
    try:
        if fetch is None:
            import urllib.request
            url = f"https://raw.githubusercontent.com/{sa['repo']}/main/drama_auto/published.json"
            with urllib.request.urlopen(url, timeout=30) as r:
                other = json.loads(r.read().decode())
        else:
            other = fetch()
    except Exception as e:  # noqa
        return f"start_after: cannot read {sa['repo']} published.json ({type(e).__name__}) -> hold"
    rows = [v for v in (other.get("videos") or []) + (other.get("scheduled") or []) if v.get("episode_id") == sa["episode"]]
    if not rows:
        return f"start_after: {sa['repo']} {sa['episode']} not uploaded yet -> hold (series starts after it airs)"
    try:
        t = datetime.strptime(rows[0]["published_wita"], "%Y-%m-%d %H:%M").replace(tzinfo=WITA)
    except Exception:  # noqa
        return f"start_after: {sa['episode']} air time unknown -> hold"
    if t > now + timedelta(hours=float(sa.get("lead_hours", 6))):
        return f"start_after: {sa['episode']} airs {t:%Y-%m-%d %H:%M} WITA -> hold until then"
    return ""


def crossover_release_hold(cfg, episode, fetch=None, now=None):
    """Nicol can render early; its public cut follows the matching public Bayu cut."""
    ordering = cfg.get("crossover_release_after") or {}
    if episode not in ordering:
        return ""
    counterpart = ordering[episode]
    expected = {f"ep{i:02d}": f"ep{i+17:02d}" for i in range(5, 10)}
    if expected.get(episode) != counterpart:
        return "Crossover held: invalid paired episode"
    if fetch is None:
        def fetch():
            import urllib.request
            url = "https://raw.githubusercontent.com/kikiehhh/bayu-projek/main/drama_auto/published.json"
            with urllib.request.urlopen(url, timeout=20) as response:
                return json.load(response)
    now = now or datetime.now(WITA)
    try:
        rows = fetch().get("videos", [])
        for row in rows:
            if (row.get("episode_id") != counterpart or row.get("privacy", "public") != "public"
                    or row.get("privacy_status", "public") != "public"
                    or not re.fullmatch(r"[A-Za-z0-9_-]{11}", str(row.get("video_id", "")))):
                continue
            t = datetime.fromisoformat(row["published_wita"])
            if t.tzinfo is None:
                t = t.replace(tzinfo=WITA)
            if t <= now:
                return ""
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return "Crossover held: could not verify the corresponding public Bayu upload"
    return f"Crossover held: waiting for public Bayu {counterpart}"


def bayu_followup_release_hold(cfg, pub, episode, fetch=None, now=None):
    """Keep Bayu 22 and its Short behind the verified Bayu 21 replacement."""
    if (cfg.get("repo") != "kikiehhh/bayu-projek"
            or EN.base_episode_id(episode.removeprefix("short_")) != "ep24"):
        return ""
    hold = "Bayu 22 held: waiting for the verified public Bayu 21 replacement"
    old_id = "NTg7xzqUY2o"
    try:
        rows = [row for row in pub.get("videos", []) if row.get("episode_id") == "ep23"]
        if len(rows) != 1:
            return hold
        row = rows[0]
        vid = str(row.get("video_id", ""))
        if (vid == old_id or not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid)
                or row.get("replaced_from") != old_id or row.get("asset") != "ep23_fixed.mp4"
                or row.get("privacy", "public") != "public"
                or row.get("privacy_status", "public") != "public"):
            return hold
        when = datetime.fromisoformat(row["published_wita"])
        if when.tzinfo is None:
            when = when.replace(tzinfo=WITA)
        if when > (now or datetime.now(WITA)):
            return hold
        if fetch is None:
            def fetch(video_id):
                import drama_publish
                tok = drama_publish.access_token()
                st, payload, _ = drama_publish.http(
                    "GET", f"https://www.googleapis.com/youtube/v3/videos?part=snippet,status&id={video_id}", tok)
                return (payload or {}).get("items", []) if st == 200 else []
        items = fetch(vid)
        if len(items) == 1 and items[0].get("id") == vid:
            status = items[0].get("status", {})
            if (items[0].get("snippet", {}).get("channelId") == cfg["channel_id"]
                    and status.get("privacyStatus") == "public"
                    and status.get("uploadStatus") == "processed"):
                return ""
    except (Exception, SystemExit):
        return hold
    return hold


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
    hold = start_after_hold(cfg)
    if hold:
        print(hold); return 0
    repl = os.environ.get("REPLACE", "").strip()
    if repl:
        asset = os.environ.get("REPLACE_ASSET", "").strip() or f"{repl}_fixed.mp4"
        return replace_live(cfg, pub, repl, asset, ev)
    want_fixed = os.environ.get("EPISODE", "").strip()
    if want_fixed.endswith("_fixed"):
        base_ep = want_fixed[:-len("_fixed")]
        if any(v.get("episode_id") == base_ep for v in pub["videos"]):
            return replace_live(cfg, pub, base_ep, f"{base_ep}_fixed.mp4", ev)
    import drama_publish
    count_before = len(pub["videos"])
    pub = drama_publish.reconcile_scheduled(pub)
    if len(pub["videos"]) > count_before:
        _mark_episode_log(pub)
    n_today = sum(1 for row in pub["videos"] if row.get("published_wita", "").startswith(today)
                  and not row["episode_id"].startswith("short_"))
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
    if want == "short" or want.startswith("short_") or ev == "schedule" or _slot_gated(ev):
        try:
            rc_short = publish_short(cfg, pub, want, ev, today, w)
        except (SystemExit, Exception) as e:  # noqa  (a Short problem must never block the episode upload)
            print("short publish problem:", type(e).__name__, e)
            rc_short = 1
        if want == "short" or want.startswith("short_"):
            return rc_short
        pub = json.loads((A / "published.json").read_text())
    done = {v["episode_id"] for v in pub["videos"]}
    explicit_ep = bool(want) and not want.startswith("short")
    after_production = os.environ.get("AFTER_PRODUCTION", "").lower() == "true"
    if after_production and not explicit_ep and n_today >= int(cfg.get("episodes_per_day", 2)):
        print("Daily episode limit reached. Ready episodes remain queued.")
        return rc_short
    publish_at = None
    if _slot_gated(ev) and not explicit_ep:
        now = datetime.now(WITA)
        times = cfg.get("publish_slots_wita") or ["06:00", "18:00"]
        limit = min(len(times), int(cfg.get("episodes_per_day", 2)))
        slots = []
        for offset in (0, 1):
            day = now + timedelta(days=offset)
            for slot in times[:limit]:
                hour, minute = map(int, slot.split(":"))
                slots.append(day.replace(hour=hour, minute=minute, second=0, microsecond=0))
        next_slot = slots[min(n_today, limit)]
        if pub.get("scheduled") or now < next_slot - timedelta(hours=5):
            print(f"Bayu: menunggu jendela unggah untuk {next_slot.isoformat()}.")
            return rc_short
        if next_slot > now:
            publish_at = next_slot
    assets = {a["name"] for a in json.loads(gh("release", "view", QUEUE_TAG, "--json", "assets") or "{}").get("assets", [])}
    ep = os.environ.get("EPISODE", "").strip()
    if ep.startswith("short"):
        ep = ""
    priority = EN.next_full_episode(pub, cfg)
    if ep and ep != priority:
        if ep in done:
            print(f"{ep} already published.")
            return 0
        print(f"{ep}: waiting for full episode {priority} to publish first.")
        return 0
    ready = [item for item in ready_episode_ids(A / "meta", assets, done)
             if EN.base_episode_id(item) == priority]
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
    hold = bayu_followup_release_hold(cfg, pub, priority) or crossover_release_hold(cfg, priority)
    if hold:
        print(hold)
        return 0
    first_successful_publish(ready, lambda e: attempt_upload(e, assets, w, publish_at=publish_at))
    return 0


if __name__ == "__main__":
    sys.exit(main())


