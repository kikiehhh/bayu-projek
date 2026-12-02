#!/usr/bin/env python3
"""Original synthesized 'DJ remix' loops for the Suzuki angkot gags (BT-40).

Everything here is generated from oscillators and noise by this script: no samples, no melodies
from existing songs, so there is nothing for YouTube Content ID to match. Output:
drama_assets/music/<name>.mp3 (re-run any time: deterministic). License: original work of the channel."""
from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100
OUT = Path(__file__).resolve().parent / "drama_assets" / "music"
rng = np.random.default_rng(40)

# on-screen 'now playing' labels (funny, original names)
TRACKS = {
    "dj_kendang_kesandung": "DJ KENDANG KESANDUNG (Suzuki Remix)",
    "dj_nanana_ngaco": "NA NA NA NGACO (House Angkot Mix)",
    "dj_drop_dulu": "DROP DULU BARU MIKIR (EDM Ugal-Ugalan)",
    "dj_terompet_goyang": "DJ TEROMPET GOYANG OM (Full Bass 2 Salon)",
    "dj_angkot_malam": "DJ ANGKOT GOYANG MALAM (Koplo Lewat)",
    "chase_ngeri": "",   # scary chase score (no label)
    "dj_funkot_ugal": "DJ FUNKOT UGAL-UGALAN (180 BPM Angkot Mix)",
    "dj_kazoo_kocak": "KAZOO KOCAK (Koplo Oleng Mix)",
    "dj_cicit_bebek": "DJ CICIT BEBEK KARET (Squeak Remix)",
    "dj_koplo_mabuk": "KOPLO MABUK DARAT (Wobble Version)",
}


def t_(d):
    return np.arange(int(SR * d)) / SR


def note(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def osc(f, d, kind="sine"):
    ph = 2 * np.pi * np.cumsum(np.broadcast_to(np.asarray(f, float), (int(SR * d),))) / SR
    if kind == "saw":
        return 2 * ((ph / (2 * np.pi)) % 1) - 1
    if kind == "square":
        return np.sign(np.sin(ph))
    if kind == "tri":
        return 2 * np.abs(2 * ((ph / (2 * np.pi)) % 1) - 1) - 1
    return np.sin(ph)


def lp(x, fc):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / (1 + (f / fc) ** 4), len(x))


def hp(x, fc):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X * (1 - 1 / (1 + (f / fc) ** 4)), len(x))


def env(n, a=0.005, dcy=0.2):
    tt = np.arange(n) / SR
    return np.minimum(1, tt / max(a, 1e-4)) * np.exp(-tt / dcy)


def put(buf, x, t0, g=1.0):
    s = int(t0 * SR)
    if s >= len(buf):
        return
    n = min(len(x), len(buf) - s)
    buf[s:s + n] += g * x[:n]


# ------------------------------------------------------------------ drums
def kick(d=0.35):
    tt = t_(d)
    return osc(50 + 110 * np.exp(-tt * 28), d) * np.exp(-tt / 0.12)


def snare(d=0.2):
    tt = t_(d)
    return 0.6 * hp(rng.standard_normal(len(tt)), 1500) * np.exp(-tt / 0.05) + 0.4 * osc(190, d) * np.exp(-tt / 0.04)


def hat(d=0.06, open_=False):
    tt = t_(d if not open_ else 0.22)
    return 0.35 * hp(rng.standard_normal(len(tt)), 7000) * np.exp(-tt / (0.015 if not open_ else 0.08))


def kendang_dut(d=0.32):        # low 'dut' with pitch bend up (koplo)
    tt = t_(d)
    return osc(95 + 70 * (1 - np.exp(-tt * 14)), d) * np.exp(-tt / 0.13)


def kendang_tak(d=0.12):        # slap 'tak'
    tt = t_(d)
    return 0.5 * osc(420, d) * np.exp(-tt / 0.03) + 0.5 * hp(rng.standard_normal(len(tt)), 2500) * np.exp(-tt / 0.02)


def clap():
    out = np.zeros(int(SR * 0.25))
    for k in range(3):
        put(out, hp(rng.standard_normal(int(SR * 0.12)), 1200) * env(int(SR * 0.12), 0.001, 0.03), k * 0.012)
    return 0.6 * out


