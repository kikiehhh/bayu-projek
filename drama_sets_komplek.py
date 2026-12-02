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

# ------------------------------------------------------------------ stairs model (treads, never slope-sliding)
def _mk_stairs(x0, w, n, rise, y0, ramp=34):
    """Floor y0 for x < x0, then n treads of width w, each `rise` higher; the top tread continues to +inf.
    Returns dict(floors=[(x_start, y)], bounds=[(x_edge, y_low, y_high)], ramp)."""
    levels = [(-1e9, float(y0))] + [(x0 + i * w, y0 - rise * (i + 1)) for i in range(n)]
    return dict(levels=levels, ramp=ramp, x0=x0, w=w, n=n, rise=rise, y0=y0, top=y0 - rise * n)


STAIRS = {
    "tangga": _mk_stairs(360, 128, 8, 42, 1000, ramp=40),         # gang -> teras rumah (characters at scale 1.0)
    "gedung_tangga": _mk_stairs(500, 80, 10, 44, 1000, ramp=30),  # lantai 1 -> lantai 2 (characters at scale 0.62)
}
SCALED_SETS = {"gedung_tangga": 0.62}


def foot_y(bg, x, y0, walking=False, phase=0.0):
    """Foot world-y on a staircase. Standing: snapped to a tread. Walking: the foot lifts onto the next tread
    over the `ramp` px before each tread edge (smoothstep), so each stride lands on one tread."""
    st = STAIRS.get(bg)
    if not st:
        return y0
    lv = st["levels"]
    ramp = st["ramp"]
    # find the tread whose start is the last <= x
    i = 0
    for k, (xs, _y) in enumerate(lv):
        if xs <= x:
            i = k
    cur = lv[i][1]
    if i + 1 < len(lv):
        nx, ny = lv[i + 1]
        if x > nx - ramp:     # inside the ramp before the next edge
            u = (x - (nx - ramp)) / ramp
            if walking:
                u = u * u * (3 - 2 * u)
                return cur + (ny - cur) * u
            return ny if u > 0.5 else cur
    return cur


def _night(p):
    return bool(getattr(p, "night", False))


def _sky(p, y1=620):
    if _night(p):
        p.rect(0, 0, 1920, 1080, (40, 48, 80), None)
        p.vgrad(0, y1, (16, 22, 48), (40, 48, 80))
        rnd = random.Random(9)
        for _ in range(40):
            x, y = rnd.uniform(20, 1900), rnd.uniform(10, y1 * 0.55)
            p.ell(x, y, rnd.uniform(1.2, 2.2), rnd.uniform(1.2, 2.2), (255, 250, 220), None)
        # moon
        p.ell(1680, 90, 36, 36, (250, 246, 220), None)
        p.ell(1694, 84, 28, 28, (16, 22, 48), None)
    else:
        p.rect(0, 0, 1920, 1080, (214, 236, 250), None)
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
    """The real LAMBORGINI angkot sprite (same art as the exterior shots), parked. x = left edge, y = road contact."""
    import drama_angkot_art as AA
    sc = 1.45 * s * p.k      # t758u: door/window height > a character (515px) so riding inside makes sense
    spr = AA.angkot_sprite(sc, 0.0, lights=True, driver=False)
    px, py = int(x * p.k - 14 * sc), int(y * p.k - spr.height)
    p.im.paste(spr, (px, py), spr)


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
    _angkot_parked(p, 470, 1030, 1.0)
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


def _draw_stairs(p, name, c_top=(190, 182, 172), c_riser=(150, 142, 136), c_body=(170, 164, 156), solid=True):
    st = STAIRS[name]
    lv = st["levels"]
    y0 = st["y0"]
    if not solid:   # open stair: concrete stringer + individual treads, empty (dark) space underneath
        xa, xb = st["x0"], st["x0"] + st["w"] * st["n"]
        top = st["top"]
        p.poly([(xa, y0), (xb, top), (xb, top + 54), (xa + 70, y0)], (126, 120, 114), INK, 4)
        for i in range(1, len(lv) - 1):
            xs, y = lv[i]
            xe = lv[i + 1][0]
            p.rect(xs, y + 8, xe, y + 24, (150, 142, 134), INK, 3)   # tread slab
            p.rect(xs, y, xe + 2, y + 9, c_top, INK, 3)             # tread surface (feet stand on y)
            p.rect(xe - 7, y, xe, lv[i + 1][1] + 0 if False else y + 44, (112, 106, 100), None)   # riser shadow
        return
    # solid stair body (concrete) down to the lower floor line
    for i in range(1, len(lv)):
        xs, y = lv[i]
        xe = lv[i + 1][0] if i + 1 < len(lv) else 1920
        p.rect(xs, y, xe, y0, c_body, INK, 3)
    for i in range(1, len(lv)):
        xs, y = lv[i]
        xe = lv[i + 1][0] if i + 1 < len(lv) else 1920
        p.rect(xs, y - 12, xe, y, c_top, INK, 3)                 # tread nosing (light)
        p.rect(xs, y, xs + 10, lv[i - 1][1] if i > 1 else y0, c_riser, None)   # riser shadow


