"""BT-49: car-cabin scenes (Nicol's white MPV). The plate (drama_sets_places2) draws the static cabin;
this module animates the street through the windows (behind the characters) and draws the fixed
foreground (dashboard / seat backs) in front of the seated characters, so only their upper bodies show."""
from __future__ import annotations

import math
import random

from PIL import ImageDraw

import drama_sets_places2 as P2

INK = (38, 28, 30)
W, H = 1920, 1080


def is_cabin(bg):
    return bg in P2.CABINS


def _w2s(x, y, cam):
    cx, cy, z = cam
    return (x - cx) * z + W / 2, (y - cy) * z + H / 2


def _side_view(d, box, t, night, speed=520.0, seed=0):
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(26, 30, 60) if night else (168, 212, 240))
    hgt = y1 - y0
    # far buildings (slow), near poles/trees (fast) - parallax, scrolling to the left (car drives right)
    for layer, (sp, base, col, lit) in enumerate(((0.35, 0.55, (110, 120, 160), True), (1.0, 0.25, (90, 96, 120), True))):
        rnd = random.Random(seed + layer)
        span = 2600
        off = (t * speed * sp) % span
        x = -off
        while x < span * 2:
            w = rnd.uniform(90, 200)
            h = hgt * rnd.uniform(base, base + 0.4)
            bx = x0 + (x % span) - 200
            if bx < x1 and bx + w > x0:
                c = tuple(int(v * (0.45 if night else 1.0)) for v in col)
                d.rectangle([max(x0, bx), y1 - h, min(x1, bx + w), y1], fill=c)
                if night and lit:
                    for wy in range(int(y1 - h + 10), int(y1 - 10), 26):
                        for wx in range(int(bx + 10), int(bx + w - 14), 28):
                            if x0 < wx < x1 - 12 and (wx + wy) % 3:
                                d.rectangle([wx, wy, wx + 10, wy + 12], fill=(255, 220, 130))
            x += w + rnd.uniform(10, 60)
    # lamp poles whipping by
    pole_gap = 520
    off = (t * speed * 2.2) % pole_gap
    for k in range(-1, int((x1 - x0) / pole_gap) + 2):
        px = x1 - off - k * pole_gap
        if x0 < px < x1:
            d.rectangle([px - 6, y0 + hgt * 0.1, px + 6, y1], fill=(60, 60, 66))
            d.ellipse([px - 16, y0 + hgt * 0.1 - 10, px + 16, y0 + hgt * 0.1 + 10], fill=(255, 236, 160) if night else (210, 210, 200))
    d.rectangle([x0, y1 - 8, x1, y1], fill=(70, 70, 76))


def _ahead_view(d, box, t, night, speed=1.0):
    x0, y0, x1, y1 = box
    hz = y0 + (y1 - y0) * 0.48
    vx = (x0 + x1) / 2
    d.rectangle([x0, y0, x1, hz], fill=(26, 30, 60) if night else (160, 206, 240))
    d.rectangle([x0, hz, x1, y1], fill=(40, 60, 46) if night else (110, 170, 100))
    d.polygon([(vx - 30, hz), (vx + 30, hz), (x1 + 200, y1), (x0 - 200, y1)], fill=(56, 56, 62) if night else (78, 78, 86))
    # lane dashes flowing toward the camera
    for k in range(10):
        q = ((t * 0.9 * speed + k / 10) % 1.0)
        e = q * q
        y = hz + (y1 - hz) * e
        w = 4 + 26 * e
        h = 6 + 50 * e
        d.rectangle([vx - w / 2, y, vx + w / 2, min(y1, y + h)], fill=(250, 230, 140))
    # trees / poles on both sides growing as they pass
    for k in range(6):
        q = ((t * 0.55 * speed + k / 6) % 1.0)
        e = q * q
        for s in (-1, 1):
            x = vx + s * (60 + (x1 - x0) * 0.75 * e)
            y = hz + (y1 - hz) * e
            r = 8 + 110 * e
            if x0 - r < x < x1 + r:
                d.rectangle([x - r * 0.12, y - r * 1.6, x + r * 0.12, y], fill=(110, 80, 56))
                d.ellipse([x - r * 0.7, y - r * 2.3, x + r * 0.7, y - r * 1.2], fill=(40, 70, 50) if night else (70, 140, 80))
    # oncoming headlights at night
    if night:
        q = (t * 0.4) % 1.0
        y = hz + (y1 - hz) * q * q * 0.6
        x = vx - 40 - 300 * q * q
        d.ellipse([x - 8 - 20 * q, y - 4, x + 8 + 20 * q, y + 4 + 6 * q], fill=(255, 250, 220))


def draw_windows(frame, bg, t, cam, night=False):
    cab = P2.CABINS.get(bg)
    if not cab:
        return
    from PIL import Image
    if bg == "mobil_dashboard":
        boxes = [(0, 0, 1920, 545)]
        motion = "ahead"
    else:
        boxes = cab["windows"]
        motion = cab["motion"]
    for i, (a, b, c, e) in enumerate(boxes):
        sa = _w2s(a, b, cam)
        sb = _w2s(c, e, cam)
        bw, bh = max(2, int(sb[0] - sa[0])), max(2, int(sb[1] - sa[1]))
        tile = Image.new("RGB", (bw, bh))
        td = ImageDraw.Draw(tile)
        if motion == "side":
            _side_view(td, (0, 0, bw, bh), t, night, seed=i * 11)
        elif motion in MOTIONS:      # BT-56: vehicle interiors (train 'rail', plane 'cloud')
            MOTIONS[motion](td, (0, 0, bw, bh), t, night, i * 11)
        else:
            _ahead_view(td, (0, 0, bw, bh), t, night)
        frame.paste(tile, (int(sa[0]), int(sa[1])))
        ImageDraw.Draw(frame).rectangle((sa[0], sa[1], sa[0] + bw, sa[1] + bh), outline=(60, 60, 66), width=max(2, int(10 * cam[2])))
    if bg == "mobil_depan":
        P2.draw_mpv_front_seats(frame, cam)
    if cab.get("after_windows"):     # BT-56: seat backs / window bezels drawn over the live windows
        cab["after_windows"](frame, cam)


