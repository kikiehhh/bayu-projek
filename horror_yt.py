#!/usr/bin/env python3
"""Pararel Story: daily original Indonesian horror-comedy cartoon for YouTube.

Separate from Rahasia Dunia (Rosa) and Kids Family. Never reads or writes
YT_REFRESH_TOKEN / YT_KIDS_REFRESH_TOKEN, secrets/yt_token.json, or
secrets/yt_kids_token.json. Uploads use only YT_HORROR_REFRESH_TOKEN
(or secrets/yt_horror_token.json) and abort unless the token belongs to
channel UCsYXONkxl1DxkmvkLUdhmnA (@pararelstory). Cron stays off and
dry-run stays on until a v2 sample is approved.

Stories are original folklore-flavored plots with character dialogue,
a twist ending, and multiple free edge-tts voices (no voice cloning).
Visuals are simple 2D limited animation (see horror_cartoon.py).
"""
from __future__ import annotations

import argparse
import asyncio
import struct
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import horror_cartoon as cartoon
import episode

BASE = Path(__file__).resolve().parent
POSTED_PATH = BASE / "horror_posted.json"
SECRETS = BASE / "secrets"
HORROR_TOKEN_FILE = SECRETS / "yt_horror_token.json"
ZONE = timezone(timedelta(hours=8))  # WITA
CHANNEL = "Pararel Story"
EXPECTED_CHANNEL_ID = "UCsYXONkxl1DxkmvkLUdhmnA"
TITLE_DUR = 1.65
END_DUR = 2.40

# Same Google OAuth client as the other channels; refresh token MUST be separate.
OAUTH_CLIENT_ID = "980224986806-jtai43rd79s0cisu7ann59bn7ap09kla.apps.googleusercontent.com"
OAUTH_REDIRECT = "https://kikiehhh.github.io/callback/"
OAUTH_SCOPES = " ".join([
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.force-ssl",
])
OAUTH_STATE = "horror_channel"
TOKEN_URL = "https://oauth2.googleapis.com/token"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
CATEGORY_ENTERTAINMENT = "24"

# Target durations. Sample path is 90-150s. Daily long-form 13-20 minutes.
SAMPLE_MIN, SAMPLE_MAX = 90.0, 150.0
LONG_MIN, LONG_MAX = 13 * 60, 20 * 60
SHORT_TARGET = 58.0

# Narration / character voices: free Microsoft edge-tts only. No cloning.
# Pitch-shifted variants are ffmpeg asetrate/atempo, not a cloned person.
VOICES = {
    "narrator": {"voice": "id-ID-ArdiNeural", "rate": "-10%", "pitch": "-8Hz",
                 "fx": "highpass=f=80,lowpass=f=10000,bass=g=2:f=130,acompressor=threshold=-18dB:ratio=2.2:attack=20:release=180:makeup=1.4,alimiter=limit=0.95,loudnorm=I=-16:TP=-1.5:LRA=10"},
    "raka": {"voice": "id-ID-ArdiNeural", "rate": "-2%", "pitch": "+2Hz",
             "fx": "highpass=f=90,bass=g=1:f=140,acompressor=threshold=-18dB:ratio=2.0:attack=15:release=150:makeup=1.4,alimiter=limit=0.95,loudnorm=I=-16:TP=-1.5:LRA=9"},
    "mira": {"voice": "id-ID-GadisNeural", "rate": "+1%", "pitch": "+1Hz",
             "fx": "highpass=f=100,treble=g=1:f=5000,acompressor=threshold=-18dB:ratio=2.0:attack=12:release=140:makeup=1.4,alimiter=limit=0.95,loudnorm=I=-16:TP=-1.5:LRA=9"},
    "lestari": {"voice": "id-ID-GadisNeural", "rate": "-12%", "pitch": "-10Hz",
                "fx": "highpass=f=80,bass=g=2.5:f=140,atempo=0.97,acompressor=threshold=-18dB:ratio=2.2:attack=20:release=180:makeup=1.5,alimiter=limit=0.95,loudnorm=I=-16:TP=-1.5:LRA=9"},
    "pocong": {"voice": "id-ID-ArdiNeural", "rate": "-6%", "pitch": "+6Hz",
               "fx": "highpass=f=90,aecho=0.9:0.85:60:0.12,acompressor=threshold=-18dB:ratio=2.0:attack=15:release=160:makeup=1.5,alimiter=limit=0.95,loudnorm=I=-16:TP=-1.5:LRA=9"},
    "nyai": {"voice": "id-ID-GadisNeural", "rate": "-10%", "pitch": "-6Hz",
             "fx": "highpass=f=80,aecho=0.88:0.82:90:0.18,aecho=0.92:0.86:180:0.08,acompressor=threshold=-18dB:ratio=2.2:attack=20:release=200:makeup=1.5,alimiter=limit=0.95,loudnorm=I=-16:TP=-1.5:LRA=10"},
    "cilik": {"voice": "id-ID-GadisNeural", "rate": "+8%", "pitch": "+4Hz",
              "shift": 1.12,
              "fx": "highpass=f=120,treble=g=2:f=5000,acompressor=threshold=-18dB:ratio=1.8:attack=10:release=120:makeup=1.4,alimiter=limit=0.95,loudnorm=I=-16:TP=-1.5:LRA=8"},
    "rang": {"voice": "id-ID-ArdiNeural", "rate": "-14%", "pitch": "-12Hz",
             "fx": "highpass=f=70,bass=g=3:f=120,aecho=0.9:0.85:80:0.16,acompressor=threshold=-18dB:ratio=2.4:attack=20:release=200:makeup=1.6,alimiter=limit=0.95,loudnorm=I=-16:TP=-1.5:LRA=10"},
}

DEFAULT_ACTIONS = {
    "narrator": "idle", "raka": "talk", "mira": "talk", "lestari": "talk",
    "pocong": "hop", "nyai": "idle", "cilik": "idle", "rang": "idle",
}

HORROR_MUSIC = (
    "atmos/the-abyss.mp3", "atmos/dark-hallway.mp3", "atmos/consecrated-ground.mp3",
    "atmos/forest-night.mp3", "atmos/night-vigil.mp3", "atmos/cold-journey.mp3",
    "atmos/hidden-truth.mp3", "atmos/burts-requiem.mp3",
    "mystery/ambient-anxiety.mp3", "mystery/mysterious-lights.mp3", "mystery/hidden-truth.mp3",
)

SEO_TAGS = [
    "kartun hantu", "animasi horor", "cerita horor indonesia", "horor misteri",
    "kartun horor", "cerita misteri", "pocong", "kuntilanak", "tuyul", "leak",
    "pararel story", "horor komedi", "cerita hantu indonesia", "urban legend indonesia",
    "HORORMISTERI",
]

_SECRETS: list[str] = []


def _register(value: str | None) -> None:
    v = (value or "").strip()
    if v and v not in _SECRETS:
        _SECRETS.append(v)


def _scrub(text: str) -> str:
    t = str(text)
    for s in _SECRETS:
        if s:
            t = t.replace(s, "***")
    t = re.sub(r"(access_token=)[^&\s]+", r"\1***", t, flags=re.I)
    t = re.sub(r"(Bearer\s+)\S+", r"\1***", t, flags=re.I)
    t = re.sub(r"(key=)[^&\s]+", r"\1***", t, flags=re.I)
    return t


def log(level: str, msg: str) -> None:
    print(f"[{level}] {_scrub(msg)}", flush=True)


def now_wita() -> datetime:
    return datetime.now(ZONE)


def today_wita() -> str:
    return now_wita().date().isoformat()


def load_posted() -> dict:
    if not POSTED_PATH.is_file():
        return {"videos": []}
    try:
        data = json.loads(POSTED_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"videos": []}
    if isinstance(data, list):
        return {"videos": data}
    if isinstance(data, dict):
        data.setdefault("videos", [])
        return data
    return {"videos": []}


def save_posted(data: dict) -> None:
    tmp = POSTED_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(POSTED_PATH)


def used_story_ids(data: dict) -> set[str]:
    out: set[str] = set()
    for rec in data.get("videos") or []:
        if isinstance(rec, dict) and rec.get("id"):
            out.add(str(rec["id"]))
    return out


# ---------------------------------------------------------------- LLM (never print keys)

