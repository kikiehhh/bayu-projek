#!/usr/bin/env python3
"""BT-55 (t849u): ambient flora/fauna library for the drama channel.

Same flat-vector look as drama_rig.py (Cv canvas + dark ink outline). Original art, procedural.
  sprite(species, variant, state, phase, flip=False) -> (RGBA image, pivot)   world-pixel units (ppu 1)
  SPECIES[...]: variants + states (idle / move / special)
  drama_ambient_spawn.py: per-place spawner (physics-correct zones) + comedy hooks + overlay renderer.
Pivot = ground contact (land things / plants), body centre (flyers, fish).
"""
from __future__ import annotations

import math
from functools import lru_cache

from PIL import Image

from drama_rig import Cv, INK, shade

SW = 4  # extra outline width in world px


def _rot(img_piv, deg):
    img, (px, py) = img_piv
    if abs(deg) < 0.05:
        return img, (px, py)
    W, H = img.size
    # pad so rotation about the pivot does not clip
    R = int(max(W, H) * 1.2)
    big = Image.new("RGBA", (W + 2 * R, H + 2 * R), (0, 0, 0, 0))
    big.alpha_composite(img, (R, R))
    cx, cy = R + px, R + py
    big = big.rotate(deg, resample=Image.BICUBIC, center=(cx, cy))
    bb = big.getbbox() or (0, 0, 1, 1)
    return big.crop(bb), (cx - bb[0], cy - bb[1])


def _cv(x0, y0, x1, y1):
    return Cv(x0, y0, x1, y1, 1.0)


def _fin(cv, piv=(0, 0), ol=1.6):
    return cv.finish(outline=ol, pivot=piv)


def _s(x):
    return math.sin(x * 2 * math.pi)


# ================================================================= cat
CATS = {  # name: (base, accent(belly/chest), patch|None, pattern)
    "oren": ((232, 146, 62), (248, 214, 160), (200, 110, 40), "stripe"),
    "hitam": ((44, 42, 50), (70, 68, 78), None, "plain"),
    "putih": ((246, 244, 240), (255, 255, 255), None, "plain"),
    "belang_tiga": ((246, 244, 238), (255, 255, 255), (226, 140, 56), "calico"),
    "abu": ((150, 156, 168), (200, 204, 212), (120, 126, 140), "stripe"),
    "siam": ((238, 222, 196), (248, 238, 220), (96, 68, 52), "points"),
    "tuxedo": ((40, 40, 48), (250, 250, 250), None, "tuxedo"),
    "tabby_coklat": ((166, 124, 84), (222, 196, 160), (110, 78, 50), "stripe"),
}


def draw_kucing(v, state, ph):
    base, acc, patch, pat = CATS[v]
    cv = _cv(-60, -90, 70, 8)
    pink = (238, 160, 164)
    eye_closed = state == "sleep"
    if state == "sit":
        tail = 10 * _s(ph)
        cv.line([(-12, -4), (-34, -6), (-40 + tail * .3, -28 + tail * .4)], base, 7)
        cv.ell(0, -26, 19, 26, base)
        cv.ell(4, -22, 11, 20, acc)
        for sx in (-8, 12):
            cv.ell(sx, -3, 9, 5, acc if pat != "points" else patch)
        hx, hy = 6, -62
    elif state == "sleep":
        cv.line([(-26, -8), (-46, -8), (-50, -20)], base, 7)
        cv.ell(0, -14, 32, 14 + 1.2 * _s(ph), base)
        cv.ell(8, -6, 18, 7, acc)
        hx, hy = 24, -16
    else:  # walk
        sw = _s(ph) * 9
        tail = _s(ph + .3) * 8
        cv.line([(-30, -34), (-48, -40 + tail), (-52, -60 + tail)], base, 7)
        for lx, o in ((-22, 0), (-10, .5), (14, .5), (26, 0)):
            ox = _s(ph + o) * 9
            cv.line([(lx, -22), (lx + ox, -2)], shade(base, .85) if lx in (-10, 14) else base, 7)
        cv.ell(0, -30, 32, 15, base)
        cv.ell(2, -22, 20, 7, acc)
        hx, hy = 34, -46
    if patch and pat in ("calico", "stripe", "points"):
        if pat == "calico":
            cv.ell(-8 if state != "sit" else -4, -34 if state == "walk" else (-30 if state == "sit" else -18), 11, 8, patch)
        elif pat == "stripe" and state != "sleep":
            for dx in (-14, -4, 8):
                cv.line([(dx, -42 if state == "walk" else -40), (dx + 2, -34 if state == "walk" else -30)], patch, 3)
    # head
    cv.ell(hx, hy, 14, 12.5, base)
    for sg in (-1, 1):
        cv.poly([(hx + sg * 12, hy - 6), (hx + sg * 11, hy - 22), (hx + sg * 3, hy - 11)], base)
        cv.poly([(hx + sg * 10, hy - 8), (hx + sg * 10, hy - 18), (hx + sg * 5, hy - 11)], pink)
    if pat == "points":
        cv.ell(hx, hy + 3, 8, 6, patch)
    if pat == "tuxedo":
        cv.ell(hx + 2, hy + 4, 7, 6, acc)
    if eye_closed:
        for sg in (-5, 6):
            cv.line([(hx + sg - 3, hy - 1), (hx + sg, hy + 1), (hx + sg + 3, hy - 1)], (30, 24, 24), 1.6)
    else:
        for sg in (-5, 6):
            cv.ell(hx + sg, hy - 1, 2.8, 3.4, (36, 30, 28))
            cv.ell(hx + sg + .8, hy - 2, 1, 1.1, (255, 255, 255))
    cv.poly([(hx - 1, hy + 4), (hx + 2, hy + 4), (hx + .5, hy + 6.5)], pink)
    cv.line([(hx - 8, hy + 6), (hx - 18, hy + 4)], (255, 255, 255), 1)
    cv.line([(hx + 10, hy + 6), (hx + 20, hy + 4)], (255, 255, 255), 1)
    return _fin(cv, (0, 0))


