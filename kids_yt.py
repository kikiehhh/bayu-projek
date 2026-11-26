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
import kids_video2 as kv
from kids_songs import SONGS
from kids_songs_en import SONGS_EN

BASE = Path(__file__).resolve().parent
STATE = BASE / "kids_posted.json"
WITA = timezone(timedelta(hours=8))
LONG_MIN, LONG_TARGET, LONG_MAX = 720.0, 735.0, 890.0   # YouTube: unverified channels <= 15:00
SHORT_MAX = 57.0
LIB = {"id": SONGS, "en": SONGS_EN}
TXT = {
    "id": {
        "greet_sing": ["Halo halo teman teman", "Mari bernyanyi bersama", "Loki Naila dan Syssi", "Ayo kita mulai"],
        "bye_sing": ["Terima kasih teman teman", "Sudah bernyanyi bersama", "Sampai jumpa besok lagi", "Dadah dadah semua"],
        "greet_card": "Halo teman teman! Ayo bernyanyi!", "bye_card": "Terima kasih! Sampai jumpa besok!",
        "subtitle": "Lagu baru Kids Family", "follow": "Ikuti Kids Family ya!",
    },
    "en": {
        "greet_sing": ["Hello hello all my friends", "Come and sing a song with us", "Loki Naila and Syssi", "Here we go let's start"],
        "bye_sing": ["Thank you thank you all my friends", "For singing songs with us today", "See you again tomorrow", "Bye bye bye for now"],
        "greet_card": "Hello friends! Let's sing!", "bye_card": "Thank you! See you tomorrow!",
        "subtitle": "A new Kids Family song", "follow": "Follow Kids Family!",
    },
}
CHANNEL_TAGS = {
    "id": ["lagu anak", "lagu anak indonesia", "lagu anak anak", "kids family", "kartun anak", "lagu anak original",
           "lagu anak terbaru", "lagu anak ceria", "kartun lagu anak", "loki naila syssi"],
    "en": ["kids songs", "nursery rhymes", "songs for kids", "kids family", "cartoon for kids", "original kids songs",
           "preschool songs", "toddler songs", "sing along", "loki naila syssi"],
}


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


def cur_key(kind: str, lang: str) -> str:
    return f"{kind}_cursor" + ("" if lang == "id" else f"_{lang}")


def save_state(st: dict) -> None:
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def song_at(n: int, lang: str = "id") -> tuple[dict, int]:
    lib = LIB[lang]
    return lib[n % len(lib)], n // len(lib)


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


