"""Cut a vertical YouTube Short (9:16, <= 58 s) from a funny moment of a finished episode. No extra TTS, no extra render:
the moment is chosen by the writer (ep['short']: scene, from_line, to_line, hook) and cut from the episode mp4."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FONT = ROOT / "drama_assets" / "fonts" / "Poppins-ExtraBold.ttf"
WM = ROOT / "drama_assets" / "pararel_story_wm.png"


def _global_index(ep: dict, scene: int, line: int) -> int:
    return sum(len(s.get("lines") or []) for s in ep["scenes"][:scene]) + line


def pick_window(ep: dict, marks: dict, max_s: float = 18.0, min_s: float = 12.0):   # Loki v1 audit: Shorts ~15 s
    lines = marks["lines"]
    sh = ep.get("short")
    if sh:
        a = _global_index(ep, sh["scene"], sh["from_line"])
        b = _global_index(ep, sh["scene"], sh["to_line"])
    else:  # fallback: the middle of the dialogue-heaviest scene
        si = max(range(len(ep["scenes"])), key=lambda i: len(ep["scenes"][i].get("lines") or []))
        n = len(ep["scenes"][si].get("lines") or [])
        a = _global_index(ep, si, max(0, n // 2 - 1))
        b = min(len(lines) - 1, a + 3)
    a, b = max(0, min(a, len(lines) - 1)), max(0, min(b, len(lines) - 1))
    t0, t1 = lines[a]["t0"] - 1.0, lines[b]["t1"] + 1.4
    while t1 - t0 > max_s and b > a:
        b -= 1
        t1 = lines[b]["t1"] + 1.4
    while t1 - t0 < min_s and b + 1 < len(lines):
        b += 1
        t1 = lines[b]["t1"] + 1.4
    return max(0.0, t0), min(marks["total"], t1)


def make_short(ep: dict, epnum: int, mp4: Path, marks_path: Path, out: Path, log=print) -> dict:
    marks = json.loads(Path(marks_path).read_text(encoding="utf-8"))
    t0, t1 = pick_window(ep, marks)
    hook = ((ep.get("short") or {}).get("hook") or ep.get("thumb_text") or ep["title"]).upper()
    words = hook.split()
    half = max(1, len(words) // 2) if len(hook) > 20 else len(words)
    hook_txt = " ".join(words[:half]) + ("\n" + " ".join(words[half:]) if half < len(words) else "")
    tdir = out.parent
    (tdir / "short_hook.txt").write_text(hook_txt, encoding="utf-8")
    (tdir / "short_cta.txt").write_text(f"{__import__('drama_series').info()['logo']} EPS. {epnum}\nEpisode lengkap di channel!", encoding="utf-8")
    f = str(FONT)
    vf = ("[0:v]split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:3,eq=brightness=-0.12[bg];"
          "[b]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2+40,"
          f"drawtext=fontfile={f}:textfile={tdir / 'short_hook.txt'}:fontsize=76:fontcolor=0xFFD646:borderw=8:bordercolor=0x261C1E:"
          "line_spacing=14:x=(w-text_w)/2:y=330,"
          f"drawtext=fontfile={f}:textfile={tdir / 'short_cta.txt'}:fontsize=52:fontcolor=white:borderw=6:bordercolor=0x261C1E:"
          "line_spacing=12:x=(w-text_w)/2:y=1440[base]")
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
    return dict(start=round(t0, 2), end=round(t1, 2), duration=round(dur, 1), hook=hook)
