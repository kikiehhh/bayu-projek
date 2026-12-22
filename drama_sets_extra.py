"""Extra original sets for the automated "Bayu Vlog / Kos Bu Darmi" episodes.
Same flat-vector style as drama_sets.py (1920x1080 world units, floor line ~860, feet at y=1000)."""
from __future__ import annotations

import math
import random

from drama_sets import INK, SETS, _door, _plant, _tiles, _window, shade


def _sky(p, top=(150, 206, 240), bot=(222, 240, 250), y1=700):
    p.vgrad(0, y1, top, bot)


def _cloud(p, x, y, s=1.0):
    for dx, dy, r in ((0, 0, 46), (50, 8, 38), (-50, 10, 36), (22, -26, 34)):
        p.ell(x + dx * s, y + dy * s, r * s, r * 0.8 * s, (255, 255, 255), None)


def set_dapur_kos(p):
    """Shared kitchen of Kos Darmi: tiled wall, stove, rice cooker, sink, fridge, piket schedule."""
    p.rect(0, 0, 1920, 860, (236, 226, 200), None)
    for y in range(380, 860, 60):  # tile band behind the counter
        p.line([(0, y), (1920, y)], (210, 200, 176), 3)
    for x in range(0, 1920, 60):
        p.line([(x, 380), (x, 860)], (210, 200, 176), 3)
    p.rect(0, 360, 1920, 380, (190, 120, 80), INK, 4)
    _window(p, 760, 120, 1100, 330, curtain=(120, 170, 120))
    # counter
    p.rect(120, 600, 1180, 860, (176, 120, 78), INK, 5)
    p.rect(100, 580, 1200, 610, (220, 214, 204), INK, 5)
    for x in (380, 660, 940):
        p.line([(x, 620), (x, 850)], shade((176, 120, 78), 0.75), 4)
        p.ell(x - 30, 730, 7, 7, (90, 70, 50), INK, 2)
    # stove + pan
    p.rect(180, 548, 470, 582, (60, 60, 66), INK, 4)
    for cx in (250, 400):
        p.ell(cx, 548, 48, 10, (40, 40, 44), INK, 3)
    p.ell(400, 532, 62, 16, (70, 70, 76), INK, 4)
    p.line([(462, 530), (560, 520)], INK, 9)
    # gas hose + tank under counter
    p.ell(300, 790, 50, 60, (110, 170, 80), INK, 4)
    p.rect(285, 720, 315, 736, (200, 60, 50), INK, 3)
    # rice cooker
    p.ell(600, 548, 62, 40, (250, 250, 246), INK, 4)
    p.rect(538, 510, 662, 552, (250, 250, 246), None)
    p.ell(600, 510, 62, 18, (240, 140, 160), INK, 4)
    p.rect(590, 534, 610, 546, (240, 80, 80), INK, 2)
    # sink with tap
    p.rect(820, 560, 1060, 584, (200, 206, 212), INK, 4)
    p.line([(940, 560), (940, 500), (980, 500), (980, 520)], (170, 176, 184), 8)
    # shelves with jars
    p.rect(160, 220, 640, 238, (150, 100, 64), INK, 4)
    for i, c in enumerate(((230, 180, 60), (200, 80, 60), (120, 170, 90), (240, 240, 230), (170, 110, 70))):
        x = 190 + i * 92
        p.rect(x, 160, x + 62, 220, c, INK, 4)
        p.rect(x - 4, 150, x + 66, 166, shade(c, 0.7), INK, 3)
    # wall clock + piket schedule
    p.ell(1300, 170, 56, 56, (250, 250, 246), INK, 5)
    p.line([(1300, 170), (1300, 132)], INK, 5)
    p.line([(1300, 170), (1328, 186)], INK, 5)
    p.rect(1240, 300, 1440, 520, (252, 250, 236), INK, 4)
    p.text(1340, 330, "JADWAL PIKET", 26, (200, 50, 50))
    for i, n in enumerate(("SENIN: DEWI", "SELASA: BAYU", "RABU: BAYU?", "KAMIS: ...")):
        p.text(1340, 372 + i * 38, n, 22, (60, 50, 50))
    # fridge (right)
    p.rect(1560, 260, 1820, 862, (220, 228, 232), INK, 6)
    p.line([(1560, 470), (1820, 470)], INK, 4)
    p.rect(1580, 330, 1596, 430, (170, 176, 184), INK, 3)
    p.rect(1580, 520, 1596, 660, (170, 176, 184), INK, 3)
    for i, c in enumerate(((240, 90, 90), (90, 160, 230), (250, 210, 70))):
        p.ell(1650 + i * 50, 560 + (i % 2) * 40, 14, 14, c, INK, 3)  # magnets
    p.rect(1660, 600, 1760, 700, (255, 250, 190), INK, 3)  # note
    p.text(1710, 650, "JANGAN DIAMBIL!", 13, (200, 50, 50))
    _tiles(p, 860, (196, 200, 196), (166, 170, 166))


