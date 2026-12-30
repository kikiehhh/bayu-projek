#!/usr/bin/env python3
"""Drama channel (name TBD): original Indonesian 2D comedy-drama episodes.

Separate module from horror_yt.py (Pararel Story) and the Rosa
pipelines. It never reads/writes any YouTube/TikTok/Meta tokens and has NO
upload code yet: the channel is undecided. Output is a local MP4.

  python drama_yt.py --out /workspace/drama_sample.mp4 --stills /workspace

Visual rig: drama_rig.py (characters), drama_sets.py (backgrounds).
Voices: free edge-tts (id-ID / jv-ID / su-ID neural voices, distinct pitch and
rate per character, no cloning). Music: CC0 FreePD tracks in drama_assets/music.
SFX: synthesised unless an explicitly attributed field recording is used.
"""
from __future__ import annotations

import argparse
import json
import asyncio
import hashlib
import math
import os
import random
import subprocess
import sys
import wave
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageEnhance

import drama_rig as R
import drama_sets as SETS
import drama_sets_extra as SETS_X
import drama_voice as V

BASE = Path(__file__).resolve().parent
ASSETS = BASE / "drama_assets"
CACHE = BASE / "drama_cache"
import drama_fx_extra as FXX  # noqa: E402  (BT-40 angkot / live HUD / music cues)
import drama_ambient_spawn as AMB  # noqa: E402  (BT-55 flora/fauna under the characters)
FONT_T = ASSETS / "fonts" / "LuckiestGuy-Regular.ttf"
FONT_B = ASSETS / "fonts" / "Poppins-ExtraBold.ttf"
FONT_M = ASSETS / "fonts" / "Poppins-Bold.ttf"

W, H, FPS = 1920, 1080, 24
SR = 44100
FLOOR = 1000.0
PPU = 6.4  # world px per rig unit (character ~640 px tall in a wide shot)
PLATE_SCALE = 2.0
NARRATOR_VOICE = ("id-ID-ArdiNeural", "-2Hz", "+4%")
NAME_COL = {"harjo": (156, 84, 44), "ningsih": (36, 140, 142), "bayu": (220, 160, 20),
            "ujang": (236, 116, 36), "dewi": (96, 168, 98), "narrator": (90, 90, 110),
            "darmi": (124, 34, 60), "karto": (112, 72, 50),
            "udin": (226, 110, 30), "suzuki": (30, 140, 70), "kunti": (120, 20, 40),
            "iqbal": (40, 150, 220), "nicol": (40, 160, 130), "tari": (190, 90, 60), "suster_ngesot": (150, 20, 30), "hantu_dokter": (90, 110, 130)}
VOICE_ENGINE = "edge"  # set from the episode module (VOICE_ENGINE = "gemini" for v3)


def log(*a):
    print("[drama]", *a, flush=True)


# ------------------------------------------------------------------ TTS

def _run(cmd, **kw):
    return subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, **kw)


def voice_base(cid):
    return NARRATOR_VOICE if cid == "narrator" else R.CAST[cid]["voice"]


MISSING_LINES = []


def _gemini_line(text, cid):
    """Pre-generated Gemini line (drama_v3_gen_audio.py), resampled to SR. None if missing."""
    import drama_v3_tts as G
    p = G.line_path(cid, text)
    if os.environ.get("DRAMA_VOICE_LOCKED") == "1":
        # The coordinator checked the exact per-line register. Independently
        # recheck the actual bytes/role/style here; no working-cache fallback.
        import drama_voice_identity as VI
        approved = VI.approved_profile(cid) or {}
        voice, persona = approved.get("voice"), approved.get("voice_style")
        if not any(VI.matches(p, VI.identity(cid, voice, persona, text, delivery))
                   for delivery in ("normal", "whisper")):
            return None
    if not p.exists():  # fall back to the archived copies committed with the episode
        import glob
        hits = glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "drama_assets", "v3", "audio", "*", p.name))
        if not hits:
            return None
        p = Path(hits[0])
    x = G._read(p)
    n = int(len(x) * SR / G.SR_G)
    y = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    # gentle level match: RMS of voiced part to about -19 dBFS, peaks kept below -2 dBFS
    v = y[np.abs(y) > 0.02]
    rms = float(np.sqrt(np.mean(v ** 2))) if len(v) else 0.1
    y *= min(0.112 / max(rms, 1e-4), 0.79 / max(1e-4, float(np.max(np.abs(y)))))
    return y


def tts(text, cid, expr="normal", whisper=False):
    if os.environ.get("DRAMA_VOICE_LOCKED") == "1" and cid != "narrator" and VOICE_ENGINE != "gemini":
        raise ValueError("Locked episode rendering requires Gemini character voices")
    if VOICE_ENGINE == "gemini" and cid != "narrator":
        y = _gemini_line(text, cid)
        if y is not None:
            return y
        MISSING_LINES.append((cid, text))
        log(f"MISSING gemini line for {cid}: {text!r} -> 1 s placeholder silence")
        return np.zeros(int(SR * 1.0), np.float32)
    # Owner rule (2026-11-28): the series only ever uses the approved Gemini per-character voices.
    # No Edge / robotic fallback; legacy V2 renders must opt in explicitly with DRAMA_ALLOW_EDGE=1.
    if os.environ.get("DRAMA_ALLOW_EDGE") != "1":
        raise SystemExit(f"refusing non-Gemini voice for {cid!r}: Edge/robotic TTS is disabled in the drama pipeline")
    sm, _ = V.line_audio(text, voice_base(cid), expr, whisper, CACHE / "tts2")
    return sm