# ================================================================= bird
BIRDS = {  # body, wing, belly, beak, scale
    "pipit": ((150, 112, 78), (112, 80, 54), (226, 210, 180), (240, 180, 60), .8),
    "merpati": ((156, 164, 178), (112, 120, 140), (190, 198, 208), (236, 170, 130), 1.25),
    "kutilang": ((140, 110, 80), (96, 74, 54), (238, 232, 214), (60, 50, 44), .95),
    "kenari": ((250, 214, 70), (236, 180, 40), (255, 236, 130), (240, 150, 60), .8),
    "jalak": ((60, 64, 78), (40, 44, 56), (88, 92, 108), (250, 190, 50), 1.05),
    "murai": ((36, 40, 52), (28, 30, 40), (222, 100, 52), (60, 50, 44), 1.0),
    "gagak": ((34, 34, 44), (24, 24, 32), (50, 50, 62), (70, 62, 56), 1.45),
    "burung_biru": ((70, 140, 220), (40, 96, 180), (250, 246, 230), (60, 50, 44), .9),
}


def draw_burung(v, state, ph):
    body, wing, belly, beak, k = BIRDS[v]
    cv = _cv(-60, -90, 60, 20)
    if state == "fly":
        up = _s(ph)
        cv.poly([(-26, -2), (-48, 6), (-34, 10)], shade(wing, .8))   # tail
        cv.ell(0, 0, 24, 13, body)
        cv.ell(2, 6, 15, 6, belly)
        wy = -34 * up
        cv.poly([(-10, -6), (6, -6), (14, wy - 24 if up > 0 else wy - 10), (-14, wy - 12)], wing)
        cv.poly([(-10, 4), (6, 4), (12, 26 * (1 - up) * .6 + 10), (-12, 18)], shade(wing, .9))
        cv.ell(22, -6, 11, 10, body)
        cv.poly([(31, -8), (42, -4), (31, -2)], beak)
        cv.ell(25, -8, 2.2, 2.6, (30, 26, 26))
        img = _fin(cv, (0, 0), 1.5)
    else:
        hop = max(0, _s(ph)) * 10 if state == "hop" else 0
        cv.line([(-4, -8 - hop), (-4, 0)], beak, 3)
        cv.line([(8, -8 - hop), (8, 0)], beak, 3)
        cv.poly([(-22, -22 - hop), (-44, -10 - hop), (-34, -20 - hop)], shade(wing, .8))
        cv.ell(0, -22 - hop, 22, 15, body)
        cv.ell(5, -17 - hop, 14, 9, belly)
        cv.ell(-6, -24 - hop, 14, 9, wing)
        cv.ell(18, -36 - hop, 11, 10, body)
        peck = 8 * max(0, _s(ph)) if state == "peck" else 0
        cv.poly([(27 + peck, -38 - hop + peck), (39 + peck, -34 - hop + peck * 1.3), (27 + peck, -32 - hop + peck)], beak)
        cv.ell(21, -38 - hop + peck * .3, 2.2, 2.6, (30, 26, 26))
        img = _fin(cv, (0, 0), 1.5)
    return _scale(img, k)


def _scale(img_piv, k):
    img, (px, py) = img_piv
    if abs(k - 1) < .01:
        return img, (px, py)
    return img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))), Image.LANCZOS), (px * k, py * k)


# ================================================================= squirrel
TUPAI = {"coklat": ((150, 100, 60), (230, 200, 160)), "abu": ((140, 140, 150), (226, 226, 232)),
         "merah": ((196, 98, 48), (246, 214, 168)), "hitam_ekor_putih": ((50, 46, 52), (236, 232, 226)),
         "belang_kelapa": ((176, 134, 80), (240, 222, 180))}


