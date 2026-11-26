#!/usr/bin/env python3
"""Drama channel (name TBD): original Indonesian 2D comedy-drama episodes.

Separate module from horror_yt.py (Pararel Story), kids_yt.py and the Rosa
pipelines. It never reads/writes any YouTube/TikTok/Meta tokens and has NO
upload code yet: the channel is undecided. Output is a local MP4.

  python drama_yt.py --out /workspace/drama_sample.mp4 --stills /workspace

Visual rig: drama_rig.py (characters), drama_sets.py (backgrounds).
Voices: free edge-tts (id-ID / jv-ID / su-ID neural voices, distinct pitch and
rate per character, no cloning). Music: CC0 FreePD tracks in drama_assets/music.
SFX: synthesised in numpy here (no third-party samples).
"""
from __future__ import annotations

import argparse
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
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance

import drama_rig as R
import drama_sets as SETS

BASE = Path(__file__).resolve().parent
ASSETS = BASE / "drama_assets"
CACHE = BASE / "drama_cache"
FONT_T = ASSETS / "fonts" / "LuckiestGuy-Regular.ttf"
FONT_B = ASSETS / "fonts" / "Poppins-ExtraBold.ttf"
FONT_M = ASSETS / "fonts" / "Poppins-Bold.ttf"

W, H, FPS = 1920, 1080, 25
SR = 44100
FLOOR = 1000.0
PPU = 6.4  # world px per rig unit (character ~640 px tall in a wide shot)
PLATE_SCALE = 2.0
NARRATOR_VOICE = ("id-ID-ArdiNeural", "-2Hz", "+4%")
NAME_COL = {"harjo": (156, 84, 44), "ningsih": (36, 140, 142), "bayu": (220, 160, 20),
            "ujang": (236, 116, 36), "dewi": (96, 168, 98), "narrator": (90, 90, 110)}


def log(*a):
    print("[drama]", *a, flush=True)


# ------------------------------------------------------------------ TTS

def _run(cmd, **kw):
    return subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, **kw)


async def _tts(text, voice, pitch, rate, volume, dest_mp3):
    import edge_tts
    comm = edge_tts.Communicate(text, voice, pitch=pitch, rate=rate, volume=volume)
    await comm.save(str(dest_mp3))


def tts(text, cid, whisper=False):
    if cid == "narrator":
        voice, pitch, rate = NARRATOR_VOICE
    else:
        voice, pitch, rate = R.CAST[cid]["voice"]
    volume = "+0%"
    if whisper:
        rate = f"{int(rate.rstrip('%')) - 14:+d}%"
        volume = "-25%"
    key = hashlib.sha1(f"{text}|{voice}|{pitch}|{rate}|{volume}".encode()).hexdigest()[:16]
    d = CACHE / "tts"
    d.mkdir(parents=True, exist_ok=True)
    wav = d / f"{key}.wav"
    if not wav.is_file():
        mp3 = d / f"{key}.mp3"
        for attempt in range(4):
            try:
                asyncio.run(_tts(text, voice, pitch, rate, volume, mp3))
                break
            except Exception as exc:  # noqa: BLE001
                log("tts retry", attempt, exc)
                if attempt == 3:
                    raise
        _run(["ffmpeg", "-y", "-i", str(mp3), "-af",
              "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,"
              "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,"
              "highpass=f=70,acompressor=threshold=-18dB:ratio=3:attack=5:release=80",
              "-ar", str(SR), "-ac", "1", str(wav)])
    with wave.open(str(wav)) as w:
        n = w.getnframes()
        data = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
    return data


