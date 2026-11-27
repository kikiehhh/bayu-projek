"""Gemini TTS helper for drama v3: PREBUILT voices only (no cloning). The API key is read from the env and never printed."""
import base64, json, os, sys, time, urllib.request, urllib.error, wave

def tts(text, voice, out_wav, model="gemini-2.5-flash-preview-tts", keyvar="GEMINI_API_KEY_3"):
    key = os.environ[keyvar]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {"contents": [{"parts": [{"text": text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        msg = e.read().decode()[:400]
        print("HTTP", e.code, msg.replace(key, "***")); return False
    part = d["candidates"][0]["content"]["parts"][0]["inlineData"]
    pcm = base64.b64decode(part["data"])
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
    print("ok", out_wav, part.get("mimeType"), round(len(pcm) / 48000, 2), "s"); return True

if __name__ == "__main__":
    tts(sys.argv[1], sys.argv[2], sys.argv[3], *(sys.argv[4:5] or []))


# ---------------------------------------------------------------- batched character lines
# One request per character (all of that character's lines, separated by pauses), then
# split on the silences. Raw responses and split lines are cached and never regenerated.
import hashlib
from pathlib import Path

import numpy as np

CACHE = Path(__file__).resolve().parent / "drama_cache" / "gemini"
SR_G = 24000


def line_key(cid, text):
    return hashlib.sha1(f"g1|{cid}|{text}".encode()).hexdigest()[:16]


def line_path(cid, text):
    return CACHE / f"line_{line_key(cid, text)}.wav"


def _read(p):
    with wave.open(str(p)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0


def _write(p, x):
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR_G)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def split_on_silence(x, n, thr_db=-38.0, min_gap=0.35):
    hop = int(0.01 * SR_G)
    e = np.array([np.sqrt(np.mean(x[i:i + hop] ** 2) + 1e-12) for i in range(0, len(x) - hop, hop)])
    db = 20 * np.log10(e + 1e-9)
    quiet = db < thr_db
    gaps, i = [], 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]:
                j += 1
            if (j - i) * 0.01 >= min_gap and i > 0 and j < len(quiet):
                gaps.append((j - i, i, j))
            i = j
        else:
            i += 1
    if len(gaps) < n - 1:
        raise ValueError(f"only {len(gaps)} gaps for {n} lines")
    cuts = sorted(sorted(gaps, reverse=True)[:n - 1], key=lambda g: g[1])
    bounds, start = [], 0
    for _, a, b in cuts:
        mid = (a + b) // 2
        bounds.append((start, mid * hop))
        start = mid * hop
    bounds.append((start, len(x)))
    return [x[a:b] for a, b in bounds]


def trim(x, thr_db=-42.0):
    hop = int(0.005 * SR_G)
    db = np.array([20 * np.log10(np.sqrt(np.mean(x[i:i + hop] ** 2) + 1e-12)) for i in range(0, len(x) - hop, hop)])
    on = np.where(db > thr_db)[0]
    if not len(on):
        return x
    a = max(0, on[0] * hop - int(0.03 * SR_G))
    b = min(len(x), (on[-1] + 1) * hop + int(0.08 * SR_G))
    y = x[a:b].copy()
    f = min(len(y), int(0.01 * SR_G))
    y[:f] *= np.linspace(0, 1, f)
    y[-f:] *= np.linspace(1, 0, f)
    return y


def gen_character(cid, voice, persona, directions, lines, keyvar="GEMINI_API_KEY_2"):
    """Generate (or load) all lines of one character with a single request."""
    CACHE.mkdir(parents=True, exist_ok=True)
    if all(line_path(cid, t).exists() for t in lines):
        return "cached"
    if len(lines) == 1:
        prompt = f"{persona} {directions[0]} Ucapkan persis kalimat ini saja:\n{lines[0]}"
    else:
        dirs = " ".join(f"Kalimat ke-{i + 1}: {d}" for i, d in enumerate(directions))
        prompt = (f"{persona} Bacakan {len(lines)} kalimat di bawah ini secara berurutan. {dirs} "
                  "Beri jeda hening sekitar dua detik di antara setiap kalimat. Jangan membacakan nomor atau keterangan apa pun, "
                  "ucapkan hanya kalimatnya:\n" + "\n".join(lines))
    raw = CACHE / f"raw_{hashlib.sha1(f'{voice}|{prompt}'.encode()).hexdigest()[:16]}.wav"
    if not raw.exists():
        if not tts(prompt, voice, str(raw), keyvar=keyvar):
            return "failed"
    x = _read(raw)
    parts = [x] if len(lines) == 1 else split_on_silence(x, len(lines))
    for t, p in zip(lines, parts):
        _write(line_path(cid, t), trim(p))
    return "generated"
