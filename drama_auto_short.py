"""Cut a vertical YouTube Short (9:16, around the requested duration) from a funny moment of a finished episode. No extra TTS, no extra render:
the moment is chosen by the writer (ep['short']: scene, from_line, to_line, hook) and cut from the episode mp4."""
from __future__ import annotations

import json
import subprocess
from PIL import ImageFont
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FONT = ROOT / "drama_assets" / "fonts" / "Poppins-ExtraBold.ttf"
WM = ROOT / "drama_assets" / "pararel_story_wm.png"


def _global_index(ep: dict, scene: int, line: int) -> int:
    return sum(len(s.get("lines") or []) for s in ep["scenes"][:scene]) + line


def pick_window(ep: dict, marks: dict, max_s: float = 63.0, min_s: float = 57.0):
    """Prefer a complete exchange around the chosen hook, leaving the payoff out."""
    lines = marks["lines"]
    if not lines:
        raise ValueError("No dialogue timestamps for Short")
    sh = ep.get("short") or {}
    scenes = ep["scenes"]
    dialogue = [i for i, scene in enumerate(scenes) if scene.get("lines")]
    stop = len(lines)
    if len(dialogue) > 1 and dialogue[-1] == len(scenes) - 1:
        cutoff = _global_index(ep, dialogue[-1], 0)
        if 0 < cutoff < stop and lines[cutoff-1]["t1"] >= min_s:
            stop = cutoff
    si = sh.get("scene", -1)
    if not isinstance(si, int) or not 0 <= si < len(scenes):
        si = max(dialogue[:-1] or dialogue, key=lambda i: len(scenes[i]["lines"])) if dialogue else 0
    anchor = _global_index(ep, si, int(sh.get("from_line", 0)))
    if not 0 <= anchor < stop:
        anchor = stop // 2
    end = min(stop-1, max(anchor, _global_index(ep, si, int(sh.get("to_line", 0)))))
    target = (min_s + max_s) / 2
    choices = []
    for i in range(stop):
        start = max(0., lines[i]["t0"] - .45, lines[i-1]["t1"] if i else 0.)
        for j in range(i, stop):
            finish = min(marks["total"], lines[j]["t1"] + .65,
                         lines[j+1]["t0"] if j+1 < len(lines) else marks["total"])
            dur = finish - start
            if dur > max_s:
                break
            if dur >= min_s:
                gap = max(i-end, anchor-j, 0)
                score = (gap, not i <= anchor <= j, abs(dur-target), abs(j-end))
                choices.append((score,start,finish))
    if not choices:
        raise ValueError(f"No complete dialogue fits the {min_s:g}–{max_s:g}s Short")
    return min(choices)[1:]


def _wrap_hook(hook: str) -> tuple[int, list[str]]:
    """Fit up to three centered rows with room for borders and safe margins."""
    words = hook.split()
    if not words:
        raise ValueError("Empty Short hook")
    for size in range(76, 39, -4):
        font = ImageFont.truetype(str(FONT), size)
        rows = []
        for word in words:
            if rows and font.getlength(rows[-1] + " " + word) <= 864:
                rows[-1] += " " + word
            else:
                rows.append(word)
        if len(rows) <= 3 and all(font.getlength(row) <= 864 for row in rows):
            return size, rows
    raise ValueError("Short hook exceeds the safe three-row frame")


def make_short(ep: dict, epnum: int, mp4: Path, marks_path: Path, out: Path, log=print) -> dict:
    marks = json.loads(Path(marks_path).read_text(encoding="utf-8"))
    t0, t1 = pick_window(ep, marks)
    hook = ((ep.get("short") or {}).get("hook") or ep.get("thumb_text") or ep["title"]).upper()
    tdir = out.parent
    tdir.mkdir(parents=True, exist_ok=True)
    overlays = []
    styles = [(_wrap_hook(hook), 310, 94, "0xFFD646", 8),
              ((52, [f"{__import__('drama_series').info()['logo']} EPS. {epnum}",
                     "Episode lengkap di channel!"]), 1430, 72, "white", 6)]
    for (size, rows), y, step, color, border in styles:
        for row in rows:
            line = tdir / f"short_overlay_{len(overlays)}.txt"
            line.write_text(row, encoding="utf-8")
            overlays.append(f"drawtext=fontfile={FONT}:textfile={line}:expansion=none:"
                            f"fontsize={size}:fontcolor={color}:borderw={border}:"
                            f"bordercolor=0x261C1E:x=(w-text_w)/2:y={y}")
            y += step
    vf = ("[0:v]split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:3,eq=brightness=-0.12[bg];"
          "[b]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2+40,"
          + ",".join(overlays) + "[base]")
    extras = []
    if WM.exists():
        vf += ";[base][1:v]overlay=W-w-36:40[v]"
        extras = ["-i", str(WM)]
    else:
        vf = vf.replace("[base]", "[v]")
    dur = t1 - t0
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{t0:.2f}", "-t", f"{dur:.2f}", "-i", str(mp4), *extras, "-filter_complex", vf,
           "-map", "[v]", "-map", "0:a", "-af", f"afade=t=in:d=0.2,afade=t=out:st={max(0, dur - 0.6):.2f}:d=0.6",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-r", "24",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode or not out.exists():
        raise RuntimeError("short cut failed: " + r.stderr[-300:])
    log(f"  short {out.name}: {t0:.1f}-{t1:.1f}s ({dur:.1f}s) hook={hook!r}")
    return dict(start=round(t0, 2), end=round(t1, 2), duration=round(dur, 1), hook=hook, layout="safe-rows-v1")