def envelope(samples):
    hop = SR // FPS
    n = max(1, len(samples) // hop)
    rms = np.array([np.sqrt(np.mean(samples[i * hop:(i + 1) * hop] ** 2) + 1e-9) for i in range(n)])
    peak = np.percentile(rms, 95) + 1e-6
    return np.clip(rms / peak, 0, 1.2)


# ------------------------------------------------------------------ timeline

class Track:
    """Step keyframes: value holds until next key."""

    def __init__(self, v0):
        self.keys = [(-1e9, v0)]

    def set(self, t, v):
        self.keys.append((t, v))

    def at(self, t):
        v = self.keys[0][1]
        for tk, vk in self.keys:
            if tk <= t:
                v = vk
            else:
                break
        return v

    def prev_change(self, t):
        """(time of last change <= t, previous value)"""
        prev = self.keys[0][1]
        last_t, cur = -1e9, self.keys[0][1]
        for tk, vk in self.keys:
            if tk <= t:
                prev, cur, last_t = cur, vk, tk
            else:
                break
        return last_t, prev, cur


ATTRS = ("pose", "gesture", "expr", "prop", "box", "look", "turn")


def compile_episode(ep):
    scenes = []
    speech = []   # (t0, t1, cid, env, samples, scene_idx, off)
    sfx = []      # (t, name)
    t = 0.0
    for si, sc in enumerate(ep):
        kind = sc.get("kind", "scene")
        S = dict(idx=si, kind=kind, bg=sc["bg"], t0=t, music=sc.get("music"), actors={}, props={},
                 cams=[], fx=[], walks={}, subs=[])
        if kind == "title":
            S["t1"] = t + sc["dur"]
            sfx.append((t + 0.15, "whoosh"))
            sfx.append((t + 0.55, "pop"))
            sfx.append((t + 1.1, "pop"))
            t = S["t1"]
            scenes.append(S)
            continue
        if kind == "end":
            sm = tts(sc["narration"], "narrator")
            env = envelope(sm)
            dur = len(sm) / SR
            speech.append((t + 0.6, t + 0.6 + dur, "narrator", env, sm, si, True))
            S["subs"].append((t + 0.6, t + 0.6 + dur, "narrator", sc["narration"], True))
            S["t1"] = t + 0.6 + dur + 1.6
            sfx.append((t + 0.2, "whoosh"))
            t = S["t1"]
            scenes.append(S)
            continue
        for cid, a in sc["actors"].items():
            A = {k: Track(a.get(k, d)) for k, d in (("pose", "stand"), ("gesture", "idle"), ("expr", "normal"),
                                                   ("prop", None), ("box", False), ("look", "auto"),
                                                   ("turn", "auto"))}
            A["x0"] = a["x"]
            A["y"] = a.get("y", FLOOR)
            S["actors"][cid] = A
            S["walks"][cid] = []
        for pid, pa in sc.get("props", {}).items():
            S["props"][pid] = dict(kind=pa["kind"], x=pa["x"], y=pa["y"], vis=Track(pa.get("visible", True)))
        S["speaking"] = []
        if t == S["t0"]:
            pass
        last_speaker = None
        for b in sc["beats"]:
            op = b[0]
            if op == "cam":
                S["cams"].append((t, b[1]))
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
                S["fx"].append(dict(kind=kindfx, target=target, t0=t, t1=t + dur, p=params))
            elif op == "walk":
                _, cid, x1, dur = b
                x0 = actor_x(S, cid, t)
                S["walks"][cid].append((t, t + dur, x0, x1))
                # footsteps
                stride = 46 * PPU * R.CAST[cid]["height"] / 2
                steps = int(abs(x1 - x0) / stride)
                for i in range(steps):
                    sfx.append((t + dur * (i + 0.5) / max(1, steps), "step"))
                t += dur
            elif op == "say":
                _, cid, text, o = b
                if "cam" in o:
                    S["cams"].append((t, o["cam"]))
                if cid in S["actors"]:
                    A = S["actors"][cid]
                    for k in ("expr", "gesture", "prop", "look", "turn"):
                        if k in o:
                            A[k].set(t, o[k])
                sm = tts(text, cid, o.get("whisper", False))
                env = envelope(sm)
                dur = len(sm) / SR
                off = o.get("off", False) or cid not in S["actors"]
                speech.append((t, t + dur, cid, env, sm, si, off))
                S["speaking"].append((t, t + dur, cid, env))
                S["subs"].append((t, t + dur, cid, text, off))
                last_speaker = cid
                t += dur + 0.28
        S["t1"] = t + 0.15
        t = S["t1"]
        scenes.append(S)
    # scene transition wipes (between regular scenes)
    for a, b in zip(scenes, scenes[1:]):
        if a["kind"] == "scene" and b["kind"] == "scene":
            sfx.append((b["t0"] - 0.12, "whoosh"))
    return dict(scenes=scenes, speech=speech, sfx=sfx, total=t)


def actor_x(S, cid, t):
    A = S["actors"][cid]
    x = A["x0"]
    for (t0, t1, x0, x1) in S["walks"][cid]:
        if t >= t1:
            x = x1
        elif t >= t0:
            u = (t - t0) / (t1 - t0)
            return x0 + (x1 - x0) * u
    return x


def walking(S, cid, t):
    for (t0, t1, x0, x1) in S["walks"][cid]:
        if t0 <= t < t1:
            u = (t - t0) / (t1 - t0)
            dist = abs(x1 - x0) * u
            return True, dist, (1 if x1 > x0 else -1)
    return False, 0.0, 0


def ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def blend_gesture(track, t, dur=0.24):
    last_t, prev, cur = track.prev_change(t)
    g1 = R.GESTURES.get(cur, R.GESTURES["idle"])
    if t - last_t >= dur:
        return g1, cur
    g0 = R.GESTURES.get(prev, R.GESTURES["idle"])
    u = ease((t - last_t) / dur)
    out = tuple(tuple(g0[i][j] + (g1[i][j] - g0[i][j]) * u for j in range(2)) for i in range(2))
    return out, cur


def actor_head_world(S, cid, t):
    A = S["actors"][cid]
    k = PPU * R.CAST[cid]["height"]
    sit = A["pose"].at(t) == "sit"
    return actor_x(S, cid, t), A["y"] - (71.5 if sit else 80.5) * k


def cam_for(S, spec, t):
    if spec == "wide":
        return 960.0, 540.0, 1.0
    kind = spec[0]
    if kind == "pt":
        return float(spec[1]), float(spec[2]), float(spec[3])
    if kind == "med":
        hx, hy = actor_head_world(S, spec[1], t)
        z = 1.95
        return hx, hy + (0.5 - 0.40) * H / z, z
    if kind == "close":
        hx, hy = actor_head_world(S, spec[1], t)
        z = 2.9
        return hx, hy + (0.5 - 0.47) * H / z, z
    if kind == "two":
        a = actor_head_world(S, spec[1], t)
        b = actor_head_world(S, spec[2], t)
        dx = abs(a[0] - b[0])
        z = max(1.0, min(1.75, W * 0.78 / (dx + 420)))
        hy = (a[1] + b[1]) / 2
        return (a[0] + b[0]) / 2, hy + (0.5 - 0.36) * H / z, z
    return 960.0, 540.0, 1.0


def clamp_cam(cx, cy, z):
    vw, vh = W / z, H / z
    cx = min(max(cx, vw / 2), 1920 - vw / 2)
    cy = min(max(cy, vh / 2), 1080 - vh / 2)
    return cx, cy, z


def camera(S, t):
    """Returns (base_cam, post) where base_cam is constant during a hold (so sprite
    caches hit) and post=(zoom, ox, oy) is applied to the composited frame."""
    cams = [c for c in S["cams"] if c[0] <= t + 1e-6]
    if not cams:
        spec, ts = "wide", S["t0"]
    else:
        ts, spec = cams[-1]
    cx, cy, z = clamp_cam(*cam_for(S, spec, ts))
    hold = t - ts
    pz = 1.0 + min(hold, 6.0) * 0.006  # slow push-in keeps holds alive
    ox = oy = 0.0
    for f in S["fx"]:
        if f["t0"] <= t < f["t1"]:
            u = (t - f["t0"]) / (f["t1"] - f["t0"])
            if f["kind"] == "punch":
                pz *= 1.0 + 0.12 * math.sin(math.pi * min(1, u * 1.6)) * (1 - u * 0.3)
            elif f["kind"] == "shake":
                amp = 16 * (1 - u)
                ox += amp * math.sin(t * 90.0)
                oy += amp * math.cos(t * 77.0)
    return (cx, cy, z), (pz, ox, oy)


def post_cam(fr, post):
    pz, ox, oy = post
    if pz <= 1.0005 and abs(ox) < 0.5 and abs(oy) < 0.5:
        return fr
    vw, vh = W / pz, H / pz
    x0 = (W - vw) / 2 + ox
    y0 = (H - vh) / 2 + oy
    x0 = min(max(0, x0), W - vw)
    y0 = min(max(0, y0), H - vh)
    return fr.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + vw, y0 + vh))


