"""Build one original 9:16 episode: 4-8 themed clips, Indonesian VO, captions, ducked music."""

from __future__ import annotations

import asyncio
import json
import random
import re
import shutil
import tempfile
import subprocess
from pathlib import Path

# Style: slow, deep, dramatic Indonesian male narrator (edge-tts, not a voice clone).
NARRATOR_VOICE = "id-ID-ArdiNeural"
FALLBACK_VOICE = "id-ID-GadisNeural"  # last resort only
VOICES = (NARRATOR_VOICE, FALLBACK_VOICE)
TTS_RATE = "-13%"
TTS_PITCH = "-10Hz"
OUTRO_LINES = (
    (
        "Jika kamu tidak mengikuti Rahasia Dunia, "
        "mungkin kamu tidak akan menemui konten seperti ini lagi."
    ),
    (
        "Jika kamu sudah mengikuti Rahasia Dunia, "
        "selamat, kamu akan berkembang setiap hari."
    ),
)
OUTRO_TEXT = " ".join(OUTRO_LINES)  # both lines, spoken after the fact
OUTRO_CAPTIONS = (
    (
        "Jika kamu tidak mengikuti\n"
        "Rahasia Dunia,\n"
        "mungkin kamu tidak akan menemui\n"
        "konten seperti ini lagi."
    ),
    (
        "Jika kamu sudah mengikuti\n"
        "Rahasia Dunia,\n"
        "selamat, kamu akan berkembang\n"
        "setiap hari."
    ),
)
# Backward-compatible aliases (first line / first caption).
OUTRO_LINE_1 = OUTRO_LINES[0]
OUTRO_CAPTION = OUTRO_CAPTIONS[0]
OUTRO_GAP = 1.0  # pause after the fact, before the first outro
OUTRO_LINE_GAP = 0.45  # pause between the two outro lines
VOICE_BUDGET = 59.5  # fact + gaps + both outros must stay ≤60s
# Subtle cinematic chain: low-shelf, compression, light echo, limiter.
VOICE_FX = (
    "highpass=f=80,"
    "lowpass=f=10000,"
    "bass=g=2.5:f=130:width_type=h:width=180,"
    "treble=g=-1:f=6500,"
    "acompressor=threshold=-18dB:ratio=2.5:attack=20:release=180:makeup=1.5,"
    "aecho=0.9:0.85:40:0.08,"
    "alimiter=limit=0.95,"
    "loudnorm=I=-14:TP=-1.5:LRA=11"
)
MIN_TOTAL = 50.0
MAX_TOTAL = 60.0
MIN_PIECE = 5.0
MAX_PIECE = 18.0
TARGET_CLIPS = (4, 8)
MIN_CLIPS = 4
MAX_CLIPS = 8
FADE_SEC = 1.5
MUSIC_DUCK_DB = -20.0  # music bed ~20 dB under a -14 LUFS voice
VOICE_VOL = 1.0
FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
)


def load_facts(base: Path) -> dict:
    path = base / "facts.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("facts.json must be an object of theme -> list")
    return data


def used_fact_ids(records: list[dict]) -> set[str]:
    out: set[str] = set()
    for rec in records:
        fid = rec.get("fact_id")
        if fid:
            out.add(str(fid))
    return out


def pick_fact(facts: dict, theme: str, used: set[str]) -> dict:
    pool = list(facts.get(theme) or [])
    if not pool:
        raise ValueError(f"No facts for theme={theme}")
    fresh = [f for f in pool if f.get("id") not in used]
    if not fresh:
        fresh = pool  # all used; allow a rare repeat rather than failing
    return random.choice(fresh)


