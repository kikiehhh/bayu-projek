#!/usr/bin/env python3
"""Optional TikTok Content Posting API (direct post).

Skipped entirely when TIKTOK_* secrets are missing. A failure here must never
break a Facebook or YouTube post. Direct post often requires additional TikTok
app review; this module is ready for when credentials exist.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
INIT_URL = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
# Direct post (Content Posting API) — requires audited app + scopes.
DIRECT_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"
UA = "fbreels-poster-tt/1.0"

log = None  # optional hook from post_one
register_secret = None


def _log(level: str, msg: str) -> None:
    if log:
        log(level, msg)
    else:
        print(f"[{level}] {msg}", flush=True)


def _register(v: str | None) -> None:
    if v and register_secret:
        register_secret(v)


def load_tiktok_credentials() -> dict | None:
    key = (os.environ.get("TIKTOK_CLIENT_KEY") or os.environ.get("TIKTOK_CLIENT_ID") or "").strip()
    secret = (os.environ.get("TIKTOK_CLIENT_SECRET") or "").strip()
    refresh = (os.environ.get("TIKTOK_REFRESH_TOKEN") or "").strip()
    base = Path(__file__).resolve().parent / "secrets"
    tok_path = base / "tiktok_token.json"
    if (not key or not secret or not refresh) and tok_path.is_file():
        try:
            data = json.loads(tok_path.read_text(encoding="utf-8"))
            key = key or str(data.get("client_key") or data.get("client_id") or "").strip()
            secret = secret or str(data.get("client_secret") or "").strip()
            refresh = refresh or str(data.get("refresh_token") or "").strip()
        except (OSError, json.JSONDecodeError):
            pass
    _register(key)
    _register(secret)
    _register(refresh)
    if not (key and secret and refresh):
        return None
    return {"client_key": key, "client_secret": secret, "refresh_token": refresh}


MISSING = (
    "TikTok dilewati: TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET, dan "
    "TIKTOK_REFRESH_TOKEN belum diisi."
)


def publish_tiktok(video: Path, title: str) -> dict:
    """Best-effort direct post. Always returns a result dict; never raises."""
    try:
        creds = load_tiktok_credentials()
        if not creds:
            _log("INFO", MISSING)
            return {"ok": False, "skipped": True, "kind": "missing", "error": MISSING}
        if not video.is_file():
            return {"ok": False, "kind": "upload", "error": "File video TikTok tidak ada."}

        work = Path(tempfile.mkdtemp(prefix="tt_"))
        try:
            body = work / "tok.txt"
            form = (
                "client_key={}&client_secret={}&grant_type=refresh_token&refresh_token={}"
                .format(creds["client_key"], creds["client_secret"], creds["refresh_token"])
            )
            body.write_text(form, encoding="utf-8")
            body.chmod(0o600)
            proc = subprocess.run(
                [
                    "curl", "-sS", "-A", UA, "-X", "POST", TOKEN_URL,
                    "-H", "Content-Type: application/x-www-form-urlencoded",
                    "--data-binary", f"@{body}",
                ],
                capture_output=True, text=True, timeout=45,
            )
            try:
                data = json.loads(proc.stdout or "{}")
            except json.JSONDecodeError:
                data = {}
            # TikTok wraps some responses in {"data": {...}} or top-level.
            inner = data.get("data") if isinstance(data.get("data"), dict) else data
            access = str((inner or {}).get("access_token") or data.get("access_token") or "")
            _register(access)
            if not access:
                err = data.get("error") or data.get("error_description") or "token error"
                return {"ok": False, "kind": "auth", "error": f"Gagal refresh token TikTok: {err}"}

            size = video.stat().st_size
            init_payload = {
                "post_info": {
                    "title": (title or "Rahasia Dunia")[:150],
                    "privacy_level": "PUBLIC_TO_EVERYONE",
                    "disable_duet": False,
                    "disable_comment": False,
                    "disable_stitch": False,
                },
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": size,
                    "chunk_size": size,
                    "total_chunk_count": 1,
                },
            }
            init_file = work / "init.json"
            init_file.write_text(json.dumps(init_payload), encoding="utf-8")
            auth = work / "auth.hdr"
            auth.write_text(f"Authorization: Bearer {access}\nContent-Type: application/json; charset=UTF-8\n", encoding="utf-8")
            auth.chmod(0o600)
            init = subprocess.run(
                [
                    "curl", "-sS", "-A", UA, "-X", "POST", DIRECT_INIT_URL,
                    "-H", f"@{auth}",
                    "--data-binary", f"@{init_file}",
                ],
                capture_output=True, text=True, timeout=60,
            )
            try:
                idata = json.loads(init.stdout or "{}")
            except json.JSONDecodeError:
                idata = {}
            d = idata.get("data") if isinstance(idata.get("data"), dict) else idata
            upload_url = str((d or {}).get("upload_url") or "")
            publish_id = str((d or {}).get("publish_id") or "")
            if not upload_url:
                err = idata.get("error") or idata.get("message") or init.stdout[:200]
                return {
                    "ok": False,
                    "kind": "upload",
                    "error": f"Gagal init unggahan TikTok (mungkin aplikasi belum lolos review API): {err}",
                }
            put = subprocess.run(
                [
                    "curl", "-sS", "-A", UA, "-X", "PUT", upload_url,
                    "-H", "Content-Type: video/mp4",
                    "--data-binary", f"@{video}",
                ],
                capture_output=True, text=True, timeout=600,
            )
            if put.returncode != 0:
                return {"ok": False, "kind": "upload", "error": "Gagal mengunggah berkas ke TikTok."}
            _log("INFO", f"TikTok upload finished publish_id={publish_id or '?'}")
            return {"ok": True, "publish_id": publish_id, "platform": "tiktok"}
        finally:
            import shutil
            shutil.rmtree(work, ignore_errors=True)
    except Exception as exc:  # noqa: BLE001
        _log("WARN", f"TikTok skipped/failed: {type(exc).__name__}")
        return {"ok": False, "kind": "upload", "error": f"{type(exc).__name__}: {exc}"}
