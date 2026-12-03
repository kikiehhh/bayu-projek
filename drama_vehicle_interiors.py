"""BT-56: vehicle INTERIOR plates (1920x1080, flat-vector, day + night) registered as sets / cabins.

Cabins (characters seated, live scenery scrolling in the windows, foreground drawn in front of them):
  mobil_sedan_depan   dalam sedan, kamera dari kaca depan: sopir (kiri) + penumpang depan, setir berputar
  mobil_pickup_depan  dalam pickup: jok bangku, kaca belakang menampakkan bak
  kereta_krl_dalam    gerbong KRL: bangku panjang menghadap kamera, 3 jendela, hand strap, pegangan
  kereta_eksekutif_dalam   gerbong eksekutif: kursi 2-2 bersandar tinggi, tirai, bagasi atas
  pesawat_kabin       kabin pesawat: 3 kursi dekat jendela bulat, bagasi kabin, sabuk pengaman
Plain sets (people may stand): pesawat_kabin_lorong (aisle view), kereta_lorong (standing, holding the strap).
Seat slots follow the producer convention (seats = {"driver": x, "front": x}; everyone else -> x=1650).
"""
from __future__ import annotations

import math
import random

from PIL import ImageDraw

import drama_sets_places2 as P2
from drama_sets import INK, SETS, FONT_BOLD, shade
from drama_sets_komplek import _night

W, H = 1920, 1080


# ------------------------------------------------------------------ car plates
def _car_plate(p, sty):
    n = _night(p)
    wall = (206, 196, 176) if sty == "sedan" else (176, 170, 160)
    if n:
        wall = shade(wall, 0.36)
    trim = (60, 60, 68) if not n else (36, 36, 44)
    p.rect(0, 0, 1920, 1080, wall, None)
    for (a, b, c, d) in WINDOWS[sty]:
        P2._scenery_strip(p, a, b, c, d)
        p.rect(a, b, c, d, None, trim, 14, 20)
    p.rect(0, 0, 1920, 100, shade(wall, 0.9), INK, 3)
    p.ell(960, 52, 58, 17, (255, 240, 200) if n else (232, 228, 220), INK, 3)         # dome light
    seat = (170, 140, 104) if sty == "sedan" else (120, 96, 70)
    seat = shade(seat, 0.5) if n else seat
    for x in (620, 1300):
        _seat_back(p, x, seat, sty)
    if sty == "sedan":    # rear-view mirror + air freshener
        p.rect(900, 118, 1020, 160, (40, 40, 46), INK, 3, 10)
        p.line([(1180, 100), (1180, 150)], (200, 200, 200), 2)
        p.poly([(1180, 150), (1160, 190), (1200, 190)], (80, 200, 120), INK, 3)
    else:
        p.rect(740, 160, 1180, 360, (30, 40, 56), INK, 6, 14)                             # small rear window -> truck bed
        p.rect(760, 300, 1160, 360, (190, 150, 90), INK, 3, 4)
        p.rect(800, 270, 900, 300, (170, 130, 76), INK, 3, 3)


def _seat_back(p, x, col, sty):
    p.rect(x - 200, 300, x + 200, 1080, col, INK, 5, 40)
    p.rect(x - 110, 200, x + 110, 330, shade(col, 1.1), INK, 4, 30)
    p.line([(x - 100, 600), (x + 100, 600)], shade(col, 0.8), 3)


WINDOWS = {
    "sedan": [(110, 140, 520, 440), (1400, 140, 1810, 440), (850, 160, 1070, 360)],
    "pickup": [(110, 150, 520, 450), (1400, 150, 1810, 450)],
}
SEATS_X = {"driver": 620, "front": 1300}


def set_mobil_sedan_depan(p):
    _car_plate(p, "sedan")


def set_mobil_pickup_depan(p):
    _car_plate(p, "pickup")


def _win_seats(sty):
    def f(frame, cam):
        d = ImageDraw.Draw(frame)
        cx, cy, z = cam
        col = (170, 140, 104) if sty == "sedan" else (120, 96, 70)

        def T(x, y):
            return (x - cx) * z + frame.size[0] / 2, (y - cy) * z + frame.size[1] / 2
        for x in (620, 1300):
            a, b = T(x - 200, 300), T(x + 200, 1080)
            d.rounded_rectangle([a, b], radius=40 * z, fill=col, outline=INK, width=max(1, int(5 * z)))
            a, b = T(x - 110, 200), T(x + 110, 330)
            d.rounded_rectangle([a, b], radius=30 * z, fill=shade(col, 1.1), outline=INK, width=max(1, int(4 * z)))
    return f