# ------------------------------------------------------------------ frame render

_PLATES = {}


def get_plate(name, scale):
    key = (name, scale)
    if key not in _PLATES:
        _PLATES[key] = SETS.plate(name, scale)
    return _PLATES[key]


def bg_view(name, cx, cy, z):
    vw, vh = W / z, H / z
    x0, y0 = cx - vw / 2, cy - vh / 2
    if z < 1.25:
        pl = get_plate(name, 1.0)
        return pl.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + vw, y0 + vh))
    pl = get_plate(name, PLATE_SCALE)
    s = PLATE_SCALE
    return pl.resize((W, H), Image.BICUBIC, box=(x0 * s, y0 * s, (x0 + vw) * s, (y0 + vh) * s), reducing_gap=None)


def _font(path, size):
    return ImageFont.truetype(str(path), int(size))


def speaking_level(S, cid, t):
    for (t0, t1, c, env) in S["speaking"]:
        if c == cid and t0 <= t < t1:
            i = int((t - t0) * FPS)
            v = float(env[min(i, len(env) - 1)])
            return v, True
    return 0.0, False


def current_speaker(S, t):
    best = None
    for (t0, t1, c, env) in S["speaking"]:
        if t0 - 0.05 <= t <= t1 + 0.6 and c in S["actors"]:
            best = c
    return best


