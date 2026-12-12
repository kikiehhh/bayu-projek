#!/usr/bin/env python3
"""Original underscoring loops for Pararel Story and Komplek Diamond (BT-49, t845u).

Everything is generated from oscillators and filtered noise by this script: no samples,
no melodies from existing songs, nothing for YouTube Content ID to match. Deterministic
per (mood, index) seed. Output: drama_assets/music/bgm_<mood>_<nn>.mp3

License: original work of the channel. See LICENSE_bgm_tracks.txt.
"""
from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100
OUT = Path(__file__).resolve().parent / "drama_assets" / "music"
DUR = 28.0

SCALES = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
    "penta": [0, 2, 4, 7, 9],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "mixo": [0, 2, 4, 5, 7, 9, 10],
}

# 5 variants each. Keys are MIDI tonic; each row is a distinct colour.
SPECS = {
    "comedy": [
        dict(bpm=118, scale="major", tonic=60, drums=1.0, bass=0.55, pad=0.18, lead="pluck", colour=0),
        dict(bpm=126, scale="major", tonic=62, drums=0.85, bass=0.5, pad=0.12, lead="whistle", colour=1),
        dict(bpm=110, scale="mixo", tonic=57, drums=0.9, bass=0.6, pad=0.2, lead="pluck", colour=2),
        dict(bpm=132, scale="penta", tonic=64, drums=1.0, bass=0.45, pad=0.1, lead="whistle", colour=3),
        dict(bpm=122, scale="major", tonic=55, drums=0.8, bass=0.55, pad=0.22, lead="organ", colour=4),
    ],
    "tense": [
        dict(bpm=100, scale="phrygian", tonic=50, drums=0.7, bass=0.7, pad=0.35, lead="pulse", colour=0),
        dict(bpm=92, scale="minor", tonic=48, drums=0.55, bass=0.75, pad=0.4, lead="pulse", colour=1),
        dict(bpm=108, scale="phrygian", tonic=52, drums=0.8, bass=0.65, pad=0.3, lead="pluck", colour=2),
        dict(bpm=96, scale="minor", tonic=46, drums=0.45, bass=0.8, pad=0.45, lead="drone", colour=3),
        dict(bpm=114, scale="dorian", tonic=53, drums=0.75, bass=0.6, pad=0.28, lead="pulse", colour=4),
    ],
    "sad": [
        dict(bpm=68, scale="minor", tonic=57, drums=0.0, bass=0.4, pad=0.5, lead="piano", colour=0),
        dict(bpm=72, scale="dorian", tonic=55, drums=0.0, bass=0.35, pad=0.55, lead="piano", colour=1),
        dict(bpm=64, scale="minor", tonic=52, drums=0.0, bass=0.45, pad=0.48, lead="flute", colour=2),
        dict(bpm=76, scale="minor", tonic=60, drums=0.05, bass=0.3, pad=0.5, lead="piano", colour=3),
        dict(bpm=70, scale="dorian", tonic=50, drums=0.0, bass=0.4, pad=0.6, lead="flute", colour=4),
    ],
    "romantic": [
        dict(bpm=78, scale="major", tonic=60, drums=0.08, bass=0.35, pad=0.45, lead="piano", colour=0),
        dict(bpm=84, scale="lydian", tonic=57, drums=0.05, bass=0.3, pad=0.5, lead="flute", colour=1),
        dict(bpm=74, scale="mixo", tonic=55, drums=0.1, bass=0.35, pad=0.42, lead="piano", colour=2),
        dict(bpm=80, scale="major", tonic=62, drums=0.0, bass=0.28, pad=0.55, lead="flute", colour=3),
        dict(bpm=88, scale="lydian", tonic=53, drums=0.12, bass=0.32, pad=0.4, lead="pluck", colour=4),
    ],
    "action": [
        dict(bpm=148, scale="minor", tonic=50, drums=1.15, bass=0.7, pad=0.15, lead="pulse", colour=0),
        dict(bpm=156, scale="phrygian", tonic=52, drums=1.2, bass=0.65, pad=0.12, lead="pulse", colour=1),
        dict(bpm=140, scale="minor", tonic=48, drums=1.05, bass=0.75, pad=0.2, lead="organ", colour=2),
        dict(bpm=160, scale="penta", tonic=55, drums=1.1, bass=0.6, pad=0.1, lead="pluck", colour=3),
        dict(bpm=144, scale="dorian", tonic=53, drums=1.15, bass=0.7, pad=0.18, lead="pulse", colour=4),
    ],
    "chill": [
        dict(bpm=86, scale="dorian", tonic=57, drums=0.25, bass=0.45, pad=0.4, lead="pluck", colour=0),
        dict(bpm=92, scale="mixo", tonic=55, drums=0.3, bass=0.4, pad=0.38, lead="piano", colour=1),
        dict(bpm=80, scale="major", tonic=52, drums=0.2, bass=0.42, pad=0.48, lead="flute", colour=2),
        dict(bpm=96, scale="dorian", tonic=60, drums=0.35, bass=0.4, pad=0.35, lead="pluck", colour=3),
        dict(bpm=88, scale="penta", tonic=57, drums=0.22, bass=0.38, pad=0.42, lead="piano", colour=4),
    ],
    "night": [
        dict(bpm=72, scale="minor", tonic=50, drums=0.1, bass=0.5, pad=0.55, lead="bell", colour=0),
        dict(bpm=66, scale="dorian", tonic=48, drums=0.05, bass=0.45, pad=0.6, lead="flute", colour=1),
        dict(bpm=76, scale="phrygian", tonic=52, drums=0.15, bass=0.5, pad=0.5, lead="bell", colour=2),
        dict(bpm=70, scale="minor", tonic=55, drums=0.08, bass=0.42, pad=0.58, lead="drone", colour=3),
        dict(bpm=80, scale="dorian", tonic=46, drums=0.12, bass=0.48, pad=0.52, lead="bell", colour=4),
    ],
    "fishing": [
        dict(bpm=78, scale="penta", tonic=62, drums=0.05, bass=0.3, pad=0.35, lead="kalimba", colour=0, water=1),
        dict(bpm=84, scale="lydian", tonic=57, drums=0.0, bass=0.28, pad=0.4, lead="flute", colour=1, water=1),
        dict(bpm=72, scale="penta", tonic=60, drums=0.08, bass=0.32, pad=0.38, lead="kalimba", colour=2, water=1),
        dict(bpm=88, scale="mixo", tonic=55, drums=0.1, bass=0.3, pad=0.32, lead="pluck", colour=3, water=1),
        dict(bpm=76, scale="major", tonic=64, drums=0.0, bass=0.25, pad=0.42, lead="flute", colour=4, water=1),
    ],
    "mystery": [
        dict(bpm=64, scale="dorian", tonic=53, drums=0.12, bass=0.55, pad=0.5, lead="bell", colour=0),
        dict(bpm=70, scale="phrygian", tonic=50, drums=0.08, bass=0.5, pad=0.55, lead="drone", colour=1),
        dict(bpm=60, scale="minor", tonic=48, drums=0.05, bass=0.58, pad=0.52, lead="bell", colour=2),
        dict(bpm=74, scale="dorian", tonic=55, drums=0.15, bass=0.45, pad=0.48, lead="flute", colour=3),
        dict(bpm=68, scale="phrygian", tonic=52, drums=0.1, bass=0.52, pad=0.5, lead="bell", colour=4),
    ],
    "daydream": [
        dict(bpm=66, scale="lydian", tonic=60, drums=0.0, bass=0.28, pad=0.62, lead="flute", colour=0),
        dict(bpm=72, scale="major", tonic=57, drums=0.0, bass=0.25, pad=0.65, lead="bell", colour=1),
        dict(bpm=62, scale="lydian", tonic=55, drums=0.0, bass=0.3, pad=0.6, lead="piano", colour=2),
        dict(bpm=70, scale="penta", tonic=62, drums=0.04, bass=0.22, pad=0.58, lead="flute", colour=3),
        dict(bpm=76, scale="lydian", tonic=53, drums=0.0, bass=0.26, pad=0.64, lead="bell", colour=4),
    ],
    "suzuki": [
        dict(bpm=158, scale="minor", tonic=57, drums=1.1, bass=0.72, pad=0.06, lead="pluck", colour=3),
        dict(bpm=164, scale="penta", tonic=62, drums=1.1, bass=0.66, pad=0.09, lead="kalimba", colour=0),
    ],
    "pentatonic": [
        dict(bpm=116, scale="penta", tonic=62, drums=0.36, bass=0.29, pad=0.18, lead="pluck", colour=2),
        dict(bpm=106, scale="penta", tonic=67, drums=0.24, bass=0.24, pad=0.25, lead="flute", colour=1),
    ],
}


