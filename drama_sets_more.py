"""More original sets for Bayu Vlog: the world beyond Kos Darmi (old building, market, campus, village office, park).
Same flat-vector style and coordinates as drama_sets.py (1920x1080 world units, floor ~860, feet y=1000)."""
from __future__ import annotations

import random

from drama_sets import INK, SETS, _door, _plant, _tiles, _window, shade
from drama_sets_extra import _cloud, _sky


def set_gedung_tua(p):
    """Abandoned old building hall (night-friendly): cracked walls, broken windows, cobwebs, stairs, old piano."""
    p.rect(0, 0, 1920, 860, (150, 140, 130), None)
    for x in range(0, 1920, 240):
        p.rect(x, 0, x + 120, 860, (142, 132, 122), None)
    rnd = random.Random(7)
    for _ in range(14):  # stains / cracks
        x, y = rnd.randint(40, 1880), rnd.randint(60, 700)
        p.line([(x, y), (x + rnd.randint(-30, 30), y + 60), (x + rnd.randint(-40, 40), y + 130)], (96, 88, 80), 3)
    p.rect(0, 0, 1920, 70, (112, 102, 94), INK, 4)
    # broken windows with moonlight
    for x0 in (220, 1480):
        p.rect(x0, 160, x0 + 220, 520, (150, 180, 220), INK, 6)
        p.line([(x0 + 110, 160), (x0 + 110, 520)], INK, 5); p.line([(x0, 340), (x0 + 220, 340)], INK, 5)
        p.poly([(x0 + 130, 160), (x0 + 220, 160), (x0 + 220, 260), (x0 + 170, 220)], (60, 56, 70), INK, 3)  # missing glass
    # staircase (center) + railing
    for i in range(7):
        p.rect(760 + i * 30, 800 - i * 70, 1160 - i * 6, 860 - i * 70, (126, 106, 86), INK, 3)
    p.line([(740, 760), (1000, 300)], (90, 70, 56), 10)
    for i in range(7):
        x = 770 + i * 36
        p.line([(x, 760 - i * 66), (x, 800 - i * 66 + 40)], (90, 70, 56), 6)
    # old piano
    p.rect(1240, 600, 1560, 860, (50, 40, 44), INK, 5)
    p.rect(1230, 560, 1570, 610, (66, 54, 58), INK, 5)
    for i in range(12):
        p.rect(1250 + i * 26, 610, 1274 + i * 26, 660, (240, 236, 226), INK, 2)
    # cobwebs
    for (x, y, sx) in ((0, 70, 1), (1920, 70, -1)):
        for k in range(1, 5):
            p.line([(x, y + k * 70), (x + sx * k * 80, y)], (222, 222, 226), 2)
            p.line([(x + sx * k * 30, y + k * 20), (x + sx * k * 20, y + k * 70)], (222, 222, 226), 2)
    # hanging dead chandelier
    p.line([(960, 70), (960, 190)], INK, 4)
    p.ell(960, 215, 90, 26, (110, 100, 70), INK, 4)
    for dx in (-60, -20, 20, 60):
        p.rect(960 + dx - 5, 175, 960 + dx + 5, 205, (230, 224, 200), INK, 2)
    # floor boards + dust
    p.rect(0, 860, 1920, 1080, (96, 78, 62), None)
    for y in (910, 960, 1020):
        p.line([(0, y), (1920, y)], (74, 60, 48), 3)
    for x in range(0, 1920, 210):
        p.line([(x, 860), (x - 60, 1080)], (74, 60, 48), 3)
    p.line([(0, 860), (1920, 860)], INK, 5)