def set_kamar_bayu(p):
    """Bayu's small kos room set up as a vlog studio: ring light, desk + laptop, floor mattress."""
    wall = (96, 132, 170)
    p.rect(0, 0, 1920, 860, wall, None)
    for x in range(0, 1920, 120):
        p.line([(x, 0), (x, 860)], shade(wall, 0.94), 6)
    # neon-style sign (original)
    p.rect(160, 120, 640, 300, (40, 36, 60), INK, 6, r=24)
    p.text(400, 185, "BAYU", 84, (255, 214, 70), stroke=3, sc=(255, 120, 60))
    p.text(400, 258, "VLOG", 60, (120, 230, 255), stroke=2, sc=(40, 120, 200))
    # posters
    p.rect(720, 140, 900, 380, (240, 120, 90), INK, 5)
    p.ell(810, 230, 52, 52, (255, 220, 120), INK, 4)
    p.text(810, 340, "SUKSES!", 30, (255, 255, 255), stroke=2)
    p.rect(940, 170, 1080, 330, (250, 246, 230), INK, 5)
    p.text(1010, 215, "TARGET", 22, (60, 50, 50))
    p.text(1010, 262, "1 JUTA", 30, (220, 60, 60))
    p.text(1010, 302, "SUBSCRIBER", 16, (60, 50, 50))
    # fairy lights
    pts = [(x, 60 + 26 * math.sin(x / 120)) for x in range(0, 1921, 40)]
    p.line(pts, (60, 50, 50), 3)
    for i, (x, y) in enumerate(pts[::2]):
        p.ell(x, y + 12, 9, 12, ((255, 220, 90), (255, 140, 160), (140, 220, 255))[i % 3], INK, 2)
    _window(p, 1240, 140, 1560, 440, curtain=(240, 200, 90))
    # desk with laptop
    p.rect(150, 600, 760, 628, (160, 110, 70), INK, 5)
    for x in (170, 720):
        p.rect(x, 628, x + 22, 860, (140, 96, 60), INK, 4)
    p.poly([(330, 600), (560, 600), (540, 470), (350, 470)], (60, 64, 72), INK, 4)
    p.poly([(362, 482), (528, 482), (544, 590), (346, 590)], (120, 200, 240), None)
    p.rect(600, 560, 680, 600, (250, 250, 246), INK, 3)  # mug
    p.text(640, 582, "BV", 20, (220, 60, 60))
    # ring light on tripod
    p.line([(1720, 862), (1760, 520), (1800, 862)], INK, 6)
    p.line([(1760, 520), (1760, 330)], INK, 6)
    p.ell(1760, 270, 82, 82, (255, 250, 220), INK, 6)
    p.ell(1760, 270, 56, 56, wall, INK, 5)
    p.rect(1740, 250, 1780, 300, (30, 30, 36), INK, 3)  # phone in the ring
    # floor mattress + clothes pile
    _tiles(p, 860, (180, 150, 120), (150, 122, 96))
    p.rect(1060, 820, 1520, 880, (236, 236, 244), INK, 5, r=14)
    p.rect(1080, 790, 1220, 836, (250, 200, 210), INK, 4, r=16)
    for i, c in enumerate(((246, 190, 44), (62, 86, 140), (230, 80, 80), (250, 250, 246))):
        p.ell(1600 + i * 26, 850 - i * 14, 70 - i * 8, 26, c, INK, 3)