def set_tangga(p):
    """Komplek stairs: the gang (bottom left) up to the terrace of houses (top right). Characters plant each tread."""
    _sky(p, 640)
    p.rect(0, 640, 1920, 1000, (214, 206, 194), None)
    for bx in range(380, 1380, 200):      # back-lane wall with windows
        p.rect(bx, 700, bx + 150, 830, (226, 218, 204), INK, 3)
        p.rect(bx + 40, 730, bx + 110, 800, (170, 210, 230), INK, 3)
    st = STAIRS["tangga"]
    top = st["top"]
    # upper terrace + house tops
    p.rect(1380, 190, 1920, top, (178, 170, 160), None)
    for i, (x, wall, roof, lab) in enumerate((
        (1400, (250, 230, 140), (200, 80, 60), "BAYU"),
        (1680, (210, 150, 90), (80, 140, 70), "UDIN"),
    )):
        p.rect(x, 250, x + 240, top - 10, wall, INK, 4)
        p.poly([(x - 10, 250), (x + 120, 180), (x + 250, 250)], roof, INK, 3)
        _nameplate(p, x + 120, 238, lab, w=170)
        p.rect(x + 80, top - 140, x + 160, top - 10, (80, 60, 50), INK, 3, 6)   # door at terrace level
    # left: gang wall
    p.rect(0, 560, 340, 1000, (200, 196, 188), INK, 4)
    p.rect(40, 640, 160, 770, (170, 210, 230), INK, 3)
    _nameplate(p, 170, 604, "GANG", w=160)
    _draw_stairs(p, "tangga")
    # handrail following the nosing line
    pts = [(360, 960), (1384, top - 40)]
    p.line(pts, (80, 80, 86), 8)
    for k in range(1, 9):
        x = 360 + k * 128
        y = 1000 - 42 * k
        p.rect(x - 4, y - 90, x + 4, y - 12, (80, 80, 86), INK, 2)
    p.ell(230, 990, 20, 12, (40, 40, 42), INK, 2)
    _pavement(p, 1000)
    p.rect(700, 40, 1220, 100, (250, 206, 40), INK, 4, 10)
    p.text(960, 70, "TANGGA KOMPLEK", 36, INK)
    # floor tags
    p.text(180, 940, "GANG", 28, (90, 80, 70), font=FONT_BOLD)
    p.text(1650, top + 60, "TERAS", 28, (90, 80, 70), font=FONT_BOLD)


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
    _pavement(p, 700)
    p.rect(0, 700, 1920, 1080, (70, 70, 76), None)  # driveway / road in front
    p.line([(0, 700), (1920, 700)], (230, 230, 220), 8)
    _angkot_parked(p, 690, 1060, 0.85)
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


# ------------------------------------------------------------------ GEDUNG: lantai 1 -> tangga -> lantai 2
def _arrow(p, cx, cy, d="r", sz=22, fill=(30, 24, 22)):
    """Drawn arrow (the sign font has no arrow glyphs). d: r / l / ur."""
    if d == "r":
        pts = [(cx - sz, cy - sz * .3), (cx, cy - sz * .3), (cx, cy - sz * .7), (cx + sz, cy), (cx, cy + sz * .7), (cx, cy + sz * .3), (cx - sz, cy + sz * .3)]
    elif d == "l":
        pts = [(cx + sz, cy - sz * .3), (cx, cy - sz * .3), (cx, cy - sz * .7), (cx - sz, cy), (cx, cy + sz * .7), (cx, cy + sz * .3), (cx + sz, cy + sz * .3)]
    else:  # up-right diagonal
        pts = [(cx - sz, cy + sz * .5), (cx - sz * .2, cy - sz * .2), (cx - sz * .5, cy - sz * .45), (cx + sz * .9, cy - sz * .9), (cx + sz * .45, cy + sz * .5), (cx + sz * .2, cy + sz * .2), (cx - sz * .5, cy + sz)]
    p.poly(pts, fill, INK, 2)


def _tile_floor(p, y, c1, c2):
    p.rect(0, y, 1920, 1080, c1, None)
    p.line([(0, y), (1920, y)], INK, 4)
    for i, x in enumerate(range(-200, 2200, 160)):
        p.poly([(x, y), (x + 80, y), (x + 80 - 60 + (x - 960) * 0.0, 1080), (x - 60, 1080)], c2, None) if i % 2 == 0 else None


def _floor_sign(p, cx, cy, big, sub, fill=(30, 70, 140), w=420):
    p.rect(cx - w / 2, cy - 80, cx + w / 2, cy + 80, fill, INK, 5, 14)
    p.rect(cx - w / 2 + 10, cy - 70, cx + w / 2 - 10, cy + 70, shade(fill, 1.25), None, 0, 10)
    p.text(cx, cy - 18, big, 76, (255, 255, 255), stroke=3)
    p.text(cx, cy + 46, sub, 22, (250, 230, 140), font=FONT_BOLD)


def _door(p, x, y1, w, h, c, label, glass=False):
    p.rect(x, y1 - h, x + w, y1, c, INK, 5, 6)
    if glass:
        p.rect(x + 12, y1 - h + 14, x + w - 12, y1 - h * 0.45, (170, 214, 236), INK, 3, 4)
    else:
        p.rect(x + 18, y1 - h + 18, x + w - 18, y1 - h * 0.55, shade(c, 1.15), INK, 2, 4)
    p.ell(x + w - 20, y1 - h * 0.45, 7, 7, (240, 210, 90), INK, 2)
    p.rect(x + w / 2 - 44, y1 - h - 40, x + w / 2 + 44, y1 - h - 8, (250, 246, 230), INK, 3, 5)
    p.text(x + w / 2, y1 - h - 24, label, 20, INK, font=FONT_BOLD)


def _ceiling_lights(p, y, xs, on=True):
    for x in xs:
        p.rect(x - 90, y, x + 90, y + 18, (250, 250, 236) if on else (150, 150, 150), INK, 3, 6)


def _corridor(p, wall, dado, floor1, floor2, ceil_y=130):
    p.rect(0, 0, 1920, 1080, wall, None)
    p.rect(0, 0, 1920, ceil_y, (236, 236, 228), None)
    p.line([(0, ceil_y), (1920, ceil_y)], INK, 4)
    p.rect(0, 640, 1920, 980, dado, None)          # lower tile dado
    p.line([(0, 640), (1920, 640)], INK, 3)
    _tile_floor(p, 960, floor1, floor2)
    p.rect(0, 940, 1920, 962, (90, 84, 78), INK, 3)  # skirting
    _ceiling_lights(p, ceil_y, (260, 760, 1260, 1700))