def set_pasar(p):
    """Morning traditional market: stalls with tarps, vegetables, fish and fruit, sacks, hanging signs."""
    _sky(p, (170, 215, 240), (240, 236, 220), 400)
    p.rect(0, 300, 1920, 860, (214, 200, 176), None)
    for i, (x0, col) in enumerate(((60, (220, 70, 60)), (700, (60, 140, 200)), (1330, (240, 190, 50)))):
        p.poly([(x0, 190), (x0 + 520, 190), (x0 + 560, 330), (x0 - 40, 330)], col, INK, 6)
        for x in range(x0, x0 + 520, 70):
            p.line([(x + 20, 190), (x, 330)], shade(col, 1.25), 6)
        p.rect(x0 + 10, 330, x0 + 26, 862, (120, 90, 60), INK, 4)
        p.rect(x0 + 494, 330, x0 + 510, 862, (120, 90, 60), INK, 4)
        p.rect(x0 + 10, 600, x0 + 510, 700, (170, 120, 76), INK, 5)
        p.rect(x0, 580, x0 + 520, 612, (206, 156, 100), INK, 5)
        rnd = random.Random(i + 3)
        for j in range(9):  # produce heaps
            c = [(200, 50, 50), (80, 170, 70), (250, 190, 40), (230, 120, 40), (150, 80, 160)][rnd.randint(0, 4)]
            p.ell(x0 + 50 + j * 54, 566 + rnd.randint(-6, 6), 26, 22, c, INK, 3)
        p.rect(x0 + 110, 220, x0 + 410, 280, (252, 246, 220), INK, 4, r=8)
        p.text(x0 + 260, 252, ("SAYUR SEGAR", "IKAN SEGAR", "BUAH MANIS")[i], 34, shade(col, 0.6))
    for x in (30, 1850):
        for y in (760, 800):
            p.rect(x - 40, y, x + 50, y + 70, (196, 160, 110), INK, 3)  # sacks
    p.rect(0, 860, 1920, 1080, (156, 146, 134), None)
    for x in range(-600, 2600, 300):
        p.line([(960 + (x - 960) * 0.25, 860), (x, 1080)], (130, 120, 110), 3)
    p.line([(0, 860), (1920, 860)], INK, 5)


def set_kampus(p):
    """University yard: modern building front, benches, tree, notice board, sign 'KAMPUS MERDEKA JAYA' (fictional)."""
    _sky(p, (130, 195, 240), (225, 240, 250), 640)
    _cloud(p, 360, 130); _cloud(p, 1500, 110, 1.2)
    p.rect(300, 220, 1620, 800, (232, 228, 220), INK, 6)
    p.rect(300, 200, 1620, 250, (70, 100, 160), INK, 6)
    p.text(960, 226, "KAMPUS MERDEKA JAYA", 40, (255, 255, 255))
    for r in range(3):
        for c in range(8):
            p.rect(350 + c * 150, 290 + r * 150, 450 + c * 150, 400 + r * 150, (150, 200, 230), INK, 4)
    p.rect(860, 600, 1060, 800, (90, 70, 56), INK, 5)
    p.rect(870, 610, 1050, 800, (170, 210, 235), INK, 3)
    # noticeboard
    p.rect(1380, 600, 1660, 800, (150, 104, 66), INK, 5)
    p.rect(1396, 616, 1644, 784, (214, 190, 140), INK, 3)
    for i, c in enumerate(((255, 255, 255), (255, 230, 120), (190, 230, 255), (255, 200, 210))):
        p.rect(1410 + i * 56, 630 + (i % 2) * 40, 1450 + i * 56, 700 + (i % 2) * 40, c, INK, 2)
    p.text(1520, 755, "OPREC VLOGGER!", 22, (200, 50, 50))
    p.rect(0, 800, 1920, 860, (110, 160, 90), None)   # lawn
    p.rect(0, 860, 1920, 1080, (200, 196, 190), None)
    for x in range(0, 1920, 200):
        p.line([(x, 860), (x - 90, 1080)], (170, 166, 160), 3)
    p.line([(0, 860), (1920, 860)], INK, 5)
    # tree + bench
    p.rect(110, 380, 160, 850, (120, 84, 56), INK, 5)
    p.ell(135, 330, 150, 140, (80, 160, 80), INK, 6)
    p.rect(1100, 820, 1380, 846, (150, 104, 66), INK, 5)
    for x in (1120, 1350):
        p.rect(x, 846, x + 14, 910, (120, 84, 56), INK, 4)


