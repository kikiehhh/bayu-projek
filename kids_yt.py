#!/usr/bin/env python3
"""Kids Family daily pipeline: one long compilation (12-14.5 min, 16:9) and one
Short (<60 s, 9:16) of ORIGINAL kids songs, uploaded to the kids channel
(@kidsfamilyinc) with selfDeclaredMadeForKids=true.

Never touches the Rahasia Dunia token (YT_REFRESH_TOKEN) or its schedule: it
only reads YT_KIDS_REFRESH_TOKEN.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import kids_audio as ka
import kids_video as kv
from kids_songs import SONGS

BASE = Path(__file__).resolve().parent
STATE = BASE / "kids_posted.json"
WITA = timezone(timedelta(hours=8))
LONG_MIN, LONG_TARGET, LONG_MAX = 720.0, 735.0, 890.0   # YouTube: unverified channels <= 15:00
SHORT_MAX = 57.0
GREETING = "Halo teman teman! Ayo bernyanyi bersama Kids Family!"
GOODBYE = "Terima kasih sudah bernyanyi bersama kami. Sampai jumpa besok, dadah!"
CHANNEL_TAGS = ["lagu anak", "lagu anak indonesia", "lagu anak anak", "kids family", "kartun anak", "lagu anak original",
                "nursery rhymes indonesia", "lagu anak terbaru", "lagu anak ceria", "kartun lagu anak"]


def log(msg: str) -> None:
    print(f"[kids] {msg}", flush=True)


# --------------------------------------------------------------------- state

def load_state() -> dict:
    if STATE.is_file():
        try:
            return json.loads(STATE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {"long_cursor": 0, "short_cursor": 6, "days": {}}


def save_state(st: dict) -> None:
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def song_at(n: int) -> tuple[dict, int]:
    return SONGS[n % len(SONGS)], n // len(SONGS)


# ------------------------------------------------------------------- YouTube

def _creds() -> dict:
    sec = BASE / "secrets"
    cid = (os.environ.get("YT_CLIENT_ID") or "").strip()
    csec = (os.environ.get("YT_CLIENT_SECRET") or "").strip()
    rt = (os.environ.get("YT_KIDS_REFRESH_TOKEN") or "").strip()
    if not (cid and csec) and (sec / "yt_client.json").is_file():
        c = json.loads((sec / "yt_client.json").read_text())
        c = c.get("web") or c
        cid, csec = c["client_id"], c["client_secret"]
    if not rt and (sec / "yt_kids_token.json").is_file():
        rt = json.loads((sec / "yt_kids_token.json").read_text()).get("refresh_token", "")
    if not (cid and csec and rt):
        raise RuntimeError("Kredensial YouTube Kids belum lengkap (YT_CLIENT_ID/SECRET + YT_KIDS_REFRESH_TOKEN).")
    return {"client_id": cid, "client_secret": csec, "refresh_token": rt}


def _http(req: urllib.request.Request, timeout: int = 120) -> tuple[int, bytes, dict]:
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def access_token() -> str:
    c = _creds()
    data = urllib.parse.urlencode({**c, "grant_type": "refresh_token"}).encode()
    code, body, _ = _http(urllib.request.Request("https://oauth2.googleapis.com/token", data=data))
    j = json.loads(body or b"{}")
    if code != 200 or not j.get("access_token"):
        raise RuntimeError(f"Refresh token kids gagal: {j.get('error')} {j.get('error_description', '')}")
    return j["access_token"]


def channel_check(tok: str) -> dict:
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true",
                                 headers={"Authorization": f"Bearer {tok}"})
    code, body, _ = _http(req)
    items = json.loads(body or b"{}").get("items") or []
    if not items:
        raise RuntimeError("Tidak ada channel di token kids.")
    it = items[0]
    return {"id": it["id"], "title": it["snippet"]["title"], "handle": it["snippet"].get("customUrl")}


def upload(path: Path, title: str, desc: str, tags: list[str], tok: str, privacy: str = "public") -> dict:
    size = path.stat().st_size
    for synthetic in (True, False):
        meta = {
            "snippet": {"title": title[:100], "description": desc[:4900], "tags": tags[:25], "categoryId": "10",
                        "defaultLanguage": "id", "defaultAudioLanguage": "id"},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": True, "embeddable": True},
        }
        if synthetic:
            meta["status"]["containsSyntheticMedia"] = True
        req = urllib.request.Request(
            "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
            data=json.dumps(meta).encode(), method="POST",
            headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                     "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"})
        code, body, hdr = _http(req)
        if code == 400 and synthetic:
            log(f"init 400 with containsSyntheticMedia, retry without: {body[:200]!r}")
            continue
        if code != 200:
            raise RuntimeError(f"Init upload gagal HTTP {code}: {body[:300]!r}")
        loc = {k.lower(): v for k, v in hdr.items()}["location"]
        break
    last = None
    for attempt in range(3):
        with open(path, "rb") as fh:
            put = urllib.request.Request(loc, data=fh, method="PUT",
                                         headers={"Content-Length": str(size), "Content-Type": "video/mp4"})
            code, body, _ = _http(put, timeout=3600)
        if code in (200, 201):
            j = json.loads(body)
            return {"id": j["id"], "url": f"https://www.youtube.com/watch?v={j['id']}", "synthetic": synthetic}
        last = (code, body[:300])
        log(f"PUT attempt {attempt + 1} failed: {last}")
        time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"Upload gagal: {last}")


def video_status(tok: str, vid: str) -> dict:
    req = urllib.request.Request(
        f"https://www.googleapis.com/youtube/v3/videos?part=status,contentDetails,snippet&id={vid}",
        headers={"Authorization": f"Bearer {tok}"})
    code, body, _ = _http(req)
    items = json.loads(body or b"{}").get("items") or []
    if not items:
        return {}
    it = items[0]
    return {"privacy": it["status"].get("privacyStatus"), "madeForKids": it["status"].get("madeForKids"),
            "selfDeclared": it["status"].get("selfDeclaredMadeForKids"), "upload": it["status"].get("uploadStatus"),
            "rejection": it["status"].get("rejectionReason"), "duration": it["contentDetails"].get("duration"),
            "title": it["snippet"].get("title")}


# -------------------------------------------------------------------- build

def mmss(t: float) -> str:
    return f"{int(t) // 60}:{int(t) % 60:02d}"


def pick_long(cursor: int, forced: list[str] | None) -> list[tuple[dict, int, int]]:
    out, total, n = [], 11.5, cursor
    if forced:
        byid = {s["id"]: s for s in SONGS}
        return [(byid[i], 0, cursor + k) for k, i in enumerate(forced)]
    while total < LONG_TARGET:
        s, c = song_at(n)
        d = ka.song_duration(s, c, "long")
        if total + d > LONG_MAX:
            if total >= LONG_MIN:
                break
            n += 1
            continue
        out.append((s, c, n))
        total += d
        n += 1
        if len(out) > 12:
            break
    return out


def assemble(kind: str, picks: list[tuple[dict, int, int]], out_dir: Path) -> dict:
    """Render audio+video for a kind. Returns dict(path, duration, segments, stats)."""
    work = out_dir / f"work_{kind}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    long = kind == "long"
    plans = [ka.build_plan(s, c, kind) for s, c, _ in picks]
    segments, offsets = [], []
    t = 0.0
    greet = bye = None
    if long:
        greet = ka.speak(GREETING)
        bye = ka.speak(GOODBYE)
        gd = max(4.5, len(greet) / ka.SR + 1.4)
        segments.append({"type": "card", "t0": 0.0, "theme": "sunrise", "text": "Halo teman teman! Ayo bernyanyi!", "dur": gd})
        t = gd
    for (s, c, _), p in zip(picks, plans):
        offsets.append(t)
        segments.append({"type": "song", "t0": t, "theme": s["theme"], "plan": p, "title": s["title"],
                         "outro_text": "Ikuti Kids Family ya!" if not long else None, "dur": p["dur"]})
        t += p["dur"]
    if long:
        bd = max(5.0, len(bye) / ka.SR + 1.6)
        segments.append({"type": "card", "t0": t, "theme": "meadow", "text": "Terima kasih! Sampai jumpa besok!", "dur": bd})
        total = t + bd
    else:
        total = t
    log(f"{kind}: {len(plans)} songs, total {total:.1f}s ({mmss(total)})")
    if long and not (LONG_MIN - 1 <= total < 900):
        raise RuntimeError(f"Durasi video panjang di luar batas: {total:.1f}s")
    if not long and total >= 59:
        raise RuntimeError(f"Short terlalu panjang: {total:.1f}s")

    n = int((total + 3.0) * ka.SR)
    inst = np.zeros(n)
    for p, off in zip(plans, offsets):
        x = ka.render_instrumental(p)
        i = int(off * ka.SR)
        m = min(len(x), n - i)
        inst[i:i + m] += x[:m]
    sung = True
    stats = {}
    try:
        voc, stats = ka.render_vocals(plans, offsets, total + 2.0, work)
        voc_dry = voc
        voc = ka.vocal_fx(voc, work)
    except Exception as exc:  # karaoke fallback: instrumental + big lyrics
        log(f"WARN singing failed ({type(exc).__name__}: {exc}); falling back to karaoke-only audio")
        voc = voc_dry = np.zeros(n)
        sung = False
    speech = np.zeros(n)
    if long:
        ka._add(speech, 0.5, greet, 1.0)
        ka._add(speech, segments[-1]["t0"] + 0.6, bye, 1.0)
        ka._add(inst, 0.0, ka.bed(segments[0]["dur"], 60), 0.9)
        ka._add(inst, segments[-1]["t0"], ka.bed(segments[-1]["dur"], 60), 0.9)
    L = min(len(inst), len(voc), len(speech))
    mix = np.tanh(1.05 * (voc[:L] * (1.0 if sung else 0) + 0.55 * inst[:L] + 0.95 * speech[:L]))
    wav = work / "mix.wav"
    ka.write_wav(wav, mix)
    # envelope of the singing level per video frame for squash & stretch
    fps = 24
    hop = ka.SR // fps
    e = ka._env(np.pad(voc_dry, (0, hop)), hop)
    e = np.convolve(e, np.ones(3) / 3, mode="same")
    ref = np.percentile(e[e > 1e-4], 90) if (e > 1e-4).any() else 1.0
    env = np.clip(e / (ref + 1e-9), 0, 1)
    if not sung:  # no voice: bounce to the melody instead
        env = np.full(len(env), 0.5)
    W, H = (1280, 720) if long else (720, 1280)
    cart = kv.Cartoon(W, H, fps)
    out = out_dir / f"kids_{kind}.mp4"
    t0 = time.time()
    kv.render_video(cart, segments, total, env, wav, out, progress=log)
    log(f"{kind}: encoded in {time.time() - t0:.0f}s -> {out} ({out.stat().st_size / 1e6:.1f} MB)")
    return {"path": out, "duration": total, "segments": segments, "stats": stats, "sung": sung}


def long_meta(picks, res) -> tuple[str, str, list[str]]:
    titles = [s["title"] for s, _, _ in picks]
    head = "Lagu Anak Indonesia Ceria"
    title = f"{head} | " + ", ".join(titles[:3]) + " & Lainnya | Kids Family"
    while len(title) > 100 and len(titles) > 1:
        titles = titles[:-1]
        title = f"{head} | " + ", ".join(titles[:3]) + " | Kids Family"
    if len(title) > 100:
        title = f"{head} | Kids Family"
    lines = ["Nyanyi bareng Bear, Bunny, dan Chick! Kumpulan lagu anak Indonesia ceria dari Kids Family.", "",
             "Daftar lagu:"]
    for seg in res["segments"]:
        if seg["type"] == "song":
            lines.append(f"{mmss(seg['t0'])} {seg['title']}")
    lines += ["", "Semua lagu, lirik, dan musik di channel ini adalah karya original Kids Family. "
              "Suara menyanyi dan musik dibuat dengan bantuan komputer/AI, dan tidak memakai lagu orang lain.",
              "", "Video ini dibuat untuk anak-anak.", "",
              "#LaguAnak #LaguAnakIndonesia #KidsFamily #KartunAnak"]
    return title, "\n".join(lines), CHANNEL_TAGS


def short_meta(song: dict) -> tuple[str, str, list[str]]:
    title = f"{song['title']} | Lagu Anak Original #Shorts"
    desc = (f"{song['title']} - lagu anak original dari Kids Family. Nyanyi bareng Bear, Bunny, dan Chick!\n\n"
            "Lagu, lirik, dan musik original Kids Family (dibuat dengan bantuan komputer/AI).\n"
            "Video ini dibuat untuk anak-anak.\n\n#Shorts #LaguAnak #KidsFamily #KartunAnak")
    return title, desc, CHANNEL_TAGS + ["shorts"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["long", "short", "both"], default="both")
    ap.add_argument("--dry-run", action="store_true", help="render only, do not upload or change state")
    ap.add_argument("--force", action="store_true", help="upload even if today's video already exists")
    ap.add_argument("--out", default=str(BASE / "kids_out"))
    ap.add_argument("--songs", default="", help="comma-separated song ids (testing)")
    ap.add_argument("--privacy", default="public", choices=["public", "unlisted", "private"])
    args = ap.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    st = load_state()
    today = datetime.now(WITA).date().isoformat()
    day = st["days"].setdefault(today, {})
    forced = [x for x in args.songs.split(",") if x] or None
    tok = None
    if not args.dry_run:
        tok = access_token()
        ch = channel_check(tok)
        log(f"channel: {ch['title']} {ch['handle']} ({ch['id']})")
        if ch["handle"] and "kidsfamily" not in ch["handle"].lower():
            raise RuntimeError(f"Token menunjuk channel yang salah: {ch}")
    rc = 0
    kinds = ["long", "short"] if args.kind == "both" else [args.kind]
    for kind in kinds:
        if not args.dry_run and not args.force and day.get(kind, {}).get("id"):
            log(f"{kind}: sudah ada untuk {today} ({day[kind]['url']}), lewati")
            continue
        try:
            if kind == "long":
                picks = pick_long(st["long_cursor"], forced)
            else:
                cur = st["short_cursor"]
                picks = None
                for k in range(len(SONGS) * 2):
                    s, c = song_at(cur + k)
                    if forced:
                        s, c = {x["id"]: x for x in SONGS}[forced[0]], 0
                    if ka.song_duration(s, c, "short") <= SHORT_MAX:
                        picks = [(s, c, cur + k)]
                        break
                if not picks:
                    raise RuntimeError("Tidak ada lagu yang muat di bawah 57 detik.")
            log(f"{kind}: " + ", ".join(f"{s['id']}#c{c}" for s, c, _ in picks))
            res = assemble(kind, picks, out_dir)
            title, desc, tags = long_meta(picks, res) if kind == "long" else short_meta(picks[0][0])
            log(f"title: {title} | duration {res['duration']:.1f}s | sung={res['sung']} stats={res['stats']}")
            if args.dry_run:
                continue
            up = upload(res["path"], title, desc, tags, tok, args.privacy)
            vs = video_status(tok, up["id"])
            log(f"UPLOADED {kind}: {up['url']} status={vs}")
            if kind == "long":
                url = up["url"]
            else:
                url = f"https://www.youtube.com/shorts/{up['id']}"
            day[kind] = {"id": up["id"], "url": url, "title": title, "duration": round(res["duration"], 1),
                         "songs": [s["id"] for s, _, _ in picks], "sung": res["sung"], "status": vs}
            if kind == "long":
                st["long_cursor"] = picks[-1][2] + 1
            else:
                st["short_cursor"] = picks[0][2] + 1
            save_state(st)
        except Exception as exc:  # one kind failing must not block the other
            log(f"ERROR {kind}: {type(exc).__name__}: {exc}")
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
