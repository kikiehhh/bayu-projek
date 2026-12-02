"""Komplek Gang Kenari — a fixed film-set neighborhood for Pararel Story (BT-40).

One connected block. Every shooting spot has a stable id and a consistent look so
episodes pick locations from the map. Day/night is `p.night` (plate(..., night=True)).

Ids
---
  jalan_angkot, gang, warung (existing, linked), pos_ronda (existing),
  wc_umum, tangga,
  rumah_bayu, rumah_udin, rumah_suzuki, rumah_darmi, rumah_pak_rt, rumah_bu_yati
"""
from __future__ import annotations

import math
import random

from drama_sets import INK, SETS, FONT_SIGN, FONT_BOLD, shade, P
from drama_sets_extra import set_pos_ronda, set_gang_kos  # reused looks, registered below too
from drama_sets import set_warung

REGGAE = ((226, 44, 44), (250, 206, 40), (40, 160, 70))

# treads for the komplek stairs (world x range + foot y). Going UP = x increases, y decreases.
# Characters plant on a tread; they never slide along a slope.
STAIRS = {
    "tangga": [
        dict(x0=80,  x1=420, y=1000),
        dict(x0=260, x1=600, y=958),
        dict(x0=440, x1=780, y=916),
        dict(x0=620, x1=960, y=874),
        dict(x0=800, x1=1140, y=832),
        dict(x0=980, x1=1320, y=790),
        dict(x0=1160, x1=1500, y=748),
        dict(x0=1340, x1=1720, y=706),
        dict(x0=1520, x1=1900, y=664),
    ]
}


def foot_y(bg, x, y0, walking=False, phase=0.0):
    """Foot world-y on a staircase. Y is discrete per tread, with a brief hop when stepping."""
    steps = STAIRS.get(bg)
    if not steps:
        return y0
    # which tread is this x on? use the tread whose x-range contains x, preferring the higher
    # one once the character has crossed its front edge (no slope interpolation).
    hits = [s for s in steps if s["x0"] <= x <= s["x1"]]
    if not hits:
        # off the stairs: nearest tread, or the default floor
        near = min(steps, key=lambda s: min(abs(x - s["x0"]), abs(x - s["x1"])))
        if x < steps[0]["x0"] or x > steps[-1]["x1"]:
            return y0
        return near["y"]
    # if two treads overlap (they do, like real stairs in perspective), pick by a threshold:
    # once x is past the mid-overlap, step onto the upper (later) tread.
    hits.sort(key=lambda s: -s["y"])  # lower (bigger y) first
    cur = hits[0]
    if len(hits) > 1:
        nxt = hits[-1]  # higher
        mid = (max(cur["x0"], nxt["x0"]) + min(cur["x1"], nxt["x1"])) / 2
        if x >= mid:
            # hop during the crossing
            if walking:
                span = max(20, (min(cur["x1"], nxt["x1"]) - mid))
                u = min(1.0, max(0.0, (x - mid) / span))
                hop = 16 * math.sin(math.pi * min(1.0, u * 1.4))
                return nxt["y"] - hop
            return nxt["y"]
        if walking:
            span = max(20, mid - max(cur["x0"], nxt["x0"]))
            u = min(1.0, max(0.0, (mid - x) / span)) if False else 0
        return cur["y"]
    return cur["y"]


def _night(p):
    return bool(getattr(p, "night", False))


def _sky(p, y1=620):
    if _night(p):
        p.vgrad(0, y1, (16, 22, 48), (40, 48, 80))
        rnd = random.Random(9)
        for _ in range(40):
            x, y = rnd.uniform(20, 1900), rnd.uniform(10, y1 * 0.55)
            p.ell(x, y, rnd.uniform(1.2, 2.2), rnd.uniform(1.2, 2.2), (255, 250, 220), None)
        # moon
        p.ell(1680, 90, 36, 36, (250, 246, 220), None)
        p.ell(1694, 84, 28, 28, (16, 22, 48), None)
    else:
        p.vgrad(0, y1, (130, 196, 236), (214, 236, 250))
        for cx, cy, s in ((240, 90, 1.0), (900, 70, 0.8), (1500, 110, 1.1)):
            for dx, dy, r in ((-60, 10, 44), (0, -14, 58), (60, 10, 46), (0, 18, 48)):
                p.ell(cx + dx * s, cy + dy * s, r * s, r * 0.8 * s, (255, 255, 255), None)