def draw_tupai(v, state, ph):
    base, light = TUPAI[v]
    cv = _cv(-60, -90, 60, 8)
    if state == "run":
        b = abs(_s(ph)) * 8
        cv.poly([(-20, -20 - b), (-56, -32 - b), (-50, -70 - b), (-26, -44 - b)], shade(base, .9))
        cv.ell(-6, -22 - b, 26, 12, base)
        for lx, o in ((-16, 0), (14, .5)):
            cv.line([(lx, -16 - b), (lx + _s(ph + o) * 9, -2)], base, 6)
        cv.ell(24, -28 - b, 12, 10, base)
        cv.ell(26, -22 - b, 6, 4, light)
        cv.poly([(22, -36 - b), (24, -46 - b), (30, -35 - b)], base)
        cv.ell(29, -30 - b, 2.2, 2.6, (28, 24, 24))
        cv.ell(35, -26 - b, 2, 1.6, (40, 30, 30))
    else:
        tw = _s(ph) * 4
        from drama_rig import spline
        tail = spline([(-8, -4), (-30, -8), (-46 + tw, -30), (-44 + tw, -62), (-30 + tw, -84), (-16 + tw, -70), (-22 + tw, -48), (-14, -22)], 8)
        cv.poly(tail, shade(base, .92))
        cv.line([(-36 + tw, -64), (-30 + tw, -40)], light, 3)
        cv.ell(0, -26, 17, 24, base)
        cv.ell(6, -24, 10, 17, light)
        cv.ell(8, -6, 10, 5, base)
        cv.ell(8, -56, 13, 12, base)
        cv.poly([(2, -64), (3, -75), (10, -66)], base)
        cv.ell(13, -57, 2.4, 3, (28, 24, 24))
        cv.ell(20, -52, 2.2, 1.7, (40, 30, 30))
        nib = 3 * _s(ph * 3) if state == "nibble" else 0
        cv.ell(18 + nib, -36, 5, 4.5, (120, 84, 50))   # nut held in paws
        cv.ell(13, -38, 4, 4, base)
    return _fin(cv, (0, 0), 1.5)


# ================================================================= fish
FISH = {  # body, belly, fin, spot|None, length, height, kind
    "koi_oren": ((246, 140, 60), (255, 220, 190), (255, 170, 100), (255, 255, 255), 56, 17),
    "koi_merah_putih": ((250, 248, 244), (255, 255, 255), (250, 200, 190), (226, 52, 48), 58, 17),
    "nila": ((120, 136, 148), (190, 200, 206), (96, 112, 126), None, 46, 17),
    "mas_emas": ((250, 190, 50), (255, 226, 140), (250, 150, 40), None, 42, 16),
    "lele": ((76, 80, 74), (150, 150, 140), (60, 62, 58), None, 62, 11),
    "guppy_biru": ((86, 170, 220), (200, 230, 246), (240, 120, 160), (40, 90, 170), 30, 10),
    "mujair": ((130, 120, 80), (214, 204, 150), (100, 92, 60), (70, 64, 40), 44, 17),
    "cupang_merah": ((220, 40, 60), (240, 110, 120), (255, 80, 100), None, 32, 11),
}


def draw_ikan(v, state, ph):
    body, belly, fin, spot, L, H = FISH[v]
    cv = _cv(-L - 22, -H - 24, L * .55 + 12, H + 24)
    wag = _s(ph) * (7 if state == "swim" else 12)
    cv.poly([(-L * .5, 0), (-L * .5 - 20, -H * .9 + wag), (-L * .5 - 18, H * .9 + wag)], fin)
    cv.poly([(-6, -H * .8), (6, -H * 1.35), (L * .15, -H * .75)], fin)
    cv.poly([(-4, H * .6), (6, H * 1.1), (L * .12, H * .6)], fin)
    cv.ell(0, 0, L * .5, H, body)
    cv.ell(2, H * .3, L * .42, H * .55, belly)
    if spot:
        cv.ell(-L * .12, -H * .35, H * .5, H * .38, spot)
        cv.ell(L * .12, -H * .1, H * .35, H * .3, spot)
    if v == "lele":
        for yy in (-3, 3):
            cv.line([(L * .45, yy), (L * .45 + 12, yy * 3 + _s(ph) * 3)], (50, 50, 46), 1.4)
    if v == "cupang_merah":
        cv.poly([(-L * .2, -H), (L * .2, -H * 1.9), (L * .5, 0)], fin)
    cv.ell(L * .32, -H * .2, 3, 3.2, (255, 255, 255))
    cv.ell(L * .33, -H * .2, 1.5, 1.6, (24, 20, 20))
    if state == "jump":
        cv.line([(L * .46, H * .25), (L * .38, H * .35)], (60, 30, 30), 1.4)
    return _fin(cv, (0, 0), 1.3)


# ================================================================= mouse / cockroach
TIKUS = {"abu": ((150, 150, 158), (240, 190, 190)), "coklat": ((130, 94, 64), (236, 186, 176)),
         "putih": ((248, 246, 244), (244, 170, 180)), "hitam": ((52, 50, 58), (200, 140, 150))}


