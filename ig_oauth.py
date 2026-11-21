#!/usr/bin/env python3
"""Build the Facebook Login URL for Instagram publishing, or exchange a
callback code for a new page token.

Never prints token or app-secret values. Writes secrets/page_token
(gitignored), after copying any previous file to secrets/page_token.bak.
The new page token must then be stored as the GitHub secret FB_PAGE_TOKEN
without echoing it.

Callback approach: the same public redirect used for TikTok,
https://kikiehhh.github.io/callback/  (trailing slash required). Add that
exact URI under Facebook Login → Settings → Valid OAuth Redirect URIs on
the Ize app before opening the login link.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
import urllib.error
import urllib.request
from pathlib import Path

AUTHORIZE_URL = "https://www.facebook.com/v21.0/dialog/oauth"
TOKEN_URL = "https://graph.facebook.com/v21.0/oauth/access_token"
GRAPH = "https://graph.facebook.com/v21.0"
DEFAULT_REDIRECT = "https://kikiehhh.github.io/callback/"
DEFAULT_STATE = "rd-ig"
DEFAULT_PAGE_ID = "1541912895665344"
# Keep the permissions already used for Facebook Reels, and add Instagram.
DEFAULT_SCOPES = ",".join(
    [
        "instagram_basic",
        "instagram_content_publish",
        "pages_show_list",
        "pages_read_engagement",
        "pages_manage_posts",
        "business_management",
        "publish_video",
        "public_profile",
    ]
)

BASE = Path(__file__).resolve().parent
SECRETS = BASE / "secrets"


def _load_app() -> dict:
    app_id = ""
    path = SECRETS / "app_id"
    if path.is_file():
        app_id = path.read_text(encoding="utf-8").strip()
    app_id = (os.environ.get("FB_APP_ID") or os.environ.get("FACEBOOK_APP_ID") or "").strip() or app_id
    secret = (os.environ.get("FB_APP_SECRET") or os.environ.get("FACEBOOK_APP_SECRET") or "").strip()
    secret_file = SECRETS / "app_secret"
    if not secret and secret_file.is_file():
        secret = secret_file.read_text(encoding="utf-8").strip()
    return {"app_id": app_id, "app_secret": secret}


def _page_id() -> str:
    return (os.environ.get("PAGE_ID") or os.environ.get("FB_PAGE_ID") or "").strip() or DEFAULT_PAGE_ID


def _http_json(url: str, data: dict | None = None, timeout: int = 45) -> dict:
    body = urllib.parse.urlencode(data).encode() if data else None
    req = urllib.request.Request(
        url,
        data=body,
        method="POST" if data else "GET",
        headers={"User-Agent": "fbreels-ig-oauth/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
    try:
        parsed = json.loads(raw or "{}")
    except json.JSONDecodeError:
        raise SystemExit("Facebook mengembalikan respons non-JSON.")
    if not isinstance(parsed, dict):
        raise SystemExit("Facebook mengembalikan respons yang tidak dikenali.")
    return parsed


def _error_text(payload: dict) -> str:
    err = payload.get("error")
    if isinstance(err, dict):
        return str(err.get("message") or err.get("type") or err)
    if err:
        return str(err)
    return str(payload.get("error_description") or "kesalahan Facebook")


def auth_url(app_id: str, redirect: str, scope: str, state: str) -> str:
    q = urllib.parse.urlencode(
        {
            "client_id": app_id,
            "redirect_uri": redirect,
            "response_type": "code",
            "scope": scope,
            "state": state,
        }
    )
    return f"{AUTHORIZE_URL}?{q}"


def _code_from_input(raw: str) -> tuple[str, str | None]:
    text = (raw or "").strip().strip("'\"")
    if not text:
        raise SystemExit("Callback URL atau kode OAuth kosong.")
    if text.startswith("http://") or text.startswith("https://"):
        parts = urllib.parse.urlsplit(text)
        qs = urllib.parse.parse_qs(parts.query)
        if parts.fragment:
            qs.update(urllib.parse.parse_qs(parts.fragment))
        code = (qs.get("code") or [""])[0]
        state = (qs.get("state") or [None])[0]
        err = (qs.get("error") or [None])[0]
        if err:
            desc = (qs.get("error_description") or qs.get("error_message") or [err])[0]
            raise SystemExit(f"Login Facebook ditolak: {err} {desc}")
        if not code:
            raise SystemExit("URL callback tidak berisi parameter code.")
        return code, state
    return text, None


def _save_page_token(token: str) -> Path:
    SECRETS.mkdir(parents=True, exist_ok=True)
    path = SECRETS / "page_token"
    if path.is_file():
        bak = SECRETS / "page_token.bak"
        bak.write_bytes(path.read_bytes())
        bak.chmod(0o600)
    path.write_text(token.strip() + "\n", encoding="utf-8")
    path.chmod(0o600)
    return path


def cmd_url(args: argparse.Namespace) -> int:
    app = _load_app()
    if not app["app_id"]:
        raise SystemExit("FB app id tidak ditemukan (secrets/app_id atau FB_APP_ID).")
    url = auth_url(app["app_id"], args.redirect, args.scope, args.state)
    print(f"REDIRECT_URI={args.redirect}")
    print(f"STATE={args.state}")
    print(f"SCOPES={args.scope}")
    print("AUTH_URL=" + url)
    print(
        "Buka URL itu, login sebagai admin halaman Rahasia dunia, izinkan semua izin, "
        "lalu kirim seluruh URL callback (yang ada code=) ke Bao. "
        "Jangan bagikan URL itu di tempat publik; kodenya sekali pakai."
    )
    print(
        "Pastikan https://kikiehhh.github.io/callback/ sudah ada di Valid OAuth "
        "Redirect URIs aplikasi Ize (garis miring di akhir wajib)."
    )
    return 0


def cmd_exchange(args: argparse.Namespace) -> int:
    app = _load_app()
    if not app["app_id"] or not app["app_secret"]:
        raise SystemExit(
            "Untuk menukar kode, perlu app id dan FB_APP_SECRET "
            "(env atau secrets/app_secret). Jangan mengetik secret di chat."
        )
    expected_state = args.state
    code, state = _code_from_input(args.callback)
    if expected_state and state and state != expected_state:
        print(
            f"Peringatan: state callback ({state}) beda dari yang diharapkan ({expected_state}).",
            file=sys.stderr,
        )
    short = _http_json(
        TOKEN_URL
        + "?"
        + urllib.parse.urlencode(
            {
                "client_id": app["app_id"],
                "client_secret": app["app_secret"],
                "redirect_uri": args.redirect,
                "code": code,
            }
        )
    )
    user_short = str(short.get("access_token") or "")
    if not user_short:
        raise SystemExit(f"Gagal menukar kode: {_error_text(short)}")
    long_lived = _http_json(
        TOKEN_URL
        + "?"
        + urllib.parse.urlencode(
            {
                "grant_type": "fb_exchange_token",
                "client_id": app["app_id"],
                "client_secret": app["app_secret"],
                "fb_exchange_token": user_short,
            }
        )
    )
    user_token = str(long_lived.get("access_token") or user_short)
    if not user_token:
        raise SystemExit(f"Gagal menukar ke token jangka panjang: {_error_text(long_lived)}")

    accounts = _http_json(
        GRAPH
        + "/me/accounts?"
        + urllib.parse.urlencode(
            {
                "fields": "id,name,access_token,instagram_business_account{id,username,name}",
                "access_token": user_token,
            }
        )
    )
    if accounts.get("error"):
        raise SystemExit(f"Gagal membaca halaman: {_error_text(accounts)}")
    pages = accounts.get("data") if isinstance(accounts.get("data"), list) else []
    want = _page_id()
    page = None
    for item in pages:
        if not isinstance(item, dict):
            continue
        if str(item.get("id") or "") == want or str(item.get("name") or "").lower() == "rahasia dunia":
            page = item
            break
    if page is None and len(pages) == 1 and isinstance(pages[0], dict):
        page = pages[0]
    if page is None:
        names = ", ".join(
            f"{p.get('name')} ({p.get('id')})" for p in pages if isinstance(p, dict)
        ) or "(tidak ada)"
        raise SystemExit(
            f"Halaman Rahasia dunia ({want}) tidak ada di akun yang login. Halaman yang terlihat: {names}"
        )
    page_token = str(page.get("access_token") or "")
    if not page_token:
        raise SystemExit("Halaman ketemu, tetapi Facebook tidak mengembalikan page token.")
    path = _save_page_token(page_token)
    ig = page.get("instagram_business_account") if isinstance(page.get("instagram_business_account"), dict) else {}
    print("FB_OAUTH_OK=1")
    print(f"PAGE_ID={page.get('id') or ''}")
    print(f"PAGE_NAME={page.get('name') or ''}")
    print(f"PAGE_TOKEN_SAVED={path}")
    print(f"IG_LINKED={int(bool(ig and ig.get('id')))}")
    if ig.get("username"):
        print(f"IG_USERNAME={ig.get('username')}")
    if ig.get("id"):
        print(f"IG_USER_ID={ig.get('id')}")
    if not ig:
        print(
            "IG_NOTE=Halaman belum tertaut ke Instagram professional account. "
            "Tautkan dulu, lalu ulangi login jika perlu."
        )
    print(
        "Perbarui GitHub secret FB_PAGE_TOKEN dari secrets/page_token tanpa menampilkan nilainya. "
        "Setelah itu set variabel IG_ENABLED=1, lalu tes unggahan privat dulu."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Facebook/Instagram OAuth helper for Rahasia Dunia")
    parser.add_argument("--redirect", default=DEFAULT_REDIRECT, help="OAuth redirect URI")
    parser.add_argument("--scope", default=DEFAULT_SCOPES, help="Comma-separated scopes")
    parser.add_argument("--state", default=DEFAULT_STATE, help="OAuth state")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("url", help="Print the Facebook Login URL")
    p_ex = sub.add_parser("exchange", help="Exchange a callback URL or code")
    p_ex.add_argument("callback", help="Full callback URL, or just the code")
    args = parser.parse_args(argv)
    if args.cmd == "url":
        return cmd_url(args)
    if args.cmd == "exchange":
        return cmd_exchange(args)
    raise SystemExit("Perintah tidak dikenali.")


if __name__ == "__main__":
    raise SystemExit(main())
