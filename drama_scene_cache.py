"""Exact visual-only scene reuse. Trusted private local cache, never a QA receipt.

Frame indices remain absolute because elapsed time drives blink, footstep and
ambient animation. Changed timings/renderer/assets invalidate affected keys.
Never deserialize a cache-supplied object. Every hit checks the byte checksum,
codec/geometry/duration and a complete decode before reuse. Audio is rebuilt
and the caller's existing whole-episode gates remain mandatory.
"""
from __future__ import annotations
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import pickle
import platform
import shutil
import subprocess
import tempfile

SCHEMA = "visual-scene-v1"
CODEC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-pix_fmt", "yuv420p", "-threads", "2", "-bf", "0", "-g", "240",
         "-sc_threshold", "0"]

def file_hash(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda: f.read(1024*1024), b""):
            h.update(b)
    return h.hexdigest()

def digest(obj):
    # The bytes are only hashed, never deserialized. Any unsupported state
    # raises and falls back to the full renderer instead of guessing.
    return hashlib.sha256(pickle.dumps(obj, protocol=4)).hexdigest()

def dependency_fingerprint(repo, runtime):
    repo = Path(repo)
    paths = set(repo.glob("drama_*.py")) | set(repo.glob("drama_*.json"))
    # Include active post-overlay engine, fonts, character/vehicle art, ambient
    # library and visual config. Exclude generated episode sources (their exact
    # compiled scene is hashed) and unrelated archived voice/music bytes.
    for dn in ("assets", "drama_assets", "fonts", "drama_ambient_lib", "drama_auto/world", "tools"):
        root = repo/dn
        for p in root.rglob("*"):
            if any(part in {"audio","music","sfx","score","auditions_backup"} for part in p.relative_to(root).parts):
                continue
            if p.is_file() and p.suffix.lower() not in {".wav",".mp3",".ogg",".flac",".m4a",".aac",".mp4",".pyc"}:
                paths.add(p)
    for name in ("drama_auto/cast_looks.json","drama_auto/roster.json","drama_auto/config.json"):
        p = repo/name
        if p.is_file():
            paths.add(p)
    h = hashlib.sha256()
    for path in sorted(paths):
        if path.is_symlink(): raise ValueError("Unresolved renderer dependency symlink")
        h.update(path.relative_to(repo).as_posix().encode()+b"\0")
        h.update(file_hash(path).encode()+b"\0")
    versions = tuple((p,importlib.metadata.version(p)) for p in ("numpy","Pillow"))
    ffmpeg = subprocess.check_output(["ffmpeg","-version"],stderr=subprocess.DEVNULL)
    from PIL import features
    pillow_build=tuple((f,features.version(f)) for f in features.get_supported())
    return digest((SCHEMA,h.hexdigest(),runtime,versions,pillow_build,platform.python_version(),
                   platform.machine(),platform.system(),ffmpeg,CODEC))

def frame_groups(scenes, f0, f1, fps):
    if not scenes or f0 < 0 or f1 <= f0 or fps <= 0:
        raise ValueError("Invalid frame range")
    # Same first-match/fallback semantics as drama_yt.scene_at, including
    # boundaries that fall between frames and legitimate zero-duration cards.
    prev=None; start=f0
    for n in range(f0,f1):
        t=n/fps
        idx=next((i for i,s in enumerate(scenes) if s["t0"]<=t<s["t1"]),len(scenes)-1)
        if prev is not None and idx!=prev:
            yield prev,start,n
            start=n
        prev=idx
    yield prev,start,f1

def scene_key(epc, index, start, end, width, height, fps, dependencies):
    # render_frame draws the wipe for any qualifying transition in the
    # +/- .22 second window, including while rendering the previous scene.
    wipes=[]
    for a,b in zip(epc["scenes"],epc["scenes"][1:]):
        if (a["kind"]==b["kind"]=="scene" and not a.get("hard_cut")
            and not a.get("flashlight_only") and not b.get("flashlight_only")
            and b["t0"]+.22>=start/fps and b["t0"]-.22<=(end-1)/fps):
            wipes.append(b["t0"])
    return digest((SCHEMA,dependencies,width,height,fps,index,start,end,
                   epc["scenes"][index],epc.get("meta"),tuple(wipes)))

def _probe(path):
    raw=subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams",
         "-of","json",str(path)],stderr=subprocess.STDOUT)
    return json.loads(raw)["streams"]

def validate_clip(path,width,height,fps,frames):
    """Full decode and exact frame count, no audio side stream."""
    streams=_probe(path)
    if len(streams)!=1: raise ValueError("Expected silent single video stream")
    s=streams[0]
    if (s.get("codec_name")!="h264" or s.get("width")!=width or s.get("height")!=height
        or s.get("pix_fmt")!="yuv420p" or int(s.get("nb_read_frames","-1"))!=frames):
        raise ValueError("Clip stream geometry/count mismatch")
    from fractions import Fraction
    if Fraction(s["avg_frame_rate"]) != Fraction(fps) or abs(float(s["duration"])-frames/fps)>1/fps:
        raise ValueError("Clip frame rate/duration mismatch")
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(path),"-map","0:v:0","-f","null","-"],
                   check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)