def set_kelurahan(p):
    """Village/RT office: counter, flag, portraits, filing cabinet, queue number sign, ceiling fan."""
    p.rect(0, 0, 1920, 860, (222, 230, 214), None)
    p.rect(0, 540, 1920, 860, (194, 208, 188), None)
    p.line([(0, 540), (1920, 540)], (150, 164, 146), 5)
    p.rect(0, 0, 1920, 60, (170, 176, 166), INK, 4)
    # flag + portraits
    p.rect(300, 120, 340, 520, (130, 100, 70), INK, 4)
    p.rect(340, 130, 560, 200, (220, 40, 40), INK, 4); p.rect(340, 200, 560, 270, (252, 252, 252), INK, 4)
    for x in (700, 820):
        p.rect(x, 130, x + 90, 250, (150, 104, 66), INK, 5)
        p.rect(x + 10, 140, x + 80, 240, (186, 206, 226), INK, 3)
        p.ell(x + 45, 180, 20, 22, (210, 160, 120), INK, 3)
        p.rect(x + 22, 200, x + 68, 240, (50, 60, 100), INK, 3)
    p.rect(1000, 110, 1500, 190, (252, 250, 236), INK, 5, r=10)
    p.text(1250, 150, "KANTOR RT 05 / KELURAHAN", 36, (40, 90, 60))
    p.rect(1560, 330, 1820, 860, (120, 130, 136), INK, 5)  # cabinet
    for y in (360, 520, 680):
        p.rect(1580, y, 1800, y + 140, (150, 160, 166), INK, 4)
        p.rect(1670, y + 60, 1710, y + 76, (60, 64, 70), INK, 2)
    # counter
    p.rect(200, 600, 1300, 860, (170, 120, 78), INK, 6)
    p.rect(180, 570, 1320, 612, (214, 172, 120), INK, 6)
    p.rect(320, 480, 440, 570, (232, 232, 226), INK, 4)  # papers
    p.rect(900, 450, 1100, 570, (40, 50, 60), INK, 5)    # old monitor
    p.rect(912, 462, 1088, 556, (120, 200, 160), INK, 3)
    p.text(1000, 510, "ANTRIAN 042", 28, (20, 70, 50))
    # ceiling fan
    p.line([(560, 60), (560, 130)], INK, 5)
    p.ell(560, 140, 36, 14, (150, 150, 156), INK, 4)
    p.ell(440, 146, 100, 12, (190, 190, 196), INK, 3); p.ell(680, 146, 100, 12, (190, 190, 196), INK, 3)
    _tiles(p, 860, (206, 212, 200), (176, 184, 170))


def set_taman(p):
    """City park at golden hour: trees, lamp posts, bench, pond and a jogging path."""
    p.vgrad(0, 700, (255, 196, 140), (255, 236, 200))
    p.ell(1500, 220, 90, 90, (255, 240, 200), None)
    _cloud(p, 500, 170, 0.9)
    p.rect(0, 560, 1920, 860, (110, 170, 100), None)
    for x, r in ((160, 190), (560, 150), (1380, 170), (1780, 200)):
        p.rect(x - 24, 380, x + 24, 780, (120, 84, 56), INK, 5)
        p.ell(x, 330, r, r * 0.85, (70, 150, 80), INK, 6)
    p.ell(1000, 760, 380, 70, (130, 200, 230), INK, 5)  # pond
    p.ell(900, 750, 60, 14, (190, 230, 245), None); p.ell(1120, 770, 80, 16, (190, 230, 245), None)
    for x in (400, 1650):
        p.rect(x - 8, 420, x + 8, 830, (70, 70, 80), INK, 4)
        p.ell(x, 410, 28, 28, (255, 236, 160), INK, 4)
    p.rect(0, 860, 1920, 1080, (206, 170, 130), None)
    for x in range(0, 1920, 220):
        p.line([(x, 860), (x - 100, 1080)], (180, 146, 108), 3)
    p.line([(0, 860), (1920, 860)], INK, 5)
    p.rect(1280, 830, 1560, 856, (150, 104, 66), INK, 5)
    for x in (1300, 1530):
        p.rect(x, 856, x + 14, 920, (120, 84, 56), INK, 4)
    _plant(p, 80, 860, 1.2)