def find_font() -> str | None:
    for p in FONT_CANDIDATES:
        if Path(p).is_file():
            return p
    # last resort: fontconfig
    try:
        r = subprocess.run(
            ["fc-list", ":lang=id", "file"],
            capture_output=True, text=True, timeout=10,
        )
        for line in (r.stdout or "").splitlines():
            path = line.split(":", 1)[0].strip()
            if path.lower().endswith((".ttf", ".otf")) and Path(path).is_file():
                return path
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def ffprobe_duration(path: Path) -> float:
    r = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True, text=True, timeout=30,
    )
    try:
        return float((r.stdout or "").strip())
    except ValueError:
        return 0.0


def _ffmpeg_volume(path: Path, extra_af: str | None = None) -> tuple[float | None, float | None]:
    af = "volumedetect" if not extra_af else f"{extra_af},volumedetect"
    r = subprocess.run(
        ["ffmpeg", "-i", str(path), "-af", af, "-f", "null", "-"],
        capture_output=True, text=True, timeout=60,
    )
    text = (r.stderr or "") + (r.stdout or "")
    def grab(name: str) -> float | None:
        m = re.search(rf"{name}:\s*([-\d.]+)", text)
        return float(m.group(1)) if m else None
    return grab("mean_volume"), grab("max_volume")


def _mono_pcm16(path: Path, sr: int = 8000) -> list[int]:
    tmp = Path(tempfile.mkdtemp(prefix="wav_")) / "m.wav"
    try:
        _run_ffmpeg([
            "ffmpeg", "-y", "-i", str(path),
            "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(tmp),
        ])
        import wave, array
        with wave.open(str(tmp), "rb") as w:
            data = array.array("h")
            data.frombytes(w.readframes(w.getnframes()))
            return list(data)
    finally:
        shutil.rmtree(tmp.parent, ignore_errors=True)