def _ext_box(p, x, y):
    p.rect(x, y, x + 40, y + 110, (210, 40, 40), INK, 3, 6)
    p.rect(x + 8, y - 22, x + 32, y, (40, 40, 40), INK, 2)
    p.text(x + 20, y + 40, "APAR", 11, (255, 255, 255), font=FONT_BOLD)


def set_gedung_lantai1(p):
    """Lantai 1 of the old building: lobby corridor, broken lift, the stairwell door at the RIGHT."""
    _corridor(p, (238, 226, 196), (196, 210, 196), (186, 178, 166), (168, 160, 148))
    _floor_sign(p, 420, 330, "LANTAI 1", "LOBI • ruang tunggu", (30, 70, 140))
    _door(p, 90, 960, 190, 380, (150, 110, 70), "R.101")
    # broken lift (center)
    p.rect(700, 560, 920, 960, (150, 156, 164), INK, 5, 4)
    p.line([(810, 560), (810, 960)], INK, 4)
    p.rect(760, 470, 860, 540, (30, 30, 34), INK, 4, 6)
    p.text(810, 505, "RUSAK", 24, (255, 80, 60), font=FONT_BOLD)
    p.poly([(716, 700), (794, 700), (794, 720), (716, 770)], (250, 206, 40), INK, 2)
    p.rect(940, 680, 990, 760, (60, 60, 66), INK, 3, 6)
    p.ell(965, 706, 9, 9, (200, 60, 50), INK, 2)
    p.text(810, 1010, "LIFT: pakai tangga!", 20, (110, 60, 40), font=FONT_BOLD)
    _ext_box(p, 1080, 780)
    # notice board
    p.rect(1130, 440, 1330, 560, (150, 110, 70), INK, 4, 4)
    p.rect(1142, 452, 1318, 548, (232, 224, 200), None)
    for i, (x, c) in enumerate(((1155, (250, 220, 120)), (1210, (240, 150, 150)), (1262, (160, 210, 230)))):
        p.rect(x, 464, x + 44, 520, c, INK, 2)
    # stairwell door (right) with the arrow
    _door(p, 1620, 960, 220, 420, (110, 120, 130), "TANGGA", glass=True)
    p.rect(1380, 560, 1580, 650, (250, 206, 40), INK, 4, 10)
    p.text(1450, 605, "TANGGA", 34, INK)
    _arrow(p, 1550, 605, "r", 22)
    p.poly([(1560, 640), (1640, 640), (1600, 690)], (250, 206, 40), INK, 3)
    # plant
    p.rect(1350, 880, 1400, 960, (140, 88, 60), INK, 3, 6)
    for dx in (-40, -10, 20, 50):
        p.ell(1375 + dx, 840, 26, 52, (60, 140, 76), INK, 3)


def set_gedung_lantai2(p):
    """Lantai 2: same building, new colours, the stairwell door at the LEFT (we just came up), window over the city."""
    _corridor(p, (214, 232, 226), (240, 214, 170), (196, 188, 172), (176, 168, 152))
    _door(p, 90, 960, 220, 420, (110, 120, 130), "TANGGA", glass=True)
    p.rect(330, 560, 520, 650, (250, 206, 40), INK, 4, 10)
    p.text(445, 605, "TANGGA", 32, INK)
    _arrow(p, 360, 605, "l", 20)
    _floor_sign(p, 980, 330, "LANTAI 2", "KANTOR • RUANG RAPAT", (170, 50, 70))
    _door(p, 620, 960, 190, 380, (150, 110, 70), "R.201")
    _door(p, 1240, 960, 190, 380, (150, 110, 70), "R.202")
    # window over the city
    p.rect(1500, 300, 1820, 700, (92, 100, 112), INK, 6, 6)
    p.rect(1512, 312, 1808, 688, (150, 210, 242), None)
    for bx, bh in ((1520, 160), (1590, 230), (1670, 130), (1730, 200)):
        p.rect(bx, 688 - bh, bx + 60, 688, (110, 130, 160), INK, 2)
    p.line([(1660, 312), (1660, 688)], (92, 100, 112), 5)
    p.line([(1512, 500), (1808, 500)], (92, 100, 112), 5)
    p.rect(1480, 700, 1840, 726, (200, 192, 180), INK, 4, 4)
    _ext_box(p, 900, 780)
    p.rect(1900, 0, 1920, 0, (0, 0, 0), None)