# ------------------------------------------------------------------ voices / leads
def suling(m, d, vib=6.0):       # bamboo-flute-like lead: sine + breath noise + vibrato
    tt = t_(d)
    f = note(m) * (1 + 0.012 * np.sin(2 * np.pi * vib * tt) * np.minimum(1, tt / 0.15))
    x = osc(f, d) + 0.25 * osc(2 * f, d) + 0.08 * hp(rng.standard_normal(len(tt)), 3000)
    return x * np.minimum(1, tt / 0.03) * np.minimum(1, (d - tt) / 0.05)


def brass(m, d, bend=0.0):        # silly horn: detuned saws, filter swell, optional pitch slide
    tt = t_(d)
    f = note(m) * (1 + bend * tt / d)
    x = osc(f, d, "saw") + osc(f * 1.006, d, "saw") + 0.5 * osc(f * 0.5, d, "square")
    x = lp(x, 1800)
    return 0.5 * x * np.minimum(1, tt / 0.02) * np.minimum(1, (d - tt) / 0.04)


def organ(m, d):
    tt = t_(d)
    f = note(m)
    x = sum(osc(f * h, d) / h for h in (1, 2, 3, 4)) * (1 + 0.2 * np.sin(2 * np.pi * 6.5 * tt))
    return 0.35 * x * np.minimum(1, tt / 0.01) * np.minimum(1, (d - tt) / 0.03)


def vowel_na(m, d):                # synthetic 'naa' vocal chop: pulse train through 'a' formants
    tt = t_(d)
    f0 = note(m)
    src = osc(f0, d, "saw")
    x = np.zeros_like(src)
    for fc, g in ((800, 1.0), (1150, 0.6), (2900, 0.25)):
        X = np.fft.rfft(src)
        fr = np.fft.rfftfreq(len(src), 1 / SR)
        x += g * np.fft.irfft(X / (1 + ((fr - fc) / 90.0) ** 2), len(src))
    nasal = np.minimum(1, tt / 0.06)           # 'n' onset: muffled first 60 ms
    x = lp(x, 900) * (1 - nasal) + x * nasal
    return 0.9 * x / (np.max(np.abs(x)) + 1e-9) * np.minimum(1, tt / 0.01) * np.minimum(1, (d - tt) / 0.05)


def bass(m, d, kind="square"):
    tt = t_(d)
    return 0.5 * lp(osc(note(m), d, kind), 500) * np.minimum(1, tt / 0.005) * np.exp(-tt / (d * 1.5))


def air_horn(d=0.9):
    tt = t_(d)
    x = sum(osc(f, d, "saw") for f in (466, 470, 587, 590))
    return 0.45 * lp(x, 3000) * np.minimum(1, tt / 0.01) * np.minimum(1, (d - tt) / 0.05)


def slide_whistle(d=0.7, up=True):
    tt = t_(d)
    f = (700 + 1400 * tt / d) if up else (2100 - 1400 * tt / d)
    return 0.4 * osc(f, d) * np.minimum(1, tt / 0.02) * np.minimum(1, (d - tt) / 0.05)


# ------------------------------------------------------------------ tracks
def koplo_groove(buf, bpm, bars, t0=0.0, g=1.0):
    b = 60 / bpm
    for bar in range(bars):
        s = t0 + bar * 4 * b
        for k in range(4):
            put(buf, kendang_dut(), s + k * b, 0.8 * g)
            put(buf, kendang_tak(), s + k * b + b * 0.5, 0.55 * g)
            put(buf, kendang_tak(), s + k * b + b * 0.75, 0.35 * g)
            put(buf, hat(), s + k * b + b * 0.5, 0.5 * g)
        put(buf, kendang_tak(), s + 3.75 * b, 0.5 * g)


def track_kendang(dur=48):
    bpm = 132; b = 60 / bpm
    buf = np.zeros(int(SR * dur))
    bars = int(dur / (4 * b))
    koplo_groove(buf, bpm, bars)
    mel = [72, 74, 76, 74, 72, 69, 67, 69, 72, 72, 74, 72, 69, 67, 64, 67]   # original 2-bar phrase
    rh = [0.5, 0.5, 1, 0.5, 0.5, 0.5, 0.5, 1, 0.5, 0.5, 1, 0.5, 0.5, 0.5, 0.5, 1]
    roots = [45, 45, 43, 41]
    for bar in range(bars):
        s = bar * 4 * b
        for k in range(4):
            put(buf, bass(roots[bar % 4] + (7 if k % 2 else 0), b * 0.9), s + k * b, 0.7)
        if bar % 4 in (0, 1, 2):
            t = s
            for m, r in zip(mel[(bar % 2) * 8:(bar % 2) * 8 + 8], rh[(bar % 2) * 8:(bar % 2) * 8 + 8]):
                put(buf, suling(m, r * b * 0.95), t, 0.35)
                t += r * b
        else:
            put(buf, slide_whistle(0.5, up=True), s + 2 * b, 0.4)
    return buf