def _wires(p):
    p.rect(80, 40, 100, 860, (140, 140, 146), INK, 3)
    p.rect(50, 90, 130, 102, (140, 140, 146), INK, 3)
    for y0 in (95, 130):
        p.line([(0, y0 + 20), (90, y0), (900, y0 + 50), (1920, y0 + 8)], (40, 40, 44), 3)


def _pavement(p, y=860, c1=(168, 158, 148), c2=(148, 138, 128)):
    p.rect(0, y, 1920, 1080, c1, None)
    p.line([(0, y), (1920, y)], INK, 4)
    for x in range(-400, 2400, 280):
        p.line([(960 + (x - 960) * 0.25, y), (x, 1080)], c2, 3)
    p.line([(0, y + 90), (1920, y + 90)], c2, 3)


def _tree(p, x, y, s=1.0, seed=0):
    p.rect(x - 16 * s, y - 80 * s, x + 16 * s, y, (120, 86, 60), INK, 3)
    rnd = random.Random(seed or int(x))
    for i, (dx, dy, r) in enumerate(((-70, -40, 70), (60, -50, 76), (10, -110, 80), (90, 10, 60), (-80, 20, 58))):
        col = (70, 140, 80) if i % 2 == 0 else (56, 124, 72)
        p.ell(x + dx * s, y - 100 * s + dy * s, r * s, r * 0.85 * s, col, INK, 3)


def _fence(p, x0, x1, y=860, h=90, c=(196, 160, 110)):
    p.rect(x0, y - h, x1, y, c, INK, 3)
    for x in range(int(x0) + 10, int(x1) - 8, 50):
        p.rect(x, y - h + 8, x + 28, y - 6, shade(c, 0.88), INK, 2)


def _lamp(p, x, y, night=False):
    p.rect(x - 6, y - 220, x + 6, y, (90, 90, 96), INK, 3)
    p.rect(x - 28, y - 236, x + 28, y - 210, (70, 70, 76), INK, 3)
    glow = (255, 230, 150) if night else (240, 236, 200)
    p.ell(x, y - 200, 16, 14, glow, INK, 2)
    if night:
        p.ell(x, y - 120, 80, 90, (255, 220, 140), None)  # washed later; soft hint


def _nameplate(p, cx, cy, text, w=280, fill=(250, 246, 230), ink=(60, 40, 30)):
    p.rect(cx - w / 2, cy - 22, cx + w / 2, cy + 22, fill, INK, 4, 8)
    p.text(cx, cy, text, 26 if len(text) < 16 else 22, ink, font=FONT_BOLD)


