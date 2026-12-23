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


def _climax_score(scene):
    """A candidate must have a specific event, not idle corridor dialogue."""
    steps=list(scene.get("steps") or [])
    for line in scene.get("lines") or []:
        steps+=list(line.get("before") or [])+list(line.get("after") or [])
    score=sum(6 if x.get("do")=="ghost" else 3 if x.get("do")=="run" else 2 if x.get("emo") in ("shock","happy","scared") else 0
              for x in steps if isinstance(x,dict))
    action=" ".join(str(scene.get(k,"")) for k in ("action","card","review_note")).lower()
    speech=" ".join(str(l.get("text","")) for l in scene.get("lines",[])).lower()
    for term in ("jumpscare","tuyul","pocong","kuntilanak","menjerit","kejar","kabur","jatuh","ngesot","tertawa","lawak","komedi","punchline","hentakan","reaksi panik","celetuk"):
        if term in action:score+=3
        if term in speech:score+=1
    return score


def pick_window(ep: dict, marks: dict, max_s: float = 59.0, min_s: float = 8.0):
    """Retain trigger + climax + reaction. Never pad to a minute with idle filler."""
    lines=marks.get("lines",[])
    scenes=ep.get("scenes",[])
    if not lines or not scenes:raise ValueError("No dialogue/scene timestamps")
    actual=marks.get("scenes") or []
    bounds={}
    for x in actual:
        if isinstance(x,dict) and isinstance(x.get("si"),int):
            t0,t1=float(x["t0"]),float(x["t1"])
            if not 0<=t0<t1<=float(marks["total"])+.2:raise ValueError("Invalid scene timestamps")
            bounds[x["si"]]=(t0,t1)
    if len(bounds)!=len(scenes):
        raise ValueError("Exact compiled scene marks required to include full visual payoff")
    sh=ep.get("short") or {}
    si=sh.get("scene")
    authored=isinstance(si,int) and 0<=si<len(scenes)
    if authored:
        ei=sh.get("payoff_scene",si)
        if not isinstance(ei,int) or not si<=ei<len(scenes):raise ValueError("Invalid payoff scene")
        if "payoff_scene" not in sh:
            # If a silent visual climax is directly adjacent to the selected exchange,
            # include it and at least the first reaction rather than using dialogue alone.
            if si>0 and not scenes[si-1].get("lines") and _climax_score(scenes[si-1])>=6:
                si-=1
            elif ei+1<len(scenes) and not scenes[ei+1].get("lines") and _climax_score(scenes[ei+1])>=6:
                ei+=1
                if ei+1<len(scenes) and scenes[ei+1].get("lines"):ei+=1
        if max(_climax_score(scenes[j]) for j in range(si,ei+1))<3:
            authored=False
    if not authored:
        scores=[_climax_score(sc) for sc in scenes]
        si=max(range(len(scores)),key=lambda i:scores[i])
        if scores[si]<3:raise ValueError("No clearly marked scary/funny climax; hold Short")
        ei=si
        if not scenes[si].get("lines") and si>0:si-=1
        if ei+1<len(scenes) and scenes[ei+1].get("lines"):ei+=1
    start=bounds[si][0]
    finish=bounds[ei][1]
    # Honour explicitly nominated lines only when that scene is not the silent climax.
    if authored and si==sh.get("scene") and scenes[si].get("lines"):
        n=int(sh.get("from_line",0))
        if not 0<=n<len(scenes[si]["lines"]):raise ValueError("Invalid Short start line")
        start=max(start,lines[_global_index(ep,si,n)]["t0"]-.35)
    if scenes[ei].get("lines"):
        endline=int(sh.get("payoff_line",sh.get("to_line",0))) if authored and (ei==sh.get("payoff_scene") or ei==sh.get("scene")) else 0
        if not 0<=endline<len(scenes[ei]["lines"]):raise ValueError("Invalid payoff line")
        j=_global_index(ep,ei,endline)
        stop=lines[j]["t1"]
        # Keep the complete reaction and any silent action after it, until the following line or scene end.
        finish=min(bounds[ei][1],lines[j+1]["t0"] if j+1<len(lines) else bounds[ei][1],stop+1.1)
        if sh.get("include_scene_end") is True and authored:finish=bounds[ei][1]
    if not min_s<=finish-start<=max_s:raise ValueError(f"Complete trigger/climax/reaction does not fit {min_s:g}–{max_s:g}s; hold Short")
    return start,finish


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
                     "Episode 22 segera tayang!" if (ep.get("short") or {}).get("teaser") else "Episode lengkap di channel!"]), 1430, 72, "white", 6)]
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
    return dict(start=round(t0, 2), end=round(t1, 2), duration=round(dur, 1), hook=hook, layout="safe-rows-v1",selection="complete-climax-reaction-v2")

