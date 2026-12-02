#!/usr/bin/env python3
"""Original flat-vector background plates for the drama channel.

All sets are drawn procedurally here (no traced or downloaded art):
  ruang_tamu  – keluarga Harjo's living room (sofa, window, door, tiles)
  warung      – Warung Bu Ningsih, front terrace on the gang
  kamar       – Bayu's bedroom "studio" (ring light, posters, bed)
  jalan       – Gang Kenari street with the gapura gate (establishing)
World space is 1920x1080; plates are rendered at `scale` times that.
"""
from __future__ import annotations

import math
import random
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

INK = (38, 28, 30)
BASE = Path(__file__).resolve().parent
FONT_SIGN = BASE / "drama_assets" / "fonts" / "LuckiestGuy-Regular.ttf"
FONT_BOLD = BASE / "drama_assets" / "fonts" / "Poppins-ExtraBold.ttf"


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3])


class P:
    def __init__(self, scale):
        self.k = scale
        self.im = Image.new("RGB", (int(1920 * scale), int(1080 * scale)), (255, 255, 255))
        self.d = ImageDraw.Draw(self.im)

    def _w(self, w):
        return max(1, int(round(w * self.k)))

    def rect(self, x0, y0, x1, y1, fill, ol=INK, w=4, r=0):
        b = [x0 * self.k, y0 * self.k, x1 * self.k, y1 * self.k]
        if r:
            self.d.rounded_rectangle(b, radius=r * self.k, fill=fill, outline=ol, width=self._w(w) if ol else 0)
        else:
            self.d.rectangle(b, fill=fill, outline=ol, width=self._w(w) if ol else 0)

    def ell(self, cx, cy, rx, ry, fill, ol=INK, w=4):
        self.d.ellipse([(cx - rx) * self.k, (cy - ry) * self.k, (cx + rx) * self.k, (cy + ry) * self.k],
                       fill=fill, outline=ol, width=self._w(w) if ol else 0)

    def poly(self, pts, fill, ol=INK, w=4):
        P_ = [(x * self.k, y * self.k) for x, y in pts]
        self.d.polygon(P_, fill=fill)
        if ol:
            self.line(pts + [pts[0]], ol, w)

    def line(self, pts, fill, w=4):
        P_ = [(x * self.k, y * self.k) for x, y in pts]
        self.d.line(P_, fill=fill, width=self._w(w), joint="curve")

    def text(self, x, y, s, size, fill, font=FONT_SIGN, anchor="mm", stroke=0, sc=INK):
        f = ImageFont.truetype(str(font), int(size * self.k))
        self.d.text((x * self.k, y * self.k), s, font=f, fill=fill, anchor=anchor,
                    stroke_width=int(stroke * self.k), stroke_fill=sc)

    def vgrad(self, y0, y1, c0, c1):
        for y in range(int(y0 * self.k), int(y1 * self.k)):
            t = (y - y0 * self.k) / max(1, (y1 - y0) * self.k)
            c = tuple(int(c0[i] + (c1[i] - c0[i]) * t) for i in range(3))
            self.d.line([(0, y), (self.im.width, y)], fill=c)


def _plant(p, x, y, s=1.0):
    p.poly([(x - 40 * s, y - 90 * s), (x + 40 * s, y - 90 * s), (x + 30 * s, y), (x - 30 * s, y)], (196, 104, 70))
    p.line([(x - 40 * s, y - 75 * s), (x + 40 * s, y - 75 * s)], shade((196, 104, 70), 0.7), 5)
    rnd = random.Random(int(x))
    for i in range(9):
        a = math.radians(-160 + i * 17 + rnd.uniform(-6, 6))
        L = (110 + rnd.uniform(-20, 30)) * s
        tx, ty = x + math.cos(a) * L, y - 90 * s + math.sin(a) * L
        mx, my = x + math.cos(a) * L * 0.5, y - 90 * s + math.sin(a) * L * 0.5
        nx, ny = -math.sin(a) * 18 * s, math.cos(a) * 18 * s
        p.poly([(x, y - 90 * s), (mx + nx, my + ny), (tx, ty), (mx - nx, my - ny)],
               (72, 150, 84) if i % 2 else (58, 128, 72), INK, 3)


def _tiles(p, y0, c1, c2, vanish=(960, -400)):
    p.rect(0, y0, 1920, 1080, c1, None)
    rows = [y0, y0 + 40, y0 + 95, y0 + 165, y0 + 250, y0 + 350]
    for i, y in enumerate(rows):
        p.line([(0, y), (1920, y)], c2, 3)
    vx, vy = vanish
    for x in range(-2400, 4400, 260):
        # line from vanish point through (x, 1080)
        t0 = (y0 - vy) / (1080 - vy)
        sx = vx + (x - vx) * t0
        p.line([(sx, y0), (x, 1080)], c2, 3)


