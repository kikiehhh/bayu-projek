#!/usr/bin/env python3
"""Daily Indonesian health report, plus one-shot alert emails.

Never prints tokens or app passwords.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import mailer
import youtube_upload

ZONE = ZoneInfo("Asia/Makassar")
ZONE_LABEL = "WITA"
GRAPH = "https://graph.facebook.com/v21.0"
DEFAULT_TO = "kiki.tanjung45@gmail.com"
BASE = Path(__file__).resolve().parent


def now() -> datetime:
    return datetime.now(ZONE)


def load_fb_token() -> tuple[str, str]:
    # Reuse post_one's precedence without importing the full poster side effects first.
    sys.path.insert(0, str(BASE))
    import post_one as poster  # noqa: WPS433
    settings = poster.load_settings()
    return settings.get("page_token") or "", settings.get("page_id") or poster.DEFAULT_PAGE_ID


def curl_json(url: str, timeout: int = 40) -> dict:
    import subprocess
    proc = subprocess.run(
        ["curl", "-sS", "-L", "-A", "fbreels-report/1.0", "--max-time", str(timeout), url],
        capture_output=True, text=True, timeout=timeout + 5,
    )
    try:
        return json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        return {}


def fb_debug(token: str) -> dict:
    if not token:
        return {"ok": False, "error": "Token halaman Facebook tidak ditemukan."}
    q = urllib.parse.urlencode({"input_token": token, "access_token": token})
    data = curl_json(f"{GRAPH}/debug_token?{q}")
    info = data.get("data") if isinstance(data.get("data"), dict) else {}
    if not info:
        err = (data.get("error") or {}).get("message") or "debug_token gagal"
        return {"ok": False, "error": str(err)}
    expires = int(info.get("expires_at") or 0)
    data_exp = int(info.get("data_access_expires_at") or 0)
    valid = bool(info.get("is_valid"))
    warn = None
    horizon = now() + timedelta(days=30)

    def fmt(ts: int) -> str:
        if not ts:
            return "tidak kedaluwarsa (0)"
        dt = datetime.fromtimestamp(ts, tz=ZONE)
        return dt.strftime("%Y-%m-%d %H:%M ") + ZONE_LABEL

    def due(ts: int) -> bool:
        if not ts:
            return False
        return datetime.fromtimestamp(ts, tz=ZONE) <= horizon

    if not valid:
        warn = "Token Facebook tidak valid."
    elif due(data_exp):
        warn = "Akses data token Facebook akan kedaluwarsa dalam kurang dari 30 hari."
    elif due(expires):
        warn = "Token Facebook akan kedaluwarsa dalam kurang dari 30 hari."
    return {
        "ok": valid,
        "valid": valid,
        "expires_at": expires,
        "expires_at_label": fmt(expires),
        "data_access_expires_at": data_exp,
        "data_access_label": fmt(data_exp),
        "warn": warn,
        "error": None if valid else "Token Facebook tidak valid.",
    }


def yt_health() -> dict:
    creds = youtube_upload.load_yt_credentials(BASE)
    if not creds:
        return {
            "ok": False,
            "skipped": True,
            "error": "Rahasia YouTube belum diisi.",
            "warn": None,
        }
    access, err = youtube_upload.refresh_access_token(creds)
    if not access:
        kind = (err or {}).get("kind")
        msg = (err or {}).get("error") or "Gagal refresh token Google."
        return {"ok": False, "kind": kind, "error": msg, "warn": msg}
    channel = youtube_upload.fetch_channel_stats(access)
    return {
        "ok": True,
        "kind": "ok",
        "warn": None,
        "error": None,
        "channel": channel,
        # Video stats for yesterday's posts are filled in format_report
        # using a fresh token so we do not pass the access token around.
    }


def load_posted() -> list[dict]:
    path = BASE / "posted.json"
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return data if isinstance(data, list) else []


def parse_ts(value: str) -> datetime | None:
    raw = (value or "").strip()
    if not raw:
        return None
    try:
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZONE)
        return dt.astimezone(ZONE)
    except ValueError:
        return None


def yesterdays_posts(records: list[dict], day: datetime) -> list[dict]:
    start = day.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    out = []
    for rec in records:
        ts = parse_ts(str(rec.get("timestamp") or rec.get("posted_at") or ""))
        if ts is None:
            continue
        if start <= ts < end:
            out.append(rec)
    return out


def fb_stats(token: str, rec: dict) -> str:
    if not token:
        return ""
    bits = []
    reel_id = str(rec.get("reel_id") or "")
    post_id = str(rec.get("reel_post_id") or "")
    # Try several lightweight fields; skip quietly if the API refuses.
    if reel_id:
        q = urllib.parse.urlencode({
            "fields": "views,likes.summary(true)",
            "access_token": token,
        })
        data = curl_json(f"{GRAPH}/{reel_id}?{q}")
        if isinstance(data.get("views"), (int, float)):
            bits.append(f"tayangan Reel {int(data['views'])}")
        likes = (data.get("likes") or {}).get("summary") or {}
        if isinstance(likes, dict) and likes.get("total_count") is not None:
            bits.append(f"suka {likes.get('total_count')}")
    if post_id:
        q = urllib.parse.urlencode({
            "fields": "reactions.summary(true),comments.summary(true)",
            "access_token": token,
        })
        data = curl_json(f"{GRAPH}/{post_id}?{q}")
        rx = (data.get("reactions") or {}).get("summary") or {}
        if isinstance(rx, dict) and rx.get("total_count") is not None:
            bits.append(f"reaksi {rx.get('total_count')}")
        cm = (data.get("comments") or {}).get("summary") or {}
        if isinstance(cm, dict) and cm.get("total_count") is not None:
            bits.append(f"komentar {cm.get('total_count')}")
    return ", ".join(bits)


def format_report(fb: dict, yt: dict, posts: list[dict], token: str, day: datetime) -> tuple[str, str, bool]:
    """Returns subject, body, needs_alert."""
    label = day.strftime("%d %b %Y")
    subject = f"[Rahasia Dunia] Laporan harian {label}"
    lines = [
        f"Laporan harian Rahasia Dunia — {label} ({ZONE_LABEL})",
        "",
        "1) Kesehatan token",
        "",
    ]
    alert = False
    if fb.get("ok"):
        lines.append(f"- Facebook: valid. Kedaluwarsa token: {fb.get('expires_at_label')}.")
        lines.append(f"  Data access: {fb.get('data_access_label')}.")
        if fb.get("warn"):
            lines.append(f"  PERINGATAN: {fb['warn']}")
            alert = True
    else:
        lines.append(f"- Facebook: BERMASALAH. {fb.get('error') or fb.get('warn') or 'tidak diketahui'}")
        alert = True
    lines.append("")
    if yt.get("ok"):
        lines.append("- YouTube / Gmail OAuth: refresh token berhasil (aplikasi mode Production).")
        if yt.get("warn"):
            lines.append(f"  Catatan: {yt['warn']}")
    elif yt.get("skipped"):
        lines.append(f"- YouTube: dilewati. {yt.get('error')}")
    else:
        lines.append(f"- YouTube: BERMASALAH. {yt.get('error')}")
        alert = True
        if yt.get("kind") == "invalid_grant":
            lines.append("  (Aplikasi sudah Production; invalid_grant biasanya berarti otorisasi dicabut atau token lama. Perlu OAuth ulang.)")
    lines += ["", "2) Unggahan kemarin", ""]
    if not posts:
        lines.append("- Tidak ada unggahan yang tercatat kemarin.")
    else:
        for rec in posts:
            hook = rec.get("hook") or rec.get("fact_id") or "(tanpa judul)"
            ts = rec.get("timestamp") or ""
            lines.append(f"- {hook}")
            if ts:
                lines.append(f"  Waktu: {ts}")
            if rec.get("reel_url"):
                lines.append(f"  Facebook Reel: {rec['reel_url']}")
            yt_rec = rec.get("youtube") or {}
            if yt_rec.get("url"):
                priv = yt_rec.get("privacy_status") or "?"
                extra = " (dikunci private)" if yt_rec.get("locked_private") else ""
                lines.append(f"  YouTube ({priv}{extra}): {yt_rec['url']}")
            ttk = rec.get("tiktok") or {}
            if ttk.get("publish_id") or ttk.get("url"):
                lines.append(f"  TikTok: {ttk.get('url') or ttk.get('publish_id')}")
            ig = rec.get("instagram") or {}
            if ig.get("url") or ig.get("media_id"):
                lines.append(f"  Instagram: {ig.get('url') or ig.get('media_id')}")
            stats = fb_stats(token, rec)
            if stats:
                lines.append(f"  Statistik FB: {stats}")
            yt_rec = rec.get("youtube") or {}
            ytid = yt_rec.get("video_id") or yt_rec.get("id") or ""
            if ytid and yt.get("ok"):
                # Filled below if we have a stats map; otherwise left for section 3.
                rec["_yt_id"] = ytid
            lines.append("")
    # Channel + per-video stats (youtube.readonly).
    lines += ["3) Statistik YouTube", ""]
    ch = (yt.get("channel") or {}) if yt.get("ok") else {}
    if not yt.get("ok"):
        if yt.get("skipped"):
            lines.append(f"- Dilewati: {yt.get('error') or 'rahasia YouTube belum diisi.'}")
        else:
            lines.append(f"- Tidak bisa diambil: {yt.get('error') or 'token bermasalah.'}")
    elif ch.get("ok"):
        title = ch.get("title") or "kanal"
        views = ch.get("view_count")
        subs = ch.get("subscriber_count")
        vids = ch.get("video_count")
        lines.append(f"- Kanal: {title}")
        if views is not None:
            lines.append(f"- Total tayangan kanal: {views:,}".replace(",", "."))
        if ch.get("subscribers_hidden"):
            lines.append("- Subscriber: disembunyikan oleh kanal.")
        elif subs is not None:
            lines.append(f"- Subscriber: {subs:,}".replace(",", "."))
        if vids is not None:
            lines.append(f"- Jumlah video: {vids:,}".replace(",", "."))
    else:
        lines.append(f"- Statistik kanal gagal: {ch.get('error') or 'tidak diketahui'}")
    # Per-video stats for yesterday's uploads.
    yt_ids = []
    for rec in posts:
        ytid = (rec.get("youtube") or {}).get("video_id") or (rec.get("youtube") or {}).get("id")
        if ytid:
            yt_ids.append((rec, str(ytid)))
    if yt.get("ok") and yt_ids:
        creds = youtube_upload.load_yt_credentials(BASE)
        access, _err = youtube_upload.refresh_access_token(creds) if creds else (None, {})
        if access:
            lines.append("- Tayangan video kemarin:")
            for rec, ytid in yt_ids:
                st = youtube_upload.fetch_video_stats(access, ytid)
                hook = rec.get("hook") or rec.get("fact_id") or ytid
                if st.get("ok"):
                    bits = []
                    if st.get("view_count") is not None:
                        bits.append(f"tayangan {st['view_count']}")
                    if st.get("like_count") is not None:
                        bits.append(f"suka {st['like_count']}")
                    if st.get("comment_count") is not None:
                        bits.append(f"komentar {st['comment_count']}")
                    lines.append(f"  · {hook}: " + (", ".join(bits) if bits else "tidak ada angka"))
                else:
                    lines.append(f"  · {hook}: gagal dibaca")
    elif yt.get("ok") and posts:
        lines.append("- Tidak ada ID video YouTube pada unggahan kemarin.")
    lines += [
        "",
        "Ini pesan otomatis dari bot poster Rahasia Dunia.",
        "— Grok Bot",
        "",
    ]
    return subject, "\n".join(lines), alert


def run_daily() -> int:
    token, _page = load_fb_token()
    fb = fb_debug(token)
    yt = yt_health()
    yesterday = (now() - timedelta(days=1))
    posts = yesterdays_posts(load_posted(), yesterday)
    subject, body, _alert = format_report(fb, yt, posts, token, yesterday)
    result = mailer.send_email(subject, body)
    print(f"REPORT_EMAIL_OK={int(bool(result.get('ok')))}", flush=True)
    print(f"REPORT_EMAIL_SKIPPED={int(bool(result.get('skipped')))}", flush=True)
    if result.get("via"):
        print(f"REPORT_EMAIL_VIA={result.get('via')}", flush=True)
    if result.get("kind"):
        print(f"REPORT_EMAIL_KIND={result.get('kind')}", flush=True)
    if result.get("error"):
        print(f"REPORT_EMAIL_ERROR={result['error']}", flush=True)
    # Also write job summary if running in Actions.
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        try:
            Path(summary).write_text("## Laporan harian\n\n```\n" + body + "\n```\n", encoding="utf-8")
        except OSError:
            pass
    # Keep the scheduled job green if only email delivery failed; the
    # error is still written to the log and job summary.
    return 0


def run_alert(title: str, details: str) -> int:
    result = mailer.send_alert(title, details)
    print(f"ALERT_EMAIL_OK={int(bool(result.get('ok')))}", flush=True)
    print(f"ALERT_EMAIL_SKIPPED={int(bool(result.get('skipped')))}", flush=True)
    if result.get("error"):
        print(f"ALERT_EMAIL_ERROR={result['error']}", flush=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Daily report or alert email")
    p.add_argument("--alert", action="store_true", help="Send an immediate alert instead of the daily digest")
    p.add_argument("--title", default="Job poster gagal")
    p.add_argument("--details", default="Workflow poster gagal. Periksa tab Actions di repositori.")
    args = p.parse_args(argv)
    if args.alert:
        return run_alert(args.title, args.details)
    return run_daily()


if __name__ == "__main__":
    raise SystemExit(main())