def _corr(a: list[int], b: list[int]) -> float:
    """Max absolute Pearson correlation, allowing a short codec delay (~100ms)."""
    n = min(len(a), len(b))
    if n < 8000:
        return 0.0
    lo = int(0.3 * 8000)
    hi = n - lo
    if hi - lo < 8000:
        lo, hi = 0, n
    a = a[lo:hi]
    b = b[lo:hi]
    n = min(len(a), len(b))
    a = a[:n]
    b = b[:n]
    ma = sum(a) / n
    mb = sum(b) / n
    a0 = [x - ma for x in a]
    b0 = [x - mb for x in b]
    na = sum(x * x for x in a0) ** 0.5
    nb = sum(x * x for x in b0) ** 0.5
    if na <= 1 or nb <= 1:
        return 0.0
    # 8 kHz * 100 ms = 800 samples; step 2 for speed
    best = 0.0
    max_lag = min(800, n // 8)
    for lag in range(-max_lag, max_lag + 1, 2):
        if lag >= 0:
            s = sum(a0[i] * b0[i + lag] for i in range(n - lag))
        else:
            s = sum(a0[i - lag] * b0[i] for i in range(n + lag))
        c = s / (na * nb)
        if abs(c) > abs(best):
            best = c
    return abs(best)


def assert_narration_audible(path: Path, *, label: str, min_dur: float = 12.0) -> dict:
    """Fail loudly if a voice file is missing, too short, or effectively silent."""
    if not path.is_file() or path.stat().st_size < 2000:
        raise RuntimeError(f"{label}: narration file missing or empty ({path})")
    dur = ffprobe_duration(path)
    mean, peak = _ffmpeg_volume(path)
    band, _ = _ffmpeg_volume(path, extra_af="highpass=f=300,lowpass=f=3500")
    if dur < min_dur:
        raise RuntimeError(f"{label}: narration too short ({dur:.1f}s < {min_dur:.1f}s)")
    if mean is None or mean < -32:
        raise RuntimeError(f"{label}: narration too quiet or silent (mean={mean} dB)")
    if peak is None or peak < -12:
        raise RuntimeError(f"{label}: no speech peaks (max={peak} dB)")
    if band is not None and band < -36:
        raise RuntimeError(f"{label}: little speech-band energy ({band} dB)")
    return {"duration": dur, "mean": mean, "max": peak, "speech_band": band}


def assert_mix_contains_voice(mixed: Path, voice: Path) -> float:
    """The final mix must actually contain the voice track, not just ducked music."""
    corr = _corr(_mono_pcm16(voice), _mono_pcm16(mixed))
    if corr < 0.25:
        raise RuntimeError(
            f"Voice was not mixed into the final audio (correlation={corr:.3f}). "
            "Aborting so a music-only video is never posted."
        )
    return corr



def _parse_srt_cues(srt: str) -> list[tuple[float, float, str]]:
    cues: list[tuple[float, float, str]] = []
    for m in _SRT_BLOCK.finditer(srt or ""):
        text = m.group(4).strip()
        if not text:
            continue
        cues.append((_ts_to_sec(m.group(2)), _ts_to_sec(m.group(3)), text))
    return cues


def _format_srt(cues: list[tuple[float, float, str]]) -> str:
    lines = []
    for i, (start, end, text) in enumerate(cues, start=1):
        end = max(end, start + 0.2)
        lines.append(f"{i}\n{_sec_to_ts(start)} --> {_sec_to_ts(end)}\n{text}\n")
    return "\n".join(lines) + ("\n" if lines else "")


def _scale_srt(srt: str, factor: float) -> str:
    if abs(factor - 1.0) < 0.001:
        return srt
    cues = [(s * factor, e * factor, t) for s, e, t in _parse_srt_cues(srt)]
    return _format_srt(cues)


def _offset_srt(srt: str, offset: float) -> str:
    cues = [(s + offset, e + offset, t) for s, e, t in _parse_srt_cues(srt)]
    return _format_srt(cues)


def _pcm(src: Path, dest: Path, extra_af: str | None = None) -> None:
    af = "aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo"
    if extra_af:
        af = extra_af + "," + af
    _run_ffmpeg([
        "ffmpeg", "-y", "-i", str(src),
        "-af", af, "-c:a", "pcm_s16le", str(dest),
    ])


def _make_silence(dest: Path, seconds: float) -> None:
    _run_ffmpeg([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo",
        "-t", f"{seconds:.3f}",
        "-c:a", "pcm_s16le", str(dest),
    ])


def process_voice(src: Path, dest: Path) -> None:
    """Subtle low-shelf, compression, and light echo for a deeper cinematic bed."""
    _run_ffmpeg([
        "ffmpeg", "-y", "-i", str(src),
        "-af", VOICE_FX,
        "-c:a", "libmp3lame", "-q:a", "3", "-ar", "44100", "-ac", "2",
        str(dest),
    ])


async def _tts_async(text: str, voice: str, mp3: Path, srt: Path,
                     rate: str = TTS_RATE, pitch: str = TTS_PITCH) -> None:
    import edge_tts

    comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    sub = edge_tts.SubMaker()
    with mp3.open("wb") as fh:
        async for chunk in comm.stream():
            kind = chunk.get("type")
            if kind == "audio":
                fh.write(chunk["data"])
            elif kind in ("WordBoundary", "SentenceBoundary"):
                sub.feed(chunk)
    srt.write_text(merge_srt(sub.get_srt()), encoding="utf-8")


def _tts_to(text: str, voice: str, mp3: Path, srt: Path,
            rate: str = TTS_RATE, pitch: str = TTS_PITCH) -> None:
    asyncio.run(_tts_async(text, voice, mp3, srt, rate=rate, pitch=pitch))


def synthesize_voice(
    text: str,
    dest_mp3: Path,
    dest_srt: Path,
    voice: str | None = None,
    include_outro: bool = True,
) -> str:
    """Generate slow dramatic male VO, optional channel outro, then cinematic processing."""
    fact = _strip_known_outros(text or "")
    if not fact:
        raise RuntimeError("Narration text is empty")

    candidates = []
    preferred = voice or NARRATOR_VOICE
    # Prefer the male narrator; retry it once before the female fallback.
    for v in (preferred, NARRATOR_VOICE, NARRATOR_VOICE, FALLBACK_VOICE):
        candidates.append(v)

    last_exc: Exception | None = None
    work = Path(tempfile.mkdtemp(prefix="tts_"))
    try:
        for candidate in candidates:
            try:
                fact_mp3 = work / "fact.mp3"
                fact_srt = work / "fact.srt"
                _tts_to(fact, candidate, fact_mp3, fact_srt)
                if not fact_mp3.is_file() or fact_mp3.stat().st_size < 1000:
                    continue
                fact_dur = ffprobe_duration(fact_mp3)
                if fact_dur < 8 and len(fact) >= 180:
                    continue
                if fact_dur < 30 and len(fact) >= 450:
                    continue

                parts_wav: list[Path] = []
                fact_wav = work / "fact.wav"
                _pcm(fact_mp3, fact_wav)
                used_fact = fact_wav
                srt_fact = fact_srt.read_text(encoding="utf-8")
                outro_dur = 0.0
                srt_outro = ""
                gap = 0.0

                if include_outro:
                    outro_wavs: list[Path] = []
                    outro_durs: list[float] = []
                    for i, line in enumerate(OUTRO_LINES):
                        omp3 = work / f"outro{i}.mp3"
                        osrt = work / f"outro{i}.srt"
                        _tts_to(line, candidate, omp3, osrt)
                        odur = ffprobe_duration(omp3)
                        if odur < 2 or omp3.stat().st_size < 1000:
                            raise RuntimeError(f"outro line {i+1} TTS too short")
                        owav = work / f"outro{i}.wav"
                        _pcm(omp3, owav)
                        outro_wavs.append(owav)
                        outro_durs.append(odur)
                    gap = OUTRO_GAP
                    line_gap = OUTRO_LINE_GAP if len(OUTRO_LINES) > 1 else 0.0
                    outro_span = (
                        sum(outro_durs)
                        + line_gap * max(0, len(OUTRO_LINES) - 1)
                    )
                    total = fact_dur + gap + outro_span
                    if total > VOICE_BUDGET and fact_dur > 8:
                        # Speed only the fact so the full episode stays ≤60s.
                        target = max(8.0, VOICE_BUDGET - gap - outro_span)
                        tempo = fact_dur / target
                        tempo = min(1.25, max(1.01, tempo))
                        sped = work / "fact_sped.wav"
                        _pcm(fact_wav, sped, extra_af=f"atempo={tempo:.4f}")
                        used_fact = sped
                        fact_dur = ffprobe_duration(sped)
                        srt_fact = _scale_srt(srt_fact, 1.0 / tempo)
                    parts_wav = [used_fact]
                    silence = work / "gap.wav"
                    _make_silence(silence, gap)
                    parts_wav.append(silence)
                    for i, owav in enumerate(outro_wavs):
                        parts_wav.append(owav)
                        if i < len(outro_wavs) - 1 and line_gap > 0:
                            mid = work / f"ogap{i}.wav"
                            _make_silence(mid, line_gap)
                            parts_wav.append(mid)
                    # Readable wrapped captions, timed to each spoken outro line.
                    offset = 0.0
                    outro_cues: list[tuple[float, float, str]] = []
                    for i, odur in enumerate(outro_durs):
                        cap = OUTRO_CAPTIONS[i] if i < len(OUTRO_CAPTIONS) else OUTRO_LINES[i]
                        outro_cues.append((offset, offset + max(odur, 1.0), cap))
                        offset += odur
                        if i < len(outro_durs) - 1:
                            offset += line_gap
                    srt_outro = _format_srt(outro_cues)
                    outro_dur = outro_span
                else:
                    parts_wav = [used_fact]

                concat_wav = work / "concat.wav"
                if len(parts_wav) == 1:
                    shutil.copyfile(parts_wav[0], concat_wav)
                else:
                    lst = work / "concat.txt"
                    lst.write_text(
                        "".join(f"file '{p.as_posix()}'\n" for p in parts_wav),
                        encoding="utf-8",
                    )
                    _run_ffmpeg([
                        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
                        "-i", str(lst), "-c", "copy", str(concat_wav),
                    ])

                processed = work / "processed.mp3"
                try:
                    process_voice(concat_wav, processed)
                except RuntimeError:
                    _run_ffmpeg([
                        "ffmpeg", "-y", "-i", str(concat_wav),
                        "-c:a", "libmp3lame", "-q:a", "3", "-ar", "44100", "-ac", "2",
                        str(processed),
                    ])
                shutil.copyfile(processed, dest_mp3)

                cues = _parse_srt_cues(srt_fact)
                if include_outro and srt_outro:
                    offset = fact_dur + gap
                    cues.extend(
                        (s + offset, e + offset, t)
                        for s, e, t in _parse_srt_cues(srt_outro)
                    )
                dest_srt.write_text(_format_srt(cues), encoding="utf-8")
                min_vo = 40.0 if include_outro else 12.0
                assert_narration_audible(dest_mp3, label="TTS voice", min_dur=min_vo)
                return candidate
            except Exception as exc:  # noqa: BLE001
                print(f"TTS_CANDIDATE_FAIL voice={candidate}: {exc}", flush=True)
                last_exc = exc
                continue
        raise RuntimeError(f"edge-tts failed: {last_exc}")
    finally:
        shutil.rmtree(work, ignore_errors=True)


_SRT_BLOCK = re.compile(
    r"(\d+)\s+(\d{2}:\d{2}:\d{2},\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2},\d{3})\s+(.*?)(?=\n\n|\Z)",
    re.S,
)


def _ts_to_sec(ts: str) -> float:
    hh, mm, rest = ts.split(":")
    ss, ms = rest.split(",")
    return int(hh) * 3600 + int(mm) * 60 + int(ss) + int(ms) / 1000.0


def _sec_to_ts(sec: float) -> str:
    if sec < 0:
        sec = 0.0
    ms = int(round(sec * 1000))
    hh, ms = divmod(ms, 3600_000)
    mm, ms = divmod(ms, 60_000)
    ss, ms = divmod(ms, 1000)
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def merge_srt(srt: str, max_chars: int = 42, max_dur: float = 2.6) -> str:
    """Merge word-level cues into readable caption lines."""
    cues = []
    for m in _SRT_BLOCK.finditer(srt or ""):
        text = re.sub(r"\s+", " ", m.group(4).replace("\n", " ")).strip()
        if not text:
            continue
        cues.append((_ts_to_sec(m.group(2)), _ts_to_sec(m.group(3)), text))
    if not cues:
        return srt
    merged: list[tuple[float, float, str]] = []
    start, end, words = cues[0]
    for s, e, t in cues[1:]:
        trial = (words + " " + t).strip()
        if (e - start) <= max_dur and len(trial) <= max_chars and (s - end) < 0.35:
            words = trial
            end = e
        else:
            merged.append((start, end, words))
            start, end, words = s, e, t
    merged.append((start, end, words))
    lines = []
    for i, (s, e, t) in enumerate(merged, start=1):
        # wrap to two lines if needed
        if len(t) > 28 and " " in t:
            mid = len(t) // 2
            sp = t.rfind(" ", 0, mid + 8)
            if sp < 8:
                sp = t.find(" ", mid)
            if sp > 0:
                t = t[:sp] + "\n" + t[sp + 1:]
        lines.append(f"{i}\n{_sec_to_ts(s)} --> {_sec_to_ts(e)}\n{t}\n")
    return "\n".join(lines) + "\n"


def allocate_pieces(vo_dur: float, clip_durs: list[float]) -> list[float]:
    """How many seconds to take from each clip so the film is ~55-60s and close to the VO."""
    target = min(MAX_TOTAL, max(MIN_TOTAL, vo_dur + 0.5))
    usable = [min(MAX_PIECE, max(0.0, d)) for d in clip_durs]
    # drop clips that are too short if we still have at least MIN_CLIPS
    kept = [(i, u) for i, u in enumerate(usable) if u >= MIN_PIECE]
    min_keep = min(MIN_CLIPS, len(usable))
    if len(kept) < min_keep:
        # Re-add the longest remaining clips so we can still fill ~1 minute.
        extra = sorted(
            ((i, max(u, 1.0)) for i, u in enumerate(usable) if i not in {k[0] for k in kept}),
            key=lambda x: x[1],
            reverse=True,
        )
        for item in extra:
            kept.append(item)
            if len(kept) >= min_keep:
                break
        kept.sort(key=lambda x: x[0])
    if not kept:
        kept = [(i, max(u, 1.0)) for i, u in enumerate(usable)]
    total_avail = sum(u for _, u in kept)
    if total_avail <= 0:
        return [MIN_PIECE] * len(clip_durs)
    # Use all kept clips (4-8); equal slices toward the VO length
    pieces = [0.0] * len(clip_durs)
    # first pass equal share, capped by availability
    share = target / len(kept)
    leftover = 0.0
    for i, u in kept:
        take = min(u, max(MIN_PIECE, share))
        pieces[i] = take
    s = sum(pieces)
    # adjust up to target if possible
    if s < target - 0.3:
        need = target - s
        for i, u in kept:
            room = u - pieces[i]
            if room <= 0:
                continue
            add = min(room, need)
            pieces[i] += add
            need -= add
            if need <= 0.05:
                break
    elif s > MAX_TOTAL:
        scale = MAX_TOTAL / s
        pieces = [p * scale for p in pieces]
    return pieces


def vertical_segment(src: Path, dest: Path, duration: float) -> None:
    """9:16 1080x1920 muted segment, start at a slight offset when the source is longer."""
    src_dur = ffprobe_duration(src)
    duration = max(0.8, duration)
    start = 0.0
    if src_dur > duration + 1.5:
        start = min(src_dur - duration, max(0.0, (src_dur - duration) * 0.2))
    vf = (
        "split=2[orig][blur];"
        "[blur]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=25[bg];"
        "[orig]scale=1080:1920:force_original_aspect_ratio=decrease[fg];"
        "[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p,fps=30"
    )
    cmd = [
        "ffmpeg", "-y",
        "-ss", f"{start:.3f}",
        "-t", f"{duration:.3f}",
        "-i", str(src),
        "-filter_complex", vf,
        "-an",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-profile:v", "high", "-level", "4.1", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(dest),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if r.returncode != 0 or not dest.is_file() or dest.stat().st_size < 1000:
        raise RuntimeError((r.stderr or "")[-400:])


def concat_segments(segments: list[Path], dest: Path) -> None:
    lst = dest.with_suffix(".txt")
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in segments), encoding="utf-8")
    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
        "-c", "copy", str(dest),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not dest.is_file():
        # re-encode fallback
        cmd = [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
            "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-an",
            str(dest),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if r.returncode != 0 or not dest.is_file():
            raise RuntimeError((r.stderr or "")[-400:])



def _sec_to_ass(sec: float) -> str:
    if sec < 0:
        sec = 0.0
    cs = int(round(sec * 100))
    hh, cs = divmod(cs, 360000)
    mm, cs = divmod(cs, 6000)
    ss, cs = divmod(cs, 100)
    return f"{hh}:{mm:02d}:{ss:02d}.{cs:02d}"


def _ass_escape(text: str) -> str:
    return text.replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}").replace("\n", r"\N")


