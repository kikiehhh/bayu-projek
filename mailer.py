#!/usr/bin/env python3
"""Send Indonesian status emails via Gmail SMTP SSL. Never log the app password."""
from __future__ import annotations

import os
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

DEFAULT_TO = "kiki.tanjung45@gmail.com"
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465


def load_gmail_creds() -> tuple[str, str] | None:
    user = (os.environ.get("GMAIL_USER") or "").strip()
    pw = (os.environ.get("GMAIL_APP_PASSWORD") or "").strip().replace(" ", "")
    # Optional box files, never committed.
    base = Path(__file__).resolve().parent / "secrets"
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


def send_email(subject: str, body: str, to: str = DEFAULT_TO) -> dict:
    """Send one email. Returns {ok, skipped, error} and never raises to callers."""
    creds = load_gmail_creds()
    if not creds:
        return {
            "ok": False,
            "skipped": True,
            "error": (
                "Email dilewati: GMAIL_USER / GMAIL_APP_PASSWORD belum diisi "
                "(app password Gmail harus 16 karakter)."
            ),
        }
    user, pw = creds
    try:
        msg = EmailMessage()
        msg["From"] = user
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body, charset="utf-8")
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=context, timeout=45) as smtp:
            smtp.login(user, pw)
            smtp.send_message(msg)
        return {"ok": True, "skipped": False, "to": to}
    except Exception as exc:  # noqa: BLE001
        # Do not include the password in the error string.
        err = type(exc).__name__
        return {"ok": False, "skipped": False, "error": f"Gagal mengirim email ({err})."}


def send_alert(title: str, details: str, to: str = DEFAULT_TO) -> dict:
    subject = f"[Rahasia Dunia] Peringatan: {title}"
    body = (
        "Halo,\n\n"
        f"{details.strip()}\n\n"
        "Ini pesan otomatis dari bot poster Rahasia Dunia.\n"
        "— Grok Bot\n"
    )
    return send_email(subject, body, to=to)