def _llm_keys() -> list[tuple[str, str, str]]:
    """Return (provider, env_name, key) without logging values."""
    found = []
    for prov, names in (
        ("gemini", ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3")),
        ("groq", ("GROQ_API_KEY",)),
        ("openrouter", ("OPENROUTER_API_KEY",)),
    ):
        for name in names:
            key = (os.environ.get(name) or "").strip()
            if key:
                _register(key)
                found.append((prov, name, key))
                break
    return found


def _http_json(url: str, headers: dict, body: dict, timeout: int = 90) -> dict:
    work = Path(tempfile.mkdtemp(prefix="kk_llm_"))
    try:
        req = work / "req.json"
        out = work / "out.json"
        hdr = work / "hdr"
        req.write_text(json.dumps(body), encoding="utf-8")
        req.chmod(0o600)
        hdr_lines = [f"{k}: {v}" for k, v in headers.items()]
        hdr.write_text("\n".join(hdr_lines) + "\n", encoding="utf-8")
        hdr.chmod(0o600)
        proc = subprocess.run(
            [
                "curl", "-sS", "-L", "-X", "POST", url,
                "-H", f"@{hdr}",
                "-H", "Content-Type: application/json",
                "--data-binary", f"@{req}",
                "-o", str(out),
                "-w", "%{http_code}",
            ],
            capture_output=True, text=True, timeout=timeout,
        )
        http = (proc.stdout or "").strip()
        raw = out.read_text(encoding="utf-8") if out.is_file() else ""
        try:
            data = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            data = {}
        if proc.returncode != 0 or http.startswith("4") or http.startswith("5"):
            raise RuntimeError(f"LLM HTTP {http or '?'} {_scrub(raw)[:240]}")
        return data if isinstance(data, dict) else {}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def llm_chat(system: str, user: str, max_tokens: int = 2500) -> str:
    last = None
    for prov, _name, key in _llm_keys():
        try:
            if prov == "gemini":
                # Try a few free Gemini flash models.
                for model in ("gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"):
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                    body = {
                        "system_instruction": {"parts": [{"text": system}]},
                        "contents": [{"role": "user", "parts": [{"text": user}]}],
                        "generationConfig": {"temperature": 0.9, "maxOutputTokens": max_tokens},
                    }
                    # API key in header, not URL.
                    data = _http_json(url, {"x-goog-api-key": key}, body, timeout=120)
                    parts = (
                        (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts")) or []
                    )
                    text = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict))
                    if text.strip():
                        log("INFO", f"LLM ok provider=gemini model={model}")
                        return text.strip()
                raise RuntimeError("gemini empty")
            if prov == "groq":
                data = _http_json(
                    "https://api.groq.com/openai/v1/chat/completions",
                    {"Authorization": f"Bearer {key}"},
                    {
                        "model": "llama-3.3-70b-versatile",
                        "temperature": 0.9,
                        "max_tokens": max_tokens,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": user},
                        ],
                    },
                    timeout=120,
                )
                text = (((data.get("choices") or [{}])[0].get("message") or {}).get("content")) or ""
                if text.strip():
                    log("INFO", "LLM ok provider=groq")
                    return text.strip()
                raise RuntimeError("groq empty")
            if prov == "openrouter":
                data = _http_json(
                    "https://openrouter.ai/api/v1/chat/completions",
                    {"Authorization": f"Bearer {key}", "HTTP-Referer": "https://github.com/kikiehhh/fb-auto-poster"},
                    {
                        "model": "meta-llama/llama-3.1-70b-instruct",
                        "temperature": 0.9,
                        "max_tokens": max_tokens,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": user},
                        ],
                    },
                    timeout=120,
                )
                text = (((data.get("choices") or [{}])[0].get("message") or {}).get("content")) or ""
                if text.strip():
                    log("INFO", "LLM ok provider=openrouter")
                    return text.strip()
                raise RuntimeError("openrouter empty")
        except Exception as exc:  # noqa: BLE001
            last = exc
            log("WARN", f"LLM provider={prov} failed: {exc}")
    raise RuntimeError(f"Semua LLM gagal ({last})")


# ---------------------------------------------------------------- stories

SYSTEM_PROMPT = """Kamu penulis naskah channel YouTube 'Pararel Story': kartun hantu Indonesia 2D sederhana.
Genre: horor-misteri campur horor-komedi. Cerita DIDORONG DIALOG tokoh (bukan narasi panjang).
Selalu ada ending twist. Bahasa Indonesia percakapan, natural, tidak kaku.

WAJIB original. Jangan menyalin creepypasta, podcast, film, atau channel kartun hantu manapun
(termasuk alur, nama tokoh, atau lelucon khas mereka). Boleh bernuansa folklor (pocong,
kuntilanak, kuyang, leak, tuyul, pesugihan, kosan, desa) tapi plot dan tokoh harus baru.

Jangan gore, jangan konten seksual, jangan menyiksa anak. Horor boleh mengejutkan tapi ramah iklan:
kejut, aneh, lucu-gelap, bukan darah atau mutilasi. Kuyang jika muncul hanya kepala mengambang
kartun dengan jejak cahaya, tanpa organ.

Tokoh tetap channel ini (pakai id ini saja):
- narrator (suara di luar layar, ringkas)
- raka (cowok kosan, mudah kaget)
- mira (sahabat raka, sinis-berani)
- lestari (ibu warung, 50-an)
- pocong (hantu pocong bernama Dedi, sering kesal karena salah paham)
- nyai (hantu perempuan berambut panjang, bisa kesal atau kesepian)
- cilik (tuyul kecil nakal, berpakaian — celana merah)
- rang (hantu leak gaya paman pemarah, kartun, bukan grafik)

Output HANYA JSON valid, tanpa markdown:
{
  "id": "slug-pendek-unik",
  "title": "JUDUL SEMUA HURUF BESAR",
  "hook": "hook pendek setelah tanda strip",
  "setting": "kos|lorong|kampung|rumah_tua|kuburan",
  "ghost": "pocong|nyai|cilik|rang",
  "logline": "satu kalimat",
  "lines": [
    {"who": "narrator|raka|mira|...", "text": "dialog", "bg": "kos", "action": "talk|scared|idle|hop|laugh|point|think|wave", "scare": false}
  ],
  "twist": "penjelasan twist singkat"
}
Hook WAJIB di 10 detik pertama (kejutan, ketukan, atau pertanyaan aneh — jangan pembukaan narasi lambat).
Satu baris = satu giliran bicara. Untuk video pendek, 12-20 baris. Untuk video panjang, cukup dialog
agar durasi 13-20 menit (banyak babak, tapi tetap padat)."""


