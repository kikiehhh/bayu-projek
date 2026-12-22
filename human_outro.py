#!/usr/bin/env python3
"""Fit and append the owner's real handheld outro to long-form YouTube videos.

Original footage and recorded audio stay intact; only optional side-gutter CTA graphics.
No TTS, no rewritten captions, no voice replacement.
Do not call this for Shorts, Facebook, TikTok, or Instagram.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET_LUFS = -16.0
FADE = 0.20  # seconds, join + outro edges; keeps the cut from sounding abrupt

# Asset locations per pipeline. The binary is identical in each dir.
ASSET_RELATIVE = (
    Path("assets") / "human_outro.mp4",
    Path("drama_assets") / "human_outro.mp4",
)


def candidate_paths(base: Path | None = None) -> list[Path]:
    base = Path(base or ROOT)
    paths = [base / rel for rel in ASSET_RELATIVE]
    env = os.environ.get("HUMAN_OUTRO_PATH", "").strip()
    if env:
        paths.insert(0, Path(env))
    return paths


def find_outro(base: Path | None = None) -> Path:
    for path in candidate_paths(base):
        if path.is_file() and path.stat().st_size > 1000:
            return path
    raise FileNotFoundError("human_outro.mp4 not found in pipeline asset dirs")


def _ffprobe(path: Path) -> dict:
    raw = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-print_format", "json",
            "-show_format", "-show_streams", str(path),
        ],
        text=True,
    )
    return json.loads(raw)


def duration(path: Path) -> float:
    info = _ffprobe(path)
    return float(info["format"]["duration"])


def video_params(path: Path) -> tuple[int, int, float, int]:
    info = _ffprobe(path)
    vs = next(s for s in info["streams"] if s["codec_type"] == "video")
    width, height = int(vs["width"]), int(vs["height"])
    fps_s = vs.get("avg_frame_rate") or vs.get("r_frame_rate") or "30/1"
    if "/" in fps_s:
        num, den = fps_s.split("/", 1)
        fps = float(num) / float(den or 1)
    else:
        fps = float(fps_s or 30)
    if fps <= 1 or fps > 120:
        fps = 30.0
    ar = 44100
    for stream in info["streams"]:
        if stream["codec_type"] == "audio":
            ar = int(stream.get("sample_rate") or 44100)
            break
    return width, height, fps, ar


def _run(cmd: list[str], timeout: int = 180) -> None:
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    if proc.returncode != 0:
        err = (proc.stderr or b"").decode("utf-8", "replace")[-2500:]
        raise RuntimeError(f"ffmpeg failed ({proc.returncode}): {err}")


def _cta_filters(width: int, height: int, src_ar: float, dur: float) -> str:
    """Subtle trailing CTAs in the spare side gutters, never across the cat."""
    gutter = max(0.0, (width - height * src_ar) / 2)
    if dur < 2.5 or gutter < width * 0.18:
        return ""  # no safe place / time for three additional labels
    fontsize = max(12, round(min(height * 0.045, gutter * 0.095)))
    pad = max(5, round(fontsize * 0.42))
    shift = int(min(gutter * 0.13, height * 0.065))
    start = max(0.1, dur - 4.3)
    stop = dur - 0.20
    step = min(0.40, (stop - start) / 5)
    font_path = ROOT / "drama_assets" / "fonts" / "Poppins-Bold.ttf"
    fontopt = f"fontfile='{font_path}'" if font_path.is_file() else "font=Sans"
    parts = []
    for i, (label, center, y, color, direction) in enumerate((
        ("LIKE", gutter / 2, 0.45, "0x1D4ED8", -1),
        ("KOMENTAR", gutter / 2, 0.58, "0x334155", -1),
        ("SUBSCRIBE", width - gutter / 2, 0.515, "0xC82035", 1),
    )):
        a = start + i * step
        # Animate each button toward its own gutter center with a short ease.
        # The actual input image, sound and existing caption remain untouched.
        x = f"{center:.2f}-tw/2+({direction * shift})*max(0\\,1-(t-{a:.3f})/0.30)"
        alpha = f"max(0\\,min(1\\,min((t-{a:.3f})/0.18\\,({stop:.3f}-t)/0.18)))"
        parts.append(
            f"drawtext={fontopt}:text={label}:fontsize={fontsize}:fontcolor=white:"
            f"box=1:boxcolor={color}@0.92:boxborderw={pad}:"
            f"x='{x}':y='h*{y}-th/2':alpha='{alpha}':"
            f"enable='between(t\\,{a:.3f}\\,{stop:.3f})'"
        )
    return ",".join(parts)


def render_fitted(
    outro: Path,
    dest: Path,
    width: int,
    height: int,
    fps: float,
    ar: int = 44100,
    target_lufs: float = TARGET_LUFS,
    fade: float = FADE,
) -> Path:
    """Scale the 9:16 clip into the target frame without stretching.

    Wider than the source (16:9 long-form): center the clip over a blurred,
    darkened fill of the same clip. Taller or same aspect (9:16 long-form):
    scale to fill and crop.
    """
    outro = Path(outro)
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dur = duration(outro)
    fade = min(max(fade, 0.05), dur / 6)
    fade_out_st = max(0.0, dur - fade)
    src_w, src_h, _, _ = video_params(outro)
    src_ar = src_w / max(src_h, 1)
    dst_ar = width / max(height, 1)
    fps_s = f"{fps:.4f}".rstrip("0").rstrip(".")
    if dst_ar > src_ar * 1.04:
        cta = _cta_filters(width, height, src_ar, dur)
        if cta:
            cta += ","
        vf = (
            f"split=2[orig][blur];"
            f"[blur]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},gblur=sigma=28,eq=brightness=-0.28:saturation=0.8[bg];"
            f"[orig]scale={width}:{height}:force_original_aspect_ratio=decrease[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,fps={fps_s},format=yuv420p,{cta}"
            f"fade=t=in:st=0:d={fade:.3f},fade=t=out:st={fade_out_st:.3f}:d={fade:.3f}[v]"
        )
    else:
        vf = (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps={fps_s},format=yuv420p,"
            f"fade=t=in:st=0:d={fade:.3f},fade=t=out:st={fade_out_st:.3f}:d={fade:.3f}[v]"
        )
    af = (
        f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11,"
        f"afade=t=in:st=0:d={fade:.3f},afade=t=out:st={fade_out_st:.3f}:d={fade:.3f},"
        f"aformat=sample_fmts=fltp:sample_rates={ar}:channel_layouts=stereo[a]"
    )
    _run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(outro),
            "-filter_complex", f"[0:v]{vf};[0:a]{af}",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-c:a", "aac", "-b:a", "160k", "-ar", str(ar), "-ac", "2",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(dest),
        ]
    )
    return dest


def append_outro(
    video: Path,
    dest: Path | None = None,
    *,
    outro: Path | None = None,
    base: Path | None = None,
    target_lufs: float = TARGET_LUFS,
    fade: float = FADE,
) -> Path:
    """Append the real outro after the existing ending of a long-form video.

    Uses the normal split/join where both streams have a tail. If the muxed
    duration exceeds the last picture (AAC padding), fade the full body in
    the final concat instead of feeding an audio-only tail to the filter.
    """
    video = Path(video)
    dest = Path(dest) if dest else video
    outro = Path(outro) if outro else find_outro(base)
    width, height, fps, ar = video_params(video)
    body_dur = duration(video)
    fade = min(max(fade, 0.05), 0.35, body_dur / 8)
    work = Path(tempfile.mkdtemp(prefix="human_outro_"))
    try:
        fitted = work / "outro_fit.mp4"
        render_fitted(outro, fitted, width, height, fps, ar, target_lufs, fade)
        head_dur = max(0.05, body_dur - fade)
        head = work / "head.mp4"
        # Re-encode the head with an explicit duration so concat timebases match.
        # For long videos this is still cheaper than fading the whole file in one
        # filter graph that also decodes the outro, and stays frame-accurate.
        # If the body is short (< 8s), just fade the whole thing.
        tail = work / "tail.mp4"
        stream_info = _ffprobe(video)["streams"]
        vd = float(next(s for s in stream_info if s["codec_type"] == "video").get("duration") or body_dur)
        ad = float(next(s for s in stream_info if s["codec_type"] == "audio").get("duration") or body_dur)
        # Container duration can be longer than the video by several frames.
        # Seek beyond the final picture and ffmpeg creates an audio-only tail.
        can_split = body_dur > 8.0 and head_dur < min(vd - 1.0/fps, ad - 1024.0/ar)
        direct_fade = not can_split
        if can_split:
            _run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-i", str(video), "-t", f"{head_dur:.3f}",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-c:a", "aac", "-b:a", "160k", "-ar", str(ar), "-ac", "2",
                    "-pix_fmt", "yuv420p",
                    str(head),
                ],
                timeout=360,
            )
            _run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{head_dur:.3f}", "-i", str(video),
                    "-vf", f"fade=t=out:st=0:d={fade:.3f}",
                    "-af", f"afade=t=out:st=0:d={fade:.3f}",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-c:a", "aac", "-b:a", "160k", "-ar", str(ar), "-ac", "2",
                    "-pix_fmt", "yuv420p",
                    str(tail),
                ],
                timeout=120,
            )
            tail_types = {s["codec_type"] for s in _ffprobe(tail)["streams"]}
            direct_fade = not {"video", "audio"} <= tail_types
            inputs = [head, tail, fitted]
        if direct_fade:
            # Full body remains intact; use per-stream fade start, not the
            # longer container duration, then concatenate without a tail seek.
            inputs = [video, fitted]
            v_start = max(0.0, vd - fade)
            a_start = max(0.0, ad - fade)
            fc = (f"[0:v]fade=t=out:st={v_start:.3f}:d={fade:.3f}[bv];"
                  f"[0:a]afade=t=out:st={a_start:.3f}:d={fade:.3f}[ba];"
                  "[bv][ba][1:v][1:a]concat=n=2:v=1:a=1[v][a]")
        else:
            fc_in = "".join(f"[{i}:v][{i}:a]" for i in range(len(inputs)))
            fc = f"{fc_in}concat=n={len(inputs)}:v=1:a=1[v][a]"
        # The source is only replaced after a complete joined file is verified.
        out_tmp = work / "joined.mp4"
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        for src in inputs:
            cmd.extend(["-i", str(src)])
        cmd.extend(
            [
                "-filter_complex", fc,
                "-map", "[v]", "-map", "[a]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-c:a", "aac", "-b:a", "160k", "-ar", str(ar), "-ac", "2",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                str(out_tmp),
            ]
        )
        _run(cmd, timeout=360)
        info = _ffprobe(out_tmp)
        if not {"video", "audio"} <= {s["codec_type"] for s in info["streams"]}:
            raise RuntimeError("joined outro missing video or audio")
        if float(info["format"]["duration"]) < body_dur + duration(fitted) - 0.35:
            raise RuntimeError("joined outro truncated body or recording")
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.resolve() == video.resolve():
            staged = work / "replace.mp4"
            shutil.move(str(out_tmp), str(staged))
            shutil.move(str(staged), str(dest))
        else:
            shutil.move(str(out_tmp), str(dest))
        return dest
    finally:
        shutil.rmtree(work, ignore_errors=True)


def reserved_seconds(base: Path | None = None, outro: Path | None = None) -> float:
    """Seconds to leave under a 15:00 cap so the outro still fits."""
    try:
        path = Path(outro) if outro else find_outro(base)
        return duration(path) + 0.35  # fade/mux padding
    except Exception:
        return 7.5