def envelope(samples):
    """Mouth-open envelope at FPS (fast attack, slower release, light blur)."""
    hop = SR // FPS
    n = max(1, len(samples) // hop)
    rms = np.array([np.sqrt(np.mean(samples[i * hop:(i + 1) * hop] ** 2) + 1e-9) for i in range(n)])
    peak = np.percentile(rms, 92) + 1e-6
    e = np.clip(rms / peak, 0, 1.2)
    out = np.zeros_like(e)
    acc = 0.0
    for i, v in enumerate(e):
        acc = v if v > acc else acc * 0.62 + v * 0.38
        out[i] = acc
    k = np.array([0.25, 0.5, 0.25])
    return np.convolve(out, k, mode="same")


def emphasis_peaks(env, t0):
    """Times of stressed syllables (local maxima of the envelope)."""
    sm = np.convolve(env, np.ones(5) / 5, mode="same")
    peaks, last = [], -1.0
    for i in range(2, len(sm) - 2):
        if sm[i] >= 0.72 and sm[i] == max(sm[i - 2:i + 3]):
            tp = t0 + i / FPS
            if tp - last >= 0.32:
                peaks.append(tp)
                last = tp
    return peaks


# ------------------------------------------------------------------ easing

def ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def ease_io_cubic(u):
    u = max(0.0, min(1.0, u))
    return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def ease_io_back(u, c=1.25):
    """Anticipation (small wind-up) + overshoot/settle (follow-through)."""
    u = max(0.0, min(1.0, u))
    c2 = c * 1.525
    if u < 0.5:
        return ((2 * u) ** 2 * ((c2 + 1) * 2 * u - c2)) / 2
    return ((2 * u - 2) ** 2 * ((c2 + 1) * (u * 2 - 2) + c2) + 2) / 2


def ease_out_back(u, c=1.6):
    u = max(0.0, min(1.0, u))
    return 1 + (c + 1) * (u - 1) ** 3 + c * (u - 1) ** 2


def noise1(t, seed=0.0):
    """Cheap smooth noise in [-1, 1] (sum of incommensurate sines)."""
    return (math.sin(t * 1.31 + seed) * 0.5 + math.sin(t * 2.17 + seed * 1.7) * 0.3
            + math.sin(t * 3.73 + seed * 2.3) * 0.2)


# ------------------------------------------------------------------ timeline

class Track:
    """Keyframes: value holds until the next key."""

    def __init__(self, v0):
        self.keys = [(-1e9, v0)]

    def set(self, t, v):
        self.keys.append((t, v))
        self.keys.sort(key=lambda kv: kv[0])

    def index(self, t):
        j = 0
        for i, (tk, _) in enumerate(self.keys):
            if tk <= t:
                j = i
            else:
                break
        return j

    def at(self, t):
        return self.keys[self.index(t)][1]

    def last_change(self, t):
        j = self.index(t)
        return self.keys[j][0], (self.keys[j - 1][1] if j > 0 else self.keys[0][1]), self.keys[j][1]


ROOM = {"kamar": "indoor", "ruang_tamu": "indoor", "warung": "outdoor", "jalan": "outdoor", "kos_teras": "outdoor", "gudang": "indoor"}
ROOM.update(SETS_X.ROOMS)


def _gap_after(text, o, same_next=False):
    if "gap" in o:
        return o["gap"]
    t = text.rstrip()
    g = 0.24
    if t.endswith("?!") or t.endswith("!"):
        g = 0.17
    elif t.endswith("?"):
        g = 0.3
    elif t.endswith(("...", "…")):
        g = 0.42
    return g + random.Random(text).uniform(-0.04, 0.05)


def walk_profile(u, dur):
    """Normalised distance along a walk with eased start/stop (trapezoid speed)."""
    a = min(0.38, 0.32 / max(dur, 0.1))
    u = max(0.0, min(1.0, u))
    vmax = 1 / (1 - a)
    if u < a:
        return vmax * u * u / (2 * a)
    if u < 1 - a:
        return vmax * (u - a / 2)
    return 1 - vmax * (1 - u) ** 2 / (2 * a)


def _bayu24_pair_route(sc):
    """Unclamped authored travel in a fixed west strip. Pair camera follows world midpoint.
    Local actor displacement is the complete physical distance; do not also pan the offset.
    """
    from drama_master_world import validate_scene
    w=validate_scene(sc)
    n=sc.get("source_scene")
    if n not in range(1,8) or w.get("map")!="hospital" or w.get("location")!="west_chase" or set(sc.get("actors",{}))!={"bayu","suzuki"}:
        raise ValueError("Invalid Bayu24 paired route")
    if not sc.get("arc_blackout"):
        raise ValueError("Bayu24 paired route requires blackout")
    start={c:float(a["x"]) for c,a in sc["actors"].items()}
    if start!={"bayu":880., "suzuki":1260.}:
        raise ValueError("Bayu24 paired route staging discontinuity")
    runs=[b for b in sc["beats"] if b[0] in ("walk","run")]
    if n==4:
        if runs or "end_offset" in w:
            raise ValueError("Bayu24 hide must be stationary")
        return sc
    dx=float(w.get("end_offset",w["offset"]))-float(w["offset"])
    if dx!=(-1600. if n<4 else 1600.) or w.get("follow")!="bayu":
        raise ValueError("Bayu24 paired route distance or direction mismatch")
    if (len(runs)!=2 or {b[1] for b in runs}!=set(start)
        or any(b[0]!="run" or len(b)!=5 or b[3]!=3 or b[4] is not False
               or (float(b[2])-start[b[1]])*dx<=0 for b in runs)):
        raise ValueError("Bayu24 physical paired run is missing")
    return dict(sc,world={k:v for k,v in w.items() if k not in ("end_offset","follow")},
                beats=[(b[0],b[1],start[b[1]]+dx,b[3],b[4]) if b[0]=="run" else b for b in sc["beats"]])


_RESCUE_RETURN_POS={"nicol":500,"udin":830,"iqbal":1160,"ara_hantu":1490}
_RESCUE_REUNION_POS={"bayu":250,"suzuki":575,"nicol":900,"udin":1230,"iqbal":1560,"ara_hantu":1890}

def _rescue_route_contract(sc, epid, n, compiled=False):
    from drama_master_world import validate_scene
    returning=sc.get("rescue_return_route") is True
    reunion=sc.get("rescue_reunion_route") is True
    if epid!="ep26" or returning==reunion or n!=(12 if returning else 13):
        raise ValueError("Unreviewed rescue route marker")
    pos=_RESCUE_RETURN_POS if returning else _RESCUE_REUNION_POS
    w=validate_scene(sc)
    expected=dict(map="hospital",location="morgue_approach",offset=3600,end_offset=100,follow="nicol") if returning else dict(map="hospital",location="morgue_approach",offset=100,transition="crosscut")
    if w!=expected or not sc.get("arc_blackout"):
        raise ValueError("Rescue route master mismatch")
    if compiled:
        actual={c:a["x"] for c,a in sc["actors"].items()}
        runs=[b for b in sc["beats"] if b[0] in ("run","walk")]
        if returning:
            if len(runs)!=len(pos) or {b[1] for b in runs}!=set(pos) or any(tuple(b)!=("run",b[1],pos[b[1]]-3100.,8.,False) for b in runs):
                raise ValueError("Expected continuous physical rescue run")
        elif runs:
            raise ValueError("Reunion must remain at authored position")
    else:
        actual=sc.get("pos")
        if list(sc.get("cast",[]))!=list(pos) or sc.get("required_visible_count")!=len(pos):
            raise ValueError("Rescue formation mismatch")
        if returning:
            want={"do":"run","who":"nicol","with":["udin","iqbal","ara_hantu"],"direction":"left","distance":3100,"dur":8.,"emo":"scared","sfx":"run_steps"}
            if sc["lines"][-1].get("after")!=[want]:
                raise ValueError("Rescue source walk mismatch")
    if actual!=pos:raise ValueError("Rescue formation position mismatch")
    return w

def _rescue_return_source_contract(sc,epid,n):
    return _rescue_route_contract(sc,epid,n)

_REAR_GROUP_POS={"bayu":250,"suzuki":534,"nicol":818,"iqbal":1102,"udin":1386,"ara_hantu":1670}

def _rear_group_source_contract(sc,epid,n,compiled=False):
    from drama_master_world import validate_scene
    if epid!="ep26" or n not in (14,15,17) or not sc.get("arc_blackout"):
        raise ValueError("Unreviewed rear service group")
    w=validate_scene(sc)
    want=dict(map="hospital",location="rear_service_exit",offset=1100,end_offset=3400,follow="nicol") if n==14 else dict(map="hospital",location="rear_service_exit",offset=3400)
    if n==17:want["transition"]="crosscut"
    if w!=want:raise ValueError("Rear service map/offset mismatch")
    if compiled:
        pos={c:a["x"] for c,a in sc["actors"].items()}
        runs=[tuple(b) for b in sc["beats"] if b[0] in ("run","walk")]
        expected=[("run",c,x+d,3.,False) for d in (1400.,2300.) for c,x in _REAR_GROUP_POS.items()] if n==14 else []
        if runs!=expected:raise ValueError("Rear service physical motion mismatch")
    else:
        pos=sc.get("pos")
        if list(sc.get("cast",[]))!=list(_REAR_GROUP_POS) or sc.get("required_visible_count")!=6:
            raise ValueError("Rear service group roster mismatch")
        if n==14:
            expected=[dict(do="run",who="nicol",direction="right",distance=d,dur=3,emo="scared",sfx="run_steps",**{"with":["bayu","suzuki","iqbal","udin","ara_hantu"]}) for d in (1400,900)]
            if sc.get("steps")!=expected:raise ValueError("Rear route authored movement mismatch")
    if pos!=_REAR_GROUP_POS:raise ValueError("Rear route formation mismatch")
    return w

# The existing Nicol8 morgue prop is a small silver V with the same
# three-point silhouette and hand attachment. Only show it in the dialogue
# beat identifying it; no lock manipulation or instructional close-up.
_REAR_PINSET_LINE = "Untung pinset yang tadi masih gue bawa, Bal. Mundur sedikit, ya."

def _rear_pinset_amount(S,t):
    if not (S.get("rear_group_route") is True and S.get("source_scene")==15):
        return 0.
    for start,end,cid,text,*_ in S.get("subs",()):
        if cid=="nicol" and text==_REAR_PINSET_LINE and start<=t<end:
            return max(0.,min(1.,(t-start)/.30,(end-t)/.30))
    return 0.

def _rear_pinset_pose(S,t,cid,st):
    amount=_rear_pinset_amount(S,t) if cid=="nicol" else 0.
    if amount<=0:return st
    old=st["hands"][1]
    target=(-18.,-45.)
    hold=tuple(x+(y-x)*amount for x,y in zip(old,target))
    return dict(st,hands=(st["hands"][0],hold),
                arm_front=(st["arm_front"][0],True),
                arm_free=(st["arm_free"][0],False),
                hand_kind=(st["hand_kind"][0],"fist"))

def _draw_rear_pinset(fr,S,t,anchors,zoom):
    if _rear_pinset_amount(S,t)<.65:return False
    if "hand_l" not in anchors.get("nicol",{}):
        raise ValueError("Nicol pinset requires the actual left-hand anchor")
    hx,hy=anchors["nicol"]["hand_l"]
    # Nicola's original prop was 20 x 23 pixels at reference scale 5.35;
    # scale with this scene's actual actor zoom, not screen coordinates.
    k=PPU*zoom*actor_scale(S,"nicol",t)/5.35
    pts=[(round(hx+dx*k),round(hy+dy*k)) for dx,dy in ((-10,4),(0,-19),(10,4))]
    ImageDraw.Draw(fr).line(pts,fill="#c6cfd1",width=max(1,round(5*k)))
    return True

def _rear_group_beats(pos):
    if pos!=_REAR_GROUP_POS:raise ValueError("Rear route formation mismatch")
    beats=[("set",c,{"expr":"scared"}) for c in pos]
    for d in (1400.,2300.):
        beats.extend(("run",c,x+d,3.,False) for c,x in pos.items())
        beats.extend([("sfx","run_steps"),("wait",3.)])
    return beats

def _rescue_corridor_camera(S):
    return S.get("rescue_return_route") or S.get("rescue_reunion_route") or S.get("rear_group_route")

_REAR_CUTAWAY_POS={"hantu_dokter":1050,"suster_ngesot":730}
_REAR_CUTAWAY_Y={"hantu_dokter":934,"suster_ngesot":934-21*PPU*.72}
_REAR_CUTAWAY_MOTION={"doctor":"right_slow_drag","nurse":"right_slow","pocong":"stationary"}

def _rear_external_torch_contract(sc,epid,n,compiled=False):
    from drama_master_world import validate_scene
    if (epid!="ep26" or n!=16 or not sc.get("arc_blackout")
            or sc.get("external_torch")!={"origin":"right","direction":"left"}
            or sc.get("ghost_motion")!=_REAR_CUTAWAY_MOTION
            or validate_scene(sc)!={"map":"hospital","location":"rear_service_exit","offset":1500,"transition":"crosscut"}
            or set(sc["actors"] if compiled else sc.get("cast",[]))!={"hantu_dokter","suster_ngesot"}
            or sc.get("outage_lights")):
        raise ValueError("Invalid rear cutaway external light")
    if compiled:
        if any(a.get("x")!=_REAR_CUTAWAY_POS[c] or a.get("scale")!=.72 or a.get("y")!=_REAR_CUTAWAY_Y[c]
               for c,a in sc["actors"].items()):
            raise ValueError("Rear cutaway formation mismatch")
        if any(b[0] in ("walk","run") for b in sc["beats"]):
            raise ValueError("Rear cutaway motion must use the complete dialogue window")
    return True

def _rear_cutaway_motion(S):
    # The actual compiled dialogue duration drives this continuous slow move.
    # No shortened lines or fixed FX countdown. Same planted world floor.
    start=S["t0"]
    end=S["t1"]
    distance=min(270.,max(0.,end-start)*42.)
    for cid,x in _REAR_CUTAWAY_POS.items():
        S["walks"][cid]=[(start,end,x,x+distance)]

def _rear_drag_contact(S,t,cid,cam):
    """One moving grip, in world coordinates, between the two visible ghosts."""
    cx,cy,z=cam
    offset=actor_x(S,"suster_ngesot",t)-_REAR_CUTAWAY_POS["suster_ngesot"]
    # Adjacent clenched hands, not overlapping body sprites.
    x=900.+offset+(6. if cid=="hantu_dokter" else -6.)
    y=690.
    return (1 if cid=="hantu_dokter" else 0,(x-cx)*z+W/2,(y-cy)*z+H/2)

def _rear_cutaway_pocong(layer,S,t,cam):
    from drama_rescue_art import costumed_spirit
    cx,cy,z=cam
    v,active=speaking_level(S,"pocong_voice",t)
    costumed_spirit(layer,"pocong_merah",(330-cx)*z+W/2,(934-cy)*z+H/2,
                    PPU*z*.72,t-S["t0"],1.,direction=1,
                    authored_size=1.1,voice_mouth=mouth_level(v) if active else 0)

def compile_episode(ep):
    import drama_soundscape as H
    ch = AMB.channel_id(series=EPMETA.get("series"), logo=EPMETA.get("logo"))
    scenes, speech, sfx, cues = [], [], [], []
    t = 0.0
    udin_missing_left_shoe = False
    # Exact review-only Bayu24 lure; ordinary episode cues retain scene-local behavior.
    bayu24_lure = (EPMETA.get("epid") or os.environ.get("DRAMA_AMBIENT_EPID")) == "ep26"
    lure_start = None
    lure_stop = None
    for si, sc in enumerate(ep):
        if sc.get("bait_pair_world") is True:
            if not bayu24_lure: raise ValueError("Bayu24 world route marker outside ep26")
            sc=_bayu24_pair_route(sc)
        if _rescue_corridor_camera(sc):
            check=_rear_group_source_contract if sc.get("rear_group_route") else _rescue_route_contract
            w=check(sc,EPMETA.get("epid") or os.environ.get("DRAMA_AMBIENT_EPID"),sc.get("source_scene"),compiled=True)
            sc=dict(sc,world={k:v for k,v in w.items() if k not in ("end_offset","follow")})
        for key in ("rescue_shoe_outside","udin_missing_left_shoe"):
            if key in sc and type(sc[key]) is not bool:
                raise ValueError("Rescue shoe continuity flags must be boolean")
        if sc.get("rescue_shoe_outside") and sc["bg"] not in ("loker_rs","loker_rs_open"):
            raise ValueError("Loose left shoe is only allowed beside the rescue locker")
        udin_missing_left_shoe |= sc.get("udin_missing_left_shoe",False)
        kind = sc.get("kind", "scene")
        S = dict(idx=si, kind=kind, bg=sc["bg"], t0=t, music=sc.get("music"), hard_cut=bool(sc.get("hard_cut")), actors={}, props={},
                 cams=[], fx=[], walks={}, runs={}, subs=[], speaking=[], peaks={}, blinks={}, ride=sc.get("ride"),
                 face_scary=bool(sc.get("face_scary")), sound_context=sc.get("sound_context"),
                 rescue_shoe_outside=sc.get("rescue_shoe_outside",False))
        if sc.get("world"):
            from drama_master_world import validate_scene
            S["world"]=validate_scene(sc)
        if sc.get("ara_without_doll"): S["ara_without_doll"]=True
        if bayu24_lure and "ara_hantu" in sc.get("actors",{}): S["bayu24_ara"]=True
        # The full renderer already receives the exact episode ID via its normal entrypoint.
        if sc.get("arc_blackout") and (EPMETA.get("epid") or os.environ.get("DRAMA_AMBIENT_EPID")) == "ep25":
            S["horror_v8_visuals"]=True
        if sc.get("rescue_doll_outside"): S["rescue_doll_outside"]=True
        if sc.get("rescue_doll_transfer") is True:
            if not (bayu24_lure and sc.get("source_scene")==11 and sc["bg"]=="loker_rs_open"
                    and sc.get("ara_without_doll") and sc.get("rescue_doll_outside")
                    and set(sc["actors"])=={"iqbal","nicol","udin","ara_hantu"}):
                raise ValueError("Invalid compiled Bayu24 doll handoff")
            S["rescue_doll_transfer"]=True
        if sc.get("rescue_reveal_udin"): S["rescue_reveal_udin"]=True
        if "external_torch" in sc:
            _rear_external_torch_contract(sc,EPMETA.get("epid") or os.environ.get("DRAMA_AMBIENT_EPID"),sc.get("source_scene"),compiled=True)
            S["external_torch"]=dict(sc["external_torch"])
            S["ghost_motion"]=dict(sc["ghost_motion"])
        if sc.get("arc_blackout"): S["arc_blackout"] = True
        if sc.get("flashlight_only"):
            S["flashlight_only"] = True
        if sc.get("outage_lights"):
            S["outage_lights"] = sc["outage_lights"]
            S["fx"].extend(dict(kind="flashlight_on", target=who, t0=t, t1=t + 0.1, p={"device": device})
                           for who, device in sc["outage_lights"].items())
        if sc.get("iqbal_wide_torch"):
            S["iqbal_wide_torch"] = True
        if sc.get("rail_camera"):
            S["rail_camera"] = sc["rail_camera"]
        if sc.get("side_hall"):
            S["side_hall"]=sc["side_hall"]
        if type(sc.get("source_scene")) is int:
            S["source_scene"] = sc["source_scene"]
        if sc.get("hospital_follow_group"): S["hospital_follow_group"]=True
        if sc.get("bait_pair_world") is True: S["bait_pair_world"]=True
        for k in ("rescue_return_route","rescue_reunion_route","rear_group_route"):
            if sc.get(k) is True:S[k]=True
        if bayu24_lure and sc.get("source_scene") in range(5) and sc.get("bait_phone_carry") is True:
            S["bait_phone_carry"] = True
        if bayu24_lure and sc.get("source_scene") == 4 and sc.get("bait_lights_off_at_stop") is True:
            S["bait_lights_off_at_stop"] = True
        if sc.get("hide_all_torches"): S["hide_all_torches"]=True
        room = ROOM.get(sc["bg"], "indoor")
        if kind == "title":
            S["t1"] = t + sc["dur"]
            sfx += [(t + 0.15, "whoosh"), (t + 0.55, "pop"), (t + 1.1, "pop")]
            t = S["t1"]
            scenes.append(S)
            continue
        S["grade"] = sc.get("grade")
        if kind == "card":
            S["text"] = sc["text"]
            S["style"] = sc.get("style") or ""
            S["t1"] = t + sc["dur"]
            if sc.get("sfx"):
                sfx.append((t + 0.1, sc["sfx"]))
            sfx.append((t + 0.05, "whoosh"))
            t = S["t1"]
            scenes.append(S)
            continue
        if kind == "end" and not sc.get("narration"):
            S["t1"] = t + sc.get("dur", 5.0)
            sfx += [(t + 0.2, "whoosh"), (t + 0.7, "pop"), (t + 1.0, "pop")]
            t = S["t1"]
            scenes.append(S)
            continue
        if kind == "end":
            sm = tts(sc["narration"], "narrator", "happy")
            dur = len(sm) / SR
            speech.append(dict(t0=t + 0.6, t1=t + 0.6 + dur, cid="narrator", sm=sm, room="dry", off=True))
            S["subs"].append((t + 0.6, t + 0.6 + dur, "narrator", sc["narration"], True))
            S["t1"] = t + 0.6 + dur + 1.6
            sfx.append((t + 0.2, "whoosh"))
            t = S["t1"]
            scenes.append(S)
            continue
        for cid, a in sc["actors"].items():
            A = {k: Track(a.get(k, d)) for k, d in (("pose", "stand"), ("gesture", "idle"), ("expr", "normal"),
                                                   ("prop", None), ("box", False), ("look", "auto"),
                                                   ("turn", "auto"), ("vis", True), ("act", None))}
            A["x0"] = a["x"]
            A["y"] = a.get("y", FLOOR)
            A["sit_facing"] = a.get("sit_facing", 0)
            if cid=="udin" and udin_missing_left_shoe:
                A["missing_left_shoe"] = True
            A["view"] = a.get("view") or ""
            A["scale"] = a.get("scale", 1.0)
            if cid=="ara_hantu" and S.get("horror_v8_visuals") and S.get("ara_without_doll"):
                A["scale"] = max(float(A["scale"]), .60)
            A["act_side"] = a.get("act_side", 0)
            S["actors"][cid] = A
            S["walks"][cid] = []
            S["peaks"][cid] = []
        for pid, pa in sc.get("props", {}).items():
            S["props"][pid] = dict(kind=pa["kind"], x=pa["x"], y=pa["y"], vis=Track(pa.get("visible", True)))
        for b in sc["beats"]:
            op = b[0]
            if op == "cam":
                S["cams"].append((t, b[1], b[2] if len(b) > 2 else 0.0))
            elif op == "wait":
                t += b[1]
            elif op == "sfx":
                sfx.append((t, b[1]))
            elif op == "set":
                for k, v in b[2].items():
                    S["actors"][b[1]][k].set(t, v)
            elif op == "prop":
                for k, v in b[2].items():
                    if k == "visible":
                        S["props"][b[1]]["vis"].set(t, v)
            elif op == "fx":
                _, kindfx, target, dur, params = b
                if kindfx=="ghost" and not (params or {}).get("comedy_hold"):
                    for old in S["fx"]:
                        if old["kind"]=="ghost" and old["p"].get("comedy_hold"):old["t1"]=t
                S["fx"].append(dict(kind=kindfx, target=target, t0=t, t1=t + dur, p=params))
                zwho = (params or {}).get("who") or target
                if kindfx == "zzz" and zwho in S["actors"] and S.get("bg") != "angkot_dalam":
                    # the sleeper must be on screen while the Z's float (never Z's over the speaker)
                    S["cams"].append((t, ("med", zwho), 0.0))
            elif op == "music":   # ("music", track|None, gain, mode, dur, label): loud on-screen music cue
                _, track, gain, mode, mdur = b[:5]
                if ch in H.SHARED_SCORE_CHANNELS and track and track not in H.SUZUKI_TRACKS:
                    continue  # writer score suggestions must not even interrupt a valid diegetic song
                offset = b[6] if len(b) > 6 else 0.0
                source_scene = sc.get("source_scene")
                if bayu24_lure:
                    if source_scene == 0 and track == "dj_funkot_ugal" and mode == "loop" and not mdur:
                        if lure_start is not None:
                            raise ValueError("Bayu24 lure: duplicate music start")
                        lure_start = t
                    elif lure_start is not None and lure_stop is None:
                        if source_scene != 4 or track:
                            raise ValueError("Bayu24 lure: unexpected music replacement before hide")
                        lure_stop = t
                for c in cues:
                    if c["t1"] is None or (c["t1"] > t and c["mode"] != "pass" and mode != "pass"):
                        c["t1"] = t          # a new cue replaces the running one ("eh, salah lagu!")
                cues.append(dict(t0=t, t1=(t + mdur) if mdur else None, track=track, gain=gain, mode=mode, scene=si,
                                 offset=offset))
            elif op in ("walk", "run"):
                cid, x1, dur = b[1], b[2], b[3]
                advance = b[4] if len(b) > 4 else True   # False: walk in parallel with the next beats
                x0 = actor_x(S, cid, t)
                S["walks"][cid].append((t, t + dur, x0, x1))
                if op == "run":
                    S["runs"][(cid, t)] = t + dur
                stride = STRIDE * PPU * R.CAST[cid]["height"] * (1.0 if S["actors"][cid].get("view") else float(S["actors"][cid].get("scale") or 1.0))
                if op == "run":
                    stride *= RUN_STRIDE_SCALE
                # footstep at each contact (phase crosses 0 / 0.5)
                prev = 0.0
                for i in range(1, int(dur * 100) + 1):
                    tt = t + i / 100
                    u = i / 100 / dur
                    ph = abs(x1 - x0) * (u if op == "run" else walk_profile(u, dur)) / stride
                    if int(ph * 2 + 0.5) != int(prev * 2 + 0.5):
                        sfx.append((tt, "step"))
                    prev = ph
                if advance:
                    t += dur
            elif op == "say":
                _, cid, text, o = b
                if "cam" in o:
                    S["cams"].append((t, o["cam"], o.get("cam_dur", 0.0)))
                expr = o.get("expr", "normal")
                if cid in S["actors"]:
                    A = S["actors"][cid]
                    for k in ("expr", "gesture", "prop", "look", "turn"):
                        if k in o:
                            A[k].set(t, o[k])
                    expr = A["expr"].at(t)
                sm = tts(text, cid, expr, o.get("whisper", False))
                env = envelope(sm)
                dur = len(sm) / SR
                if o.get("nonadvance") and dur > (2.95 if o.get("lead_question") else 3.45 if cid=="tuyul_voice" else 6.3):
                    raise ValueError(f"Timed chase dialogue too long: {cid} {dur:.2f}s")
                off = o.get("off", False) or (cid not in S["actors"] and not o.get("visible_voice"))
                inner = bool(o.get("inner"))   # t859u inner voice: no lip-sync, subtitle marked as a thought
                speech.append(dict(t0=t, t1=t + dur, cid=cid, sm=sm, room="offscreen" if (off or inner) else room, off=off or inner))
                if not inner:
                    S["speaking"].append((t, t + dur, cid, env))
                    if cid in S["peaks"]:
                        S["peaks"][cid] += emphasis_peaks(env, t)
                S["subs"].append((t, t + dur, cid, ("(dalam hati) " + text) if inner else text, off))
                if not o.get("nonadvance"):
                    t += dur + _gap_after(text, o)
        # A scene with overlapping chase/walk dialogue cannot cut mid-stride.
        if _ep25_pair_camera(S) or S.get("hospital_follow_group") or S.get("bait_pair_world") or _rescue_corridor_camera(S):
            t=max(t, max((step[1] for cid in S["actors"] for step in S["walks"].get(cid,())),default=t))
        S["t1"] = t + 0.15
        if S.get("external_torch"):
            _rear_cutaway_motion(S)
        for c in cues:      # open-ended cues stop at the end of their scene
            if c["t1"] is None and c["scene"] == si:
                if (bayu24_lure and lure_start is not None and lure_stop is None
                        and c["track"] == "dj_funkot_ugal" and c["t0"] == lure_start):
                    continue  # explicit stop at authored scene 4, not intermediate scene boundaries
                c["t1"] = S["t1"]
        # blink schedules
        for cid in S["actors"]:
            rnd = random.Random(int(hashlib.md5(f"{cid}|{si}".encode()).hexdigest()[:6], 16))
            bt, lst = S["t0"] + rnd.uniform(0.3, 2.0), []
            while bt < S["t1"]:
                lst.append(bt)
                if rnd.random() < 0.15:
                    lst.append(bt + 0.28)  # double blink
                bt += rnd.uniform(2.2, 4.8)
            S["blinks"][cid] = lst
        if S.get("rescue_doll_transfer"):
            transfers=[f for f in S["fx"] if f["kind"]=="rescue_doll_transfer"]
            if len(transfers)!=1 or transfers[0]["target"]!="nicol" or abs(transfers[0]["t1"]-transfers[0]["t0"]-3.)>1e-6 or transfers[0]["t1"]>=S["t1"]:
                raise ValueError("Missing or truncated physical doll handoff")
            said=[v for v in S["speaking"]]
            if len(said)!=4 or said[2][2]!="nicol" or not said[2][1]<=transfers[0]["t0"]<transfers[0]["t1"]<=said[3][0]:
                raise ValueError("Doll handoff must follow Nicol offer before Udin reply")
        if sc.get("rescue_recovery"):
            from drama_rescue_sequence import effect, WAKE, WEAR
            wake,wear=effect(S,WAKE),effect(S,WEAR)
            if not (wake and wear and wake["t1"]<=wear["t0"]<wear["t1"]<=S["t1"]):
                raise ValueError("Recovery effects missing or invalid order in compiled scene")
            # The next scene starts with both shoes; same-scene state is frame-timed.
            udin_missing_left_shoe=False
        t = S["t1"]
        scenes.append(S)
    for a, b in zip(scenes, scenes[1:]):
        if a["kind"] == "scene" and b["kind"] == "scene":
            sfx.append((b["t0"] - 0.12, "whoosh"))
    if bayu24_lure:
        spans = [c for c in cues if c["track"] == "dj_funkot_ugal" and c["t0"] == lure_start]
        if (lure_start is None or lure_stop is None or len(spans) != 1
                or spans[0]["t1"] != lure_stop or not lure_start < lure_stop):
            raise ValueError("Bayu24 lure: missing or interrupted start/stop")
        chase = [sc for sc in scenes if sc.get("source_scene") in (1, 2, 3)]
        if {sc["source_scene"] for sc in chase} != {1, 2, 3} or any(
                not (lure_start <= sc["t0"] < sc["t1"] <= lure_stop) for sc in chase):
            raise ValueError("Bayu24 lure: three chase scenes must be covered continuously")
        # The explicitly authored carry uses its own interval; dialogue rest poses
        # must not put the phone away while the song is audible. Torch remains in
        # the right hand; the phone is rendered in the other hand below.
        for sc in scenes:
            if not sc.get("bait_phone_carry"):
                continue
            a = sc.get("actors", {}).get("suzuki")
            if a is None:
                raise ValueError("Bayu24 phone carry: missing Suzuki")
            lo, hi = max(lure_start, sc["t0"]), min(lure_stop, sc["t1"])
            if lo >= hi:
                raise ValueError("Bayu24 phone carry: empty interval")
            original = a["prop"]
            restored = original.at(hi)
            original.keys = [(k,v) for k,v in original.keys if not lo <= k < hi]
            original.set(lo, "phone")
            original.set(hi, restored)
            sc["bait_phone_window"] = (lo,hi)
            if sc.get("bait_lights_off_at_stop"):
                if sc.get("source_scene") != 4 or hi != lure_stop or sc.get("outage_lights") != {"bayu":"phone","suzuki":"torch"}:
                    raise ValueError("Bayu24 hide: both practical lights must be on until the music stop")
                sc["bait_lights_off_time"] = hi
        for sc in scenes:
            if sc.get("bait_lights_off_at_stop") and "bait_lights_off_time" not in sc:
                raise ValueError("Bayu24 hide: missing synchronized phone/music stop")
    # Bayu24 explicitly authored the entire pursuit and its physical exit.
    for sc in scenes:
        if sc.get("bait_pair_world"):
            _bayu24_pursuit_contract(sc)
    for c in cues:
        if c["t1"] is None:
            c["t1"] = t
    sfx += ghost_reveals(scenes)
    epid = EPMETA.get("epid") or os.environ.get("DRAMA_AMBIENT_EPID") or f"{EPMETA.get('series') or 'ep'}-{EPMETA.get('part') or 0}"
    cues = suzuki_pass_cues(scenes, cues, epid)
    used = AMB.attach_to_scenes(scenes, channel=ch, epid=str(epid), commit=False)
    return dict(scenes=scenes, speech=speech, sfx=sfx, cues=cues, total=t, meta=dict(EPMETA),
                ambient_used=used, ambient_channel=ch, ambient_epid=str(epid))


GHOST_IDS = {"kunti", "suster_ngesot", "hantu_dokter", "ara_hantu"}


def ghost_reveals(scenes):
    """BT-40 t713u: the moment a ghost first becomes visible in a scene she flickers/glitches in (RGB split,
    jitter, dropped frames) with a creepy reveal sting. Returns extra sfx; adds a 'ghost_glitch' fx."""
    out = []
    for i, S in enumerate(scenes):
        if S.get("kind") != "scene" or S.get("flashlight_only") or S.get("outage_lights") or S.get("external_torch"):
            continue  # darkness reveals are controlled by actual beam coverage, not actor arrival
        prev = scenes[i - 1] if i else None
        for g in [c for c in S["actors"] if c in GHOST_IDS and c != "ara_hantu"]:
            if prev is not None and prev.get("kind") == "scene" and g in prev["actors"]:
                continue   # she was already on screen in the shot before: a cut, not a reveal
            t = S["t0"]
            rev = None
            while t < S.get("t1", S["t0"]) - 0.2:
                try:
                    _st, x = actor_state(S, g, t)
                except Exception:
                    break
                if 80 < x < 1840:
                    rev = t
                    break
                t += 0.1
            if rev is not None:
                S["fx"].append(dict(kind="ghost_glitch", t0=rev, t1=rev + 0.9, who=g))
                out.append((max(S["t0"], rev - 0.05), "ghost_reveal"))
    return out


RUN_STRIDE_SCALE = 1.35
STRIDE = 40.0  # rig units per full walk cycle (two steps)
EPMETA = {}


def actor_x(S, cid, t):
    A = S["actors"][cid]
    x = A["x0"]
    for (t0, t1, x0, x1) in S["walks"][cid]:
        if t >= t1:
            x = x1
        elif t >= t0:
            u = (t - t0) / (t1 - t0)
            return x0 + (x1 - x0) * (u if (cid, t0) in S.get("runs", {}) else walk_profile(u, t1 - t0))
    return x


def walking(S, cid, t):
    for (t0, t1, x0, x1) in S["walks"][cid]:
        if t0 <= t < t1:
            u = (t - t0) / (t1 - t0)
            d = abs(x1 - x0) * (u if (cid, t0) in S.get("runs", {}) else walk_profile(u, t1 - t0))
            if S.get("side_hall"):
                # Steps reflect actual distance over the scrolling floor, not just screen motion.
                d=abs(actor_x(S,cid,t)-x0+side_hall_offset(S,t)-side_hall_offset(S,t0))
            elif ((S.get("horror_v8_visuals") and (S.get("world") or {}).get("location")=="west_chase")
                  or S.get("hospital_follow_group") is True):
                import drama_master_world as MW
                w=S["world"]
                d=abs(actor_x(S,cid,t)-x0+MW.camera_offset(w,S,t,actor_x)-MW.camera_offset(w,S,t0,actor_x))
            return True, d, (1 if x1 > x0 else -1), t - t0, t1 - t
    return False, 0.0, 0, 0.0, 0.0


def since_walk_end(S, cid, t):
    best = None
    for (t0, t1, x0, x1) in S["walks"][cid]:
        if t >= t1:
            best = t - t1
    return best


FAST = {"shock", "fist_up", "point_r", "point_l"}
HEAD_G = {"think_r", "facepalm_r", "sip", "scratch_r", "eat_pop"}
SHOULDER = {0: (12.0, -64.5), 1: (-12.0, -64.5)}


def _arc_lerp(p0, p1, u_ang, u_rad, side):
    sx, sy = SHOULDER[side]
    a0, r0 = math.atan2(p0[1] - sy, p0[0] - sx), math.hypot(p0[0] - sx, p0[1] - sy)
    a1, r1 = math.atan2(p1[1] - sy, p1[0] - sx), math.hypot(p1[0] - sx, p1[1] - sy)
    da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    if abs(da) > math.radians(120):
        # a big swing (e.g. hand from the hip up to the head): go round the OUTER side of the
        # shoulder instead of sweeping the arm across the face/chest
        alt = da - math.copysign(2 * math.pi, da)
        out_dir = 1.0 if side == 0 else -1.0
        if out_dir * math.cos(a0 + alt / 2) > out_dir * math.cos(a0 + da / 2):
            da = alt
    a = a0 + da * u_ang
    r = r0 + (r1 - r0) * u_rad
    return sx + r * math.cos(a), sy + r * math.sin(a)


def gesture_pose(track, t, j=None):
    """Hands for the gesture track at time t, tweened along arcs from wherever the
    hands actually were when the change happened (no snaps on quick changes)."""
    if j is None:
        j = track.index(t)
    tk, name = track.keys[j]
    target = R.GESTURES.get(name, R.GESTURES["idle"])
    if j == 0:
        return target, name
    start, _ = gesture_pose(track, tk - 1e-4, j - 1)
    prev_name = track.keys[j - 1][1]
    to_head = name in HEAD_G or prev_name in HEAD_G
    dur = 0.3 if name in FAST else (0.5 if to_head else 0.46)
    u = (t - tk) / dur
    if u >= 1:
        return target, name
    # no overshoot when the hand travels to/from the face (it would poke into the head)
    if to_head and "scratch_r" not in (name, prev_name):
        # hand to/from the face (chin, mouth, eyes): travel in front of the chest on a soft
        # curve that dips slightly outward/below, so the elbow stays low the whole way and the
        # forearm never sweeps across the face; eased in/out without overshoot
        e = ease_io_cubic(u)
        out = []
        for i in range(2):
            (x0, y0), (x1, y1) = start[i], target[i]
            sg = 1.0 if i == 0 else -1.0
            cx, cy = (x0 + x1) / 2 + sg * 4.0, (y0 + y1) / 2 + 3.0
            out.append(((1 - e) ** 2 * x0 + 2 * (1 - e) * e * cx + e * e * x1,
                        (1 - e) ** 2 * y0 + 2 * (1 - e) * e * cy + e * e * y1))
        return tuple(out), name
    ua, ur = (ease_io_cubic(u) if to_head else ease_io_back(u, 1.15)), ease_io_cubic(u)
    out = tuple(_arc_lerp(start[i], target[i], ua, ur, i) for i in range(2))
    return out, name


def corridor_depth(S, cid, t):
    """Progress into the same flat-painted hallway; no depth change in other scenes."""
    if not (S.get("rail_camera") or {}).get("walk_into_depth"):
        return 0.0
    for t0, t1, x0, x1 in S["walks"].get(cid, []):
        if t >= t0:
            return walk_profile(min(1.0, (t - t0) / (t1 - t0)), t1 - t0)
    return 0.0


def actor_scale(S, cid, t):
    a = S["actors"][cid]
    base = 1.0 if a.get("view") else float(a.get("scale") or 1.0)
    return base * (1.0 - 0.24 * corridor_depth(S, cid, t))


def actor_y(S, cid, t):
    """Foot y; on the komplek stairs this plants on a tread (with a hop when stepping), never a slope-slide."""
    y0 = S["actors"][cid]["y"]
    if (S.get("rail_camera") or {}).get("walk_into_depth"):
        # Keep the depth walk on the painted floor (rs_lorong starts at y=820).
        depth = {"bayu": 104.0, "iqbal": 101.0, "nicol": 105.0, "suzuki": 106.0}[cid]
        return y0 - depth * corridor_depth(S, cid, t)
    try:
        import drama_sets_komplek as SK
        if S.get("bg") not in SK.STAIRS:
            return y0
        x = actor_x(S, cid, t)
        isw, _, _, _, _ = walking(S, cid, t)
        return SK.foot_y(S["bg"], x, y0, walking=isw)
    except Exception:
        return y0


def actor_head_world(S, cid, t):
    A = S["actors"][cid]
    k = PPU * R.CAST[cid]["height"] * actor_scale(S, cid, t)
    sit = A["pose"].at(t) in ("sit", "drive")
    if R.CAST[cid].get("ngesot"):   # t859u: the suster ngesot drags herself on the floor (head ~50 units up)
        return actor_x(S, cid, t), actor_y(S, cid, t) - 50.5 * k
    return actor_x(S, cid, t), actor_y(S, cid, t) - (71.5 if sit else 80.5) * k


def cam_for(S, spec, t):
    if spec == "wide":
        if S.get("bg") == "angkot_dalam" and S.get("kind") == "scene":
            # t735u: the cabin is alive — a little bump and sway, still a full rear-POV wide
            return 960.0 + 8 * math.sin(2 * math.pi * t / 2.7), 540.0 + 5 * abs(math.sin(2 * math.pi * 1.7 * t)), 1.0
        return 960.0, 540.0, 1.0
    kind = spec[0]
    if kind == "pt":
        return float(spec[1]), float(spec[2]), float(spec[3])
    if kind == "med":
        hx, hy = actor_head_world(S, spec[1], t)
        z = _no_half_cut(S, spec[1], t, hx, hy, 1.95, 0.40)
        return hx, hy + (0.5 - 0.40) * H / z, z
    if kind == "close":
        hx, hy = actor_head_world(S, spec[1], t)
        z = _no_half_cut(S, spec[1], t, hx, hy, 2.9, 0.47)
        return hx, hy + (0.5 - 0.47) * H / z, z
    if kind == "two":
        a = actor_head_world(S, spec[1], t)
        b = actor_head_world(S, spec[2], t)
        dx = abs(a[0] - b[0])
        z = max(1.0, min(1.75, W * 0.78 / (dx + 420)))
        hy = (a[1] + b[1]) / 2
        return (a[0] + b[0]) / 2, hy + (0.5 - 0.36) * H / z, z
    return 960.0, 540.0, 1.0


def body_half_width(cid, S=None):
    """Half width of a character's body in world px (torso/belly + arms), for framing/overlap checks."""
    ch = R.CAST[cid]
    if S is not None and S.get("actors", {}).get(cid, {}).get("view") == "back":
        # rear POV: only the head and shoulders are drawn (the seat hides the body)
        return PPU * ch["height"] * float(S["actors"][cid].get("scale") or 1.0) * 9.0
    sc_ = float(S["actors"][cid].get("scale") or 1.0) if (S is not None and cid in S.get("actors", {}) and not S["actors"][cid].get("view")) else 1.0
    return PPU * ch["height"] * sc_ * (13.0 * ch["width"] + 8.0)


def _no_half_cut(S, cid, t, hx, hy, z0, fy):
    """BT-40: a med/close shot must not show a neighbour cut in half at the frame edge. Push in (up to
    3.4x) until every other character is either fully outside or fully inside the clamped view."""
    others = [(actor_x(S, c, t), body_half_width(c, S)) for c in S["actors"] if c != cid]
    if not others:
        return z0
    def clean(z):
        cx, cy, _ = clamp_cam(hx, hy + (0.5 - fy) * H / z, z)
        vw = W / z
        l, r = cx - vw / 2, cx + vw / 2
        return all((x + bw <= l or x - bw >= r) or (x - bw >= l and x + bw <= r) for x, bw in others)
    z = z0
    while z <= 3.4:   # push in until the neighbour is fully out ...
        if clean(z):
            return z
        z += 0.1
    z = z0 - 0.1
    while z > 1.05:   # ... or pull back until the neighbour is fully in
        if clean(z):
            return z
        z -= 0.1
    return 1.0


def clamp_cam(cx, cy, z):
    vw, vh = W / z, H / z
    cx = min(max(cx, vw / 2), 1920 - vw / 2)
    cy = min(max(cy, vh / 2), 1080 - vh / 2)
    return cx, cy, z


def _similar_cam(a, b):
    za, zb = a[2], b[2]
    if abs(math.log(za / zb)) > 0.2:
        return False
    return math.hypot(a[0] - b[0], a[1] - b[1]) < 0.22 * W / max(za, zb)


def camera(S, t):
    """(base_cam, post): base_cam is constant during a hold (sprite caches hit);
    post=(zoom, ox, oy) is applied to the composited frame. Eased moves when a
    cam beat has a duration; punch uses ease-out-back; shake is smooth noise."""
    if S.get("side_hall"):
        return (960.,540.,1.), (1.,0.,0.,0.), True
    if S.get("world"):
        from drama_master_world import is_strip
        if _ep25_pair_camera(S) or S.get("hospital_follow_group") or S.get("bait_pair_world") or _rescue_corridor_camera(S):
            xs=[actor_x(S,c,t) for c in S["actors"]]
            center=(min(xs)+max(xs))/2.
            return (center,540.,.90), (1.,0.,0.,0.), True
        if is_strip(S["world"]):
            return (960.,540.,1.), (1.,0.,0.,0.), True
    rail = S.get("rail_camera")
    if rail:
        # One flat camera mount: physical walk motion supplies X continuously;
        # no speaker-cut, zoom, shake, roll, or vertical move onto another floor.
        lead = rail["follow"]
        if rail.get("pan_left"):
            # Keep the walking quartet wide while fixed corridor landmarks slide right.
            # Deliberate leftward camera travel, independent of the actors' short stride.
            depth = corridor_depth(S, lead, t)
            x = 1051.0 - 196.0 * depth
        else:
            x = actor_x(S, lead, t)
        return clamp_cam(x, 600.0, rail["zoom"]), (1.0, 0.0, 0.0, 0.0), True
    allc = S["cams"]
    idx = [i for i, c in enumerate(allc) if c[0] <= t + 1e-6]
    moving = False
    carry = 1.0
    if not idx:
        ts, base = S["t0"], clamp_cam(*cam_for(S, "wide", S["t0"]))
    else:
        i = idx[-1]
        ts, spec, mdur = allc[i]
        base = clamp_cam(*cam_for(S, spec, ts))
        prev = prev_ts = None
        if i > 0:
            prev_ts, pspec, pdur = allc[i - 1]
            prev = clamp_cam(*cam_for(S, pspec, prev_ts))
            if mdur <= 0 and _similar_cam(prev, base):
                mdur = 0.75  # near-identical framing: glide instead of a jump cut
        if mdur > 0 and t < ts + mdur:
            if prev is None:
                prev = clamp_cam(960, 540, 1.0)
            u = ease_io_cubic((t - ts) / mdur)
            base = tuple(prev[k] + (base[k] - prev[k]) * u for k in range(3))
            moving = True
            if prev_ts is not None:  # keep the previous push-in and release it smoothly
                pd = allc[i - 1][2]
                ph = max(0.0, ts - (prev_ts + pd))
                carry = 1.0 + (0.035 * ease_io_cubic(min(ph / 6.0, 1.0))) * (1 - u)
        ts = ts + mdur
    hold = max(0.0, t - ts)
    pz = 1.0 + 0.035 * ease_io_cubic(min(hold / 6.0, 1.0))  # gentle push-in
    if moving:
        pz = carry
    ox = oy = 0.0
    fast = moving
    for f in S["fx"]:
        if f["t0"] <= t < f["t1"] + 0.3:
            u = (t - f["t0"]) / (f["t1"] - f["t0"])
            if f["kind"] == "punch":
                if u < 0.22:
                    pz *= 1.0 + 0.13 * ease_io_cubic(u / 0.22)
                else:
                    pz *= 1.0 + 0.13 * (1 - ease_out_back(min(1, (u - 0.22) / 0.78), 1.2)) + 0.0
                fast = fast or u < 0.5
            elif f["kind"] == "shake" and u < 1:
                amp = 15 * (1 - u) ** 1.5
                ox += amp * noise1(t * 38, 1.0)
                oy += amp * noise1(t * 41, 4.0)
                fast = True
    ds = FXX.drift_state(S, t)
    if ds["env"] > 0.02:
        ox += 28 * ds["curve"] + 10 * ds["env"] * noise1(t * 9, 2.0)
        oy += 8 * ds["env"] * noise1(t * 11, 5.0)
        pz = max(pz, 1.0 + 0.04 * ds["env"])
        fast = True
    return base, (max(1.0, pz), ox, oy, ds["roll"]), fast


def post_cam(fr, post):
    pz, ox, oy = post[0], post[1], post[2]
    if pz <= 1.0005 and abs(ox) < 0.3 and abs(oy) < 0.3:
        return fr
    vw, vh = W / pz, H / pz
    x0 = min(max(0, (W - vw) / 2 + ox), W - vw)
    y0 = min(max(0, (H - vh) / 2 + oy), H - vh)
    return fr.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + vw, y0 + vh))