def mouth_level(v):
    if v < 0.12:
        return 0
    if v < 0.38:
        return 1
    if v < 0.7:
        return 2
    return 3


def actor_state(S, cid, t):
    A = S["actors"][cid]
    ch = R.CAST[cid]
    st = {}
    pose = A["pose"].at(t)
    isw, dist, dirn = walking(S, cid, t)
    hands, gname = blend_gesture(A["gesture"], t)
    st["hands"] = hands
    st["hand_kind"] = R.HAND_KIND.get(gname, ("fist", "fist"))
    st["expr"] = A["expr"].at(t)
    st["prop"] = A["prop"].at(t)
    st["box"] = A["box"].at(t)
    v, talking = speaking_level(S, cid, t)
    st["mouth"] = mouth_level(v) if talking else 0
    seed = sum(map(ord, cid))
    st["blink"] = ((t + seed * 0.37) % 3.6) < 0.12 and st["expr"] != "happy"
    # breathing / talking bob
    st["bob"] = 0.35 * math.sin(2 * math.pi * (t / 3.1 + seed * 0.1))
    st["tilt"] = 0.0
    if talking:
        st["tilt"] = 3.0 * math.sin(2 * math.pi * 1.6 * t) * min(1.0, v + 0.2)
        st["bob"] += 0.6 * v
        # little hand beats while talking
        if gname in ("idle", "explain", "cup_explain", "both_out", "akimbo", "shrug"):
            j = 1.6 * v * math.sin(2 * math.pi * 2.2 * t)
            (rx, ry), (lx, ly) = st["hands"]
            st["hands"] = ((rx, ry - j), (lx, ly + j * 0.5))
    if gname == "wave_r" or gname == "phone_wave":
        (rx, ry), (lx, ly) = st["hands"]
        w = 4.0 * math.sin(2 * math.pi * 2.6 * t)
        if gname == "wave_r":
            st["hands"] = ((rx + w, ry), (lx, ly))
        else:
            st["hands"] = ((rx, ry), (lx - w, ly))
    if st["expr"] == "shock" and not talking:
        st["bob"] -= 0.8 * abs(math.sin(t * 30)) * 0  # freeze-y
    # gaze
    x = actor_x(S, cid, t)
    look = A["look"].at(t)
    turn = A["turn"].at(t)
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
    if isw:
        lk = float(dirn)
    tn = 0.45 * lk if turn == "auto" else float(turn)
    if isw:
        tn = 0.7 * dirn
    st["look"], st["turn"] = lk, tn
    if isw:
        st["pose"] = "walk"
        stride = 46 * PPU * ch["height"]
        st["phase"] = dist / stride
    else:
        st["pose"] = pose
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
            name = "Narator" if cid == "narrator" else R.CAST[cid]["name"]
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


