"""Manual Bayu review-only production. Never stage media in GitHub."""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

APPROVED_FOLDER = "1lgmWz40_Qx2g_0JT2tcohXvX7_A4Kaaz"
OAUTH = ("LOKI_GDRIVE_CLIENT_ID", "LOKI_GDRIVE_CLIENT_SECRET", "LOKI_GDRIVE_REFRESH_TOKEN")
GEMINI = ("GEMINI_API_KEY", *(f"GEMINI_API_KEY_{i}" for i in range(1, 13)))
DRIVE = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"


def require_inputs(folder, cfg, env):
    if folder != APPROVED_FOLDER or cfg.get("drive_archive_folder_id") != folder:
        raise RuntimeError("Bayu Drive review destination not verified")
    if not all(env.get(n, "").strip() for n in OAUTH):
        raise RuntimeError("Drive OAuth secrets are not configured in the review runner")
    require_qa_inputs(cfg, env)


def require_qa_inputs(cfg, env):
    if not any(env.get(n, "").strip() for n in GEMINI):
        raise RuntimeError("Gemini TTS/QA secrets are not configured in the review runner")
    for field in ("enabled", "producer_enabled", "producer_judge", "producer_vision", "review_enabled"):
        if cfg.get(field) is not True:
            raise RuntimeError(f"Required production/QA setting is not enabled: {field}")


def verify_folder(session, folder):
    reply = session.get(f"{DRIVE}/{folder}", params={
        "fields": "id,name,mimeType,trashed,capabilities(canAddChildren)",
        "supportsAllDrives": "true",
    }, timeout=30)
    reply.raise_for_status()
    f = reply.json()
    if (f.get("id") != folder or f.get("name") != "Pararel Story" or f.get("trashed")
            or f.get("mimeType") != "application/vnd.google-apps.folder"
            or f.get("capabilities", {}).get("canAddChildren") is not True):
        raise RuntimeError("Drive folder identity or write access could not be verified")


def verify_short(short):
    info = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                           "-of", "json", str(short)], check=True, capture_output=True)
    meta = json.loads(info.stdout)
    streams = meta["streams"]
    videos = [s for s in streams if s["codec_type"] == "video"]
    audio = [s for s in streams if s["codec_type"] == "audio"]
    dur = float(meta["format"]["duration"])
    if (len(videos) != 1 or len(audio) != 1 or not 57 <= dur <= 63.1
            or videos[0]["width"] * 16 != videos[0]["height"] * 9):
        raise RuntimeError("Short did not pass stream, duration and portrait checks")
    subprocess.run(["ffmpeg", "-xerror", "-v", "error", "-i", str(short),
                    "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"],
                   check=True, capture_output=True)


def voice_review_proof(full_meta, short_meta):
    import drama_voice_identity as voice

    if not voice.same_render_voice(short_meta, full_meta):
        raise RuntimeError("Full and Short do not have the same verified cast-voice proof")
    fields = ("voice_identity_policy", "voice_contract_sha256", "voice_takes_sha256", "voice_identity_lines")
    return {name: full_meta[name] for name in fields}


def verify_pair(epid, qa, score, meta_dir, full, short):
    if (qa.get("episode") != epid or qa.get("source") != epid or qa.get("ok") is not True
            or qa.get("satpam", {}).get("ok") is not True
            or qa.get("producer", {}).get("verdict") != "ACCEPT"
            or qa.get("review", {}).get("ok") is not True
            or qa.get("review", {}).get("status") != "ok"):
        raise RuntimeError("Full film did not pass all production gates")
    if qa.get("review", {}).get("issues") is None:
        raise RuntimeError("Full vision review evidence missing")
    full_meta = score.read_meta(meta_dir / f"{epid}.json")
    short_meta = score.read_meta(meta_dir / f"short_{epid}.json")
    if (score.SCORE_POLICY != "lorong-nada-gesek-horror-only-v3"
            or full_meta.get("episode_id") != epid or short_meta.get("source_episode") != epid
            or not score.current(full_meta, full) or not score.current(short_meta, short)):
        raise RuntimeError("Matching full/Short assets or approved score provenance missing")
    voice_review_proof(full_meta, short_meta)
    verify_short(short)
    return (full_meta["score_media_sha256"][:12], short_meta["score_media_sha256"][:12])


def upload_verified(session, path, name, folder):
    with path.open("rb") as local:
        checksum = hashlib.file_digest(local, "md5").hexdigest()  # Drive's binary integrity field
    size = str(path.stat().st_size)
    fields = "id,name,parents,size,md5Checksum,trashed"
    query = session.get(DRIVE, params={
        "q": f"'{folder}' in parents and trashed = false and name = '{name}'",
        "fields": f"files({fields}),nextPageToken", "supportsAllDrives": "true",
        "includeItemsFromAllDrives": "true",
    }, timeout=60)
    query.raise_for_status()
    candidates = query.json()
    matches = candidates.get("files", [])
    if len(matches) > 1 or candidates.get("nextPageToken"):
        raise RuntimeError("Ambiguous existing review copy; not overwriting")
    if matches:
        saved = matches[0]
    else:
        start = session.post(UPLOAD, params={
            "uploadType": "resumable", "supportsAllDrives": "true", "fields": fields,
        }, json={"name": name, "parents": [folder], "mimeType": "video/mp4"},
          headers={"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": size},
          timeout=60)
        start.raise_for_status()
        location = start.headers["Location"]
        from urllib.parse import urlsplit
        url = urlsplit(location)
        if (url.scheme != "https" or url.hostname != "www.googleapis.com"
                or not url.path.startswith("/upload/drive/v3/")):
            raise RuntimeError("Unexpected Drive upload endpoint")
        with path.open("rb") as local:
            result = session.put(location, data=local, headers={"Content-Type": "video/mp4"}, timeout=1800)
        result.raise_for_status()
        saved = result.json()
    if (saved.get("parents") != [folder] or saved.get("name") != name
            or saved.get("size") != size or saved.get("md5Checksum") != checksum
            or saved.get("trashed") or not saved.get("id")):
        raise RuntimeError("Uploaded Bayu review copy failed Drive integrity readback")