# ------------------------------------------------------------------ frame render

_PLATES = {}


def get_plate(name, scale):
    key = (name, scale)
    if key not in _PLATES:
        _PLATES[key] = SETS.plate(name, scale)
    return _PLATES[key]


def side_hall_offset(S,t):
    cfg=S["side_hall"]; a=float(cfg["offset"])
    if "end_offset" not in cfg: return a
    c=cfg["follow"]; walks=S["walks"].get(c,[])
    if not walks:return a
    first=walks[0]; progress=(actor_x(S,c,t)-first[2])/(first[3]-first[2])
    return a+(float(cfg["end_offset"])-a)*min(1.,max(0.,progress))

def bg_view(name, cx, cy, z):
    vw, vh = W / z, H / z
    x0, y0 = cx - vw / 2, cy - vh / 2
    if z < 1.25:
        pl = get_plate(name, 1.0)
        return pl.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + vw, y0 + vh))
    pl = get_plate(name, PLATE_SCALE)
    s = PLATE_SCALE
    return pl.resize((W, H), Image.BICUBIC, box=(x0 * s, y0 * s, (x0 + vw) * s, (y0 + vh) * s))


def _font(path, size):
    return ImageFont.truetype(str(path), int(size))


def speaking_level(S, cid, t):
    for (t0, t1, c, env) in S["speaking"]:
        if c == cid and t0 <= t < t1:
            x = (t - t0) * FPS
            i = int(x)
            f = x - i
            a = float(env[min(i, len(env) - 1)])
            b = float(env[min(i + 1, len(env) - 1)])
            return a + (b - a) * f, True
    return 0.0, False


def talk_activity(S, cid, t, win=0.3):
    """0..1, eased ramp in/out of speaking (for blending talk gestures)."""
    best = 0.0
    for (t0, t1, c, env) in S["speaking"]:
        if c != cid:
            continue
        if t0 - win <= t <= t1 + win:
            a = ease((t - (t0 - win * 0.5)) / win) * ease(((t1 + win * 0.8) - t) / win)
            best = max(best, a)
    return best


def current_speaker(S, t):
    best = None
    for (t0, t1, c, env) in S["speaking"]:
        if t0 - 0.1 <= t <= t1 + 0.5 and c in S["actors"]:
            best = c
    return best


MOUTH_T = (0.08, 0.2, 0.36, 0.54, 0.76)


def mouth_level(v):
    return sum(1 for th in MOUTH_T if v >= th)


def _nod(dt, length=0.42):
    if dt < 0 or dt > length:
        return 0.0
    u = dt / length
    return math.sin(math.pi * u) * (1 - 0.35 * u)


def gaze_raw(S, cid, t):
    A = S["actors"][cid]
    x = actor_x(S, cid, t)
    look = A["look"].at(t)
    isw, _, dirn, _, _ = walking(S, cid, t)
    if isw:
        return float(dirn), float(dirn) * 0.7
    target = None
    if look == "box" and "box" in S["props"]:
        target = S["props"]["box"]["x"]
    elif look == "auto":
        spk = current_speaker(S, t)
        if spk and spk != cid:
            target = actor_x(S, spk, t)
        else:
            others = [actor_x(S, o, t) for o in S["actors"] if o != cid and -150 < actor_x(S, o, t) < 2070]
            if others:
                target = min(others, key=lambda ox: abs(ox - x))
    if isinstance(look, (int, float)):
        lk = float(look)
    elif target is not None:
        lk = max(-1.0, min(1.0, (target - x) / 260.0))
    else:
        lk = 0.0
    turn = A["turn"].at(t)
    tn = 0.45 * lk if turn == "auto" else float(turn)
    return lk, tn


def gaze(S, cid, t):
    """Eyes lead (short smoothing), head follows (longer smoothing)."""
    def avg(win, n, idx):
        tot = wsum = 0.0
        for i in range(n):
            u = i / (n - 1)
            w = 1 - abs(u - 0.5) * 1.6
            tot += gaze_raw(S, cid, t - win * u)[idx] * w
            wsum += w
        return tot / wsum
    return avg(0.14, 4, 0), avg(0.42, 7, 1), avg(0.7, 7, 1)


def blink_level(S, cid, t):
    for bt in S["blinks"].get(cid, []):
        dt = t - bt
        if 0 <= dt < 0.16:
            return 1 if dt < 0.04 or dt >= 0.11 else 2
    # blink on big head turns
    a = gaze_raw(S, cid, t - 0.04)[1]
    b = gaze_raw(S, cid, t - 0.12)[1]
    if abs(a - b) > 0.35:
        return 1
    return 0


def actor_state(S, cid, t):
    A = S["actors"][cid]
    ch = R.CAST[cid]
    seed = (sum(map(ord, cid)) % 17) * 0.7
    st = {}
    if cid=="udin" and A.get("missing_left_shoe") is True:
        st["missing_left_shoe"] = True
    pose = A["pose"].at(t)
    isw, dist, dirn, w_in, w_left = walking(S, cid, t)
    hands, gname = gesture_pose(A["gesture"], t)
    st["hand_kind"] = R.HAND_KIND.get(gname, ("fist", "fist"))
    st["expr"] = A["expr"].at(t)
    if st["expr"] in ("normal", "talk", "happy", "smug") and any(k[0] == cid and k[1] <= t < t1 for k, t1 in (S.get("runs") or {}).items()):
        st["expr"] = "strain"   # t861u safety net: nobody smiles while running
    st["prop"] = A["prop"].at(t)
    st["box"] = A["box"].at(t)
    v, talking = speaking_level(S, cid, t)
    st["mouth"] = mouth_level(v) if talking else 0
    st["blink"] = 0 if st["expr"] == "happy" else blink_level(S, cid, t)
    if not talking and any(f["kind"] == "zzz" and ((f.get("p") or {}).get("who") or f.get("target")) == cid
                           and f["t0"] <= t < f["t1"] for f in S["fx"]):
        st["expr"], st["blink"], st["mouth"] = "normal", 2, 0   # asleep: eyes shut while the Z's float

    # --- idle life: breathing, weight shift, head drift
    br = math.sin(2 * math.pi * (t / 3.4) + seed)
    # Keep the resting pose still. Keep scripted gestures and deliberate nods.
    st["bob"] = st["sway"] = st["lean"] = 0.0
    tilt = head_dy = 0.0
    act = talk_activity(S, cid, t)
    nod = 0.0
    for i, tp in enumerate(S["peaks"].get(cid, [])):
        n = _nod(t - tp)
        if n:
            nod = max(nod, n)
            tilt += (2.2 if i % 2 else -2.2) * n
    # listeners nod a little on the speaker's stresses
    spk = current_speaker(S, t)
    if spk and spk != cid and not isw:
        for i, tp in enumerate(S["peaks"].get(spk, [])):
            if i % 3 == 1:
                nod = max(nod, 0.45 * _nod(t - tp - 0.12, 0.5))
    head_dy += 1.25 * nod
    st["bob"] += 0.3 * nod

    # --- auto talk gesture (open-palm beats) when the character has no gesture
    talk_pose = R.GESTURES["talk_r"] if (sum(map(ord, cid)) % 2 == 0) else R.GESTURES["talk_l"]
    if gname == "idle" and act > 0 and not isw:
        u = ease(act)
        hands = tuple((hands[i][0] + (talk_pose[i][0] - hands[i][0]) * u,
                       hands[i][1] + (talk_pose[i][1] - hands[i][1]) * u) for i in range(2))
        if u > 0.5:
            st["hand_kind"] = ("open", "fist") if talk_pose is R.GESTURES["talk_r"] else ("fist", "open")
    beat_ok = gname in ("idle", "explain", "cup_explain", "both_out", "akimbo", "shrug", "cup_shrug", "think_r")
    if beat_ok:
        hb = 0.0
        for tp in S["peaks"].get(cid, []):
            hb = max(hb, _nod(t - tp + 0.06, 0.36))  # hands lead the stress slightly
        amp = 3.2 if gname in ("idle", "explain", "cup_explain", "both_out") else 1.4
        (rx, ry), (lx, ly) = hands
        hands = ((rx + 0.6 * hb, ry - amp * hb), (lx - 0.3 * hb, ly - amp * 0.45 * hb))
    # No procedural hand drift in ordinary shots. Keep the authored gesture and walking swing.
    if gname in ("hold_box", "box_offer") and not isw:
        hb = max((_nod(t - tp + 0.06, 0.4) for tp in S["peaks"].get(cid, [])), default=0.0)
        hands = tuple((hx, hy - 1.6 * hb) for hx, hy in hands)
    if gname in ("wave_r", "phone_wave"):
        w = 4.0 * math.sin(2 * math.pi * 2.2 * t)
        (rx, ry), (lx, ly) = hands
        hands = ((rx + w, ry), (lx, ly)) if gname == "wave_r" else ((rx, ry), (lx - w, ly - abs(w) * 0.3))
    st["hands"] = hands
    if A.get("view") == "back":
        st["rear_rest_arms"] = (gname == "idle" and act <= 0
                                and all(math.dist(hand, idle) <= 1.5 for hand, idle in zip(hands, R.GESTURES["idle"])))
    # elbow side: low-pass the IK preference over a 0.3 s window of the gesture track so
    # elbows glide smoothly instead of flipping when a tween crosses the decision boundary
    ews = []
    for side in (0, 1):
        sxs, sys_ = SHOULDER[side]
        acc = 0.0
        smp = (-0.15, -0.1, -0.05, 0.0, 0.05, 0.1, 0.15)   # centred window: no lag behind the hand
        for dt in smp:
            hp, _ = gesture_pose(A["gesture"], max(S["t0"], t - dt))
            acc += R.elbow_pref(sxs, sys_, hp[side][0], hp[side][1], 15.5, 14.5, 1 if side == 0 else -1)
        ews.append(acc / len(smp))
    st["elbow_w"] = tuple(ews)
    # layering: during a hand-to-face gesture (and its whole tween in/out) the right arm is
    # drawn in front of the head/hijab; the switch happens while the hand is still at its
    # rest pose, so the hand never floats over the face with the arm hidden behind the head
    gtr = A["gesture"]
    jg = gtr.index(t)
    tkg, gcur = gtr.keys[jg]
    gprev = gtr.keys[jg - 1][1] if jg > 0 else gcur
    fr = gcur in HEAD_G or (gprev in HEAD_G and t - tkg < 0.5)
    st["arm_front"] = (fr, False)
    FREE = {"idle": (True, True), "talk_r": (False, True), "talk_l": (True, False), "phone_low": (False, True),
            "cup_low": (False, True), "akimbo": (False, False), "hold_box": (False, False), "box_offer": (False, False)}
    st["arm_free"] = FREE.get(gname, (False, True))

    # --- expression "takes": shock pops up with anticipation, angry leans in
    te, prev_e, cur_e = A["expr"].last_change(t)
    dt = t - te
    hs = 1.0
    if cur_e != prev_e and 0 <= dt < 0.5:
        if cur_e == "shock":
            if dt < 0.07:
                st["bob"] += 1.2 * math.sin(math.pi * dt / 0.07)      # anticipation dip
            else:
                u = (dt - 0.07) / 0.43
                st["bob"] -= 3.0 * math.sin(math.pi * u) * (1 - 0.3 * u)  # hop
                hs = 1 + 0.07 * math.sin(math.pi * min(1, u * 1.4))
                head_dy -= 1.0 * math.sin(math.pi * u)
        elif cur_e == "angry":
            u = dt / 0.5
            st["lean"] += 3.0 * math.sin(math.pi * u) * (1 if gaze_raw(S, cid, t)[0] < 0 else -1)
            hs = 1 + 0.04 * math.sin(math.pi * u)
        elif cur_e in ("happy", "smug"):
            u = dt / 0.5
            head_dy -= 0.8 * math.sin(math.pi * u)
        elif cur_e in ("sad", "worried"):
            u = min(1, dt / 0.5)
            head_dy += 1.0 * ease(u)
    elif cur_e in ("sad", "worried"):
        head_dy += 1.0
    st["head_scale"] = hs

    # --- gaze: eyes lead, head follows; ponytail follows through
    lk, tn, tn_slow = gaze(S, cid, t)
    st["look"], st["turn"] = lk, tn
    st["tail"] = 10.0 * (tn_slow - tn) + 1.5 * math.sin(2 * math.pi * t / 6.3 + seed)
    tilt += 2.5 * (tn - tn_slow)  # head dips into the turn

    x = actor_x(S, cid, t)
    if isw:
        st["pose"] = "walk"
        running = any(actor == cid and start <= t < end for (actor, start), end in S.get("runs", {}).items())
        st["running"] = running
        st["dirn"] = dirn
        st["phase"] = dist / (STRIDE * PPU * ch["height"] * (1.0 if A.get("view") else float(A.get("scale") or 1.0)))
        if running:
            st["phase"] /= RUN_STRIDE_SCALE
            # V9 review: these three camera-tracked sprints need a clearly
            # readable alternating knee/ankle silhouette, not a stilted leg lift.
            # Leave the physical world path, midpoint camera, and all props intact.
            if (S.get("horror_v8_visuals") and S.get("source_scene") in (21, 25, 34)
                    and (EPMETA.get("epid") or os.environ.get("DRAMA_AMBIENT_EPID")) == "ep25"
                    and ch.get("lower") == "pants"):
                st["articulated_run"] = True
                st["phase"] = max(st["phase"], w_in * 1.55)
                if S.get("source_scene") == 25:
                    st["access_sprint"] = True
                    st["phase"] = w_in * 1.35 + (.24 if cid == "suzuki" else .0)
        elif (S.get("rail_camera") or {}).get("walk_into_depth"):
            # Real footfalls follow the forward/depth component, not just the short lateral path.
            st["phase"] = (5.0 * corridor_depth(S, cid, t) +
                           {"bayu": 0.00, "iqbal": .18, "nicol": .36, "suzuki": .09}[cid])
            st["depth_walk_strength"] = ease(min(w_in, w_left) / .30)
        st["sway"] = 0.0
        st["tail"] += -dirn * 6.0
        # ease the walk energy in/out
        en = ease(min(w_in, w_left) / 0.25)
        # Classic corridor pose is visual-only: never alter gestures, props, running or rear views.
        if (S.get("rail_camera") and not S["rail_camera"].get("walk_into_depth") and S.get("bg") == "rs_lorong" and not running
                and gname == "idle" and not A.get("view") and not st.get("prop") and not st.get("box")):
            st["classic_walk_screen_right"] = en
        st["bob"] *= 1.0
        tilt += -dirn * 1.5 * en
    else:
        st["pose"] = pose
        if A.get("sit_facing"):
            st["sit_facing"] = A["sit_facing"]
            if pose == "sit" and gname == "idle" and act <= 0.15:
                face = 1 if A["sit_facing"] >= 0 else -1
                hands = ((face * 14.5, -32.0), (face * 7.5, -31.2))
                st["hands"] = hands
        if A.get("view"):
            st["view"] = A["view"]
            st["scale"] = A.get("scale", 1.0)
            # default: face the road (back of the head). Turn toward whoever is speaking.
            spk = current_speaker(S, t)
            if spk == cid:
                # t758u: the speaker turns his real face toward the others (same face as the standing rig)
                others = [actor_x(S, o, t) for o in S["actors"] if o != cid]
                dirn_ = 1.0 if (not others or sum(others) / len(others) > actor_x(S, cid, t)) else -1.0
                st["turn"] = dirn_ * (0.5 + 0.1 * math.sin(2 * math.pi * t / 1.3 + seed))
            elif not (spk and spk != cid):
                st["look"] = 0.15 * math.sin(2 * math.pi * t / 5.5 + seed)
                st["turn"] = 0.12 * math.sin(2 * math.pi * t / 6.0 + seed + 0.4)
            else:
                st["turn"] = max(-0.75, min(0.75, st["turn"]))
            if any(f["kind"] == "shake" and f["t0"] <= t < f["t1"] for f in S.get("fx", [])) and pose != "drive":
                st["grab"] = True
        if S.get("bg") == "angkot_dalam":   # the angkot is moving: road bumps shake everybody a little
            st["bob"] += 0.55 * abs(math.sin(2 * math.pi * 1.7 * t + 0.4)) + 0.35 * noise1(t * 3.1, 11)
        if pose == "drive":   # BT-40: really driving - wheel turns, body leans into the turns, head bops
            steer = 24.0 * math.sin(2 * math.pi * t / 2.7 + seed) + 12.0 * noise1(t * 0.9, seed + 2)
            st["steer"] = steer
            st["lean"] += -0.09 * steer
            tilt += -0.06 * steer + 2.0 * math.sin(2 * math.pi * 2.1 * t)
            st["drive_free_r"] = gname not in ("idle", "talk_r", "talk_l")
        ds = FXX.drift_state(S, t)
        if ds["env"] > 0.02:
            st["lean"] = st.get("lean", 0.0) + ds["lean"]
            tilt += 0.35 * ds["lean"]
            st["steer"] = st.get("steer", 0.0) + 40.0 * ds["curve"]
        ew = since_walk_end(S, cid, t)
        if ew is not None and ew < 0.4:
            st["bob"] += 1.3 * math.sin(math.pi * ew / 0.4) * (1 - ew / 0.4)  # settle weight
    if S.get("flashlight_only") and cid in ("bayu", "iqbal") and not isw:
        # Short uneven breaths and a held recoil, not a full-body shake or smile.
        elapsed = max(0.0, t - S["t0"])
        breath = math.sin(math.tau * 1.65 * elapsed + seed) + .24 * math.sin(math.tau * 2.8 * elapsed)
        st["bob"] += .54 * breath
        st["lean"] += -.75 if cid == "bayu" else .55
        tilt += .85 * breath
        if st["expr"] not in ("scared", "shock"):
            st["expr"] = "scared"
    st["tilt"] = tilt
    st["head_dy"] = head_dy
    _actk = A["act"].at(t) if "act" in A else None
    if _actk and not isw:   # BT-49: the script says this character is DOING something -> real activity motion
        import drama_acts as _ACT
        _t0a = A["act"].last_change(t)[0]
        _ax, _ay = actor_x(S, cid, t), actor_y(S, cid, t)
        try:
            import drama_zones as _Z
            _side = int(A.get("act_side") or _Z.face_water(S.get("bg"), _ax, _ay))
        except Exception:
            _side = int(A.get("act_side") or (1 if _ax < 1200 else -1))
        _ACT.apply(st, _actk, max(0.0, t - max(_t0a, S["t0"])), t, seed, cid,
                   side=_side, talking=bool(talking), bg=S.get("bg"))
        if st.get("rod") and "land" not in st["rod"]:
            try:
                import drama_zones as _Z
                _sc = 1.0 if A.get("view") else float(A.get("scale") or 1.0)
                st["rod"]["land"] = _Z.landing_local(S.get("bg"), _ax, _ay, _side, _sc)
            except Exception:
                pass
        if st.get("pose") == "drive" and pose != "drive":
            st["pose"] = pose
    if S.get("bg") in _CABIN_SETS:
        import drama_cabins as _CB
        st["bob"] = st.get("bob", 0.0) + _CB.bump(t)
    st["board"] = 0.0
    st["board_door"] = None
    st["board_bg"] = S.get("bg")
    for f in S.get("fx") or []:
        if f["kind"] == "angkot_door" and f["t0"] <= t < f["t1"]:
            riders = f.get("p", {}).get("riders") or ([f["target"]] if f.get("target") else [])
            if cid not in riders:
                continue
            u = (t - f["t0"]) / max(0.01, f["t1"] - f["t0"])
            door = f.get("p", {}).get("door") or "geser"
            if door == "both":
                # this rider's own door (supir if they walked to pintu_supir, else geser)
                door = "supir" if actor_x(S, cid, t) > 1400 else "geser"
            st["board_door"] = door
            if u < 0.29:
                st["board"] = 0.0
            elif u < 0.61:
                st["board"] = (u - 0.29) / 0.32
            else:
                st["board"] = 1.0
    # A visible apparition can make frightened hands shake, not fear or dialogue alone.
    if not isw and st["pose"] != "drive" and st.get("expr") in ("scared", "shock") and st["board"] == 0:
        ghost_visible = any(f.get("kind") in ("ghost", "ghost_glitch") and f["t0"] <= t < f["t1"]
                            for f in S.get("fx", ()))
        if ghost_visible:
            dx = .55 * math.sin(math.tau * 6.0 * t + seed)
            dy = .35 * math.sin(math.tau * 7.0 * t + seed)
            st["hands"] = tuple((hx + dx, hy + dy) for hx, hy in st["hands"])
    if cid=="suzuki" and (S.get("side_hall") or {}).get("tired_search") and not isw:
        first_line=next((b for a,b,c,_ in S.get("speaking",[]) if c=="suzuki"),S["t0"]+1.5)
        if t<first_line+.20:
            # Explicit tired posture after the long chase: hunched, controlled
            # breathing, hands on thighs, not another idle/teleported character.
            breath=math.sin((t-S["t0"])*math.tau*1.8)
            st.update(lean=10.+1.5*breath,tilt=7.+1.2*breath,head_dy=3.+.5*breath,
                      bob=1.35*breath,hands=((12.,-36.),(-12.,-36.)),
                      arm_free=(False,False),arm_front=(True,True),hand_kind=("open","open"))
            if not talking:st.update(expr="strain",mouth=2)
        else:
            st["look"]=.65*math.sin((t-first_line)*2.1)
            st["turn"]=.45*math.sin((t-first_line)*1.6)
    from drama_rescue_sequence import actor_pose as rescue_actor_pose
    rescue_actor_pose(S,cid,t,st)
    from drama_rescue_sequence import opening_hand
    opening_hand(S,cid,t,st,x,actor_y(S,cid,t),PPU*R.CAST[cid]["height"]*actor_scale(S,cid,t))
    return st, x