def set_gang_kos(p):
    """The alley in front of Kos Darmi: kos gate + sign, rival 'Kos Gondo' next door, pole and cables."""
    _sky(p)
    _cloud(p, 300, 120); _cloud(p, 1500, 90, 0.8)
    # Kos Darmi wall + gate (left)
    p.rect(0, 360, 900, 860, (240, 214, 170), INK, 6)
    p.rect(0, 330, 900, 372, (170, 80, 60), INK, 5)
    p.rect(300, 520, 640, 862, (90, 100, 110), INK, 6)
    for x in range(320, 640, 40):
        p.line([(x, 530), (x, 852)], (60, 66, 74), 5)
    p.rect(250, 400, 690, 500, (250, 246, 230), INK, 5, r=12)
    p.text(470, 440, "KOS DARMI", 58, (190, 40, 50))
    p.text(470, 482, "Putra • Putri • Bulanan", 22, (70, 60, 60), font=__import__("drama_sets").FONT_BOLD)
    _window(p, 60, 430, 220, 600, curtain=(214, 120, 96))
    _window(p, 720, 430, 860, 600, curtain=(214, 120, 96))
    _plant(p, 260, 860, 0.9); _plant(p, 690, 860, 0.9)
    # rival kos (right), shinier paint
    p.rect(1080, 300, 1920, 860, (186, 226, 210), INK, 6)
    p.poly([(1060, 310), (1500, 160), (1940, 310)], (90, 110, 160), INK, 6)
    p.rect(1200, 380, 1700, 470, (255, 240, 120), INK, 5, r=12)
    p.text(1450, 410, "KOS GONDO", 50, (40, 90, 160))
    p.text(1450, 450, "WIFI GRATIS*  (*syarat & ketentuan)", 20, (70, 60, 60), font=__import__("drama_sets").FONT_BOLD)
    _door(p, 1500, 1640, 560, 862, (150, 110, 80))
    _window(p, 1180, 540, 1400, 720, curtain=(240, 200, 90))
    # pole + cables
    p.rect(980, 120, 1010, 862, (150, 150, 150), INK, 4)
    p.rect(940, 170, 1050, 186, (120, 120, 120), INK, 3)
    for y0, y1 in ((176, 230), (190, 260)):
        p.line([(0, y1), (500, y1 + 30), (995, y0)], INK, 3)
        p.line([(995, y0), (1500, y1 + 20), (1920, y1)], INK, 3)
    # road / gutter
    p.rect(0, 860, 1920, 1080, (150, 150, 156), None)
    p.rect(0, 860, 1920, 900, (120, 120, 126), INK, 4)
    for x in range(40, 1920, 240):
        p.rect(x, 990, x + 120, 1004, (240, 240, 236), None)
    # parked motorbike near the gate
    p.ell(780, 930, 40, 40, (40, 40, 44), INK, 4); p.ell(960, 930, 40, 40, (40, 40, 44), INK, 4)
    p.poly([(760, 900), (850, 860), (960, 870), (990, 920), (790, 920)], (200, 60, 60), INK, 4)
    p.line([(940, 860), (970, 820)], INK, 6)


def set_pos_ronda(p):
    """Neighbourhood night-watch hut (pos ronda) with kentongan, bench and chessboard."""
    _sky(p, (120, 170, 210), (200, 226, 240))
    _cloud(p, 1500, 140)
    # back fence + trees
    for x in range(0, 1920, 70):
        p.rect(x, 640, x + 50, 860, (196, 160, 110), INK, 3)
    p.ell(200, 420, 220, 200, (80, 150, 90), INK, 5)
    p.rect(180, 560, 220, 862, (120, 86, 60), INK, 4)
    p.ell(1760, 400, 200, 190, (70, 136, 82), INK, 5)
    p.rect(1740, 540, 1780, 862, (120, 86, 60), INK, 4)
    # the hut
    p.poly([(560, 300), (1360, 300), (1440, 420), (480, 420)], (180, 70, 60), INK, 6)
    for x in (560, 1340):
        p.rect(x, 420, x + 26, 862, (150, 106, 66), INK, 5)
    p.rect(520, 700, 1400, 740, (170, 120, 76), INK, 5)  # raised floor
    for x in (540, 1370):
        p.rect(x, 740, x + 18, 862, (140, 96, 60), INK, 4)
    p.rect(760, 340, 1160, 392, (250, 246, 230), INK, 4, r=8)
    p.text(960, 368, "POS RONDA RT 05", 34, (60, 50, 50))
    # kentongan
    p.line([(640, 430), (640, 470)], INK, 4)
    p.rect(620, 470, 660, 620, (160, 110, 60), INK, 4, r=16)
    p.line([(640, 500), (640, 590)], (60, 40, 30), 5)
    # chessboard, kettle and glasses on the hut floor
    p.rect(900, 670, 1040, 700, (250, 246, 230), INK, 3)
    for i in range(7):
        p.rect(900 + i * 20, 670, 910 + i * 20, 685, INK, None)
    p.ell(1140, 680, 32, 22, (200, 200, 206), INK, 3)
    p.rect(1200, 662, 1222, 700, (250, 240, 210), INK, 2)
    # lamp
    p.line([(960, 420), (960, 470)], INK, 3)
    p.ell(960, 490, 20, 22, (255, 238, 170), INK, 3)
    p.rect(0, 860, 1920, 1080, (170, 150, 120), None)
    p.line([(0, 860), (1920, 860)], INK, 4)
    rnd = random.Random(3)
    for _ in range(70):
        x, y = rnd.uniform(0, 1920), rnd.uniform(880, 1070)
        p.ell(x, y, rnd.uniform(4, 10), rnd.uniform(2, 5), (140, 122, 96), None)