def draw_logo(frame):
    d = ImageDraw.Draw(frame)
    f = _font(FONT_T, 34)
    d.rounded_rectangle([28, 24, 270, 76], radius=24, fill=(255, 214, 70), outline=(20, 16, 18), width=4)
    d.text((149, 52), "GANG KENARI", font=f, fill=(220, 50, 50), anchor="mm", stroke_width=2, stroke_fill=(20, 16, 18))


def draw_fx_overlay(frame, S, t, anchors, cam, layer="front"):
    d = ImageDraw.Draw(frame, "RGBA")
    cx, cy, z = cam
    for f in S["fx"]:
        if not (f["t0"] <= t < f["t1"]):
            continue
        u = (t - f["t0"]) / (f["t1"] - f["t0"])
        k = f["kind"]
        if (k == "speed") != (layer == "back"):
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
                hx, hy = an["head"]
                pop = min(1.0, u * 5)
                f2 = _font(FONT_T, int(110 * pop * z) + 1)
                _outlined_text(d, (hx, hy - 150 * z), "!", f2, (255, 214, 70), int(6 * z))
        elif k == "text":
            f2 = _font(FONT_B, 54)
            a = int(255 * min(1, u * 4) * min(1, (1 - u) * 4))
            d.text((W - 380, H - 250), f["p"]["text"], font=f2, fill=(255, 255, 255, a), anchor="mm",
                   stroke_width=5, stroke_fill=(20, 16, 18, a))


def bersambung(frame, u):
    g = ImageEnhance.Color(frame).enhance(0.35)
    g = ImageEnhance.Brightness(g).enhance(0.75)
    frame.paste(g)
    d = ImageDraw.Draw(frame)
    slide = ease(min(1, u * 3))
    f = _font(FONT_T, 150)
    x = -700 + (W / 2 + 700) * slide
    _outlined_text(d, (x, H / 2 - 40), "BERSAMBUNG...", f, (255, 214, 70), 10)
    if u > 0.35:
        f2 = _font(FONT_B, 54)
        _outlined_text(d, (W / 2, H / 2 + 100), "Nantikan Part 2!", f2, (255, 255, 255), 6)