def fallback_story(sample: bool = True) -> dict:
    """Original sample/fallback: kosan knock, twist that the pocong is a paying tenant."""
    lines = [
        {"who": "raka", "text": "Mira! Kamu dengar nggak? Ada yang ngetuk dari atas!", "bg": "kos", "action": "scared", "sfx": "knock"},
        {"who": "mira", "text": "Atas? Raka, lantai tiga ini lantai paling atas. Kecuali kamu hitung tandon air sebagai tetangga.", "bg": "kos", "action": "talk"},
        {"who": "raka", "text": "Tandon air nggak biasa minta dibukain pintu jam dua pagi.", "bg": "kos", "action": "talk"},
        {"who": "narrator", "text": "Ketukan itu datang lagi. Tiga kali. Pelan. Sabar.", "bg": "lorong", "action": "idle", "sfx": "knock"},
        {"who": "mira", "text": "Oke. Kita naik. Kalau ini angin, kamu yang beliin aku es teh sebulan.", "bg": "lorong", "action": "point"},
        {"who": "raka", "text": "Kalau ini bukan angin, kamu yang... jangan dulu disambung.", "bg": "lorong", "action": "scared"},
        {"who": "pocong", "text": "Akhirnya. Aku ketuk dari tadi. Kalian lambat sekali.", "bg": "lorong", "action": "hop", "scare": True, "sfx": "scare"},
        {"who": "raka", "text": "Aduh— Pocong? Di lorong kosan?!", "bg": "lorong", "action": "scared"},
        {"who": "mira", "text": "Dedi? Kamu kenapa ikatannya miring? Kelihatan agak kesal.", "bg": "lorong", "action": "talk"},
        {"who": "pocong", "text": "Kesal, dong. Aku ngetuk karena charger-ku habis. Kalian kira aku mau merasuki orang?", "bg": "lorong", "action": "hop"},
        {"who": "raka", "text": "Jadi... kamu bukan hantu yang nyasar?", "bg": "lorong", "action": "think"},
        {"who": "pocong", "text": "Aku penghuni 3B. Sudah bayar tiga bulan di muka. Cuma keluar malam, biar nggak antre kamar mandi.", "bg": "lorong", "action": "talk"},
        {"who": "mira", "text": "Tunggu. Pak kos bilang 3B kosong.", "bg": "lorong", "action": "talk"},
        {"who": "pocong", "text": "Pak kos memang bilang begitu ke orang hidup. Ke aku, beliaunya bilang selamat datang, bayar ke pohon sawo.", "bg": "lorong", "action": "hop"},
        {"who": "raka", "text": "Jadi yang ngetuk selama ini... tetangga yang tepat waktu bayar kos.", "bg": "lorong", "action": "talk"},
        {"who": "pocong", "text": "Betul. Sekarang, boleh pinjam charger? Dan jangan teriak-teriak. Aku juga mau tidur.", "bg": "lorong", "action": "talk"},
        {"who": "mira", "text": "Sini. Tapi besok kamu ikut iuran wifi, Dedi. Hantu juga streaming.", "bg": "lorong", "action": "laugh"},
    ]
    if not sample:
        # A few extra beats so a non-sample fallback is longer (still short of 13 min;
        # daily runs should come from the LLM).
        lines += [
            {"who": "narrator", "text": "Pagi harinya, di papan pengumuman kosan, ada catatan baru.", "bg": "kos", "action": "idle"},
            {"who": "lestari", "text": "Raka, ini ada tas jajan di depan 3B. Katanya buat yang pinjam charger.", "bg": "kos", "action": "talk"},
            {"who": "raka", "text": "Tolong sampaikan terima kasih ke... pohon sawo, Bu.", "bg": "kos", "action": "wave"},
        ]
    return {
        "id": "kosan-suara-atas",
        "title": "KOSAN SUARA ATAS",
        "hook": "yang ngetuk bukan tetangga biasa",
        "setting": "kos",
        "ghost": "pocong",
        "logline": "Ketukan di lantai atas kosan ternyata datang dari pocong yang sudah bayar sewa.",
        "lines": lines,
        "twist": "Pocong Dedi adalah penghuni 3B yang membayar ke pohon sawo, bukan hantu nyasar.",
    }


def _extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text).strip()
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON object")
    data = json.loads(m.group(0))
    if not isinstance(data, dict):
        raise ValueError("JSON is not an object")
    return data


def generate_story(sample: bool, used: set[str]) -> dict:
    target = "cuplikan 12-18 baris dialog (durasi narasi sekitar satu menit)" if sample else (
        "naskah panjang 13-20 menit: banyak baris dialog, beberapa babak, satu twist di akhir"
    )
    avoid = ", ".join(sorted(used)[:30]) or "(belum ada)"
    user = (
        f"Tulis satu cerita baru ({target}). "
        f"Jangan mengulang id ini: {avoid}. "
        "Pilih satu setting dan satu hantu utama dari daftar. "
        "Awal harus menarik, tengah ada ketegangan atau keanehan, akhir ada twist + sering ada punchline."
    )
    try:
        raw = llm_chat(SYSTEM_PROMPT, user, max_tokens=3500 if sample else 8000)
        story = _extract_json(raw)
        story = normalize_story(story)
        if story["id"] in used:
            story["id"] = story["id"] + "-" + today_wita().replace("-", "")
        log("INFO", f"Story from LLM id={story['id']} title={story['title']} lines={len(story['lines'])}")
        return story
    except Exception as exc:  # noqa: BLE001
        log("WARN", f"LLM story failed, using fallback: {exc}")
        story = fallback_story(sample=sample)
        if story["id"] in used:
            story["id"] = story["id"] + "-ulang"
        return story


def normalize_story(story: dict) -> dict:
    title = re.sub(r"\s+", " ", str(story.get("title") or "CERITA MALAM INI")).strip().upper()
    hook = re.sub(r"\s+", " ", str(story.get("hook") or "ada yang aneh malam ini")).strip()
    hook = hook[0].lower() + hook[1:] if hook else hook
    sid = re.sub(r"[^a-z0-9-]+", "-", str(story.get("id") or title.lower()).lower()).strip("-")
    setting = str(story.get("setting") or "kos").strip()
    if setting not in cartoon.BACKGROUNDS:
        setting = "kos"
    lines_in = story.get("lines") or []
    lines = []
    for item in lines_in:
        if not isinstance(item, dict):
            continue
        who = str(item.get("who") or "narrator").strip().lower()
        if who not in VOICES:
            who = "narrator"
        text = re.sub(r"\s+", " ", str(item.get("text") or "")).strip()
        if not text:
            continue
        bg = str(item.get("bg") or setting)
        if bg not in cartoon.BACKGROUNDS:
            bg = setting
        action = str(item.get("action") or DEFAULT_ACTIONS.get(who, "talk"))
        scare = bool(item.get("scare"))
        sfx = str(item.get("sfx") or ("scare" if scare else ""))
        lines.append({"who": who, "text": text, "bg": bg, "action": action, "scare": scare, "sfx": sfx})
    if len(lines) < 6:
        raise ValueError("naskah terlalu pendek")
    return {
        "id": sid or "cerita-malam",
        "title": title[:80],
        "hook": hook[:80],
        "setting": setting,
        "ghost": str(story.get("ghost") or "pocong"),
        "logline": str(story.get("logline") or hook),
        "lines": lines,
        "twist": str(story.get("twist") or ""),
    }


def yt_title(story: dict, short: bool = False) -> str:
    hook = story.get("hook") or "ada yang aneh malam ini"
    title = story.get("title") or "CERITA MALAM INI"
    if short:
        base = f"{title} - {hook} | Kartun Hantu #Shorts #HORORMISTERI"
    else:
        base = f"{title} - {hook} | Kartun Hantu, Animasi Horor #HORORMISTERI"
    return base[:100]


def yt_chapters(events: list[dict], duration: float) -> list[str]:
    """YouTube chapter lines for long-form descriptions."""
    marks: list[tuple[float, str]] = [(0.0, "Hook")]
    # first setting change after the hook
    first_bg = (events[0].get("bg") if events else "") or ""
    for ev in events:
        bg = ev.get("bg") or first_bg
        if bg and bg != first_bg and ev.get("start", 0) >= 8:
            marks.append((ev["start"], "Babak 1"))
            break
    ghost_kinds = {"pocong", "nyai", "cilik", "rang"}
    for ev in events:
        if ev.get("who") in ghost_kinds:
            marks.append((max(0.0, ev["start"] - 0.4), "Pertemuan"))
            break
    for ev in events:
        if ev.get("scare"):
            tmark = ev["start"]
            if all(abs(tmark - m[0]) > 5 for m in marks):
                marks.append((tmark, "Kejutan"))
            break
    if duration > 40:
        twist_t = duration * 0.72
        if all(abs(twist_t - m[0]) > 8 for m in marks):
            marks.append((twist_t, "Twist"))
        if duration > TITLE_DUR + END_DUR + 8:
            marks.append((max(0.0, duration - END_DUR), "Penutup"))
    # unique, sorted, in range
    out: list[tuple[float, str]] = []
    seen = set()
    for when, label in sorted(marks, key=lambda x: x[0]):
        if when < 0 or when >= duration:
            continue
        key = int(when)
        if key in seen:
            continue
        seen.add(key)
        out.append((when, label))
    lines = []
    for when, label in out:
        sec = max(0, int(when))
        lines.append(f"{sec // 60}:{sec % 60:02d} {label}")
    return lines


def yt_description(story: dict, short: bool = False, chapters: list[str] | None = None) -> str:
    hook = story.get("hook") or ""
    logline = story.get("logline") or ""
    kind = "Short" if short else "kartun horor"
    lines = [
        f"{story.get('title')} — {hook}.",
        "",
        logline,
        "",
        f"Cerita {kind} original dari channel {CHANNEL}. Horor-misteri dengan bumbu komedi, tokoh tetap, dan ending twist.",
        "",
    ]
    if chapters and not short:
        lines += ["Babak:", *chapters, ""]
    lines += [
        "Video ini menampilkan naskah, suara, dan animasi yang dibuat dengan bantuan komputer/AI, "
        "lalu disunting untuk channel ini. Suaranya memakai teks-ke-suara gratis, bukan kloning suara orang sungguhan. "
        "Cerita bersifat fiksi.",
        "",
        "Musik latar: FreePD (CC0).",
        "",
        "#KartunHantu #AnimasiHoror #HORORMISTERI #CeritaHororIndonesia #PararelStory",
    ]
    return "\n".join(lines)