def draw_tikus(v, state, ph):
    base, pink = TIKUS[v]
    cv = _cv(-64, -40, 40, 6)
    run = state == "run"
    cv.line([(-20, -8), (-40, -4 + _s(ph) * 4), (-58, -10 - _s(ph + .2) * 6)], pink, 3)
    for lx, o in ((-8, 0), (10, .5)):
        cv.line([(lx, -8), (lx + (_s(ph + o) * 6 if run else 0), -1)], shade(base, .85), 4)
    cv.ell(0, -13, 20, 11, base)
    cv.ell(22, -15, 10, 8, base)
    cv.ell(31, -14, 2.4, 2.2, pink)
    cv.ell(24, -19, 5.5, 6, shade(base, 1.1))
    cv.ell(24, -19, 3.2, 3.8, pink)
    cv.ell(26, -16, 1.8, 2.2, (22, 18, 18))
    for dy in (-1, 2):
        cv.line([(28, -13 + dy), (38, -15 + dy * 2)], (230, 230, 230), .8)
    return _fin(cv, (0, 0), 1.3)


KECOA = {"coklat": ((120, 70, 34), (170, 110, 56)), "hitam": ((44, 32, 28), (80, 56, 44)),
         "coklat_muda": ((170, 120, 60), (214, 168, 96))}


def draw_kecoa(v, state, ph):
    base, hi = KECOA[v]
    cv = _cv(-30, -26, 30, 4)
    for k in range(3):
        o = ph + k * .33
        for sg in (-1, 1):
            xx = -8 + k * 9
            cv.line([(xx, -8), (xx + sg * 0 + _s(o) * 5, -8 - sg * 8 if False else -8), (xx + _s(o + .5 * (sg > 0)) * 7, -1)], base, 1.8)
    cv.ell(0, -10, 17, 8, base)
    cv.ell(-1, -12, 12, 4, hi)
    cv.line([(0, -17), (0, -4)], shade(base, .7), 1)
    cv.ell(18, -10, 6, 5.5, shade(base, .9))
    wob = _s(ph * 2) * 4
    cv.line([(22, -13), (30, -22 + wob), (36, -24 + wob)], base, 1.2)
    cv.line([(22, -11), (31, -17 - wob), (38, -17 - wob)], base, 1.2)
    return _fin(cv, (0, 0), 1.2)


# ================================================================= flowers / plants
def _stem(cv, h, bend, col=(70, 150, 70)):
    cv.line([(0, 0), (bend * .4, -h * .5), (bend, -h)], col, 3.5)
    cv.poly([(bend * .3, -h * .35), (bend * .3 + 18, -h * .5), (bend * .3 + 4, -h * .25)], col)
    cv.poly([(bend * .2, -h * .22), (bend * .2 - 18, -h * .38), (bend * .2 - 3, -h * .14)], col)


def _petals(cv, cx, cy, n, r, pr, col, center=None, cr=0):
    for k in range(n):
        a = 2 * math.pi * k / n
        cv.ell(cx + math.cos(a) * r, cy + math.sin(a) * r, pr, pr * .75, col)
    if center:
        cv.ell(cx, cy, cr, cr, center)


FLOWERS = {  # kind: (height, petal colour, center)
    "mawar_merah": (62, (216, 36, 60), (150, 20, 40)), "mawar_putih": (62, (250, 248, 244), (240, 220, 140)),
    "melati": (46, (255, 255, 250), (250, 220, 90)), "kamboja": (70, (255, 250, 240), (250, 210, 70)),
    "anggrek_ungu": (66, (170, 90, 200), (250, 230, 120)), "bunga_matahari": (92, (250, 200, 30), (110, 70, 30)),
    "tulip_merah": (60, (230, 60, 70), None), "kembang_sepatu": (72, (240, 40, 70), (250, 220, 80)),
    "daisy": (44, (255, 255, 255), (250, 210, 50)), "bunga_pink": (50, (250, 140, 180), (250, 230, 120)),
    "lavender": (58, (150, 120, 220), None), "teratai": (14, (250, 170, 200), (250, 220, 90)),
}