def _car_fg(sty):
    def fg(frame, cam):
        d = ImageDraw.Draw(frame)
        Wd = frame.size[0]
        k = Wd / 1920.0

        def R(x0, y0, x1, y1, f, r=0, w=5):
            d.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], radius=r * k, fill=f, outline=INK, width=max(1, int(w * k)))
        dash = (66, 52, 44) if sty == "sedan" else (46, 60, 50)
        R(-20, 890, 1940, 1100, dash, 40)
        R(-20, 868, 1940, 916, shade(dash, 1.3), 30)
        R(1380, 940, 1700, 1000, shade(dash, 1.6), 10, 3)             # glovebox
        R(420, 740, 820, 900, (26, 26, 30), 30, 4)                    # instrument hood
        d.ellipse([480 * k, 770 * k, 580 * k, 870 * k], fill=(230, 232, 236), outline=INK, width=int(4 * k))
        d.ellipse([660 * k, 770 * k, 760 * k, 870 * k], fill=(230, 232, 236), outline=INK, width=int(4 * k))
        d.line([(530 * k, 820 * k), (555 * k, 785 * k)], fill=(210, 40, 40), width=int(5 * k))
        d.line([(710 * k, 820 * k), (690 * k, 790 * k)], fill=(210, 40, 40), width=int(5 * k))
        R(880, 770, 1040, 880, (30, 30, 34), 12)                      # centre screen
        R(890, 780, 1030, 870, (60, 150, 220), 6, 3)
        if sty == "pickup":
            R(1100, 770, 1260, 880, (200, 200, 204), 8, 3)
            d.text((1180 * k, 825 * k), "4WD", fill=INK, anchor="mm")
    return fg


def _car_fg_t(sty):
    fg = _car_fg(sty)

    def f(frame, cam, t):
        import drama_cabins as CB
        fg(frame, cam)
        d = ImageDraw.Draw(frame)
        k = frame.size[0] / 1920.0
        d.ellipse([440 * k, 700 * k, 800 * k, 960 * k], outline=INK, width=int(34 * k))          # steering wheel (driver side)
        d.ellipse([446 * k, 706 * k, 794 * k, 954 * k], outline=(40, 40, 46), width=int(24 * k))
        cx, cy = 620 * k, 830 * k
        steer = CB.steer_angle(t)
        for a0 in (90, 210, 330):
            a = math.radians(a0 + steer)
            d.line([(cx, cy), (cx + math.cos(a) * 150 * k, cy - math.sin(a) * 110 * k)], fill=(40, 40, 46), width=int(22 * k))
        d.ellipse([cx - 40 * k, cy - 34 * k, cx + 40 * k, cy + 34 * k], fill=(56, 56, 62), outline=INK, width=int(4 * k))
    return f


# ------------------------------------------------------------------ train plates
TRAIN_WINDOWS = {"krl": [(140, 170, 540, 520), (760, 170, 1160, 520), (1380, 170, 1780, 520)],
                 "eks": [(250, 190, 560, 470), (810, 190, 1110, 470), (1360, 190, 1670, 470)]}