def draw_prop_world(frame, S, pid, t, cam):
    pr = S["props"][pid]
    if not pr["vis"].at(t):
        return
    cx, cy, z = cam
    x, y = pr["x"], pr["y"]
    ang = 0.0
    for f in S["fx"]:
        if f["target"] == pid and f["t0"] <= t < f["t1"]:
            u = (t - f["t0"]) / (f["t1"] - f["t0"])
            if f["kind"] == "rattle":
                x += 5 * math.sin(t * 70)
                ang = 5 * math.sin(t * 55)
            elif f["kind"] == "hop":
                y -= 90 * math.sin(math.pi * u)
                ang = 8 * math.sin(2 * math.pi * u)
    sx, sy = (x - cx) * z + W / 2, (y - cy) * z + H / 2
    k = round(PPU * z * 1.25, 2)
    spr = R.prop_sprite(pr["kind"], k)
    R._paste_rot(frame, spr[0], spr[1], ang, (sx, sy))


def _outlined_text(d, xy, text, font, fill, stroke=6, sc=(20, 16, 18), anchor="mm"):
    d.text(xy, text, font=font, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=sc)


def draw_subs(frame, S, t):
    d = ImageDraw.Draw(frame)
    for (t0, t1, cid, text, off) in S["subs"]:
        if t0 <= t < t1 + 0.15:
            f = _font(FONT_M, 44)
            words = text.split()
            lines, cur = [], ""
            for wd in words:
                test = (cur + " " + wd).strip()
                if d.textlength(test, font=f) > 1300 and cur:
                    lines.append(cur)
                    cur = wd
                else:
                    cur = test
            lines.append(cur)
            y = H - 70 - 56 * (len(lines) - 1)
            name = ({"tuyul_voice": "Tuyul", "narrator": "Narator", "sundel_voice": "Sundel Bolong Merah"}[cid]
                    if cid in {"tuyul_voice", "narrator", "sundel_voice"} else R.CAST[cid]["name"])
            if off and cid != "narrator":
                name += " (dari luar)"
            nf = _font(FONT_B, 30)
            nw = d.textlength(name, font=nf)
            col = NAME_COL.get(cid, (80, 80, 80))
            d.rounded_rectangle([W / 2 - nw / 2 - 18, y - 74, W / 2 + nw / 2 + 18, y - 30], radius=20, fill=col,
                                outline=(20, 16, 18), width=3)
            d.text((W / 2, y - 52), name, font=nf, fill=(255, 255, 255), anchor="mm")
            for i, ln in enumerate(lines):
                _outlined_text(d, (W / 2, y + i * 56), ln, f, (255, 255, 255), 5)
            break


def draw_blackout_captions(frame, S, t):
    """Dialogue and practical cues remain accessible; no logos or extra graphics."""
    if any(t0 <= t < t1 + .15 for t0, t1, *_ in S["subs"]):
        draw_subs(frame, S, t)
        return
    audible = "[Lampu padam]" if S["t0"] <= t < S["t0"] + .38 else ""
    for f in S["fx"]:
        if f["kind"] == "flashlight_on" and f["t0"] <= t < f["t0"] + .8:
            audible = "[Senter Iqbal menyala]" if f["p"]["device"] == "torch" else "[Senter HP Bayu menyala]"
    if audible:
        _outlined_text(ImageDraw.Draw(frame), (W / 2, H - 70), audible,
                       _font(FONT_M, 42), (244, 244, 244), 5)


def draw_logo(frame):
    d = ImageDraw.Draw(frame)
    f = _font(FONT_T, 34)
    txt = ((_EP or {}).get("meta") or {}).get("logo", "GANG KENARI")
    w = d.textlength(txt, font=f) + 50
    d.rounded_rectangle([28, 24, 28 + w, 76], radius=24, fill=(255, 214, 70), outline=(20, 16, 18), width=4)
    d.text((28 + w / 2, 52), txt, font=f, fill=(220, 50, 50), anchor="mm", stroke_width=2, stroke_fill=(20, 16, 18))


_WM = None


def _channel_wm():
    """Cached small 'Pararel Story' PNG (top-right, semi-transparent)."""
    global _WM
    if _WM is None:
        path = ASSETS / "pararel_story_wm.png"
        _WM = Image.open(path).convert("RGBA") if path.exists() else False
    return _WM or None


def draw_channel_wm(frame):
    """Burn in a tasteful channel mark. Top-right, clear of subtitles (bottom) and the series badge (top-left)."""
    wm = _channel_wm()
    if not wm or frame is None:
        return
    frame.paste(wm, (frame.size[0] - wm.size[0] - 28, 22), wm)


def draw_fx_overlay(frame, S, t, anchors, cam, layer="front"):
    d = ImageDraw.Draw(frame, "RGBA")
    cx, cy, z = cam
    if layer == "back" and S.get("bg") == "angkot_dalam":   # inside the angkot the street always scrolls by
        st = FXX.drift_state(S, t)
        FXX.draw_back(frame, {"kind": "angkot_ride", "p": st}, t, 0.0, cam, S["bg"])
        d = ImageDraw.Draw(frame, "RGBA")
    if layer == "back":
        for door in (f for f in S["fx"] if f["kind"] == "inspection_door"):
            from drama_master_door import bound,draw
            if bound(door):
                draw(frame,S,door,t,actor_x)
                continue
            if S.get("side_hall"):
                from drama_side_hall import door as side_door,door_world,LOCKER_IDS
                label=(door.get("p") or {}).get("label")
                if door["t0"]<=t<door["t1"] and label in LOCKER_IDS:
                    side_door(frame,door_world(label),(t-door["t0"])/(door["t1"]-door["t0"]),side_hall_offset(S,t))
                if door.get("p",{}).get("reveal_tuyul") and t>=door["t0"]:
                    from drama_side_hall import draw_door_tuyul
                    draw_door_tuyul(frame,min(1.,(t-door["t0"])/(door["t1"]-door["t0"])),side_hall_offset(S,t))
            elif S.get("bg") == "rs_lorong" and (door.get("p") or {}).get("label") in {"rs-right-middle", "rs-right-near"}:
                from drama_inspection_door import draw_wall_hall_door
                draw_wall_hall_door(frame, door, t, cam)
            else:
                from drama_inspection_door import draw_inspection_door
                draw_inspection_door(frame, door, min(max(t, door["t0"]), door["t1"] - 1e-6), cam)
    for f in S["fx"]:
        if not (f["t0"] <= t < f["t1"]):
            continue
        u = (t - f["t0"]) / (f["t1"] - f["t0"])
        k = f["kind"]
        if k == "inspection_door":
            continue
        if _ep25_chase_route(S) and (k=="flicker" and f.get("p",{}).get("label")=="ep25_flashlights_three" or k=="chase" and f.get("p",{}).get("ghost")):
            continue  # physical light/chase rendered on separate layers below
        if k=="angkot_window" and (f.get("p") or {}).get("label")=="honde-west-glass":
            if layer=="back" and S.get("side_hall"):
                from drama_side_hall import honde_pass
                honde_pass(frame,side_hall_offset(S,t),u,natural=bool(f["p"].get("natural_pass")))
            continue
        if k == "angkot_door" and layer == "front":
            FXX._parked_blit(frame, cam, S["bg"], doors=FXX._doors_from_fx(f, t), layer="doors")
            continue
        if (k == "speed" or k in FXX.BACK_FX) != (layer == "back"):
            continue
        if k == "angkot_ride" and S.get("bg") == "angkot_dalam":
            continue   # already drawn (always on inside the angkot)
        if k in FXX.BACK_FX:
            FXX.draw_back(frame, f, t, u, cam, S["bg"])
            d = ImageDraw.Draw(frame, "RGBA")
            continue
        if k in FXX.FRONT_FX:
            FXX.draw_front(frame, f, t, u, anchors, (FONT_T, FONT_B, FONT_M))
            d = ImageDraw.Draw(frame, "RGBA")
            continue
        if k == "speed":
            rnd = random.Random(int(t * FPS))
            for i in range(70):
                a = rnd.uniform(0, 2 * math.pi)
                r0 = rnd.uniform(430, 620)
                r1 = 1300
                wdt = rnd.uniform(0.006, 0.016)
                p0 = (W / 2 + math.cos(a) * r0, H / 2 + math.sin(a) * r0 * 0.7)
                p1 = (W / 2 + math.cos(a - wdt) * r1, H / 2 + math.sin(a - wdt) * r1)
                p2 = (W / 2 + math.cos(a + wdt) * r1, H / 2 + math.sin(a + wdt) * r1)
                d.polygon([p0, p1, p2], fill=(255, 255, 255, 200) if i % 3 else (20, 16, 18, 120))
        elif k == "spit" and f["target"] in anchors:
            mx, my = anchors[f["target"]]["mouth"]
            rnd = random.Random(11)
            for i in range(26):
                vx = rnd.uniform(380, 900) * (1 if rnd.random() > 0.25 else -0.6)
                vy = rnd.uniform(-520, -120)
                tt = u * 0.9
                px = mx + vx * tt
                py = my + vy * tt + 900 * tt * tt
                r = rnd.uniform(7, 16) * (1 - u * 0.5)
                d.ellipse([px - r, py - r * 1.2, px + r, py + r * 1.2], fill=(150, 200, 250, 230), outline=(30, 60, 110, 255), width=2)
            pop = min(1.0, u * 6)
            _outlined_text(d, (mx + 330, my - 170), "BRUSSS!", _font(FONT_T, int(96 * pop) + 1), (120, 190, 255), 7)
        elif k == "sweat" and f["target"] in anchors:
            hx, hy = anchors[f["target"]]["head"]
            s = 1.6 * z / 1.95
            px, py = hx + 75 * s, hy - 30 * s + (u * 2 % 1) * 40 * s
            r = 16 * s
            d.polygon([(px, py - r * 2.0), (px + r, py), (px - r, py)], fill=(140, 200, 255, 255))
            d.ellipse([px - r, py - r, px + r, py + r], fill=(140, 200, 255, 255), outline=(30, 60, 110, 255), width=3)
        elif k == "anger" and f["target"] in anchors:
            hx, hy = anchors[f["target"]]["head"]
            s = (1.0 + 0.15 * math.sin(t * 18)) * z / 2.25
            px, py = hx + 100 * s * 1.1, hy - 110 * s
            for ang in (45, 135, 225, 315):
                a = math.radians(ang)
                c1 = (px + math.cos(a) * 12 * s, py + math.sin(a) * 12 * s)
                c2 = (px + math.cos(a) * 38 * s, py + math.sin(a) * 38 * s)
                d.line([c1, c2], fill=(220, 30, 40, 255), width=int(12 * s) + 1)
        elif k == "exclaim":
            for cid, an in anchors.items():
                if f.get("target") and f["target"] in anchors and cid != f["target"]:
                    continue   # BT-40: the '!' pops over the character who reacts, not over everybody
                hx, hy = an["head"]
                pop = min(1.0, u * 5)
                f2 = _font(FONT_T, int(110 * pop * z) + 1)
                _outlined_text(d, (hx, hy - 150 * z), "!", f2, (255, 214, 70), int(6 * z))
        elif k == "meter":
            mx, my = SETS.METER_XY
            pz = S.get("_post", (1.0, 0, 0))[0]
            sx = ((mx - cx) * z) * pz + W / 2
            sy = ((my - cy) * z) * pz + H / 2
            sc = z * pz
            on = (t - f["t0"]) % 0.5 < 0.28
            if on:
                d.rounded_rectangle([sx - 28 * sc, sy - 46 * sc, sx + 28 * sc, sy - 14 * sc], radius=int(4 * sc),
                                    fill=(240, 70, 60, 255), outline=(20, 16, 18, 255), width=max(1, int(3 * sc)))
                d.text((sx, sy - 30 * sc), "0,0", font=_font(FONT_B, int(22 * sc) + 1), fill=(255, 240, 230, 255), anchor="mm")
                n = int((t - f["t0"]) / 0.5)
                pop = min(1.0, ((t - f["t0"]) % 0.5) / 0.08)
                ft = _font(FONT_T, int(64 * sc * (0.7 + 0.3 * pop)) + 1)
                _outlined_text(d, (sx + (90 + 40 * (n % 2)) * sc, sy - (90 + 30 * n) * sc), "TIT!", ft, (255, 90, 70), max(2, int(5 * sc)))
        elif k == "ghost":
            import drama_ghost
            pp = f["p"]
            pz = S.get("_post", (1.0, 0, 0))[0]
            travel = min(1.0, max(0.0, (u-.16)/.76)) if pp.get("key_run") else u
            gx = pp.get("x", 960) + (pp.get("x1", pp.get("x", 960)) - pp.get("x", 960)) * travel
            phase=pp.get("chase_phase")
            if pp.get("tease_then_run"):
                elapsed=t-f["t0"]
                lead=float(pp.get("honde_lead",0.))
                def ghost_world(at):
                    at=max(0.,at-lead)
                    if pp.get("comedy_hold"):return 4155.
                    if pp.get("comedy_escape"):
                        return float(np.interp(at,[0,.15,.45,3.8,6.9,8.2,9.8],[4155,4155,4240,4950,5880,6180,6400]))
                    if phase=="drop" and pp.get("honde_cameo"):
                        return float(np.interp(at,[0,1.65,1.9,4.6,4.9,5.05,5.4,6.2,6.9,7.4],[6180,6180,6250,6770,6838,6838,6765,6880,7000,7000]))
                    if phase=="escape":
                        return float(np.interp(at,[0,.9,1.2,3.7,5.8,7.],[4155,4155,4240,4950,5880,6180]))
                    if phase=="drop":
                        return float(np.interp(at,[0,.65,1.3,3.4,5.8,6.4],[6180,6180,6300,6790,7000,7000]))
                    return float(np.interp(at,[0,.9,1.2,3.7,5.8,6.5],[1225,1225,1250,1770,2250,2400]))
                def ghost_x(at):
                    return ghost_world(at)-(side_hall_offset(S,t) if phase else 0.)
                gx=ghost_x(elapsed)
            elif pp.get("key_chase"):
                gx=float(np.interp(u,[0,.5/6.5,2.5/6.5,4./6.5,6.0/6.5,1.],
                                      [1225,1225,1650,1440,2110,2200]))
            hop_lift=0.
            if pp.get("pocong_hop_exit"):
                age=t-f["t0"]; q=max(0.,min(1.,(age-2.1)/4.4)); cycle=q*5.
                # Five planted hops across the screen, then out of frame, no fade.
                step=math.floor(cycle); phase_hop=cycle-step
                eased=phase_hop*phase_hop*(3.-2.*phase_hop)
                gx=pp.get("x",1225)+(pp.get("x1",2360)-pp.get("x",1225))*(step+eased)/5.
                hop_lift=72.*math.sin(math.pi*phase_hop)**2
            gy = pp.get("y", 560) + (pp.get("y1", pp.get("y", 560)) - pp.get("y", 560)) * u
            sx = ((gx - cx) * z) * pz + W / 2
            sy = ((gy - cy) * z) * pz + H / 2
            al = .95 if pp.get("key_chase") else (.89 if pp.get("pursuit") else .88 * min(1.0,u*5) * min(1.0,(1-u)*5))
            from drama_rescue_art import spirit, key_ring, costumed_spirit
            size = pp.get("size",1.0)*z*pz*.9
            key_run=bool(pp.get("key_run") and pp.get("variant")=="tuyul")
            if pp.get("guard_remain") or pp.get("pocong_hop_exit"):
                al=.88 * min(1.,u*5)
            if pp.get("key_chase"):
                # With no movement out of the frame, never fade a solid running figure.
                al=.88
            key_anchor={}
            startled=bool(pp.get("honde_cameo") and (lead+1.12<=elapsed<lead+1.65 or lead+4.86<=elapsed<lead+5.15))
            tease=bool(pp.get("comedy_hold") or pp.get("tease_then_run") and elapsed<(lead+1.12 if pp.get("honde_cameo") else .65 if phase=="drop" else .9))
            release=((lead+4.9)/(f["t1"]-f["t0"])) if pp.get("honde_cameo") else 1.1 if phase=="escape" else .53 if phase=="drop" else .57 if pp.get("tease_then_run") else .74
            landed=((lead+5.8)/(f["t1"]-f["t0"])) if pp.get("honde_cameo") else .77 if phase=="drop" else .82 if pp.get("tease_then_run") else .89
            face=-1 if tease or (not pp.get("tease_then_run") and pp.get("key_chase") and 2.5/6.5<u<4./6.5) else 1
            # V8 guard apparitions use the very same articulated human rig as the
            # doctors/nurses, with original ghost costume. Plant on corridor floor.
            costumed = False
            if S.get("horror_v8_visuals") and pp.get("variant") in ("kuntilanak","sundel_bolong_merah","pocong_merah","pocong"):
                fy = ((934-hop_lift-cy)*z)*pz+H/2
                gaze = (-1 if pp.get("flip") else 1)
                # The three guards look toward Iqbal on their left, except the
                # rightward pair's individual apparition looks back at the witnesses.
                if pp.get("rescue_group"):
                    gaze = 1 if pp.get("pocong_hop_exit") else -1
                costumed=costumed_spirit(frame,pp["variant"],sx,fy,PPU*z*pz*.84,t-f["t0"],al,
                                         direction=gaze,authored_size=pp.get("size",1.0),
                                         voice_mouth=_ep25_ghost_mouth(S,pp["variant"],t))
            if not costumed and not spirit(frame,pp.get("variant"),sx,sy,size,t,al,authored_size=pp.get("size",1.0),key_run=key_run,carry_keys=key_run and u<release,key_anchor_out=key_anchor,
                          ground_y=((pp.get("ground_y",934)+(10 if pp.get("tease_then_run") else 0)-cy)*z)*pz+H/2 if key_run else None,
                          key_direction=face,run_distance=max(0.,ghost_world(elapsed)-ghost_world(0.)) if pp.get("tease_then_run") else None,
                          taunt=tease,startled=startled,inline_key=not pp.get("tease_then_run"), speaking=speaking_level(S,"tuyul_voice",t)[0] if pp.get("comedy_hold") or pp.get("comedy_drop") else 0.):
                drama_ghost.draw_ghost(frame,sx,sy,size,t,pp.get("mood","spooky"),al,
                                       pp.get("flip",False),pp.get("look",0.0))
            if pp.get("honde_cameo"):
                # Same end-turn column visibly occludes Tuyul only AFTER bump and recoil.
                from drama_side_hall import HALL_END
                edge=round(HALL_END-side_hall_offset(S,t))
                if elapsed>=lead+5.6 and frame.mode=="RGBA" and edge<frame.width:
                    a=frame.getchannel("A")
                    ImageDraw.Draw(a).rectangle((max(0,edge),0,frame.width,frame.height),fill=0)
                    frame.putalpha(a)
                # Brief painted impact star at the real wall contact, not full-frame shake.
                if lead+4.86<=elapsed<=lead+5.13:
                    d0=ImageDraw.Draw(frame,"RGBA")
                    q=12+12*math.sin(math.pi*(elapsed-lead-4.86)/.27)
                    px=edge-12;py=773
                    d0.line((px-q,py,px+q,py),fill=(239,207,96,255),width=5)
                    d0.line((px,py-q,px,py+q),fill=(239,207,96,255),width=5)
                    d0.line((px-q*.7,py-q*.7,px+q*.7,py+q*.7),fill=(239,207,96,255),width=4)
            if pp.get("tease_then_run") and u<release and key_anchor:
                key_ring(ImageDraw.Draw(frame,"RGBA"),key_anchor["x"],key_anchor["y"],1.25)
            if key_run and u>=release and (t<f["t0"]+lead+5.8 if pp.get("honde_cameo") else not pp.get("key_chase") or u<landed):
                # One real key follows a ballistic arc from the release point to the fixed tray.
                drop=min(1.0,(u-release)/(landed-release))
                rest_x=pp["key_rest_x"]-(side_hall_offset(S,t) if phase else 0.)
                ex=((rest_x-cx)*z)*pz+W/2; ey=((pp["key_rest_y"]-cy)*z)*pz+H/2
                start_x=key_anchor.get('x',sx)
                if pp.get("tease_then_run"):
                    start_x+=((ghost_x(release*(f["t1"]-f["t0"]))-gx)*z)*pz
                kx=start_x*(1-drop)+ex*drop
                ky=key_anchor.get('y',sy)*(1-drop)+ey*drop-75*z*pz*math.sin(math.pi*drop)
                key_ring(ImageDraw.Draw(frame,"RGBA"),kx,ky,1.25 if pp.get("key_chase") else key_anchor.get('scale',max(.45,z*pz)))
            d = ImageDraw.Draw(frame, "RGBA")
        elif k == "text":
            txt_, fs_ = f["p"]["text"], 54
            f2 = _font(FONT_B, fs_)
            while fs_ > 30 and d.textlength(txt_, font=f2) > W - 120:
                fs_ -= 4
                f2 = _font(FONT_B, fs_)
            tw_ = d.textlength(txt_, font=f2)
            cx_ = min(W - 380, W - 60 - tw_ / 2)   # never run off the right edge (BT-40)
            a = int(255 * min(1, u * 4) * min(1, (1 - u) * 4))
            d.text((cx_, H - 250), txt_, font=f2, fill=(255, 255, 255, a), anchor="mm",
                   stroke_width=5, stroke_fill=(20, 16, 18, a))


def bersambung(frame, u):
    g = ImageEnhance.Color(frame).enhance(0.35)
    g = ImageEnhance.Brightness(g).enhance(0.75)
    frame.paste(g)
    d = ImageDraw.Draw(frame)
    slide = ease(min(1, u * 3))
    f = _font(FONT_T, 150)
    x = -700 + (W / 2 + 700) * slide
    _outlined_text(d, (x, H / 2 - 40), EPMETA.get("cont") or "BERSAMBUNG...", f, (255, 214, 70), 10)
    if u > 0.35:
        f2 = _font(FONT_B, 54)
        _outlined_text(d, (W / 2, H / 2 + 100), EPMETA.get("next") or "Nantikan Part 2!", f2, (255, 255, 255), 6)


def render_title(t, S):
    u = t - S["t0"]
    cx, cy, z = clamp_cam(960, 540, 1.0 + 0.03 * u)
    fr = bg_view(S["bg"], cx, cy, z)
    d = ImageDraw.Draw(fr, "RGBA")
    d.rectangle([0, 0, W, H], fill=(20, 16, 30, 90))
    p1 = ease(min(1, u / 0.5))
    meta = (_EP or {}).get("meta") or {}
    ttl = meta.get("title", "Paket Misterius").upper()
    fs = 170
    while fs > 60 and ImageDraw.Draw(Image.new("L", (1, 1))).textlength(ttl, font=_font(FONT_T, fs)) > W - 160:
        fs -= 6
    f = _font(FONT_T, int(fs * (0.6 + 0.4 * p1)))
    _outlined_text(d, (W / 2, 380), ttl, f, (255, 214, 70), 12)
    if u > 0.5:
        p2 = ease(min(1, (u - 0.5) / 0.4))
        f2 = _font(FONT_T, int(90 * p2) + 1)
        _outlined_text(d, (W / 2, 540), (meta.get('part') if isinstance(meta.get('part'), str) else f"PART {meta.get('part', 1)}"), f2, (255, 255, 255), 8)
    if u > 1.0:
        # cast pop-in line-up
        order = [c for c in meta.get("cast", ["ujang", "ningsih", "harjo", "bayu", "dewi"]) if c not in GHOST_IDS]   # ghost never in the opening line-up
        for i, cid in enumerate(order):
            pu = ease(min(1, (u - 1.0 - i * 0.12) / 0.3))
            if pu <= 0:
                continue
            x = W / 2 + (i - (len(order) - 1) / 2) * 300
            R.draw_character(fr, cid, PPU * 0.62, x, H - 6 + (1 - pu) * 420,
                             dict(expr="happy" if i % 2 == 0 else "normal", hands=R.GESTURES["wave_r" if i == 3 else "idle"],
                                  hand_kind=("open", "fist") if i == 3 else ("fist", "fist"), turn=0.0,
                                  blink=False))
    f3 = _font(FONT_B, 40)
    _outlined_text(d, (W / 2, 640), f"Animasi Drama Komedi • {meta.get('series', 'Gang Kenari')}", f3, (255, 255, 255), 5)
    return fr