def track_nanana(dur=48):
    bpm = 124; b = 60 / bpm
    buf = np.zeros(int(SR * dur))
    bars = int(dur / (4 * b))
    chords = [(57, 60, 64), (53, 57, 60), (55, 59, 62), (52, 55, 59)]
    for bar in range(bars):
        s = bar * 4 * b
        for k in range(4):
            put(buf, kick(), s + k * b, 0.9)
            put(buf, hat(open_=True), s + k * b + b / 2, 0.35)
            if k in (1, 3):
                put(buf, clap(), s + k * b, 0.6)
        ch = chords[bar % 4]
        for k in range(8):           # offbeat stab piano-ish
            if k % 2:
                for m in ch:
                    put(buf, organ(m + 12, b * 0.3), s + k * b / 2, 0.22)
        put(buf, bass(ch[0] - 12, b * 3.5, "saw"), s, 0.5)
        # 'na na na' vocal chop: original rhythm, alternating pitches
        pat = [(0, 64), (0.5, 64), (1.0, 67), (2.0, 64), (2.5, 62), (3.0, 60)] if bar % 2 == 0 else \
              [(0, 60), (0.5, 62), (1.0, 64), (1.5, 64), (2.5, 67), (3.0, 64)]
        for off, m in pat:
            put(buf, vowel_na(m, b * 0.42), s + off * b, 0.5)
    return buf


def track_drop(dur=16):
    buf = np.zeros(int(SR * dur))
    # 4 s noise riser + snare roll, 0.3 s silence, then a 2 s huge drop (wobble bass + horn), repeat tail
    tt = t_(4.0)
    put(buf, hp(rng.standard_normal(len(tt)), 600) * (tt / 4.0) ** 2 * 0.5, 0)
    k = 0.0
    while k < 4.0:
        put(buf, snare(0.1), k, 0.3 + 0.4 * k / 4)
        k += max(0.06, 0.5 * (1 - k / 4.0))
    put(buf, osc(200 + 1200 * (tt / 4) ** 2, 4.0, "saw") * 0.08, 0)
    for rep in range(3):
        s = 4.3 + rep * 3.9
        d = 2.0
        tt2 = t_(d)
        raw = osc(note(33), d, "saw") + osc(note(33) * 1.01, d, "saw")
        lfo = 0.5 + 0.5 * np.sin(2 * np.pi * 4 * tt2)          # 'wub-wub': blend dark and bright filter
        wob = lp(raw, 180) * (1 - lfo) + lp(raw, 1400) * lfo
        put(buf, 0.7 * wob, s)
        for kk in range(4):
            put(buf, kick(), s + kk * 0.5, 1.0)
        put(buf, air_horn(0.5), s, 0.6)
        put(buf, air_horn(0.25), s + 0.75, 0.5)
        put(buf, air_horn(0.25), s + 1.0, 0.5)
        put(buf, slide_whistle(0.6, up=False), s + 2.2, 0.4)
    return buf


def track_terompet(dur=60):
    bpm = 128; b = 60 / bpm
    buf = np.zeros(int(SR * dur))
    bars = int(dur / (4 * b))
    koplo_groove(buf, bpm, bars, g=1.0)
    for bar in range(bars):
        s = bar * 4 * b
        for k in range(4):
            put(buf, kick(), s + k * b, 0.7)
        # silly horn riff: original 'toet-toet-toeeet' with a slide on the last note
        riff = [(0, 70, 0.35, 0), (0.5, 70, 0.35, 0), (1.0, 73, 0.6, 0), (2.0, 75, 0.35, 0), (2.5, 73, 0.35, 0),
                (3.0, 70, 0.9, -0.12)] if bar % 2 == 0 else \
               [(0, 66, 0.35, 0), (0.5, 68, 0.35, 0), (1.0, 70, 0.6, 0), (2.0, 73, 0.45, 0), (3.0, 63, 0.9, 0.18)]
        for off, m, d, bend in riff:
            put(buf, brass(m, d * b * 1.6, bend), s + off * b, 0.45)
        put(buf, bass(42 + (bar % 2) * 2, b * 3.5), s, 0.6)
        if bar % 4 == 3:
            put(buf, slide_whistle(0.45, up=True), s + 3.4 * b, 0.4)
    return buf


