#!/usr/bin/env python3
"""Optional Instagram Reels via the Instagram Graph API (Content Publishing).

Skipped unless IG_ENABLED is on and a page token can resolve a linked
instagram_business_account. A failure here must never break a Facebook,
YouTube, or TikTok post.

Upload prefers a public video_url (IG_VIDEO_URL, or a URL passed in) so
Instagram can fetch the file. If none is provided, the local file is sent
through the resumable rupload.facebook.com session. The container is polled
until status_code is FINISHED, then media_publish is called.

Do not run a live publish unless the caller explicitly asks; this module is
safe to import and to run with --check.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

GRAPH = "https://graph.facebook.com/v21.0"
UA = "fbreels-poster-ig/1.0"
DEFAULT_PAGE_ID = "1541912895665344"
POLL_DEADLINE_SEC = 15 * 60

log = None  # optional hook from post_one
register_secret = None
scrub = None


def _log(level: str, msg: str) -> None:
    text = _scrub(msg)
    if log:
        log(level, text)
    else:
        print(f"[{level}] {text}", flush=True)


def _register(v: str | None) -> None:
    if v and register_secret:
        register_secret(v)


def _scrub(text: str) -> str:
    if scrub:
        return scrub(str(text))
    return str(text)


def _truthy(name: str) -> bool:
    return (os.environ.get(name) or "").strip().lower() in {"1", "true", "yes", "on"}


def _base() -> Path:
    return Path(__file__).resolve().parent


def _secrets_dir() -> Path:
    return _base() / "secrets"


def ig_enabled() -> bool:
    return _truthy("IG_ENABLED")


def load_page_token() -> str:
    env_token = (os.environ.get("FB_PAGE_TOKEN") or "").strip()
    file_token = ""
    path = _secrets_dir() / "page_token"
    if path.is_file():
        file_token = path.read_text(encoding="utf-8").strip()
    in_actions = (os.environ.get("GITHUB_ACTIONS") or "").lower() == "true"
    token = (env_token or file_token) if in_actions else (file_token or env_token)
    _register(token)
    return token


def load_page_id() -> str:
    return (
        (os.environ.get("PAGE_ID") or os.environ.get("FB_PAGE_ID") or "").strip()
        or DEFAULT_PAGE_ID
    )


def public_video_url(explicit: str | None = None) -> str:
    return (explicit or os.environ.get("IG_VIDEO_URL") or "").strip()


DISABLED = (
    "Instagram dilewati: IG_ENABLED belum diaktifkan "
    "(set variabel repositori IG_ENABLED=1 setelah akun Professional "
    "tertaut ke halaman dan token punya izin Instagram)."
)
MISSING_TOKEN = "Instagram dilewati: token halaman Facebook belum diisi."
MISSING_IG = (
    "Instagram dilewati: halaman Rahasia dunia belum tertaut ke "
    "Instagram professional account."
)


def _curl(args: list[str], timeout: int, header_file: Path | None = None) -> tuple[int, str, str]:
    cmd = ["curl", "-sS", "-L", "-A", UA, "-w", "\n%{http_code}"]
    if header_file is not None:
        cmd += ["-D", str(header_file)]
    cmd += args
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 0, "", f"curl timed out after {timeout}s"
    out = proc.stdout or ""
    err = proc.stderr or ""
    http = 0
    body = out
    if "\n" in out:
        body, code_s = out.rsplit("\n", 1)
        try:
            http = int(code_s.strip() or "0")
        except ValueError:
            http = 0
            body = out
    return http or proc.returncode, body, err


def _curl_json(args: list[str], timeout: int) -> tuple[int, dict]:
    http, body, err = _curl(args, timeout=timeout)
    try:
        data = json.loads(body or "{}")
    except json.JSONDecodeError:
        data = {"error": {"message": (body or err or "")[:300], "code": "invalid_json"}}
    if not isinstance(data, dict):
        data = {"error": {"message": "unexpected response", "code": "invalid_json"}}
    return http, data


def _error_text(payload: dict) -> str:
    err = payload.get("error")
    if isinstance(err, dict):
        msg = str(err.get("message") or err.get("type") or err.get("code") or err)
        return _scrub(msg)
    if err:
        return _scrub(str(err))
    dbg = payload.get("debug_info")
    if isinstance(dbg, dict):
        return _scrub(str(dbg.get("message") or dbg.get("type") or dbg))
    return _scrub(str(payload.get("message") or payload))[:240]


def _auth_header_file(token: str, work: Path, extra: list[str] | None = None) -> Path:
    path = work / "ig.auth"
    lines = [f"Authorization: OAuth {token}"]
    for item in extra or []:
        lines.append(item)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.chmod(0o600)
    return path


def graph_get(token: str, path: str, fields: str | None = None, timeout: int = 30) -> dict:
    params = [f"{GRAPH}{path}", "-G", "-H", f"Authorization: OAuth {token}"]
    if fields:
        params += ["--data-urlencode", f"fields={fields}"]
    _http, data = _curl_json(params, timeout=timeout)
    return data


def graph_post(token: str, path: str, fields: dict[str, str], timeout: int = 60) -> dict:
    args = [f"{GRAPH}{path}", "-X", "POST", "-H", f"Authorization: OAuth {token}"]
    for key, value in fields.items():
        args += ["-F", f"{key}={value}"]
    _http, data = _curl_json(args, timeout=timeout)
    return data


def resolve_ig_user(token: str, page_id: str | None = None) -> tuple[str, dict]:
    """Return (ig_user_id, account meta). Empty id if no IG account can be resolved.

    Prefer IG_USER_ID when set (needed if the Page's instagram_business_account
    field is empty, e.g. the account is only attached via a Business portfolio).
    Do not fall back to a page-backed Instagram account without a username.
    """
    forced = (os.environ.get("IG_USER_ID") or "").strip()
    if forced:
        meta = graph_get(token, f"/{forced}", "id,username,name")
        if meta.get("error"):
            return forced, {"id": forced, "source": "IG_USER_ID", **meta}
        meta["source"] = "IG_USER_ID"
        return str(meta.get("id") or forced), meta
    pid = page_id or load_page_id()
    data = graph_get(token, f"/{pid}", "id,name,instagram_business_account{id,username,name}")
    ig = data.get("instagram_business_account")
    if isinstance(ig, dict) and ig.get("id"):
        ig = dict(ig)
        ig["source"] = "page"
        return str(ig["id"]), ig
    return "", data


def create_container_from_url(token: str, ig_id: str, video_url: str, caption: str) -> dict:
    fields = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption,
        "share_to_feed": "true",
    }
    return graph_post(token, f"/{ig_id}/media", fields, timeout=60)


def create_resumable_container(token: str, ig_id: str, caption: str) -> dict:
    fields = {
        "media_type": "REELS",
        "upload_type": "resumable",
        "caption": caption,
        "share_to_feed": "true",
    }
    return graph_post(token, f"/{ig_id}/media", fields, timeout=60)


def _is_processing_failed(http: int, payload: dict) -> bool:
    if http != 400:
        return False
    dbg = payload.get("debug_info") if isinstance(payload.get("debug_info"), dict) else {}
    typ = str(dbg.get("type") or "")
    if typ == "ProcessingFailedError":
        return True
    # Some responses nest the flag only in a message string.
    blob = json.dumps(payload)
    return "ProcessingFailedError" in blob


def rupload_local(token: str, upload_uri: str, video: Path, work: Path) -> dict:
    size = video.stat().st_size
    hdr = _auth_header_file(
        token,
        work,
        extra=[
            "offset: 0",
            f"file_size: {size}",
            "Content-Type: application/octet-stream",
        ],
    )
    http, body, err = _curl(
        ["-X", "POST", upload_uri, "-H", f"@{hdr}", "--data-binary", f"@{video}"],
        timeout=300,
    )
    try:
        data = json.loads(body or "{}")
    except json.JSONDecodeError:
        data = {"error": {"message": (body or err or "")[:300]}}
    if not isinstance(data, dict):
        data = {"error": {"message": "unexpected rupload response"}}
    data["_http"] = http
    if data.get("success") is True:
        return data
    if _is_processing_failed(http, data):
        # Meta may return HTTP 400 ProcessingFailedError after the bytes were
        # accepted; poll the container instead of treating this as fatal.
        _log("WARN", "IG rupload returned ProcessingFailedError; polling container status")
        data["_maybe_ok"] = True
        return data
    if http and http >= 400:
        data.setdefault("error", {"message": _error_text(data) or f"rupload HTTP {http}"})
    return data


def poll_container(token: str, container_id: str) -> dict:
    deadline = time.time() + POLL_DEADLINE_SEC
    delay = 10
    last: dict = {}
    while time.time() < deadline:
        last = graph_get(token, f"/{container_id}", "id,status_code,status")
        code = str(last.get("status_code") or "").upper()
        status = str(last.get("status") or "")
        _log("INFO", f"IG container {container_id} status_code={code or '?'} {status[:80]}")
        if code == "FINISHED":
            return last
        if code in {"ERROR", "EXPIRED"}:
            return last
        time.sleep(delay)
        delay = min(delay * 2, 80)
    last = last or {}
    last.setdefault("status_code", "TIMEOUT")
    last.setdefault("error", {"message": f"Container {container_id} did not reach FINISHED in time"})
    return last


def publish_container(token: str, ig_id: str, creation_id: str) -> dict:
    return graph_post(token, f"/{ig_id}/media_publish", {"creation_id": creation_id}, timeout=90)


def media_permalink(token: str, media_id: str) -> str:
    data = graph_get(token, f"/{media_id}", "id,permalink,shortcode")
    url = str(data.get("permalink") or "")
    if url:
        return url
    short = str(data.get("shortcode") or "")
    if short:
        return f"https://www.instagram.com/reel/{short}/"
    return ""


def publish_instagram_reel(
    video: Path,
    caption: str,
    *,
    video_url: str | None = None,
) -> dict:
    """Publish one Reel. Never raises to the caller."""
    try:
        if not ig_enabled():
            _log("INFO", DISABLED)
            return {"ok": False, "skipped": True, "kind": "disabled", "error": DISABLED}
        token = load_page_token()
        if not token:
            _log("INFO", MISSING_TOKEN)
            return {"ok": False, "skipped": True, "kind": "auth", "error": MISSING_TOKEN}
        page_id = load_page_id()
        ig_id, ig_meta = resolve_ig_user(token, page_id)
        if not ig_id:
            err = _error_text(ig_meta) if ig_meta.get("error") else MISSING_IG
            _log("INFO", err)
            return {"ok": False, "skipped": True, "kind": "auth", "error": err, "page_id": page_id}
        username = ""
        if isinstance(ig_meta, dict):
            username = str(ig_meta.get("username") or "")
        _log("INFO", f"Instagram Reel for ig_user={ig_id} {('@' + username) if username else ''}".strip())

        url = public_video_url(video_url)
        container: dict
        if url:
            container = create_container_from_url(token, ig_id, url, caption)
        else:
            if not video.is_file():
                return {"ok": False, "kind": "upload", "error": f"Video not found: {video}"}
            container = create_resumable_container(token, ig_id, caption)
            if container.get("error"):
                return {
                    "ok": False,
                    "kind": "upload",
                    "error": f"Gagal membuat container IG: {_error_text(container)}",
                }
            uri = str(container.get("uri") or "")
            cid = str(container.get("id") or "")
            if not uri or not cid:
                return {
                    "ok": False,
                    "kind": "upload",
                    "error": f"Container resumable tidak lengkap: {_scrub(json.dumps(container))[:240]}",
                }
            with tempfile.TemporaryDirectory(prefix="ig-rupload-") as td:
                uploaded = rupload_local(token, uri, video, Path(td))
            if uploaded.get("error") and not uploaded.get("_maybe_ok"):
                return {
                    "ok": False,
                    "kind": "upload",
                    "error": f"Gagal rupload IG: {_error_text(uploaded)}",
                    "container_id": cid,
                }

        if container.get("error"):
            return {
                "ok": False,
                "kind": "upload",
                "error": f"Gagal membuat container IG: {_error_text(container)}",
            }
        container_id = str(container.get("id") or "")
        if not container_id:
            return {
                "ok": False,
                "kind": "upload",
                "error": f"Container IG tanpa id: {_scrub(json.dumps(container))[:240]}",
            }

        status = poll_container(token, container_id)
        code = str(status.get("status_code") or "").upper()
        if code != "FINISHED":
            return {
                "ok": False,
                "kind": "upload",
                "error": (
                    f"Container IG status_code={code or '?'} "
                    f"{_error_text(status) if status.get('error') else status.get('status') or ''}"
                ).strip(),
                "container_id": container_id,
                "status_code": code,
            }

        published = publish_container(token, ig_id, container_id)
        if published.get("error") or not published.get("id"):
            return {
                "ok": False,
                "kind": "upload",
                "error": f"media_publish gagal: {_error_text(published) or _scrub(json.dumps(published))[:240]}",
                "container_id": container_id,
            }
        media_id = str(published.get("id") or "")
        permalink = media_permalink(token, media_id) if media_id else ""
        _log("INFO", f"Instagram Reel published id={media_id} url={permalink or '?'}")
        return {
            "ok": True,
            "platform": "instagram",
            "media_id": media_id,
            "container_id": container_id,
            "url": permalink,
            "ig_user_id": ig_id,
            "username": username,
        }
    except Exception as exc:  # noqa: BLE001
        _log("WARN", f"Instagram skipped/failed: {type(exc).__name__}: {exc}")
        return {"ok": False, "kind": "upload", "error": f"{type(exc).__name__}: {exc}"}


def check_status() -> dict:
    """Read-only readiness check. Never publishes. Never prints tokens."""
    token = load_page_token()
    page_id = load_page_id()
    out: dict = {
        "ig_enabled": ig_enabled(),
        "page_id": page_id,
        "token_present": bool(token),
        "has_instagram_business_account": False,
        "instagram": None,
        "error": None,
    }
    if not token:
        out["error"] = MISSING_TOKEN
        return out
    ig_id, meta = resolve_ig_user(token, page_id)
    if meta.get("error") and not ig_id:
        out["error"] = _error_text(meta)
        return out
    page_ig = meta.get("instagram_business_account") if isinstance(meta.get("instagram_business_account"), dict) else None
    out["page_instagram_business_account"] = bool(page_ig and page_ig.get("id"))
    if ig_id:
        info = meta if meta.get("username") or (meta.get("id") and meta.get("source")) else (page_ig or {"id": ig_id})
        out["has_instagram_business_account"] = True
        out["instagram"] = {
            "id": str(info.get("id") or ig_id),
            "username": info.get("username"),
            "name": info.get("name"),
            "source": info.get("source") or meta.get("source"),
        }
        if meta.get("error"):
            out["error"] = _error_text(meta)
    return out


def main(argv: list[str] | None = None) -> int:
    import argparse

    p = argparse.ArgumentParser(description="Instagram Reels helper (check only by default)")
    p.add_argument(
        "--check",
        action="store_true",
        default=True,
        help="Report whether the page token can see a linked IG account (default)",
    )
    # No --publish flag on purpose: posting goes through post_one.py.
    args = p.parse_args(argv)
    if args.check:
        status = check_status()
        print(f"IG_ENABLED={int(status['ig_enabled'])}")
        print(f"TOKEN_PRESENT={int(status['token_present'])}")
        print(f"PAGE_ID={status['page_id']}")
        print(f"IG_LINKED={int(status['has_instagram_business_account'])}")
        print(f"PAGE_IG_FIELD={int(bool(status.get('page_instagram_business_account')))}")
        ig = status.get("instagram") or {}
        if ig.get("username"):
            print(f"IG_USERNAME={ig.get('username')}")
        if ig.get("id"):
            print(f"IG_USER_ID={ig.get('id')}")
        if ig.get("source"):
            print(f"IG_SOURCE={ig.get('source')}")
        if status.get("error"):
            print(f"IG_ERROR={status['error']}")
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
