#!/usr/bin/env python3
"""Voice layer for the drama channel: pronunciation lexicon, prosody and
post-processing on top of free edge-tts voices (no cloning).

Why: edge-tts reads raw acronyms as words ("COD" -> "kod"), the Javanese
voice (jv-ID) applies Javanese a->o on word-final "a" ("aja" -> "ojo"), and
one fixed rate/pitch per character makes every line sound the same.

Pipeline per line:
  text (subtitle form) -> normalize() (TTS form, per voice)
  -> split into phrases at sentence ends and "..." (pauses we control)
  -> per-phrase prosody = character base + emotion + punctuation + tiny
     seeded jitter -> edge-tts -> trim -> EQ/compress
  -> joined with breath gaps -> returned as float32 mono @ 44.1 kHz
The lexicon choices were checked with Whisper (see drama_qa.py).
"""
from __future__ import annotations

import asyncio
import hashlib
import random
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100

# Acronyms are spelled letter by letter the Indonesian way.
LETTERS = {"A": "a", "B": "be", "C": "ce", "D": "de", "E": "e", "F": "ef", "G": "ge", "H": "ha", "I": "i",
           "J": "je", "K": "ka", "L": "el", "M": "em", "N": "en", "O": "o", "P": "pe", "Q": "ki", "R": "er",
           "S": "es", "T": "te", "U": "u", "V": "fe", "W": "we", "X": "eks", "Y": "ye", "Z": "zet"}
ACRONYMS = {"COD", "HP", "RT", "RW", "WA", "TV", "KTP", "ATM", "PKK", "SMA", "SMP", "SD", "BPJS", "PLN", "DM"}
SPECIAL = {"OK": "oke", "Ok": "oke", "ok": "oke"}
# Loanwords / tricky words (tested with Whisper on these voices).
WORDS = [
    (r"\bse-(?=[A-Z])", "se "), (r"\bBu (?=Ningsih\b)", "Bu, "), (r"\bonline\b", "onlen"), (r"\boffline\b", "oflen"), (r"\bLho\b", "Loh"), (r"\blho\b", "loh"),
    (r"\bkonten kreator\b", "konten kreator"), (r"\bsubscriber\b", "sabskraiber"),
    (r"\bsubscribers\b", "sabskraiber"), (r"\bfollowers?\b", "folower"), (r"\bupload\b", "aplod"),
    (r"\bngutang\b", "utang"),
]
UNITS = ["", "satu", "dua", "tiga", "empat", "lima", "enam", "tujuh", "delapan", "sembilan", "sepuluh", "sebelas"]