def _train_plate(p, sty):
    n = _night(p)
    wall = (226, 228, 232) if sty == "krl" else (232, 226, 214)
    ceil = (244, 244, 246)
    floor = (118, 116, 122) if sty == "krl" else (96, 70, 70)
    if n:
        wall, ceil, floor = shade(wall, 0.42), shade(ceil, 0.4), shade(floor, 0.5)
    p.rect(0, 0, 1920, 1080, wall, None)
    p.rect(0, 0, 1920, 130, ceil, INK, 3)
    for x in (260, 960, 1660):                                            # ceiling light strips
        p.rect(x - 170, 40, x + 170, 70, (255, 252, 226) if not n else (255, 244, 170), INK, 3, 10)
    for (a, b, c, d) in TRAIN_WINDOWS[sty]:
        P2._scenery_strip(p, a, b, c, d)
        p.rect(a, b, c, d, None, (90, 94, 104) if not n else (50, 52, 60), 16, 14)
    # luggage rack above windows
    p.rect(0, 130, 1920, 160, (170, 174, 182) if not n else (80, 84, 92), INK, 3)
    for x in range(60, 1900, 120):
        p.line([(x, 160), (x, 132)], INK, 3)
    if sty == "krl":
        bench = (214, 76, 70) if not n else (110, 40, 40)
        p.rect(60, 760, 1860, 940, bench, INK, 5, 24)                      # long bench cushion
        p.rect(60, 620, 1860, 780, shade(bench, 0.88), INK, 5, 24)         # backrest
        for x in (660, 1260):
            p.line([(x, 640), (x, 930)], shade(bench, 0.7), 4)             # seat dividers
        p.rect(0, 940, 1920, 1080, floor, INK, 4)
        for y in (990, 1040):
            p.line([(0, y), (1920, y)], shade(floor, 0.8), 3)
        # poster
        p.rect(740, 560, 1180, 640, (250, 250, 240), INK, 3, 6)
        p.text(960, 600, "KRL KOTA - STASIUN KENARI", 24, (30, 90, 170), font=FONT_BOLD)
    else:
        seat = (40, 80, 150) if not n else (20, 40, 80)
        for x in (470, 1060, 1650):
            p.rect(x - 150, 560, x + 150, 1000, seat, INK, 5, 40)
            p.rect(x - 110, 520, x + 110, 640, (250, 250, 250), INK, 4, 20)    # white headrest cover
        p.rect(0, 1000, 1920, 1080, floor, INK, 4)
        for x in (260, 1370):                                              # curtains
            p.rect(x - 20, 160, x + 20, 540, (200, 150, 70), INK, 3, 6)


def _train_after(sty):
    def f(frame, cam):
        d = ImageDraw.Draw(frame)
        cx, cy, z = cam

        def T(x, y):
            return (x - cx) * z + frame.size[0] / 2, (y - cy) * z + frame.size[1] / 2
        if sty == "eks":
            for x in (470, 1060, 1650):
                a, b = T(x - 150, 560), T(x + 150, 1000)
                d.rounded_rectangle([a, b], radius=40 * z, fill=(40, 80, 150), outline=INK, width=max(1, int(5 * z)))
                a, b = T(x - 110, 520), T(x + 110, 640)
                d.rounded_rectangle([a, b], radius=20 * z, fill=(250, 250, 250), outline=INK, width=max(1, int(4 * z)))
    return f


def _train_fg(sty):
    def f(frame, cam, t):
        d = ImageDraw.Draw(frame)
        k = frame.size[0] / 1920.0
        sway = 6 * math.sin(2 * math.pi * t / 2.6)
        if sty == "krl":
            bench = (214, 76, 70)
            d.rounded_rectangle([60 * k, 872 * k, 1860 * k, 944 * k], radius=22 * k, fill=bench, outline=INK, width=int(5 * k))   # cushion front: hides the thighs
            d.line([(70 * k, 930 * k), (1850 * k, 930 * k)], fill=(150, 50, 46), width=int(4 * k))
            for x in (660, 1260):
                d.line([(x * k, 876 * k), (x * k, 940 * k)], fill=(150, 50, 46), width=int(4 * k))
            for x in (700, 1310):    # hanging hand straps (swing with the train)
                d.line([(x * k, 160 * k), ((x + sway) * k, 300 * k)], fill=(150, 150, 156), width=int(5 * k))
                d.ellipse([(x + sway - 24) * k, 290 * k, (x + sway + 24) * k, 360 * k], outline=INK, width=int(7 * k))
                d.ellipse([(x + sway - 20) * k, 294 * k, (x + sway + 20) * k, 356 * k], outline=(236, 180, 40), width=int(4 * k))
            d.rectangle([0, 150 * k, 1920 * k, 168 * k], fill=(190, 194, 202), outline=INK, width=int(3 * k))  # overhead rail
            d.rectangle([84 * k, 160 * k, 108 * k, 1000 * k], fill=(200, 204, 212), outline=INK, width=int(4 * k))  # vertical pole
        else:
            for x in (470, 1060, 1650):
                d.rounded_rectangle([(x - 150) * k, 880 * k, (x + 150) * k, 950 * k], radius=22 * k, fill=(40, 80, 150), outline=INK, width=int(5 * k))
    return f


def set_kereta_krl_dalam(p):
    _train_plate(p, "krl")


def set_kereta_eksekutif_dalam(p):
    _train_plate(p, "eks")


