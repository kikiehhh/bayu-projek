#!/usr/bin/env python3
"""Download one Pixabay clip and publish it to the Rahasia dunia Page as a Reel and a Story."""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent
SECRETS = BASE / "secrets"
TOKEN_PATH = SECRETS / "page_token"
POSTED_PATH = BASE / "posted.json"
LOG_PATH = BASE / "post.log"

DEFAULT_PAGE_ID = "1541912895665344"
PAGE_ID = DEFAULT_PAGE_ID
MUSIC_DIR = BASE / "music"
MUSIC_EXTS = {".mp3", ".m4a", ".aac", ".wav", ".ogg", ".flac", ".opus"}
FADE_SEC = 1.5
TARGET_LUFS = -16.0
GRAPH = "https://graph.facebook.com/v21.0"
ZONE = ZoneInfo("Asia/Makassar")
ZONE_LABEL = "WITA"

THEMES: dict[str, list[str]] = {
    "space": ["space", "galaxy", "universe"],
    "mystery": ["mystery", "dark", "fog", "abandoned"],
    "nature": ["nature", "forest", "waterfall", "mountains"],
    "ocean": ["ocean", "underwater", "sea", "waves"],
}

CAPTIONS: dict[str, list[str]] = {
    "space": [
        "Di luar sana, masih banyak yang belum kita pahami.",
        "Langit malam menyimpan rahasia yang tak terduga.",
        "Galaksi ini lebih luas dari yang kita bayangkan.",
        "Di antara bintang-bintang, kita hanya setitik debu.",
    ],
    "mystery": [
        "Ada yang tersembunyi di balik kabut ini.",
        "Tidak semua yang gelap berarti kosong.",
        "Tempat ini menyimpan cerita yang tak pernah diceritakan.",
        "Semakin lama dipandang, semakin banyak yang terasa janggal.",
    ],
    "nature": [
        "Alam selalu punya cara untuk membuat kita terdiam.",
        "Di hutan, waktu seperti berjalan pelan.",
        "Keindahan seperti ini tak butuh banyak kata.",
        "Di sini, dunia terasa lebih jujur.",
    ],
    "ocean": [
        "Di bawah permukaan, dunia lain sedang bergerak.",
        "Laut menyimpan lebih banyak rahasia daripada daratan.",
        "Gelombang ini sudah mengembara lebih jauh dari kita.",
        "Yang terlihat di permukaan hanyalah sebagian kecil ceritanya.",
    ],
}

HASHTAGS: dict[str, str] = {
    "space": "#RahasiaDunia #LuarAngkasa #Galaksi #Universe",
    "mystery": "#RahasiaDunia #Misteri #Tersembunyi",
    "nature": "#RahasiaDunia #Alam #Nature",
    "ocean": "#RahasiaDunia #Laut #Ocean",
}

MIN_PREF_SEC = 8
MAX_PREF_SEC = 60
MAX_OUT_SEC = 60
CURL_UA = "fbreels-poster/1.0"


class PostError(Exception):
    pass


def now_wita() -> datetime:
    return datetime.now(ZONE)


def ts() -> str:
    return now_wita().strftime("%Y-%m-%d %H:%M:%S") + f" {ZONE_LABEL}"


def iso_now() -> str:
    return now_wita().isoformat(timespec="seconds")


_SECRETS_TO_SCRUB: list[str] = []


def register_secret(value: str | None) -> None:
    if value and value not in _SECRETS_TO_SCRUB:
        _SECRETS_TO_SCRUB.append(value)


def scrub(text: str) -> str:
    text = str(text)
    for secret in _SECRETS_TO_SCRUB:
        if secret:
            text = text.replace(secret, "***")
    text = re.sub(r"(access_token=)[^&\s]+", r"\1***", text, flags=re.I)
    text = re.sub(r"(OAuth\s+)\S+", r"\1***", text, flags=re.I)
    text = re.sub(r"([?&]key=)[^&\s]+", r"\1***", text, flags=re.I)
    return text