def terbilang(n: int) -> str:
    if n < 12:
        return UNITS[n] if n else "nol"
    if n < 20:
        return UNITS[n - 10] + " belas"
    if n < 100:
        return UNITS[n // 10] + " puluh" + ("" if n % 10 == 0 else " " + UNITS[n % 10])
    if n < 200:
        return "seratus" + ("" if n == 100 else " " + terbilang(n - 100))
    if n < 1000:
        return UNITS[n // 100] + " ratus" + ("" if n % 100 == 0 else " " + terbilang(n % 100))
    if n < 2000:
        return "seribu" + ("" if n == 1000 else " " + terbilang(n - 1000))
    if n < 1_000_000:
        return terbilang(n // 1000) + " ribu" + ("" if n % 1000 == 0 else " " + terbilang(n % 1000))
    if n < 1_000_000_000:
        return terbilang(n // 1_000_000) + " juta" + ("" if n % 1_000_000 == 0 else " " + terbilang(n % 1_000_000))
    return str(n)


def _num(m):
    s = m.group(0)
    if "," in s:  # decimal comma: 4,7 -> empat koma tujuh
        a, b = s.split(",", 1)
        return terbilang(int(a.replace(".", ""))) + " koma " + " ".join(terbilang(int(c)) for c in b)
    return terbilang(int(s.replace(".", "")))


def normalize(text: str, voice: str = "") -> str:
    t = text
    # Rp 4,7 juta / Rp4.700.000
    t = re.sub(r"Rp\.?\s?([\d.,]+)(\s?(ribu|juta|miliar))?",
               lambda m: f"{m.group(1)}{m.group(2) or ''} rupiah", t)
    t = re.sub(r"\d+(?:\.\d{3})*(?:,\d+)?", _num, t)
    if voice.startswith("jv-"):
        # Javanese voice turns word-final open "a" into "o" ("aja" -> "ojo").
        t = re.sub(r"\b(\w*?[^aA\W])a\b", r"\1ah", t)
    for k, v in SPECIAL.items():
        t = re.sub(rf"\b{k}\b", v, t)
    t = re.sub(r"\b[A-Z]{2,5}\b", lambda m: " ".join(LETTERS[c] for c in m.group(0))
               if m.group(0) in ACRONYMS else m.group(0), t)
    for pat, rep in WORDS:
        t = re.sub(pat, rep, t, flags=re.I if pat.islower() else 0)
    # shouted words: keep stretch but use normal case (TTS reads ALLCAPS oddly)
    t = re.sub(r"\b[A-Z]{3,}\b", lambda m: m.group(0).capitalize(), t)
    # long vowel stretches split into syllables ("Paaak" -> "Pak"); keep ≤2 repeats
    t = re.sub(r"([aiueo])\1{2,}", r"\1\1", t, flags=re.I)
    t = re.sub(r"\b(P|p)aak\b", r"\1ak", t)
    return re.sub(r"\s+", " ", t).strip()


# Emotion prosody offsets: (rate %, pitch Hz, volume %)
EMOTION = {
    "normal": (0, 0, 0), "talk": (0, 0, 0), "happy": (5, 4, 4), "shock": (10, 9, 12),
    "angry": (7, 3, 15), "sad": (-11, -6, -6), "worried": (-5, 2, -2), "smug": (-7, -3, 0),
}


def phrases(text: str):
    """Split at sentence ends and ellipses; returns [(phrase, pause_after_s)]."""
    parts = re.split(r"(\.\.\.|…|[.!?]+)", text)
    out, cur = [], ""
    for p in parts:
        if not p:
            continue
        if re.fullmatch(r"\.\.\.|…|[.!?]+", p):
            cur += p
            pause = 0.34 if p in ("...", "…") else (0.16 if "!" in p else 0.22)
            if cur.strip():
                out.append((cur.strip(), pause))
            cur = ""
        else:
            cur += p
    if cur.strip():
        out.append((cur.strip(), 0.0))
    if out:
        out[-1] = (out[-1][0], 0.0)
    # merge very short tail fragments ("ya!") into previous phrase
    merged = []
    for ph, pa in out:
        if merged and len(ph.split()) <= 1 and not ph.endswith(("...", "?", "!")):
            merged[-1] = (merged[-1][0] + " " + ph, pa)
        else:
            merged.append((ph, pa))
    return merged


def _fmt(v, unit):
    return f"{int(round(v)):+d}{unit}"


def prosody(base, expr, phrase, seed, whisper=False):
    voice, pitch, rate = base
    r = int(rate.rstrip("%"))
    p = int(pitch.rstrip("Hz"))
    vol = 0
    er, ep, ev = EMOTION.get(expr, (0, 0, 0))
    r, p, vol = r + er, p + ep, vol + ev
    if phrase.rstrip().endswith("!"):
        p += 3
        vol += 8
        r += 3
    if phrase.rstrip().endswith("?"):
        p += 2
    if phrase.rstrip().endswith(("...", "…")):
        r -= 6
    rnd = random.Random(seed)
    r += rnd.uniform(-3, 3)
    p += rnd.uniform(-2.5, 2.5)
    if whisper:
        r -= 10
        vol -= 15
    vol = max(-50, min(vol, 30))
    return voice, _fmt(p, "Hz"), _fmt(r, "%"), _fmt(vol, "%")


async def _edge(text, voice, pitch, rate, volume, dest):
    import edge_tts
    await edge_tts.Communicate(text, voice, pitch=pitch, rate=rate, volume=volume).save(str(dest))


def _synth(text, voice, pitch, rate, volume, cache: Path):
    key = hashlib.sha1(f"v2|{text}|{voice}|{pitch}|{rate}|{volume}".encode()).hexdigest()[:16]
    wav = cache / f"{key}.wav"
    if not wav.is_file():
        mp3 = cache / f"{key}.mp3"
        for attempt in range(5):
            try:
                asyncio.run(_edge(text, voice, pitch, rate, volume, mp3))
                break
            except Exception:  # noqa: BLE001
                if attempt == 4:
                    raise
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-af",
                        "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.02,"
                        "areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.04,areverse,"
                        "highpass=f=85,equalizer=f=250:t=q:w=1.2:g=-2,equalizer=f=3200:t=q:w=1.0:g=2.5,"
                        "acompressor=threshold=-20dB:ratio=2.5:attack=6:release=90:makeup=1.5,"
                        "afade=t=in:d=0.012", "-ar", str(SR), "-ac", "1", str(wav)], check=True)
    with wave.open(str(wav)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    n = min(len(x), int(0.02 * SR))
    if n:
        x[-n:] *= np.linspace(1, 0, n)
    return x


def line_audio(text, base, expr="normal", whisper=False, cache: Path = Path("/tmp")):
    """Returns (samples float32, tts_text)."""
    cache.mkdir(parents=True, exist_ok=True)
    tts_text = normalize(text, base[0])
    seed = int(hashlib.md5(text.encode()).hexdigest()[:8], 16)
    chunks = []
    for i, (ph, pause) in enumerate(phrases(tts_text)):
        v, p, r, vol = prosody(base, expr, ph, seed + i, whisper)
        x = _synth(ph, v, p, r, vol, cache)
        chunks.append(x)
        if pause:
            jitter = random.Random(seed + 99 + i).uniform(-0.04, 0.05)
            chunks.append(np.zeros(int((pause + jitter) * SR), np.float32))
    return np.concatenate(chunks) if chunks else np.zeros(1, np.float32), tts_text


# ------------------------------------------------------------------ room / mixing

def room_ir(kind: str, seed=3):
    """Small synthetic impulse responses (no samples)."""
    rng = np.random.default_rng(seed)
    if kind == "outdoor":
        dur, decay, wet = 0.12, 0.03, 0.05
    elif kind == "offscreen":
        dur, decay, wet = 0.45, 0.12, 0.35
    else:  # indoor room
        dur, decay, wet = 0.35, 0.08, 0.13
    n = int(dur * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-t / decay)
    # darker tail
    X = np.fft.rfft(ir)
    f = np.fft.rfftfreq(n, 1 / SR)
    X *= 1 / (1 + (f / 4500) ** 2)
    ir = np.fft.irfft(X, n)
    ir[: int(0.004 * SR)] = 0  # pre-delay
    ir = ir / (np.sqrt(np.sum(ir ** 2)) + 1e-9) * wet
    ir[0] = 1.0
    return ir.astype(np.float32)


def apply_room(x, kind):
    ir = room_ir(kind)
    n = len(x) + len(ir) - 1
    N = 1 << (n - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, N) * np.fft.rfft(ir, N), N)[:n]
    if kind == "offscreen":
        Y = np.fft.rfft(y)
        f = np.fft.rfftfreq(len(y), 1 / SR)
        Y *= 1 / (1 + (f / 2600) ** 4)
        y = np.fft.irfft(Y, len(y)) * 0.8
    return y.astype(np.float32)
