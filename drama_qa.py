#!/usr/bin/env python3
"""QA for drama episodes: Whisper ASR per line (pronunciation), full-mix ASR,
audio levels. Requires faster-whisper (pip). Usage:
  python drama_qa.py lines            # per-line ASR of the TTS output
  python drama_qa.py mix FILE.mp4     # ASR of a rendered file + levels
"""
from __future__ import annotations

import difflib
import re
import subprocess
import sys

import numpy as np

import drama_voice as V


def _model():
    from faster_whisper import WhisperModel
    return WhisperModel("medium", device="cpu", compute_type="float32", cpu_threads=8)  # int8 kernels give empty/garbled output on this box


def _norm_words(s):
    s = s.lower()
    s = re.sub(r"rp\s?([\d.]+)", lambda m: m.group(1).replace(".", "") + " rupiah", s)
    s = re.sub(r"\d+", lambda m: V.terbilang(int(m.group(0))), s)
    s = s.replace("c.o.d", "cod").replace("c-o-d", "cod").replace("c o d", "cod").replace("ce o de", "cod")
    s = re.sub(r"[^a-z\s]", " ", s)
    syn = {"enggak": "nggak", "gak": "nggak", "tidak": "nggak", "ramai": "rame", "lho": "loh", "lo": "loh",
           "sudah": "udah", "saja": "aja", "creator": "kreator", "content": "konten"}
    return [syn.get(w, w) for w in s.split()]


def score(expected, heard):
    a, b = _norm_words(expected), _norm_words(heard)
    return difflib.SequenceMatcher(None, a, b).ratio()


def asr(model, audio16):
    segs, _ = model.transcribe(audio16, language="id", beam_size=5, temperature=0.0, condition_on_previous_text=False)
    return " ".join(s.text.strip() for s in segs)


def to16(x):
    n = int(len(x) * 16000 / V.SR)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def lines_mode():
    import drama_episode1 as EP
    import drama_yt as Y
    m = _model()
    bad = 0
    for sc in EP.EPISODE:
        items = []
        if sc.get("kind") == "end":
            items.append(("narrator", sc["narration"], {}))
        for b in sc.get("beats", []):
            if b[0] == "say":
                items.append((b[1], b[2], b[3]))
        for cid, text, o in items:
            expr = o.get("expr", "normal")
            sm, tts_text = V.line_audio(text, Y.voice_base(cid), expr, o.get("whisper", False), Y.CACHE / "tts2")
            pad = np.zeros(int(1.0 * V.SR), np.float32)
            heard = asr(m, to16(np.concatenate([pad, sm, pad])))
            sc_ = score(text, heard)
            flag = "OK " if sc_ >= 0.8 else "CHK"
            if "COD" in text:
                flag = "OK " if re.search(r"c\W?o\W?d", heard.lower()) else "BAD"
            bad += flag != "OK "
            print(f"{flag} {sc_:.2f} {cid:8s} | {text}\n           tts: {tts_text}\n           asr: {heard}", flush=True)
    print("flagged:", bad)


def mix_mode(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                         stdout=subprocess.PIPE, check=True).stdout
    a = np.frombuffer(raw, np.float32)
    m = _model()
    segs, _ = m.transcribe(a, language="id", beam_size=5, condition_on_previous_text=False)
    for s in segs:
        print(f"{s.start:6.1f}-{s.end:6.1f} {s.text.strip()}")
    st = subprocess.run(["ffmpeg", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"],
                        stderr=subprocess.PIPE, text=True).stderr
    tail = st[st.rfind("Summary:"):]
    print(re.sub(r"\n\s*\n", "\n", tail))


if __name__ == "__main__" and sys.argv[1] in ("lines", "mix"):
    if sys.argv[1] == "lines":
        lines_mode()
    else:
        mix_mode(sys.argv[2])


def jank_mode(path, fps=30):
    """Flag frame-to-frame motion spikes inside shots (snaps/pops)."""
    w, h = 480, 270
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE, check=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)
    d = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))
    cuts = d > 18
    flags = []
    for i in range(len(d)):
        if cuts[i]:
            continue
        lo, hi = max(0, i - 6), min(len(d), i + 7)
        nb = [d[j] for j in range(lo, hi) if j != i and not cuts[j]]
        if not nb:
            continue
        med = float(np.median(nb))
        if d[i] > 2.5 and d[i] > 3.2 * max(med, 0.4):
            flags.append((i + 1, d[i], med))
    print(f"frames={len(fr)} cuts={int(cuts.sum())} spikes={len(flags)}")
    for i, v, m in flags:
        print(f"  t={i / fps:6.2f}s diff={v:5.2f} local_median={m:4.2f}")


if __name__ == "__main__" and sys.argv[1] == "jank":
    jank_mode(sys.argv[2])