def set_jemuran(p):
    """Kos rooftop with clotheslines, water tower and city roofs behind."""
    _sky(p, (110, 180, 236), (210, 236, 250), 760)
    _cloud(p, 400, 130); _cloud(p, 1350, 100, 1.2)
    for i, (x, w, h, c) in enumerate(((0, 300, 260, (200, 110, 90)), (280, 260, 200, (180, 160, 140)),
                                       (520, 340, 300, (150, 170, 190)), (1300, 300, 240, (210, 160, 110)),
                                       (1580, 340, 300, (170, 120, 110)))):
        p.rect(x, 760 - h, x + w, 760, c, INK, 4)
        for wx in range(x + 30, x + w - 40, 70):
            p.rect(wx, 760 - h + 40, wx + 36, 760 - h + 90, (240, 236, 200), INK, 3)
    # water tower
    p.line([(1000, 760), (1040, 520)], INK, 6); p.line([(1160, 760), (1120, 520)], INK, 6)
    p.rect(980, 380, 1180, 530, (90, 150, 210), INK, 6, r=30)
    p.ell(1080, 384, 100, 22, (120, 180, 230), INK, 5)
    # parapet
    p.rect(0, 760, 1920, 860, (200, 196, 190), INK, 5)
    # clotheslines with laundry
    for y0, xs in ((420, (100, 900)), (470, (1220, 1880))):
        x0, x1 = xs
        p.line([(x0, y0), (x1, y0 + 10)], INK, 3)
        p.rect(x0 - 10, y0, x0 + 6, 860, (160, 160, 166), INK, 3)
        p.rect(x1 - 6, y0 + 10, x1 + 10, 860, (160, 160, 166), INK, 3)
        rnd = random.Random(x0)
        x = x0 + 40
        while x < x1 - 120:
            w = rnd.choice((90, 110, 130))
            c = rnd.choice(((246, 190, 44), (230, 80, 90), (90, 160, 230), (250, 250, 246), (120, 190, 120), (200, 120, 200)))
            yy = y0 + (x - x0) / (x1 - x0) * 10
            if rnd.random() < 0.5:  # shirt
                p.poly([(x, yy), (x + w, yy), (x + w + 20, yy + 40), (x + w - 10, yy + 50), (x + w - 10, yy + 170),
                        (x + 10, yy + 170), (x + 10, yy + 50), (x - 20, yy + 40)], c, INK, 3)
            else:  # sarung / towel
                p.rect(x, yy, x + w, yy + 200, c, INK, 3)
                p.line([(x, yy + 60), (x + w, yy + 60)], shade(c, 0.75), 6)
            p.rect(x + w / 2 - 6, yy - 10, x + w / 2 + 6, yy + 12, (240, 90, 90), INK, 2)
            x += w + 40
    # floor
    p.rect(0, 860, 1920, 1080, (186, 180, 172), None)
    for x in range(0, 1920, 160):
        p.line([(x, 860), (x - 120, 1080)], (160, 154, 146), 3)
    p.rect(1580, 800, 1700, 900, (60, 140, 200), INK, 4, r=10)  # plastic bucket
    p.ell(1640, 800, 60, 12, (90, 170, 230), INK, 3)