def track_angkot_malam(dur=40):
    bpm = 118; b = 60 / bpm
    buf = np.zeros(int(SR * dur))
    bars = int(dur / (4 * b))
    koplo_groove(buf, bpm, bars, g=0.9)
    mel = [(0, 76, 1), (1, 77, 0.5), (1.5, 76, 0.5), (2, 74, 1), (3, 72, 1)]
    mel2 = [(0, 72, 0.5), (0.5, 74, 0.5), (1, 76, 1), (2, 79, 1.5), (3.5, 77, 0.5)]
    for bar in range(bars):
        s = bar * 4 * b
        for off, m, d in (mel if bar % 2 == 0 else mel2):
            put(buf, organ(m, d * b * 0.95), s + off * b, 0.6)
        put(buf, bass(40 + (bar % 4 == 2) * 5, b * 3.5), s, 0.6)
    return buf


def track_chase(dur=40):
    """Scary chase: low drone, fast heartbeat-like pulse, dissonant high string stabs, metallic scrapes."""
    buf = np.zeros(int(SR * dur))
    tt = t_(dur)
    drone = osc(note(31), dur, "saw") + osc(note(31) * 1.013, dur, "saw") + 0.6 * osc(note(37) * 1.0, dur, "saw")
    put(buf, 0.35 * lp(drone, 260) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.25 * tt)), 0)
    b = 60 / 150
    k = 0.0
    while k < dur - 0.4:
        put(buf, kick(0.25), k, 0.8)
        put(buf, kick(0.2), k + b * 0.33, 0.5)
        k += b * 2
    for i, s0 in enumerate(np.arange(1.0, dur - 1, 2.4)):
        d = 0.5
        tt2 = t_(d)
        stab = sum(osc(note(m), d, "saw") for m in (80, 81, 87)) * np.exp(-tt2 / 0.2)
        put(buf, 0.25 * hp(lp(stab, 6000), 800), s0)
        if i % 3 == 2:
            sc = hp(rng.standard_normal(int(SR * 0.8)), 2500) * osc(900 + 300 * np.sin(2 * np.pi * 3 * t_(0.8)), 0.8)
            put(buf, 0.15 * sc * env(len(sc), 0.05, 0.4), s0 + 1.0)
    return buf


# ------------------------------------------------------------------ BT-40 v2: funkot + silly cues (all original)
VOWELS = {"a": ((800, 1.0), (1150, 0.6), (2900, 0.25)), "e": ((500, 1.0), (1800, 0.7), (2600, 0.3)),
          "o": ((500, 1.0), (850, 0.7), (2500, 0.15)), "i": ((300, 1.0), (2300, 0.8), (3000, 0.4))}


def vox(m, d, v="a", growl=0.0):
    """Chopped vocal-like stab: saw pulse through vowel formants (no recorded voice)."""
    tt = t_(d)
    f0 = note(m) * (1 + growl * np.sin(2 * np.pi * 30 * tt))
    src = osc(f0, d, "saw")
    X = np.fft.rfft(src)
    fr = np.fft.rfftfreq(len(src), 1 / SR)
    x = sum(g * np.fft.irfft(X / (1 + ((fr - fc) / 100.0) ** 2), len(src)) for fc, g in VOWELS[v])
    return 0.9 * x / (np.max(np.abs(x)) + 1e-9) * np.minimum(1, tt / 0.004) * np.minimum(1, (d - tt) / 0.02)


def hard_kick(d=0.26):
    tt = t_(d)
    x = osc(48 + 160 * np.exp(-tt * 40), d) * np.exp(-tt / 0.09)
    x = np.tanh(3.2 * x)                                     # distorted, punchy
    click = hp(rng.standard_normal(len(tt)), 3000) * np.exp(-tt / 0.004)
    return 0.9 * x + 0.3 * click


def stab(m, d, kind="square"):
    tt = t_(d)
    x = osc(note(m), d, kind) + 0.7 * osc(note(m) * 1.01, d, "saw") + 0.4 * osc(note(m + 12), d, kind)
    return 0.4 * lp(x, 4200) * np.exp(-tt / (d * 0.6)) * np.minimum(1, tt / 0.002)


def cowbell(d=0.18):
    tt = t_(d)
    return 0.3 * hp(osc(540, d, "square") + osc(800, d, "square"), 400) * np.exp(-tt / 0.05)