def yt_tags(story: dict) -> list[str]:
    extra = []
    ghost = str(story.get("ghost") or "")
    if ghost in ("pocong", "nyai", "cilik", "rang"):
        extra.append({"nyai": "kuntilanak", "cilik": "tuyul", "rang": "leak"}.get(ghost, ghost))
    tags = list(dict.fromkeys(SEO_TAGS + extra + [CHANNEL.lower(), str(story.get("title") or "").lower()]))
    return [t for t in tags if t][:25]


# ---------------------------------------------------------------- audio

def _run(cmd: list[str], timeout: int = 180) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(_scrub((proc.stderr or proc.stdout or "")[-400:]))


def ffprobe_duration(path: Path) -> float:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nk=1:nw=1", str(path)],
        capture_output=True, text=True, timeout=30,
    )
    try:
        return float((proc.stdout or "").strip())
    except ValueError:
        return 0.0


async def _tts_async(text: str, voice: str, dest: Path, rate: str, pitch: str) -> None:
    import edge_tts
    comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    await comm.save(str(dest))


def tts_line(text: str, who: str, dest: Path) -> None:
    cfg = VOICES.get(who) or VOICES["narrator"]
    dest.parent.mkdir(parents=True, exist_ok=True)
    raw = dest.with_suffix(".raw.mp3")
    asyncio.run(_tts_async(text, cfg["voice"], raw, cfg["rate"], cfg["pitch"]))
    af = cfg.get("fx") or "anull"
    shift = float(cfg.get("shift") or 1.0)
    if abs(shift - 1.0) >= 0.01:
        tempo = 1.0 / shift
        af = f"asetrate=24000*{shift:.3f},aresample=44100,atempo={tempo:.3f}," + af
    _run([
        "ffmpeg", "-y", "-i", str(raw),
        "-af", af,
        "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
        str(dest),
    ], timeout=60)
    raw.unlink(missing_ok=True)



def _pcm_rms(chunk: bytes, sampwidth: int) -> float:
    if not chunk or sampwidth not in (1, 2, 4):
        return 0.0
    fmt = {1: "b", 2: "h", 4: "i"}[sampwidth]
    n = len(chunk) // sampwidth
    if n <= 0:
        return 0.0
    samples = struct.unpack("<" + fmt * n, chunk[: n * sampwidth])
    acc = 0.0
    for s in samples:
        acc += float(s) * float(s)
    return (acc / n) ** 0.5


def wav_rms_levels(path: Path, fps: int, start: float, total: float) -> list[int]:
    """Return per-frame mouth levels 0-4 from a stereo/mono wav, aligned to the full timeline."""
    n = int(round(total * fps))
    levels = [0] * n
    try:
        with wave.open(str(path), "rb") as w:
            sr = w.getframerate()
            ch = w.getnchannels()
            sw = w.getsampwidth()
            frames = w.readframes(w.getnframes())
    except wave.Error:
        return levels
    # Use 1/fps windows
    for i in range(n):
        t0 = i / fps - start
        if t0 < -0.05:
            continue
        a = int(max(0, t0) * sr)
        b = int((t0 + 1 / fps) * sr)
        if b <= 0:
            continue
        start_b = a * ch * sw
        end_b = min(len(frames), b * ch * sw)
        if end_b - start_b < sw:
            continue
        chunk = frames[start_b:end_b]
        try:
            rms = _pcm_rms(chunk, sw)
        except (ValueError, struct.error):
            continue
        # typical speech rms for 16-bit is a few hundred to a few thousand
        if rms < 200:
            lvl = 0
        elif rms < 600:
            lvl = 1
        elif rms < 1400:
            lvl = 2
        elif rms < 2500:
            lvl = 3
        else:
            lvl = 4
        if 0 <= i < n:
            levels[i] = lvl
    return levels


def _make_silence(dest: Path, seconds: float) -> None:
    seconds = max(0.05, seconds)
    _run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo",
        "-t", f"{seconds:.3f}", "-c:a", "pcm_s16le", str(dest),
    ], timeout=30)


def _concat_wavs(parts: list[Path], dest: Path) -> None:
    lst = dest.with_suffix(".txt")
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(dest)], timeout=120)


def build_sfx(work: Path, kind: str) -> Path:
    dest = work / f"sfx_{kind}.wav"
    if dest.is_file() and dest.stat().st_size > 400:
        return dest
    if kind == "knock":
        _run([
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "anoisesrc=r=44100:a=0.4:color=brown:d=1.2",
            "-filter_complex",
            "highpass=f=200,lowpass=f=900,volume=3,"
            "aecho=0.8:0.7:40:0.3,"
            "afade=t=in:st=0:d=0.02,afade=t=out:st=0.12:d=0.08,"
            "asplit=3[a][b][c];"
            "[a]adelay=0|0[a1];[b]adelay=280|280[b1];[c]adelay=560|560[c1];"
            "[a1][b1][c1]amix=inputs=3:dropout_transition=0,volume=1.4,alimiter=limit=0.9",
            "-t", "1.1", "-ac", "2", str(dest),
        ], timeout=30)
    elif kind in {"scare", "sting"}:
        _run([
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "sine=frequency=70:duration=0.55",
            "-f", "lavfi", "-i", "sine=frequency=180:duration=0.4",
            "-f", "lavfi", "-i", "anoisesrc=r=44100:a=0.5:color=brown:d=0.5",
            "-filter_complex",
            "[0]volume=0.9[a];[1]volume=0.5[b];[2]highpass=f=400,lowpass=f=4000,volume=0.5[c];"
            "[a][b][c]amix=inputs=3,afade=t=out:st=0.25:d=0.3,alimiter=limit=0.95",
            "-t", "0.6", "-ac", "2", str(dest),
        ], timeout=30)
    elif kind == "wind":
        _run([
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "anoisesrc=r=44100:a=0.25:color=pink:d=2.4",
            "-af", "bandpass=f=400:width_type=h:w=500,afade=t=in:d=0.3,afade=t=out:st=1.8:d=0.5,volume=0.55",
            "-t", "2.4", "-ac", "2", str(dest),
        ], timeout=30)
    elif kind == "footsteps":
        _run([
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "anoisesrc=r=44100:a=0.35:color=brown:d=2.0",
            "-filter_complex",
            "highpass=f=250,lowpass=f=800,volume=2.2,afade=t=in:d=0.02,afade=t=out:st=0.08:d=0.06,"
            "asplit=4[a][b][c][d];"
            "[a]adelay=0|0[a1];[b]adelay=320|320[b1];[c]adelay=640|640[c1];[d]adelay=980|980[d1];"
            "[a1][b1][c1][d1]amix=inputs=4:dropout_transition=0,volume=1.1,alimiter=limit=0.9",
            "-t", "1.6", "-ac", "2", str(dest),
        ], timeout=30)
    elif kind == "creak":
        _run([
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "sine=frequency=220:duration=0.9",
            "-f", "lavfi", "-i", "anoisesrc=r=44100:a=0.2:color=brown:d=0.9",
            "-filter_complex",
            "[0]vibrato=f=6:d=0.6,volume=0.35[a];[1]bandpass=f=600:width_type=h:w=400,volume=0.4[b];"
            "[a][b]amix=inputs=2,afade=t=in:d=0.1,afade=t=out:st=0.55:d=0.3",
            "-t", "0.9", "-ac", "2", str(dest),
        ], timeout=30)
    else:  # whoosh / hop
        _run([
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "anoisesrc=r=44100:a=0.3:color=white:d=0.35",
            "-af", "bandpass=f=800:width_type=h:w=600,afade=t=in:d=0.05,afade=t=out:st=0.2:d=0.15,volume=0.7",
            "-t", "0.35", "-ac", "2", str(dest),
        ], timeout=30)
    return dest