def set_kereta_lorong(p):
    """Standing view: aisle of a KRL car, hand straps and poles, doors at the end."""
    n = _night(p)
    wall = (226, 228, 232) if not n else (90, 92, 100)
    p.rect(0, 0, 1920, 1080, wall, None)
    p.poly([(0, 0), (1920, 0), (1380, 330), (540, 330)], (244, 244, 246) if not n else (96, 96, 100), INK, 4)      # ceiling
    p.poly([(0, 1080), (1920, 1080), (1380, 700), (540, 700)], (118, 116, 122) if not n else (60, 58, 62), INK, 4)  # floor
    p.rect(540, 330, 1380, 700, (216, 220, 226) if not n else (80, 82, 90), INK, 4)                                  # end wall
    p.rect(800, 380, 1120, 700, (170, 176, 188), INK, 4)                                                            # end door
    p.rect(850, 420, 1070, 560, (150, 200, 230) if not n else (50, 70, 100), INK, 3)
    p.poly([(0, 150), (540, 330), (540, 700), (0, 820)], (222, 224, 230) if not n else (84, 86, 94), INK, 4)         # left wall
    p.poly([(1920, 150), (1380, 330), (1380, 700), (1920, 820)], (222, 224, 230) if not n else (84, 86, 94), INK, 4)
    for s in (0, 1):
        x0, x1 = (60, 440) if s == 0 else (1480, 1860)
        p.rect(x0, 300, x1, 520, (150, 200, 230) if not n else (50, 70, 100), INK, 5, 8)
        p.rect(x0 - 10, 640, x1 + 10, 820, (214, 76, 70) if not n else (110, 40, 40), INK, 4, 14)
    for x in (700, 960, 1220):
        p.line([(x, 340), (x, 420)], (150, 150, 156), 4)
        p.ell(x, 440, 20, 28, None, (236, 180, 40), 7)
    p.rect(940, 120, 980, 1000, (200, 204, 212), INK, 4)


# ------------------------------------------------------------------ plane plates
PLANE_WIN = [(380, 200, 560, 430), (970, 200, 1150, 430), (1560, 200, 1740, 430)]


def set_pesawat_kabin(p):
    n = _night(p)
    wall = (232, 232, 238) if not n else (80, 84, 100)
    p.rect(0, 0, 1920, 1080, wall, None)
    p.poly([(0, 0), (1920, 0), (1920, 120), (0, 120)], shade(wall, 0.92), None)
    # overhead bins
    p.rect(0, 0, 1920, 150, (246, 246, 250) if not n else (96, 98, 112), INK, 4, 24)
    for x in range(0, 1920, 240):
        p.line([(x, 20), (x, 140)], (190, 190, 200), 3)
        p.rect(x + 84, 110, x + 156, 128, (150, 150, 160), INK, 2, 4)
    for (a, b, c, d) in PLANE_WIN:
        P2._scenery_strip(p, a, b, c, d)
    # seats
    seat = (30, 90, 190) if not n else (20, 44, 96)
    for x in (470, 1060, 1650):
        p.rect(x - 140, 560, x + 140, 1010, seat, INK, 5, 40)
        p.rect(x - 100, 470, x + 100, 600, (246, 246, 250) if not n else (130, 130, 140), INK, 4, 20)   # headrest cover
    p.rect(0, 1010, 1920, 1080, (60, 66, 88) if not n else (30, 32, 46), INK, 4)                       # aisle carpet edge
    p.rect(900, 160, 1020, 190, (255, 250, 230) if not n else (255, 240, 170), INK, 2, 6)             # reading light panel


def _plane_after(frame, cam):
    d = ImageDraw.Draw(frame)
    cx, cy, z = cam

    def T(x, y):
        return (x - cx) * z + frame.size[0] / 2, (y - cy) * z + frame.size[1] / 2
    for (a, b, c, e) in PLANE_WIN:      # round the window corners with a bezel
        (x0, y0), (x1, y1) = T(a - 34, b - 34), T(c + 34, e + 34)
        d.rounded_rectangle([x0, y0, x1, y1], radius=105 * z, outline=(232, 232, 238), width=max(2, int(52 * z)))
        d.rounded_rectangle([x0 + 24 * z, y0 + 24 * z, x1 - 24 * z, y1 - 24 * z], radius=82 * z, outline=INK, width=max(1, int(4 * z)))
        # shade pull
        d.rectangle([T(a + 10, b)[0], T(a, b)[1], T(c - 10, b)[0], T(a, b + 44)[1]], fill=(246, 246, 250), outline=INK)
    for x in (470, 1060, 1650):
        a, b = T(x - 140, 560), T(x + 140, 1010)
        d.rounded_rectangle([a, b], radius=40 * z, fill=(30, 90, 190), outline=INK, width=max(1, int(5 * z)))
        a, b = T(x - 100, 470), T(x + 100, 600)
        d.rounded_rectangle([a, b], radius=20 * z, fill=(246, 246, 250), outline=INK, width=max(1, int(4 * z)))