def t_(d):
    return np.arange(int(SR * d), dtype=np.float64) / SR


def hz(midi):
    return 440.0 * 2 ** ((np.asarray(midi, float) - 69) / 12)


def osc(freq, d, kind="sine"):
    n = int(SR * d)
    f = np.broadcast_to(np.asarray(freq, float), (n,))
    ph = 2 * np.pi * np.cumsum(f) / SR
    if kind == "saw":
        return 2 * ((ph / (2 * np.pi)) % 1) - 1
    if kind == "square":
        return np.sign(np.sin(ph))
    if kind == "tri":
        return 2 * np.abs(2 * ((ph / (2 * np.pi)) % 1) - 1) - 1
    if kind == "pulse":
        return np.sign(np.sin(ph) + 0.4)
    return np.sin(ph)


def lp(x, fc):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / (1 + (f / max(fc, 20)) ** 4), n=len(x))


def env(n, a=0.01, dcy=0.4):
    tt = np.arange(n) / SR
    return np.minimum(1.0, tt / max(a, 1e-4)) * np.exp(-tt / max(dcy, 1e-4))


def fade(x, tin=0.04, tout=0.12):
    n = len(x)
    a = min(int(tin * SR), n // 4)
    b = min(int(tout * SR), n // 3)
    if a:
        x[:a] *= np.linspace(0, 1, a)
    if b:
        x[-b:] *= np.linspace(1, 0, b)
    return x


def put(buf, x, t0, g=1.0):
    s = int(t0 * SR)
    if s >= len(buf) or s < 0:
        return
    n = min(len(x), len(buf) - s)
    buf[s:s + n] += g * x[:n]


def add_at(base, extra, g=1.0):
    n = min(len(base), len(extra))
    base[:n] += g * extra[:n]
    return base


def tone(midi, d, kind="sine", a=0.01, dcy=None):
    dcy = d * 0.85 if dcy is None else dcy
    y = osc(hz(midi), d, kind)
    return fade(y * env(len(y), a, dcy))


def chord(midis, d, kind="sine", a=0.04, dcy=None):
    acc = np.zeros(int(SR * d))
    for i, m in enumerate(midis):
        acc += tone(m, d, kind, a, dcy if dcy is not None else d * 0.9) * (0.7 if i else 1.0)
    return acc / max(1, len(midis) ** 0.5)


def noise(d, fc=8000):
    y = np.random.default_rng(0).standard_normal(int(SR * d))
    return lp(y, fc)


# ---------- drums (very light, original patterns, no breakbeats)
def kick(d=0.32):
    tt = t_(d)
    return fade(np.sin(2 * np.pi * (90 * np.exp(-tt * 18) + 40) * tt) * np.exp(-tt * 7), 0.002, 0.05)


def hat(d=0.12):
    rng = np.random.default_rng(3)
    y = lp(rng.standard_normal(int(SR * d)), 10000)
    y = y - lp(y, 4000)
    return fade(y * np.exp(-t_(d) * 28), 0.001, 0.02)


def snare(d=0.22):
    rng = np.random.default_rng(7)
    y = lp(rng.standard_normal(int(SR * d)), 6000) * np.exp(-t_(d) * 14)
    y += 0.3 * np.sin(2 * np.pi * 180 * t_(d)) * np.exp(-t_(d) * 20)
    return fade(y, 0.001, 0.04)


def tick(d=0.08):
    y = lp(np.random.default_rng(9).standard_normal(int(SR * d)), 2000)
    return fade(y * np.exp(-t_(d) * 40), 0.001, 0.02)


def degree(scale, tonic, deg, octv=0):
    sc = SCALES[scale]
    o, i = divmod(int(deg), len(sc))
    return tonic + sc[i] + 12 * (o + octv)


def progression(colour, bars):
    """A 4-chord loop, varied by colour, as scale degrees."""
    loops = [
        [0, 4, 5, 3],
        [0, 3, 4, 0],
        [0, 5, 3, 4],
        [4, 3, 0, 4],
        [0, 2, 4, 5],
    ]
    seq = loops[colour % 5]
    return [seq[i % 4] for i in range(bars)]


def render(mood, idx, dur=DUR):
    sp = SPECS[mood][idx]
    rng = np.random.default_rng(1000 + 50 * list(SPECS).index(mood) + idx)
    bpm = sp["bpm"]
    beat = 60.0 / bpm
    bar = 4 * beat
    nbar = int(np.ceil(dur / bar))
    buf = np.zeros(int(SR * (nbar * bar + 0.2)))
    sc, ton = sp["scale"], sp["tonic"]
    prog = progression(sp["colour"], nbar)

    # pad / atmosphere
    for i, deg in enumerate(prog):
        root = degree(sc, ton, deg, -1)
        notes = [root, degree(sc, ton, deg + 2, -1), degree(sc, ton, deg + 4, 0)]
        kind = "sine" if sp["lead"] in ("piano", "flute", "bell", "kalimba") else "saw"
        c = lp(chord(notes, bar * 1.05, kind, a=0.08, dcy=bar * 0.9), 1800 if kind == "saw" else 2400)
        put(buf, c, i * bar, sp["pad"] * 0.9)

    # bass
    for i, deg in enumerate(prog):
        root = degree(sc, ton, deg, -2)
        if sp["drums"] > 0.6:
            for k in range(4):
                put(buf, tone(root if k % 2 == 0 else root + 7, beat * 0.7, "square", 0.005, 0.25),
                    i * bar + k * beat, sp["bass"] * (0.7 if k else 1.0))
        else:
            put(buf, lp(tone(root, bar * 0.95, "sine", 0.02, bar * 0.8), 400), i * bar, sp["bass"])

    # drums
    if sp["drums"] > 0.02:
        g = sp["drums"]
        for i in range(nbar):
            s0 = i * bar
            for k in range(4):
                put(buf, kick(), s0 + k * beat, 0.7 * g)
                put(buf, hat(), s0 + k * beat + beat * 0.5, 0.35 * g)
            if g > 0.4:
                put(buf, snare(), s0 + 2 * beat, 0.4 * g)
            if g > 0.9 and i % 2 == 1:
                put(buf, hat(), s0 + 1.5 * beat, 0.25 * g)
                put(buf, tick(), s0 + 3.5 * beat, 0.3 * g)

    # lead motif (original, seeded)
    lead = sp["lead"]
    motif = [int(rng.integers(0, 6)) for _ in range(6)]
    motif[0] = 0
    for i, deg in enumerate(prog):
        s0 = i * bar
        for q, md in enumerate(motif):
            # skip some notes so it isn't a scale run
            if (q + i + idx) % 5 == 4:
                continue
            on = s0 + q * beat * (2 / 3 if lead in ("pluck", "kalimba", "whistle") else 0.75)
            m = degree(sc, ton, deg + md, 1 if lead in ("whistle", "flute", "bell") else 0)
            dlt = beat * (0.35 if lead in ("pluck", "kalimba") else 0.55)
            if lead == "piano":
                y = lp(tone(m, dlt, "sine", 0.005, 0.6) + 0.35 * tone(m + 12, dlt, "sine", 0.005, 0.3), 2500)
                put(buf, y, on, 0.45)
            elif lead == "flute":
                vib = 1 + 0.006 * np.sin(2 * np.pi * 5.0 * t_(dlt * 1.2))
                y = osc(hz(m) * vib, dlt * 1.2, "sine") * env(int(SR * dlt * 1.2), 0.04, dlt)
                put(buf, fade(lp(y, 3000)), on, 0.4)
            elif lead == "whistle":
                y = osc(hz(m + 12), dlt, "sine") * env(int(SR * dlt), 0.02, 0.25)
                put(buf, fade(lp(y, 4000)), on, 0.35)
            elif lead == "bell":
                y = tone(m, dlt * 1.6, "sine", 0.002, 0.5)
                o1 = 0.4 * tone(m + 12, dlt * 1.2, "sine", 0.002, 0.3)
                o2 = 0.15 * tone(m + 19, dlt, "sine", 0.002, 0.2)
                y[:len(o1)] += o1
                y[:len(o2)] += o2
                put(buf, lp(y, 3500), on, 0.38)
            elif lead == "kalimba":
                y = tone(m, dlt, "sine", 0.002, 0.35)
                add_at(y, tone(m + 12, dlt * 0.6, "sine", 0.002, 0.15), 0.2)
                put(buf, y, on, 0.48)
            elif lead == "organ":
                y = lp(tone(m, beat * 1.6, "square", 0.02, beat) + 0.4 * tone(m + 7, beat * 1.6, "square", 0.02, beat), 1600)
                put(buf, y, on, 0.22)
            elif lead == "pulse":
                y = lp(tone(m, dlt, "pulse", 0.005, 0.2), 1400)
                put(buf, y, on, 0.28)
            elif lead == "drone":
                if q == 0:
                    y = lp(tone(degree(sc, ton, deg, 0), bar, "sine", 0.1, bar), 800)
                    put(buf, y, s0, 0.35)
            else:  # pluck
                y = tone(m, dlt, "tri", 0.003, 0.22)
                put(buf, lp(y, 2800), on, 0.42)

    # water bed for fishing
    if sp.get("water"):
        rngw = np.random.default_rng(20 + idx)
        w = lp(rngw.standard_normal(len(buf)), 600) * 0.08
        # slow lapping
        w *= 0.6 + 0.4 * np.sin(2 * np.pi * np.arange(len(buf)) / SR * 0.35)
        buf += w

    # soft night air
    if mood in ("night", "mystery", "daydream"):
        rngn = np.random.default_rng(40 + idx)
        buf += lp(rngn.standard_normal(len(buf)), 400) * 0.04

    # trim to dur, fade ends so it loops under a scene
    n = int(SR * dur)
    x = buf[:n].copy()
    fade(x, 0.08, 0.25)
    peak = np.max(np.abs(x)) + 1e-9
    x = x / peak * 0.85
    return x.astype(np.float32)


def save(name, x):
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / f"{name}.wav"
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    mp3 = OUT / f"{name}.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-ac", "2", "-b:a", "128k", str(mp3)],
        check=True,
    )
    tmp.unlink()
    return mp3


def main():
    written = []
    for mood, rows in SPECS.items():
        for i in range(len(rows)):
            name = f"bgm_{mood}_{i + 1:02d}"
            print("render", name, flush=True)
            save(name, render(mood, i))
            written.append(name)
    lic = OUT / "LICENSE_bgm_tracks.txt"
    lic.write_text(
        "bgm_*.mp3: original underscoring loops synthesized by drama_bgm_synth.py "
        "(oscillators + filtered noise, no samples, no existing melodies). "
        "Owned by the channel; no third-party license, safe for YouTube (no Content ID).\n"
        "Also in this folder, used as underscore: busybody, silly-boy, managing-mischief, "
        "happy-whistling-ukulele, fright-night-twist, monsters-in-hotel are CC0 FreePD tracks "
        "already shipped with the series; chase_ngeri.mp3 is original (see LICENSE_dj_tracks.txt).\n"
        "dj_*.mp3 are on-screen gag cues, not part of the underscore rotation.\n"
    )
    print("wrote", len(written), "tracks")


if __name__ == "__main__":
    main()