def draw_bunga(v, state, ph):
    h, col, cen = FLOWERS[v]
    sway = _s(ph) * 4
    cv = _cv(-50, -h - 40, 50, 10)
    if v == "teratai":   # floats on water: pad + flower
        cv.ell(0, -2, 34, 8, (60, 150, 80))
        cv.poly([(0, -2), (10, -2), (0, -6)], (110, 190, 110))
        for dx, hh in ((-12, 16), (0, 22), (12, 16)):
            cv.poly([(dx - 7, -4), (dx, -4 - hh - 2), (dx + 7, -4)], col)
        return _fin(cv, (0, 0), 1.3)
    _stem(cv, h, sway)
    cx, cy = sway, -h
    if v == "lavender":
        for k in range(6):
            cv.ell(cx + _s(k * .1) * 2, cy + k * 7, 5, 4, col)
    elif v == "tulip_merah":
        cv.poly([(cx - 12, cy - 4), (cx - 8, cy - 26), (cx - 2, cy - 12), (cx + 2, cy - 28), (cx + 8, cy - 12), (cx + 14, cy - 24), (cx + 12, cy - 2), (cx, cy + 6)], col)
    elif v in ("mawar_merah", "mawar_putih"):
        cv.ell(cx, cy, 14, 12, col)
        cv.ell(cx, cy - 2, 8, 8, shade(col, .85))
        cv.line([(cx - 5, cy - 3), (cx, cy + 3), (cx + 5, cy - 3)], shade(col, .65), 1.5)
    elif v == "bunga_matahari":
        _petals(cv, cx, cy, 14, 17, 7, col, cen, 14)
    elif v == "kembang_sepatu":
        _petals(cv, cx, cy, 5, 12, 11, col, None)
        cv.line([(cx, cy), (cx + 10, cy - 14)], cen, 2.4)
        cv.ell(cx + 10, cy - 14, 3, 3, cen)
    else:
        n = 5 if v in ("melati", "kamboja", "bunga_pink", "anggrek_ungu") else 10
        _petals(cv, cx, cy, n, 10, 8 if n == 5 else 5, col, cen, 5)
    return _fin(cv, (0, 0), 1.3)


TREES = {"mangga": 1, "kelapa": 2, "beringin": 3, "pisang": 4, "cemara": 5, "ketapang": 6}


def draw_pohon(v, state, ph):
    sw = _s(ph) * 3
    cv = _cv(-170, -420, 170, 8)
    trunk = (120, 84, 56)
    if v == "kelapa":
        cv.poly([(-8, 0), (8, 0), (14 + sw, -330), (-2 + sw, -330)], trunk)
        for k in range(8):
            cv.line([(8 + sw, -330), (8 + sw + math.cos(k * .8 + 3.6) * 110, -330 + math.sin(k * .8 + 3.6) * 60 + 30 + sw)], (60, 150, 70), 10)
        cv.ell(2 + sw, -322, 8, 8, (130, 100, 40)); cv.ell(18 + sw, -318, 8, 8, (130, 100, 40))
    elif v == "pisang":
        cv.poly([(-12, 0), (12, 0), (8, -140), (-8, -140)], (150, 190, 100))
        for k, a in enumerate((-2.6, -2.1, -1.6, -1.0, -.5)):
            cv.poly([(sw, -140), (sw + math.cos(a) * 110, -140 + math.sin(a) * 70 + 30), (sw + math.cos(a - .12) * 40, -140 - 20)], (90, 170, 70))
        cv.ell(18, -120, 7, 12, (240, 210, 60))
    elif v == "cemara":
        cv.rrect(-8, -50, 8, 0, 2, trunk)
        for k in range(5):
            w = 100 - k * 18
            cv.poly([(-w, -40 - k * 62), (w, -40 - k * 62), (sw * (k + 1) / 3, -110 - k * 62)], (46, 120, 78))
    elif v == "beringin":
        cv.poly([(-20, 0), (20, 0), (12, -150), (-12, -150)], trunk)
        for rx in (-30, 34):
            cv.line([(rx, -120), (rx, 0)], shade(trunk, .8), 3)
        for cx, cy, r in ((-90, -190, 70), (0, -250, 90), (90, -190, 70), (-40, -160, 60), (50, -160, 60)):
            cv.ell(cx + sw, cy, r, r * .8, (52, 130, 70))
    elif v == "ketapang":
        cv.poly([(-9, 0), (9, 0), (6, -200), (-6, -200)], trunk)
        for k, y in enumerate((-110, -160, -210, -250)):
            w = 110 - k * 20
            cv.ell(sw, y, w, 22, (70, 150, 78))
    else:  # mangga
        cv.poly([(-16, 0), (16, 0), (10, -150), (-10, -150)], trunk)
        for cx, cy, r in ((-60, -210, 62), (50, -220, 66), (0, -270, 70), (-10, -190, 60)):
            cv.ell(cx + sw, cy, r, r * .85, (60, 150, 74))
        cv.ell(40 + sw, -170, 6, 9, (240, 170, 50))
    return _fin(cv, (0, 0), 2.0)


POTS = {"monstera": 1, "lidah_mertua": 2, "kaktus": 3, "puring": 4, "melati_pot": 5, "pucuk_merah": 6}