def render_title(t, S):
    u = t - S["t0"]
    cx, cy, z = clamp_cam(960, 540, 1.0 + 0.03 * u)
    fr = bg_view(S["bg"], cx, cy, z)
    d = ImageDraw.Draw(fr, "RGBA")
    d.rectangle([0, 0, W, H], fill=(20, 16, 30, 90))
    p1 = ease(min(1, u / 0.5))
    f = _font(FONT_T, int(170 * (0.6 + 0.4 * p1)))
    _outlined_text(d, (W / 2, 380), "PAKET MISTERIUS", f, (255, 214, 70), 12)
    if u > 0.5:
        p2 = ease(min(1, (u - 0.5) / 0.4))
        f2 = _font(FONT_T, int(90 * p2) + 1)
        _outlined_text(d, (W / 2, 540), "PART 1", f2, (255, 255, 255), 8)
    if u > 1.0:
        # cast pop-in line-up
        order = ["ujang", "ningsih", "harjo", "bayu", "dewi"]
        for i, cid in enumerate(order):
            pu = ease(min(1, (u - 1.0 - i * 0.12) / 0.3))
            if pu <= 0:
                continue
            x = 420 + i * 270
            R.draw_character(fr, cid, PPU * 0.62, x, H - 6 + (1 - pu) * 420,
                             dict(expr="happy" if i % 2 == 0 else "normal", hands=R.GESTURES["wave_r" if i == 3 else "idle"],
                                  hand_kind=("open", "fist") if i == 3 else ("fist", "fist"), turn=0.0,
                                  blink=False))
    f3 = _font(FONT_B, 40)
    _outlined_text(d, (W / 2, 640), "Animasi Drama Komedi • Gang Kenari", f3, (255, 255, 255), 5)
    return fr


def render_end(t, S):
    u = t - S["t0"]
    fr = bg_view(S["bg"], 960, 540, 1.0).filter(ImageFilter.GaussianBlur(6))
    d = ImageDraw.Draw(fr, "RGBA")
    d.rectangle([0, 0, W, H], fill=(20, 16, 30, 110))
    f = _font(FONT_T, 96)
    _outlined_text(d, (W / 2, 200), "ISI PAKETNYA APA, YA?", f, (255, 214, 70), 9)
    f2 = _font(FONT_B, 50)
    _outlined_text(d, (W / 2, 320), "Tulis tebakanmu di kolom komentar!", f2, (255, 255, 255), 5)
    # subscribe + like buttons (generic, animated)
    pulse = 1 + 0.06 * math.sin(u * 6)
    bw, bh = 420 * pulse, 110 * pulse
    d.rounded_rectangle([W / 2 - bw - 30, 430, W / 2 - 30, 430 + bh], radius=30, fill=(222, 40, 40), outline=(20, 16, 18), width=6)
    _outlined_text(d, (W / 2 - 30 - bw / 2, 430 + bh / 2), "SUBSCRIBE", _font(FONT_T, 64 * pulse), (255, 255, 255), 4)
    d.rounded_rectangle([W / 2 + 30, 430, W / 2 + 30 + bw * 0.7, 430 + bh], radius=30, fill=(40, 120, 200), outline=(20, 16, 18), width=6)
    _outlined_text(d, (W / 2 + 30 + bw * 0.35, 430 + bh / 2), "LIKE", _font(FONT_T, 64 * pulse), (255, 255, 255), 4)
    # box + cast
    order = [("harjo", "worried"), ("ningsih", "smug"), ("bayu", "happy"), ("dewi", "smug"), ("ujang", "normal")]
    for i, (cid, e) in enumerate(order):
        x = 300 + i * 330
        v = 0.0
        R.draw_character(fr, cid, PPU * 0.7, x, H + 60, dict(expr=e, hands=R.GESTURES["idle"], turn=0.0,
                                                             bob=0.6 * math.sin(u * 4 + i)))
    spr = R.prop_sprite("box", round(PPU * 1.6, 2))
    R._paste_rot(fr, spr[0], spr[1], 6 * math.sin(u * 20) if (u % 2) < 0.5 else 0, (W / 2, 850))
    f3 = _font(FONT_T, 90)
    _outlined_text(d, (W / 2 + 120, 700), "?", f3, (255, 214, 70), 7)
    return fr


