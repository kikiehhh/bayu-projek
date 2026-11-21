#!/usr/bin/env python3
"""Build the TikTok login URL or exchange a callback code for a refresh token.

Never prints token or client-secret values. Writes secrets/tiktok_token.json
(gitignored). After a successful exchange, set the GitHub secret
TIKTOK_REFRESH_TOKEN from that file without echoing it.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import urllib.parse
import urllib.request
from pathlib import Path

AUTHORIZE_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
DEFAULT_REDIRECT = "https://kikiehhh.github.io/callback/"
DEFAULT_SCOPES = "user.info.basic,video.upload,video.publish"
DEFAULT_STATE = "rd1"
LOGIN_PAGE = "https://kikiehhh.github.io/tiktok/?v=20261121s"
SANDBOX_CLIENT_KEY = "sbawx7uhwo8w4m25hw"

BASE = Path(__file__).resolve().parent
SECRETS = BASE / "secrets"


def _file_client() -> dict:
    out = {"client_key": "", "client_secret": ""}
    for name in ("tiktok_client.json", "tiktok_token.json"):
        path = SECRETS / name
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        out["client_key"] = out["client_key"] or str(data.get("client_key") or data.get("client_id") or "").strip()
        out["client_secret"] = out["client_secret"] or str(data.get("client_secret") or "").strip()
    return out


def _load_client() -> dict:
    """Prefer sandbox credentials.

    The box env may still hold production values in TIKTOK_CLIENT_KEY/SECRET
    while the live app is Draft. Use TIKTOK_SANDBOX_CLIENT_SECRET or a
    sandbox tiktok_client.json first.
    """
    files = _file_client()
    sandbox_secret = (os.environ.get("TIKTOK_SANDBOX_CLIENT_SECRET") or "").strip()
    sandbox_key = (os.environ.get("TIKTOK_SANDBOX_CLIENT_KEY") or "").strip() or SANDBOX_CLIENT_KEY
    if sandbox_secret:
        return {"client_key": sandbox_key, "client_secret": sandbox_secret, "mode": "sandbox"}
    if files["client_key"] == SANDBOX_CLIENT_KEY and files["client_secret"]:
        return {"client_key": files["client_key"], "client_secret": files["client_secret"], "mode": "sandbox"}
    key = (os.environ.get("TIKTOK_CLIENT_KEY") or os.environ.get("TIKTOK_CLIENT_ID") or "").strip()
    secret = (os.environ.get("TIKTOK_CLIENT_SECRET") or "").strip()
    key = key or files["client_key"]
    secret = secret or files["client_secret"]
    mode = "sandbox" if key == SANDBOX_CLIENT_KEY else "production"
    return {"client_key": key, "client_secret": secret, "mode": mode}


def _save_tokens(client: dict, token: dict) -> Path:
    SECRETS.mkdir(parents=True, exist_ok=True)
    path = SECRETS / "tiktok_token.json"
    existing: dict = {}
    if path.is_file():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(existing, dict):
                existing = {}
        except (OSError, json.JSONDecodeError):
            existing = {}
    # Keep the client secret on disk only if it was already there or supplied now.
    out = {
        "client_key": client.get("client_key") or existing.get("client_key"),
        "refresh_token": token.get("refresh_token") or existing.get("refresh_token"),
        "open_id": token.get("open_id") or existing.get("open_id"),
        "scope": token.get("scope") or existing.get("scope"),
    }
    if client.get("client_secret") or existing.get("client_secret"):
        out["client_secret"] = client.get("client_secret") or existing.get("client_secret")
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    path.chmod(0o600)
    return path


def auth_url(client_key: str, redirect: str, scope: str, state: str) -> str:
    q = urllib.parse.urlencode(
        {
            "client_key": client_key,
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
            desc = (qs.get("error_description") or [err])[0]
            raise SystemExit(f"Login TikTok ditolak: {desc}")
        if not code:
            raise SystemExit("URL callback tidak berisi parameter code.")
        return code, state
    return text, None


def exchange(client: dict, code: str, redirect: str) -> dict:
    form = urllib.parse.urlencode(
        {
            "client_key": client["client_key"],
            "client_secret": client["client_secret"],
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect,
        }
    ).encode()
    req = urllib.request.Request(
        TOKEN_URL,
        data=form,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": "fbreels-poster-tt/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            payload = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        body = exc.read().decode()[:400]
        raise SystemExit(f"Penukaran kode gagal (HTTP {exc.code}).") from None
    if not isinstance(payload, dict):
        raise SystemExit("Penukaran kode gagal: respons tidak dikenal.")
    inner = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    refresh = str((inner or {}).get("refresh_token") or payload.get("refresh_token") or "")
    access = str((inner or {}).get("access_token") or payload.get("access_token") or "")
    if not refresh:
        err = payload.get("error_description") or payload.get("error") or (payload.get("error") or {})
        if isinstance(err, dict):
            err = err.get("message") or err.get("code")
        raise SystemExit(f"Penukaran kode gagal: {err or 'tidak ada refresh_token'}")
    return {
        "refresh_token": refresh,
        "access_token": access,
        "open_id": (inner or {}).get("open_id") or payload.get("open_id"),
        "scope": (inner or {}).get("scope") or payload.get("scope"),
    }


def cmd_url(args: argparse.Namespace) -> int:
    client = _load_client()
    if not client["client_key"]:
        print(
            "Client key belum ada di env/secrets. Pakai halaman yang sudah jadi:\n"
            f"  {LOGIN_PAGE}",
            file=sys.stderr,
        )
        return 1
    state = args.state or DEFAULT_STATE
    url = auth_url(client["client_key"], args.redirect, args.scope, state)
    print(f"MODE={client.get('mode') or 'unknown'}")
    print(f"LOGIN_PAGE={LOGIN_PAGE}")
    print(f"REDIRECT_URI={args.redirect}")
    print(f"STATE={state}")
    print(f"AUTH_URL={url}")
    print(
        "Buka LOGIN_PAGE atau AUTH_URL, login dengan akun TikTok target sandbox "
        "(akun harus Private untuk mode unaudited), lalu kirim seluruh URL callback ke Bao."
    )
    return 0


def cmd_exchange(args: argparse.Namespace) -> int:
    client = _load_client()
    if not client["client_key"] or not client["client_secret"]:
        print(
            "Butuh TIKTOK_CLIENT_KEY dan TIKTOK_CLIENT_SECRET. "
            "Nilainya sudah ada sebagai GitHub secret, tapi tidak bisa dibaca balik dari sini. "
            "Salin Client Key + Client Secret dari https://developers.tiktok.com/apps "
            "ke secrets/tiktok_client.json (folder ini di-gitignore), misalnya:\n"
            '  {"client_key":"...","client_secret":"..."}\n'
            "Lalu jalankan lagi: python tiktok_oauth.py exchange 'URL_CALLBACK'",
            file=sys.stderr,
        )
        return 1
    code, state = _code_from_input(args.callback)
    if state and args.state and state != args.state:
        print(f"Peringatan: state callback ({state}) beda dari yang diharapkan ({args.state}).", file=sys.stderr)
    token = exchange(client, code, args.redirect)
    path = _save_tokens(client, token)
    print("TIKTOK_OAUTH_OK=1")
    print(f"TOKEN_FILE={path}")
    print(f"REFRESH_TOKEN_LEN={len(token['refresh_token'])}")
    print(f"HAS_ACCESS_TOKEN={int(bool(token.get('access_token')))}")
    if token.get("open_id"):
        print(f"OPEN_ID_LEN={len(str(token['open_id']))}")
    if token.get("scope"):
        print(f"SCOPE={token['scope']}")
    print(
        "Refresh token disimpan di secrets/tiktok_token.json (tidak di-commit). "
        "Tambahkan ke GitHub tanpa menampilkan nilainya:\n"
        "  python -c \"import json;from pathlib import Path;print(json.loads(Path('secrets/tiktok_token.json').read_text())['refresh_token'], end='')\" | gh secret set TIKTOK_REFRESH_TOKEN\n"
        "Setelah itu, unggahan tetap mati sampai variabel TIKTOK_ENABLED=1 disetel."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TikTok OAuth helper for Rahasia Dunia")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_url = sub.add_parser("url", help="Print the login URL")
    p_url.add_argument("--redirect", default=DEFAULT_REDIRECT)
    p_url.add_argument("--scope", default=DEFAULT_SCOPES)
    p_url.add_argument("--state", default=DEFAULT_STATE)
    p_url.set_defaults(func=cmd_url)
    p_ex = sub.add_parser("exchange", help="Exchange a callback URL or code")
    p_ex.add_argument("callback", help="Full callback URL, or just the code")
    p_ex.add_argument("--redirect", default=DEFAULT_REDIRECT)
    p_ex.add_argument("--state", default=DEFAULT_STATE)
    p_ex.set_defaults(func=cmd_exchange)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