def _normalize_cue_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\\N", " ").replace("\n", " ")).lower()


def _is_outro_cue(text: str) -> bool:
    n = _normalize_cue_text(text)
    return (
        "tidak mengikuti rahasia dunia" in n
        or "sudah mengikuti rahasia dunia" in n
    )


def _strip_known_outros(text: str) -> str:
    """Remove outro lines if a fact script already included them."""
    t = (text or "").strip()
    if not t:
        return ""
    for line in (*OUTRO_LINES, OUTRO_TEXT):
        t = re.sub(re.escape(line), " ", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" .")
    return t


def write_ass(srt: Path, dest: Path, duration: float, font_name: str = "DejaVu Sans") -> None:
    """Build a 9:16 ASS file: top title, synced captions, held outro."""
    raw = srt.read_text(encoding="utf-8") if srt.is_file() else ""
    events = [
        f"Dialogue: 0,{_sec_to_ass(0)},{_sec_to_ass(max(duration, 1.0))},"
        f"Title,,0,0,0,,{_ass_escape('Rahasia dunia')}"
    ]
    captions: list[tuple[float, float, str]] = []
    outros: list[tuple[float, float, str]] = []
    for m in _SRT_BLOCK.finditer(raw):
        text = m.group(4).strip()
        if not text:
            continue
        start = _ts_to_sec(m.group(2))
        end = max(_ts_to_sec(m.group(3)), start + 0.2)
        if _is_outro_cue(text):
            outros.append((start, end, text))
        else:
            captions.append((start, end, text))
    outros.sort(key=lambda c: c[0])
    held: list[tuple[float, float, str]] = []
    for i, (start, end, text) in enumerate(outros):
        if i + 1 < len(outros):
            # Do not let an earlier outro overlap the next line on screen.
            end = min(end, max(start + 0.2, outros[i + 1][0] - 0.05))
        else:
            # Hold only the last outro line until the video ends.
            end = max(end, duration)
        held.append((start, end, text))
    for start, end, text in captions + held:
        style = "Outro" if _is_outro_cue(text) else "Caption"
        events.append(
            f"Dialogue: 0,{_sec_to_ass(start)},{_sec_to_ass(end)},"
            f"{style},,0,0,0,,{_ass_escape(text)}"
        )
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 1
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Title,{font_name},52,&H00FFFFFF,&H000000FF,&H80000000,&H64000000,-1,0,0,0,100,100,0,0,1,3,2,8,40,40,80,1
Style: Caption,{font_name},48,&H00FFFFFF,&H000000FF,&H80000000,&H90000000,-1,0,0,0,100,100,0,0,3,4,0,2,70,70,150,1
Style: Outro,{font_name},50,&H00FFFFFF,&H000000FF,&H80000000,&H96000000,-1,0,0,0,100,100,0,0,3,4,0,2,80,80,360,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    dest.write_text(header + "\n".join(events) + "\n", encoding="utf-8")