def _house(p, x, y, w, h, wall, roof, door, label, night=False, roof_h=90, extras=""):
    """A one-storey house facade sitting on the pavement at y. Door at the center."""
    # roof
    p.poly([(x - 24, y - h), (x + w / 2, y - h - roof_h), (x + w + 24, y - h)], roof, INK, 5)
    p.rect(x, y - h, x + w, y, wall, INK, 5)
    # trim
    p.rect(x, y - 16, x + w, y, shade(wall, 0.86), INK, 3)
    # door
    dx = x + w / 2 - 46
    p.rect(dx, y - 210, dx + 92, y, door, INK, 4, 8)
    p.ell(dx + 74, y - 100, 6, 6, (240, 210, 80), INK, 2)
    # windows
    for wx in (x + 40, x + w - 150):
        p.rect(wx, y - h + 50, wx + 110, y - h + 160, (40, 50, 60) if night else (170, 210, 230), INK, 4)
        p.line([(wx + 55, y - h + 50), (wx + 55, y - h + 160)], INK, 3)
        p.line([(wx, y - h + 105), (wx + 110, y - h + 105)], INK, 3)
        if night:
            p.rect(wx + 4, y - h + 54, wx + 106, y - h + 156, (255, 214, 140), None)
    _nameplate(p, x + w / 2, y - h - 18, label, w=min(w - 20, 320))
    if extras == "ring":  # Bayu: ring light in the left window
        p.ell(x + 95, y - h + 105, 28, 28, None, (250, 246, 230), 6)
        p.ell(x + 95, y - h + 105, 8, 8, (40, 40, 44), INK, 2)
    if extras == "eslilin":
        p.rect(x + w - 150, y - 70, x + w - 20, y, (70, 90, 160), INK, 3, 6)
        p.rect(x + w - 140, y - 78, x + w - 30, y - 62, (230, 60, 70), INK, 2)
    if extras == "reggae":
        for i, c in enumerate(REGGAE):
            p.rect(x + 8, y - h + 8 + i * 10, x + w - 8, y - h + 18 + i * 10, c, None)
    if extras == "kos":
        p.rect(x + w - 130, y - h + 8, x + w - 10, y - h + 70, (40, 90, 160), INK, 3)
        p.text(x + w - 70, y - h + 40, "ADA\nKAMAR", 18, (255, 236, 120), font=FONT_BOLD)
    if extras == "rt":
        p.rect(x + 16, y - 120, x + 90, y - 16, (40, 90, 50), INK, 3)
        p.rect(x + 16, y - 120, x + 90, y - 90, (200, 40, 40), INK, 3)
    if extras == "cat":
        p.ell(x + 30, y - 20, 22, 14, (40, 40, 42), INK, 2)
        p.ell(x + 18, y - 28, 8, 8, (40, 40, 42), INK, 2)


def _angkot_parked(p, x, y, s=1.0):
    """Side-view LAMBORGINI angkot, parked (or waiting at the stop). y = wheel contact."""
    # body in world units, roughly 520x200 at s=1
    x0, y0 = x, y
    bw, bh = 520 * s, 165 * s
    p.rect(x0, y0 - bh, x0 + bw, y0 - 40 * s, (30, 30, 34), INK, 4, 18)
    for i, c in enumerate(REGGAE):
        p.rect(x0 + 8 * s, y0 - bh + 30 * s + i * 28 * s, x0 + bw - 8 * s, y0 - bh + 58 * s + i * 28 * s, c, None)
    p.text(x0 + bw * 0.48, y0 - bh + 78 * s, "LAMBORGINI", 36 * s, (255, 255, 255), stroke=3)
    p.text(x0 + bw * 0.48, y0 - bh + 108 * s, "ANGKOT GOYANG", 16 * s, (250, 206, 40), font=FONT_BOLD, stroke=2)
    # windows
    for wx in (x0 + 30 * s, x0 + 130 * s, x0 + 230 * s, x0 + 330 * s):
        p.rect(wx, y0 - bh + 8 * s, wx + 80 * s, y0 - bh + 55 * s, (160, 210, 240), INK, 3, 6)
    # roof speakers
    for sx in (x0 + 40 * s, x0 + 320 * s):
        p.rect(sx, y0 - bh - 70 * s, sx + 140 * s, y0 - bh + 4 * s, (40, 36, 40), INK, 3, 8)
        p.ell(sx + 70 * s, y0 - bh - 30 * s, 36 * s, 36 * s, (80, 76, 84), INK, 3)
    # wheels
    for cx in (x0 + 90 * s, x0 + 410 * s):
        p.ell(cx, y0 - 40 * s, 38 * s, 38 * s, (26, 24, 26), INK, 3)
        p.ell(cx, y0 - 40 * s, 14 * s, 14 * s, (170, 170, 176), INK, 2)