def upload(path: Path, title: str, desc: str, tags: list[str], tok: str, privacy: str = "public", lang: str = "id") -> dict:
    size = path.stat().st_size
    for synthetic in (True, False):
        meta = {
            "snippet": {"title": title[:100], "description": desc[:4900], "tags": tags[:25], "categoryId": "10",
                        "defaultLanguage": lang, "defaultAudioLanguage": lang},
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


def pick_long(cursor: int, forced: list[str] | None, lang: str) -> list[tuple[dict, int, int]]:
    out, total, n = [], 2 * ka.build_chant(TXT[lang]["greet_sing"], lang).get("dur"), cursor
    if forced:
        byid = {s["id"]: s for s in LIB[lang]}
        return [(byid[i], 0, cursor + k) for k, i in enumerate(forced)]
    while total < LONG_TARGET:
        s, c = song_at(n, lang)
        d = ka.song_duration(s, c, "long")
        if total + d > LONG_MAX:
            if total >= LONG_MIN:
                break
            n += 1
            continue
        out.append((s, c, n))
        total += d
        n += 1
        if len(out) > 14:
            break
    return out


def pick_short(cursor: int, forced: list[str] | None, lang: str) -> list[tuple[dict, int, int]]:
    lib = LIB[lang]
    if forced:
        return [({x["id"]: x for x in lib}[forced[0]], 0, cursor)]
    for k in range(len(lib) * 2):
        s, c = song_at(cursor + k, lang)
        if ka.song_duration(s, c, "short") <= SHORT_MAX:
            return [(s, c, cursor + k)]
    raise RuntimeError("No song fits under 57 seconds.")


def assemble(kind: str, picks: list[tuple[dict, int, int]], out_dir: Path, lang: str, max_seconds: float | None = None) -> dict:
    """Render audio+video for a kind. Returns dict(path, duration, segments, stats)."""
    work = out_dir / f"work_{kind}_{lang}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    long = kind == "long"
    T = TXT[lang]
    plans = [ka.build_plan(s, c, kind) for s, c, _ in picks]
    segments, offsets = [], []
    all_plans = []
    t = 0.0
    if long:
        g = ka.build_chant(T["greet_sing"], lang, key=f"greet-{lang}")
        segments.append({"type": "song", "card": False, "t0": 0.0, "theme": "sunrise", "plan": g, "title": None,
                         "action": "wave", "dur": g["dur"]})
        all_plans.append((g, 0.0))
        t = g["dur"]
    for (s, c, _), p in zip(picks, plans):
        offsets.append(t)
        segments.append({"type": "song", "t0": t, "theme": s["theme"], "plan": p, "title": s["title"],
                         "subtitle": T["subtitle"], "outro_text": T["follow"] if not long else None, "dur": p["dur"],
                         "action": s.get("action")})
        all_plans.append((p, t))
        t += p["dur"]
    if long:
        b = ka.build_chant(T["bye_sing"], lang, root=59, bpm=96, key=f"bye-{lang}")
        segments.append({"type": "song", "card": False, "t0": t, "theme": "meadow", "plan": b, "title": None,
                         "action": "wave", "dur": b["dur"]})
        all_plans.append((b, t))
        total = t + b["dur"]
    else:
        total = t
    log(f"{kind}/{lang}: {len(plans)} songs, total {total:.1f}s ({mmss(total)})")
    if max_seconds is None:
        if long and not (LONG_MIN - 1 <= total < 900):
            raise RuntimeError(f"Long video duration out of range: {total:.1f}s")
        if not long and total >= 59:
            raise RuntimeError(f"Short too long: {total:.1f}s")
    else:
        total = min(total, max_seconds)

    n = int((total + 3.0) * ka.SR)
    inst = np.zeros(n)
    for p, off in all_plans:
        if off >= total:
            continue
        x = ka.render_instrumental(p, melody_gain=0.12)
        i = int(off * ka.SR)
        m = min(len(x), n - i)
        inst[i:i + m] += x[:m]
    sung = True
    stats = {}
    try:
        keep = [(p, o) for p, o in all_plans if o < total]
        voc, stats = ka.render_vocals([p for p, _ in keep], [o for _, o in keep], total + 2.0, work, progress=log)
        voc_dry = voc
        voc = ka.vocal_fx(voc, work)
    except Exception as exc:  # karaoke fallback: instrumental + big lyrics
        log(f"WARN singing failed ({type(exc).__name__}: {exc}); falling back to karaoke-only audio")
        voc = voc_dry = np.zeros(n)
        sung = False
    L = min(len(inst), len(voc))
    mix = np.tanh(1.05 * (voc[:L] * (1.0 if sung else 0) + 0.45 * inst[:L]))
    wav = work / "mix.wav"
    ka.write_wav(wav, mix)
    fps = 24
    hop = ka.SR // fps
    e = ka._env(np.pad(voc_dry, (0, hop)), hop)
    e = np.convolve(e, np.ones(3) / 3, mode="same")
    ref = np.percentile(e[e > 1e-4], 90) if (e > 1e-4).any() else 1.0
    env = np.clip(e / (ref + 1e-9), 0, 1)
    if not sung:
        env = np.full(len(env), 0.5)
    W, H = (1280, 720) if long else (720, 1280)
    out = out_dir / f"kids_{kind}_{lang}.mp4"
    t0 = time.time()
    kv.render_video(W, H, fps, lang, segments, total, env, wav, out, progress=log)
    log(f"{kind}/{lang}: encoded in {time.time() - t0:.0f}s -> {out} ({out.stat().st_size / 1e6:.1f} MB)")
    thumb = None
    if long:
        thumb = out_dir / f"kids_{kind}_{lang}_thumb.jpg"
        kv.make_thumbnail(picks[0][0]["theme"], picks[0][0]["title"], lang, thumb)
    return {"path": out, "duration": total, "segments": segments, "stats": stats, "sung": sung, "thumb": thumb}


CREDIT = "Vocal: Chiaki (DiffSinger voicebank, https://chiaki.ch)"


def long_meta(picks, res, lang: str) -> tuple[str, str, list[str]]:
    titles = [s["title"] for s, _, _ in picks]
    head = "Lagu Anak Indonesia Ceria" if lang == "id" else "Fun Kids Songs"
    more = "& Lainnya" if lang == "id" else "& More"
    title = f"{head} | " + ", ".join(titles[:3]) + f" {more} | Kids Family"
    while len(title) > 100 and len(titles) > 1:
        titles = titles[:-1]
        title = f"{head} | " + ", ".join(titles[:3]) + " | Kids Family"
    if len(title) > 100:
        title = f"{head} | Kids Family"
    if lang == "id":
        lines = ["Nyanyi bareng Loki si beruang, Naila si kelinci, dan Syssi si anak ayam! "
                 "Kumpulan lagu anak Indonesia ceria dari Kids Family.", "", "Daftar lagu:"]
    else:
        lines = ["Sing along with Loki the bear, Naila the bunny, and Syssi the chick! "
                 "A playlist of happy original kids songs from Kids Family.", "", "Songs:"]
    for seg in res["segments"]:
        if seg["type"] == "song":
            lines.append(f"{mmss(seg['t0'])} {seg['title']}")
    if lang == "id":
        lines += ["", "Semua lagu, lirik, dan musik di channel ini adalah karya original Kids Family. "
                  "Suara menyanyi dan musik dibuat dengan bantuan komputer/AI, dan tidak memakai lagu orang lain.",
                  CREDIT, "", "Video ini dibuat untuk anak-anak.", "",
                  "#LaguAnak #LaguAnakIndonesia #KidsFamily #KartunAnak"]
    else:
        lines += ["", "All songs, lyrics, and music on this channel are original Kids Family works. "
                  "The singing voice and music are made with computer/AI tools and do not use anyone else's songs.",
                  CREDIT, "", "This video is made for kids.", "",
                  "#KidsSongs #NurseryRhymes #KidsFamily #SingAlong"]
    return title, "\n".join(lines), CHANNEL_TAGS[lang]


def short_meta(song: dict, lang: str) -> tuple[str, str, list[str]]:
    if lang == "id":
        title = f"{song['title']} | Lagu Anak Original #Shorts"
        desc = (f"{song['title']} - lagu anak original dari Kids Family. Nyanyi bareng Loki, Naila, dan Syssi!\n\n"
                f"Lagu, lirik, dan musik original Kids Family (dibuat dengan bantuan komputer/AI).\n{CREDIT}\n"
                "Video ini dibuat untuk anak-anak.\n\n#Shorts #LaguAnak #KidsFamily #KartunAnak")
    else:
        title = f"{song['title']} | Original Kids Song #Shorts"
        desc = (f"{song['title']} - an original kids song from Kids Family. Sing along with Loki, Naila, and Syssi!\n\n"
                f"Original song, lyrics, and music by Kids Family (made with computer/AI tools).\n{CREDIT}\n"
                "This video is made for kids.\n\n#Shorts #KidsSongs #NurseryRhymes #KidsFamily")
    return title, desc, CHANNEL_TAGS[lang] + ["shorts"]


def set_thumbnail(tok: str, vid: str, path: Path) -> str:
    req = urllib.request.Request(
        f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}&uploadType=media",
        data=path.read_bytes(), method="POST",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "image/jpeg"})
    code, body, _ = _http(req)
    return "ok" if code == 200 else f"HTTP {code}: {body[:200]!r}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["long", "short", "both"], default="both")
    ap.add_argument("--lang", choices=["id", "en", "both"], default="both")
    ap.add_argument("--dry-run", action="store_true", help="render only, do not upload or change state")
    ap.add_argument("--force", action="store_true", help="upload even if today's video already exists")
    ap.add_argument("--out", default=str(BASE / "kids_out"))
    ap.add_argument("--songs", default="", help="comma-separated song ids (testing)")
    ap.add_argument("--max-seconds", type=float, default=None, help="cut the render (samples only, implies dry run)")
    ap.add_argument("--privacy", default="public", choices=["public", "unlisted", "private"])
    args = ap.parse_args()
    if args.max_seconds:
        args.dry_run = True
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
            raise RuntimeError(f"Token points at the wrong channel: {ch}")
    rc = 0
    kinds = ["long", "short"] if args.kind == "both" else [args.kind]
    langs = ["id", "en"] if args.lang == "both" else [args.lang]
    for lang in langs:
        for kind in kinds:
            slot = kind if lang == "id" else f"{kind}_{lang}"
            if not args.dry_run and not args.force and day.get(slot, {}).get("id"):
                log(f"{slot}: already posted for {today} ({day[slot]['url']}), skipping")
                continue
            try:
                ck = cur_key(kind, lang)
                st.setdefault(ck, 0 if kind == "long" else 6)
                picks = pick_long(st[ck], forced, lang) if kind == "long" else pick_short(st[ck], forced, lang)
                log(f"{slot}: " + ", ".join(f"{s['id']}#c{c}" for s, c, _ in picks))
                res = assemble(kind, picks, out_dir, lang, args.max_seconds)
                title, desc, tags = long_meta(picks, res, lang) if kind == "long" else short_meta(picks[0][0], lang)
                log(f"title: {title} | duration {res['duration']:.1f}s | sung={res['sung']} stats={res['stats']}")
                if args.dry_run:
                    continue
                # Refresh just before upload: a long render can outlast the 1-hour access token.
                tok = access_token()
                up = upload(res["path"], title, desc, tags, tok, args.privacy, lang)
                vs = video_status(tok, up["id"])
                log(f"UPLOADED {slot}: {up['url']} status={vs}")
                if res.get("thumb"):
                    log(f"thumbnail: {set_thumbnail(tok, up['id'], res['thumb'])}")
                url = up["url"] if kind == "long" else f"https://www.youtube.com/shorts/{up['id']}"
                day[slot] = {"id": up["id"], "url": url, "title": title, "duration": round(res["duration"], 1),
                             "songs": [s["id"] for s, _, _ in picks], "sung": res["sung"], "status": vs}
                st[ck] = (picks[-1][2] if kind == "long" else picks[0][2]) + 1
                save_state(st)
            except Exception as exc:  # one slot failing must not block the others
                log(f"ERROR {slot}: {type(exc).__name__}: {exc}")
                rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