def _run_ffmpeg(cmd: list[str], timeout: int = 240) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout or "")[-500:])


def mux_voice_music_captions(
    video: Path,
    voice: Path,
    music: Path | None,
    srt: Path,
    dest: Path,
    font: str | None,
) -> None:
    """Mix ducked music + VO, burn ASS captions, mux into dest. Multi-step for reliability."""
    vo_dur = ffprobe_duration(voice)
    vid_dur = ffprobe_duration(video)
    out_dur = min(MAX_TOTAL, max(vid_dur, vo_dur, MIN_TOTAL))
    fade = min(FADE_SEC, max(0.3, out_dur / 4))
    fade_out_st = max(0.0, out_dur - fade)
    work = Path(tempfile.mkdtemp(prefix="mux_"))
    mixed = work / "mixed.m4a"
    captioned = work / "captioned.mp4"
    ass = work / "captions.ass"
    font_name = "DejaVu Sans"
    write_ass(srt, ass, out_dur, font_name=font_name)

    # 1) Audio mix
    acmd = ["ffmpeg", "-y", "-i", str(voice)]
    if music:
        acmd += ["-stream_loop", "-1", "-i", str(music)]
        # IMPORTANT: sidechaincompress outputs ducked *music only*.
        # The voice must be amixed back in, or the final file is music-only.
        afilt = (
            f"[0:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,volume={VOICE_VOL},apad,atrim=0:{out_dur:.3f},asetpts=PTS-STARTPTS[vo];"
            f"[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,volume={MUSIC_DUCK_DB}dB,"
            f"afade=t=in:st=0:d={fade:.3f},afade=t=out:st={fade_out_st:.3f}:d={fade:.3f},"
            f"atrim=0:{out_dur:.3f},asetpts=PTS-STARTPTS[mus];"
            f"[mus][vo]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=220:level_sc=1[ducked];"
            f"[vo][ducked]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[a]"
        )
        acmd += ["-t", f"{out_dur:.3f}", "-filter_complex", afilt, "-map", "[a]",
                 "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", str(mixed)]
        try:
            _run_ffmpeg(acmd)
        except RuntimeError:
            afilt = (
                f"[0:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,volume={VOICE_VOL},apad,atrim=0:{out_dur:.3f}[vo];"
                f"[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,volume={MUSIC_DUCK_DB}dB,"
                f"afade=t=in:st=0:d={fade:.3f},afade=t=out:st={fade_out_st:.3f}:d={fade:.3f},atrim=0:{out_dur:.3f}[mus];"
                f"[vo][mus]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[a]"
            )
            acmd[acmd.index("-filter_complex") + 1] = afilt
            _run_ffmpeg(acmd)
    else:
        acmd += ["-t", f"{out_dur:.3f}", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", str(mixed)]
        _run_ffmpeg(acmd)

    # 1b) Normalize loudness (~-14 LUFS, voice-dominant)
    normed = work / "mixed_norm.m4a"
    try:
        _run_ffmpeg([
            "ffmpeg", "-y", "-i", str(mixed),
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
            str(normed),
        ])
        if normed.is_file() and normed.stat().st_size > 1000:
            mixed = normed
    except RuntimeError:
        pass

    # Confirm the mix still contains the voice (sidechaincompress alone would not).
    assert_narration_audible(mixed, label="mixed audio", min_dur=min(out_dur, 12.0))
    corr = assert_mix_contains_voice(mixed, voice)
    # correlation logged by caller via exception or we stash a file? print to stderr via log later
    print(f"VO_MIX_CORR={corr:.3f}", flush=True)

    # 2) Burn captions (ASS is more reliable than force_style commas)
    ass_arg = str(ass).replace("\\", "\\\\").replace(":", "\\:").replace("'", r"\'")
    vf = f"ass={ass_arg}"
    if font:
        fontdir = str(Path(font).parent).replace("\\", "\\\\").replace(":", "\\:")
        vf = f"ass={ass_arg}:fontsdir={fontdir}"
    vcmd = [
        "ffmpeg", "-y", "-i", str(video), "-t", f"{out_dur:.3f}",
        "-vf", vf, "-an",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-profile:v", "high", "-level", "4.1", "-pix_fmt", "yuv420p", "-r", "30",
        str(captioned),
    ]
    try:
        _run_ffmpeg(vcmd)
    except RuntimeError:
        # fallback: no captions rather than failing the whole episode? Better retry with subtitles=
        vcmd[vcmd.index("-vf") + 1] = f"subtitles={str(srt)}"
        try:
            _run_ffmpeg(vcmd)
        except RuntimeError:
            # last resort: video without captions
            shutil.copyfile(video, captioned)

    # 3) Mux
    _run_ffmpeg([
        "ffmpeg", "-y", "-i", str(captioned), "-i", str(mixed),
        "-t", f"{out_dur:.3f}",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
        "-shortest", "-movflags", "+faststart",
        str(dest),
    ])
    if not dest.is_file() or dest.stat().st_size < 1000:
        shutil.rmtree(work, ignore_errors=True)
        raise RuntimeError("mux produced an empty file")
    shutil.rmtree(work, ignore_errors=True)