# ------------------------------------------------------------------ locations

def set_jalan_angkot(p):
    """The komplek's main road: gapura, warung corner, a stop, the LAMBORGINI angkot parked."""
    _sky(p, 560)
    _wires(p)
    # far houses
    for i, x in enumerate(range(-40, 2000, 260)):
        h = 280 + (i * 47 % 70)
        wall = (226, 214, 196) if i % 2 else (210, 200, 186)
        p.rect(x, 560 - h, x + 250, 560, wall, INK, 3)
        p.poly([(x - 16, 560 - h), (x + 125, 560 - h - 70), (x + 266, 560 - h)],
               (196, 96, 70) if i % 2 else (176, 84, 62), INK, 3)
    # gapura
    p.rect(620, 180, 700, 560, (180, 70, 60), INK, 5)
    p.rect(1220, 180, 1300, 560, (180, 70, 60), INK, 5)
    p.rect(600, 150, 1320, 230, (180, 70, 60), INK, 5, 8)
    p.rect(700, 166, 1220, 214, (250, 206, 40), INK, 3)
    p.text(960, 190, "GANG KENARI", 44, INK)
    # sidewalk + road
    p.rect(0, 560, 1920, 700, (170, 162, 152), None)
    p.line([(0, 560), (1920, 560)], INK, 4)
    p.rect(0, 700, 1920, 1080, (70, 70, 76), None)
    p.line([(0, 700), (1920, 700)], (230, 230, 220), 8)
    p.line([(0, 1060), (1920, 1060)], (230, 230, 220), 8)
    for x in range(-80, 2000, 160):
        p.rect(x, 870, x + 80, 890, (250, 230, 140), None)
    _lamp(p, 200, 700, _night(p))
    _lamp(p, 1720, 700, _night(p))
    # bus stop
    p.rect(80, 430, 360, 700, None, INK, 0)
    p.rect(90, 440, 110, 700, (80, 80, 86), INK, 3)
    p.rect(80, 430, 360, 470, (40, 90, 160), INK, 3, 6)
    p.text(220, 450, "HALTE", 22, (255, 255, 255), font=FONT_BOLD)
    p.rect(110, 520, 350, 700, (200, 210, 220), INK, 3, 8)
    # parked LAMBORGINI
    _angkot_parked(p, 1080, 1040, 1.05)
    # corner warung peek
    p.rect(0, 400, 200, 700, (246, 236, 206), INK, 4)
    p.rect(0, 400, 200, 430, (40, 120, 170), INK, 3)
    p.text(100, 416, "WARUNG", 18, (255, 236, 120), font=FONT_BOLD)


def set_gang(p):
    """The komplek's inner alley, looking down Gang Kenari toward the stairs."""
    _sky(p, 520)
    _wires(p)
    # house facades left and right receding
    for i, (x, w, wall, roof, name) in enumerate((
        (0, 420, (250, 230, 140), (200, 80, 60), "BAYU"),
        (1500, 420, (210, 150, 90), (80, 140, 70), "UDIN"),
    )):
        p.rect(x, 300, x + w, 860, wall, INK, 5)
        p.poly([(x - 10, 300), (x + w / 2, 200), (x + w + 10, 300)], roof, INK, 4)
        _nameplate(p, x + w / 2, 280, "RUMAH " + name, w=260)
        for wy in (360, 520):
            p.rect(x + 40, wy, x + 160, wy + 110, (170, 210, 230) if not _night(p) else (255, 214, 140), INK, 3)
    # mid: stairs rising in the distance
    p.rect(700, 520, 1220, 860, (150, 142, 136), INK, 3)
    for i in range(7):
        yy = 820 - i * 36
        p.rect(740 + i * 12, yy, 1180 - i * 12, yy + 28, (168, 160, 150), INK, 3)
    p.text(960, 500, "TANGGA", 20, (80, 70, 60), font=FONT_BOLD)
    # alley pavement
    _pavement(p, 860)
    # motor, cat, pot
    p.ell(620, 900, 40, 40, (26, 24, 26), INK, 3)
    p.ell(760, 900, 40, 40, (26, 24, 26), INK, 3)
    p.rect(650, 820, 740, 880, (200, 40, 40), INK, 3)
    p.ell(300, 930, 22, 14, (40, 40, 42), INK, 2)
    _lamp(p, 960, 860, _night(p))
    p.rect(860, 40, 1060, 80, (250, 206, 40), INK, 3, 8)
    p.text(960, 60, "GANG KENARI", 24, INK, font=FONT_BOLD)


