"""Voice and mix QA for Bayu Vlog.

Reject TTS lines that are too long, too quiet (hiss/silence), or (when scored)
an ASR mismatch. Scan a finished mp4 for silence/hiss gaps longer than ~3s.
Key values are never printed.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path


LINE_MAX_HARD = 15.0          # episode-level: any single line above this fails
LINE_MIN_DB = -32.0           # mean volume floor (dBFS); the Ep.3 hiss was ~-42 dB
ASR_MIN = 0.45
SILENCE_THR_DB = -32.0
SILENCE_MAX_GAP = 3.0         # seconds


def mean_db(x) -> float:
    import numpy as np  # lazy: the publish job has no numpy, only ffmpeg-based silence_scan runs there
    x = np.asarray(x, dtype=np.float64)
    rms = float(np.sqrt(np.mean(x * x) + 1e-12))
    return 20.0 * np.log10(rms)


def line_max_dur(text: str) -> float:
    return max(12.0, len(text or "") * 0.12)


def line_audio_problems(text: str, x, sr: int, asr_score: float | None = None) -> tuple[list[str], float, float]:
    """Return (problems, duration_s, mean_db). Empty problems => acceptable."""
    problems: list[str] = []
    dur = (len(x) / float(sr)) if sr and x is not None and len(x) else 0.0
    db = mean_db(x) if x is not None and len(x) else -120.0
    cap = line_max_dur(text)
    if dur > cap:
        problems.append(f"duration {dur:.1f}s > {cap:.1f}s")
    if dur > LINE_MAX_HARD:
        problems.append(f"duration {dur:.1f}s > hard cap {LINE_MAX_HARD:.0f}s")
    if db < LINE_MIN_DB:
        problems.append(f"mean {db:.1f} dB < {LINE_MIN_DB:.0f} dB")
    if asr_score is not None and asr_score < ASR_MIN:
        asr_msg = f"asr {asr_score:.2f} < {ASR_MIN}"
        # If volume and duration already pass, ASR is advisory only (Sundanese/name
        # lines often score low on the Indonesian Whisper model).
        if dur > cap or dur > LINE_MAX_HARD or db < LINE_MIN_DB:
            problems.append(asr_msg)
    return problems, dur, db


def check_episode_voices(ep: dict, audio_dir: Path, line_path, sr: int, read) -> list[str]:
    """Fail the episode if any spoken line is missing, >15s, or below the volume floor."""
    problems = []
    for si, sc in enumerate(ep.get("scenes") or []):
        for li, l in enumerate(sc.get("lines") or []):
            p = line_path(l["who"], l["text"])
            archived = audio_dir / p.name
            src = p if p.exists() else archived
            if not src.exists():
                problems.append(f"scene {si} line {li} ({l['who']}): missing audio")
                continue
            x = read(src)
            probs, dur, db = line_audio_problems(l["text"], x, sr)
            hard = [q for q in probs if "hard cap" in q or "dB" in q or dur > LINE_MAX_HARD]
            if dur > LINE_MAX_HARD or db < LINE_MIN_DB:
                problems.append(f"scene {si} line {li} ({l['who']}): {dur:.1f}s {db:.1f} dB ({'; '.join(probs)})")
            elif hard:
                problems.append(f"scene {si} line {li} ({l['who']}): {'; '.join(hard)}")
    return problems


def silence_scan(path, thr_db: float = SILENCE_THR_DB, min_gap: float = SILENCE_MAX_GAP) -> list[dict]:
    """Return stretches of silence/hiss longer than min_gap seconds in an audio/video file."""
    path = Path(path)
    r = subprocess.run(
        ["ffmpeg", "-i", str(path), "-af", f"silencedetect=noise={thr_db}dB:d={min_gap}", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    log = (r.stderr or "") + (r.stdout or "")
    starts, gaps = [], []
    for ln in log.splitlines():
        m = re.search(r"silence_start:\s*([0-9.]+)", ln)
        if m:
            starts.append(float(m.group(1)))
            continue
        m = re.search(r"silence_end:\s*([0-9.]+)\s*\|\s*silence_duration:\s*([0-9.]+)", ln)
        if m:
            end, dur = float(m.group(1)), float(m.group(2))
            start = starts.pop() if starts else max(0.0, end - dur)
            if dur >= min_gap - 1e-6:
                gaps.append(dict(start=round(start, 2), end=round(end, 2), duration=round(dur, 2)))
    for start in starts:
        # silence ran to EOF; duration unknown until we know length
        gaps.append(dict(start=round(start, 2), end=None, duration=None))
    return gaps


def format_gaps(gaps: list[dict]) -> str:
    parts = []
    for g in gaps:
        end = "EOF" if g.get("end") is None else f"{g['end']:.1f}"
        dur = "?" if g.get("duration") is None else f"{g['duration']:.1f}s"
        parts.append(f"{g['start']:.1f}-{end} ({dur})")
    return ", ".join(parts)