def pick_music() -> Path:
    candidates = [BASE / "music" / rel for rel in HORROR_MUSIC]
    existing = [p for p in candidates if p.is_file()]
    if not existing:
        raise RuntimeError("Tidak ada musik horror CC0 di folder music/")
    # stable but varied by date
    idx = now_wita().timetuple().tm_yday % len(existing)
    return existing[idx]


def mix_audio(voice: Path, duration: float, dest: Path, sfx_events: list[tuple[float, Path]], work: Path) -> None:
    music_src = pick_music()
    log("INFO", f"BGM {music_src.name}")
    bed = work / "bed.wav"
    # reuse Rahasia Dunia crossfade looper when possible
    try:
        episode.loop_music_to_duration(music_src, bed, duration + 1.0, overlap=1.2)
    except Exception as exc:  # noqa: BLE001
        log("WARN", f"loop_music fallback: {exc}")
        _run([
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(music_src),
            "-t", f"{duration + 1:.3f}", "-ar", "44100", "-ac", "2", str(bed),
        ], timeout=60)

    fade = 1.1
    fade_out = max(0.0, duration - fade)
    filt = (
        f"[0:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,volume=1.0[v];"
        f"[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
        f"volume=-14dB,highpass=f=120,lowpass=f=8000,"
        f"afade=t=in:st=0:d={fade:.2f},afade=t=out:st={fade_out:.2f}:d={fade:.2f}[m];"
        f"[m][v]sidechaincompress=threshold=0.08:ratio=4:attack=25:release=180:level_sc=1:makeup=1.15:mix=0.8[bed]"
    )
    mixed = work / "mix_pre.wav"
    _run([
        "ffmpeg", "-y", "-i", str(voice), "-i", str(bed),
        "-filter_complex", filt, "-map", "[bed]",
        "-t", f"{duration:.3f}", "-ar", "44100", "-ac", "2", str(mixed),
    ], timeout=120)

    if sfx_events:
        # overlay sfx at timestamps
        ins = ["-i", str(mixed)]
        parts = ["[0]anull[b0]"]
        last = "b0"
        for i, (when, path) in enumerate(sfx_events, start=1):
            ins += ["-i", str(path)]
            delay = max(0, int(when * 1000))
            parts.append(f"[{i}]volume=0.7,adelay={delay}|{delay}[s{i}]")
            nxt = f"b{i}"
            parts.append(f"[{last}][s{i}]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[{nxt}]")
            last = nxt
        _run([
            "ffmpeg", "-y", *ins,
            "-filter_complex", ";".join(parts), "-map", f"[{last}]",
            "-t", f"{duration:.3f}", "-ar", "44100", "-ac", "2", str(dest),
        ], timeout=120)
    else:
        shutil.copyfile(mixed, dest)

    # final loudness
    norm = work / "mix_norm.wav"
    try:
        _run([
            "ffmpeg", "-y", "-i", str(dest),
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar", "44100", "-ac", "2", str(norm),
        ], timeout=120)
        if norm.is_file() and norm.stat().st_size > 1000:
            shutil.copyfile(norm, dest)
    except RuntimeError as exc:
        log("WARN", f"loudnorm skipped: {exc}")


# ---------------------------------------------------------------- video plan

def blink_at(t: float, who: str) -> bool:
    # deterministic blinks, slightly different per character
    phase = (hash(who) % 7) * 0.17
    return (t + phase) % 3.6 < 0.12


def vowel_shape(text: str) -> int:
    low = (text or "").lower()
    if re.search(r"[oouu]", low):
        return 2
    if re.search(r"[ieé]", low):
        return 1
    return 0


def present_cast(story: dict) -> list[str]:
    seen = []
    for line in story["lines"]:
        who = line["who"]
        if who != "narrator" and who in cartoon.CHARS and who not in seen:
            seen.append(who)
    if not seen:
        seen = ["raka", "mira"]
    return seen



def revealed_cast(events: list[dict], t: float, story: dict) -> list[str]:
    """Humans in the story can appear from the start; ghosts only after their first line."""
    humans: list[str] = []
    ghosts: list[str] = []
    for ev in events:
        who = ev.get("who")
        if who not in cartoon.CHARS:
            continue
        kind = cartoon.CHARS[who]["kind"]
        if kind == "human":
            if who not in humans:
                humans.append(who)
        elif ev.get("start", 0) <= t + 0.05 and who not in ghosts:
            ghosts.append(who)
    return humans + ghosts


def layout_for(names: list[str], vertical: bool, speaker: str, shot: str = "medium") -> dict[str, dict]:
    """Place characters for a shot. Generated sheets already face camera; avoid default flips."""
    n = max(1, len(names))
    out: dict[str, dict] = {}
    if shot in {"close", "reaction"} and n >= 1:
        # tight bust: feet below the frame so the face fills the shot
        if vertical:
            xs, ys, h = [0.50], [0.98], 0.82
        else:
            # Keep a little headroom (y - h_frac ≈ 0.04) so hair is not cropped.
            xs, ys, h = [0.52], [1.32], 1.28
        names = names[:1]
    elif shot == "medium":
        if vertical:
            xs, ys, h = ([0.50] if n == 1 else [0.30, 0.72]), ([0.84] if n == 1 else [0.84, 0.84]), (0.55 if n == 1 else 0.50)
        else:
            xs, ys, h = ([0.50] if n == 1 else [0.32, 0.70]), ([0.98] if n == 1 else [0.98, 0.98]), (0.88 if n == 1 else 0.82)
        names = names[:2]
    elif shot == "insert_door":
        return {}
    else:  # wide
        if vertical:
            xs, ys, h = [0.24, 0.76, 0.50, 0.36, 0.64], [0.84, 0.84, 0.72, 0.84, 0.84], 0.42
        else:
            xs, ys, h = [0.22, 0.50, 0.78, 0.36, 0.64], [0.94, 0.94, 0.94, 0.94, 0.94], 0.62
    for i, name in enumerate(names):
        out[name] = {
            "x": xs[i % len(xs)],
            "y": ys[i % len(ys)],
            "h_frac": h * (1.05 if name == speaker else 1.0) * (0.85 if cartoon.CHARS.get(name, {}).get("kind") == "tuyul" else 1.0),
            "flip": False,
        }
    return out

def _cam_for(shot: str, focus_x: float, scare: bool, idx: int, t0: float, t1: float, bg: str) -> dict:
    # Alternate push-in / pull-out so no shot sits still.
    inward = (idx % 2 == 0)
    if shot == "close" or shot == "reaction":
        z0, z1 = (1.20, 1.30) if inward else (1.28, 1.18)
        cx, cy = focus_x if focus_x else 0.50, 0.40
        dx, dy = 0.03, 0.02
    elif shot == "insert_door":
        z0, z1 = 1.22, 1.34
        if bg == "kos":
            cx, cy = 0.18, 0.42
        else:
            cx, cy = 0.50, 0.42
        dx, dy = 0.02, 0.015
    elif shot == "wide":
        z0, z1 = (1.05, 1.12) if inward else (1.12, 1.05)
        cx, cy, dx, dy = 0.50, 0.50, 0.04, 0.02
    else:
        z0, z1 = (1.10, 1.18) if inward else (1.18, 1.10)
        cx, cy = focus_x if focus_x else 0.50, 0.46
        dx, dy = 0.03, 0.02
    cam = {
        "t0": t0, "t1": t1,
        "zoom0": z0, "zoom1": z1,
        "cx0": cx - dx / 2, "cx1": cx + dx / 2,
        "cy0": cy - dy / 2, "cy1": cy + dy / 2,
        "punch": 1.22 if scare else 1.0,
        "shake": 1.0 if scare else 0.0,
    }
    return cam


def _shot_cast(shot: str, focus: str | None, revealed: list[str], speaker: str) -> list[str]:
    if shot == "insert_door":
        return []
    if shot in {"close", "reaction"}:
        if focus and focus in revealed:
            return [focus]
        if speaker in revealed:
            return [speaker]
        return revealed[:1]
    if shot == "medium":
        names = []
        if focus and focus in revealed:
            names.append(focus)
        for n in revealed:
            if n not in names:
                names.append(n)
            if len(names) == 2:
                break
        return names or revealed[:2]
    return list(revealed)


