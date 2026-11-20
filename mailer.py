#!/usr/bin/env python3
"""Send Indonesian status emails.

Prefer Gmail API (users/me/messages/send) with the same Google OAuth
refresh token used for YouTube. SMTP is only a fallback.
Never log tokens or app passwords.
"""
from __future__ import annotations

import base64
import os
import smtplib
import socket
import ssl
from email.message import EmailMessage
from pathlib import Path

DEFAULT_TO = "kiki.tanjung45@gmail.com"
DEFAULT_FROM = "rizky4you99@gmail.com"
SMTP_HOST = "smtp.gmail.com"
BASE = Path(__file__).resolve().parent


def load_gmail_creds() -> tuple[str, str] | None:
    user = (os.environ.get("GMAIL_USER") or "").strip()
    pw = (os.environ.get("GMAIL_APP_PASSWORD") or "").strip().replace(" ", "")
    # Optional box files, never committed.
    base = BASE / "secrets"
    user_f = base / "gmail_user"
    pw_f = base / "gmail_app_password"
    if not user and user_f.is_file():
        user = user_f.read_text(encoding="utf-8").strip()
    if not pw and pw_f.is_file():
        pw = pw_f.read_text(encoding="utf-8").strip().replace(" ", "")
    if not user or not pw:
        return None
    if len(pw) < 16:
        # Google app passwords are 16 characters; refuse to try a short value.
        return None
    return user, pw


def _ipv4_socket(host: str, port: int, timeout: float):
    """Open a TCP socket over IPv4 only (GitHub runners often fail Gmail via IPv6)."""
    last = None
    for res in socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM):
        af, socktype, proto, _canon, sa = res
        sock = socket.socket(af, socktype, proto)
        sock.settimeout(timeout)
        try:
            sock.connect(sa)
            return sock
        except OSError as exc:
            last = exc
            sock.close()
    if last:
        raise last
    raise OSError(f"No IPv4 address for {host}:{port}")


class _SMTP_SSL_IPv4(smtplib.SMTP_SSL):
    def _get_socket(self, host, port, timeout):
        sock = _ipv4_socket(host, port, timeout)
        context = self.context if getattr(self, "context", None) else ssl.create_default_context()
        return context.wrap_socket(sock, server_hostname=host)


class _SMTP_IPv4(smtplib.SMTP):
    def _get_socket(self, host, port, timeout):
        return _ipv4_socket(host, port, timeout)


def _build_message(subject: str, body: str, to: str, sender: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body, charset="utf-8")
    return msg


def send_via_gmail_api(subject: str, body: str, to: str, sender: str) -> dict:
    """Send with the OAuth Gmail account (users/me/messages/send)."""
    import youtube_upload

    creds = youtube_upload.load_yt_credentials(BASE)
    if not creds:
        return {"ok": False, "skipped": True, "kind": "no_oauth", "error": "Rahasia OAuth Google belum diisi."}
    access, err = youtube_upload.refresh_access_token(creds)
    if not access:
        return {"ok": False, "skipped": False, "kind": (err or {}).get("kind") or "auth", "error": (err or {}).get("error") or "Gagal refresh token Google."}
    msg = _build_message(subject, body, to, sender)
    raw = base64.urlsafe_b64encode(bytes(msg)).decode("ascii").rstrip("=")
    result = youtube_upload.send_gmail_message(access, raw)
    if result.get("ok"):
        result["to"] = to
        result["from"] = sender
        result["skipped"] = False
        return result
    result["skipped"] = False
    return result


def send_via_smtp(subject: str, body: str, to: str, sender: str | None = None) -> dict:
    creds = load_gmail_creds()
    if not creds:
        return {
            "ok": False,
            "skipped": True,
            "error": (
                "SMTP dilewati: GMAIL_USER / GMAIL_APP_PASSWORD belum diisi "
                "(app password Gmail harus 16 karakter)."
            ),
        }
    user, pw = creds
    from_addr = sender or user
    msg = _build_message(subject, body, to, from_addr)
    context = ssl.create_default_context()
    last_err = "SMTP"
    try:
        with _SMTP_SSL_IPv4(SMTP_HOST, 465, context=context, timeout=45) as smtp:
            smtp.login(user, pw)
            smtp.send_message(msg)
        return {"ok": True, "skipped": False, "to": to, "via": "smtp-465/ipv4"}
    except Exception as exc:  # noqa: BLE001
        last_err = type(exc).__name__
    try:
        with _SMTP_IPv4(SMTP_HOST, 587, timeout=45) as smtp:
            smtp.ehlo()
            smtp.starttls(context=context)
            smtp.ehlo()
            smtp.login(user, pw)
            smtp.send_message(msg)
        return {"ok": True, "skipped": False, "to": to, "via": "smtp-587/ipv4"}
    except Exception as exc:  # noqa: BLE001
        err = type(exc).__name__
        return {
            "ok": False,
            "skipped": False,
            "error": f"Gagal mengirim email SMTP ({last_err}, lalu {err} di 587/IPv4).",
        }


def send_email(subject: str, body: str, to: str = DEFAULT_TO, sender: str = DEFAULT_FROM) -> dict:
    """Send one email. Gmail API first, SMTP fallback. Never raises to callers."""
    api = send_via_gmail_api(subject, body, to, sender)
    if api.get("ok"):
        return api
    smtp = send_via_smtp(subject, body, to, sender=sender)
    if smtp.get("ok"):
        smtp["fallback_from"] = "gmail-api"
        smtp["api_error"] = api.get("error")
        return smtp
    # Prefer the Gmail API error (including accessNotConfigured) in the log.
    parts = [api.get("error") or "Gmail API gagal"]
    if smtp.get("error") and not smtp.get("skipped"):
        parts.append(smtp["error"])
    elif smtp.get("skipped") and smtp.get("error"):
        parts.append(smtp["error"])
    return {
        "ok": False,
        "skipped": bool(api.get("skipped") and smtp.get("skipped")),
        "kind": api.get("kind"),
        "error": " | ".join(parts),
    }


def send_alert(title: str, details: str, to: str = DEFAULT_TO) -> dict:
    subject = f"[Rahasia Dunia] Peringatan: {title}"
    body = (
        "Halo,\n\n"
        f"{details.strip()}\n\n"
        "Ini pesan otomatis dari bot poster Rahasia Dunia.\n"
        "— Grok Bot\n"
    )
    return send_email(subject, body, to=to)