def draw_pot(v, state, ph):
    sw = _s(ph) * 2
    cv = _cv(-60, -130, 60, 6)
    pc = (196, 100, 60) if v in ("monstera", "kaktus", "puring") else (230, 230, 226)
    leaf = (60, 156, 76)
    if v == "kaktus":
        cv.rrect(-13, -80, 13, -20, 12, (80, 160, 90)); cv.rrect(-34, -62, -20, -44, 6, (80, 160, 90)); cv.rrect(-34, -58, -10, -46, 6, (80, 160, 90))
        cv.rrect(-34, -70, -22, -44, 6, (80, 160, 90)); cv.ell(0, -86, 6, 4, (240, 120, 150))
    elif v == "lidah_mertua":
        for dx, h in ((-14, 70), (0, 96), (14, 78), (26, 56)):
            cv.poly([(dx - 7, -22), (dx + sw * .5, -22 - h), (dx + 7, -22)], (70, 140, 70)); cv.line([(dx, -26), (dx, -22 - h * .8)], (230, 220, 90), 1.4)
    elif v == "puring":
        for k in range(7):
            a = -math.pi / 2 + (k - 3) * .38
            cv.ell(math.cos(a) * 24 + sw, -60 + math.sin(a) * 30, 9, 15, [(220, 80, 40), (240, 190, 50), (60, 150, 70)][k % 3])
    elif v == "melati_pot":
        for k in range(6):
            a = -math.pi / 2 + (k - 2.5) * .45
            cv.ell(math.cos(a) * 24 + sw, -58 + math.sin(a) * 28, 10, 7, leaf)
        for dx, dy in ((-14, -70), (10, -84), (20, -56)):
            _petals(cv, dx + sw, dy, 5, 4, 3.4, (255, 255, 252), (250, 220, 90), 2)
    elif v == "pucuk_merah":
        for k in range(6):
            a = -math.pi / 2 + (k - 2.5) * .4
            cv.ell(math.cos(a) * 16 + sw, -50 + math.sin(a) * 34, 6, 18, (190, 40, 60) if k % 2 else (80, 150, 70))
    else:
        for k in range(5):
            a = -math.pi / 2 + (k - 2) * .6
            x, y = math.cos(a) * 30 + sw, -50 + math.sin(a) * 36
            cv.ell(x, y, 17, 13, leaf); cv.line([(x - 8, y), (x + 8, y)], shade(leaf, .7), 1.4)
    cv.poly([(-24, -26), (24, -26), (18, 0), (-18, 0)], pc)
    cv.rrect(-27, -32, 27, -22, 3, shade(pc, 1.1))
    return _fin(cv, (0, 0), 1.6)


GRASS = {"rumput": (96, 170, 80), "ilalang": (176, 190, 100), "semak": (60, 130, 70), "rumput_bunga": (96, 170, 80)}


def draw_rumput(v, state, ph):
    col = GRASS[v]
    sw = _s(ph) * 3
    cv = _cv(-50, -80, 50, 4)
    n, h = (9, 36) if v != "ilalang" else (7, 76)
    for k in range(n):
        x = (k - n / 2) * 8
        hh = h * (.6 + .4 * ((k * 7) % 5) / 4)
        cv.poly([(x - 3, 0), (x + 3, 0), (x + sw * hh / 40 + (k - n / 2) * 2, -hh)], shade(col, .85 + .15 * (k % 3) / 2))
    if v == "semak":
        cv.ell(0, -22, 34, 20, col)
    if v == "rumput_bunga":
        for dx, c in ((-18, (250, 220, 60)), (6, (250, 250, 250)), (22, (240, 120, 160))):
            cv.ell(dx, -36, 4, 4, c)
    if v == "ilalang":
        for k in range(4):
            cv.ell((k - 1.5) * 12 + sw * 2, -78 + k % 2 * 4, 3, 9, (240, 236, 220))
    return _fin(cv, (0, 0), 1.4)


# ================================================================= butterfly / dragonfly
KUPU = {"oranye": ((250, 150, 40), (60, 40, 30)), "putih": ((250, 250, 250), (160, 170, 190)),
        "biru": ((90, 150, 240), (30, 40, 80)), "kuning": ((250, 220, 60), (110, 80, 30)),
        "pink": ((246, 130, 180), (120, 50, 90))}


def draw_kupu(v, state, ph):
    c1, c2 = KUPU[v]
    cv = _cv(-30, -30, 30, 30)
    f = abs(math.cos(ph * 2 * math.pi))
    w = 8 + 20 * f
    cv.ell(-w * .55, -9, w * .6, 15, c1); cv.ell(w * .55, -9, w * .6, 15, c1)
    cv.ell(-w * .4, 9, w * .45, 10, shade(c1, .9)); cv.ell(w * .4, 9, w * .45, 10, shade(c1, .9))
    cv.ell(-w * .55, -11, w * .22, 5, c2); cv.ell(w * .55, -11, w * .22, 5, c2)
    cv.rrect(-2.5, -14, 2.5, 14, 2.5, c2)
    cv.line([(0, -14), (-6, -26)], c2, 1); cv.line([(0, -14), (6, -26)], c2, 1)
    return _fin(cv, (0, 0), 1.2)


CAPUNG = {"merah": (220, 50, 40), "biru": (50, 130, 220), "hijau": (60, 180, 100), "kuning": (240, 190, 40)}