def set_warung_kopi(p):
    """Evening roadside coffee cart (angkringan-style) with tarp roof, kettles and a long bench."""
    p.vgrad(0, 860, (70, 70, 120), (230, 150, 110))
    for x, h in ((0, 380), (260, 300), (480, 420), (1400, 340), (1650, 400)):
        p.rect(x, 860 - h, x + 240, 860, (60, 56, 80), None)
        for wx in range(x + 30, x + 200, 60):
            p.rect(wx, 860 - h + 40, wx + 26, 860 - h + 76, (255, 220, 120), None)
    # tarp roof
    p.poly([(520, 260), (1400, 260), (1460, 360), (460, 360)], (220, 80, 60), INK, 6)
    for x in range(520, 1400, 80):
        p.line([(x, 260), (x - 30, 360)], (240, 140, 110), 6)
    for x in (540, 1380):
        p.rect(x, 360, x + 20, 862, (120, 90, 60), INK, 4)
    # cart
    p.rect(600, 560, 1320, 820, (150, 104, 66), INK, 6)
    p.rect(580, 540, 1340, 572, (190, 140, 90), INK, 5)
    p.ell(700, 840, 46, 46, (60, 50, 46), INK, 5); p.ell(1220, 840, 46, 46, (60, 50, 46), INK, 5)
    # kettles + jars + snacks
    for x in (680, 790):
        p.ell(x, 510, 46, 34, (190, 190, 196), INK, 4)
        p.line([(x + 40, 500), (x + 70, 480)], INK, 6)
        p.ell(x, 478, 18, 8, INK, None)
    p.rect(880, 470, 940, 540, (240, 240, 230), INK, 3)
    p.rect(960, 470, 1020, 540, (240, 240, 230), INK, 3)
    for i in range(6):
        p.ell(1080 + i * 36, 524, 16, 12, (200, 140, 60), INK, 2)  # gorengan
    # lantern
    p.line([(960, 360), (960, 400)], INK, 3)
    p.ell(960, 420, 22, 26, (255, 230, 150), INK, 3)
    p.rect(700, 600, 1220, 680, (250, 240, 210), INK, 4, r=10)
    p.text(960, 640, "KOPI • GORENGAN • ES TEH", 40, (170, 50, 40))
    # bench
    p.rect(200, 800, 560, 826, (150, 104, 66), INK, 5)
    for x in (220, 530):
        p.rect(x, 826, x + 16, 900, (130, 90, 56), INK, 4)
    p.rect(1360, 800, 1760, 826, (150, 104, 66), INK, 5)
    for x in (1380, 1730):
        p.rect(x, 826, x + 16, 900, (130, 90, 56), INK, 4)
    p.rect(0, 860, 1920, 1080, (120, 110, 104), None)
    p.line([(0, 860), (1920, 860)], INK, 4)


EXTRA = {"dapur_kos": set_dapur_kos, "kamar_bayu": set_kamar_bayu, "gang_kos": set_gang_kos,
         "pos_ronda": set_pos_ronda, "jemuran": set_jemuran, "warung_kopi": set_warung_kopi}
SETS.update(EXTRA)
ROOMS = {"dapur_kos": "indoor", "kamar_bayu": "indoor", "gang_kos": "outdoor", "pos_ronda": "outdoor",
         "jemuran": "outdoor", "warung_kopi": "outdoor"}
LAMPS = {"pos_ronda": (960, 490), "warung_kopi": (960, 420), "dapur_kos": (960, 60)}


# register the extra "world" sets (old building, market, campus, village office, park)
import drama_sets_more as _more  # noqa: E402

SETS.update(_more.MORE)
ROOMS.update(_more.ROOMS)
LAMPS.update(_more.LAMPS)

# BT-40: inside Mas Suzuki's reggae angkot
import drama_sets_angkot as _angkot  # noqa: E402

ROOMS.update(_angkot.ROOMS)
LAMPS.update(_angkot.LAMPS)

import drama_sets_komplek as _komplek  # noqa: E402
ROOMS.update(getattr(_komplek, 'ROOMS', {}))
LAMPS.update(getattr(_komplek, 'LAMPS', {}))

# BT-49: city places (Bayu) + Nicol's recurring spots (lakes/fishing, MPV interior, driver life)
import drama_sets_places2 as _places2  # noqa: E402,F401
ROOMS.update(getattr(_komplek, 'ROOMS', {}))
LAMPS.update(getattr(_komplek, 'LAMPS', {}))


# Stock hospital rooms are only selected explicitly for new episodes.
import drama_sets_rs_stock as _rs_stock
_rs_stock.register_extra(ROOMS,LAMPS)

# Optional long Kenari strips; all old static plates remain.
import drama_sets_kenari_master as _kenari_master
_kenari_master.register_extra(ROOMS,LAMPS)
