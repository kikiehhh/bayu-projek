"""Audio engine for Kids Family: original melody + backing synth + 'sung' TTS.

* Melody is generated per song (seeded) on a major pentatonic scale.
* Backing is synthesised with numpy (plucked guitar/ukulele, music box, bass,
  soft drums). No samples, no soundfonts, no copyrighted material.
* Singing is best-effort: each lyric word is spoken by a free neural TTS voice
  (edge-tts, Indonesian), cut into syllables, pitch-shifted to the melody note
  and time-stretched to the note length with rubberband (ffmpeg). If TTS is
  unavailable the song still renders as an instrumental karaoke track.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import random
import re
import subprocess
import tempfile
import threading
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

SR = 44100
VOICE = "id-ID-GadisNeural"
SPLIT_CV = False  # experiment: onset/vowel/coda split scored worse on a whisper intelligibility check
PENT = [0, 2, 4, 7, 9]
BASE = Path(__file__).resolve().parent
CACHE = BASE / "kids_cache"

# ---------------------------------------------------------------- syllables

_VOW = "aeiou"


def syllabify(word: str) -> list[str]:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return []
    units: list[list] = []
    i = 0
    while i < len(w):
        ch = w[i]
        if ch in _VOW:
            units.append(["v", ch])
            i += 1
        else:
            two = w[i:i + 2]
            if two in ("ng", "ny", "sy", "kh"):
                units.append(["c", two])
                i += 2
            else:
                units.append(["c", ch])
                i += 1
    if len(units) >= 2 and units[-1][0] == "v" and units[-2][0] == "v" and units[-2][1] + units[-1][1] in ("ai", "au", "oi"):
        units[-2:] = [["v", units[-2][1] + units[-1][1]]]
    nuclei = [k for k, u in enumerate(units) if u[0] == "v"]
    if not nuclei:
        return [w]
    sylls: list[str] = []
    prev_end = 0
    for idx, nk in enumerate(nuclei):
        between = units[prev_end:nk]
        if idx == 0:
            onset = between
            coda_prev = []
        else:
            if len(between) <= 1:
                coda_prev, onset = [], between
            else:
                coda_prev, onset = between[:1], between[1:]
            sylls[-1] += "".join(u[1] for u in coda_prev)
        sylls.append("".join(u[1] for u in onset) + units[nk][1])
        prev_end = nk + 1
    sylls[-1] += "".join(u[1] for u in units[prev_end:])
    return sylls


# ------------------------------------------------------------------- melody

VERSE_SETS = [
    ([2, 3, 4, 3, 2], [4, 3, 2, 1, 1], [3, 2, 1, 0, 0]),
    ([0, 2, 4, 3, 2], [3, 2, 3, 1, 1], [4, 3, 2, 1, 0]),
    ([2, 2, 3, 4, 3], [4, 4, 3, 2, 1], [3, 2, 2, 1, 0]),
]
CHORUS_SETS = [
    ([4, 5, 6, 5, 4], [6, 5, 4, 3, 3], [5, 4, 3, 1, 0]),
    ([3, 5, 6, 5, 3], [5, 6, 5, 4, 2], [4, 3, 2, 1, 0]),
    ([5, 6, 5, 4, 5], [6, 5, 4, 3, 2], [4, 2, 1, 0, 0]),
]
# chords (semitone offsets from key root)
CH = {"I": [0, 4, 7], "IV": [5, 9, 12], "V": [7, 11, 14], "vi": [9, 12, 16]}
VERSE_CH = [("I", "vi"), ("IV", "V"), ("I", "vi"), ("V", "I")]
CHORUS_CH = [("I", "IV"), ("V", "vi"), ("I", "IV"), ("V", "I")]


def pent_pitch(root: int, idx: int) -> int:
    o, k = divmod(idx, 5)
    return root + 12 * o + PENT[k]


def hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def song_params(song: dict, cycle: int) -> tuple[int, float]:
    root = song["root"] + [0, -2, 2, -1][cycle % 4]
    root = max(55, min(62, root))
    bpm = song["bpm"] + [0, -4, 4, -2][cycle % 4]
    return root, float(bpm)


def structure(kind: str) -> list[str]:
    if kind == "short":
        return ["intro1", "V0", "C", "outro1"]
    return ["intro2", "V0", "C", "V1", "C", "V2", "C", "outro2"]


def song_duration(song: dict, cycle: int, kind: str) -> float:
    _, bpm = song_params(song, cycle)
    bar = 240.0 / bpm
    bars = 0
    for s in structure(kind):
        bars += int(s[-1]) if s.startswith(("intro", "outro")) else 8
    return bars * bar


def _interp(anchors: list[int], t: float) -> float:
    x = t * (len(anchors) - 1)
    i = min(int(x), len(anchors) - 2)
    f = x - i
    return anchors[i] * (1 - f) + anchors[i + 1] * f


def _rhythm(n: int, finals: list[bool], rng: random.Random) -> list[int]:
    total = max(14, n)
    d = [1] * n
    r = total - n
    add = min(r, 3)
    d[-1] += add
    r -= add
    cand = [i for i in range(n - 1) if finals[i]] or list(range(max(n - 1, 1)))
    order = cand[:]
    rng.shuffle(order)
    k = 0
    while r > 0 and order:
        d[order[k % len(order)]] += 1
        r -= 1
        k += 1
    return d


def _sing_syllables(word: str, lang: str) -> list[tuple[str, list[str]]]:
    """(display text, DiffSinger phonemes) per sung syllable."""
    try:
        import kids_sing
        ph = kids_sing.syllables(word, lang)
    except Exception:
        ph = []
    if lang == "id":
        txt = syllabify(word.replace("é", "e"))
        if len(txt) != len(ph):
            txt = [word] * len(ph) if ph else txt
        if not ph:
            ph = [[] for _ in txt]
        return list(zip(txt, ph))
    if not ph:
        raise ValueError(f"no English pronunciation for {word!r}")
    return [(word if i == 0 else "", q) for i, q in enumerate(ph)]


def build_chant(lines_text: list[str], lang: str, root: int = 60, bpm: float = 104.0, key: str = "chant") -> dict:
    """A short sung greeting/goodbye: 1 intro bar, 2 bars per line, 1 outro bar."""
    song = {"id": key, "title": "", "root": root, "bpm": bpm, "lang": lang,
            "verses": [lines_text], "chorus": lines_text}
    beat = 60.0 / bpm
    bar = beat * 4
    slot = beat / 2
    rng = random.Random(key)
    shapes = [[2, 4, 3, 2, 3], [3, 4, 5, 3, 1], [2, 3, 4, 2, 1], [4, 3, 2, 1, 0]]
    t = 0.0
    bars, lines = [{"t": 0.0, "chord": "I", "sec": "intro1"}], []
    t += bar
    chs = [("I", "IV"), ("V", "I"), ("IV", "V"), ("V", "I")]
    for li, line in enumerate(lines_text):
        words = re.sub(r"[^a-zA-Z' ]", " ", line).split()
        sylls, finals = [], []
        for wi, w in enumerate(words):
            ss = _sing_syllables(w, lang)
            for si, sy in enumerate(ss):
                sylls.append((wi, si, sy))
                finals.append(si == len(ss) - 1)
        n = len(sylls)
        dur = _rhythm(n, finals, rng)
        anchors = shapes[li % len(shapes)] if li < len(lines_text) - 1 else shapes[3]
        notes, pos = [], 0
        for k, (wi, si, sy) in enumerate(sylls):
            idx = int(round(_interp(anchors, k / max(n - 1, 1)))) if k < n - 1 else anchors[-1]
            notes.append({"word": wi, "sidx": si, "text": sy[0], "ph": sy[1], "midi": pent_pitch(root, idx),
                          "t0": t + pos * slot, "t1": t + (pos + dur[k]) * slot})
            pos += dur[k]
        wl = []
        for wi, w in enumerate(words):
            ns = [x for x in notes if x["word"] == wi]
            wl.append({"text": w, "t0": ns[0]["t0"], "t1": ns[-1]["t1"], "syl": ns})
        lines.append({"t0": t, "t1": notes[-1]["t1"], "sec": "C", "chorus": True, "words": wl, "notes": notes,
                      "text": " ".join(words), "li": li})
        for b in range(2):
            bars.append({"t": t, "chord": chs[li % 4][b], "sec": "C"})
            t += bar
    bars.append({"t": t, "chord": "I", "sec": "outro1"})
    t += bar
    return {"song": song, "root": root, "bpm": bpm, "beat": beat, "bar": bar, "kind": "chant", "bars": bars,
            "lines": lines, "dur": t, "cycle": 0, "lang": lang}


def build_plan(song: dict, cycle: int, kind: str) -> dict:
    lang = song.get("lang", "id")
    root, bpm = song_params(song, cycle)
    beat = 60.0 / bpm
    bar = beat * 4
    slot = beat / 2
    rng = random.Random(f"{song['id']}-{cycle}")
    vset = VERSE_SETS[rng.randrange(3)]
    cset = CHORUS_SETS[rng.randrange(3)]
    t = 0.0
    bars: list[dict] = []
    lines: list[dict] = []
    for sec in structure(kind):
        if sec.startswith("intro") or sec.startswith("outro"):
            nb = int(sec[-1])
            for b in range(nb):
                ch = ("I", "V")[b % 2] if sec.startswith("intro") else (("IV", "I")[b % 2] if nb == 2 else "I")
                bars.append({"t": t, "chord": ch, "sec": sec})
                t += bar
            continue
        chorus = sec == "C"
        text = song["chorus"] if chorus else song["verses"][int(sec[1:])]
        shapes = (cset[0], cset[1], cset[0], cset[2]) if chorus else (vset[0], vset[1], vset[0], vset[2])
        chs = CHORUS_CH if chorus else VERSE_CH
        for li, line in enumerate(text):
            words = re.sub(r"[^a-zA-Z' ]", " ", line).split()
            sylls, finals, widx = [], [], []
            for wi, w in enumerate(words):
                ss = _sing_syllables(w, lang)
                for si, s in enumerate(ss):
                    sylls.append((wi, si, s))
                    finals.append(si == len(ss) - 1)
            n = len(sylls)
            dur = _rhythm(n, finals, rng)
            anchors = shapes[li]
            line_t = t
            notes = []
            pos = 0
            for k, (wi, si, s) in enumerate(sylls):
                x = k / max(n - 1, 1)
                idx = int(round(_interp(anchors, x)))
                if k == n - 1:
                    idx = anchors[-1]
                notes.append({
                    "word": wi, "sidx": si, "text": s[0], "ph": s[1], "midi": pent_pitch(root, idx),
                    "t0": line_t + pos * slot, "t1": line_t + (pos + dur[k]) * slot,
                })
                pos += dur[k]
            for b in range(2):
                bars.append({"t": t, "chord": chs[li][b], "sec": sec})
                t += bar
            wl = []
            for wi, w in enumerate(words):
                ns = [x for x in notes if x["word"] == wi]
                wl.append({"text": w, "t0": ns[0]["t0"], "t1": ns[-1]["t1"], "syl": ns})
            lines.append({
                "t0": line_t, "t1": notes[-1]["t1"], "sec": sec, "chorus": chorus,
                "words": wl, "notes": notes, "text": " ".join(words), "li": li,
            })
    return {
        "song": song, "root": root, "bpm": bpm, "beat": beat, "bar": bar, "kind": kind,
        "bars": bars, "lines": lines, "dur": t + 0.0, "cycle": cycle, "lang": lang,
    }


# ------------------------------------------------------------------ synth

def _add(buf: np.ndarray, start: float, sig: np.ndarray, gain: float = 1.0) -> None:
    i = int(start * SR)
    if i >= len(buf):
        return
    n = min(len(sig), len(buf) - i)
    if n > 0:
        buf[i:i + n] += sig[:n] * gain


def _fade(sig: np.ndarray, ms: float = 15.0) -> np.ndarray:
    n = min(int(SR * ms / 1000), len(sig) // 2)
    if n > 0:
        sig[-n:] *= np.linspace(1, 0, n)
        sig[:n] *= np.linspace(0, 1, n)
    return sig


def pluck(freq: float, dur: float, rng: np.random.Generator, decay: float = 0.995) -> np.ndarray:
    n = int(dur * SR)
    L = max(2, int(round(SR / freq)))
    out = np.zeros(n + L * 2)
    seed = rng.uniform(-1, 1, L)
    seed = np.convolve(seed, [0.5, 0.5], mode="same")
    out[:L] = seed
    pos = L
    while pos < n:
        a = out[pos - L:pos]
        b = np.concatenate([[out[pos - L - 1] if pos - L - 1 >= 0 else 0.0], a[:-1]])
        out[pos:pos + L] = decay * 0.5 * (a + b)
        pos += L
    sig = out[:n]
    return _fade(sig * 0.8, 20)


def musicbox(freq: float, dur: float = 0.9) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    sig = np.zeros_like(t)
    for r, a, d in ((1, 1.0, 4.5), (2.0, 0.35, 7.0), (3.0, 0.18, 9.0), (4.17, 0.08, 12.0)):
        sig += a * np.sin(2 * np.pi * freq * r * t) * np.exp(-d * t)
    return _fade(sig * 0.5, 10)


def bass_note(freq: float, dur: float = 0.45) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    sig = (np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(4 * np.pi * freq * t)) * np.exp(-3.2 * t)
    return _fade(sig * 0.7, 10)


def kick() -> np.ndarray:
    t = np.arange(int(0.18 * SR)) / SR
    f = 45 + 90 * np.exp(-t * 28)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 18) * 0.9


def clap(rng: np.random.Generator) -> np.ndarray:
    t = np.arange(int(0.14 * SR)) / SR
    nz = rng.uniform(-1, 1, len(t))
    nz = nz - np.convolve(nz, np.ones(6) / 6, mode="same")
    return nz * np.exp(-t * 32) * 0.55


def shaker(rng: np.random.Generator) -> np.ndarray:
    t = np.arange(int(0.05 * SR)) / SR
    nz = rng.uniform(-1, 1, len(t))
    nz = np.diff(nz, prepend=0)
    return nz * np.exp(-t * 70) * 0.28


def render_instrumental(plan: dict, melody_gain: float = 0.28) -> np.ndarray:
    rng = np.random.default_rng(int(hashlib.md5(plan["song"]["id"].encode()).hexdigest()[:8], 16))
    n = int((plan["dur"] + 2.5) * SR)  # tail for the last chord ring
    mix = np.zeros(n)
    root, beat, bar = plan["root"], plan["beat"], plan["bar"]
    for bi, b in enumerate(plan["bars"]):
        sec = b["sec"]
        is_c = sec == "C"
        is_intro = sec.startswith("intro")
        is_outro = sec.startswith("outro")
        offs = CH[b["chord"]]
        t0 = b["t"]
        # bass on 1 and 3 (and walking 5th on 4 in chorus)
        broot = root + offs[0] - 24
        _add(mix, t0, bass_note(hz(broot)), 0.9)
        _add(mix, t0 + 2 * beat, bass_note(hz(broot + (7 if is_c else 0))), 0.8)
        # strum on 2 and 4
        if not is_outro or bi == len(plan["bars"]) - 1:
            for k in (1, 3):
                for j, o in enumerate(offs):
                    _add(mix, t0 + k * beat + j * 0.012, pluck(hz(root + o - 12), beat * 1.6, rng), 0.33)
        # music-box arpeggio eighths
        arp = [offs[0], offs[1], offs[2], offs[1] + 0, offs[0] + 12, offs[2], offs[1], offs[0] + 12]
        if is_intro or is_c or is_outro:
            for k, o in enumerate(arp):
                _add(mix, t0 + k * beat / 2, musicbox(hz(root + o + 12)), 0.16 if not is_c else 0.2)
        # drums
        for k in range(8):
            _add(mix, t0 + k * beat / 2, shaker(rng), 0.8 if k % 2 else 0.5)
        if not is_outro:
            for k in (0, 2):
                _add(mix, t0 + k * beat, kick(), 0.6)
            if is_c or sec in ("V1", "V2"):
                for k in (1, 3):
                    _add(mix, t0 + k * beat, clap(rng), 0.45)
    # doubled melody (music box) so the tune stays clear even if the voice is weak
    for ln in plan["lines"]:
        for nt in ln["notes"]:
            d = min(1.2, nt["t1"] - nt["t0"] + 0.25)
            _add(mix, nt["t0"], musicbox(hz(nt["midi"]), d + 0.3), melody_gain * (1.2 if ln["chorus"] else 1.0))
    return mix


def bed(duration: float, root: int = 60) -> np.ndarray:
    """Soft music-box bed for spoken cards."""
    n = int(duration * SR)
    mix = np.zeros(n)
    prog = ["I", "vi", "IV", "V"]
    t = 0.0
    k = 0
    while t < duration:
        offs = CH[prog[k % 4]]
        for j in range(8):
            _add(mix, t + j * 0.3, musicbox(hz(root + offs[j % 3] + (12 if j % 2 else 0) + 12)), 0.22)
        _add(mix, t, bass_note(hz(root + offs[0] - 24)), 0.5)
        t += 2.4
        k += 1
    return _fade(mix, 400)


# --------------------------------------------------------------- TTS/voice

def _ffmpeg(args: list[str]) -> None:
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {r.stderr[-300:]}")


def read_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        n = w.getnframes()
        ch = w.getnchannels()
        raw = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        raw = raw.reshape(-1, ch).mean(axis=1)
    return raw


def write_wav(path: Path, x: np.ndarray) -> None:
    y = np.clip(x, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((y * 32767).astype(np.int16).tobytes())


async def _tts_many(items: list[tuple[str, Path]], rate: str, voice: str = VOICE) -> None:
    import edge_tts
    sem = asyncio.Semaphore(6)

    async def one(text: str, out: Path):
        for attempt in range(4):
            try:
                async with sem:
                    await edge_tts.Communicate(text, voice, rate=rate).save(str(out))
                if out.is_file() and out.stat().st_size > 500:
                    return
            except Exception:
                await asyncio.sleep(1.5 * (attempt + 1))
        raise RuntimeError(f"TTS failed for {text!r}")

    await asyncio.gather(*(one(t, p) for t, p in items))


def tts_words(texts: list[str], rate: str = "-8%", voice: str = VOICE) -> dict[str, np.ndarray]:
    """Return mono 44.1k arrays for each text (cached on disk)."""
    d = CACHE / "tts"
    d.mkdir(parents=True, exist_ok=True)
    todo, paths = [], {}
    for t in texts:
        key = hashlib.md5(f"{voice}|{rate}|{t}".encode()).hexdigest()
        wav = d / f"{key}.wav"
        paths[t] = wav
        if not wav.is_file():
            todo.append((t, d / f"{key}.mp3"))
    if todo:
        asyncio.run(_tts_many(todo, rate, voice))
        for t, mp3 in todo:
            _ffmpeg(["-i", str(mp3), "-ar", str(SR), "-ac", "1", str(paths[t])])
            mp3.unlink(missing_ok=True)
    return {t: read_wav(p) for t, p in paths.items()}


def _env(x: np.ndarray, hop: int) -> np.ndarray:
    n = len(x) // hop
    if n == 0:
        return np.zeros(1)
    return np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1))


def trim_silence(x: np.ndarray) -> np.ndarray:
    if len(x) == 0:
        return x
    hop = 220
    e = _env(x, hop)
    thr = max(e.max() * 0.04, 1e-4)
    idx = np.where(e > thr)[0]
    if len(idx) == 0:
        return x
    a = max(0, (idx[0] - 1) * hop)
    b = min(len(x), (idx[-1] + 2) * hop)
    return x[a:b]


def split_syllables(x: np.ndarray, n: int) -> list[np.ndarray]:
    if n <= 1 or len(x) < n * 800:
        return [x] if n <= 1 else [x[i * len(x) // n:(i + 1) * len(x) // n] for i in range(n)]
    hop = 220
    e = np.convolve(_env(x, hop), np.ones(3) / 3, mode="same")
    cuts = [0]
    L = len(x)
    for k in range(1, n):
        target = k * L / n
        lo = max(int((target - 0.28 * L / n) / hop), 1)
        hi = min(int((target + 0.28 * L / n) / hop), len(e) - 1)
        if hi <= lo:
            cuts.append(int(target))
            continue
        j = lo + int(np.argmin(e[lo:hi]))
        cuts.append(max(j * hop, cuts[-1] + 400))
    cuts.append(L)
    return [x[cuts[i]:cuts[i + 1]] for i in range(n)]


def f0_est(x: np.ndarray, fmin: float = 120, fmax: float = 420) -> float | None:
    win, hop = 2048, 512
    if len(x) < win:
        x = np.pad(x, (0, win - len(x)))
    lo, hi = int(SR / fmax), int(SR / fmin)
    vals = []
    for s in range(0, len(x) - win + 1, hop):
        fr = x[s:s + win] * np.hanning(win)
        if np.sqrt((fr ** 2).mean()) < 0.01:
            continue
        sp = np.fft.rfft(fr, 2 * win)
        ac = np.fft.irfft(sp * np.conj(sp))[:hi + 2]
        if ac[0] <= 0:
            continue
        ac = ac / ac[0]
        seg = ac[lo:hi]
        k = int(np.argmax(seg))
        if seg[k] > 0.45:
            vals.append(SR / (lo + k))
    return float(np.median(vals)) if vals else None


def nucleus_span(x: np.ndarray) -> tuple[int, int]:
    """Indices of the voiced vowel-like core of a syllable (onset/coda consonants are outside)."""
    hop = 441
    n = len(x) // hop
    if n < 4:
        return 0, len(x)
    fr = x[: n * hop].reshape(n, hop)
    e = np.sqrt((fr ** 2).mean(axis=1))
    z = (np.abs(np.diff(np.sign(fr), axis=1)) > 0).mean(axis=1)
    voiced = (e > 0.3 * e.max()) & (z < 0.2)
    best, cur_s, bs, be = 0, None, 0, n
    for i in range(n + 1):
        v = voiced[i] if i < n else False
        if v and cur_s is None:
            cur_s = i
        if (not v) and cur_s is not None:
            if i - cur_s > best:
                best, bs, be = i - cur_s, cur_s, i
            cur_s = None
    if best == 0:
        return 0, len(x)
    a, b = max(0, bs * hop - hop // 2), min(len(x), be * hop + hop // 2)
    if a < 0.02 * SR:
        a = 0
    if len(x) - b < 0.02 * SR:
        b = len(x)
    return a, b


_ctr = 0
_ctr_lock = threading.Lock()


def _pitch_stretch(chunk: np.ndarray, ratio: float, tempo: float, work: Path) -> np.ndarray:
    global _ctr
    with _ctr_lock:
        _ctr += 1
        i = _ctr
    a, b = work / f"c{i}_in.wav", work / f"c{i}_out.wav"
    write_wav(a, chunk)
    af = f"rubberband=pitch={ratio:.5f}:tempo={tempo:.5f}:formant=preserved:transients=mixed:pitchq=quality"
    _ffmpeg(["-i", str(a), "-af", af, "-ar", str(SR), "-ac", "1", str(b)])
    out = read_wav(b)
    a.unlink(missing_ok=True)
    b.unlink(missing_ok=True)
    return out


VB_CACHE = Path(os.environ.get("KIDS_VB_DIR", str(BASE / "kids_cache" / "vb")))
_SINGER = None


def get_singer():
    global _SINGER
    if _SINGER is None:
        import kids_sing
        _SINGER = kids_sing.Singer(kids_sing.ensure_voicebank(VB_CACHE))
    return _SINGER


def render_vocals(plans: list[dict], offsets: list[float], total_len: float, work: Path, progress=None) -> tuple[np.ndarray, dict]:
    """Sing every line with DiffSinger (Chiaki). Returns (vocal track, stats)."""
    sg = get_singer()
    voc = np.zeros(int(total_len * SR) + 2 * SR)
    cache: dict[str, tuple[np.ndarray, float]] = {}
    n_lines = 0
    total_lines = sum(len(p["lines"]) for p in plans)
    for p, off in zip(plans, offsets):
        lang = p.get("lang", "id")
        for ln in p["lines"]:
            notes = [{"ph": nt["ph"], "midi": nt["midi"], "t0": nt["t0"] - ln["t0"] + 1.0, "t1": nt["t1"] - ln["t0"] + 1.0}
                     for nt in ln["notes"] if nt.get("ph")]
            if not notes:
                continue
            key = hashlib.md5(json.dumps([lang, [(n["ph"], n["midi"], round(n["t0"], 3), round(n["t1"], 3)) for n in notes]]).encode()).hexdigest()
            if key not in cache:
                cache[key] = sg.render_phrase(notes, lang)
            wav, ts = cache[key]
            start = off + ln["t0"] + (ts - 1.0)
            y = wav.copy()
            fade = int(0.03 * SR)
            y[:fade] *= np.linspace(0, 1, fade)
            y[-fade:] *= np.linspace(1, 0, fade)
            _add(voc, start, y, 1.0)
            n_lines += 1
            if progress and n_lines % 10 == 0:
                progress(f"sang {n_lines}/{total_lines} lines")
    pk = np.abs(voc).max()
    if pk > 1e-4:
        voc *= 0.85 / pk
    return voc, {"engine": "diffsinger-chiaki", "lines": n_lines, "unique_phrases": len(cache)}


def render_vocals_tts(plans: list[dict], offsets: list[float], total_len: float, work: Path) -> tuple[np.ndarray, dict]:
    """Old fallback: edge-tts syllables pitch-shifted. Indonesian only."""
    words = sorted({w["text"].lower() for p in plans for ln in p["lines"] for w in ln["words"]})
    wav = tts_words(words)
    prepared: dict[str, list[tuple[np.ndarray, float | None]]] = {}
    for w in words:
        sy = syllabify(w)
        x = trim_silence(wav[w])
        chunks = split_syllables(x, len(sy))
        wf = f0_est(x)
        est = []
        for c in chunks:
            f = f0_est(c)
            if f and wf:
                while f > wf * 1.41:
                    f /= 2
                while f < wf / 1.41:
                    f *= 2
            est.append(f or wf)
        prepared[w] = list(zip(chunks, est))
    # global fallback f0 per word (median of its chunks)
    cache: dict[tuple, np.ndarray] = {}
    jobs = []
    for p, off in zip(plans, offsets):
        for ln in p["lines"]:
            for w in ln["words"]:
                for nt in w["syl"]:
                    key = (w["text"].lower(), nt["sidx"], nt["midi"], int(round((nt["t1"] - nt["t0"]) * 1000)))
                    jobs.append((key, nt, off))
    uniq = {}
    for key, _, _ in jobs:
        uniq[key] = None

    def proc(key):
        word, sidx, midi, dms = key
        chunks = prepared[word]
        sidx = min(sidx, len(chunks) - 1)
        chunk, f0 = chunks[sidx]
        if len(chunk) < 200:
            return key, np.zeros(int(dms / 1000 * SR))
        if f0 is None:
            known = [f for _, f in chunks if f]
            f0 = float(np.median(known)) if known else 210.0
        ratio = float(np.clip(hz(midi) / f0, 0.55, 2.6))
        target = max(0.12, dms / 1000.0 * 0.93)
        a, b = nucleus_span(chunk) if SPLIT_CV else (0, len(chunk))
        onset, vowel, coda = chunk[:a], chunk[a:b], chunk[b:]
        o_t, c_t = len(onset) / SR, len(coda) / SR
        v_target = max(0.09, target - o_t - c_t)
        v_cur = len(vowel) / SR
        tempo = float(np.clip(v_cur / v_target, 0.28, 3.0))
        y = _pitch_stretch(vowel, ratio, tempo, work)
        for _ in range(2):  # closed-loop pitch correction on the sustained vowel
            fm = f0_est(y, 150, 900) if len(y) > 1200 else None
            if not fm:
                break
            err = hz(midi) / fm
            if 0.97 < err < 1.03 or not (0.6 < err < 1.65):
                break
            ratio = float(np.clip(ratio * err, 0.5, 3.0))
            y = _pitch_stretch(vowel, ratio, tempo, work)
        parts = []
        if len(onset) > 600:
            parts.append(_pitch_stretch(onset, ratio, 1.0, work) if len(onset) > 1500 else onset)
        parts.append(y)
        if len(coda) > 600:
            parts.append(_pitch_stretch(coda, ratio, 1.0, work) if len(coda) > 1500 else coda)
        y = np.concatenate(parts)
        y = y[: int((dms + 80) / 1000.0 * SR)]
        pk = np.abs(y).max() if len(y) else 0
        if pk > 1e-4:
            y = y * min(0.85 / pk, 5.0)
        return key, _fade(y.copy(), 12)

    work.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=max(2, (os.cpu_count() or 2))) as ex:
        for key, y in ex.map(proc, list(uniq.keys())):
            cache[key] = y
    voc = np.zeros(int(total_len * SR) + SR)
    for key, nt, off in jobs:
        _add(voc, off + nt["t0"], cache[key], 1.0)
    stats = {"words": len(words), "syllable_variants": len(uniq), "syllables": len(jobs)}
    return voc, stats


def vocal_fx(voc: np.ndarray, work: Path) -> np.ndarray:
    a, b = work / "voc_in.wav", work / "voc_out.wav"
    write_wav(a, voc)
    _ffmpeg(["-i", str(a), "-af",
             "highpass=f=120,equalizer=f=3000:t=q:w=1.2:g=2.5,acompressor=threshold=-18dB:ratio=3:attack=5:release=80,aecho=0.8:0.7:60|130:0.14|0.07,volume=1.0",
             "-ar", str(SR), "-ac", "1", str(b)])
    out = read_wav(b)
    if len(out) < len(voc):
        out = np.pad(out, (0, len(voc) - len(out)))
    return out[: len(voc)]


def speak(text: str, rate: str = "-4%", voice: str = VOICE) -> np.ndarray:
    x = tts_words([text], rate=rate, voice=voice)[text]
    return trim_silence(x)