def render_end(t, S):
    u = t - S["t0"]
    fr = bg_view(S["bg"], 960, 540, 1.0).filter(ImageFilter.GaussianBlur(6))
    d = ImageDraw.Draw(fr, "RGBA")
    d.rectangle([0, 0, W, H], fill=(20, 16, 30, 110))
    endm = ((_EP or {}).get("meta") or {}).get("end")
    _et = endm["title"] if endm else "ISI PAKETNYA APA, YA?"
    _sz = 96
    f = _font(FONT_T, _sz)
    while d.textlength(_et, font=f) > W - 160 and _sz > 52:
        _sz -= 4
        f = _font(FONT_T, _sz)
    _outlined_text(d, (W / 2, 200), _et, f, (255, 214, 70), 9)
    f2 = _font(FONT_B, 50)
    _outlined_text(d, (W / 2, 320), endm["sub"] if endm else "Tulis tebakanmu di kolom komentar!", f2, (255, 255, 255), 5)
    # subscribe + like buttons (generic, animated)
    pulse = 1 + 0.06 * math.sin(u * 6)
    bw, bh = 420 * pulse, 110 * pulse
    d.rounded_rectangle([W / 2 - bw - 30, 430, W / 2 - 30, 430 + bh], radius=30, fill=(222, 40, 40), outline=(20, 16, 18), width=6)
    _outlined_text(d, (W / 2 - 30 - bw / 2, 430 + bh / 2), "SUBSCRIBE", _font(FONT_T, 64 * pulse), (255, 255, 255), 4)
    d.rounded_rectangle([W / 2 + 30, 430, W / 2 + 30 + bw * 0.7, 430 + bh], radius=30, fill=(40, 120, 200), outline=(20, 16, 18), width=6)
    _outlined_text(d, (W / 2 + 30 + bw * 0.35, 430 + bh / 2), "LIKE", _font(FONT_T, 64 * pulse), (255, 255, 255), 4)
    # box + cast
    order = endm["cast"] if endm else [("harjo", "worried"), ("ningsih", "smug"), ("bayu", "happy"), ("dewi", "smug"), ("ujang", "normal")]
    for i, (cid, e) in enumerate(order):
        x = W / 2 + (i - (len(order) - 1) / 2) * (330 if len(order) > 4 else 420)
        v = 0.0
        R.draw_character(fr, cid, PPU * (0.92 if endm else 0.7), x, H + (150 if endm else 60), dict(expr=e, hands=R.GESTURES["idle"], turn=0.0,
                                                             bob=0.6 * math.sin(u * 4 + i)))
    if not endm:
        spr = R.prop_sprite("box", round(PPU * 1.6, 2))
        R._paste_rot(fr, spr[0], spr[1], 6 * math.sin(u * 20) if (u % 2) < 0.5 else 0, (W / 2, 850))
        f3 = _font(FONT_T, 90)
        _outlined_text(d, (W / 2 + 120, 700), "?", f3, (255, 214, 70), 7)
    return fr


def render_card(t, S):
    """Time-skip card ("MALAM HARINYA...") over the blurred, graded set.
    style='black': a full black card with the caption (t772u travel / boarding alternative)."""
    u = t - S["t0"]
    dur = S["t1"] - S["t0"]
    if S.get("style") == "black":
        fr = Image.new("RGB", (W, H), (8, 8, 12))
        d = ImageDraw.Draw(fr, "RGBA")
        a = min(1.0, u / 0.30) * min(1.0, (dur - u) / 0.30)
        pop = ease_out_back(min(1.0, u / 0.40))
        txt = S["text"]
        words = txt.split()
        lines = [txt]
        if d.textlength(txt, font=_font(FONT_T, 72)) > W - 200 and len(words) > 4:
            best = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
            lines = [" ".join(words[:best]), " ".join(words[best:])]
        size = 72
        while size > 36 and max(d.textlength(l, font=_font(FONT_T, size)) for l in lines) > W - 200:
            size -= 4
        col = (255, 214, 70, int(255 * a))
        for i, l in enumerate(lines):
            _outlined_text(d, (W / 2, H / 2 + (i - (len(lines) - 1) / 2) * (size * 1.25)),
                           l, _font(FONT_T, int(size * (0.7 + 0.3 * pop))), (255, 214, 70), 8)
        return fr
    fr = bg_view(S["bg"], 960, 540, 1.0 + 0.02 * u)
    if S.get("grade"):
        fr = apply_grade(fr, S, (960, 540, 1.0 + 0.02 * u), {}, {})
    fr = fr.filter(ImageFilter.GaussianBlur(5))
    d = ImageDraw.Draw(fr, "RGBA")
    a = min(1.0, u / 0.35) * min(1.0, (dur - u) / 0.35)
    d.rectangle([0, 0, W, H], fill=(10, 8, 20, int(90 * a)))
    pop = ease_out_back(min(1.0, u / 0.45))
    txt = S["text"]
    lines = [txt]
    f = _font(FONT_T, 120)
    if d.textlength(txt, font=f) > W - 200:      # long card (recap): wrap to two lines and shrink to fit
        words = txt.split()
        best = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))), default=0)
        lines = [" ".join(words[:best]), " ".join(words[best:])] if best else [txt]
    size = 120
    while size > 44 and max(d.textlength(l, font=_font(FONT_T, size)) for l in lines) > W - 200:
        size -= 6
    size = int(size * (pop if len(lines) == 1 else 1.0)) + 1
    for i, l in enumerate(lines):
        _outlined_text(d, (W / 2, H / 2 + (i - (len(lines) - 1) / 2) * (size * 1.25)), l, _font(FONT_T, size), (255, 214, 70), 10)
    return fr


LAMPS = {"kos_teras": (1000, 212), "gudang": (960, 222)}
LAMPS.update(SETS_X.LAMPS)


def apply_grade(fr, S, cam, states, anchors):
    """Night / dim-room lighting: cool dark grade, warm glow around the set's lamp and a
    flashlight beam from any actor holding the 'senter' (applied in base-camera space)."""
    g = S.get("grade")
    if not g:
        return fr
    cx, cy, z = cam
    a = np.asarray(fr, dtype=np.float32)
    h, w = a.shape[:2]
    mul = np.array((0.38, 0.44, 0.70) if g == "night" else (0.72, 0.70, 0.78), np.float32)
    out = a * mul
    yy, xx = np.mgrid[0:h:4, 0:w:4]
    lx, ly = LAMPS.get(S["bg"], (960, 200))
    sx, sy = (lx - cx) * z + W / 2, (ly - cy) * z + H / 2
    r = (420 if g == "night" else 700) * z
    glow = np.exp(-(((xx - sx) ** 2 + (yy - sy) ** 2) / (r * r)))
    beam = np.zeros_like(glow)
    for cid, st in states.items():
        if st.get("prop") == "senter" and cid in anchors:
            hx, hy = anchors[cid]["hand_r"]
            dirn = 1.0 if st.get("look", 1.0) >= 0 else -1.0
            dx, dy = (xx - hx) * dirn, yy - hy
            ang = np.abs(np.arctan2(dy, np.maximum(dx, 1e-3)))
            L = np.hypot(dx, dy)
            m = (dx > 0) * np.clip((0.26 - ang) / 0.08, 0, 1) * np.clip(1.0 - L / (1500 * z), 0, 1)
            beam = np.maximum(beam, m)
    glow = np.repeat(np.repeat(glow, 4, 0), 4, 1)[:h, :w, None]
    beam = np.repeat(np.repeat(beam, 4, 0), 4, 1)[:h, :w, None]
    warm = np.array((255, 214, 150), np.float32)
    lit = a * (1.0 if g == "night" else 1.02)
    out = out * (1 - glow * 0.55) + lit * glow * 0.55 + warm * glow * (0.10 if g == "night" else 0.05)
    out = out * (1 - beam * 0.75) + (lit * 1.04 + 18) * beam * 0.75
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def _arc_torch_left(S,cid):
    actor=S.get("actors",{}).get(cid,{})
    steps=S.get("walks",{}).get(cid,())
    if steps:
        first=steps[0]
        if abs(first[3]-first[2])>60: return first[3]<first[2]
    return actor.get("x0",0)>1230

def _ep25_chase_route(S):
    return bool(S.get("horror_v8_visuals") and (S.get("world") or {}).get("map")=="hospital"
                and S["world"].get("location")=="west_chase")


def _ep25_pair_camera(S):
    return _ep25_chase_route(S) and set(S.get("actors",{}))=={"bayu","suzuki"}


def _ep25_project(S,t,x,y):
    if not (_ep25_pair_camera(S) or S.get("hospital_follow_group") or S.get("bait_pair_world") or _rescue_corridor_camera(S)): return x,y,1.
    xs=[actor_x(S,c,t) for c in S["actors"]]
    center=(min(xs)+max(xs))/2.
    z=.90
    return (x-center)*z+W/2., (y-540.)*z+H/2., z


def _ep25_hidden_torches(S,t):
    return bool(S.get("hide_all_torches") or (_ep25_pair_camera(S) and S.get("source_scene") in (2,18)))


def _ep25_flicker_gain(S,t):
    if not _ep25_chase_route(S):return 1.
    active=[f for f in S["fx"] if f["kind"]=="flicker" and f["t0"]<=t<f["t1"]]
    labels={f.get("p",{}).get("label") for f in active}
    if "ep25_flashlights_restore" in labels:return 1.
    if "ep25_flashlights_hold" in labels:return 0.
    f=next((f for f in active if f.get("p",{}).get("label")=="ep25_flashlights_three"),None)
    if not f:return 1.
    u=(t-f["t0"])/max(.001,f["t1"]-f["t0"])
    # Two failed flashes, a longer blackout, and the third stable restoration.
    return .0 if (.11<=u<.20 or .29<=u<.38 or .53<=u<.91) else 1.


def _ep25_chase_position(S,f,t):
    p=f["p"];u=max(0.,min(1.,(t-f["t0"])/max(.001,f["t1"]-f["t0"])))
    ids=[cid for cid in ("bayu","suzuki") if cid in S["actors"]]
    if not ids:return None
    xs=[actor_x(S,c,t) for c in ids]
    moving,_,direction,_,_=walking(S,ids[0],t)
    if not direction:
        steps=S["walks"].get(ids[0],())
        direction=-1 if steps and steps[0][3]<steps[0][2] else 1
    a=max(330.,min(4000.,float(p.get("x0",430))))
    b=max(330.,min(4000.,float(p.get("x1",a))))
    side=p.get("side","behind")
    # A pursuit cue may outlast its scene: use actual travel to advance its gap,
    # not a short FX timer that erases a ghost before she leaves the camera.
    if side=="behind" and S.get("source_scene") in (11,12,13,14):
        steps=S["walks"].get(ids[0],())
        if steps:
            step=steps[0]
            distance=abs(step[3]-step[2])
            if distance>0.: u=max(0.,min(1.,abs(actor_x(S,ids[0],t)-step[2])/distance))
    gap=a+(b-a)*u
    if side=="pass":
        return (max(xs)+gap,1,True)
    if p.get("ghost")=="kuntilanak" and side=="front":
        # First sight: fixed RIGHT ahead, independent of the later leftward escape.
        from drama_master_world import camera_offset
        fixed=max(actor_x(S,c,S["t0"]) for c in ids)+a+camera_offset(S["world"],S,S["t0"],actor_x)
        return (fixed-camera_offset(S["world"],S,t,actor_x),-1,False)
    if side=="front":
        return ((max(xs)+gap if direction>0 else min(xs)-gap),-direction,False)
    return ((min(xs)-gap if direction>0 else max(xs)+gap),direction,moving)


def _ep25_ghost_mouth(S,variant,t):
    if not _ep25_chase_route(S):return None
    cid={"kuntilanak":"kunti","sundel_bolong_merah":"sundel_voice"}.get(variant)
    if not cid:return None
    level,active=speaking_level(S,cid,t)
    if not active:return 0
    return 0 if level<.075 else max(1,min(5,1+round(level*4.)))


def _ep25_draw_pursuit(frame,S,t):
    if not _ep25_chase_route(S) or _ep25_flicker_gain(S,t)<.5:return
    from drama_rescue_art import costumed_spirit
    for f in S["fx"]:
        if f["kind"]!="chase" or f.get("p",{}).get("ghost") not in ("kuntilanak","sundel_bolong_merah"):
            continue
        if not f["t0"]<=t<f["t1"]:continue
        result=_ep25_chase_position(S,f,t)
        if result is None:continue
        x,d,moving=result
        x,y,z=_ep25_project(S,t,x,934.)
        variant=f["p"]["ghost"]
        side=f["p"].get("side","behind")
        elapsed=t-f["t0"]
        pass_walk=variant=="kuntilanak" and side=="pass"
        first_kunti=variant=="kuntilanak" and side=="front"
        red_reveal=variant=="sundel_bolong_merah" and S.get("source_scene") in (10,15)
        # The old Wi-Fi ghost entered as a soft, flickering wall shadow.
        # Reveal from shadow to the approved costumed rig, not a hard pop.
        fade=max(0.,min(1.,elapsed/(.70 if first_kunti else .68))) if first_kunti or red_reveal else 1.
        fade=fade*fade*(3.-2.*fade)
        alpha=.91*(.10+.90*fade) if first_kunti or red_reveal else .91
        if -320<x<W+320:
            costumed_spirit(frame,variant,x,y,PPU*.84*z,elapsed,alpha,
                            direction=d,authored_size=1.,running=moving and not pass_walk,walking=pass_walk,
                            shadow_mix=(1.-fade if first_kunti or red_reveal else 0.),
                            voice_mouth=_ep25_ghost_mouth(S,variant,t))


_BAIT_GHOSTS = {"sundel_bolong_merah":430., "kuntilanak":770.}
_BAIT_CABINET_X = 24460.
_BAIT_CABINET_WIDTH = 930.

def _bayu24_pursuit_contract(S):
    n=S["source_scene"]
    if n in (1,2,3):
        ch=[f for f in S["fx"] if f["kind"]=="chase"]
        if (len(ch)!=2 or {f["p"].get("ghost") for f in ch}!=set(_BAIT_GHOSTS)
            or any(f["p"].get("side")!="behind" or f["t0"]>S["t0"]+.05 or f["t1"]<S["t1"]-.15 for f in ch)):
            raise ValueError("Bayu24 pursuit must continuously follow both runners")
    if n==4:
        if "bait_lights_off_time" not in S:
            raise ValueError("Bayu24 pursuit hide requires synchronized light stop")
        seats, stands=[],[]
        for c in ("bayu","suzuki"):
            keys=S["actors"][c]["pose"].keys
            seat=[t for t,v in keys if v=="sit" and t>=S["bait_lights_off_time"]]
            stand=[t for t,v in keys if v=="stand" and t>=S["bait_lights_off_time"]]
            if len(seat)!=1 or len(stand)!=1 or stand[0]<=seat[0]:
                raise ValueError("Bayu24 hide requires one crouch and release for each runner")
            seats+=seat; stands+=stand
        S["bait_ghost_pass_start"]=max(seats)+.35
        S["bait_ghost_pass_end"]=S["bait_ghost_pass_start"]+6.
        if min(stands)<S["bait_ghost_pass_end"] or max(stands)+.32>S["t1"]:
            raise ValueError("Bayu24 cannot rise before ghosts have physically passed")

def _bayu24_pursuer_x(S,variant,t):
    n=S["source_scene"]
    if n not in (1,2,3,4):return None
    if n<4:
        a,b,x0,x1=S["walks"]["suzuki"][0]
        u=max(0.,min(1.,(t-a)/(b-a)))
        return actor_x(S,"suzuki",t)+_BAIT_GHOSTS[variant]+20.*(n-1+u)
    # Continuous at the scene join: slow as they search for the now-quiet
    # source, then move left past the crouched pair without timer/fade removal.
    begin=S["bait_ghost_pass_start"]
    x=1260.+_BAIT_GHOSTS[variant]+60.
    if t<begin:
        u=max(0.,min(1.,(t-S["t0"])/max(.1,begin-S["t0"])))
        return x-150.*u
    return x-150.-500.*(t-begin)

def _bayu24_draw_pursuit(frame,S,t):
    from drama_rescue_art import costumed_spirit
    for variant in _BAIT_GHOSTS:
        x=_bayu24_pursuer_x(S,variant,t)
        if x is None:continue
        x,y,z=_ep25_project(S,t,x,934.)
        if -320<x<W+320:
            elapsed=t-S["t0"]+3.15*(S["source_scene"]-1)
            costumed_spirit(frame,variant,x,y,PPU*.84*z,elapsed,.91,
                            direction=-1,running=S["source_scene"]!=4,
                            walking=S["source_scene"]==4,voice_mouth=0)

def _bayu24_cabinet(fr,S,t):
    # Fixed in world, from approach through the eventual return. Solid front
    # extends just below planted feet and above fully crouched heads.
    from drama_master_world import camera_offset
    off=camera_offset(S["world"],S,t,actor_x)
    x,y,z=_ep25_project(S,t,_BAIT_CABINET_X-off,0.)
    if x>W or x+_BAIT_CABINET_WIDTH*z<0:return
    layer=Image.new("RGBA",(930,1080))
    d=ImageDraw.Draw(layer)
    d.rectangle((10,363,920,1020),fill=(40,43,42),outline=(18,21,21),width=7)
    d.rectangle((25,379,905,1007),fill=(69,73,70),outline=(32,36,34),width=5)
    for left in (34,475):
        d.rectangle((left,393,left+420,995),fill=(60,64,61),outline=(39,42,40),width=5)
        d.rounded_rectangle((left+175,443,left+255,457),5,fill=(104,109,105),outline=(32,36,34),width=3)
    d.rectangle((0,353,929,376),fill=(86,90,84),outline=(23,26,25),width=4)
    layer=layer.resize((round(930*z),round(1080*z)),Image.Resampling.BICUBIC)
    fr.paste(layer,(round(x),round(y)),layer)