def draw_fg(frame, bg, t, cam):
    cab = P2.CABINS.get(bg)
    if cab and cab.get("fg_t"):      # BT-56: foreground that animates (steering wheel, straps, ...)
        cab["fg_t"](frame, cam, t)
        return
    if not cab or not cab.get("fg"):
        return
    cab["fg"](frame, cam)
    if bg == "mobil_depan":   # steering wheel spokes turn with the road (driver's hands follow, see drama_acts)
        d = ImageDraw.Draw(frame)
        k = frame.size[0] / 1920.0
        steer = steer_angle(t)
        cx, cy = 620 * k, 830 * k
        for a0 in (90, 210, 330):
            a = math.radians(a0 + steer)
            d.line([(cx, cy), (cx + math.cos(a) * 150 * k, cy - math.sin(a) * 110 * k)], fill=(40, 40, 46), width=int(22 * k))
        d.ellipse([cx - 40 * k, cy - 34 * k, cx + 40 * k, cy + 34 * k], fill=(56, 56, 62), outline=INK, width=int(4 * k))


def _rail_view(d, box, t, night, seed=0):
    """Train window: far skyline, mid trees, near catenary masts flashing by, rails below."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(26, 30, 60) if night else (168, 212, 240))
    hgt = y1 - y0
    rnd = random.Random(seed)
    for layer, (sp, base, col) in enumerate(((120.0, 0.45, (130, 140, 170)), (340.0, 0.2, (96, 150, 96)))):
        span = 2400
        off = (t * sp * 3) % span
        x = -off
        while x < span * 2:
            w = rnd.uniform(80, 200)
            h = hgt * rnd.uniform(base, base + 0.3)
            bx = x0 + (x % span) - 200
            if bx < x1 and bx + w > x0:
                c = tuple(int(v * (0.45 if night else 1.0)) for v in col)
                if layer:
                    d.ellipse([max(x0, bx), y1 - h - 30, min(x1, bx + w), y1 - 40], fill=c)
                else:
                    d.rectangle([max(x0, bx), y1 - h, min(x1, bx + w), y1], fill=c)
            x += w + rnd.uniform(10, 60)
    gap = 700
    off = (t * 2400) % gap
    for k in range(-1, int((x1 - x0) / gap) + 2):
        px = x1 - off - k * gap
        if x0 < px < x1:
            d.rectangle([px - 8, y0, px + 8, y1], fill=(70, 72, 80))
    d.rectangle([x0, y1 - 30, x1, y1], fill=(110, 100, 90))
    for k in range(-1, 12):
        px = x0 + ((k * 90 - t * 3000) % ((x1 - x0) + 90))
        d.rectangle([px, y1 - 22, px + 40, y1 - 14], fill=(70, 50, 40))


def _cloud_view(d, box, t, night, seed=0):
    """Plane window: sky gradient + clouds drifting past (wing tip hint)."""
    x0, y0, x1, y1 = box
    hgt = y1 - y0
    for yy in range(int(y0), int(y1), 4):
        u = (yy - y0) / max(1, hgt)
        c = (int(30 + 20 * u), int(40 + 30 * u), int(90 + 40 * u)) if night else (int(96 + 70 * u), int(160 + 50 * u), int(236 + 14 * u))
        d.rectangle([x0, yy, x1, yy + 4], fill=c)
    rnd = random.Random(seed + 3)
    span = x1 - x0 + 600
    for k in range(7):
        sp = rnd.uniform(120, 360)
        cx = x0 + ((rnd.uniform(0, span) - t * sp) % span) - 200
        cy = y0 + hgt * rnd.uniform(0.15, 0.85)
        w = rnd.uniform(90, 220)
        col = (230, 234, 246) if not night else (80, 86, 120)
        for dx, dy, r in ((0, 0, 0.5), (0.35, -0.12, 0.38), (-0.35, 0.05, 0.34), (0.1, 0.12, 0.4)):
            d.ellipse([cx + dx * w - w * r, cy + dy * w - w * r * 0.6, cx + dx * w + w * r, cy + dy * w + w * r * 0.6], fill=col)
    wy = y1 - hgt * 0.22      # wing tip
    d.polygon([(x0, y1), (x0, wy), (x0 + (x1 - x0) * 0.8, y1 - hgt * 0.05), (x0 + (x1 - x0) * 0.85, y1)], fill=(214, 218, 226) if not night else (90, 94, 110))


MOTIONS = {"rail": _rail_view, "cloud": _cloud_view}


def steer_angle(t):
    return 10.0 * math.sin(2 * math.pi * t / 3.1) + 4.0 * math.sin(2 * math.pi * t / 1.3)


def bump(t):
    """Small road bump for everybody in the cabin (units, + = down)."""
    return 0.45 * abs(math.sin(2 * math.pi * 1.6 * t)) + 0.2 * math.sin(2 * math.pi * 3.7 * t)