def set_gedung_tangga(p):
    """Cutaway of the stairwell (characters are drawn at scale 0.62 here so both floors fit):
    lantai 1 on the left (feet y=1000), ten treads rising to the right, lantai 2 on the landing (feet y=560)."""
    st = STAIRS["gedung_tangga"]
    top, x0, n, w = st["top"], st["x0"], st["n"], st["w"]
    xb = x0 + n * w
    # back wall: two storeys
    p.rect(0, 0, 1920, 1080, (230, 222, 204), None)
    p.rect(0, 0, 1920, 560, (212, 230, 224), None)          # lantai 2 wall
    p.rect(0, 392, 1920, 560, (240, 214, 170), None)         # lantai 2 dado
    p.line([(0, 392), (1920, 392)], INK, 3)
    p.rect(0, 770, 1920, 1000, (196, 210, 196), None)        # lantai 1 dado
    p.line([(0, 770), (1920, 770)], INK, 3)
    _ceiling_lights(p, 30, (300, 1000, 1600))
    p.rect(0, 0, 1920, 30, (236, 236, 228), None)
    # stairwell window
    p.rect(820, 130, 1080, 340, (92, 100, 112), INK, 6, 6)
    p.rect(832, 142, 1068, 328, (150, 210, 242), None)
    for bx, bh in ((840, 90), (905, 150), (985, 110)):
        p.rect(bx, 328 - bh, bx + 56, 328, (110, 130, 160), INK, 2)
    p.line([(950, 142), (950, 328)], (92, 100, 112), 5)
    # slabs: left of the void (over lantai 1) and the lantai-2 landing
    p.rect(0, 560, x0, 612, (150, 144, 138), INK, 4)
    p.rect(xb, 560, 1920, 612, (150, 144, 138), INK, 4)
    p.rect(0, 960, 1920, 1080, (184, 176, 164), None)
    p.line([(0, 1000), (1920, 1000)], INK, 4)
    p.rect(0, 1000, 1920, 1080, (166, 158, 146), None)
    for x in range(0, 1920, 160):
        p.line([(x, 1000), (x - 40, 1080)], (146, 138, 126), 3)
    # under-landing room + under-stair shadow
    p.poly([(x0 + 70, 1000), (xb, top + 54), (xb, 1000)], (96, 90, 90), None)
    p.rect(1500, 760, 1700, 1000, (120, 104, 84), INK, 5, 6)
    p.text(1600, 720, "GUDANG", 24, INK, font=FONT_BOLD)
    p.ell(1668, 890, 7, 7, (240, 210, 90), INK, 2)
    # lantai 1 stuff (left)
    _floor_sign(p, 250, 690, "LANTAI 1", "LOBI", (30, 70, 140), w=330)
    _door(p, 40, 1000, 130, 210, (150, 110, 70), "R.101")
    p.rect(310, 830, 480, 880, (250, 206, 40), INK, 3, 8)
    p.text(385, 855, "TANGGA", 22, INK, font=FONT_BOLD)
    _arrow(p, 452, 855, "r", 13)
    # lantai 2 stuff (right of the void)
    _floor_sign(p, 1500, 240, "LANTAI 2", "KANTOR", (170, 50, 70), w=380)
    _door(p, 1700, 560, 130, 200, (150, 110, 70), "R.201")
    p.rect(1450, 468, 1640, 510, (250, 206, 40), INK, 3, 8)
    p.text(1530, 489, "KANTOR", 22, INK, font=FONT_BOLD)
    _arrow(p, 1608, 489, "r", 13)
    # left upper room (over lantai 1): guard rail at the void edge
    _door(p, 120, 560, 130, 200, (150, 110, 70), "R.200")
    # the stairs
    _draw_stairs(p, "gedung_tangga", solid=False)
    # handrail along the flight (behind the climber) + posts
    rail_h = 170
    p.line([(x0, 1000 - st["rise"] - rail_h), (xb, top - rail_h)], (70, 70, 78), 7)
    for k in range(0, n + 1, 2):
        xx = x0 + k * w
        yy = 1000 - st["rise"] * (k + 1)
        p.rect(xx - 4, yy - rail_h, xx + 4, yy, (70, 70, 78), INK, 2)
    p.line([(xb, top - rail_h), (xb, top - rail_h + 0)], (70, 70, 78), 7)
    # void-edge rail on the left slab
    p.rect(x0 - 12, 560 - 150, x0, 560, (70, 70, 78), INK, 2)
    p.line([(x0 - 6, 560 - 150), (x0 - 150, 560 - 150)], (70, 70, 78), 7)
    # big arrows: climbing direction
    p.text(1010, 900, "naik ke lantai 2", 28, (236, 226, 204), font=FONT_BOLD)
    _arrow(p, 1210, 900, "ur", 18, (236, 226, 204))
    p.text(960, 1050, "GEDUNG KOMPLEK  -  tangga lantai 1 ke lantai 2", 22, (90, 80, 70), font=FONT_BOLD)



# ------------------------------------------------------------------ EXTRA SHOOTING SPOTS (t758u)
def _dusk(p, y1=640):
    """Eerie dusk sky for kuburan / rumah_angker (night grade still works on top)."""
    if _night(p):
        _sky(p, y1)
        return
    p.vgrad(0, y1, (96, 74, 120), (236, 150, 110))
    p.ell(1560, 160, 60, 60, (250, 226, 170), None)


def _ground(p, y=860, c1=(150, 140, 126)):
    _pavement(p, y, c1, shade(c1, 0.88))


def set_musala(p):
    """Musala / masjid kecil komplek: kubah, menara, beduk, tempat wudhu, teras sandal."""
    _sky(p, 620); _wires(p); _tree(p, 1750, 860, 1.1, 3)
    p.rect(380, 420, 1460, 860, (240, 236, 220), INK, 5)
    p.rect(380, 820, 1460, 860, (150, 150, 140), INK, 3)
    p.ell(920, 410, 300, 120, (60, 140, 110), INK, 5)                 # dome
    p.rect(912, 270, 928, 300, (230, 200, 70), INK, 3)
    p.ell(920, 262, 12, 16, (230, 200, 70), INK, 3)
    p.rect(1380, 250, 1480, 860, (236, 230, 210), INK, 5)             # minaret
    p.poly([(1370, 250), (1430, 150), (1490, 250)], (60, 140, 110), INK, 4)
    p.rect(1300, 280, 1340, 300, (40, 40, 44), INK, 2)
    for i in range(3):
        p.rect(1408, 300 + i * 70, 1452, 340 + i * 70, (40, 60, 70) if _night(p) else (150, 200, 220), INK, 3)
    for x in (470, 1130):                                              # arched windows
        p.rect(x, 520, x + 150, 760, (255, 214, 140) if _night(p) else (170, 210, 230), INK, 4, 40)
    p.rect(800, 600, 1040, 860, (110, 78, 56), INK, 5, 14)             # big door
    _nameplate(p, 920, 580, "MUSALA AL-IKHLAS", w=420)
    p.rect(560, 760, 760, 860, (130, 90, 56), INK, 4)                  # beduk
    p.ell(560, 810, 26, 50, (200, 160, 100), INK, 4)
    p.rect(60, 700, 330, 860, (200, 200, 196), INK, 4)                 # tempat wudhu
    for x in (110, 190, 270):
        p.rect(x, 740, x + 16, 770, (130, 130, 140), INK, 2)
        p.ell(x + 8, 786, 4, 6, (110, 170, 230), None)
    _nameplate(p, 195, 680, "TEMPAT WUDHU", w=210)
    _ground(p)
    for i, x in enumerate((700, 770, 840, 1210)):                      # sandals on the porch
        p.ell(x, 900 + (i % 2) * 14, 24, 8, (200, 70, 60) if i % 2 else (60, 90, 170), INK, 2)