def track_funkot(dur=48):
    """Original funkot-style track: ~180 BPM, hard 4/4 kick, rolling offbeat bass, rapid 'tetere-tetet'
    synth stabs, chopped vowel stabs, snare rolls. Melody/rhythm written here, not taken from any song."""
    bpm = 180; b = 60 / bpm
    buf = np.zeros(int(SR * dur))
    bars = int(dur / (4 * b))
    roots = [41, 41, 44, 39, 41, 41, 46, 44]               # F, F, Ab, Eb ... (original progression)
    tet = [1, 1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 0, 1, 1, 1]   # 'te-te-re-te-tet' 16th pattern
    tmel = [65, 65, 0, 68, 65, 0, 70, 0, 72, 70, 0, 68, 0, 65, 68, 70]
    for bar in range(bars):
        s = bar * 4 * b
        r = roots[bar % 8]
        fill = bar % 8 == 7
        for k in range(4):
            put(buf, hard_kick(), s + k * b, 1.0)
            put(buf, hat(open_=True), s + k * b + b / 2, 0.45)           # offbeat 'tsss'
            put(buf, hat(), s + k * b + b * 0.25, 0.25)
            put(buf, hat(), s + k * b + b * 0.75, 0.25)
            put(buf, bass(r + 12, b * 0.45, "saw"), s + k * b + b / 2, 0.75)   # funkot offbeat bass
            put(buf, bass(r, b * 0.2, "square"), s + k * b + b * 0.75, 0.4)
            if k in (1, 3):
                put(buf, clap(), s + k * b, 0.5)
        if bar % 2 == 1:
            put(buf, cowbell(), s + 3.5 * b, 0.6)
        if bar >= 2 and not fill:                                         # the stabs come in after 2 bars
            for i, on in enumerate(tet):
                m = tmel[i] + (r - 41)
                if on and m > 0:
                    put(buf, stab(m, b * 0.22), s + i * b / 4, 0.45)
        if bar % 4 in (1, 3):                                             # chopped vowel stabs 'hey' / 'oi'
            for off, m, v in ((0.0, 72, "e"), (0.5, 72, "e"), (1.5, 75, "o"), (2.5, 70, "a"), (3.0, 77, "i")):
                put(buf, vox(m + (r - 41), b * 0.3, v), s + off * b, 0.35)
        if fill:                                                         # snare roll into the next phrase
            for i in range(16):
                put(buf, snare(0.08), s + i * b / 4, 0.25 + 0.5 * i / 16)
            put(buf, slide_whistle(0.4, up=True), s + 3 * b, 0.35)
    return buf


def kazoo(m, d, vib=5.5):
    """Buzzy kazoo: saw + square through a nasal formant, wobbly vibrato and a little 'bwap' at the start."""
    tt = t_(d)
    f = note(m) * (1 + 0.025 * np.sin(2 * np.pi * vib * tt)) * (1 - 0.04 * np.exp(-tt * 25))
    x = osc(f, d, "saw") + 0.5 * osc(f, d, "square")
    X = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1 / SR)
    x = np.fft.irfft(X * (1 / (1 + ((fr - 1400) / 500) ** 2) + 0.3 / (1 + ((fr - 600) / 200) ** 2)), len(x))
    x = np.tanh(2.5 * x / (np.max(np.abs(x)) + 1e-9))
    return 0.5 * x * np.minimum(1, tt / 0.01) * np.minimum(1, (d - tt) / 0.03)


def squeak(m, d, up=True):
    """Rubber-duck squeak: high sine with a fast pitch bend and a nasal partial."""
    tt = t_(d)
    f = note(m) * (1 + (0.35 if up else -0.25) * np.sin(np.pi * tt / d))
    x = osc(f, d) + 0.35 * osc(f * 2.01, d, "tri")
    return 0.45 * x * np.minimum(1, tt / 0.005) * np.minimum(1, (d - tt) / 0.02)


def wobble(x, depth=0.012, rate=0.7):
    """'Drunk' tape wobble: resample the whole buffer with a slow pitch LFO."""
    n = len(x)
    tt = np.arange(n) / SR
    pos = (tt + depth * np.sin(2 * np.pi * rate * tt) / (2 * np.pi * rate)) * SR
    return np.interp(np.clip(pos, 0, n - 1), np.arange(n), x)