def draw_capung(v, state, ph):
    c = CAPUNG[v]
    cv = _cv(-50, -30, 40, 30)
    f = _s(ph * 2)
    wl = (225, 240, 250)
    for dx in (-3, 6):
        cv.ell(dx, -14 - 3 * f, 5, 20, wl); cv.ell(dx, 14 + 3 * f, 5, 20, wl)
        cv.ell(dx, -14 - 3 * f, 5, 20, None, (120, 150, 170), 1) if False else None
    cv.line([(0, 0), (-44, 2)], c, 4)
    cv.ell(0, 0, 8, 5, c); cv.ell(10, 0, 7, 6, shade(c, 1.1))
    cv.ell(15, -2, 3, 3.4, (30, 30, 40))
    return _fin(cv, (0, 0), 1.2)


# ================================================================= chicken / duck / frog / gecko / ant
AYAM = {"jago": ((196, 70, 40), (40, 90, 70), 1.0), "babon": ((200, 150, 80), (150, 100, 50), .9),
        "anak_ayam": ((250, 220, 70), (250, 190, 40), .4), "hitam": ((44, 44, 54), (30, 30, 40), .9)}


def draw_ayam(v, state, ph):
    body, tail, k = AYAM[v]
    cv = _cv(-60, -100, 60, 6)
    walk = state == "walk"
    for lx, o in ((-4, 0), (8, .5)):
        cv.line([(lx, -14), (lx + (_s(ph + o) * 6 if walk else 0), -1)], (240, 180, 60), 3)
    peck = 14 * max(0, _s(ph)) if state == "peck" else 0
    if v == "jago":
        for a in (-2.4, -2.0, -1.6):
            cv.poly([(-14, -30), (-14 + math.cos(a) * 44, -30 + math.sin(a) * 44), (-6, -22)], tail)
    else:
        cv.poly([(-18, -28), (-34, -42), (-22, -20)], tail)
    cv.ell(0, -26, 22, 17, body)
    cv.ell(-4, -26, 14, 9, shade(body, .85))
    cv.ell(20 + peck * .5, -46 + peck, 9, 9, body if v != "jago" else (240, 230, 220))
    cv.poly([(26 + peck * .5, -47 + peck), (36 + peck * .5, -43 + peck), (26 + peck * .5, -41 + peck)], (250, 190, 50))
    if v in ("jago", "babon"):
        cv.ell(19 + peck * .5, -55 + peck, 5, 4, (220, 40, 50)); cv.ell(27 + peck * .5, -38 + peck, 2.5, 4, (220, 40, 50))
    cv.ell(22 + peck * .5, -48 + peck, 1.8, 2, (24, 20, 20))
    return _scale(_fin(cv, (0, 0), 1.5), k)


BEBEK = {"putih": ((250, 250, 248), (250, 160, 40)), "coklat": ((156, 110, 70), (240, 170, 50)),
         "mallard": ((140, 146, 150), (250, 190, 40))}


def draw_bebek(v, state, ph):
    body, beak = BEBEK[v]
    cv = _cv(-60, -90, 60, 6)
    if state != "swim":
        for lx, o in ((-4, 0), (10, .5)):
            cv.line([(lx, -12), (lx + _s(ph + o) * 6, -1)], beak, 3.5)
    cv.poly([(-24, -26), (-42, -34), (-26, -14)], body)
    cv.ell(0, -22, 26, 15, body)
    cv.ell(-4, -24, 15, 8, shade(body, .88))
    cv.poly([(20, -30), (22, -52), (36, -44), (30, -30)], body)
    hd = v == "mallard"
    cv.ell(28, -50, 11, 10, (40, 120, 90) if hd else body)
    cv.poly([(35, -50), (50, -47), (35, -43)], beak)
    cv.ell(30, -52, 2, 2.4, (24, 20, 20))
    return _fin(cv, (0, 0), 1.5)


KATAK = {"hijau": ((80, 170, 70), (200, 230, 150)), "coklat": ((140, 110, 60), (220, 200, 150)), "kuning": ((210, 200, 70), (246, 240, 170))}


def draw_katak(v, state, ph):
    base, belly = KATAK[v]
    cv = _cv(-40, -40, 40, 6)
    jump = state == "hop"
    ext = max(0, _s(ph)) * 10 if jump else 0
    cv.ell(-8, -10, 12 + ext * .3, 7, shade(base, .85))
    cv.line([(-6, -6), (-22 - ext, -2)], shade(base, .85), 5)
    cv.ell(0, -16, 20, 13, base)
    cv.ell(4, -10, 12, 6, belly)
    cv.ell(14, -26, 5, 5.5, base); cv.ell(4, -27, 5, 5.5, base)
    cv.ell(14, -27, 2.3, 2.8, (24, 20, 20)); cv.ell(4, -28, 2.3, 2.8, (24, 20, 20))
    cv.line([(8, -17), (22, -18)], shade(base, .5), 1.3)
    cv.line([(14, -4), (24 + ext * .6, -1)], base, 4)
    return _fin(cv, (0, 0), 1.5)