def _split_shots(ev: dict, idx: int, revealed: list[str], has_knock: bool) -> list[dict]:
    """Break one dialogue line into 2-5s cinematic shots."""
    t0, t1 = ev["start"], ev["end"]
    dur = max(0.2, t1 - t0)
    who = ev.get("who") or "narrator"
    scare = bool(ev.get("scare"))
    text = (ev.get("text") or "").lower()
    shots: list[tuple[float, float, str, str | None, bool]] = []
    humans = [n for n in revealed if cartoon.CHARS.get(n, {}).get("kind") == "human"]
    reactor = next((n for n in humans if n != who), (humans[0] if humans else None))

    # Door inserts only on narrator beats, so character dialogue (especially the hook) stays on screen.
    if has_knock and who == "narrator":
        mid = t0 + min(1.4, max(0.9, dur * 0.35))
        shots.append((t0, mid, "insert_door", None, False))
        t0 = mid

    if t0 >= t1 - 0.05:
        return [{"t0": ev["start"], "t1": ev["end"], "shot": "medium", "focus": who if who != "narrator" else None, "scare": scare}]

    if scare:
        mid = t0 + min(2.2, max(1.6, (t1 - t0) * 0.5))
        shots.append((t0, mid, "close", who if who != "narrator" else (revealed[-1] if revealed else None), True))
        if mid < t1 - 0.3 and reactor:
            shots.append((mid, t1, "reaction", reactor, False))
        else:
            shots.append((mid, t1, "medium", who if who != "narrator" else None, False))
    elif who == "narrator":
        shots.append((t0, t1, "wide", None, False))
    elif dur >= 3.2:
        cut = t0 + max(2.0, min(4.0, dur * 0.55))
        first = "close" if idx % 2 == 0 else "medium"
        shots.append((t0, cut, first, who, False))
        shots.append((cut, t1, "reaction" if reactor else "medium", reactor or who, False))
    else:
        kind = "close" if idx % 3 == 0 else "medium"
        shots.append((t0, t1, kind, who, False))

    # hard-split anything longer than 5s
    final = []
    for a, b, kind, focus, sc in shots:
        if b - a <= 5.0:
            final.append({"t0": a, "t1": b, "shot": kind, "focus": focus, "scare": sc})
            continue
        mid = a + (b - a) / 2
        final.append({"t0": a, "t1": mid, "shot": kind, "focus": focus, "scare": sc})
        alt = "reaction" if kind == "close" and reactor else ("close" if kind != "close" else "medium")
        final.append({"t0": mid, "t1": b, "shot": alt, "focus": (reactor or focus), "scare": False})
    return final


def build_plans(story: dict, events: list[dict], total: float, fps: int, W: int, H: int,
                mouth: dict[str, list[int]]) -> list[dict]:
    vertical = H > W
    title_dur = TITLE_DUR
    end_dur = END_DUR
    plans: list[dict] = []
    first_bg = (events[0].get("bg") if events else None) or story.get("setting") or "kos"
    plans.append({
        "kind": "title", "t0": 0.0, "t1": title_dur,
        "title": story["title"], "hook": story["hook"], "vertical": vertical, "bg": first_bg,
    })
    for i, ev in enumerate(events):
        who = ev["who"]
        bg = ev.get("bg") or story.get("setting") or "kos"
        revealed = revealed_cast(events, ev["start"], story)
        text = ev.get("text") or ""
        has_knock = bool(ev.get("sfx") == "knock" or "ketuk" in text.lower() or "ngetuk" in text.lower())
        for s_i, shot in enumerate(_split_shots(ev, i, revealed, has_knock)):
            st0, st1 = shot["t0"], shot["t1"]
            kind = shot["shot"]
            focus = shot["focus"]
            scare_shot = bool(shot["scare"])
            names = _shot_cast(kind, focus, revealed, who)
            lay = layout_for(names, vertical, who if who != "narrator" else "", shot=kind)
            focus_x = lay.get(focus or "", {}).get("x", 0.50)
            cam = _cam_for(kind, focus_x, scare_shot, i * 10 + s_i, st0, st1, bg)
            step = 2 / fps
            t = st0
            while t < st1 - 1e-6:
                tn = min(st1, t + step)
                mid = 0.5 * (t + tn)
                fi = min(len(next(iter(mouth.values()), [])) - 1, max(0, int(mid * fps)))
                scare_now = bool(scare_shot and (mid - ev["start"]) < 0.7)
                flash = 0.0
                if scare_shot and (mid - ev["start"]) < 0.12:
                    flash = 1.0 - (mid - ev["start"]) / 0.12
                cam_now = dict(cam)
                if scare_now:
                    cam_now["punch"] = 1.22
                    cam_now["shake"] = 1.0
                elif mid - ev["start"] > 0.7 and ev.get("scare"):
                    cam_now["punch"] = 1.06
                    cam_now["shake"] = 0.0
                chars = []
                for name in names:
                    lvl = 0
                    shape = 0
                    if name == who and who in mouth and 0 <= fi < len(mouth[who]):
                        lvl = mouth[who][fi]
                        shape = vowel_shape(ev["text"])
                    action = ev.get("action") or DEFAULT_ACTIONS.get(name, "idle")
                    if name != who:
                        # listener reaction: stay tense around knocks and scares
                        if scare_now or ev.get("scare") or ev.get("action") in {"scared", "scare"}:
                            action = "scared" if name in {"raka", "mira", "lestari"} else "idle"
                        elif ev.get("sfx") == "knock" or "ketuk" in (ev.get("text") or "").lower() or "ngetuk" in (ev.get("text") or "").lower():
                            action = "scared" if name in {"raka", "mira"} else "idle"
                        else:
                            action = "idle"
                    if scare_now and name == who:
                        action = "scare"
                    loc = lay.get(name, {"x": 0.5, "y": 0.96, "h_frac": 0.8, "flip": False})
                    chars.append({
                        "name": name,
                        "x": loc["x"],
                        "y": loc["y"],
                        "h": H * loc["h_frac"],
                        "lvl": lvl,
                        "shape": shape,
                        "blink": blink_at(mid, name) and not scare_now,
                        "scare": scare_now and name == who,
                        "action": action,
                        "flip": loc["flip"],
                    })
                plans.append({
                    "kind": "scene", "t0": t, "t1": tn, "bg": bg, "vertical": vertical,
                    "cam": cam_now, "speaker": who, "line": ev["text"], "flash": flash,
                    "chars": chars, "shot": kind,
                })
                t = tn
    last_t = plans[-1]["t1"] if plans else title_dur
    last_bg = first_bg
    for ev in reversed(events):
        if ev.get("bg"):
            last_bg = ev["bg"]
            break
    end_t0 = max(last_t, total - end_dur)
    if end_t0 < total:
        plans.append({"kind": "end", "t0": end_t0, "t1": total, "vertical": vertical, "bg": last_bg})
    return plans