def track_kazoo(dur=40):
    bpm = 126; b = 60 / bpm
    buf = np.zeros(int(SR * dur))
    bars = int(dur / (4 * b))
    koplo_groove(buf, bpm, bars, g=0.9)
    mel = [(0, 67, 0.5), (0.5, 67, 0.5), (1, 72, 0.75), (2, 71, 0.5), (2.5, 69, 0.5), (3, 67, 1)]
    mel2 = [(0, 64, 0.5), (0.5, 65, 0.5), (1, 67, 0.5), (1.5, 69, 0.5), (2, 72, 0.5), (2.5, 74, 0.25),
            (2.75, 72, 0.25), (3, 60, 1)]
    for bar in range(bars):
        s = bar * 4 * b
        for off, m, d in (mel if bar % 2 == 0 else mel2):
            put(buf, kazoo(m, d * b * 0.95), s + off * b, 0.5)
        put(buf, bass(43 + (bar % 2) * -2, b * 3.5, "tri"), s, 0.55)
        if bar % 4 == 3:
            put(buf, squeak(84, 0.18), s + 3.5 * b, 0.4)
    return wobble(buf, 0.01, 0.5)


def track_cicit(dur=40):
    bpm = 132; b = 60 / bpm
    buf = np.zeros(int(SR * dur))
    bars = int(dur / (4 * b))
    for bar in range(bars):
        s = bar * 4 * b
        for k in range(4):
            put(buf, kick(), s + k * b, 0.8)
            put(buf, hat(), s + k * b + b / 2, 0.4)
            if k in (1, 3):
                put(buf, kendang_tak(), s + k * b, 0.5)
        pat = [(0, 84, 1), (0.5, 86, 1), (1, 88, 0), (2, 84, 1), (2.25, 84, 1), (2.5, 91, 0), (3.5, 79, 0)]
        if bar % 2:
            pat = [(0, 88, 0), (0.75, 86, 1), (1.5, 84, 1), (2, 81, 0), (3, 84, 1), (3.25, 88, 1), (3.5, 91, 1)]
        for off, m, up in pat:
            put(buf, squeak(m, b * 0.4, bool(up)), s + off * b, 0.5)
        put(buf, bass(36 + (bar % 4) * 2, b * 1.8, "square"), s, 0.5)
        put(buf, bass(43, b * 1.8, "square"), s + 2 * b, 0.45)
        if bar % 4 == 3:
            put(buf, slide_whistle(0.5, up=False), s + 3 * b, 0.4)
    return buf


def track_koplo_mabuk(dur=40):
    bpm = 120; b = 60 / bpm
    buf = np.zeros(int(SR * dur))
    bars = int(dur / (4 * b))
    koplo_groove(buf, bpm, bars, g=1.0)
    for bar in range(bars):
        s = bar * 4 * b
        for off, m, d in ((0, 69, 1), (1, 72, 0.5), (1.5, 71, 0.5), (2, 69, 0.5), (2.5, 67, 0.5), (3, 64, 1)):
            put(buf, organ(m + (bar % 4 == 3) * 2, d * b * 0.9), s + off * b, 0.55)
        put(buf, bass(45 - (bar % 2) * 5, b * 3.5), s, 0.6)
        if bar % 2 == 1:
            put(buf, kazoo(76, b * 0.5), s + 3.5 * b, 0.3)
    return wobble(buf, 0.03, 0.35)        # very seasick wobble


def save(name, x):
    OUT.mkdir(parents=True, exist_ok=True)
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.89
    tmp = OUT / f"{name}.wav"
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-ac", "2", "-b:a", "160k", str(OUT / f"{name}.mp3")], check=True)
    tmp.unlink()


def main():
    save("dj_kendang_kesandung", track_kendang())
    save("dj_nanana_ngaco", track_nanana())
    save("dj_drop_dulu", track_drop())
    save("dj_terompet_goyang", track_terompet())
    save("dj_angkot_malam", track_angkot_malam())
    save("chase_ngeri", track_chase())
    save("dj_funkot_ugal", track_funkot())
    save("dj_kazoo_kocak", track_kazoo())
    save("dj_cicit_bebek", track_cicit())
    save("dj_koplo_mabuk", track_koplo_mabuk())
    lic = OUT / "LICENSE_dj_tracks.txt"
    lic.write_text("dj_*.mp3, chase_ngeri.mp3: original tracks synthesized by drama_music_synth.py (oscillators + noise, no samples, "
                   "no existing melodies). Owned by the channel; no third-party license, safe for YouTube (no Content ID).\n")


if __name__ == "__main__":
    main()