def set_sekolah_sd(p):
    """SD Kenari: gerbang, bendera, lonceng, papan nama, tempat Tole sekolah."""
    _sky(p, 620); _tree(p, 140, 860, 1.2, 8)
    p.rect(330, 400, 1700, 860, (250, 236, 170), INK, 5)
    p.rect(330, 380, 1700, 420, (200, 70, 60), INK, 4)
    for x in range(400, 1660, 190):
        p.rect(x, 500, x + 120, 640, (40, 60, 70) if _night(p) else (170, 210, 230), INK, 4)
        p.line([(x + 60, 500), (x + 60, 640)], INK, 3)
    p.rect(900, 640, 1120, 860, (120, 88, 60), INK, 5, 8)
    p.rect(640, 330, 1380, 380, (250, 246, 230), INK, 5, 10)
    p.text(1010, 355, "SD NEGERI KENARI 05", 30, (190, 40, 50))
    p.rect(1790, 250, 1802, 860, (180, 180, 186), INK, 3)             # flagpole
    p.rect(1802, 260, 1900, 320, (230, 40, 40), INK, 3)
    p.rect(1802, 320, 1900, 380, (255, 255, 255), INK, 3)
    p.rect(150, 760, 230, 860, (200, 150, 70), INK, 4)                # bell post
    p.ell(190, 750, 30, 28, (220, 190, 60), INK, 3)
    _fence(p, 0, 330, 860, 100, (190, 190, 196))
    _ground(p, 860, (170, 160, 146))
    for x in (500, 760, 1500):
        p.rect(x, 900, x + 90, 930, (190, 140, 80), INK, 3)         # little benches


def set_lapangan(p):
    """Lapangan kampung: gawang bola, ring basket, tiang voli, penonton bangku, warung es di pinggir."""
    _sky(p, 600)
    p.rect(0, 560, 1920, 860, (90, 160, 90), None)
    for i in range(0, 1920, 240):
        p.rect(i, 560, i + 120, 860, (80, 150, 82), None)
    _fence(p, 0, 1920, 580, 40, (200, 200, 206))
    p.rect(60, 640, 340, 860, None, (255, 255, 255), 5)             # goal box
    p.rect(30, 700, 90, 860, None, (255, 255, 255), 6)
    p.line([(30, 700), (90, 700)], (255, 255, 255), 6)
    p.rect(1560, 330, 1580, 860, (150, 150, 156), INK, 3)           # basket post
    p.rect(1470, 300, 1590, 400, (250, 250, 250), INK, 4)
    p.ell(1500, 410, 30, 10, (230, 90, 40), INK, 4)
    p.line([(900, 640), (900, 860)], (230, 230, 230), 4)
    p.line([(1020, 640), (1020, 860)], (230, 230, 230), 4)           # volley net posts
    p.rect(900, 660, 1020, 720, None, (255, 255, 255), 2)
    p.ell(960, 880, 140, 24, (80, 150, 82), None)
    _pavement(p, 860, (176, 150, 112), (156, 130, 96))
    p.rect(1700, 880, 1900, 940, (150, 100, 60), INK, 4)             # bench
    p.ell(660, 920, 22, 22, (255, 255, 255), INK, 3)                 # ball
    p.rect(1180, 80, 1740, 150, (250, 246, 230), INK, 5, 10)
    p.text(1460, 115, "LAPANGAN KENARI", 36, (40, 90, 50))


def set_kuburan(p):
    """Pemakaman kampung (horror spot): nisan, pohon kamboja, gerbang besi, kabut, lampu minyak."""
    _dusk(p, 660)
    for x, h in ((0, 220), (300, 280), (1500, 260), (1780, 220)):     # dead trees
        p.rect(x + 80, 860 - h * 2, x + 106, 860, (40, 30, 36), INK, 3)
        for dx, dy in ((-90, -40), (70, -80), (-50, -150), (110, -150)):
            p.line([(x + 93, 860 - h * 1.6), (x + 93 + dx, 860 - h * 1.6 + dy)], (40, 30, 36), 8)
    p.rect(0, 700, 1920, 860, (70, 66, 72), None)                      # far wall
    for x in range(0, 1920, 120):
        p.rect(x, 640, x + 100, 700, (96, 90, 98), INK, 3)
    p.poly([(720, 860), (720, 400), (800, 360), (800, 860)], (30, 30, 36), INK, 4)    # gate
    p.poly([(1200, 860), (1200, 400), (1120, 360), (1120, 860)], (30, 30, 36), INK, 4)
    p.line([(720, 400), (960, 330), (1200, 400)], (30, 30, 36), 10)
    p.text(960, 370, "TPU KENARI", 30, (210, 200, 190), font=FONT_BOLD)
    for x in range(820, 1120, 40):
        p.line([(x, 860), (x, 420)], (30, 30, 36), 4)
    _ground(p, 860, (60, 70, 56))
    rnd = random.Random(5)
    for i in range(9):                                                  # tombstones
        x = 80 + i * 210 + rnd.uniform(-30, 30)
        y = 900 + (i % 3) * 36
        h = 100 + (i % 2) * 40
        p.rect(x, y - h, x + 80, y, (170, 168, 176), INK, 4, 24)
        p.line([(x + 40, y - h + 20), (x + 40, y - h + 56)], (110, 108, 116), 5)
        p.line([(x + 26, y - h + 34), (x + 54, y - h + 34)], (110, 108, 116), 5)
    p.ell(960, 880, 900, 40, (220, 220, 230, ), None) if False else None
    for i in range(6):
        p.ell(200 + i * 330, 1000, 200, 24, (236, 236, 244), None)    # fog banks
    p.rect(320, 800, 336, 860, (90, 60, 40), INK, 2)                    # oil lamp
    p.ell(328, 790, 12, 16, (255, 210, 110), INK, 2)