def _plane_fg(frame, cam, t):
    d = ImageDraw.Draw(frame)
    k = frame.size[0] / 1920.0
    for x in (470, 1060, 1650):         # lap belts (+ buckle) across each passenger's lap, armrests between seats
        d.rounded_rectangle([(x - 112) * k, 890 * k, (x + 112) * k, 926 * k], radius=10 * k, fill=(60, 66, 80), outline=INK, width=int(4 * k))
        d.rectangle([(x - 18) * k, 886 * k, (x + 18) * k, 930 * k], fill=(210, 210, 216), outline=INK, width=int(3 * k))
    for x in (470, 1060, 1650):         # seat cushion front hides the thighs, shins hang below it
        d.rounded_rectangle([(x - 140) * k, 930 * k, (x + 140) * k, 990 * k], radius=22 * k, fill=(30, 90, 190), outline=INK, width=int(5 * k))
    for x in (765, 1355):
        d.rounded_rectangle([(x - 36) * k, 880 * k, (x + 36) * k, 1010 * k], radius=14 * k, fill=(24, 70, 150), outline=INK, width=int(4 * k))
    if int(t * 0.2) % 2 == 0:           # "fasten seat belt" sign blinking softly
        d.rounded_rectangle([930 * k, 200 * k, 990 * k, 240 * k], radius=8 * k, fill=(80, 230, 120), outline=INK, width=int(3 * k))


def set_pesawat_kabin_lorong(p):
    n = _night(p)
    p.rect(0, 0, 1920, 1080, (232, 232, 238) if not n else (70, 74, 90), None)
    p.poly([(0, 0), (1920, 0), (1240, 400), (680, 400)], (246, 246, 250) if not n else (96, 98, 112), INK, 4)
    p.poly([(0, 1080), (1920, 1080), (1240, 640), (680, 640)], (60, 66, 88) if not n else (30, 32, 46), INK, 4)
    p.rect(680, 400, 1240, 640, (226, 226, 234) if not n else (80, 84, 100), INK, 4)
    p.rect(880, 430, 1040, 640, (150, 200, 230), INK, 3)                      # cockpit door
    for s in (0, 1):
        sg = -1 if s == 0 else 1
        for i in range(4):
            u0, u1 = i / 4.0, (i + 1) / 4.0

            def X(u, edge):
                return 960 + sg * (edge + (1 - u) * 0) if False else 960 + sg * (730 - 470 * u + (0 if edge == 0 else -150 + 120 * u))
            xa, xb = 960 + sg * (940 - 560 * u0), 960 + sg * (940 - 560 * u1)
            ya, yb = 640 + 440 * (1 - u0) ** 1.6 * 0.0 + 440 * (1 - u0), 640 + 440 * (1 - u1)
            seat = (30, 90, 190) if not n else (20, 44, 96)
            hw = 150 * (1 - u0 * 0.55)
            xs = 960 + sg * (470 * (1 - u0) + 250 * u0 * 0 + 160)
            hgt = 360 * (1 - u0 * 0.7)
            y1 = 640 + 440 * (1 - u0) ** 1.0
            p.rect(min(xs - hw / 2, xs + hw / 2), y1 - hgt, max(xs - hw / 2, xs + hw / 2), y1 - hgt * 0.1, seat, INK, 4, 14)
            p.rect(min(xs - hw / 3, xs + hw / 3), y1 - hgt - 40 * (1 - u0 * 0.5), max(xs - hw / 3, xs + hw / 3), y1 - hgt + 14, (246, 246, 250), INK, 3, 8)
    p.rect(0, 0, 1920, 90, (250, 250, 252) if not n else (100, 102, 116), INK, 3)