def render_scene(t, S):
    cam, post = camera(S, t)
    cx, cy, z = cam
    fr = bg_view(S["bg"], cx, cy, z)
    items = []
    for cid in S["actors"]:
        st, x = actor_state(S, cid, t)
        items.append((S["actors"][cid]["y"], "a", cid, st, x))
    for pid in S["props"]:
        items.append((S["props"][pid]["y"], "p", pid, None, None))
    items.sort(key=lambda it: it[0])
    draw_fx_overlay(fr, S, t, {}, cam, layer="back")
    anchors = {}
    for y, typ, ident, st, x in items:
        if typ == "p":
            draw_prop_world(fr, S, ident, t, cam)
            continue
        sx, sy = (x - cx) * z + W / 2, (y - cy) * z + H / 2
        if sx < -600 * z or sx > W + 600 * z:
            continue
        an = R.draw_character(fr, ident, round(PPU * z, 2), sx, sy, st)
        anchors[ident] = an
    fr = post_cam(fr, post)
    if post[0] > 1.0005:
        pz = post[0]
        anchors = {k: {n: ((x - W / 2) * pz + W / 2, (y - H / 2) * pz + H / 2) for n, (x, y) in v.items()}
                   for k, v in anchors.items()}
    draw_fx_overlay(fr, S, t, anchors, cam)
    for f in S["fx"]:
        if f["kind"] == "bersambung" and f["t0"] <= t:
            # freeze the frame at the start of the cliffhanger card
            return None
    draw_logo(fr)
    draw_subs(fr, S, t)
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
    if S["kind"] == "title":
        fr = render_title(t, S)
    elif S["kind"] == "end":
        fr = render_end(t, S)
    else:
        fr = render_scene(t, S)
        if fr is None:
            fb = [f for f in S["fx"] if f["kind"] == "bersambung"][0]
            base = render_scene(fb["t0"] - 0.5 / FPS, S) if fb["t0"] > S["t0"] else None
            if base is None:
                base = Image.new("RGB", (W, H))
            fr = base
            bersambung(fr, (t - fb["t0"]) / (fb["t1"] - fb["t0"]))
    # scene transition wipe
    for a, b in zip(_EP["scenes"], _EP["scenes"][1:]):
        if a["kind"] == "scene" and b["kind"] == "scene" and abs(t - b["t0"]) < 0.22:
            u = (t - (b["t0"] - 0.22)) / 0.44
            d = ImageDraw.Draw(fr)
            x = -W * 0.3 + u * (W * 1.6)
            d.polygon([(x - 700, 0), (x + 300, 0), (x + 700, H), (x - 300, H)], fill=(255, 214, 70), outline=(20, 16, 18), width=10)
            _outlined_text(d, (x, H / 2), "GANG KENARI", _font(FONT_T, 90), (220, 50, 50), 6)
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
    return np.zeros(10)