def set_pohon_besar(p):
    """Beringin besar di ujung kebun: akar gantung, bangku, sesajen kecil, cocok buat uji nyali / ngadem."""
    _sky(p, 640)
    p.rect(0, 600, 1920, 860, (86, 150, 86), None)
    for dx, r in ((-420, 300), (-150, 360), (180, 380), (460, 340), (720, 300)):
        p.ell(960 + dx, 250, r * 0.9, r * 0.7, (46, 112, 66), INK, 4)
    p.poly([(780, 860), (820, 300), (1100, 300), (1160, 860)], (110, 78, 56), INK, 6)   # trunk
    for x in range(830, 1100, 36):
        p.line([(x, 300), (x + (x % 5) * 3, 860)], (80, 56, 40), 4)
    for x in (520, 620, 700, 1240, 1320, 1420):                              # hanging roots
        p.line([(x, 260), (x + 12, 520), (x - 8, 740)], (96, 70, 50), 8)
    p.ell(960, 860, 380, 40, (70, 54, 40), None)
    p.rect(1400, 780, 1700, 820, (160, 110, 70), INK, 4)                    # bench
    p.rect(1420, 820, 1440, 860, (120, 80, 50), INK, 3)
    p.rect(1660, 820, 1680, 860, (120, 80, 50), INK, 3)
    p.rect(600, 800, 700, 860, (230, 200, 90), INK, 3, 10)                  # small offering
    p.ell(650, 790, 30, 14, (230, 60, 60), INK, 2)
    _ground(p, 860, (156, 132, 96))
    _nameplate(p, 300, 120, "KEBUN BERINGIN", w=300)


def set_sungai(p):
    """Sungai kecil + jembatan bambu/beton: orang mancing, cuci, tempat 'lihat air', bisa jadi chase/jatuh gag."""
    _sky(p, 520)
    p.rect(0, 520, 1920, 700, (96, 150, 96), None)
    for x in (140, 1740):
        _tree(p, x, 700, 1.0, x)
    p.rect(0, 700, 1920, 900, (80, 150, 200), INK, 0)                       # river
    for i in range(14):
        p.line([(i * 150, 740 + (i % 3) * 36), (i * 150 + 80, 740 + (i % 3) * 36)], (170, 214, 240), 5)
    p.rect(300, 560, 1620, 600, (180, 130, 80), INK, 5)                      # bridge deck
    for x in range(300, 1621, 160):
        p.rect(x, 600, x + 24, 820, (130, 90, 56), INK, 4)
        p.line([(x + 12, 520), (x + 12, 560)], (130, 90, 56), 8)
    p.line([(300, 520), (1620, 520)], (130, 90, 56), 8)
    p.line([(300, 540), (1620, 540)], (130, 90, 56), 5)
    _nameplate(p, 960, 480, "JEMBATAN KENARI", w=330)
    p.rect(0, 900, 1920, 1080, (156, 138, 104), None)                       # bank
    p.line([(0, 900), (1920, 900)], INK, 4)
    for x in (260, 1500):                                                    # washing stones
        p.ell(x, 930, 90, 22, (150, 150, 156), INK, 3)
    p.line([(1500, 930), (1620, 780)], (110, 80, 50), 5)                     # fishing rod
    p.line([(1620, 780), (1620, 840)], (240, 240, 240), 2)


def set_bengkel(p):
    """Bengkel motor/angkot Pak Joko-ish: ban bertumpuk, kunci inggris, dongkrak, motor dibongkar."""
    _sky(p, 600); _wires(p)
    p.rect(300, 400, 1760, 860, (210, 210, 214), INK, 5)
    p.rect(300, 380, 1760, 430, (210, 60, 50), INK, 5)
    p.text(1030, 405, "BENGKEL MAJU JAYA", 34, (255, 255, 255))
    p.rect(420, 520, 1100, 860, (60, 60, 66), INK, 5)                        # open bay
    p.rect(1180, 520, 1660, 860, (230, 230, 236), INK, 4)                    # shutter
    for y in range(540, 860, 36):
        p.line([(1180, y), (1660, y)], (190, 190, 198), 3)
    for i in range(4):                                                       # tire stack
        p.ell(1780, 840 - i * 44, 70, 24, (26, 26, 30), INK, 4)
        p.ell(1780, 840 - i * 44, 28, 8, (90, 90, 96), None)
    p.rect(470, 780, 700, 860, (180, 60, 60), INK, 4, 14)                    # motorbike body
    p.ell(480, 850, 40, 40, (30, 30, 34), INK, 4); p.ell(690, 850, 40, 40, (30, 30, 34), INK, 4)
    p.rect(850, 700, 1040, 760, (230, 190, 60), INK, 4)                      # toolbox
    p.rect(730, 560, 1040, 640, (250, 246, 230), INK, 4, 8)
    p.text(885, 600, "TAMBAL BAN  OLI  SERVIS", 20, INK, font=FONT_BOLD)
    p.rect(1710, 600, 1740, 700, (150, 150, 156), INK, 3)
    p.ell(1725, 600, 40, 40, (255, 210, 60), INK, 3)
    _ground(p, 860, (126, 120, 116))
    p.ell(560, 930, 70, 12, (30, 28, 30), None)                              # oil stain