def render_dialogue(story: dict, work: Path, fps: int = 24, vertical: bool = False,
                    max_seconds: float | None = None) -> tuple[Path, Path, float, list[dict]]:
    """TTS all lines, mix audio, render cartoon. Returns video, audio, duration, events."""
    work.mkdir(parents=True, exist_ok=True)
    title_dur = TITLE_DUR
    end_dur = END_DUR
    parts: list[Path] = []
    events: list[dict] = []
    # opening silence under the title card
    sil0 = work / "sil_title.wav"
    _make_silence(sil0, title_dur)
    parts.append(sil0)
    cursor = title_dur
    sfx_events: list[tuple[float, Path]] = []
    sfx_cache: dict[str, Path] = {}
    # Hook sting/knock under the title so the first 10s already move
    first = (story.get("lines") or [{}])[0]
    hook_kind = first.get("sfx") or ("knock" if any(w in (first.get("text") or "").lower() for w in ("ketuk", "ngetuk")) else "")
    if hook_kind:
        sfx_cache[hook_kind] = build_sfx(work, hook_kind)
        sfx_events.append((0.28, sfx_cache[hook_kind]))

    for i, line in enumerate(story["lines"]):
        if max_seconds and cursor > max_seconds - end_dur - 2:
            log("INFO", f"Stopping lines early at {cursor:.1f}s to fit sample budget")
            break
        who = line["who"]
        wav = work / f"line_{i:03d}_{who}.wav"
        log("INFO", f"TTS {i} {who}: {line['text'][:70]}")
        tts_line(line["text"], who, wav)
        dur = ffprobe_duration(wav)
        if dur < 0.3:
            log("WARN", f"line {i} too short ({dur:.2f}s), skip")
            continue
        events.append({
            "start": cursor,
            "end": cursor + dur,
            "who": who,
            "text": line["text"],
            "bg": line.get("bg"),
            "action": line.get("action"),
            "scare": line.get("scare"),
            "wav": str(wav),
        })
        sfx_kind = line.get("sfx") or ""
        low = (line.get("text") or "").lower()
        if not sfx_kind:
            if line.get("scare"):
                sfx_kind = "scare"
            elif any(w in low for w in ("ketuk", "ngetuk", "ketukan")):
                sfx_kind = "knock"
            elif any(w in low for w in ("pintu", "engsel", "creak")):
                sfx_kind = "creak"
            elif any(w in low for w in ("naik", "langkah", "jalan")):
                sfx_kind = "footsteps"
        # hallway atmosphere
        if (line.get("bg") == "lorong") and i > 0 and story["lines"][i - 1].get("bg") != "lorong":
            if "wind" not in sfx_cache:
                sfx_cache["wind"] = build_sfx(work, "wind")
            sfx_events.append((cursor, sfx_cache["wind"]))
        if sfx_kind:
            if sfx_kind not in sfx_cache:
                sfx_cache[sfx_kind] = build_sfx(work, sfx_kind)
            when = cursor if sfx_kind != "scare" else cursor
            sfx_events.append((max(0.0, when - (0.12 if sfx_kind == "scare" else 0.0)), sfx_cache[sfx_kind]))
        parts.append(wav)
        cursor += dur
        gap = 0.62 if line.get("scare") else 0.32
        if i + 1 < len(story["lines"]) and story["lines"][i + 1].get("scare"):
            gap = 0.85
        elif i == 0:
            gap = 0.38
        sil = work / f"gap_{i:03d}.wav"
        _make_silence(sil, gap)
        parts.append(sil)
        cursor += gap

    sil_end = work / "sil_end.wav"
    _make_silence(sil_end, end_dur)
    parts.append(sil_end)
    cursor += end_dur

    voice = work / "voice.wav"
    _concat_wavs(parts, voice)
    duration = ffprobe_duration(voice)
    if duration < 5:
        raise RuntimeError(f"Audio terlalu pendek ({duration:.1f}s)")

    mixed = work / "mix.wav"
    mix_audio(voice, duration, mixed, sfx_events, work)

    # mouth envelopes per character
    mouth: dict[str, list[int]] = {name: [0] * int(round(duration * fps)) for name in VOICES}
    for ev in events:
        who = ev["who"]
        levels = wav_rms_levels(Path(ev["wav"]), fps, ev["start"], duration)
        # wav_rms_levels already places levels on the full timeline using start offset
        mouth[who] = [max(a, b) for a, b in zip(mouth.get(who, levels), levels)]

    W, H = (1080, 1920) if vertical else (1920, 1080)
    plans = build_plans(story, events, duration, fps, W, H, mouth)
    video = work / ("short.mp4" if vertical else "long.mp4")
    cartoon.render_video(W, H, fps, plans, duration, mixed, video, progress=lambda m: log("INFO", m))
    return video, mixed, duration, events


# ---------------------------------------------------------------- OAuth (horror token only)

def _client_secret() -> tuple[str, str]:
    cid = (os.environ.get("YT_CLIENT_ID") or "").strip() or OAUTH_CLIENT_ID
    csec = (os.environ.get("YT_CLIENT_SECRET") or "").strip()
    client_path = SECRETS / "yt_client.json"
    if client_path.is_file():
        try:
            data = json.loads(client_path.read_text(encoding="utf-8"))
            web = data.get("web") if isinstance(data, dict) else None
            src = web if isinstance(web, dict) else data
            cid = cid or str((src or {}).get("client_id") or "").strip()
            if not csec:
                csec = str((src or {}).get("client_secret") or "").strip()
        except (OSError, json.JSONDecodeError) as exc:
            log("WARN", f"yt_client.json unreadable: {exc}")
    _register(cid)
    _register(csec)
    return cid, csec


def consent_url() -> str:
    cid, _ = _client_secret()
    params = {
        "client_id": cid,
        "redirect_uri": OAUTH_REDIRECT,
        "response_type": "code",
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "scope": OAUTH_SCOPES,
        "state": OAUTH_STATE,
    }
    return AUTH_URL + "?" + urlencode(params)


def load_horror_credentials() -> dict | None:
    """Load the Pararel Story refresh token only. Never falls back to Rosa/Kids tokens."""
    cid, csec = _client_secret()
    env_refresh = (os.environ.get("YT_HORROR_REFRESH_TOKEN") or "").strip()
    file_refresh = ""
    if HORROR_TOKEN_FILE.is_file():
        try:
            data = json.loads(HORROR_TOKEN_FILE.read_text(encoding="utf-8"))
            file_refresh = str((data or {}).get("refresh_token") or "").strip()
        except (OSError, json.JSONDecodeError) as exc:
            log("WARN", f"yt_horror_token.json unreadable: {exc}")
    in_actions = (os.environ.get("GITHUB_ACTIONS") or "").lower() == "true"
    refresh = env_refresh if in_actions and env_refresh else (file_refresh or env_refresh)
    _register(refresh)
    if not (cid and csec and refresh):
        return None
    return {"client_id": cid, "client_secret": csec, "refresh_token": refresh}


def exchange_callback(callback: str) -> Path:
    cid, csec = _client_secret()
    if not csec:
        raise SystemExit("Client secret tidak ada (YT_CLIENT_SECRET atau secrets/yt_client.json).")
    parsed = urlparse(callback.strip())
    qs = parse_qs(parsed.query)
    if not qs and "code=" in callback:
        qs = parse_qs(callback.split("?", 1)[-1])
    code = (qs.get("code") or [""])[0]
    state = (qs.get("state") or [""])[0]
    if not code:
        raise SystemExit("URL callback tidak berisi parameter code.")
    if state and state != OAUTH_STATE:
        log("WARN", f"state callback ({state}) beda dari yang diharapkan ({OAUTH_STATE}).")
    work = Path(tempfile.mkdtemp(prefix="ps_ex_"))
    try:
        body = work / "body"
        out = work / "out"
        form = urlencode({
            "grant_type": "authorization_code",
            "code": code,
            "client_id": cid,
            "client_secret": csec,
            "redirect_uri": OAUTH_REDIRECT,
        })
        body.write_text(form, encoding="utf-8")
        body.chmod(0o600)
        proc = subprocess.run(
            [
                "curl", "-sS", "-X", "POST", TOKEN_URL,
                "-H", "Content-Type: application/x-www-form-urlencoded",
                "--data-binary", f"@{body}",
                "-o", str(out), "-w", "%{http_code}",
            ],
            capture_output=True, text=True, timeout=45,
        )
        http = (proc.stdout or "").strip()
        raw = out.read_text(encoding="utf-8") if out.is_file() else ""
        try:
            data = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            data = {}
        if proc.returncode != 0 or not data.get("refresh_token"):
            raise SystemExit(f"Tukar kode gagal (HTTP {http or '?'}). {_scrub(raw)[:200]}")
        SECRETS.mkdir(parents=True, exist_ok=True)
        if HORROR_TOKEN_FILE.is_file():
            shutil.copyfile(HORROR_TOKEN_FILE, HORROR_TOKEN_FILE.with_suffix(".json.bak"))
        # Store only what we need; do not print.
        save = {k: data[k] for k in data if k in {"refresh_token", "scope", "token_type", "expiry", "expires_in"}}
        HORROR_TOKEN_FILE.write_text(json.dumps(save, indent=2) + "\n", encoding="utf-8")
        HORROR_TOKEN_FILE.chmod(0o600)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(
        "Refresh token channel Pararel Story disimpan di secrets/yt_horror_token.json (tidak di-commit). "
        "Pasang sebagai GitHub secret YT_HORROR_REFRESH_TOKEN — jangan pakai YT_REFRESH_TOKEN atau YT_KIDS_REFRESH_TOKEN. "
        "Contoh (nilai tidak ditampilkan):\n"
        "  python -c \"import json;from pathlib import Path;print(json.loads(Path('secrets/yt_horror_token.json').read_text())['refresh_token'], end='')\" | gh secret set YT_HORROR_REFRESH_TOKEN",
        flush=True,
    )
    return HORROR_TOKEN_FILE