def log(level: str, msg: str) -> None:
    line = f"{ts()} [{level}] {scrub(msg)}"
    try:
        with LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass
    print(line, flush=True)


def load_config_file() -> dict:
    path = BASE / "config.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        log("WARN", f"config.json unreadable: {exc}")
        return {}
    return data if isinstance(data, dict) else {}


def _first(*values: str) -> str:
    for v in values:
        if v and str(v).strip():
            return str(v).strip()
    return ""


def load_settings() -> dict:
    """Prefer env (FB_PAGE_TOKEN, PAGE_ID, PIXABAY_API_KEY) when set, else config.json / secrets.

    On the local box, secrets/page_token still wins over a stale FB_PAGE_TOKEN in the
    shell, unless GITHUB_ACTIONS=true (where only env secrets exist).
    """
    global PAGE_ID
    cfg = load_config_file()
    env_page = (os.environ.get("PAGE_ID") or os.environ.get("FB_PAGE_ID") or "").strip()
    env_token = (os.environ.get("FB_PAGE_TOKEN") or "").strip()
    env_pix = (os.environ.get("PIXABAY_API_KEY") or "").strip()
    cfg_page = str(cfg.get("page_id") or "").strip()
    cfg_token = str(cfg.get("page_token") or "").strip()
    cfg_pix = str(cfg.get("pixabay_api_key") or cfg.get("pixabay_key") or "").strip()
    file_token = TOKEN_PATH.read_text(encoding="utf-8").strip() if TOKEN_PATH.is_file() else ""
    in_actions = (os.environ.get("GITHUB_ACTIONS") or "").lower() == "true"

    page_id = _first(env_page, cfg_page, DEFAULT_PAGE_ID)
    pix_key = _first(env_pix, cfg_pix)
    if in_actions:
        token = _first(env_token, cfg_token, file_token)
    else:
        # Local/box: permanent page token file outranks a leftover user token in env.
        token = _first(file_token, cfg_token, env_token)

    PAGE_ID = page_id
    register_secret(token)
    register_secret(pix_key)
    return {"page_id": page_id, "page_token": token, "pixabay_api_key": pix_key}


def load_token() -> str:
    settings = load_settings()
    token = settings["page_token"]
    if not token:
        raise PostError(
            "Page token missing. Isi page_token di config.json, atau simpan di secrets/page_token, "
            "atau set FB_PAGE_TOKEN."
        )
    return token


def load_pixabay_key() -> str:
    settings = load_settings()
    key = settings["pixabay_api_key"]
    if not key:
        raise PostError(
            "PIXABAY_API_KEY is not set. Isi pixabay_api_key di config.json, "
            "atau jalankan via bash -lc agar env-nya terisi."
        )
    return key


def load_posted() -> list[dict]:
    if not POSTED_PATH.is_file():
        return []
    try:
        data = json.loads(POSTED_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        log("WARN", f"Could not read posted.json, starting fresh: {exc}")
        return []
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("posted"), list):
        return data["posted"]
    return []


def posted_ids(records: list[dict]) -> set[int]:
    ids: set[int] = set()
    for rec in records:
        try:
            ids.add(int(rec["id"]))
        except (KeyError, TypeError, ValueError):
            continue
    return ids


def save_posted(records: list[dict]) -> None:
    tmp = POSTED_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(POSTED_PATH)


def curl(args: list[str], timeout: int = 180, raw: bool = False) -> str:
    cmd = ["curl", "-sS", "-L", "-A", CURL_UA, "--fail-with-body", *args]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise PostError(f"curl timed out after {timeout}s") from exc
    out = proc.stdout or ""
    err = proc.stderr or ""
    if proc.returncode != 0:
        snippet = scrub((out or err or "").strip().replace("\n", " "))[:400]
        raise PostError(f"curl failed (exit {proc.returncode}): {snippet}")
    return out if raw else out