def _write_clip(path, start,end,width,height,fps,renderer,executor):
    cmd=["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{width}x{height}",
         "-r",str(fps),"-i","-","-an",*CODEC,str(path)]
    ff=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=subprocess.DEVNULL)
    try:
        output=(executor.map(renderer,range(start,end),chunksize=10) if executor else map(renderer,range(start,end)))
        for buf in output:
            if len(buf)!=width*height*3: raise RuntimeError("Bad renderer frame size")
            ff.stdin.write(buf)
        ff.stdin.close()
        if ff.wait()!=0: raise RuntimeError("Scene FFmpeg failed")
    finally:
        if ff.poll() is None:
            ff.kill(); ff.wait()
        if ff.stdin and not ff.stdin.closed: ff.stdin.close()

def render_visual(epc, dst, f0, f1, width,height,fps,renderer,executor, repo,cache_dir, runtime,log=print):
    """Cache only visual content; file path must be a trusted private directory."""
    root=Path(cache_dir).resolve()
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    deps=dependency_fingerprint(repo,runtime)
    paths=[]; hits=misses=0
    # No write to source tree/state, no public uploads. Unique workdir prevents
    # concurrency collisions; only validated immutable named clips are published.
    with tempfile.TemporaryDirectory(prefix="visual-",dir=root) as tmp:
        tmp=Path(tmp)
        for idx,start,end in frame_groups(epc["scenes"],f0,f1,fps):
            key=scene_key(epc,idx,start,end,width,height,fps,deps)
            clip=root/(key+".mp4"); manifest=root/(key+".json")
            expected={"schema":SCHEMA,"key":key,"frames":end-start,"width":width,"height":height,"fps":fps}
            local=tmp/(key+".mp4")
            try:
                if clip.is_symlink() or manifest.is_symlink(): raise ValueError("Cache symlink")
                declared=json.loads(manifest.read_text())
                # Copy once to eliminate validation/use races on cache files.
                shutil.copyfile(clip,local)
                if declared != {**expected,"sha256":file_hash(local)}: raise ValueError("Cache checksum/key mismatch")
                validate_clip(local,width,height,fps,end-start)
                hits+=1
                log(f"scene-cache HIT {idx} frames={end-start}")
            except (OSError,ValueError,KeyError,subprocess.SubprocessError):
                local.unlink(missing_ok=True)
                _write_clip(local,start,end,width,height,fps,renderer,executor)
                validate_clip(local,width,height,fps,end-start)
                metadata={**expected,"sha256":file_hash(local)}
                # Atomic replacement; manifest written last. A crash or race
                # produces a miss, never an unchecked hit.
                publish_clip=tmp/(key+".publish.mp4"); shutil.copyfile(local,publish_clip)
                publish_manifest=tmp/(key+".publish.json"); publish_manifest.write_text(json.dumps(metadata))
                os.replace(publish_clip,clip); os.replace(publish_manifest,manifest)
                misses+=1
                log(f"scene-cache MISS {idx} frames={end-start}")
            paths.append(local)
        # Concatenate independently encoded, identical-format silent clips.
        # Duration directives avoid fractional-second MP4 container rounding
        # accumulating at scene boundaries. Full decode and f1-f0 check follows.
        seq=tmp/"concat.txt"
        lengths=[end-start for _,start,end in frame_groups(epc["scenes"],f0,f1,fps)]
        seq.write_text("".join(f"file '{p.name}'\nduration {n/fps:.12f}\n" for p,n in zip(paths,lengths)))
        output=tmp/"complete.mp4"
        subprocess.run(["ffmpeg","-y","-v","error","-f","concat","-safe","1","-i",str(seq),
                        "-c","copy","-movflags","+faststart",str(output)],check=True,stderr=subprocess.PIPE)
        validate_clip(output,width,height,fps,f1-f0)
        # Validate monotonic stream timestamps on the actual stitched file.
        # A single frame discontinuity is unacceptable even if counts match.
        stamps=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
            "-show_frames","-show_entries","frame=best_effort_timestamp_time","-of","json",str(output)]))["frames"]
        if len(stamps)!=f1-f0 or any(abs(float(v["best_effort_timestamp_time"])-i/fps)>0.002 for i,v in enumerate(stamps)):
            raise ValueError("Stitched clip timestamp mismatch")
        shutil.copyfile(output,dst)
    return {"hits":hits,"misses":misses,"frames":f1-f0}