def production_context(epid, env):
    if not re.fullmatch(r"ep[0-9]{2,4}", epid):
        raise RuntimeError("Invalid Bayu internal episode ID")
    root = Path(__file__).resolve().parent
    cfg = json.loads((root / "drama_auto/config.json").read_text())
    require_qa_inputs(cfg, env)
    script = root / "drama_auto" / "episodes" / f"{epid}.json"
    if not script.is_file():
        raise RuntimeError("No reviewed Bayu source script for this episode")
    return cfg, script


class ReserveScriptHold(RuntimeError):
    """Deterministic script checks stopped production before any TTS requests."""


def check_reserve_script(epid, ep, roster, cfg):
    """Dry-run the deterministic staging and script checks already used after TTS."""
    import drama_auto_writer as writer
    import drama_satpam as satpam

    candidate = deepcopy(ep)
    names = {cid: row["name"] for cid, row in roster.items()}
    if cfg.get("producer_enabled", True):
        import drama_expr
        import drama_producer

        drama_expr.infer_episode(candidate)
        actions = drama_producer.review_actions(candidate)
        if actions["missing"]:
            drama_producer.fix_actions(candidate, actions, log=lambda *args: None)
    try:
        import drama_world

        places = {p["id"]: p["name"] for p in drama_world.bible().get("places", [])}
    except (OSError, ValueError, ImportError, KeyError):
        places = {}
    satpam.auto_fix(candidate, names, places)
    return satpam.check_script(candidate, names) + writer.phrase_gate(dict(candidate, id=epid))


def produce_review_pair(epid, cfg, script):
    """Full online QA, always with public release disabled."""
    import drama_auto_produce as produce
    from tools import drama_score_policy as score
    ledger = produce.jload(produce.A / "published.json", {"videos": []})
    if any(v.get("episode_id") == epid for v in ledger.get("videos", [])):
        raise RuntimeError("Already-published Bayu episode is not a new reserve")
    from drama_soundscape import APPROVED_MP3, APPROVED_SHA256
    if hashlib.sha256(APPROVED_MP3.read_bytes()).hexdigest() != APPROVED_SHA256:
        raise RuntimeError("Approved Bayu score master missing or altered")
    ep = json.loads(script.read_text())
    roster = {c["id"]: c for c in produce.jload(produce.A / "roster.json")["cast"]}
    # Fail closed: only fresh outputs in a clean checkout, never a prior draft or queue asset.
    if produce.OUT.exists():
        raise RuntimeError("Review runner must start in a clean checkout")
    script_problems = check_reserve_script(epid, ep, roster, cfg)
    if script_problems:
        raise ReserveScriptHold(f"{epid}: {len(script_problems)} deterministic script issue(s) before TTS "
                                f"(no render started): {script_problems[:4]}")
    missing, _, _ = produce.voices_stage(
        epid, ep, roster, cfg, int(cfg.get("tts_max_requests_per_run", 18)))
    if missing:
        raise RuntimeError("Authentic voice takes incomplete; nothing copied")
    qa = produce.finish_episode(epid, int(epid[2:]), ep, roster, cfg, offline=False,
                                make_short=True, require_short=True, queue_release=False)
    full = produce.OUT / f"{epid}.mp4"
    short = produce.OUT / f"short_{epid}.mp4"
    full_id, short_id = verify_pair(epid, qa, score, produce.A / "meta", full, short)
    return full, short, full_id, short_id


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    args = ap.parse_args()
    epid = args.episode
    cfg, script = production_context(epid, os.environ)
    folder = os.environ.get("BAYU_REVIEW_DRIVE_FOLDER", "")
    require_inputs(folder, cfg, os.environ)
    from tools.drive_review_copy import session as connect
    session, err = connect()
    if err or session is None:
        raise RuntimeError("Drive OAuth preflight did not authenticate")
    verify_folder(session, folder)
    full, short, full_id, short_id = produce_review_pair(epid, cfg, script)
    verify_folder(session, folder)
    # Copy only after BOTH files pass. Revision-specific names never overwrite user's existing videos.
    upload_verified(session, full, f"Bayu-{epid}-{full_id}.mp4", folder)
    upload_verified(session, short, f"Bayu-{epid}-Short-{short_id}.mp4", folder)
    print(f"Bayu review: {epid} full and Short verified in owner-approved Drive folder")


if __name__ == "__main__":
    main()