# ------------------------------------------------------------------ registration
CAB = {
    "mobil_sedan_depan": dict(windows=WINDOWS["sedan"], motion="side", fg=None, fg_t=_car_fg_t("sedan"), after_windows=_win_seats("sedan"),
                              seats=dict(SEATS_X), seated_y=1010),
    "mobil_pickup_depan": dict(windows=WINDOWS["pickup"], motion="side", fg=None, fg_t=_car_fg_t("pickup"), after_windows=_win_seats("pickup"),
                               seats=dict(SEATS_X), seated_y=1010),
    "kereta_krl_dalam": dict(windows=TRAIN_WINDOWS["krl"], motion="rail", fg=None, fg_t=_train_fg("krl"), after_windows=None,
                             seats={"driver": 470, "front": 960}, seated_y=1010),
    "kereta_eksekutif_dalam": dict(windows=TRAIN_WINDOWS["eks"], motion="rail", fg=None, fg_t=_train_fg("eks"), after_windows=_train_after("eks"),
                                   seats={"driver": 470, "front": 1060}, seated_y=1010),
    "pesawat_kabin": dict(windows=PLANE_WIN, motion="cloud", fg=None, fg_t=_plane_fg, after_windows=_plane_after,
                          seats={"driver": 470, "front": 1060}, seated_y=1010),
}
PLAIN = {"kereta_lorong": set_kereta_lorong, "pesawat_kabin_lorong": set_pesawat_kabin_lorong}
PAINTERS = {"mobil_sedan_depan": set_mobil_sedan_depan, "mobil_pickup_depan": set_mobil_pickup_depan,
            "kereta_krl_dalam": set_kereta_krl_dalam, "kereta_eksekutif_dalam": set_kereta_eksekutif_dalam,
            "pesawat_kabin": set_pesawat_kabin}
PAINTERS.update(PLAIN)
NOTES = {
    "mobil_sedan_depan": "Dalam sedan, kamera dari kaca depan: sopir (kiri) + penumpang depan (kanan), jalan bergerak di jendela, setir berputar.",
    "mobil_pickup_depan": "Dalam pickup bak: jok bangku, kaca belakang kecil menampakkan muatan di bak. Jalan bergerak di jendela.",
    "kereta_krl_dalam": "Dalam gerbong KRL: bangku panjang merah menghadap kamera, tiga jendela dengan pemandangan bergerak, hand strap bergoyang. Max 3 orang duduk.",
    "kereta_eksekutif_dalam": "Gerbong eksekutif: kursi biru bersandar tinggi, tirai, bagasi atas. 3 kursi duduk.",
    "pesawat_kabin": "Kabin pesawat Nusa Air: 3 kursi biru dekat jendela bulat, awan bergerak, sabuk pengaman terpasang, bagasi kabin.",
    "pesawat_kabin_lorong": "Lorong kabin pesawat (berdiri): deretan kursi biru, pintu kokpit - untuk pramugari / jalan ke toilet.",
    "kereta_lorong": "Lorong gerbong KRL (berdiri): hand strap + tiang, pintu antar gerbong; adegan berdiri berdesakan.",
}


def register():
    P2.CABINS.update(CAB)
    SETS.update(PAINTERS)
    try:
        from drama_sets_komplek import ROOMS, LAMPS, HANGOUTS
        for k in PAINTERS:
            ROOMS[k] = "indoor"
            LAMPS[k] = (960, 80)
        HANGOUTS.update({"mobil_sedan_depan": ["bayu"], "mobil_pickup_depan": ["bayu"], "kereta_krl_dalam": ["bayu", "udin", "joko"],
                         "kereta_eksekutif_dalam": ["bayu", "dewi"], "pesawat_kabin": ["bayu", "udin", "dewi"],
                         "kereta_lorong": ["bayu", "joko"], "pesawat_kabin_lorong": ["bayu"]})
    except Exception:  # noqa
        pass
    P2.NOTES.update(NOTES)
    try:
        import drama_vehicles as V
        V.CABIN_SPOTS.update({k: {"s1": c["seats"].get("driver"), "s2": c["seats"].get("front"), "s3": 1650} for k, c in CAB.items()})
        for k in ("kereta_lorong", "pesawat_kabin_lorong"):
            V.ALL_VEHICLE_SETS[k] = "kereta" if k.startswith("kereta") else "pesawat"
            V.CABIN_SPOTS[k] = {f"s{i}": 0 for i in range(6)}
    except Exception:  # noqa
        pass


register()