def set_wc_umum(p):
    """Public toilet at the edge of the komplek: a small tiled cubicle, a queue, a bak mandi."""
    _sky(p, 640)
    _wires(p)
    _tree(p, 240, 860, 1.1, 4)
    _tree(p, 1740, 860, 1.0, 7)
    _fence(p, 0, 1920, 860, 80)
    # building
    p.rect(520, 280, 1400, 860, (210, 214, 206), INK, 6)
    p.rect(520, 280, 1400, 340, (40, 120, 100), INK, 5)
    p.rect(700, 200, 1220, 300, (40, 90, 80), INK, 5, 10)
    p.text(960, 250, "WC UMUM", 56, (255, 236, 120))
    p.text(960, 320, "KUNCI DI POS RONDA", 20, (255, 255, 255), font=FONT_BOLD)
    # two stall doors
    for i, x in enumerate((620, 1020)):
        p.rect(x, 400, x + 280, 860, (200, 196, 186), INK, 5)
        p.rect(x + 20, 430, x + 260, 840, (160, 150, 130) if i == 0 else (120, 160, 120), INK, 4, 8)
        p.ell(x + 230, 640, 8, 8, (240, 210, 80), INK, 2)
        p.rect(x + 40, 450, x + 240, 500, (250, 246, 230), INK, 3)
        p.text(x + 140, 476, "PUTRA" if i == 0 else "PUTRI", 24, INK, font=FONT_BOLD)
    # bak / ember, puddle, queue line
    p.ell(1500, 840, 54, 22, (70, 120, 180), INK, 3)
    p.rect(1478, 780, 1522, 840, (200, 200, 206), INK, 3)
    p.ell(860, 900, 80, 16, (130, 150, 160), None)
    for i, x in enumerate((400, 340, 280)):
        p.line([(x, 900), (x, 860)], (200, 200, 80), 3)  # queue marks
    _pavement(p, 860)
    _lamp(p, 480, 860, _night(p))


def set_tangga(p):
    """The komplek stairs connecting the gang (bottom left) to the upper terrace of houses."""
    _sky(p, 400)
    # upper terrace + house tops
    p.rect(1200, 200, 1920, 520, (176, 168, 158), None)
    p.line([(1200, 200), (1920, 200)], INK, 4)
    for i, (x, wall, roof, lab) in enumerate((
        (1240, (250, 230, 140), (200, 80, 60), "BAYU"),
        (1560, (210, 150, 90), (80, 140, 70), "UDIN"),
    )):
        p.rect(x, 260, x + 280, 500, wall, INK, 4)
        p.poly([(x - 10, 260), (x + 140, 190), (x + 290, 260)], roof, INK, 3)
        _nameplate(p, x + 140, 246, lab, w=180)
    # left: lower gang wall
    p.rect(0, 620, 360, 1000, (200, 196, 188), INK, 4)
    p.rect(40, 680, 160, 800, (170, 210, 230), INK, 3)
    _nameplate(p, 180, 650, "GANG", w=160)
    # the stairs themselves
    steps = STAIRS["tangga"]
    # side wall / stringer
    p.poly([(80, 1080), (80, 1000), (1520, 664), (1900, 664), (1900, 1080)], (150, 142, 136), INK, 4)
    for s in steps:
        # tread (top) + riser
        p.rect(s["x0"], s["y"] - 36, s["x1"], s["y"], (186, 178, 168), INK, 3)
        p.rect(s["x0"], s["y"], s["x1"] - 20, s["y"] + 18, (150, 142, 136), INK, 3)
    # handrail
    p.line([(200, 960), (1700, 630)], (80, 80, 86), 8)
    for x, y in ((280, 970), (560, 910), (860, 850), (1160, 790), (1460, 730), (1680, 680)):
        p.rect(x - 5, y - 70, x + 5, y + 10, (80, 80, 86), INK, 2)
    # pot + cat on a landing
    p.rect(1680, 640, 1740, 680, (180, 70, 60), INK, 3)
    p.ell(1710, 630, 30, 22, (70, 140, 80), INK, 3)
    p.ell(400, 990, 20, 12, (40, 40, 42), INK, 2)
    _pavement(p, 1000)
    p.rect(700, 40, 1220, 100, (250, 206, 40), INK, 4, 10)
    p.text(960, 70, "TANGGA KOMPLEK", 36, INK)