def set_ruang_tamu(p):
    wall = (240, 218, 182)
    p.rect(0, 0, 1920, 760, wall, None)
    # original wallpaper: soft lattice of small rhombi + dots
    mot = shade(wall, 0.93)
    for y in range(20, 700, 70):
        for x in range(0, 1960, 70):
            ox = 35 if (y // 70) % 2 else 0
            cx, cy = x + ox, y
            p.poly([(cx, cy - 14), (cx + 10, cy), (cx, cy + 14), (cx - 10, cy)], mot, None)
    # ceiling cornice
    p.rect(0, 0, 1920, 34, (214, 176, 130), INK, 4)
    # wainscot
    p.rect(0, 640, 1920, 760, (176, 112, 72), INK, 4)
    for x in range(0, 1920, 120):
        p.rect(x + 14, 656, x + 106, 744, (190, 126, 84), shade((176, 112, 72), 0.7), 3, 8)
    _tiles(p, 760, (234, 226, 210), (204, 192, 174))
    # window
    p.rect(1020, 150, 1400, 470, (176, 216, 236), INK, 6)
    p.rect(1020, 300, 1400, 470, (150, 200, 150), None)  # garden view
    for i in range(5):
        p.ell(1060 + i * 80, 320, 60, 40, (110, 170, 110) if i % 2 else (96, 156, 100), None)
    p.rect(1020, 150, 1400, 470, None, INK, 6)
    p.line([(1210, 150), (1210, 470)], (250, 248, 240), 12)
    p.line([(1020, 310), (1400, 310)], (250, 248, 240), 12)
    p.rect(1000, 130, 1420, 150, (150, 96, 60), INK, 4)
    for side, x0 in ((-1, 960), (1, 1360)):
        p.poly([(x0, 140), (x0 + 100, 140), (x0 + 80 + side * 10, 520), (x0 + 10, 520)], (210, 86, 80), INK, 4)
        for k in range(3):
            p.line([(x0 + 25 + k * 25, 150), (x0 + 22 + k * 22, 510)], (180, 66, 62), 3)
    # family photo frame + clock (abstract silhouettes)
    p.rect(300, 170, 560, 360, (120, 76, 44), INK, 5)
    p.rect(320, 190, 540, 340, (230, 206, 160), None)
    for i, (cx, r, col) in enumerate(((370, 30, (196, 138, 96)), (430, 26, (214, 160, 118)), (495, 22, (208, 156, 112)))):
        p.ell(cx, 250, r, r, col, INK, 3)
        p.poly([(cx - r - 10, 340), (cx - r + 4, 285), (cx + r - 4, 285), (cx + r + 10, 340)],
               [(156, 84, 44), (36, 140, 142), (246, 190, 44)][i], INK, 3)
    p.ell(740, 230, 62, 62, (250, 246, 236), INK, 6)
    p.line([(740, 230), (740, 190)], INK, 6)
    p.line([(740, 230), (770, 244)], INK, 6)
    for a in range(12):
        t = math.radians(a * 30)
        p.ell(740 + math.cos(t) * 48, 230 + math.sin(t) * 48, 3, 3, INK, None)
    # door on the right
    p.rect(1600, 170, 1860, 770, (150, 96, 60), INK, 6)
    p.rect(1630, 200, 1830, 770, (186, 124, 80), INK, 4)
    p.rect(1660, 240, 1800, 460, (198, 138, 92), shade((186, 124, 80), 0.7), 3, 6)
    p.rect(1660, 500, 1800, 730, (198, 138, 92), shade((186, 124, 80), 0.7), 3, 6)
    p.ell(1650, 500, 10, 10, (240, 200, 90), INK, 3)
    _plant(p, 1520, 770, 0.9)
    # sofa (original: teal-blue three-seater)
    sc = (76, 128, 150)
    p.rect(250, 600, 1010, 860, shade(sc, 0.92), INK, 6, 40)  # back
    for i in range(3):
        p.rect(290 + i * 240, 630, 500 + i * 240, 840, sc, INK, 4, 28)  # back cushions
    p.rect(230, 820, 1030, 930, shade(sc, 1.08), INK, 6, 24)  # seat
    p.line([(497, 826), (497, 926)], shade(sc, 0.8), 4)
    p.line([(763, 826), (763, 926)], shade(sc, 0.8), 4)
    p.rect(200, 720, 300, 960, shade(sc, 0.85), INK, 6, 34)  # arms
    p.rect(960, 720, 1060, 960, shade(sc, 0.85), INK, 6, 34)
    p.rect(230, 930, 1030, 975, shade(sc, 0.7), INK, 5, 10)
    for x in (260, 1000):
        p.rect(x - 12, 975, x + 12, 1000, (90, 60, 40), INK, 3)
    p.ell(400, 700, 70, 50, (240, 200, 90), INK, 4)  # throw pillow
    p.ell(400, 700, 30, 20, (226, 170, 70), None)
    # side table w/ toples krupuk
    p.rect(1090, 840, 1250, 860, (150, 96, 60), INK, 5)
    p.rect(1105, 860, 1125, 990, (130, 82, 52), INK, 4)
    p.rect(1215, 860, 1235, 990, (130, 82, 52), INK, 4)
    p.rect(1120, 760, 1220, 842, (220, 236, 240), INK, 4, 14)
    for i in range(6):
        p.ell(1140 + (i % 3) * 30, 790 + (i // 3) * 26, 16, 10, (244, 226, 170), INK, 2)
    p.rect(1112, 748, 1228, 768, (220, 60, 60), INK, 4, 6)


def set_warung(p):
    p.vgrad(0, 600, (150, 206, 240), (214, 236, 246))
    # clouds
    for cx, cy, s in ((260, 120, 1.0), (980, 80, 0.8), (1640, 150, 1.1)):
        for dx, dy, r in ((-60, 10, 45), (0, -15, 60), (60, 10, 48), (0, 20, 50)):
            p.ell(cx + dx * s, cy + dy * s, r * s, r * 0.8 * s, (255, 255, 255), None)
    # far rooftops
    for i, x in enumerate(range(-60, 1960, 240)):
        h = 330 + (i * 37 % 80)
        p.rect(x, h, x + 230, 640, (226, 214, 196) if i % 2 else (210, 200, 186), INK, 3)
        p.poly([(x - 20, h), (x + 115, h - 90), (x + 250, h)], (196, 96, 70) if i % 2 else (176, 84, 62), INK, 3)
    # utility pole + wires
    p.rect(120, 40, 145, 820, (150, 150, 150), INK, 4)
    p.rect(80, 90, 185, 104, (150, 150, 150), INK, 3)
    for y0 in (95, 120):
        p.line([(0, y0 + 30), (132, y0), (700, y0 + 60), (1920, y0 + 10)], (50, 50, 50), 3)
    # left: neighbour fence + tree
    p.rect(0, 560, 520, 820, (232, 232, 224), INK, 4)
    for x in range(20, 520, 60):
        p.rect(x, 600, x + 34, 800, (200, 204, 200), INK, 3)
    p.rect(360, 300, 400, 820, (130, 90, 60), INK, 4)
    for dx, dy, r in ((-90, 0, 120), (60, -60, 130), (130, 40, 110), (0, -130, 110), (-40, 60, 100)):
        p.ell(380 + dx, 290 + dy, r, r * 0.85, (84, 158, 88), INK, 4)
    # warung building
    wc = (246, 236, 206)
    p.rect(560, 250, 1880, 830, wc, INK, 6)
    p.rect(560, 250, 1880, 300, (200, 160, 110), INK, 5)
    # sign board
    p.rect(820, 120, 1620, 250, (40, 120, 170), INK, 7, 18)
    p.text(1220, 172, "WARUNG BU NINGSIH", 72, (255, 236, 120), stroke=4)
    p.text(1220, 226, "Sembako • Kopi • Gorengan", 30, (255, 255, 255), font=FONT_BOLD)
    # awning stripes
    aw0, aw1 = 300, 410
    for i, x in enumerate(range(600, 1860, 70)):
        p.poly([(x, aw0), (x + 70, aw0), (x + 80, aw1), (x + 10, aw1)],
               (40, 120, 170) if i % 2 else (250, 250, 246), INK, 3)
    for x in range(610, 1880, 70):
        p.ell(x + 35, aw1, 36, 20, (40, 120, 170) if ((x - 610) // 70) % 2 else (250, 250, 246), INK, 3)
    # shelves window with snacks
    p.rect(640, 450, 1800, 700, (150, 102, 66), INK, 6)
    p.rect(660, 470, 1780, 690, (90, 64, 46), None)
    rnd = random.Random(7)
    cols = [(230, 64, 60), (250, 200, 60), (70, 160, 220), (120, 190, 90), (240, 140, 50), (200, 90, 170)]
    for row, y in enumerate((480, 560)):
        p.rect(660, y + 66, 1780, y + 76, (176, 120, 78), INK, 3)
        for x in range(670, 1770, 46):
            c = cols[rnd.randrange(len(cols))]
            h = rnd.randrange(40, 62)
            p.rect(x, y + 66 - h, x + 38, y + 66, c, INK, 3, 5)
            p.line([(x + 8, y + 66 - h + 12), (x + 30, y + 66 - h + 12)], (255, 255, 255), 3)
    # hanging sachet strips at the awning edge
    for x in range(660, 1800, 190):
        p.line([(x + 20, 412), (x + 20, 430)], INK, 3)
        for k in range(3):
            c = cols[(x // 190 + k) % len(cols)]
            p.rect(x + 2, 430 + k * 22, x + 38, 450 + k * 22, c, INK, 2, 3)
    # counter
    p.rect(600, 690, 1860, 840, (196, 140, 92), INK, 6)
    p.rect(600, 690, 1860, 712, (226, 176, 120), INK, 5)
    for x in range(640, 1840, 180):
        p.rect(x, 730, x + 150, 820, (180, 126, 82), shade((196, 140, 92), 0.7), 3, 8)
    # jars on counter
    for i, x in enumerate((720, 830, 1640, 1750)):
        p.rect(x - 40, 610, x + 40, 694, (220, 236, 240), INK, 4, 14)
        p.ell(x, 650, 28, 18, [(244, 226, 170), (210, 120, 70), (240, 200, 90), (200, 80, 80)][i], None)
        p.rect(x - 44, 598, x + 44, 616, (220, 60, 60), INK, 4, 6)
    # ground: paving + gutter
    p.rect(0, 820, 1920, 1080, (200, 196, 188), None)
    for y in (860, 920, 1000):
        p.line([(0, y), (1920, y)], (180, 176, 168), 3)
    for x in range(0, 1960, 140):
        p.line([(x, 820), (x - 60, 1080)], (180, 176, 168), 3)
    p.rect(0, 812, 1920, 830, (150, 146, 140), INK, 4)
    # bench in front of the warung
    p.rect(1300, 880, 1700, 905, (150, 96, 60), INK, 4)
    for x in (1320, 1660):
        p.rect(x, 905, x + 20, 980, (130, 82, 52), INK, 4)


def set_kamar(p):
    wall = (176, 204, 220)
    p.rect(0, 0, 1920, 780, wall, None)
    for x in range(0, 1920, 90):
        p.line([(x, 0), (x, 780)], shade(wall, 0.96), 18)
    # wooden floor
    p.rect(0, 780, 1920, 1080, (196, 146, 98), None)
    for y in (820, 880, 960, 1050):
        p.line([(0, y), (1920, y)], (170, 122, 80), 4)
    for i, y in enumerate((780, 820, 880, 960)):
        for x in range(-100 + (i % 2) * 150, 1920, 300):
            p.line([(x, y), (x, y + (40, 60, 80, 90)[i])], (170, 122, 80), 4)
    p.rect(0, 770, 1920, 790, (240, 240, 236), INK, 4)
    # posters (original)
    p.rect(160, 140, 440, 520, (36, 40, 64), INK, 6)
    p.text(300, 230, "BAYU", 86, (255, 214, 70), stroke=4)
    p.text(300, 320, "VLOG", 86, (255, 255, 255), stroke=4)
    p.poly([(300, 360), (380, 470), (220, 470)], (255, 110, 90), INK, 5)
    p.text(300, 495, "MENUJU 1 JUTA", 28, (200, 220, 255), font=FONT_BOLD)
    p.rect(500, 200, 720, 420, (250, 220, 120), INK, 6)
    p.ell(610, 300, 70, 70, (240, 120, 60), INK, 5)
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        r = 52 if i % 2 == 0 else 22
        pts.append((610 + math.cos(a) * r, 300 + math.sin(a) * r))
    p.poly(pts, (255, 255, 255), INK, 4)
    p.text(610, 395, "SEMANGAT!", 30, INK, font=FONT_BOLD)
    # window
    p.rect(1380, 140, 1760, 470, (120, 170, 220), INK, 6)
    for dx, dy, r in ((1480, 260, 50), (1560, 240, 60), (1650, 270, 45)):
        p.ell(dx, dy, r, r * 0.7, (255, 255, 255), None)
    p.line([(1570, 140), (1570, 470)], (250, 250, 246), 12)
    p.rect(1360, 470, 1780, 492, (240, 240, 236), INK, 4)
    # bed
    p.rect(1240, 640, 1920, 860, (240, 240, 236), INK, 6, 20)
    p.rect(1240, 600, 1920, 700, (230, 120, 120), INK, 6, 30)
    p.rect(1300, 590, 1500, 660, (250, 250, 250), INK, 5, 30)
    p.rect(1220, 540, 1260, 880, (150, 100, 70), INK, 5, 8)
    # desk w/ laptop
    p.rect(40, 640, 560, 670, (150, 100, 70), INK, 5)
    p.rect(60, 670, 90, 900, (130, 84, 56), INK, 4)
    p.rect(510, 670, 540, 900, (130, 84, 56), INK, 4)
    p.poly([(330, 640), (530, 640), (515, 540), (345, 540)], (90, 96, 110), INK, 5)
    p.rect(300, 632, 560, 644, (120, 126, 140), INK, 4)
    p.ell(430, 588, 14, 14, (240, 240, 240), None)
    # ring light
    p.line([(980, 990), (1000, 420)], (60, 60, 64), 10)
    p.line([(940, 1000), (1000, 940), (1060, 1000)], (60, 60, 64), 10)
    p.ell(1000, 360, 90, 90, None, (60, 60, 64), 14)
    p.ell(1000, 360, 80, 80, None, (255, 250, 230), 12)
    p.ell(1000, 360, 30, 30, None, (60, 60, 64), 6)


def set_jalan(p):
    p.vgrad(0, 640, (134, 196, 236), (220, 238, 246))
    for cx, cy, s in ((300, 140, 1.1), (1500, 110, 0.9)):
        for dx, dy, r in ((-60, 10, 45), (0, -15, 60), (60, 10, 48), (0, 20, 50)):
            p.ell(cx + dx * s, cy + dy * s, r * s, r * 0.8 * s, (255, 255, 255), None)
    # houses left and right
    houses = [(-40, 340, (244, 210, 160), (196, 90, 64)), (360, 380, (210, 230, 210), (170, 76, 60)),
              (1260, 360, (230, 214, 240), (186, 86, 66)), (1620, 330, (250, 236, 190), (164, 80, 58))]
    for x, top, wc, rc in houses:
        p.rect(x, top, x + 340, 820, wc, INK, 5)
        p.poly([(x - 30, top), (x + 170, top - 120), (x + 370, top)], rc, INK, 5)
        p.rect(x + 40, top + 90, x + 150, top + 230, (140, 190, 220), INK, 5)
        p.line([(x + 95, top + 90), (x + 95, top + 230)], (250, 250, 246), 6)
        p.rect(x + 200, top + 160, x + 300, 820, (170, 110, 70), INK, 5)
        p.ell(x + 215, top + 330, 6, 6, (240, 200, 90), INK, 2)
    # gapura (red-white gate) with original sign
    gx0, gx1 = 760, 1160
    for x in (gx0, gx1 - 70):
        p.rect(x, 300, x + 70, 840, (250, 250, 246), INK, 6)
        for y in range(330, 820, 80):
            p.rect(x, y, x + 70, y + 40, (220, 50, 50), INK, 3)
    p.rect(gx0 - 50, 200, gx1 + 50, 320, (220, 50, 50), INK, 7, 14)
    p.text((gx0 + gx1) / 2, 262, "GANG KENARI", 74, (255, 255, 255), stroke=5)
    p.poly([(gx0 - 60, 200), ((gx0 + gx1) / 2, 130), (gx1 + 60, 200)], (250, 250, 246), INK, 6)
    # road
    p.rect(0, 820, 1920, 1080, (120, 120, 126), None)
    p.rect(0, 810, 1920, 840, (200, 196, 188), INK, 4)
    for x in range(40, 1920, 260):
        p.rect(x, 960, x + 140, 976, (240, 240, 230), None)
    _plant(p, 300, 840, 0.8)
    _plant(p, 1660, 840, 0.8)


METER_XY = (600, 470)  # world position of the prepaid electricity meter (used by the "meter" fx)


def _door(p, x0, x1, y0, y1, col, num=None):
    p.rect(x0 - 14, y0 - 14, x1 + 14, y1, (236, 230, 214), INK, 5)  # frame
    p.rect(x0, y0, x1, y1, col, INK, 5)
    for yy in (y0 + 40, y0 + (y1 - y0) * 0.55):
        p.rect(x0 + 22, yy, x1 - 22, yy + (y1 - y0) * 0.3 - 30, shade(col, 0.9), shade(col, 0.7), 3, 6)
    p.ell(x1 - 26, (y0 + y1) / 2 + 20, 9, 9, (230, 196, 90), INK, 3)
    if num is not None:
        cx = (x0 + x1) / 2
        p.rect(cx - 30, y0 - 70, cx + 30, y0 - 22, (250, 250, 244), INK, 4, 8)
        p.text(cx, y0 - 46, str(num), 36, (60, 60, 60), font=FONT_BOLD)


def _window(p, x0, y0, x1, y1, curtain=(214, 120, 96)):
    p.rect(x0 - 12, y0 - 12, x1 + 12, y1 + 16, (236, 230, 214), INK, 5)
    p.rect(x0, y0, x1, y1, (170, 214, 236), INK, 5)
    p.line([((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1)], INK, 4)
    p.line([(x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)], INK, 4)
    w = (x1 - x0) * 0.32
    p.poly([(x0, y0), (x0 + w, y0), (x0 + w * 0.55, y1), (x0, y1)], curtain, INK, 3)
    p.poly([(x1, y0), (x1 - w, y0), (x1 - w * 0.55, y1), (x1, y1)], curtain, INK, 3)


def set_kos_teras(p):
    """Front terrace of Kos Darmi: three tenant doors, prepaid meter, bird cage, bench."""
    wall, dado = (196, 226, 210), (150, 190, 172)
    p.rect(0, 0, 1920, 840, wall, None)
    # subtle wall texture
    rnd = random.Random(3)
    for _ in range(140):
        x, y = rnd.uniform(0, 1920), rnd.uniform(150, 620)
        p.ell(x, y, rnd.uniform(6, 18), rnd.uniform(3, 8), shade(wall, 0.97), None)
    p.rect(0, 640, 1920, 840, dado, INK, 4)
    for x in range(0, 1920, 120):
        p.line([(x, 640), (x, 840)], shade(dado, 0.88), 3)
    p.line([(0, 700), (1920, 700)], shade(dado, 0.88), 3)
    # terrace roof underside + fascia
    p.rect(0, 0, 1920, 120, (150, 102, 66), INK, 5)
    for x in range(0, 1960, 96):
        p.line([(x, 0), (x, 112)], (128, 86, 56), 4)
    p.rect(0, 104, 1920, 132, (196, 96, 70), INK, 5)
    # hanging lamp
    p.line([(1000, 132), (1000, 175)], INK, 4)
    p.poly([(970, 175), (1030, 175), (1046, 205), (954, 205)], (240, 240, 230), INK, 4)
    p.ell(1000, 212, 14, 11, (255, 236, 160), INK, 3)
    # sign
    p.rect(150, 180, 560, 300, (250, 244, 226), INK, 6, 14)
    p.text(355, 228, "KOS DARMI", 58, (190, 50, 60), stroke=3)
    p.text(355, 276, "Putra • Putri • Bulanan", 24, (70, 60, 60), font=FONT_BOLD)
    # doors 1..3 and windows
    _door(p, 250, 420, 380, 830, (150, 96, 64), 1)
    _door(p, 820, 990, 380, 830, (128, 84, 58), 2)
    _door(p, 1180, 1350, 380, 830, (150, 96, 64), 3)
    _window(p, 1440, 400, 1640, 600)
    # calendar with the due date circled
    p.rect(1050, 330, 1130, 440, (250, 250, 246), INK, 4, 4)
    p.rect(1050, 330, 1130, 356, (210, 60, 60), INK, 4, 4)
    for r in range(4):
        for c in range(4):
            p.rect(1058 + c * 18, 364 + r * 18, 1070 + c * 18, 374 + r * 18, (200, 200, 196), None)
    p.ell(1094, 387, 14, 11, None, (220, 40, 40), 4)
    # prepaid electricity meter (token)
    mx, my = METER_XY
    p.line([(mx, 132), (mx, my - 62)], (40, 40, 40), 5)
    p.rect(mx - 40, my - 62, mx + 40, my + 62, (226, 228, 230), INK, 5, 10)
    p.rect(mx - 28, my - 46, mx + 28, my - 14, (120, 170, 120), INK, 3, 4)
    p.text(mx, my - 30, "0,4", 22, (30, 60, 30), font=FONT_BOLD)
    for r in range(4):
        for c in range(3):
            p.rect(mx - 26 + c * 19, my - 4 + r * 14, mx - 12 + c * 19, my + 6 + r * 14, (90, 96, 104), None)
    p.ell(mx + 26, my - 54, 4, 4, (90, 200, 90), None)
    # shoe rack + sandals by door 1
    p.rect(470, 770, 640, 830, (130, 90, 60), INK, 4)
    p.line([(470, 800), (640, 800)], INK, 3)
    for i, c in enumerate(((60, 120, 200), (220, 80, 60), (60, 60, 60))):
        p.ell(500 + i * 52, 790, 20, 7, c, INK, 2)
    # potted plants
    _plant(p, 90, 840, 0.9)
    _plant(p, 1080, 840, 0.75)
    # bird cage hanging from the eave (Si Jambul)
    cx_, cy_ = 1700, 270
    p.line([(cx_, 132), (cx_, cy_ - 90)], INK, 4)
    p.ell(cx_, cy_ - 90, 14, 14, None, INK, 4)
    p.poly([(cx_ - 70, cy_ - 30), (cx_, cy_ - 80), (cx_ + 70, cy_ - 30)], (200, 160, 96), INK, 4)
    p.rect(cx_ - 70, cy_ - 30, cx_ + 70, cy_ + 70, None, (170, 120, 60), 4)
    for x in range(int(cx_ - 56), int(cx_ + 70), 14):
        p.line([(x, cy_ - 30), (x, cy_ + 70)], (176, 128, 70), 3)
    p.rect(cx_ - 80, cy_ + 66, cx_ + 80, cy_ + 82, (160, 110, 60), INK, 4)
    # the bird
    p.ell(cx_ - 4, cy_ + 34, 22, 17, (188, 174, 156), INK, 3)
    p.ell(cx_ + 16, cy_ + 16, 12, 11, (196, 184, 168), INK, 3)
    p.ell(cx_ + 19, cy_ + 13, 2.5, 2.5, INK, None)
    p.poly([(cx_ + 27, cy_ + 16), (cx_ + 37, cy_ + 19), (cx_ + 27, cy_ + 22)], (60, 56, 56), INK, 2)
    p.line([(cx_ - 24, cy_ + 40), (cx_ - 44, cy_ + 50)], (150, 136, 120), 6)
    # terrace floor tiles + step edge
    _tiles(p, 840, (214, 196, 170), (190, 170, 146))
    p.rect(0, 832, 1920, 848, (170, 150, 126), INK, 4)
    # wooden bench (bale) for Pak Karto: seat top matches the seated hip height
    p.rect(1505, 842, 1810, 868, (150, 98, 60), INK, 5, 6)
    p.rect(1505, 866, 1810, 878, (120, 78, 48), INK, 3)
    for x in (1525, 1770):
        p.rect(x, 878, x + 22, 990, (124, 80, 50), INK, 4)
    p.ell(1658, 995, 170, 14, (180, 160, 136), None)


def set_gudang(p):
    """Back storeroom of Kos Darmi at night: bare bulb, shelves of junk, old bike, gas tank,
    and Pak Karto's secret chest freezer (glowing, humming)."""
    wall = (128, 120, 132)
    p.rect(0, 0, 1920, 860, wall, None)
    rnd = random.Random(7)
    for _ in range(90):  # rough plaster patches + cracks
        x, y = rnd.uniform(0, 1920), rnd.uniform(60, 760)
        p.ell(x, y, rnd.uniform(10, 40), rnd.uniform(5, 16), shade(wall, rnd.uniform(0.9, 0.97)), None)
    p.line([(1320, 120), (1350, 190), (1335, 240), (1370, 300)], shade(wall, 0.7), 3)
    p.line([(260, 520), (300, 560), (290, 610)], shade(wall, 0.7), 3)
    # ceiling beam + bare bulb on a cord
    p.rect(0, 0, 1920, 60, (88, 70, 60), INK, 5)
    p.line([(960, 60), (960, 190)], INK, 4)
    p.rect(948, 186, 972, 204, (90, 90, 96), INK, 3)
    p.ell(960, 222, 22, 26, (255, 238, 170), INK, 3)
    # entrance door (left), ajar
    p.rect(110, 330, 330, 862, (70, 56, 50), INK, 6)
    p.poly([(130, 350), (300, 380), (300, 842), (130, 842)], (24, 22, 30), None)
    p.poly([(300, 350), (380, 330), (380, 870), (300, 842)], (132, 94, 64), INK, 5)
    p.ell(362, 610, 8, 8, (210, 180, 90), INK, 3)
    # wooden shelves with junk (left/centre)
    for y in (420, 560, 700):
        p.rect(460, y, 900, y + 18, (150, 106, 66), INK, 4)
    for x in (470, 880):
        p.rect(x, 380, x + 16, 860, (130, 90, 56), INK, 4)
    p.rect(490, 350, 600, 420, (198, 150, 96), INK, 4)          # cardboard boxes
    p.line([(490, 380), (600, 380)], (230, 200, 140), 6)
    p.rect(620, 370, 700, 420, (176, 130, 84), INK, 4)
    for i, c in enumerate(((210, 70, 60), (70, 120, 190), (230, 200, 80))):   # paint cans
        p.rect(500 + i * 70, 500, 555 + i * 70, 560, c, INK, 4)
        p.ell(527 + i * 70, 500, 27, 7, shade(c, 1.15), INK, 3)
    p.rect(720, 490, 860, 560, (96, 140, 110), INK, 4)          # tool box
    p.rect(760, 476, 820, 492, (60, 60, 64), INK, 3)
    p.ell(560, 690, 45, 12, (80, 80, 86), INK, 3)                # old fan base
    p.line([(560, 690), (560, 620)], INK, 5)
    p.ell(560, 600, 52, 52, (200, 210, 220), INK, 4)
    p.ell(560, 600, 12, 12, (90, 96, 104), INK, 3)
    p.rect(700, 630, 860, 700, (190, 176, 150), INK, 4)          # stacked newspapers
    p.line([(700, 655), (860, 655)], (150, 140, 120), 3)
    # gas tank (melon green 3 kg)
    p.ell(1020, 790, 52, 70, (120, 180, 70), INK, 4)
    p.rect(1000, 700, 1040, 728, (110, 160, 64), INK, 3)
    # chest freezer (Pak Karto's secret)
    fx0, fx1, ft = 1090, 1460, 690
    p.rect(fx0, ft, fx1, 862, (236, 240, 242), INK, 6, 10)
    p.rect(fx0 + 10, ft + 30, fx1 - 10, ft + 42, (200, 206, 210), None)
    p.rect(fx1 - 90, ft + 70, fx1 - 30, ft + 92, (80, 200, 120), INK, 3, 4)
    p.text(fx1 - 60, ft + 81, "-18", 16, (20, 60, 30), font=FONT_BOLD)
    p.rect(fx0 + 30, ft + 120, fx0 + 190, ft + 150, (60, 120, 200), INK, 3, 6)
    p.text(fx0 + 110, ft + 135, "ES LILIN", 20, (255, 255, 255), font=FONT_BOLD)
    # open lid leaning back + cold glow
    p.poly([(fx0 + 6, ft), (fx1 - 6, ft), (fx1 - 20, ft - 150), (fx0 + 20, ft - 150)], (226, 232, 236), INK, 5)
    p.poly([(fx0 + 30, ft - 12), (fx1 - 30, ft - 12), (fx1 - 40, ft - 130), (fx0 + 40, ft - 130)], (200, 230, 246), None)
    rnd = random.Random(11)
    for i in range(16):  # es lilin sticking out of the freezer
        x = fx0 + 30 + i * 21 + rnd.uniform(-4, 4)
        c = ((240, 120, 160), (120, 200, 120), (250, 200, 80), (190, 140, 90))[i % 4]
        p.rect(x, ft - 28 - rnd.uniform(0, 14), x + 14, ft + 6, c, INK, 2, 4)
    # power strip + cable snaking from the kos wiring (the culprit)
    p.line([(1460, 820), (1560, 830), (1600, 600), (1640, 300), (1700, 60)], (30, 30, 34), 6)
    p.rect(1548, 818, 1620, 842, (240, 240, 240), INK, 3, 4)
    # old bicycle leaning on the right wall
    bx = 1760
    p.ell(bx - 70, 790, 62, 62, None, INK, 7)
    p.ell(bx + 90, 790, 62, 62, None, INK, 7)
    p.line([(bx - 70, 790), (bx, 720), (bx + 90, 790), (bx + 20, 790), (bx - 70, 790)], (180, 50, 50), 7)
    p.line([(bx, 720), (bx + 20, 790)], (180, 50, 50), 7)
    p.line([(bx + 70, 700), (bx + 90, 790)], (180, 50, 50), 7)
    p.line([(bx + 55, 700), (bx + 100, 690)], INK, 6)
    p.rect(bx - 20, 706, bx + 20, 716, (40, 40, 40), INK, 3)
    # concrete floor
    p.rect(0, 860, 1920, 1080, (150, 142, 136), None)
    p.line([(0, 860), (1920, 860)], INK, 5)
    for x in range(-600, 2600, 340):
        p.line([(960 + (x - 960) * 0.25, 860), (x, 1080)], (136, 128, 122), 3)
    p.line([(0, 950), (1920, 950)], (136, 128, 122), 3)
    p.ell(1275, 900, 230, 16, (130, 124, 120), None)


SETS = {"ruang_tamu": set_ruang_tamu, "warung": set_warung, "kamar": set_kamar, "jalan": set_jalan,
        "kos_teras": set_kos_teras, "gudang": set_gudang}


@lru_cache(maxsize=24)
def plate(name, scale=3.0, night=False):
    p = P(scale)
    p.night = night
    SETS[name](p)
    return p.im


if __name__ == "__main__":
    import sys
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp")
    for n in SETS:
        plate(n, 1.0).save(out / f"set_{n}.png")