def curl_json(args: list[str], timeout: int = 180) -> dict:
    out = curl(args, timeout=timeout)
    if not out.strip():
        return {}
    try:
        data = json.loads(out)
    except json.JSONDecodeError as exc:
        raise PostError(f"Non-JSON response: {scrub(out)[:300]}") from exc
    if not isinstance(data, dict):
        raise PostError(f"Unexpected JSON type: {type(data).__name__}")
    return data


def graph_error(data: dict) -> str | None:
    err = data.get("error")
    if not isinstance(err, dict):
        return None
    parts = [str(err.get("message") or "Graph API error")]
    if err.get("code") is not None:
        parts.append(f"code={err['code']}")
    if err.get("error_subcode") is not None:
        parts.append(f"subcode={err['error_subcode']}")
    return ", ".join(parts)


def pixabay_search(api_key: str, query: str) -> list[dict]:
    url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
        {
            "key": api_key,
            "q": query,
            "per_page": 50,
            "safesearch": "true",
        }
    )
    data = curl_json([url], timeout=60)
    if data.get("error"):
        raise PostError(f"Pixabay error: {data.get('error')}")
    hits = data.get("hits") or []
    if not isinstance(hits, list):
        raise PostError("Pixabay returned an unexpected hits payload")
    return hits


def duration_of(hit: dict) -> float:
    try:
        return float(hit.get("duration") or 0)
    except (TypeError, ValueError):
        return 0.0


def pick_video_url(hit: dict) -> str:
    videos = hit.get("videos") or {}
    for quality in ("large", "medium"):
        info = videos.get(quality) or {}
        url = info.get("url")
        size = int(info.get("size") or 0)
        if url and (quality == "medium" or size == 0 or size <= 80 * 1024 * 1024):
            return str(url)
        if url and quality == "large" and size > 80 * 1024 * 1024:
            log("INFO", f"Pixabay large file is {size} bytes, preferring medium")
            continue
    raise PostError(f"No large/medium download URL for Pixabay id={hit.get('id')}")


def filter_hits(hits: list[dict], used: set[int], lo: int, hi: int) -> list[dict]:
    out = []
    for hit in hits:
        try:
            hid = int(hit["id"])
        except (KeyError, TypeError, ValueError):
            continue
        if hid in used:
            continue
        dur = duration_of(hit)
        if dur < lo or dur > hi:
            continue
        videos = hit.get("videos") or {}
        if not (videos.get("large") or videos.get("medium")):
            continue
        out.append(hit)
    random.shuffle(out)
    return out


def collect_candidates(api_key: str, used: set[int], forced_theme: str | None = None) -> tuple[str, str, list[dict]]:
    theme_names = list(THEMES.keys())
    random.shuffle(theme_names)
    if forced_theme and forced_theme in THEMES:
        theme_names = [forced_theme] + [t for t in theme_names if t != forced_theme]
    first_theme = theme_names[0]
    first_query = random.choice(THEMES[first_theme])
    # Search the chosen theme first (random keyword), then remaining keywords/themes.
    search_plan: list[tuple[str, str]] = [(first_theme, first_query)]
    for kw in THEMES[first_theme]:
        if kw != first_query:
            search_plan.append((first_theme, kw))
    for theme in theme_names[1:]:
        kws = list(THEMES[theme])
        random.shuffle(kws)
        for kw in kws:
            search_plan.append((theme, kw))

    preferred: dict[tuple[str, str], list[dict]] = {}
    loose: dict[tuple[str, str], list[dict]] = {}
    seen_queries = set()
    for theme, query in search_plan:
        key = (theme, query)
        if key in seen_queries:
            continue
        seen_queries.add(key)
        try:
            hits = pixabay_search(api_key, query)
        except PostError as exc:
            log("WARN", f"Pixabay search failed for theme={theme} query={query}: {exc}")
            continue
        pref = filter_hits(hits, used, MIN_PREF_SEC, MAX_PREF_SEC)
        log("INFO", f"Pixabay theme={theme} query={query} hits={len(hits)} preferred={len(pref)}")
        if pref:
            preferred[key] = pref
            # Return as soon as the first planned search (or later) has preferred clips.
            if key == (first_theme, first_query) or preferred:
                # Keep a second clip from this result for the retry.
                return theme, query, pref
        loose[key] = filter_hits(hits, used, 3, 180)

    if preferred:
        (theme, query), hits = next(iter(preferred.items()))
        return theme, query, hits

    for (theme, query), hits in loose.items():
        if hits:
            log("WARN", f"No 8-60s unused clips; falling back to other durations theme={theme} query={query}")
            return theme, query, hits

    raise PostError("No unused Pixabay clips found across all themes")