def set_depan_gedung_tua(p):
    """Street in front of the abandoned old cinema (BIOSKOP KENCANA): cracked facade, dead marquee,
    boarded doors, one flickering lamp. Same road band as `jalan` so angkot passes line up."""
    p.vgrad(0, 830, (120, 150, 190), (196, 206, 214))
    # neighbours (dim, far)
    for x, top in ((-60, 420), (1660, 400)):
        p.rect(x, top, x + 330, 820, (176, 168, 160), INK, 4)
        p.poly([(x - 24, top), (x + 165, top - 90), (x + 354, top)], (120, 70, 60), INK, 4)
    # facade
    p.rect(300, 150, 1620, 820, (150, 140, 128), INK, 6)
    for x in range(300, 1620, 120):
        p.rect(x, 150, x + 60, 820, (142, 132, 120), None)
    p.rect(300, 150, 1620, 820, None, INK, 6)
    p.poly([(280, 150), (960, 60), (1640, 150)], (122, 110, 98), INK, 6)
    rnd = random.Random(11)
    for _ in range(18):   # cracks / stains
        x, y = rnd.randint(330, 1590), rnd.randint(180, 760)
        p.line([(x, y), (x + rnd.randint(-30, 30), y + 50), (x + rnd.randint(-40, 40), y + 110)], (92, 84, 76), 3)
    # dead marquee sign with missing letters
    p.rect(520, 200, 1400, 330, (70, 60, 62), INK, 6, 10)
    for i, ch in enumerate("BIOSKOP KENCANA"):
        if ch == " " or i in (3, 10):
            continue
        p.text(568 + i * 56, 266, ch, 62, (236, 214, 150) if i % 4 else (150, 136, 110), stroke=3)
    for i in range(14):
        p.ell(540 + i * 62, 212, 7, 7, (90, 86, 80) if i % 3 else (250, 230, 150), INK, 2)
    # broken upper windows
    for x0 in (400, 1340):
        p.rect(x0, 380, x0 + 180, 560, (60, 64, 84), INK, 5)
        p.line([(x0 + 90, 380), (x0 + 90, 560)], INK, 4); p.line([(x0, 470), (x0 + 180, 470)], INK, 4)
        p.poly([(x0 + 100, 380), (x0 + 180, 380), (x0 + 180, 450)], (30, 30, 40), INK, 3)
    # boarded entrance doors
    p.rect(760, 470, 1160, 820, (60, 46, 40), INK, 6)
    p.line([(960, 470), (960, 820)], INK, 5)
    for y, tilt in ((560, 26), (690, -22)):
        p.poly([(730, y), (1190, y + tilt), (1190, y + tilt + 34), (730, y + 34)], (150, 112, 70), INK, 4)
    p.text(960, 780, "DILARANG MASUK", 28, (240, 236, 220), stroke=3)
    # cobweb corners + a crooked lamp post
    for (x, sx) in ((300, 1), (1620, -1)):
        for k in range(1, 4):
            p.line([(x, 150 + k * 50), (x + sx * k * 60, 150)], (222, 222, 226), 2)
    p.rect(1700, 380, 1714, 830, (60, 60, 66), INK, 3)
    p.ell(1690, 380, 34, 16, (250, 226, 150), INK, 3)
    # sidewalk + road (same band as `jalan`)
    p.rect(0, 820, 1920, 1080, (120, 120, 126), None)
    p.rect(0, 810, 1920, 840, (200, 196, 188), INK, 4)
    for x in range(40, 1920, 260):
        p.rect(x, 960, x + 140, 976, (240, 240, 230), None)
    _plant(p, 230, 840, 0.7)


MORE = {"gedung_tua": set_gedung_tua, "depan_gedung_tua": set_depan_gedung_tua, "pasar": set_pasar, "kampus": set_kampus, "kelurahan": set_kelurahan,
        "taman": set_taman}
SETS.update(MORE)
ROOMS = {"gedung_tua": "indoor", "depan_gedung_tua": "outdoor", "pasar": "outdoor", "kampus": "outdoor", "kelurahan": "indoor", "taman": "outdoor"}
LAMPS = {"gedung_tua": (960, 215), "kelurahan": (960, 60)}