def set_rumah_bayu(p):
    _sky(p, 620); _wires(p); _tree(p, 80, 860, 0.9, 1)
    _house(p, 420, 860, 1100, 460, (250, 230, 140), (210, 80, 55), (40, 70, 140),
           "RUMAH BAYU", _night(p), extras="ring")
    # scooter, ring-light sticker, camera bag
    p.ell(360, 900, 36, 36, (26, 24, 26), INK, 3)
    p.ell(500, 900, 36, 36, (26, 24, 26), INK, 3)
    p.rect(400, 820, 470, 880, (250, 206, 40), INK, 3)
    _pavement(p); _lamp(p, 1700, 860, _night(p))
    p.rect(1580, 780, 1860, 860, (40, 40, 44), INK, 3, 8)
    p.text(1720, 820, "LIVE 24 JAM", 20, (255, 80, 80), font=FONT_BOLD)


def set_rumah_udin(p):
    _sky(p, 620); _wires(p); _tree(p, 1800, 860, 1.0, 2)
    _house(p, 400, 860, 1120, 460, (226, 150, 70), (120, 70, 40), (80, 50, 30),
           "RUMAH UDIN", _night(p), extras="eslilin")
    # es lilin cooler already; a hanging hamper, sleepy pillow on the stoop
    p.rect(300, 780, 400, 860, (230, 80, 80), INK, 3, 8)
    p.ell(320, 900, 50, 16, (250, 246, 230), INK, 3)
    _pavement(p); _lamp(p, 160, 860, _night(p))


def set_rumah_suzuki(p):
    _sky(p, 620); _wires(p)
    _house(p, 200, 700, 900, 400, (40, 130, 80), (30, 80, 50), (20, 20, 24),
           "RUMAH MAS SUZUKI", _night(p), extras="reggae")
    # his LAMBORGINI parked in front
    _angkot_parked(p, 1080, 1040, 1.0)
    _pavement(p, 700)
    p.rect(0, 700, 1920, 1080, (70, 70, 76), None)  # driveway / road in front
    p.line([(0, 700), (1920, 700)], (230, 230, 220), 8)
    _angkot_parked(p, 1080, 1040, 1.0)
    _lamp(p, 140, 700, _night(p))


def set_rumah_darmi(p):
    _sky(p, 620); _wires(p); _tree(p, 1700, 860, 1.15, 5)
    _house(p, 360, 860, 1200, 500, (236, 200, 170), (180, 80, 70), (140, 60, 50),
           "KOS DARMI", _night(p), extras="kos")
    # meter, bench, more doors hint
    p.rect(200, 700, 340, 860, (80, 80, 86), INK, 3)
    p.rect(220, 720, 320, 780, (40, 40, 44), INK, 2)
    p.text(270, 750, "TOKEN", 16, (255, 214, 70), font=FONT_BOLD)
    p.rect(400, 800, 700, 860, (160, 110, 70), INK, 3)
    _pavement(p); _lamp(p, 200, 860, _night(p))