def download(url: str, dest: Path) -> None:
    log("INFO", f"Downloading clip to {dest.name}")
    # Write to dest directly; do not log the URL if it ever contains a token-like query.
    curl(["-o", str(dest), url], timeout=180, raw=True)
    if not dest.is_file() or dest.stat().st_size < 1000:
        raise PostError("Downloaded file is missing or too small")


def ffprobe(path: Path, args: list[str]) -> str:
    cmd = ["ffprobe", "-v", "error", *args, str(path)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        raise PostError(f"ffprobe failed: {scrub(proc.stderr or proc.stdout or '')[:300]}")
    return (proc.stdout or "").strip()


def has_audio_stream(path: Path) -> bool:
    out = ffprobe(
        path,
        ["-select_streams", "a:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0"],
    )
    return bool(out)


def media_duration(path: Path) -> float:
    out = ffprobe(
        path,
        ["-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1"],
    )
    try:
        return float(out)
    except ValueError as exc:
        raise PostError(f"Could not read duration: {out!r}") from exc


def pick_music(theme: str) -> Path | None:
    folder = MUSIC_DIR / theme
    if not folder.is_dir():
        return None
    files = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in MUSIC_EXTS]
    if not files:
        return None
    return random.choice(files)


def _loudnorm_filter() -> str:
    return f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11"