def load_music(name):
    p = ASSETS / "music" / f"{name}.mp3"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def build_audio(epc, dest):
    total = epc["total"]
    N = int(total * SR) + SR
    voice = np.zeros(N, np.float32)
    for (t0, t1, cid, env, sm, si, off) in epc["speech"]:
        s0 = int(t0 * SR)
        g = 0.78 if off and cid != "narrator" else 1.0
        voice[s0:s0 + len(sm)] += sm[: N - s0] * g
    fx = np.zeros(N, np.float32)
    cache = {}
    for (t, name) in epc["sfx"]:
        if name not in cache:
            cache[name] = make_sfx(name).astype(np.float32)
        s = cache[name]
        s0 = max(0, int(t * SR))
        fx[s0:s0 + len(s)] += s[: N - s0]
    # music per scene, continuing the same track across consecutive scenes
    music = np.zeros(N, np.float32)
    tracks = {}
    offs = {}
    prev = None
    fade = int(0.5 * SR)
    for S in epc["scenes"]:
        name = S.get("music")
        if not name:
            continue
        if name not in tracks:
            tracks[name] = load_music(name)
            offs[name] = int(2.0 * SR) if name != "busybody" else 0
        m = tracks[name]
        s0, s1 = int(S["t0"] * SR), min(N, int(S["t1"] * SR) + fade)
        n = s1 - s0
        o = offs[name] if name == prev else offs[name]
        seg = np.resize(m[o:], n) if o + n > len(m) else m[o:o + n]
        offs[name] = (o + int((S["t1"] - S["t0"]) * SR)) % max(1, len(m) - SR)
        e = np.ones(n, np.float32)
        if name != prev:
            e[:fade] = np.linspace(0, 1, fade)
        e[-fade:] *= np.linspace(1, 0, fade)
        music[s0:s1] += seg * e
        prev = name
    # duck under voice
    hop = 441
    v_env = np.array([np.sqrt(np.mean(voice[i:i + hop] ** 2)) for i in range(0, N, hop)])
    act = (v_env > 0.02).astype(float)
    k = np.ones(30) / 30
    act = np.clip(np.convolve(act, k, mode="same") * 2, 0, 1)
    duck = np.repeat(1.0 - 0.55 * act, hop)[:N]
    mix = voice * 1.0 + fx * 0.9 + music * 0.20 * duck
    mix = mix / max(1.0, np.max(np.abs(mix)) / 0.95)
    tmp = dest.with_suffix(".raw.wav")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
    _run(["ffmpeg", "-y", "-i", str(tmp), "-af", "loudnorm=I=-15:TP=-1.5:LRA=11", "-ar", str(SR), "-ac", "2", str(dest)])
    tmp.unlink(missing_ok=True)


# ------------------------------------------------------------------ main

def render(epc, out, workers=8, stills=None):
    total = epc["total"]
    nfr = int(total * FPS)
    CACHE.mkdir(exist_ok=True)
    audio = CACHE / "mix.wav"
    log(f"duration {total:.1f}s, {nfr} frames; building audio")
    build_audio(epc, audio)
    vid = CACHE / "video.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                           "-pix_fmt", "yuv420p", str(vid)], stdin=subprocess.PIPE)
    with ProcessPoolExecutor(max_workers=workers, initializer=_worker_init, initargs=(epc,)) as ex:
        for i, buf in enumerate(ex.map(render_frame, range(nfr), chunksize=12)):
            ff.stdin.write(buf)
            if i % 250 == 0:
                log(f"frame {i}/{nfr}")
    ff.stdin.close()
    ff.wait()
    _run(["ffmpeg", "-y", "-i", str(vid), "-i", str(audio), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
          "-shortest", "-movflags", "+faststart", str(out)])
    log("wrote", out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/drama_sample.mp4")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--frames", default="", help="comma list of seconds to dump as PNG instead of rendering")
    ap.add_argument("--frame-dir", default="/workspace")
    args = ap.parse_args()
    import drama_episode1 as EP1
    epc = compile_episode(EP1.EPISODE)
    log(f"compiled: {epc['total']:.1f}s, {len(epc['speech'])} lines")
    for S in epc["scenes"]:
        log(f"  scene {S['idx']} {S['kind']:6s} {S['bg']:11s} {S['t0']:6.1f}-{S['t1']:6.1f}")
        for (t0, t1, cid, text, off) in S["subs"]:
            log(f"      {t0:6.1f} {cid:8s} {text}")
        for f in S["fx"]:
            log(f"      {f['t0']:6.1f} fx {f['kind']}")
    if args.frames:
        _worker_init(epc)
        for s in args.frames.split(","):
            i = int(float(s) * FPS)
            Image.frombytes("RGB", (W, H), render_frame(i)).save(Path(args.frame_dir) / f"dbg_{float(s):06.2f}.png")
        return
    render(epc, Path(args.out), args.workers)


if __name__ == "__main__":
    main()