CICAK = {"abu": ((170, 160, 140), (210, 200, 180)), "coklat": ((140, 106, 76), (200, 170, 130)), "hijau_muda": ((150, 180, 120), (210, 230, 180))}


def draw_cicak(v, state, ph):
    base, belly = CICAK[v]
    cv = _cv(-60, -26, 50, 26)
    cv.line([(-16, 0), (-40, 5 + _s(ph) * 5), (-58, -4 + _s(ph + .3) * 8)], base, 5)
    for lx, o in ((-8, 0), (12, .5)):
        for sg in (-1, 1):
            cv.line([(lx, 0), (lx + _s(ph + o) * 6 * (1 if sg > 0 else -1), sg * 14)], base, 3)
    cv.ell(0, 0, 22, 8, base)
    cv.ell(0, 1, 15, 4, belly)
    cv.ell(26, 0, 10, 7, base)
    cv.ell(31, -3, 1.8, 2, (20, 20, 20))
    return _fin(cv, (0, 0), 1.3)


def draw_semut(v, state, ph):
    c = (36, 28, 24) if v == "hitam" else (170, 60, 30)
    cv = _cv(-14, -10, 14, 6)
    for k in range(3):
        o = ph + k * .33
        cv.line([(-3 + k * 3, -3), (-3 + k * 3 + _s(o) * 2, 2)], c, .8)
    cv.ell(-6, -3, 3, 2.4, c); cv.ell(0, -3, 2.4, 2, c); cv.ell(6, -3.5, 2.6, 2.4, c)
    cv.line([(8, -5), (11, -9)], c, .6)
    return _fin(cv, (0, 0), .8)


# ================================================================= registry
# species -> dict(draw, variants, states (first = idle), move_state, kind (zone), size note)
SPECIES = {
    "kucing": dict(draw=draw_kucing, variants=list(CATS), states=["sit", "walk", "sleep"], zone="ground"),
    "burung": dict(draw=draw_burung, variants=list(BIRDS), states=["perch", "hop", "peck", "fly"], zone="perch"),
    "tupai": dict(draw=draw_tupai, variants=list(TUPAI), states=["idle", "nibble", "run"], zone="ground"),
    "ikan": dict(draw=draw_ikan, variants=list(FISH), states=["swim", "jump"], zone="water"),
    "tikus": dict(draw=draw_tikus, variants=list(TIKUS), states=["idle", "run"], zone="ground"),
    "kecoa": dict(draw=draw_kecoa, variants=list(KECOA), states=["idle", "scurry"], zone="ground"),
    "bunga": dict(draw=draw_bunga, variants=list(FLOWERS), states=["sway"], zone="plant"),
    "kupu_kupu": dict(draw=draw_kupu, variants=list(KUPU), states=["fly"], zone="air"),
    "ayam": dict(draw=draw_ayam, variants=list(AYAM), states=["idle", "walk", "peck"], zone="ground"),
    "bebek": dict(draw=draw_bebek, variants=list(BEBEK), states=["idle", "walk", "swim"], zone="ground_or_water"),
    "katak": dict(draw=draw_katak, variants=list(KATAK), states=["idle", "hop"], zone="ground"),
    "capung": dict(draw=draw_capung, variants=list(CAPUNG), states=["fly"], zone="air"),
    "cicak": dict(draw=draw_cicak, variants=list(CICAK), states=["idle", "walk"], zone="wall"),
    "semut": dict(draw=draw_semut, variants=["hitam", "merah"], states=["walk"], zone="ground"),
    "pohon": dict(draw=draw_pohon, variants=list(TREES), states=["sway"], zone="plant"),
    "tanaman_pot": dict(draw=draw_pot, variants=list(POTS), states=["sway"], zone="pot"),
    "rumput": dict(draw=draw_rumput, variants=list(GRASS), states=["sway"], zone="plant"),
}
for _k, _sp in SPECIES.items():
    _sp["states"] = list(_sp["states"])
# burung "perch" and "hop"/"peck" reuse the standing drawing; the draw fn treats unknown states as standing.
# same for idle/walk states of the others.

FRAMES = 8


@lru_cache(maxsize=4096)
def _sprite_cached(species, variant, state, fi, flip):
    img, piv = SPECIES[species]["draw"](variant, state, fi / FRAMES)
    if flip:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
        piv = (img.width - piv[0], piv[1])
    return img, piv


def sprite(species, variant, state, phase=0.0, flip=False):
    """phase in cycles (any float); quantised to FRAMES frames per cycle."""
    return _sprite_cached(species, variant, state, int(phase * FRAMES) % FRAMES, bool(flip))


def counts():
    return {k: len(v["variants"]) for k, v in SPECIES.items()}


if __name__ == "__main__":
    print(counts(), sum(counts().values()))