def convert_vertical(src: Path, dest: Path, theme: str | None = None) -> str | None:
    audio = has_audio_stream(src)
    dur = media_duration(src)
    out_dur = min(dur, MAX_OUT_SEC) if dur > 0 else MAX_OUT_SEC
    music = pick_music(theme) if theme else None
    if music:
        log("INFO", f"Background music={music.name} theme={theme}")
    log("INFO", f"Converting to 1080x1920 duration={out_dur:.1f}s clip_audio={audio} music={bool(music)}")
    fade = min(FADE_SEC, max(0.2, out_dur / 3))
    fade_out_st = max(0.0, out_dur - fade)
    video_filter = (
        "[0:v]split=2[orig][blur];"
        "[blur]scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,gblur=sigma=25[bg];"
        "[orig]scale=1080:1920:force_original_aspect_ratio=decrease[fg];"
        "[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v]"
    )
    if music and audio:
        audio_filter = (
            f"[0:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"volume=0.3,atrim=0:{out_dur:.3f},asetpts=PTS-STARTPTS[va];"
            f"[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"atrim=0:{out_dur:.3f},asetpts=PTS-STARTPTS,volume=0.7[m];"
            f"[va][m]amix=inputs=2:duration=first:dropout_transition=0,"
            f"afade=t=in:st=0:d={fade:.3f},"
            f"afade=t=out:st={fade_out_st:.3f}:d={fade:.3f},"
            f"{_loudnorm_filter()}[a]"
        )
    elif music:
        audio_filter = (
            f"[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"atrim=0:{out_dur:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d={fade:.3f},"
            f"afade=t=out:st={fade_out_st:.3f}:d={fade:.3f},"
            f"{_loudnorm_filter()}[a]"
        )
    else:
        audio_filter = None

    def run_ffmpeg(use_loudnorm: bool) -> subprocess.CompletedProcess:
        a_filter = audio_filter
        if a_filter and not use_loudnorm:
            a_filter = a_filter.replace("," + _loudnorm_filter(), "")
        fc = video_filter if not a_filter else video_filter + ";" + a_filter
        cmd = ["ffmpeg", "-y", "-i", str(src)]
        if music:
            cmd += ["-stream_loop", "-1", "-i", str(music)]
        elif not audio:
            cmd += [
                "-f", "lavfi",
                "-t", f"{out_dur:.3f}",
                "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            ]
        cmd += ["-t", f"{out_dur:.3f}", "-filter_complex", fc, "-map", "[v]"]
        if music or audio_filter:
            cmd += ["-map", "[a]"]
        elif audio:
            cmd += ["-map", "0:a"]
        else:
            cmd += ["-map", "1:a"]
        cmd += [
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "20",
            "-profile:v", "high",
            "-level", "4.1",
            "-pix_fmt", "yuv420p",
            "-r", "30",
            "-c:a", "aac",
            "-b:a", "128k",
            "-ar", "44100",
            "-ac", "2",
            "-shortest",
            "-movflags", "+faststart",
            str(dest),
        ]
        return subprocess.run(cmd, capture_output=True, text=True, timeout=240)

    proc = run_ffmpeg(True)
    if proc.returncode != 0 and music:
        log("WARN", "ffmpeg with loudnorm failed, retrying without loudnorm")
        proc = run_ffmpeg(False)
    if proc.returncode != 0 or not dest.is_file() or dest.stat().st_size < 1000:
        err = scrub((proc.stderr or "")[-500:])
        raise PostError(f"ffmpeg failed: {err}")
    log("INFO", f"Converted file size={dest.stat().st_size} bytes")
    return music.name if music else None


def build_caption(theme: str) -> str:
    line = random.choice(CAPTIONS[theme])
    tags = HASHTAGS[theme]
    return f"{line}\n\n{tags}\n\nVideo: Pixabay\nMusik: FreePD (CC0)"


def graph_post_form(path: str, token: str, fields: dict[str, str], timeout: int = 60) -> dict:
    url = f"{GRAPH}{path}"
    args = ["-X", "POST", url, "-F", f"access_token={token}"]
    for key, value in fields.items():
        args += ["-F", f"{key}={value}"]
    data = curl_json(args, timeout=timeout)
    err = graph_error(data)
    if err:
        raise PostError(err)
    return data


def graph_get(path: str, token: str, fields: str | None = None, timeout: int = 30) -> dict:
    params = {"access_token": token}
    if fields:
        params["fields"] = fields
    url = f"{GRAPH}{path}?" + urllib.parse.urlencode(params)
    try:
        data = curl_json([url], timeout=timeout)
    except PostError:
        return {}
    if graph_error(data):
        return {}
    return data


def rupload(upload_url: str, token: str, video_path: Path) -> dict:
    size = video_path.stat().st_size
    # Upload can take a while for larger clips.
    data = curl_json(
        [
            "-X", "POST",
            upload_url,
            "-H", f"Authorization: OAuth {token}",
            "-H", "offset: 0",
            "-H", f"file_size: {size}",
            "-H", "Content-Type: application/octet-stream",
            "--data-binary", f"@{video_path}",
        ],
        timeout=300,
    )
    err = graph_error(data)
    if err:
        raise PostError(f"rupload failed: {err}")
    # Success is usually {"success": true}. Some responses nest a status object instead.
    if data.get("success") is False:
        raise PostError(f"rupload rejected the file: {scrub(json.dumps(data))[:300]}")
    return data


def start_upload(token: str, edge: str) -> tuple[str, str]:
    data = graph_post_form(f"/{PAGE_ID}/{edge}", token, {"upload_phase": "start"})
    video_id = str(data.get("video_id") or "")
    upload_url = str(data.get("upload_url") or "")
    if not video_id or not upload_url:
        raise PostError(f"{edge} start did not return video_id/upload_url: {scrub(json.dumps(data))[:300]}")
    return video_id, upload_url


def wait_uploaded(token: str, video_id: str) -> None:
    """Best-effort wait until the uploading phase is complete; do not fail hard here."""
    deadline = time.time() + 90
    while time.time() < deadline:
        data = graph_get(f"/{video_id}", token, "status")
        status = data.get("status") if isinstance(data.get("status"), dict) else {}
        uploading = status.get("uploading_phase") if isinstance(status.get("uploading_phase"), dict) else {}
        phase = str(uploading.get("status") or "").lower()
        if phase in {"complete", "completed"}:
            return
        if phase in {"error", "failed"}:
            raise PostError(f"Upload processing error for {video_id}: {scrub(json.dumps(status))[:300]}")
        time.sleep(3)


def publish_reel(token: str, video_path: Path, caption: str) -> dict:
    log("INFO", "Starting Reel upload")
    video_id, upload_url = start_upload(token, "video_reels")
    log("INFO", f"Reel video_id={video_id}")
    rupload(upload_url, token, video_path)
    wait_uploaded(token, video_id)
    data = graph_post_form(
        f"/{PAGE_ID}/video_reels",
        token,
        {
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": caption,
        },
        timeout=90,
    )
    if data.get("success") is False:
        raise PostError(f"Reel finish failed: {scrub(json.dumps(data))[:300]}")
    post_id = str(data.get("post_id") or video_id)
    permalink = ""
    meta = graph_get(f"/{video_id}", token, "permalink_url,id")
    rel = str(meta.get("permalink_url") or "")
    if rel:
        permalink = rel if rel.startswith("http") else "https://www.facebook.com" + rel
    if not permalink:
        permalink = f"https://www.facebook.com/reel/{video_id}"
    log("INFO", f"Reel published id={video_id} post_id={post_id} url={permalink}")
    return {"video_id": video_id, "post_id": post_id, "url": permalink, "raw": data}


def publish_story(token: str, video_path: Path) -> dict:
    log("INFO", "Starting Story upload")
    video_id, upload_url = start_upload(token, "video_stories")
    log("INFO", f"Story video_id={video_id}")
    rupload(upload_url, token, video_path)
    wait_uploaded(token, video_id)
    data = graph_post_form(
        f"/{PAGE_ID}/video_stories",
        token,
        {
            "upload_phase": "finish",
            "video_id": video_id,
        },
        timeout=90,
    )
    if data.get("success") is False:
        raise PostError(f"Story finish failed: {scrub(json.dumps(data))[:300]}")
    post_id = str(data.get("post_id") or video_id)
    log("INFO", f"Story published video_id={video_id} post_id={post_id}")
    return {"ok": True, "video_id": video_id, "post_id": post_id, "raw": data}


def append_record(records: list[dict], record: dict) -> None:
    records.append(record)
    save_posted(records)
    log("INFO", f"Recorded Pixabay id={record.get('id')} in posted.json")


def attempt(
    token: str,
    theme: str,
    query: str,
    hit: dict,
    workdir: Path,
    records: list[dict],
) -> tuple[bool, dict | None]:
    pix_id = int(hit["id"])
    caption = build_caption(theme)
    src = workdir / f"src_{pix_id}.mp4"
    out = workdir / f"reel_{pix_id}.mp4"
    log("INFO", f"Trying Pixabay id={pix_id} theme={theme} query={query} duration={duration_of(hit)}s")
    download(pick_video_url(hit), src)
    music_name = convert_vertical(src, out, theme=theme)

    reel = publish_reel(token, out, caption)
    story_result: dict
    try:
        story_result = publish_story(token, out)
    except PostError as exc:
        log("WARN", f"Story publish failed once, retrying same clip: {exc}")
        time.sleep(2)
        try:
            story_result = publish_story(token, out)
        except PostError as exc2:
            story_result = {"ok": False, "error": str(exc2)}
            log("ERROR", f"Story publish failed after retry: {exc2}")

    record = {
        "id": pix_id,
        "theme": theme,
        "query": query,
        "reel_id": reel["video_id"],
        "reel_post_id": reel.get("post_id"),
        "reel_url": reel.get("url"),
        "story": {k: v for k, v in story_result.items() if k != "raw"},
        "timestamp": iso_now(),
        "caption": caption,
        "music": music_name,
    }
    append_record(records, record)
    if story_result.get("ok"):
        return True, record
    return False, record


def audio_stream_ok(path: Path) -> tuple[bool, str]:
    """Return whether the file has a non-silent audio stream, plus a short report."""
    probe = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "a:0",
            "-show_entries", "stream=codec_name,channels,sample_rate,duration",
            "-of", "default=noprint_wrappers=1",
            str(path),
        ],
        capture_output=True, text=True, timeout=30,
    )
    info = (probe.stdout or "").strip() or "no audio stream"
    if probe.returncode != 0 or "codec_name=" not in info:
        return False, info
    # volumedetect: mean_volume of -inf / very low means silence
    vol = subprocess.run(
        ["ffmpeg", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, timeout=60,
    )
    err = vol.stderr or ""
    mean = None
    for line in err.splitlines():
        if "mean_volume" in line:
            info += " | " + line.strip().split("]", 1)[-1].strip()
            try:
                mean = float(line.split("mean_volume:")[-1].replace("dB", "").strip())
            except ValueError:
                pass
    if mean is None:
        return False, info + " | mean_volume missing"
    if mean <= -50:
        return False, info + " | too quiet / likely silent"
    return True, info


def find_local_test_clip() -> Path:
    for name in ("test_reel.mp4", "src.mp4"):
        p = BASE / name
        if p.is_file() and p.stat().st_size > 1000:
            return p
    raise PostError("No local test clip (test_reel.mp4 or src.mp4) found")


def run_local_audio_test(theme: str | None = None) -> int:
    """Convert one local clip with music. Do not post to Facebook."""
    workdir = Path(tempfile.mkdtemp(prefix="fbreels-test-"))
    dest = BASE / "test_with_music.mp4"
    try:
        theme = theme if theme in THEMES else random.choice(list(THEMES))
        src = find_local_test_clip()
        log("INFO", f"Local audio test theme={theme} src={src.name}")
        if not pick_music(theme):
            raise PostError(f"No music tracks in {MUSIC_DIR / theme}")
        tmp = workdir / "out.mp4"
        music_name = convert_vertical(src, tmp, theme=theme)
        dest.write_bytes(tmp.read_bytes())
        ok, report = audio_stream_ok(dest)
        log("INFO" if ok else "ERROR", f"Audio check: {report}")
        if not ok:
            raise PostError("Converted file has no audible audio stream")
        print(f"TEST_OK=1", flush=True)
        print(f"THEME={theme}", flush=True)
        print(f"MUSIC={music_name}", flush=True)
        print(f"OUTPUT={dest}", flush=True)
        print(f"AUDIO={report}", flush=True)
        return 0
    except PostError as exc:
        log("ERROR", str(exc))
        return 1
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def run_dry_run(theme: str | None = None) -> int:
    """Download a Pixabay clip, convert with music, do not upload and do not record posted.json."""
    workdir = Path(tempfile.mkdtemp(prefix="fbreels-dry-"))
    try:
        api_key = load_pixabay_key()
        records = load_posted()
        used = posted_ids(records)
        log("INFO", f"Starting dry-run; already posted={len(used)}")
        theme_name, query, candidates = collect_candidates(api_key, used, forced_theme=theme)
        if not candidates:
            raise PostError("No candidate clips for dry-run")
        last_error = "unknown error"
        for idx, hit in enumerate(candidates[:2], start=1):
            pix_id = int(hit["id"])
            src = workdir / f"src_{pix_id}.mp4"
            out = workdir / f"reel_{pix_id}.mp4"
            log("INFO", f"Dry-run attempt {idx} Pixabay id={pix_id} theme={theme_name} query={query} duration={duration_of(hit)}s")
            try:
                download(pick_video_url(hit), src)
                music_name = convert_vertical(src, out, theme=theme_name)
                ok, report = audio_stream_ok(out)
                log("INFO" if ok else "ERROR", f"Audio check: {report}")
                if not ok:
                    raise PostError("Converted file has no audible audio stream")
                print("DRY_RUN_OK=1", flush=True)
                print(f"THEME={theme_name}", flush=True)
                print(f"QUERY={query}", flush=True)
                print(f"PIXABAY_ID={pix_id}", flush=True)
                print(f"MUSIC={music_name}", flush=True)
                print(f"AUDIO={report}", flush=True)
                return 0
            except PostError as exc:
                last_error = str(exc)
                log("ERROR", f"Dry-run attempt {idx} failed: {exc}")
                continue
        raise PostError(f"Dry-run failed: {last_error}")
    except PostError as exc:
        log("ERROR", str(exc))
        return 1
    except Exception as exc:
        log("ERROR", f"Unexpected error: {type(exc).__name__}: {exc}")
        return 1
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
        log("INFO", "Temp files cleaned")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Post one Pixabay clip to Facebook Reels + Story")
    p.add_argument(
        "--test-local",
        action="store_true",
        help="Convert a local clip with theme music; do not post to Facebook",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Download from Pixabay, convert with music; do not upload to Facebook",
    )
    p.add_argument("--theme", choices=sorted(THEMES), help="Force a theme (optional)")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.test_local:
        return run_local_audio_test(args.theme)
    if args.dry_run:
        return run_dry_run(args.theme)

    workdir = Path(tempfile.mkdtemp(prefix="fbreels-"))
    try:
        token = load_token()
        api_key = load_pixabay_key()
        records = load_posted()
        used = posted_ids(records)
        log("INFO", f"Starting post_one; already posted={len(used)}")

        theme, query, candidates = collect_candidates(api_key, used, forced_theme=args.theme)
        if not candidates:
            raise PostError("No candidate clips to post")

        last_error = "unknown error"
        # Retry once with another clip if the first attempt fails before a Reel is published.
        for idx, hit in enumerate(candidates[:2], start=1):
            used.add(int(hit["id"]))
            try:
                ok, record = attempt(token, theme, query, hit, workdir, records)
            except PostError as exc:
                last_error = str(exc)
                log("ERROR", f"Attempt {idx} failed for Pixabay id={hit.get('id')}: {exc}")
                continue
            if ok and record:
                log("INFO", f"Done. Reel {record.get('reel_url')}")
                print(f"REEL_URL={record.get('reel_url')}", flush=True)
                print(f"REEL_ID={record.get('reel_id')}", flush=True)
                print(f"STORY_ID={record.get('story', {}).get('post_id')}", flush=True)
                print(f"PIXABAY_ID={record.get('id')}", flush=True)
                print(f"THEME={record.get('theme')}", flush=True)
                return 0
            last_error = f"Reel published but Story failed for Pixabay id={hit.get('id')}"
            # Reel already went live; do not post a second clip.
            print(f"REEL_URL={record.get('reel_url') if record else ''}", flush=True)
            print(f"REEL_ID={record.get('reel_id') if record else ''}", flush=True)
            print(f"STORY_ID=", flush=True)
            print(f"PIXABAY_ID={record.get('id') if record else ''}", flush=True)
            print(f"THEME={record.get('theme') if record else ''}", flush=True)
            log("ERROR", last_error)
            return 1

        log("ERROR", f"Both attempts failed: {last_error}")
        return 1
    except PostError as exc:
        log("ERROR", str(exc))
        return 1
    except Exception as exc:
        log("ERROR", f"Unexpected error: {type(exc).__name__}: {exc}")
        return 1
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
        log("INFO", "Temp files cleaned")


if __name__ == "__main__":
    sys.exit(main())