def light_only_frame(fr, S, t, anchors, zoom, ambient=0.0, ghost_layer=None, ara_layer=None):
    """Black outside the physical lights; no ambient lamp, logo or post overlay."""
    active = [(cue, anchors[cue["target"]]["hand_r"])
              for cue in S["fx"] if cue["kind"] == "flashlight_on" and cue["t0"] <= t < S["t1"]
              and "hand_r" in anchors.get(cue["target"], {})]
    if _ep25_hidden_torches(S,t): active=[]
    if "bait_lights_off_time" in S and t >= S["bait_lights_off_time"]:
        active=[]  # same authored instant as the diegetic music stop
    if not active and not S.get("external_torch") and not ((S.get("horror_v8_visuals") or S.get("bait_pair_world") or S.get("bayu24_ara")) and (ghost_layer is not None or ara_layer is not None)):
        return (fr.point(lambda x: round(x * ambient)).convert("RGB")
                if ambient else Image.new("RGB", fr.size))
    w, h = fr.size
    yy, xx = np.ogrid[0:h:4, 0:w:4]
    rgb_light = np.full(((h + 3) // 4, (w + 3) // 4, 3), ambient, np.float32)
    for cue, (hx, hy) in active:
        torch = cue["p"]["device"] == "torch"
        age = t - cue["t0"]
        long_torch = torch and (cue["target"] == "iqbal" or (S.get("arc_blackout") and cue["target"] == "suzuki"))
        pitch = .09 if long_torch else (.17 if torch else .26)
        if (S.get("rail_camera") or {}).get("walk_into_depth"):
            # Searching a dark floor: show the staggered footfalls in the existing beams.
            pitch = .21 if torch else .25
        theta = pitch if S.get("arc_blackout") else pitch + (0.07 if torch else 0.045) * math.sin(age * 1.48)
        if S.get("side_hall"):
            who=cue["target"]
            active_move,_,direction,_,_=walking(S,who,t)
            key_chase=any(f["kind"]=="ghost" and (f.get("p") or {}).get("key_chase") for f in S["fx"])
            pickup=S["side_hall"].get("key_rest")
            door_active=any(f["kind"]=="inspection_door" and f["t0"]<=t<f["t1"] for f in S["fx"])
            left=((pickup or door_active) and who=="suzuki" or (active_move and direction<0)) and not key_chase
            # Aim Bayu's phone toward Suzuki and the jamb when stationary, and keep
            # the ghost's entire planted body within the wider torch cone.
            if key_chase: pitch=.21 if torch else .18
            else: pitch=.05 if door_active or pickup else .13
            theta=math.pi-pitch if left else pitch
            aim=None
            if door_active:
                fx=next(f for f in S["fx"] if f["kind"]=="inspection_door" and f["t0"]<=t<f["t1"])
                from drama_side_hall import door_world,LOCK_HANDLE_Y
                door_x=door_world(fx["p"].get("label"))
                aim=(door_x-side_hall_offset(S,t)+154,LOCK_HANDLE_Y)
                if fx.get("p",{}).get("reveal_tuyul") and who=="bayu":
                    u=(t-fx["t0"])/(fx["t1"]-fx["t0"])
                    if u>=.48:
                        from drama_side_hall import door_tuyul_position
                        tx,ty,_=door_tuyul_position(u,side_hall_offset(S,t))
                        aim=(tx,ty-95)
            elif any(f["kind"]=="inspection_door" and f.get("p",{}).get("reveal_tuyul") and t>=f["t1"] for f in S["fx"]):
                from drama_side_hall import door_tuyul_position
                tx,ty,_=door_tuyul_position(1.,side_hall_offset(S,t));aim=(tx,ty-95)
            elif pickup:
                from drama_side_hall import TRAY_WORLD_X,TRAY_Y,PICK_CONTACT
                fx=next((f for f in S["fx"] if f["kind"]=="key_pickup"),None)
                if fx and t<fx["t0"]+PICK_CONTACT+1:
                    aim=(TRAY_WORLD_X-side_hall_offset(S,t),TRAY_Y)
                else:
                    aim=(actor_x(S,"suzuki",t)-80,actor_y(S,"suzuki",t)-245)
            elif who=="bayu" and any(f["kind"]=="angkot_window" and f.get("p",{}).get("label")=="honde-west-glass" and f["t0"]<=t<f["t1"] and not active_move for f in S["fx"]):
                from drama_side_hall import HONDE_WINDOW
                aim=((HONDE_WINDOW[0]+HONDE_WINDOW[2])/2-side_hall_offset(S,t),460)
            elif S["side_hall"].get("inspect_star") and not active_move:
                aim=(9150-side_hall_offset(S,t)+75,340)
            if aim is not None:
                theta=math.atan2(aim[1]-hy,aim[0]-hx)
        elif S.get("arc_blackout") and torch and _arc_torch_left(S,cue["target"]):
            theta=math.pi-theta

        if _ep25_chase_route(S):
            who=cue["target"]
            moving,_,direction,_,_=walking(S,who,t)
            if moving and direction<0:theta=math.pi-pitch
            if _ep25_crouch(S,who,t)>.05:theta=math.pi/2
            else:
                aim_fx=next((f for f in S["fx"] if f["kind"]=="chase" and f["p"].get("ghost")
                             and (f["p"].get("side")=="front" or S.get("source_scene")==10)
                             and f["t0"]<=t<f["t1"]),None)
                if aim_fx and not moving:
                    pos=_ep25_chase_position(S,aim_fx,t)
                    if pos:
                        tx,ty,_=_ep25_project(S,t,pos[0],630.)
                        target=math.atan2(ty-hy,tx-hx)
                        u=min(1.,max(0.,(t-aim_fx["t0"])/.38))
                        theta+=math.atan2(math.sin(target-theta),math.cos(target-theta))*u
        from drama_finale_torch import directive
        master_torch=directive(S,cue["target"],t,actor_x,current_speaker) if torch else None
        if master_torch and not _ep25_chase_route(S):theta=master_torch[0]
        hx += (-1 if math.cos(theta)<0 else 1) * (15 if torch else 6) * zoom
        hy -= (1 if torch else 11) * zoom
        dx, dy = xx - hx, yy - hy
        along = dx * math.cos(theta) + dy * math.sin(theta)
        across = abs(-dx * math.sin(theta) + dy * math.cos(theta))
        dist = np.hypot(dx, dy)
        spread = (.25 * (2 if S.get("iqbal_wide_torch") or S.get("arc_blackout") else 1)) if long_torch else (.31 if torch else .51)
        if S.get("side_hall"): spread=max(spread,.60 if torch else .45)
        if master_torch and not _ep25_chase_route(S):spread=master_torch[1]
        reach = (2240 if long_torch else (1570 if torch else 780)) * zoom
        if _ep25_chase_route(S) and _ep25_crouch(S,cue["target"],t)>.05:reach=min(reach,450.)
        cone = np.clip((spread - across / np.maximum(along, 1.0)) / 0.105, 0, 1)
        radial = np.clip((reach - dist) / (reach * 0.27), 0, 1) / (1 + (dist / (reach * 0.77)) ** 2)
        m = (along > 0) * cone * radial * (1.40 if long_torch else (1.19 if torch else .91))
        if S.get("side_hall"):
            # Soft reflected spill from the actual hand-held lamp; show the owner and
            # nearby handles without illuminating the whole room.
            m=m+(.38 if torch else .31)*np.exp(-((dx/205)**2+(dy/275)**2))
            # Local bounced light at the actual flashlight aim; preserve darkness elsewhere.
            if aim is not None:
                bounce=.62 if torch else .46
                m+=bounce*np.exp(-(((xx-aim[0])/145)**2+((yy-aim[1])/210)**2))
        tint = np.asarray((1.0, 0.95, 0.79) if torch else (0.80, 0.90, 1.0), np.float32)
        rgb_light += m[..., None] * tint * (_ep25_flicker_gain(S,t) if cue["target"] in ("bayu","suzuki") else 1.)
    if S.get("external_torch"):
        # Iqbal is off-camera RIGHT in this exact reverse cutaway; no ghost
        # owns a lamp. Fixed offscreen source, finite cone and distance falloff.
        # Keep the room dark beyond the cone; no full-frame brightness effect.
        hx,hy=w*1.08,h*.51
        along=hx-xx
        across=abs(yy-hy)
        dist=np.hypot(along,across)
        reach=w*1.24
        cone=np.clip((.69-across/np.maximum(along,1.))/.13,0,1)
        radial=np.clip((reach-dist)/(reach*.22),0,1)/(1+(dist/(reach*.84))**2)
        m=(along>0)*cone*radial*1.38
        rgb_light+=m[...,None]*np.asarray((1.,.95,.79),np.float32)
    # Passing Honde has its own exterior running lights behind glass. Local
    # illumination is bounded to the fixed panes; no light across the dark ward.
    if S.get("side_hall"):
        cameo=next((f for f in S["fx"] if f["kind"]=="angkot_window" and f.get("p",{}).get("label")=="honde-west-glass" and f["t0"]<=t<f["t1"]),None)
        if cameo:
            u=(t-cameo["t0"])/(cameo["t1"]-cameo["t0"])
            arrive,depart=(.34,.94) if cameo["p"].get("natural_pass") else (.19,.84)
            if arrive<u<depart:
                from drama_side_hall import HONDE_WINDOW
                wx0,wy0,wx1,wy1=HONDE_WINDOW
                off=side_hall_offset(S,t);x0,x1=wx0-off,wx1-off
                mid=(x0+x1)/2;my=(wy0+wy1)/2
                panes=((x0+8,wy0+8,mid-7,my-7),(mid+7,wy0+8,x1-8,my-7),
                       (x0+8,my+7,mid-7,wy1-8),(mid+7,my+7,x1-8,wy1-8))
                glass=np.zeros_like(xx+yy,dtype=bool)
                for a,b,c,d in panes:glass|=(xx>=a)&(xx<=c)&(yy>=b)&(yy<=d)
                # Glass lighting belongs behind the cast. A crossing head must
                # never look as though window mullions are painted onto its face.
                for an in anchors.values():
                    if "head" in an:
                        hx,hy=an["head"]
                        glass &= ((xx-hx)/205)**2+((yy-hy)/245)**2>1.
                rgb_light+=glass[...,None]*.75*np.asarray((.83,.92,1.),np.float32)
    illumination = np.repeat(np.repeat(rgb_light, 4, axis=0), 4, axis=1)[:h, :w]
    if S.get("arc_blackout"): illumination=np.minimum(illumination,1.02)
    scene = np.asarray(fr.convert("RGB"), dtype=np.float32)
    if S.get("horror_v8_visuals") or S.get("bait_pair_world") or S.get("rescue_doll_transfer") or S.get("bayu24_ara"):
        # Keep the ROOM as dark as before. Only the apparition pixels have a
        # local visibility floor, never a halo or increased room illumination.
        scene = scene * illumination
        for layer, opacity, local_floor in ((ghost_layer, 1.0, .35), (ara_layer, .80, .58)):
            if layer is None: continue
            ghost = np.asarray(layer, dtype=np.float32)
            alpha = ghost[:, :, 3:] / 255 * opacity
            colours = ghost[:, :, :3] * np.maximum(illumination, local_floor)
            scene = scene * (1 - alpha) + colours * alpha
        return Image.fromarray(np.clip(scene, 0, 255).astype(np.uint8))
    if ghost_layer is not None:
        ghost = np.asarray(ghost_layer, dtype=np.float32)
        lit_mask = np.clip((illumination.max(axis=2, keepdims=True) - ambient) * 3.2, 0, 1)
        alpha = ghost[:, :, 3:] / 255 * lit_mask
        scene = scene * (1 - alpha) + ghost[:, :, :3] * alpha
    return Image.fromarray(np.clip(scene * illumination, 0, 255).astype(np.uint8))


def _draw_glitch(fr, ident, ppu, sx, sy, st, u, t):
    """Flicker/glitch-in: random dropped frames, horizontal jitter, red/cyan channel split and slice tearing."""
    k = int(t * 30)
    rnd = random.Random(k * 7919)
    if u < 0.75 and rnd.random() < 0.35 * (1 - u):        # dropped frames (she blinks in and out)
        return R.draw_character(Image.new("RGBA", fr.size), ident, ppu, sx, sy, st)
    layer = Image.new("RGBA", fr.size, (0, 0, 0, 0))
    an = R.draw_character(layer, ident, ppu, sx + rnd.uniform(-14, 14) * (1 - u), sy, st)
    amp = int(18 * (1 - u)) + 2
    r, g, b, a = layer.split()
    off = lambda ch, dx: ch.transform(ch.size, Image.AFFINE, (1, 0, -dx, 0, 1, 0))
    rg = Image.merge("RGBA", (off(r, amp), g, off(b, -amp), a))
    arr = np.asarray(rg).copy()
    for _ in range(int(5 * (1 - u)) + 1):                # tearing slices
        y0 = rnd.randrange(0, fr.size[1] - 40)
        hh = rnd.randrange(6, 36)
        arr[y0:y0 + hh] = np.roll(arr[y0:y0 + hh], rnd.randrange(-40, 40), axis=1)
    rg = Image.fromarray(arr)
    if rnd.random() < 0.5 * (1 - u):
        rg.putalpha(rg.split()[3].point(lambda v: int(v * 0.55)))
    fr.paste(rg, (0, 0), rg) if fr.mode != "RGBA" else fr.alpha_composite(rg)
    return an


def _draw_boarding(fr, cid, ppu, sx, sy, st, cam, u):
    """t772u: character steps into the open door — clipped to the aperture and faded as they go in."""
    import drama_angkot_art as AA
    layer = Image.new("RGBA", fr.size, (0, 0, 0, 0))
    an = R.draw_character(layer, cid, ppu, sx, sy, st)
    door = st.get("board_door") or "geser"
    box = AA.door_world(st.get("board_bg") or "", door)
    mask = Image.new("L", fr.size, 0)
    if box:
        cx, cy, z = cam
        x0, y0, x1, y1 = box
        # expand the clip early in the step, tighten to the aperture as they go in
        pad = 80 * (1 - u)
        p0 = ((x0 - pad) - cx) * z + W / 2, ((y0 - pad) - cy) * z + H / 2
        p1 = ((x1 + pad) - cx) * z + W / 2, ((y1 + 40) - cy) * z + H / 2
        ImageDraw.Draw(mask).rectangle([p0[0], p0[1], p1[0], p1[1]], fill=int(255 * (1 - 0.55 * u)))
    else:
        mask = Image.new("L", fr.size, int(255 * (1 - 0.55 * u)))
    layer.putalpha(ImageChops.multiply(layer.split()[-1], mask))
    if fr.mode == "RGBA":
        fr.alpha_composite(layer)
    else:
        fr.paste(layer, (0, 0), layer)
    return an


try:
    import drama_sets_places2 as _P2
    _CABIN_SETS = set(_P2.CABINS)
except Exception:   # noqa
    _CABIN_SETS = set()


def _render_ride_scene(t, S, info=None):
    """BT-56: a scene with sc['ride'] is a travelling vehicle (bike/motor/car/train/plane)."""
    import drama_vehicles as V
    r = S.get("ride") or {}
    vid = r.get("vehicle")
    riders = dict(r.get("riders") or {})
    if vid in V.VEHICLES and V.VEHICLES[vid]["family"] == "ojol":
        for seat, cid in list(riders.items()):
            if seat == "pengemudi" and not str(cid).endswith("_ojol"):
                try:
                    riders[seat] = V.ojol_look(cid)
                except Exception:
                    pass
    night = S.get("grade") == "night"
    t_loc = max(0.0, t - S.get("t0", 0.0))
    kind = (V.VEHICLES.get(vid) or {}).get("kind") or "mobil"
    speed = r.get("speed") or {"sepeda": 360, "motor": 720, "mobil": 820, "kereta": 2000, "pesawat": 1600}.get(kind, 700)
    ppc = r.get("ppc") or {"sepeda": 3.0, "motor": 3.0, "mobil": 2.2, "kereta": 0.42, "pesawat": 0.48}.get(kind, 3.0)
    fr, _ = V.ride_frame(vid, riders, t_loc, speed_cm_s=speed, size=(W, H), ppc=ppc, night=night)
    draw_logo(fr)
    draw_subs(fr, S, t)
    if info is not None:
        info["fast"] = True
    return fr


def _ep25_west_hide(S):
    w=S.get("world") or {}
    return bool(S.get("horror_v8_visuals") and w.get("map")=="hospital" and w.get("location") in ("west","west_chase"))


def _ep25_crouch(S,cid,t):
    bait=S.get("bait_pair_world") and S.get("source_scene")==4
    if (not bait and not _ep25_west_hide(S)) or cid not in ("bayu","suzuki"):
        return 0.
    import drama_master_world as MW
    x=actor_x(S,cid,t)+MW.camera_offset(S["world"],S,t,actor_x)
    anchors=(8100,16010) if S["world"]["location"]=="west_chase" else (8100,)
    if not bait and not any(abs(x-(a+(490 if cid=="suzuki" else 0)))<=8 for a in anchors):
        return 0.
    changed,prev,pose=S["actors"][cid]["pose"].last_change(t)
    u=max(0.,min(1.,(t-changed)/.32))
    u=u*u*(3-2*u)
    if pose=="sit": return max(.002,u)
    if prev=="sit" and pose=="stand": return 1-u
    return 0.


def _ep25_hide_table(fr,S,t):
    if not _ep25_west_hide(S): return
    import drama_master_world as MW
    off=MW.camera_offset(S["world"],S,t,actor_x)
    for base in ((7900,15810) if S["world"]["location"]=="west_chase" else (7900,)):
        x=base-off
        sx,_,z=_ep25_project(S,t,x,0.)
        if sx>W or sx+900*z<0:continue
        if z==1.: _ep25_draw_table_at(fr,sx)
        else:
            layer=Image.new("RGBA",(900,1080))
            _ep25_draw_table_at(layer,0)
            layer=layer.resize((round(900*z),round(1080*z)),Image.Resampling.BICUBIC)
            fr.paste(layer,(round(sx),round((1.-z)*H/2.)),layer)


def _ep25_draw_table_at(fr,x):
    d=ImageDraw.Draw(fr)
    # Fixed old metal hospital supply table; same floor coordinates on each pass.
    d.rectangle((x+26,642,x+874,934),fill=(34,37,36),outline=(19,22,23),width=6)
    d.rectangle((x+42,660,x+858,910),fill=(70,73,70),outline=(36,40,39),width=5)
    # Solid bottom prevents popping feet through the foreground cabinet.
    d.rectangle((x+26,910,x+874,953),fill=(34,37,36),outline=(19,22,23),width=4)
    for j in (x+52,x+748):
        d.rectangle((j,673,j+102,905),fill=(61,64,62),outline=(36,40,39),width=4)
    d.rectangle((x+12,625,x+888,650),fill=(83,87,84),outline=(27,30,31),width=4)
    d.line((x+17,630,x+880,630),fill=(118,120,112),width=3)
    d.rectangle((x+379,678,x+521,693),fill=(42,46,45),outline=(96,98,94),width=3)
    for j in (x+29,x+848):
        d.rectangle((j,910,j+24,934),fill=(31,34,34),outline=(20,22,22),width=3)


def _doll_transfer_target(S,t):
    """Fixed original stool to actual hands. All targets in room coordinates."""
    f=next(f for f in S["fx"] if f["kind"]=="rescue_doll_transfer")
    u=t-f["t0"]
    def mix(a,b,q):
        q=max(0.,min(1.,q));q=q*q*(3.-2.*q)
        return tuple(x+(y-x)*q for x,y in zip(a,b))
    stool=(1074.,695.)
    meet=(1015.,765.)
    # Keep the same physical toy, never spawn a second sprite.
    receive=(actor_x(S,"ara_hantu",t)+20.,actor_y(S,"ara_hantu",t)-95.)
    return u, stool, meet, receive, mix(stool,meet,(u-.60)/.90),mix(meet,receive,(u-1.75)/.85)

def _doll_transfer_pose(S,t,cid,st,x,y,cam):
    u,stool,meet,receive,carry,settle=_doll_transfer_target(S,t)
    if cid not in ("nicol","ara_hantu") or u<0: return st
    if cid=="nicol":
        if u<.60: target=stool; q=u/.60
        elif u<1.75: target=carry;q=1.
        else: target=meet;q=max(0.,1.-(u-1.75)/.65)
    else:
        if u<.8:return st
        if u<1.75:target=meet;q=min(1.,(u-.8)/.65)
        else:target=settle;q=1.
    k=PPU*R.CAST[cid]["height"]*actor_scale(S,cid,t)
    idx=1 if cid=="nicol" else 0
    idle=st["hands"][idx]
    hand=((target[0]-x)/k,(target[1]-y)/k)
    hand=tuple(a+(b-a)*q for a,b in zip(idle,hand))
    hands=list(st["hands"]);hands[idx]=hand
    free=list(st["arm_free"]);free[idx]=False
    front=list(st["arm_front"]);front[idx]=True
    kinds=list(st["hand_kind"]);kinds[idx]="fist"
    return dict(st,hands=tuple(hands),arm_free=tuple(free),arm_front=tuple(front),hand_kind=tuple(kinds),prop=None,doll_contact_arm=idx)

def _draw_doll_transfer(fr,S,t,cam,anchors,ara_layer=None):
    u,stool,meet,receive,carry,settle=_doll_transfer_target(S,t)
    cx,cy,z=cam
    if u<.60: at=((stool[0]-cx)*z+W/2,(stool[1]-cy)*z+H/2)
    elif u<1.75:at=anchors["nicol"]["hand_l"]
    else:at=anchors["ara_hantu"]["hand_r"]
    sprite,pivot=R.prop_sprite("boneka_ara",round(5.2*z,2))
    R._paste_rot(ara_layer if u>=1.75 and ara_layer is not None else fr,sprite,pivot,-12,at)
    return at

def render_scene(t, S, info=None):
    from drama_rescue_sequence import effect, WEAR, closeup_frame
    wear=effect(S,WEAR)
    if wear and wear["t0"]<=t<wear["t1"]:
        fr=closeup_frame((W,H),wear,t,R.CAST["udin"])
        draw_logo(fr)
        draw_subs(fr,S,t)
        if info is not None: info["fast"]=False
        return fr
    for f in S["fx"]:
        if f["kind"] == "corridor_pov" and f["t0"] <= t < f["t1"]:
            from drama_corridor_pov import render as corridor_view
            fr = corridor_view((W, H), t - f["t0"], f["p"], _font(FONT_M, 37))
            draw_logo(fr)
            draw_subs(fr, S, t)
            if info is not None:
                info["fast"] = True
            return fr
    if S.get("kind") == "scene" and isinstance(S.get("ride"), dict) and S["ride"].get("vehicle"):
        try:
            return _render_ride_scene(t, S, info)
        except Exception:
            pass  # fall back to a normal scene if a vehicle fails to draw

    cam, post, fast = camera(S, t)
    cx, cy, z = cam
    for f in S["fx"]:
        if f["kind"] in ("hop", "spit") and f["t0"] <= t < f["t1"]:
            fast = True
    if S.get("side_hall"):
        from drama_side_hall import view as hall_view
        from drama_rescue_art import key_ring
        fr=hall_view(side_hall_offset(S,t),time=t)

    elif S.get("world") and __import__("drama_master_world").is_strip(S["world"]):
        import drama_master_world as MW
        offset=MW.camera_offset(S["world"],S,t,actor_x)
        if _ep25_pair_camera(S):
            door_open=0.
            if S.get("source_scene")==24:
                door_open=max(0.,min(1.,(t-(S["t1"]-.9))/.65))
            fr=MW.west_chase_wide_view(offset+cx,z,(W,H),time=t,access_open=door_open)
        elif S.get("bait_pair_world"):
            fr=MW.west_chase_wide_view(offset+cx,z,(W,H),time=t)
        elif S.get("rear_group_route"):
            fr=MW.rear_service_wide_view(offset+cx,z,(W,H),time=t)
        elif S.get("hospital_follow_group") or _rescue_corridor_camera(S):
            fr=MW.morgue_approach_wide_view(offset+cx,z,(W,H),time=t)
        else:
            fr=MW.view(S["world"],offset,(W,H),time=t)
    else:
        fr = bg_view(S["bg"], cx, cy, z)
    if S["bg"] in ("loker_rs", "loker_rs_open"):
        from drama_rescue_art import locker
        locker(fr,S,t,cam)
    items = []
    for cid in S["actors"]:
        if not S["actors"][cid]["vis"].at(t):      # t758u/t772u: boarded the angkot (hidden)
            continue
        st, x = actor_state(S, cid, t)
        if S.get("external_torch") and cid=="suster_ngesot":
            st["rear_cutaway_nurse"]=True
        if float(st.get("board") or 0) >= 0.99:
            continue
        y = actor_y(S, cid, t)
        if st.get("board"):
            y -= 50 * float(st["board"])          # step up onto the running board
        items.append((y, "a", cid, st, x))
    for pid in S["props"]:
        items.append((S["props"][pid]["y"], "p", pid, None, None))
    items.sort(key=lambda it: it[0])
    draw_fx_overlay(fr, S, t, {}, cam, layer="back")
    _ep25_hide_table(fr,S,t)
    if S.get("side_hall"):
        from drama_side_hall import tray,resting_key,PICK_CONTACT,TRAY_WORLD_X
        tray_x=TRAY_WORLD_X-side_hall_offset(S,t)
        if -125<tray_x<W+125:
            tray(fr,tray_x)
        if S["side_hall"].get("key_shelf"):
            pickup=next((f for f in S["fx"] if f["kind"]=="key_pickup"),None)
            chase=next((f for f in S["fx"] if f["kind"]=="ghost" and f.get("p",{}).get("key_chase")),None)
            phase=chase.get("p",{}).get("chase_phase") if chase else None
            landed=chase and phase!="escape" and t>=chase["t0"]+(5.8+float(chase["p"].get("honde_lead",0.)) if chase.get("p",{}).get("honde_cameo") else (.77 if phase=="drop" else .82 if chase.get("p",{}).get("tease_then_run") else .89)*(chase["t1"]-chase["t0"]))
            if (landed or S["side_hall"].get("key_rest")) and (not pickup or t<pickup["t0"]+PICK_CONTACT):
                resting_key(fr,tray_x)
    if S.get("kind") == "scene" and S.get("bg") in _CABIN_SETS:   # BT-49: MPV cabin - street scrolls past the windows
        import drama_cabins as _CB
        _CB.draw_windows(fr, S["bg"], t, cam, night=S.get("grade") == "night")
    amb = S.get("ambient") or []
    if amb:
        ov = AMB.render_overlay(amb, t - S["t0"], size=(W, H), cam=cam)
        if fr.mode != "RGBA":
            fr = fr.convert("RGBA")
        fr.alpha_composite(ov)
        fr = fr.convert("RGB")
    anchors = {}
    states = {}
    powerless = S.get("flashlight_only") or S.get("outage_lights") or S.get("arc_blackout")
    ghost_layer = None
    ara_layer = None
    for y, typ, ident, st, x in items:
        if typ == "p":
            draw_prop_world(fr, S, ident, t, cam)
            continue
        sx, sy = (x - cx) * z + W / 2, (y - cy) * z + H / 2
        if sx < -600 * z or sx > W + 600 * z:
            continue
        device = (S.get("outage_lights") or {}).get(ident)
        if device:
            st = dict(st)
            g = "point_r" if device == "torch" else "phone_low"
            st["hands"] = (R.GESTURES[g][0], st["hands"][1])
            st["arm_free"] = (False, st["arm_free"][1])
            st["prop"] = "senter" if device == "torch" else "phone"
            if S.get("arc_blackout") and ident=="bayu" and device=="phone":
                # Keep the phone on the existing hand. Aim the forearm forward,
                # guide both elbows down, and relax the free arm beside the torso.
                breath=.55*math.sin(t*3.1)
                st["hands"]=((22.+breath,-44.5+breath),R.GESTURES["idle"][1])
                st["arm_front"]=(True,False)
                st["arm_free"]=(False,True)
                st["elbow_w"]=(1.0,None)
                st["hand_kind"]=("fist","fist")
                st["phone_grip"]=True
            if S.get("arc_blackout") and device=="torch" and not S.get("side_hall"):
                st["senter_reference_scale"] = PPU*z*R.CAST["iqbal"]["height"]
                if st.get("pose") not in ("walk","run"):
                    st["lean"]=0.0
                    st["bob"]=0.0
                    st["sway"]=0.0
                if _arc_torch_left(S,ident):
                    st["prop"]="senter_left"
                    st["hands"]=((-15.,-52.),st["hands"][1])
                    st["arm_front"]=(True,False)

        if S.get("side_hall") and device:
            st=dict(st)
            moving,_,direction,_,_=walking(S,ident,t)
            chase=any(f["kind"]=="ghost" and (f.get("p") or {}).get("key_chase") for f in S["fx"])
            door_fx=next((f for f in S["fx"] if f["kind"]=="inspection_door" and f["t0"]<=t<f["t1"]),None)
            left=((S["side_hall"].get("key_rest") or door_fx or S["side_hall"].get("inspect_star")) and ident=="suzuki" or (moving and direction<0)) and not chase
            # Keep the light hand on its own side and flex only the forearm.
            # The lens turns with movement; the whole arm no longer crosses the shirt.
            hands=((12.,-45.5),st["hands"][1])
            st.update(hands=hands,arm_front=(True,False),arm_free=(False,True),hand_kind=("fist","fist"),prop=("senter_left" if left else "senter") if device=="torch" else "phone")
            st.pop("senter_reference_scale",None)
            st["phone_grip"]=device=="phone"
            # Fixed-hinge knob contact: free hand follows the actual moving knob, not a prop on clothes.
            if ident=="suzuki" and door_fx:
                from drama_side_hall import handle,door_world
                u=(t-door_fx["t0"])/(door_fx["t1"]-door_fx["t0"])
                door_x=door_world(door_fx["p"].get("label"))
                hx,hy=handle(door_x,u,side_hall_offset(S,t))
                k=PPU*z*R.CAST[ident]["height"]*actor_scale(S,ident,t)
                reach=min(1.,max(0.,u/.12,(0.0)) ,max(0.,(1-u)/.12))
                rx,ry=(hx-sx)/k,(hy-sy)/k
                idle=R.GESTURES["idle"][1]
                st["hands"]=(hands[0],(idle[0]*(1-reach)+rx*reach,idle[1]*(1-reach)+ry*reach))
                # Lean the shoulder into the low handle instead of stretching the arm.
                st.update(arm_front=(True,True),arm_free=(False,False),
                          lean=(7.0 if door_x!=5530 else 3.0)*reach,bob=0.,sway=0.)
                # Fixed downward elbow solution on the free arm prevents a reversed
                # wrist when the target comes from the preceding idle gesture.
                ew=st.get("elbow_w") or (None,None)
                st["elbow_w"]=(ew[0],-1.0 if reach>.95 else (float(ew[1] or 0.)*(1-reach)-reach))
            check=next((f for f in S["fx"] if f["kind"] in ("key_check","key_store") and f["t0"]<=t<f["t1"]),None)
            if ident=="suzuki" and check:
                u=(t-check["t0"])/(check["t1"]-check["t0"])
                reach=min(1.,u/.25,(1-u)/.25)
                idle=R.GESTURES["idle"][1]
                st["hands"]=(hands[0],(idle[0]*(1-reach)-7*reach,idle[1]*(1-reach)-29*reach))
                st.update(arm_front=(True,True),arm_free=(False,False))
            knock=next((f for f in S["fx"] if f["kind"]=="side_knock" and f["t0"]<=t<f["t1"]),None)
            if ident=="bayu" and knock:
                u=(t-knock["t0"])/(knock["t1"]-knock["t0"])
                k=PPU*z*R.CAST[ident]["height"]*actor_scale(S,ident,t)
                hx=9190-side_hall_offset(S,t);hy=550
                reach=max(0.,min(1.,u/.25,(1-u)/.25))
                idle=R.GESTURES["idle"][1]
                st["hands"]=(hands[0],(idle[0]*(1-reach)+(hx-sx)/k*reach,idle[1]*(1-reach)+(hy-sy)/k*reach))
                st.update(arm_front=(True,True),arm_free=(False,False))
            pickup=next((f for f in S["fx"] if f["kind"]=="key_pickup" and f["t0"]<=t<f["t1"]),None)
            if ident=="suzuki" and S["side_hall"].get("key_rest"):
                from drama_side_hall import TRAY_WORLD_X,TRAY_Y,PICK_CONTACT
                take=next((f for f in S["fx"] if f["kind"]=="key_pickup"),None)
                store=next((f for f in S["fx"] if f["kind"]=="key_store"),None)
                if take and take["t0"]<=t<(store["t1"] if store else S["t1"]):
                    et=t-take["t0"]; k=PPU*z*R.CAST[ident]["height"]*actor_scale(S,ident,t)
                    u=min(1.,et/PICK_CONTACT); v=min(1.,max(0.,(et-PICK_CONTACT)/1.0))
                    # Reach ring on tray, lift into clearly visible free hand and hold until pocketing.
                    tray_x=TRAY_WORLD_X-side_hall_offset(S,t)
                    hx=tray_x*(1-v)+(sx-108)*v; hy=TRAY_Y*(1-v)+(sy-310)*v
                    idle=R.GESTURES["idle"][1]
                    if store and t>=store["t0"]:
                        q=min(1.,(t-store["t0"])/(.66*(store["t1"]-store["t0"])))
                        hx=(sx-108)*(1-q)+(sx-35)*q;hy=(sy-310)*(1-q)+(sy-174)*q
                        if q>=1:
                            r=min(1.,(t-(store["t0"]+.66*(store["t1"]-store["t0"])))/(.34*(store["t1"]-store["t0"])))
                            hx=hx*(1-r)+(sx+idle[0]*k)*r;hy=hy*(1-r)+(sy+idle[1]*k)*r
                    st["hands"]=(hands[0],(idle[0]*(1-u)+(hx-sx)/k*u,idle[1]*(1-u)+(hy-sy)/k*u))
                    st.update(arm_front=(True,True),arm_free=(False,False),hand_kind=("fist","fist"))
        if (S.get("outage_lights") or {}).get(ident)=="torch":
            from drama_finale_torch import directive
            master_torch=directive(S,ident,t,actor_x,current_speaker)
            if master_torch:
                angle=master_torch[0]
                left=math.cos(angle)<0
                st["prop"]="senter_left" if left else "senter"
                st["hands"]=((-15.,-52.) if left else R.GESTURES["point_r"][0],st["hands"][1])
                st["arm_front"]=(True,False)
                st["arm_free"]=(False,st["arm_free"][1])
                st["senter_angle_deg"]=-math.degrees(angle)
        if ident == "suzuki" and S.get("bait_phone_window"):
            lo, hi = S["bait_phone_window"]
            if lo <= t < hi:
                st = dict(st)
                # Preserve the same phone/hand across the cut into hiding;
                # the right hand remains the torch hand, even when not lit.
                st["bait_phone_left"] = True
                st["hands"] = (st["hands"][0], (-20., -48.))
                st["arm_free"] = (st["arm_free"][0], False)
                st["hand_kind"] = (st["hand_kind"][0], "fist")
                st["arm_front"] = (st["arm_front"][0], True)
                if device != "torch":
                    st["prop"] = None  # not a duplicate in the torch hand
        if device and "bait_lights_off_time" in S and t >= S["bait_lights_off_time"]:
            # The unlit object stays in the original hand; lower it rather
            # than pointing an imaginary beam or teleporting the object away.
            st["hands"] = (R.GESTURES["idle"][0], st["hands"][1])
            st["arm_free"] = (False, st["arm_free"][1])
            if device == "torch":
                st["prop"] = "senter"
                st["senter_angle_deg"] = -72.
        for _door in (f for f in S["fx"] if f["kind"]=="inspection_door"):
            from drama_master_door import bound,pose
            if bound(_door) and _door.get("target")==ident and _door["t0"]<=t<_door["t1"]:
                k=PPU*z*R.CAST[ident]["height"]*actor_scale(S,ident,t)
                st=pose(st,S,ident,_door,t,actor_x,sx,sy,k)
        if ident=="suzuki":
            demo=next((f for f in S["fx"] if f["kind"]=="headset_demo" and f["t0"]<=t<f["t1"]),None)
            if demo:
                age=t-demo["t0"]; tail=demo["t1"]-t; amount=min(1.,age/.32,tail/.42)
                hold=st["hands"][1]; target=(-19.,-72.-8.*amount)
                hand=tuple(a+(b-a)*amount for a,b in zip(hold,target))
                st=dict(st,headset_lift=amount,hands=(st["hands"][0],hand),arm_free=(st["arm_free"][0],False),arm_front=(False,True),hand_kind=("fist","fist"))
        if ident=="ara_hantu" and S.get("bayu24_ara"):
            st=dict(st,doll_reference_scale=round(5.2*z,2))
        if ident=="ara_hantu" and S.get("ara_without_doll"):
            st=dict(st,ara_without_doll=True,prop=None)
        if S.get("rescue_doll_transfer"):
            st=_doll_transfer_pose(S,t,ident,st,x,y,cam)
        knock=next((f for f in S["fx"] if f["kind"]=="master_knock" and f.get("target")==ident and f["t0"]<=t<f["t1"]),None)
        if knock and ident=="suzuki":
            from drama_master_world import camera_offset
            q=t-knock["t0"]
            strength=max(max(0.,1.-abs(q-hit)/.105) for hit in (.095,.315,.975))
            # Physical door panel at x10590; touch with the free hand while torch stays put.
            hx=((10590+60-camera_offset(S["world"],S,t,actor_x)-cx)*z+W/2)
            hy=(590-cy)*z+H/2
            scale=PPU*z*R.CAST[ident]["height"]*actor_scale(S,ident,t)
            idle=R.GESTURES["idle"][1]
            st=dict(st,hands=(st["hands"][0],(idle[0]*(1-strength)+(hx-sx)/scale*strength,idle[1]*(1-strength)+(hy-sy)/scale*strength)),
                    arm_front=(True,True),arm_free=(False,False),hand_kind=("fist","fist"))
        st=_rear_pinset_pose(S,t,ident,st)
        if S.get("external_torch") and ident in _REAR_CUTAWAY_POS:
            st=dict(st,rear_drag_contact=_rear_drag_contact(S,t,ident,cam))
        if powerless and (ident in GHOST_IDS or ident.startswith(("hantu_", "pocong", "sundel", "tuyul", "kuntilanak"))):
            if ident=="ara_hantu" and (S.get("horror_v8_visuals") or S.get("rescue_doll_transfer") or S.get("bayu24_ara")):
                if ara_layer is None: ara_layer=Image.new("RGBA", fr.size)
                an=R.draw_character(ara_layer,ident,round(PPU*z*actor_scale(S,ident,t),2),sx,sy,st)
                anchors[ident]=an
                states[ident]=st
                continue
            if ghost_layer is None:
                ghost_layer = Image.new("RGBA", fr.size)
            actor = S["actors"][ident]
            scale = 1.0 if actor.get("view") else float(actor.get("scale") or 1.0)
            R.draw_character(ghost_layer, ident, round(PPU * z * scale, 2), sx, sy, st)
            continue
        crouch=_ep25_crouch(S,ident,t)
        if crouch>.001:
            st=dict(st,crouch_strength=crouch,expr="scared",
                    lean=5*crouch+1.3*crouch*math.sin(t*43),
                    bob=.65*crouch*math.sin(t*50), sway=0.)
            st["view"]=None
            if _ep25_chase_route(S):
                st["hands"]=((12.,-27.),(-11.,-24.))
                st["senter_angle_deg"]=90.
        gl = next((f for f in S["fx"] if f["kind"] == "ghost_glitch" and f.get("who") == ident and f["t0"] <= t < f["t1"]), None)
        if gl is not None:
            an = _draw_glitch(fr, ident, round(PPU * z, 2), sx, sy, st, (t - gl["t0"]) / (gl["t1"] - gl["t0"]), t)
        else:
            _k = actor_scale(S, ident, t)
            bu = float(st.get("board") or 0)
            if bu > 0.02:
                an = _draw_boarding(fr, ident, round(PPU * z * _k * (1 - 0.18 * bu), 2), sx, sy, st, cam, bu)
            else:
                an = R.draw_character(fr, ident, round(PPU * z * _k, 2), sx, sy, st)
        anchors[ident] = an
        states[ident] = st
        if st.get("pose") == "walk" and -200 < sx < W + 200:
            fast = True
    if S.get("rescue_doll_transfer"):
        _draw_doll_transfer(fr,S,t,cam,anchors,ara_layer)
    _draw_rear_pinset(fr,S,t,anchors,cam[2])
    if S.get("side_hall") and S["side_hall"].get("key_rest"):
        pickup=next((f for f in S["fx"] if f["kind"]=="key_pickup"),None)
        store=next((f for f in S["fx"] if f["kind"]=="key_store"),None)
        put_away=store["t0"]+.66*(store["t1"]-store["t0"]) if store else S["t1"]
        from drama_side_hall import PICK_CONTACT,KEY_SCALE
        if pickup and pickup["t0"]+PICK_CONTACT<=t<put_away and "hand_l" in anchors.get("suzuki",{}):
            from drama_rescue_art import key_ring
            hx,hy=anchors["suzuki"]["hand_l"]
            key_ring(ImageDraw.Draw(fr),hx,hy+8,KEY_SCALE)
    if _ep25_pair_camera(S) or any(_ep25_crouch(S,cid,t)>.04 for cid in ("bayu","suzuki") if cid in S["actors"]):
        _ep25_hide_table(fr,S,t)
    if S.get("bait_pair_world"):
        _bayu24_cabinet(fr,S,t)
    if S.get("hospital_follow_group"):
        off=__import__("drama_master_world").camera_offset(S["world"],S,t,actor_x)
        sx,_,z=_ep25_project(S,t,1510-off,0.)
        if sx<W and sx+1960*z>0:
            layer=Image.new("RGBA",(900,1080));_ep25_draw_table_at(layer,0)
            layer=layer.resize((round(1960*z),round(1080*z)),Image.Resampling.BICUBIC)
            fr.paste(layer,(round(sx),round((1.-z)*H/2.)),layer)
    if S.get("flashlight_only"):
        if info is not None:
            info["fast"] = False
        dark = light_only_frame(fr, S, t, anchors, cam[2], ghost_layer=ghost_layer, ara_layer=ara_layer)
        draw_blackout_captions(dark, S, t)
        return dark
    if S.get("arc_blackout"):
        active_chases={f.get("p",{}).get("ghost") for f in S["fx"] if _ep25_chase_route(S) and f["kind"]=="chase" and f["t0"]<=t<f["t1"]}
        ghost_fx=[f for f in S["fx"] if f["kind"]=="ghost" and f["t0"]<=t<f["t1"] and _ep25_flicker_gain(S,t)>.5 and f.get("p",{}).get("variant") not in active_chases]
        if S.get("external_torch"):
            # The authored red pocong already occupies this world position.
            # Keep it visible until the scene cuts, not an old 7s fade/float.
            ghost_fx=[f for f in ghost_fx if f.get("p",{}).get("variant")!="pocong_merah"]
            if ghost_layer is None: ghost_layer=Image.new("RGBA",fr.size)
            _rear_cutaway_pocong(ghost_layer,S,t,cam)
        if ghost_fx:
            if ghost_layer is None: ghost_layer=Image.new("RGBA",fr.size)
            draw_fx_overlay(ghost_layer,dict(S,fx=ghost_fx,_post=(1.,0,0)),t,anchors,cam)
        if _ep25_chase_route(S):
            if ghost_layer is None:ghost_layer=Image.new("RGBA",fr.size)
            _ep25_draw_pursuit(ghost_layer,S,t)
        if S.get("bait_pair_world") and S.get("source_scene") in (1,2,3,4):
            if ghost_layer is None:ghost_layer=Image.new("RGBA",fr.size)
            _bayu24_draw_pursuit(ghost_layer,S,t)
        fr=light_only_frame(fr,S,t,anchors,cam[2],ambient=.10,ghost_layer=ghost_layer, ara_layer=ara_layer)
        if _ep25_pair_camera(S) and S.get("source_scene")==15:
            reveal=next((f for f in S["fx"] if f["kind"]=="chase" and f.get("p",{}).get("ghost")=="sundel_bolong_merah" and f["t0"]<=t<f["t0"]+.42),None)
            if reveal:
                q=t-reveal["t0"]; env=max(0.,1.-q/.42)
                dx=round(10.*env*math.sin(57.*q));dy=round(5.*env*math.sin(71.*q))
                fr=fr.transform(fr.size,Image.Transform.AFFINE,(1,0,-dx,0,1,-dy),Image.Resampling.BILINEAR,fillcolor=(12,12,12))
        # Keep readable text separate from actual in-world lighting. No lamp or ghost glow.
        if any(f["kind"]=="bersambung" and f["t0"]<=t for f in S["fx"]): return None
        draw_fx_overlay(fr,dict(S,fx=[f for f in S["fx"] if f["kind"]=="text"]),t,anchors,cam)
        draw_logo(fr)
        draw_subs(fr,S,t)
        if info is not None: info["fast"]=False
        return fr
    if S.get("outage_lights"):
        fr = light_only_frame(fr, S, t, anchors, cam[2], ambient=0.20, ghost_layer=ghost_layer, ara_layer=ara_layer)
    elif S.get("grade"):
        fr = apply_grade(fr, S, cam, states, anchors)
    fr = post_cam(fr, post)
    if post[0] > 1.0005:
        pz = post[0]
        anchors = {k: {n: ((x - W / 2) * pz + W / 2, (y - H / 2) * pz + H / 2) for n, (x, y) in v.items()}
                   for k, v in anchors.items()}
    S["_post"] = post
    draw_fx_overlay(fr, S, t, anchors, cam)
    if S.get("bg") == "angkot_dalam" and S.get("kind") == "scene":
        import drama_sets_angkot as SA
        SA.draw_cabin_fg(fr, cam)
    if S.get("kind") == "scene" and S.get("bg") in _CABIN_SETS:
        import drama_cabins as _CB
        _CB.draw_fg(fr, S["bg"], t, cam)
    roll = (post[3] if len(post) > 3 else 0.0) or 0.0
    if abs(roll) > 0.4:
        fr = fr.rotate(-roll, resample=Image.BICUBIC, expand=False, fillcolor=(20, 16, 18))
    for f in S["fx"]:
        if f["kind"] == "bersambung" and f["t0"] <= t:
            # freeze the frame at the start of the cliffhanger card
            return None
    draw_logo(fr)
    draw_subs(fr, S, t)
    if info is not None:
        info["fast"] = fast
    return fr


_EP = None


def _worker_init(ep_compiled):
    global _EP
    _EP = ep_compiled


def scene_at(t):
    for S in _EP["scenes"]:
        if S["t0"] <= t < S["t1"]:
            return S
    return _EP["scenes"][-1]


def render_frame(i):
    t = i / FPS
    S = scene_at(t)
    if S.get("arc_blackout") and S["kind"] in ("title","card","end"):
        fr=Image.new("RGB",(W,H))
        title=S.get("text") or EPMETA.get("title") or ""
        if title:
            ImageDraw.Draw(fr).text((W//2,H//2),title,anchor="mm",font=_font(FONT_B,48),fill=(223,222,216))
    elif S["kind"] == "title":
        fr = render_title(t, S)
    elif S["kind"] == "end":
        fr = render_end(t, S)
    elif S["kind"] == "card":
        fr = render_card(t, S)
    else:
        info = {}
        fr = render_scene(t, S, info)
        if fr is not None and info.get("fast"):
            # motion blur: 180-degree shutter, 3 sub-frames
            acc = np.asarray(fr, dtype=np.float32) * 0.5
            for dt, w in ((-0.25 / FPS, 0.25), (0.25 / FPS, 0.25)):
                sub = render_scene(t + dt, S)
                if sub is None:
                    sub = fr
                acc += np.asarray(sub, dtype=np.float32) * w
            fr = Image.fromarray(np.clip(acc + 0.5, 0, 255).astype(np.uint8))
        if fr is None:
            fb = [f for f in S["fx"] if f["kind"] == "bersambung"][0]
            base = render_scene(fb["t0"] - 0.5 / FPS, S) if fb["t0"] > S["t0"] else None
            if base is None:
                base = Image.new("RGB", (W, H))
            fr = base
            bersambung(fr, (t - fb["t0"]) / (fb["t1"] - fb["t0"]))
    # scene transition wipe
    for a, b in zip(_EP["scenes"], _EP["scenes"][1:]):
        if (a["kind"] == "scene" and b["kind"] == "scene" and abs(t - b["t0"]) < 0.22
                and not a.get("hard_cut") and not a.get("flashlight_only") and not b.get("flashlight_only")):
            u = (t - (b["t0"] - 0.22)) / 0.44
            d = ImageDraw.Draw(fr)
            x = -W * 0.3 + u * (W * 1.6)
            d.polygon([(x - 700, 0), (x + 300, 0), (x + 700, H), (x - 300, H)], fill=(255, 214, 70), outline=(20, 16, 18), width=10)
            _outlined_text(d, (x, H / 2), (_EP.get("meta") or {}).get("logo", "GANG KENARI"), _font(FONT_T, 90), (220, 50, 50), 6)
    if not (S.get("flashlight_only") or S.get("arc_blackout")):
        draw_channel_wm(fr)
    return fr.tobytes()


# ------------------------------------------------------------------ audio

def _tone(freq, dur, kind="sine"):
    tt = np.arange(int(SR * dur)) / SR
    ph = 2 * np.pi * np.cumsum(np.broadcast_to(freq, tt.shape)) / SR
    if kind == "saw":
        return 2 * ((ph / (2 * np.pi)) % 1.0) - 1
    if kind == "square":
        return np.sign(np.sin(ph))
    return np.sin(ph)


def _env(n, a=0.005, r=0.1, sustain=True):
    e = np.ones(n)
    na = max(1, int(a * SR))
    e[:na] = np.linspace(0, 1, na)
    nr = max(1, min(n, int(r * SR)))
    e[-nr:] *= np.linspace(1, 0, nr)
    return e


def _lp_fast(x, cutoff):
    # one-pole low-pass via scipy-free recursion using np.frompyfunc is slow; use FFT brickwall
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / (1 + (f / cutoff) ** 4)
    return np.fft.irfft(X, len(x))


def _bp_noise(dur, lo, hi, seed=0):
    rng = np.random.default_rng(seed)
    x = rng.standard_normal(int(SR * dur))
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    y = np.fft.irfft(X, len(x))
    return y / (np.max(np.abs(y)) + 1e-9)


def make_sfx(name):
    if name in ("kunti_voice_laugh","sundel_voice_laugh"):
        from drama_ghost_voice import render
        return render(name,SR).copy()
    if name in ("tuyul_comedy_run","tuyul_comedy_run_short"):
        dur=6.5 if name=="tuyul_comedy_run" else 3.5
        out=np.zeros(round(SR*dur),np.float32)
        for i,at in enumerate(np.arange(.02,dur-.05,.105)):
            x=np.arange(round(SR*.067))/SR
            f=720 if i%2 else 510
            v=(np.sin(2*np.pi*f*x)+.44*np.sin(2*np.pi*f*2.07*x))*np.exp(-x*70)*np.minimum(1,x/.005)*.24
            j=round(at*SR);out[j:j+len(v)]+=v[:len(out)-j]
        return out
    if name=="tuyul_dbuk":
        x=np.arange(round(SR*.48))/SR
        return (.44*np.sin(2*np.pi*(82*x+25*(1-np.exp(-x*17))/17))*np.exp(-x*10)+.11*np.sin(2*np.pi*285*x)*np.exp(-x*25)).astype(np.float32)
    if name=="tuyul_cit":
        # Three local mouse-like squeaks, aligned to the single visible teasing beat.
        # No TTS or random noise. Soft attack/release, no clipping or repeated spam.
        out=np.zeros(round(SR*.71),np.float32)
        for i,start in enumerate((.035,.245,.455)):
            duration=.115
            tt=np.arange(round(SR*duration),dtype=np.float64)/SR
            q=tt/duration
            hz=2450+180*i+1300*np.sin(np.pi*q)**1.15
            phase=2*np.pi*np.cumsum(hz)/SR
            env=np.sin(np.pi*q)**1.6
            sig=(np.sin(phase)+.16*np.sin(2*phase))*env*.18
            off=round(start*SR);out[off:off+len(sig)]+=sig.astype(np.float32)
        return out
    if name in ("quiet_pipe_drips", "quiet_phone_taps", "quiet_dial_ring", "quiet_knocks"):
        plan={"quiet_pipe_drips":[(.02,1170,.15,.20),(.63,1500,.09,.16),(1.23,1250,.12,.20)],
              "quiet_phone_taps":[(.03,920,.03,.035),(.18,1030,.025,.04)],
              "quiet_dial_ring":[(.33,440,.10,.28),(1.13,440,.10,.27)],
              "quiet_knocks":[(.03,155,.17,.12),(.25,176,.13,.11),(.91,167,.15,.13)]}[name]
        out=np.zeros(round(SR*1.65),np.float32)
        for start,hz,amp,duration in plan:
            tt=np.arange(round(SR*duration),dtype=np.float32)/SR
            if name=="quiet_pipe_drips":
                sig=(np.sin(2*np.pi*(hz*tt-620*tt*tt))+.26*np.sin(2*np.pi*2.02*hz*tt))*np.exp(-29*tt)
            elif name=="quiet_dial_ring":
                sig=(.68*np.sin(2*np.pi*440*tt)+.32*np.sin(2*np.pi*480*tt))*np.minimum(1,(duration-tt)*105)
            else:
                sig=(np.sin(2*np.pi*hz*tt)+.23*np.sin(2*np.pi*3.12*hz*tt))*np.exp(-35*tt)
            idx=round(start*SR)
            out[idx:idx+len(tt)]+=sig*amp*(1-np.exp(-410*tt))
        return out
    rng = np.random.default_rng(abs(hash(name)) % 1000)
    if name == "pop":
        n = int(SR * 0.12)
        f = np.linspace(500, 1400, n)
        return 0.6 * _tone(f, 0.12) * np.exp(-np.arange(n) / (SR * 0.03))
    if name == "boing":
        d = 0.55
        n = int(SR * d)
        tt = np.arange(n) / SR
        f = 170 + 260 * (tt / d) + 40 * np.sin(2 * np.pi * 16 * tt)
        return 0.6 * _tone(f, d) * np.exp(-tt / 0.25)
    if name == "whoosh":
        d = 0.4
        x = _bp_noise(d, 300, 3500, 3)
        n = len(x)
        e = np.sin(np.linspace(0, np.pi, n)) ** 2
        return 0.35 * x * e
    if name == "step":
        d = 0.09
        x = _bp_noise(d, 80, 900, int(rng.integers(0, 99)))
        return 0.22 * x * np.exp(-np.arange(len(x)) / (SR * 0.02))
    if name == "thump":
        d = 0.35
        tt = np.arange(int(SR * d)) / SR
        f = 120 * np.exp(-tt * 8) + 45
        x = _tone(f, d) * np.exp(-tt / 0.09)
        return 0.9 * x + 0.15 * _bp_noise(d, 60, 600, 5) * np.exp(-tt / 0.03)
    if name == "sting":
        out = np.zeros(int(SR * 1.5))
        for i, (fr, st, du) in enumerate(((146.8, 0.0, 0.22), (138.6, 0.25, 0.22), (110.0, 0.5, 0.95))):
            tone = _tone(fr, du, "saw") + 0.5 * _tone(fr * 2.0, du, "saw")
            tone = _lp_fast(tone, 1400) * _env(len(tone), 0.01, 0.25)
            s0 = int(st * SR)
            out[s0:s0 + len(tone)] += tone * (0.7 if i < 2 else 1.0)
        th = make_sfx("thump")
        out[int(0.5 * SR):int(0.5 * SR) + len(th)] += 0.6 * th
        return 0.5 * out / (np.max(np.abs(out)) + 1e-9)
    if name == "sad_trombone":
        out = np.zeros(int(SR * 2.2))
        notes = ((293.7, 0.0, 0.38), (277.2, 0.42, 0.38), (261.6, 0.84, 0.38), (246.9, 1.26, 0.9))
        for fr, st, du in notes:
            tt = np.arange(int(SR * du)) / SR
            vib = 1 + (0.012 * np.sin(2 * np.pi * 5.5 * tt) if du > 0.5 else 0)
            tone = _tone(fr * vib, du, "saw") + 0.3 * _tone(fr * 2 * vib, du, "saw")
            tone = _lp_fast(tone, 1100) * _env(len(tone), 0.03, 0.12)
            s0 = int(st * SR)
            out[s0:s0 + len(tone)] += tone
        return 0.45 * out / (np.max(np.abs(out)) + 1e-9)
    if name == "crickets":
        d = 1.8
        tt = np.arange(int(SR * d)) / SR
        car = np.sin(2 * np.pi * 4300 * tt)
        gate = ((tt * 3.2) % 1.0 < 0.22).astype(float) * (0.5 + 0.5 * np.sin(2 * np.pi * 42 * tt) > 0.3)
        return 0.12 * car * _lp_fast(gate.astype(float), 300)
    if name == "spit":
        d = 0.6
        x = _bp_noise(d, 900, 7000, 8)
        tt = np.arange(len(x)) / SR
        return 0.5 * x * np.exp(-tt / 0.18) * (1 - np.exp(-tt / 0.01))
    if name == "rattle":
        d = 1.3
        out = np.zeros(int(SR * d))
        t0 = 0.0
        k = 0
        while t0 < d - 0.06:
            c = _bp_noise(0.05, 150, 2200, k) * np.exp(-np.arange(int(SR * 0.05)) / (SR * 0.012))
            s0 = int(t0 * SR)
            out[s0:s0 + len(c)] += c * rng.uniform(0.5, 1.0)
            t0 += rng.uniform(0.045, 0.09)
            k += 1
        return 0.45 * out
    if name == "ding":
        out = np.zeros(int(SR * 1.2))
        for fr, st in ((880.0, 0.0), (698.5, 0.35)):
            tt = np.arange(int(SR * 0.8)) / SR
            tone = (np.sin(2 * np.pi * fr * tt) + 0.3 * np.sin(2 * np.pi * fr * 2.76 * tt)) * np.exp(-tt / 0.3)
            s0 = int(st * SR)
            out[s0:s0 + len(tone)] += tone[: len(out) - s0]
        return 0.35 * out
    if name == "token_beep":  # prepaid meter alarm: four short square beeps
        out = np.zeros(int(SR * 1.8))
        for i in range(4):
            tt = np.arange(int(SR * 0.14)) / SR
            tone = np.sign(np.sin(2 * np.pi * 2350 * tt)) * 0.5 + 0.5 * np.sin(2 * np.pi * 2350 * tt)
            tone = _lp_fast(tone, 5000) * _env(len(tone), 0.004, 0.02)
            s0 = int(i * 0.5 * SR)
            out[s0:s0 + len(tone)] += tone
        return 0.22 * out
    if name == "hum":  # "ngung-ngung": compressor motor of a freezer, two swells
        d = 2.4
        tt = np.arange(int(SR * d)) / SR
        f0 = 98 + 4 * np.sin(2 * np.pi * 0.7 * tt)
        x = sum(_tone(f0 * k, d) / k for k in (1, 2, 3, 5))
        am = 0.35 + 0.65 * (0.5 - 0.5 * np.cos(2 * np.pi * tt / 1.2)) ** 1.5
        return 0.35 * _lp_fast(x, 700) * am * _env(len(x), 0.15, 0.4)
    if name == "hall_door_open_recorded":
        # CC0 field recording with audible latch followed by the actual hinge.
        source = ASSETS / "sfx" / "hall_door_open.mp3"
        pcm = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(source),
                                      "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"])
        x = np.frombuffer(pcm, dtype="<f4").copy()
        peak = float(np.max(np.abs(x))) if len(x) else 0.0
        if not len(x) or peak <= 1e-6:
            raise ValueError("The recorded corridor door track is empty")
        return x * (0.42 / peak)
    if name == "creak":  # old door creak
        d = 1.1
        tt = np.arange(int(SR * d)) / SR
        f = 380 + 160 * np.sin(2 * np.pi * 1.3 * tt) + 60 * np.sin(2 * np.pi * 7 * tt)
        pulses = (np.sin(2 * np.pi * np.cumsum(f) / SR) > 0.6).astype(float)
        x = _lp_fast(pulses * _bp_noise(d, 600, 3000, 21)[:len(tt)] * 2 + 0.4 * _tone(f, d, "saw"), 2500)
        return 0.32 * x * _env(len(x), 0.05, 0.25)
    if name == "gulp":
        d = 0.32
        tt = np.arange(int(SR * d)) / SR
        f = 260 - 150 * (tt / d)
        x = _tone(f, d) * np.sin(np.pi * np.clip(tt / d, 0, 1)) ** 2
        return 0.5 * _lp_fast(x, 900)
    if name == "giggle":
        out = np.zeros(int(SR * 0.9))
        for i in range(5):
            tt = np.arange(int(SR * 0.09)) / SR
            fr = 520 - i * 25
            tone = (_tone(fr + 30 * np.sin(2 * np.pi * 30 * tt), 0.09) * np.sin(np.pi * tt / 0.09))
            tone = tone + 0.3 * _bp_noise(0.09, 1500, 5000, i) * np.sin(np.pi * tt / 0.09)
            s0 = int(i * 0.15 * SR)
            out[s0:s0 + len(tone)] += tone
        return 0.18 * out
    y = FXX.make_sfx(name, SR)
    return y if y is not None else np.zeros(10)


def suzuki_pass_cues(scenes, cues, episode):
    """Tie Suzuki's funkot to the visible pass, including its approach and departure."""
    passes = [(s["idx"], f["t0"], min(f["t1"], s["t1"]))
              for s in scenes for f in s.get("fx", []) if f["kind"] == "angkot_pass"]
    if not passes:
        return cues
    tracks = ("dj_funkot_ugal", "bgm_suzuki_01", "bgm_suzuki_02")
    rotation = int(hashlib.sha256(str(episode).encode()).hexdigest()[:8], 16)
    # Replace overlapping explicit pass cues so the same angkot never plays two songs.
    result = [c for c in cues if c["mode"] != "pass" or not any(
        c["t0"] < end and c["t1"] > start for _, start, end in passes)]
    for n, (scene, start, end) in enumerate(passes):
        if end > start:
            result.append(dict(t0=start, t1=end, track=tracks[(rotation + n) % len(tracks)],
                               gain=0.72, mode="pass", scene=scene, offset=0.0))
    return result


def load_music(name):
    if name in ("bgm_suzuki_01", "bgm_suzuki_02", "bgm_pentatonic_01", "bgm_pentatonic_02"):
        import drama_bgm_synth
        _, mood, index = name.split("_")
        return drama_bgm_synth.render(mood, int(index) - 1).astype(np.float32)
    p = ASSETS / "music" / f"{name}.mp3"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def build_audio(epc, dest):
    total = epc["total"]
    N = int(total * SR) + SR
    voice = np.zeros(N, np.float32)
    for sp in epc["speech"]:
        s0 = int(sp["t0"] * SR)
        sm = sp["sm"] if sp["room"] == "dry" else V.apply_room(sp["sm"], sp["room"])
        g = 0.85 if sp["off"] and sp["cid"] != "narrator" else 1.0
        voice[s0:s0 + len(sm)] += sm[: N - s0] * g
    import drama_soundscape as H
    scene_score_guard = (epc.get("ambient_channel") or "pararel") in H.SHARED_SCORE_CHANNELS
    recorded_review = epc.get("ambient_epid") == "ep25"
    if recorded_review:
        import drama_ep25_recorded_audio as REC
        from drama_ep25_long_bed import palette as long_palette
        stereo, score_gain, replaced = H.render_layers(epc, N, SR, long_palette, log=log)
    else:
        stereo, score_gain, replaced = H.render_layers(epc, N, SR, H.palette, log=log)
    fx = np.zeros(N, np.float32)
    cache = {}
    for (t, name) in epc["sfx"]:
        if name == "ghost_reveal" and float(t) in replaced:
            continue
        stop = H.horror_fx_stop(name, t, epc["scenes"]) if scene_score_guard else None
        if stop is not None and stop <= t:
            continue
        if name not in cache:
            if recorded_review:
                # Only existing user-approved recordings. No synthesis fallback.
                if name in ("kunti_voice_laugh","scream_f","ghost_reveal","run_steps","phone_on","phone_off"):
                    cache[name] = REC.sfx(name,SR)
                elif name in ("sundel_voice_laugh","hall_door_open_recorded"):
                    cache[name] = make_sfx(name).astype(np.float32)
                elif name in ("quiet_knocks","quiet_single_knock"):
                    cache[name] = REC.knocks(name,SR)
                else:
                    cache[name] = np.zeros(0,np.float32)
            else:
                cache[name] = make_sfx(name).astype(np.float32)
        s = cache[name]
        s0 = max(0, int(t * SR))
        s1 = min(N, s0 + len(s)) if stop is None else min(N, s0 + len(s), int(stop * SR))
        if s1 > s0:
            sound = s[:s1 - s0]
            if stop is not None and s1 - s0 < len(s):
                sound = sound.copy()
                fade_fx = min(len(sound), max(1, round(.03 * SR)))
                sound[-fade_fx:] *= np.linspace(1, 0, fade_fx)
            if (recorded_review and name in ("kunti_voice_laugh","sundel_voice_laugh")
                    and any(S.get("horror_v8_visuals") and S["t0"]<=t<S["t1"] for S in epc["scenes"])):
                # Only the approved recorded laugh cue; do not amplify past safe
                # peak. Existing stereo mix/true-peak limiter follows as usual.
                gain=min(1.30,.85/max(.001,float(np.max(np.abs(sound)))))
                sound=sound*gain
            fx[s0:s1] += sound
    # Bayu/Nicol use the original non-piano score bus above. Never load legacy
    # scene music for these channels, including cards, hardcoded overrides, and fallback.
    legacy_scenes = [] if scene_score_guard else epc["scenes"]
    music = np.zeros(N, np.float32)
    tracks = {}
    offs = {}
    prev = None
    fade = int(0.5 * SR)
    for S in legacy_scenes:
        name = S.get("music")
        if not name:
            continue
        if name not in tracks:
            tracks[name] = load_music(name)
            offs[name] = int(2.0 * SR) if name != "busybody" else 0
        m = tracks[name]
        # Peek the next scene that has music so the same track stays continuous
        # (no 0.5s fade-out hole at a cut). Only fade when the cue actually changes.
        nxt_name = None
        seen = False
        for T in legacy_scenes:
            if not seen:
                if T is S:
                    seen = True
                continue
            if T.get("music"):
                nxt_name = T.get("music")
                break
        same_next = nxt_name == name
        s0 = int(S["t0"] * SR)
        s1 = min(N, int(S["t1"] * SR) + (0 if same_next else fade))
        n = s1 - s0
        o = offs[name]
        seg = np.resize(m[o:], n) if o + n > len(m) else m[o:o + n]
        offs[name] = (o + int((S["t1"] - S["t0"]) * SR)) % max(1, len(m) - SR)
        e = np.ones(n, np.float32)
        if name != prev and n > 0:
            e[:min(fade, n)] = np.linspace(0, 1, min(fade, n))
        if not same_next and n > 0:
            e[-min(fade, n):] *= np.linspace(1, 0, min(fade, n))
        music[s0:s1] += seg * e
        prev = name
    # duck under voice
    hop = 441
    v_env = np.array([np.sqrt(np.mean(voice[i:i + hop] ** 2)) for i in range(0, N, hop)])
    act = (v_env > 0.02).astype(float)
    k = np.ones(30) / 30
    act = np.clip(np.convolve(act, k, mode="same") * 2, 0, 1)
    duck = np.repeat(1.0 - 0.55 * act, hop)[:N]
    # loud on-screen music cues (Suzuki's DJ tracks, passing angkot): played near FULL volume and only
    # lightly ducked under the (shouted) lines so every word stays intelligible; the background score
    # is muted while a cue plays.
    allowed_music = list(H.allowed_cues(epc)) if scene_score_guard else epc.get("cues", [])
    if recorded_review:
        allowed_music = [c for c in allowed_music if (ASSETS / "music" / (str(c.get("track"))+".mp3")).is_file()
                         and c.get("track") not in ("bgm_suzuki_01","bgm_suzuki_02","bgm_pentatonic_01","bgm_pentatonic_02")]
        tracks["approved_review_bed"]=long_palette(H.APPROVED_SCORE,SR).mean(axis=1)
    cue, cue_on = FXX.build_cue_layer(allowed_music, N, SR, load_music)
    light = np.repeat(1.0 - 0.45 * act, hop)[:N]
    if score_gain is not None:
        music *= score_gain
    mix = voice * 1.0 + fx * 0.9 + music * 0.20 * duck * (1.0 - cue_on) + cue * 0.62 * light
    if stereo is not None and np.any(stereo):
        # Respect visible on-screen audio such as Suzuki's radio; it keeps its own lane.
        stereo *= (1.0 - .78 * cue_on)[:, None]
        stereo += mix[:, None]  # existing dialogue and foley stay centered
        stereo /= max(1.0, float(np.max(np.abs(stereo))) / 0.92)
        # Inspect the folded-down mix too: don't hide dead air in one channel.
        mid = stereo.mean(axis=1)
        filled = fill_dead_air(mid, tracks, epc)
        stereo += (filled - mid)[:, None]
        mix = stereo / max(1.0, float(np.max(np.abs(stereo))) / 0.95)
    else:
        mix /= max(1.0, float(np.max(np.abs(mix))) / 0.95)
        mix = fill_dead_air(mix, tracks, epc)
    tmp = dest.with_suffix(".raw.wav")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(2 if mix.ndim == 2 else 1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
    _run(["ffmpeg", "-y", "-i", str(tmp), "-af", "loudnorm=I=-15:TP=-1.5:LRA=11", "-ar", str(SR), "-ac", "2", str(dest)])
    tmp.unlink(missing_ok=True)


# ------------------------------------------------------------------ t859u early audio QA
EARLY_QA = {}
DEAD_AIR_DB = -36.0      # pre-loudnorm; loudnorm adds a few dB, final QA threshold is -32 dB
DEAD_AIR_MAX_S = 2.5


def dead_air_runs(x, sr=None, thr_db=DEAD_AIR_DB, min_s=DEAD_AIR_MAX_S):
    sr = sr or SR
    hop = int(0.1 * sr)
    n = len(x) // hop
    if n <= 0:
        return []
    env = np.sqrt(np.mean(x[: n * hop].reshape(n, hop).astype(np.float64) ** 2, axis=1) + 1e-12)
    quiet = 20 * np.log10(env) < thr_db
    runs, i = [], 0
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]:
                j += 1
            if (j - i) * 0.1 >= min_s:
                runs.append((i * 0.1, j * 0.1))
            i = j
        else:
            i += 1
    return runs


def fill_dead_air(mix, tracks, epc, sr=None):
    """Find silent stretches in the finished mix (no voice, no fx, no music) and lay a soft music/room-tone bed
    under them. Logs EARLY QA so a bad episode is visible before any frame is rendered."""
    sr = sr or SR
    total = epc.get("total") or len(mix) / sr
    runs = [(a, b) for a, b in dead_air_runs(mix, sr) if a < total - 0.5]
    EARLY_QA.clear()
    EARLY_QA.update(dead_air=[dict(start=round(a, 1), end=round(min(b, total), 1)) for a, b in runs])
    if not runs:
        log("EARLY QA audio: no dead air > %.1fs" % DEAD_AIR_MAX_S)
        return mix
    bed = None
    for t in (tracks or {}).values():
        try:
            arr = np.asarray(t, np.float32)
            if arr.ndim == 1 and len(arr) > sr:
                bed = arr
                break
        except Exception:  # noqa
            continue
    if bed is None:   # soft brown-noise room tone
        rng = np.random.default_rng(7)
        bed = np.cumsum(rng.standard_normal(sr * 8).astype(np.float32))
        bed -= np.convolve(bed, np.ones(2048) / 2048, mode="same")
    target = 10 ** (-27.0 / 20)
    out = mix.copy()
    for a, b in runs:
        s0, s1 = int(a * sr), min(len(mix), int(min(b, total) * sr))
        if s1 - s0 < sr:
            continue
        seg = np.resize(bed, s1 - s0).astype(np.float32)
        r = float(np.sqrt(np.mean(seg ** 2)) + 1e-9)
        seg *= target / r
        f = min(int(0.3 * sr), (s1 - s0) // 3)
        seg[:f] *= np.linspace(0, 1, f)
        seg[-f:] *= np.linspace(1, 0, f)
        out[s0:s1] += seg
    log(f"EARLY QA audio: filled {len(runs)} dead-air gap(s) before render: {EARLY_QA['dead_air'][:6]}")
    EARLY_QA["filled"] = len(runs)
    return out


# ------------------------------------------------------------------ main

def render(epc, out, workers=8, t_start=0.0, t_end=None):
    total = epc["total"]
    t_end = total if t_end is None else min(t_end, total)
    f0, f1 = int(t_start * FPS), int(t_end * FPS)
    CACHE.mkdir(exist_ok=True)
    audio = CACHE / "mix.wav"
    log(f"rendering {t_start:.1f}-{t_end:.1f}s ({f1 - f0} frames @ {FPS} fps); building audio")
    build_audio(epc, audio)
    vid = CACHE / "video.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                           "-pix_fmt", "yuv420p", str(vid)], stdin=subprocess.PIPE)
    with ProcessPoolExecutor(max_workers=workers, initializer=_worker_init, initargs=(epc,)) as ex:
        for i, buf in enumerate(ex.map(render_frame, range(f0, f1), chunksize=10)):
            ff.stdin.write(buf)
            if i % 300 == 0:
                log(f"frame {i}/{f1 - f0}")
    ff.stdin.close()
    ff.wait()
    dur = (f1 - f0) / FPS
    afilt = "anull"
    if t_start > 0 or t_end < total:
        afilt = f"afade=t=in:d=0.25,afade=t=out:st={max(0, dur - 0.5):.2f}:d=0.5"
    _run(["ffmpeg", "-y", "-i", str(vid), "-ss", f"{t_start:.3f}", "-t", f"{dur:.3f}", "-i", str(audio),
          "-map", "0:v", "-map", "1:a", "-af", afilt, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
          "-shortest", "-movflags", "+faststart", str(out)])
    log("wrote", out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/drama_sample.mp4")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--frames", default="", help="comma list of seconds to dump as PNG instead of rendering")
    ap.add_argument("--frame-dir", default="/workspace")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--episode", default="drama_episode1")
    ap.add_argument("--marks", default="", help="write the spoken-line timeline (t0,t1,cid,text) as JSON")
    ap.add_argument("--strict", action="store_true", help="abort if any voice line is missing (no silent/robotic fallback)")
    ap.add_argument("--satpam", default="", help="write the satpam geometry check (overlap / half-cut) JSON; with --strict exit 3 on failure")
    ap.add_argument("--commit-ambient", action="store_true",
                    help="record this episode's ambient variants in drama_auto/ambient_state.json (per channel)")
    ap.add_argument("--audio-only", action="store_true",
                    help="t859u preflight: compile + build the final audio mix (with early dead-air QA) into --out (.wav), no frames")
    ap.add_argument("--early-qa", default="", help="write the early audio QA JSON here")
    args = ap.parse_args()
    import importlib
    global VOICE_ENGINE
    EP1 = importlib.import_module(args.episode)
    VOICE_ENGINE = getattr(EP1, "VOICE_ENGINE", "edge")
    EPMETA.update(title=getattr(EP1, "TITLE", ""), part=getattr(EP1, "PART", 1), series=getattr(EP1, "SERIES", ""),
                  logo=getattr(EP1, "LOGO", "GANG KENARI"), cont=getattr(EP1, "CONT", None), next=getattr(EP1, "NEXT", None), cast=getattr(EP1, "TITLE_CAST", None) or
                  ["ujang", "ningsih", "harjo", "bayu", "dewi"], end=getattr(EP1, "END", None),
                  epid=os.environ.get("DRAMA_AMBIENT_EPID") or getattr(EP1, "EPID", None) or f"{getattr(EP1, 'SERIES', 'ep')}-{getattr(EP1, 'PART', 0)}")
    epc = compile_episode(EP1.EPISODE)
    if MISSING_LINES:
        log(f"WARNING: {len(MISSING_LINES)} voice lines missing (silent placeholders)")
        if args.strict:
            raise SystemExit(f"strict: {len(MISSING_LINES)} voice lines missing -> not rendering")
    log(f"compiled: {epc['total']:.1f}s, {len(epc['speech'])} lines")
    if args.satpam:
        import drama_satpam
        probs, stats = drama_satpam.check_compiled(epc, sys.modules[__name__])
        p2, st2 = drama_satpam.check_sfx(epc)
        probs, stats = probs + p2, dict(stats, sfx=st2)
        drama_satpam.report(args.satpam, dict(ok=not probs, problems=probs, stats=stats))
        log(f"satpam geometry: {'OK' if not probs else 'FAIL'} {stats} {probs[:5]}")
        if probs and args.strict:
            raise SystemExit(3)
    if args.marks:
        def review_actions(S):
            exact_ep25=bool(S.get("horror_v8_visuals") and (EPMETA.get("epid") or os.environ.get("DRAMA_AMBIENT_EPID"))=="ep25")
            if not S.get("side_hall") and not exact_ep25: return []
            samples=[]
            t0,t1=S["t0"],S["t1"]
            def add(kind,times):
                valid=sorted(set(round(t,3) for t in times if t0+.002<t<t1-.002))
                if valid:samples.append(dict(kind=kind,times=valid))
            for f in S["fx"]:
                kind=f["kind"];a,b=f["t0"],f["t1"]
                if kind=="inspection_door":
                    add(kind,[a-.12,a+.18,a+(b-a)*.39,a+(b-a)*.62,a+(b-a)*.93])
                    if f.get("p",{}).get("reveal_tuyul"):
                        add("tuyul_service_reveal",[a+(b-a)*q for q in (.25,.36,.44,.55,.73,.90,.97)])
                elif kind=="key_pickup":
                    from drama_side_hall import PICK_CONTACT
                    add(kind,[a-.2,a+.38,a+PICK_CONTACT,a+PICK_CONTACT+1.,b-.16])
                elif kind=="key_store":
                    add(kind,[a-.10,a+(b-a)*.50,a+(b-a)*.85])
                elif kind in ("key_check","side_knock"):
                    add(kind,[a+(b-a)*.24,a+(b-a)*.65])
                elif kind=="ghost" and f.get("p",{}).get("key_chase"):
                    add("key_chase",[a+(b-a)*u for u in (.08,.22,.40,.57,.70,.84,.94)])
                    if f["p"].get("honde_cameo"):
                        lead=float(f["p"].get("honde_lead",0.))
                        add("honde_startle",[a+lead+1.13,a+lead+1.44,a+lead+1.8])
                        add("wall_bump",[a+lead+4.7,a+lead+4.91,a+lead+5.18,a+lead+5.8,a+lead+6.5])
                elif kind=="angkot_window" and f.get("p",{}).get("label")=="honde-west-glass":
                    add("honde_window",[a+(b-a)*q for q in (.03,.20,.35,.47,.61,.78)])
                elif exact_ep25 and kind in ("chase","ghost"):
                    add(kind,[a+(b-a)*q for q in (.08,.28,.52,.76,.92)])
                elif exact_ep25 and kind=="flicker":
                    add(kind,[a+(b-a)*q for q in (.07,.15,.24,.34,.44,.67,.88,.96)])
            if exact_ep25:
                for actor in S.get("actors",{}).values():
                    for at,pose in actor["pose"].keys:
                        if at>=t0-.001 and pose in ("sit","stand"):
                            add(pose,[at+.06,at+.32,at+.60])
            if not any(x["kind"]=="key_chase" for x in samples):
                walks=sorted(set((a,b) for rows in S["walks"].values() for a,b,_,_ in rows))
                if walks:
                    add("walk",[a+(b-a)*u for a,b in walks for u in (.10,.5,.9)])
            return samples
        marks = [dict(t0=round(a, 2), t1=round(b, 2), cid=c, text=tx) for S in epc["scenes"] for (a, b, c, tx, off) in S["subs"]]
        scene_marks = [
            dict(si=S["source_scene"], t0=round(S["t0"], 3), t1=round(S["t1"], 3),
                 review_actions=review_actions(S),
                 inspection=[round(f["t0"] + (f["t1"] - f["t0"]) * .58, 3)
                             for f in S["fx"] if f["kind"] == "inspection_door"],
                 inspection_phases=[
                     [round(max(S["t0"] + .01, f["t0"] - .65), 3),
                      round(f["t0"] + (f["t1"] - f["t0"]) * .07, 3),
                      round(f["t0"] + (f["t1"] - f["t0"]) * .22, 3)]
                     for f in S["fx"] if f["kind"] == "inspection_door"
                 ])
            for S in epc["scenes"] if "source_scene" in S
        ]
        Path(args.marks).write_text(json.dumps(dict(total=round(epc["total"], 2), lines=marks, scenes=scene_marks),
                                               ensure_ascii=False), encoding="utf-8")
    for S in epc["scenes"]:
        log(f"  scene {S['idx']} {S['kind']:6s} {S['bg']:11s} {S['t0']:6.1f}-{S['t1']:6.1f}")
        for (t0, t1, cid, text, off) in S["subs"]:
            log(f"      {t0:6.1f} {cid:8s} {text}")
        for f in S["fx"]:
            log(f"      {f['t0']:6.1f} fx {f['kind']}")
    if args.audio_only:
        build_audio(epc, Path(args.out))
        if args.early_qa:
            Path(args.early_qa).write_text(json.dumps(dict(EARLY_QA, total=round(epc["total"], 2)), ensure_ascii=False))
        log("audio-only preflight wrote", args.out)
        return
    if args.frames:
        _worker_init(epc)
        for s in args.frames.split(","):
            i = int(float(s) * FPS)
            Image.frombytes("RGB", (W, H), render_frame(i)).save(Path(args.frame_dir) / f"dbg_{float(s):06.2f}.png")
        if args.commit_ambient or os.environ.get("DRAMA_AMBIENT_COMMIT"):
            AMB.record(epc["ambient_channel"], epc["ambient_epid"], epc.get("ambient_used") or [])
        return
    render(epc, Path(args.out), args.workers, args.start, args.end)
    if args.early_qa:
        Path(args.early_qa).write_text(json.dumps(dict(EARLY_QA, total=round(epc["total"], 2)), ensure_ascii=False))
    if args.commit_ambient or os.environ.get("DRAMA_AMBIENT_COMMIT"):
        AMB.record(epc["ambient_channel"], epc["ambient_epid"], epc.get("ambient_used") or [])


if __name__ == "__main__":
    main()