def set_kantor_rw(p):
    """Balai RW/RT: papan pengumuman, bendera, kursi plastik, spanduk 'Kerja Bakti', meja rapat."""
    _sky(p, 620); _wires(p); _tree(p, 1780, 860, 1.0, 12)
    p.rect(300, 440, 1500, 860, (230, 226, 200), INK, 5)
    p.poly([(270, 440), (900, 330), (1530, 440)], (150, 70, 60), INK, 5)
    p.rect(640, 650, 840, 860, (130, 90, 60), INK, 5, 8)
    for x in (380, 1060):
        p.rect(x, 520, x + 200, 700, (40, 60, 70) if _night(p) else (170, 210, 230), INK, 4)
        p.line([(x + 100, 520), (x + 100, 700)], INK, 3)
    _nameplate(p, 900, 410, "BALAI RW 05 KENARI", w=420)
    p.rect(1080, 380, 1300, 560, None, None, 0)
    p.rect(1560, 620, 1760, 800, (150, 110, 70), INK, 4)                     # notice board
    p.rect(1572, 632, 1748, 790, (232, 224, 200), None)
    for x, y, c in ((1590, 650, (250, 220, 120)), (1660, 650, (240, 150, 150)), (1590, 720, (160, 210, 230)), (1670, 725, (200, 230, 160))):
        p.rect(x, y, x + 60, y + 56, c, INK, 2)
    p.rect(1580, 560, 1590, 860, (150, 150, 156), INK, 3)
    p.rect(60, 460, 260, 520, (230, 60, 60), INK, 4)                         # spanduk
    p.text(160, 490, "KERJA BAKTI", 22, (255, 255, 255), font=FONT_BOLD)
    p.rect(1700, 250, 1712, 620, (180, 180, 186), INK, 3)
    p.rect(1712, 260, 1800, 300, (230, 40, 40), INK, 3); p.rect(1712, 300, 1800, 340, (255, 255, 255), INK, 3)
    _ground(p, 860, (168, 158, 146))
    for x in (360, 480, 1020, 1140):
        p.rect(x, 880, x + 70, 960, (60, 120, 190), INK, 3, 6)               # plastic chairs


def set_rumah_angker(p):
    """Rumah kosong angker di ujung gang (horror): papan miring, jendela retak, pagar karatan, lampu berkedip."""
    _dusk(p, 660)
    p.poly([(380, 520), (960, 270), (1540, 520)], (70, 52, 60), INK, 6)
    p.rect(420, 520, 1500, 860, (120, 106, 108), INK, 6)
    for x, y in ((520, 580), (1180, 580)):
        p.rect(x, y, x + 200, y + 200, (30, 30, 40) if not _night(p) else (255, 220, 120), INK, 5)
        p.line([(x, y), (x + 200, y + 200)], (200, 200, 190), 3)             # cracks
        p.line([(x + 100, y), (x + 70, y + 110), (x + 120, y + 200)], (200, 200, 190), 3)
    p.rect(850, 620, 1070, 860, (60, 40, 36), INK, 6, 8)
    p.ell(1030, 740, 8, 8, (200, 160, 60), INK, 2)
    p.poly([(840, 420), (1080, 430), (1070, 470), (850, 462)], (150, 120, 80), INK, 4)   # crooked sign
    p.text(960, 446, "DIJUAL / DISEWAKAN", 22, (90, 40, 40), font=FONT_BOLD)
    p.rect(640, 380, 680, 520, (90, 70, 74), INK, 4)                         # chimney
    _ground(p, 860, (76, 80, 66))
    for x in range(0, 1920, 70):                                             # rusty fence
        if 380 < x < 1560:
            continue
        p.rect(x, 740, x + 16, 880, (100, 70, 56), INK, 2)
    p.line([(0, 770), (380, 770)], (100, 70, 56), 6)
    p.line([(1560, 770), (1920, 770)], (100, 70, 56), 6)
    _tree(p, 160, 880, 1.2, 4)
    p.rect(1760, 640, 1774, 880, (80, 80, 86), INK, 3)                       # flickering lamp
    p.ell(1767, 630, 16, 14, (255, 236, 150) if _night(p) else (190, 190, 170), INK, 2)