def set_rumah_pak_rt(p):
    _sky(p, 620); _wires(p)
    _house(p, 400, 860, 1100, 460, (70, 130, 140), (40, 80, 90), (40, 50, 60),
           "RUMAH PAK RT", _night(p), extras="rt")
    # announcement board
    p.rect(200, 560, 380, 860, (160, 120, 70), INK, 4)
    p.rect(214, 580, 366, 760, (250, 246, 230), INK, 3)
    p.text(290, 620, "PENGUMUMAN", 16, INK, font=FONT_BOLD)
    p.text(290, 680, "RT 05 / RW 03", 14, (60, 50, 40), font=FONT_BOLD)
    _pavement(p); _lamp(p, 1700, 860, _night(p))


def set_rumah_bu_yati(p):
    _sky(p, 620); _wires(p); _tree(p, 160, 860, 1.0, 8)
    _house(p, 420, 860, 1100, 460, (236, 170, 190), (180, 70, 100), (140, 50, 80),
           "RUMAH BU YATI", _night(p), extras="cat")
    # birdcage, more cats
    p.rect(200, 680, 300, 820, (80, 80, 70), INK, 3)
    p.ell(250, 700, 40, 50, None, INK, 3)
    p.ell(1600, 910, 20, 12, (220, 200, 180), INK, 2)
    _pavement(p); _lamp(p, 1700, 860, _night(p))


def set_komplek_map(p):
    """Illustrated plan of Komplek Gang Kenari. Every house is labeled by owner; every spot is named."""
    p.rect(0, 0, 1920, 1080, (232, 222, 200), None)
    # title bar
    p.rect(0, 0, 1920, 110, (180, 70, 60), INK, 0)
    p.text(960, 44, "KOMPLEK GANG KENARI", 52, (255, 236, 120))
    p.text(960, 88, "Peta shooting spot Pararel Story  •  setiap rumah berlabel pemilik", 20, (255, 255, 255), font=FONT_BOLD)
    # main road (top)
    p.rect(40, 140, 1880, 300, (70, 70, 76), INK, 4, 8)
    for x in range(80, 1800, 140):
        p.rect(x, 210, x + 60, 228, (250, 230, 140), None)
    p.text(960, 160, "JALAN ANGKOT   →   rute Angkot LAMBORGINI", 24, (255, 255, 255), font=FONT_BOLD)
    # spots along the road
    def spot(x, y, w, h, fill, title, sub=""):
        p.rect(x, y, x + w, y + h, fill, INK, 4, 12)
        p.text(x + w / 2, y + h / 2 - (10 if sub else 0), title, 20 if len(title) < 18 else 16, (30, 24, 22), font=FONT_BOLD)
        if sub:
            p.text(x + w / 2, y + h / 2 + 16, sub, 13, (60, 50, 40), font=FONT_BOLD)

    spot(70, 170, 280, 110, (246, 236, 206), "WARUNG", "Bu Ningsih")
    spot(820, 170, 280, 110, (196, 160, 110), "POS RONDA", "RT 05")
    spot(1560, 170, 280, 110, (210, 214, 206), "WC UMUM", "kunci di pos")
    # little LAMBORGINI on the road
    p.rect(1180, 240, 1480, 290, (30, 30, 34), INK, 3, 8)
    p.text(1330, 265, "LAMBORGINI", 16, (255, 255, 255), font=FONT_BOLD)

    # gang going south
    p.rect(820, 300, 1100, 560, (168, 158, 148), INK, 4)
    p.text(960, 430, "GANG", 22, INK, font=FONT_BOLD)
    p.text(960, 458, "KENARI", 18, INK, font=FONT_BOLD)
    # stairs
    spot(820, 560, 280, 90, (186, 178, 168), "TANGGA", "naik ke rumah")
    for i in range(4):
        p.rect(860, 630 - i * 14, 1060, 640 - i * 14, (150, 142, 136), INK, 2)

    # houses row (upper terrace)
    houses = [
        (40, 680, (250, 230, 140), "RUMAH BAYU", "Bayu  •  vlogger"),
        (360, 680, (226, 150, 70), "RUMAH UDIN", "Udin  •  anak kos"),
        (680, 680, (40, 130, 80), "RUMAH MAS SUZUKI", "sopir Angkot Goyang"),
        (1000, 680, (236, 200, 170), "KOS DARMI", "Bu Darmi  •  ibu kos"),
        (1320, 680, (70, 130, 140), "RUMAH PAK RT", "tetangga  •  RT 05"),
        (1640, 680, (236, 170, 190), "RUMAH BU YATI", "tetangga  •  masa depan"),
    ]
    for x, y, c, title, sub in houses:
        spot(x, y, 240, 160, c, title, sub)
        # little door
        p.rect(x + 100, y + 120, x + 140, y + 160, shade(c, 0.7), INK, 2)

    # connections
    p.line([(960, 300), (960, 560)], (120, 80, 60), 6)
    p.line([(160, 300), (160, 680)], (120, 80, 60), 3)  # warung side path
    # legend
    p.rect(40, 860, 1880, 1050, (250, 246, 230), INK, 4, 12)
    p.text(960, 890, "Cara pakai   •   tiap lokasi punya id tetap, dipilih sebagai shooting spot", 20, INK, font=FONT_BOLD)
    legend = "jalan_angkot   gang   warung   pos_ronda   wc_umum   tangga   rumah_bayu   rumah_udin   rumah_suzuki   rumah_darmi   rumah_pak_rt   rumah_bu_yati"
    p.text(960, 940, legend, 16, (60, 50, 40), font=FONT_BOLD)
    p.text(960, 990, "Siapa tinggal di mana dicatat di world bible  •  tangga: karakter benar-benar naik/turun anak tangga (bukan geser)", 16, (80, 70, 60), font=FONT_BOLD)
    p.text(1840, 80, "UTARA ↑", 16, (255, 255, 255), font=FONT_BOLD)