def verify_horror_channel(access_token: str) -> dict:
    """Abort uploads unless the token is the Pararel Story channel."""
    work = Path(tempfile.mkdtemp(prefix="ps_ch_"))
    try:
        hdr = work / "hdr"
        out = work / "out"
        hdr.write_text(f"Authorization: Bearer {access_token}\n", encoding="utf-8")
        hdr.chmod(0o600)
        proc = subprocess.run(
            [
                "curl", "-sS", "-L",
                "https://www.googleapis.com/youtube/v3/channels?part=id,snippet&mine=true",
                "-H", f"@{hdr}",
                "-o", str(out), "-w", "%{http_code}",
            ],
            capture_output=True, text=True, timeout=45,
        )
        http = (proc.stdout or "0").strip()
        raw = out.read_text(encoding="utf-8") if out.is_file() else ""
        try:
            data = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            data = {}
        items = data.get("items") if isinstance(data, dict) else []
        if proc.returncode != 0 or not items:
            return {
                "ok": False,
                "error": f"Gagal memverifikasi channel Pararel Story (HTTP {http or '?'}). Upload dibatalkan.",
            }
        item = items[0] if isinstance(items[0], dict) else {}
        cid = str(item.get("id") or "")
        title = str((item.get("snippet") or {}).get("title") or "")
        handle = str((item.get("snippet") or {}).get("customUrl") or "")
        if cid != EXPECTED_CHANNEL_ID:
            return {
                "ok": False,
                "error": (
                    f"Token YouTube bukan channel Pararel Story ({EXPECTED_CHANNEL_ID}). "
                    f"Dapat id={cid or 'unknown'}. Upload dibatalkan. Tidak memakai token Rosa/Kids."
                ),
            }
        log("INFO", f"Channel guard OK: {EXPECTED_CHANNEL_ID} {title} {handle}".strip())
        return {"ok": True, "id": cid, "title": title}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def publish_horror(video: Path, title: str, description: str, tags: list[str], as_short: bool) -> dict:
    creds = load_horror_credentials()
    if not creds:
        return {
            "ok": False, "skipped": True, "kind": "missing",
            "error": "Token channel Pararel Story belum ada (YT_HORROR_REFRESH_TOKEN / secrets/yt_horror_token.json).",
        }
    import youtube_upload
    access, err = youtube_upload.refresh_access_token(creds)
    if not access:
        return err if isinstance(err, dict) else {"ok": False, "kind": "auth", "error": "Gagal refresh token horror."}
    guard = verify_horror_channel(access)
    if not guard.get("ok"):
        return {"ok": False, "skipped": True, "kind": "channel_guard", "error": guard.get("error") or "Channel guard gagal."}
    return youtube_upload.upload_short(
        video, title, description,
        category_id=CATEGORY_ENTERTAINMENT,
        privacy="public",
        language="id",
        access_token=access,
        as_short=as_short,
        tags=tags,
    )

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Render (and optionally upload) one Pararel Story cartoon")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("auth-url", help="Print the Google consent URL (state=horror_channel)")
    p_ex = sub.add_parser("exchange", help="Exchange a callback URL for secrets/yt_horror_token.json")
    p_ex.add_argument("callback", help="Full callback URL, or just the code")
    p.add_argument("--dry-run", dest="dry_run", action="store_true", default=True,
                   help="Render only; do not upload (default)")
    p.add_argument("--upload", dest="dry_run", action="store_false",
                   help="Upload after render if the horror token exists")
    p.add_argument("--sample", action="store_true", help="Render a 60-90s scene (and a Short if cheap)")
    p.add_argument("--short-only", action="store_true")
    p.add_argument("--force", action="store_true", help="Ignore the one-per-day guard")
    p.add_argument("--out", default="", help="Optional long/sample mp4 path")
    p.add_argument("--short-out", default="", help="Optional Short mp4 path")
    p.add_argument("--fallback", action="store_true", help="Skip LLM and use the built-in original story")
    return p.parse_args(argv)


def already_today(data: dict) -> dict | None:
    day = today_wita()
    for rec in data.get("videos") or []:
        if isinstance(rec, dict) and str(rec.get("date") or "") == day and rec.get("ok"):
            return rec
    return None


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.cmd == "auth-url":
        print(consent_url(), flush=True)
        return 0
    if args.cmd == "exchange":
        exchange_callback(args.callback)
        return 0

    posted = load_posted()
    if not args.sample and not args.force and not args.dry_run:
        rec = already_today(posted)
        if rec:
            log("INFO", f"Sudah ada unggahan Pararel Story hari ini ({rec.get('id')}); lewati.")
            return 0

    used = used_story_ids(posted)
    if args.fallback:
        story = fallback_story(sample=bool(args.sample))
    else:
        story = generate_story(sample=bool(args.sample), used=used)
    log("INFO", f"Using story {story['id']}: {story['title']} — {story['hook']}")

    work = Path(tempfile.mkdtemp(prefix="pararel_story_"))
    long_out = Path(args.out) if args.out else Path("/workspace/horror_sample_v2.mp4" if args.sample else work / "pararel_story.mp4")
    short_out = Path(args.short_out) if args.short_out else (
        Path("/workspace/horror_short_sample_v2.mp4") if args.sample else work / "pararel_story_short.mp4"
    )

    try:
        long_ev: list[dict] = []
        if not args.short_only:
            max_s = SAMPLE_MAX if args.sample else None
            video, _audio, dur, long_ev = render_dialogue(story, work / "long", fps=24, vertical=False, max_seconds=max_s)
            long_out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(video, long_out)
            log("INFO", f"Wrote {long_out} ({dur:.1f}s)")
            if not args.sample and (dur < LONG_MIN or dur > LONG_MAX):
                log("WARN", f"Durasi {dur:.1f}s di luar target 13-20 menit (tetap disimpan; unggah ditahan jika terlalu ekstrem).")

        if args.sample or args.short_only:
            # Vertical Short: same story, tighter budget.
            video, _audio, dur, _ev = render_dialogue(
                story, work / "short", fps=24, vertical=True, max_seconds=SHORT_TARGET,
            )
            short_out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(video, short_out)
            log("INFO", f"Wrote {short_out} ({dur:.1f}s)")

        if args.dry_run:
            log("INFO", "Dry-run: tidak unggah ke YouTube (default sampai sample v2 disetujui).")
            return 0

        creds = load_horror_credentials()
        if not creds:
            log("WARN", "Upload diminta, tapi token Pararel Story belum ada. Tidak unggah. Tidak menyentuh token Rosa/Kids.")
            return 0

        results = []
        if not args.short_only and long_out.is_file():
            # Guard 20 min hard max; YouTube unverified limit is 15 min — log a warning.
            dur = ffprobe_duration(long_out)
            if dur >= 15 * 60:
                log("WARN", f"Video {dur:.1f}s mungkin ditolak kanal belum terverifikasi (batas 15:00). Tetap mencoba jika --upload.")
            chapters = yt_chapters(long_ev, dur) if long_ev else []
            res = publish_horror(long_out, yt_title(story, short=False), yt_description(story, short=False, chapters=chapters), yt_tags(story), as_short=False)
            log("INFO", f"Upload long ok={res.get('ok')} skipped={res.get('skipped')} error={res.get('error') or ''}")
            results.append(("long", res))
        if (args.sample or args.short_only) and short_out.is_file():
            res = publish_horror(short_out, yt_title(story, short=True), yt_description(story, short=True), yt_tags(story), as_short=True)
            log("INFO", f"Upload short ok={res.get('ok')} skipped={res.get('skipped')} error={res.get('error') or ''}")
            results.append(("short", res))

        rec = {
            "date": today_wita(),
            "id": story["id"],
            "title": story["title"],
            "hook": story["hook"],
            "ok": any(r.get("ok") for _, r in results),
            "urls": {k: (r.get("url") or "") for k, r in results},
        }
        posted.setdefault("videos", []).append(rec)
        save_posted(posted)
        return 0 if rec["ok"] or all(r.get("skipped") for _, r in results) else 1
    finally:
        # keep /workspace sample outputs; clean temp
        if work.exists() and work.parent == Path(tempfile.gettempdir()):
            shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