EXTRA_PLACES = {
    "musala": set_musala,
    "sekolah_sd": set_sekolah_sd,
    "lapangan": set_lapangan,
    "kuburan": set_kuburan,
    "pohon_besar": set_pohon_besar,
    "sungai": set_sungai,
    "bengkel": set_bengkel,
    "kantor_rw": set_kantor_rw,
    "rumah_angker": set_rumah_angker,
}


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
    p.text(960, 160, "JALAN ANGKOT   -   rute Angkot LAMBORGINI", 24, (255, 255, 255), font=FONT_BOLD)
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
        p.rect(1010 + i * 20, 640 - i * 12, 1090, 648 - i * 12, (150, 142, 136), INK, 2)

    # GEDUNG (right of the gang): lantai 1 -> tangga -> lantai 2
    p.rect(1180, 330, 1880, 640, (222, 212, 196), INK, 4, 10)
    p.text(1530, 354, "GEDUNG KOMPLEK  •  3 shooting spot", 20, INK, font=FONT_BOLD)
    p.rect(1210, 500, 1420, 610, (214, 232, 226), INK, 3, 8)
    p.text(1315, 548, "LANTAI 1", 20, INK, font=FONT_BOLD)
    p.text(1315, 576, "gedung_lantai1", 12, (70, 60, 50), font=FONT_BOLD)
    p.rect(1650, 380, 1860, 490, (214, 232, 226), INK, 3, 8)
    p.text(1755, 428, "LANTAI 2", 20, INK, font=FONT_BOLD)
    p.text(1755, 456, "gedung_lantai2", 12, (70, 60, 50), font=FONT_BOLD)
    p.poly([(1420, 590), (1470, 590), (1470, 560), (1520, 560), (1520, 530), (1570, 530), (1570, 500), (1620, 500), (1620, 470), (1650, 470), (1650, 490), (1630, 490), (1630, 520), (1580, 520), (1580, 550), (1530, 550), (1530, 580), (1480, 580), (1480, 610), (1420, 610)], (170, 164, 156), INK, 3)
    p.line([(1100, 420), (1180, 420)], (120, 80, 60), 6)   # gang -> gedung entrance

    # houses row (upper terrace)
    houses = [
        (40, 650, (250, 230, 140), "RUMAH BAYU", "Bayu  •  vlogger"),
        (360, 650, (226, 150, 70), "RUMAH UDIN", "Udin  •  anak kos"),
        (680, 650, (40, 130, 80), "RUMAH MAS SUZUKI", "sopir Angkot Goyang"),
        (1000, 650, (236, 200, 170), "KOS DARMI", "Bu Darmi  •  ibu kos"),
        (1320, 650, (70, 130, 140), "RUMAH PAK RT", "tetangga  •  RT 05"),
        (1640, 650, (236, 170, 190), "RUMAH BU YATI", "tetangga  •  masa depan"),
    ]
    for x, y, c, title, sub in houses:
        spot(x, y, 240, 120, c, title, sub)
        p.rect(x + 100, y + 84, x + 140, y + 120, shade(c, 0.7), INK, 2)
    # EXTRA SPOTS (t758u): places future episodes need
    p.text(960, 790, "TEMPAT LAIN DI SEKITAR KOMPLEK  •  shooting spot tambahan", 18, INK, font=FONT_BOLD)
    extra = [
        ("MUSALA", "musala", (186, 226, 200)), ("SD KENARI 05", "sekolah_sd", (250, 236, 170)),
        ("LAPANGAN", "lapangan", (150, 210, 130)), ("KEBUN BERINGIN", "pohon_besar", (120, 180, 110)),
        ("SUNGAI", "sungai", (150, 200, 236)), ("BENGKEL", "bengkel", (226, 150, 140)),
        ("BALAI RW 05", "kantor_rw", (230, 226, 200)), ("KUBURAN (horor)", "kuburan", (170, 150, 190)),
        ("RUMAH ANGKER", "rumah_angker", (150, 130, 150)),
    ]
    for i, (title, sid, col) in enumerate(extra):
        spot(40 + i * 204, 810, 190, 84, col, title, sid)
    # legend
    p.rect(40, 912, 1880, 1056, (250, 246, 230), INK, 4, 12)
    p.text(960, 936, "Cara pakai   •   tiap lokasi punya id tetap, dipilih sebagai shooting spot", 18, INK, font=FONT_BOLD)
    legend = "jalan_angkot  gang  warung  pos_ronda  wc_umum  tangga  gedung_lantai1/tangga/lantai2  rumah_bayu  rumah_udin  rumah_suzuki  rumah_darmi  rumah_pak_rt  rumah_bu_yati"
    p.text(960, 970, legend, 14, (60, 50, 40), font=FONT_BOLD)
    p.text(960, 996, "musala  sekolah_sd  lapangan  pohon_besar  sungai  bengkel  kantor_rw  kuburan  rumah_angker   (+ pasar, kampus, kelurahan, taman, gedung_tua)", 14, (60, 50, 40), font=FONT_BOLD)
    p.text(960, 1028, "Siapa tinggal di mana dicatat di world bible  •  semua tangga: karakter benar-benar naik/turun anak tangga (bukan geser)", 14, (80, 70, 60), font=FONT_BOLD)
    p.text(1840, 80, "UTARA ^", 16, (255, 255, 255), font=FONT_BOLD)


KOMPLEK = {
    "jalan_angkot": set_jalan_angkot,
    "gang": set_gang,
    "wc_umum": set_wc_umum,
    "tangga": set_tangga,
    "gedung_lantai1": set_gedung_lantai1,
    "gedung_tangga": set_gedung_tangga,
    "gedung_lantai2": set_gedung_lantai2,
    "rumah_bayu": set_rumah_bayu,
    "rumah_udin": set_rumah_udin,
    "rumah_suzuki": set_rumah_suzuki,
    "rumah_darmi": set_rumah_darmi,
    "rumah_pak_rt": set_rumah_pak_rt,
    "rumah_bu_yati": set_rumah_bu_yati,
    "komplek_map": set_komplek_map,
}
SETS.update(KOMPLEK)
SETS.update(EXTRA_PLACES)

ROOMS = {k: "outdoor" for k in list(KOMPLEK) + list(EXTRA_PLACES)}
ROOMS["wc_umum"] = "outdoor"
for _k in ("gedung_lantai1", "gedung_tangga", "gedung_lantai2"):
    ROOMS[_k] = "indoor"
LAMPS = {k: (960, 200) for k in list(KOMPLEK) + list(EXTRA_PLACES)}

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
    "musala": ["wiryo", "bambang", "tole", "karto"],
    "sekolah_sd": ["tole", "ratna"],
    "lapangan": ["doni", "udin", "tole", "bayu"],
    "pohon_besar": ["bayu", "udin", "dewi"],
    "sungai": ["karto", "asep", "harjo"],
    "bengkel": ["suzuki", "joko", "ucup"],
    "kantor_rw": ["bambang", "darmi", "ratna", "sumi"],
    "kuburan": ["bayu", "udin", "dewi"],
    "rumah_angker": ["bayu", "udin", "dewi", "kunti"],
    "warung": ["ningsih", "bayu", "udin", "darmi"],
    "pos_ronda": ["pak_rt", "suzuki", "karto"],
    "wc_umum": ["bayu", "udin"],
    "gang": ["bayu", "udin", "darmi"],
    "jalan_angkot": ["suzuki", "bayu", "udin"],
    "tangga": ["bayu", "udin", "darmi"],
    "gedung_lantai1": ["bayu", "udin"],
    "gedung_tangga": ["bayu", "udin"],
    "gedung_lantai2": ["bayu", "udin"],
    "rumah_bayu": ["bayu"],
    "rumah_udin": ["udin"],
    "rumah_suzuki": ["suzuki"],
    "rumah_darmi": ["darmi", "bayu", "udin"],
}