KOMPLEK = {
    "jalan_angkot": set_jalan_angkot,
    "gang": set_gang,
    "wc_umum": set_wc_umum,
    "tangga": set_tangga,
    "rumah_bayu": set_rumah_bayu,
    "rumah_udin": set_rumah_udin,
    "rumah_suzuki": set_rumah_suzuki,
    "rumah_darmi": set_rumah_darmi,
    "rumah_pak_rt": set_rumah_pak_rt,
    "rumah_bu_yati": set_rumah_bu_yati,
    "komplek_map": set_komplek_map,
}
SETS.update(KOMPLEK)

ROOMS = {k: "outdoor" for k in KOMPLEK}
ROOMS["wc_umum"] = "outdoor"
LAMPS = {k: (960, 200) for k in KOMPLEK}

# Who lives / hangs out where (also mirrored in the world bible)
RESIDENTS = {
    "rumah_bayu": "bayu",
    "rumah_udin": "udin",
    "rumah_suzuki": "suzuki",
    "rumah_darmi": "darmi",   # kos; Bayu & Udin also sleep here in the story
    "rumah_pak_rt": None,     # reserved for a future neighbour
    "rumah_bu_yati": None,
}
HANGOUTS = {
    "warung": ["ningsih", "bayu", "udin", "darmi"],
    "pos_ronda": ["pak_rt", "suzuki", "karto"],
    "wc_umum": ["bayu", "udin"],
    "gang": ["bayu", "udin", "darmi"],
    "jalan_angkot": ["suzuki", "bayu", "udin"],
    "tangga": ["bayu", "udin", "darmi"],
    "rumah_bayu": ["bayu"],
    "rumah_udin": ["udin"],
    "rumah_suzuki": ["suzuki"],
    "rumah_darmi": ["darmi", "bayu", "udin"],
}
