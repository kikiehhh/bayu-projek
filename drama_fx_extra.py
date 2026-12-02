"""Extra staging for Bayu Vlog (BT-40): the reggae angkot of Mas Suzuki, phone/live HUD gags,
sleeping 'Zzz', chase overlay, music cue layer (full-volume DJ tracks, doppler 'passing angkot')
and extra synthesized SFX. All drawings/sounds are original and generated in code."""
from __future__ import annotations

import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BACK_FX = {"angkot_pass", "angkot_window", "angkot_ride", "ghost_shadow"}
FRONT_FX = {"now_playing", "live_hud", "phone_dead", "zzz", "chase", "heart_count", "spray"}
from pathlib import Path

INK = (20, 16, 18)
_FD = Path(__file__).resolve().parent / "drama_assets" / "fonts"
REGGAE = ((226, 44, 44), (250, 206, 40), (40, 160, 70))
# gedung_tua broken windows (world coords, drama_sets_more.set_gedung_tua)
WINDOWS = {"gedung_tua": [(220, 160, 440, 520), (1480, 160, 1700, 520)]}


def _font(path, size):
    try:
        return ImageFont.truetype(str(path), max(8, int(size)))
    except Exception:  # noqa
        return ImageFont.load_default()


# ------------------------------------------------------------------ the angkot
def angkot_sprite(scale, t=0.0, lights=True):
    """Side view of Mas Suzuki's colourful reggae angkot with two big roof speakers. Returns RGBA image
    whose bottom-centre is the road contact point. Base size ~980x520 px at scale 1."""
    Wd, Hd = int(1000 * scale) + 4, int(560 * scale) + 4
    im = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = scale
    ox, base = 10 * s, Hd - 2

    def R(x0, y0, x1, y1, fill, r=0, w=4):
        d.rounded_rectangle([ox + x0 * s, base - y1 * s, ox + x1 * s, base - y0 * s], radius=int(r * s), fill=fill,
                            outline=INK, width=max(1, int(w * s)))
    beat = 0.5 + 0.5 * math.sin(t * 2 * math.pi * 2.1)
    # body (bounces slightly to the bass)
    bob = 4 * beat
    by = 60 + bob
    R(0, by, 980, by + 300, (30, 30, 34), 40, 6)
    for i, c in enumerate(REGGAE):              # reggae stripes
        R(6, by + 40 + i * 50, 974, by + 90 + i * 50, c, 4, 0)
    # windows
    for x0 in (60, 250, 440, 630):
        R(x0, by + 190, x0 + 160, by + 285, (160, 210, 240), 10, 4)
    R(800, by + 170, 960, by + 290, (170, 220, 245), 16, 4)            # windscreen / driver window
    # driver (Mas Suzuki): ash-brown spiky wibu hair + ahoge, gaming headset, hands on a turning wheel
    hx, hy = 880, by + 222
    P = lambda x, y: (ox + x * s, base - y * s)  # noqa: E731
    w_ = max(1, int(3 * s))
    st_ = 22 * math.sin(t * 2 * math.pi / 2.7)
    d.polygon([P(hx - 38, hy - 34), P(hx + 38, hy - 34), P(hx + 30, hy - 66), P(hx - 30, hy - 66)], fill=(214, 40, 52), outline=INK)  # red ONE HEART tee
    d.ellipse([*P(hx - 30, hy + 34), *P(hx + 30, hy - 28)], fill=(196, 140, 98), outline=INK, width=w_)
    spikes = [(-36, 0), (-52, 22), (-32, 26), (-44, 52), (-16, 40), (-10, 70), (6, 44), (22, 66), (24, 38), (50, 46),
              (36, 18), (48, 4), (30, 10), (20, 24), (6, 14), (-8, 24), (-22, 12)]
    d.polygon([P(hx + x, hy + y) for x, y in spikes], fill=(138, 116, 102), outline=INK)
    for x, y in ((-52, 22), (-44, 52), (-10, 70), (22, 66), (50, 46)):
        d.ellipse([*P(hx + x - 4, hy + y + 4), *P(hx + x + 4, hy + y - 4)], fill=(188, 172, 160))
    d.line([P(hx - 2, hy + 66), P(hx + 8, hy + 90), P(hx + 22, hy + 88), P(hx + 16, hy + 78)], fill=(138, 116, 102), width=max(2, int(6 * s)))  # ahoge
    d.arc([*P(hx - 38, hy + 44), *P(hx + 38, hy - 14)], 180, 360, fill=(28, 28, 32), width=max(2, int(8 * s)))
    d.rounded_rectangle([*P(hx - 44, hy + 12), *P(hx - 28, hy - 14)], radius=int(5 * s), fill=(28, 28, 32))
    d.rectangle([*P(hx - 40, hy + 4), *P(hx - 34, hy - 6)], fill=(60, 255, 140))
    wc = (hx + 6, hy - 52)
    d.ellipse([*P(wc[0] - 26, wc[1] + 26), *P(wc[0] + 26, wc[1] - 26)], outline=INK, width=max(2, int(6 * s)))
    for ang in (90, 210, 330):
        a_ = math.radians(ang + st_)
        d.line([P(*wc), P(wc[0] + 24 * math.cos(a_), wc[1] + 24 * math.sin(a_))], fill=INK, width=max(1, int(3 * s)))
    for base_a in (30, 150):
        a_ = math.radians(base_a + st_)
        cx_, cy_ = wc[0] + 26 * math.cos(a_), wc[1] + 26 * math.sin(a_)
        d.ellipse([*P(cx_ - 8, cy_ + 8), *P(cx_ + 8, cy_ - 8)], fill=(196, 140, 98), outline=INK, width=w_)
    # sign + route
    f = _font(_FD / "Poppins-ExtraBold.ttf", 46 * s)
    d.text((ox + 470 * s, base - (by + 140) * s), "ANGKOT GOYANG", font=f, fill=(255, 255, 255), anchor="mm",
           stroke_width=max(1, int(4 * s)), stroke_fill=INK)
    R(330, by + 300, 650, by + 345, (250, 206, 40), 10, 4)
    d.text((ox + 490 * s, base - (by + 322) * s), "KENARI - PASAR", font=_font(_FD / "Poppins-Bold.ttf", 26 * s),
           fill=INK, anchor="mm")
    # two BIG speakers on the roof, cones pulsing with the beat
    for x0 in (90, 640):
        R(x0, by + 300, x0 + 250, by + 470, (40, 36, 40), 14, 5)
        for cx, cy, rr in ((x0 + 125, by + 400, 56), (x0 + 125, by + 330, 20)):
            r2 = rr * (1 + 0.12 * beat)
            d.ellipse([ox + (cx - r2) * s, base - (cy + r2) * s, ox + (cx + r2) * s, base - (cy - r2) * s],
                      fill=(80, 76, 84), outline=INK, width=max(1, int(4 * s)))
            d.ellipse([ox + (cx - r2 * 0.35) * s, base - (cy + r2 * 0.35) * s, ox + (cx + r2 * 0.35) * s, base - (cy - r2 * 0.35) * s],
                      fill=(20, 18, 22))
    if lights:   # disco lamps on the roof edge
        for i in range(8):
            c = REGGAE[(i + int(t * 6)) % 3]
            x = 60 + i * 120
            d.ellipse([ox + (x - 12) * s, base - (by + 312) * s, ox + (x + 12) * s, base - (by + 288) * s], fill=c, outline=INK)
    # wheels
    for cx in (190, 790):
        d.ellipse([ox + (cx - 75) * s, base - 150 * s, ox + (cx + 75) * s, base], fill=(26, 24, 26), outline=INK, width=max(1, int(4 * s)))
        d.ellipse([ox + (cx - 34) * s, base - 109 * s, ox + (cx + 34) * s, base - 41 * s], fill=(170, 170, 176), outline=INK, width=max(1, int(3 * s)))
        a = t * 14
        d.line([ox + (cx + 30 * math.cos(a)) * s, base - (75 + 30 * math.sin(a)) * s, ox + (cx - 30 * math.cos(a)) * s,
                base - (75 - 30 * math.sin(a)) * s], fill=INK, width=max(1, int(4 * s)))
    return im


def _music_notes(d, x, y, t, s, n=4):
    for i in range(n):
        ph = (t * 0.9 + i / n) % 1.0
        nx, ny = x + (i - n / 2) * 70 * s + 30 * s * math.sin(ph * 6), y - ph * 260 * s
        a = int(255 * (1 - ph))
        c = REGGAE[i % 3] + (a,)
        d.ellipse([nx - 14 * s, ny - 10 * s, nx + 14 * s, ny + 10 * s], fill=c, outline=INK + (a,), width=max(1, int(3 * s)))
        d.line([nx + 12 * s, ny, nx + 12 * s, ny - 50 * s], fill=INK + (a,), width=max(1, int(5 * s)))
        d.line([nx + 12 * s, ny - 50 * s, nx + 32 * s, ny - 38 * s], fill=INK + (a,), width=max(1, int(5 * s)))


def draw_back(frame, f, t, u, cam, bg):
    """Back-layer fx (behind the characters), world coords via cam=(cx, cy, z)."""
    cx, cy, z = cam
    k, p = f["kind"], f.get("p") or {}
    W, H = frame.size

    def scr(x, y):
        return (x - cx) * z + W / 2, (y - cy) * z + H / 2
    if k == "angkot_pass":
        x0, x1 = float(p.get("x0", -700)), float(p.get("x1", 2600))
        gy = float(p.get("y", 1010))
        sc = float(p.get("scale", 0.95))
        e = {"out": 1 - (1 - u) ** 2, "in": u * u}.get(p.get("ease"), u)
        x = x0 + (x1 - x0) * e
        spr = angkot_sprite(sc * z, t)
        sx, sy = scr(x, gy)
        frame.alpha_composite(spr, (int(sx - spr.width / 2), int(sy - spr.height))) if frame.mode == "RGBA" else \
            frame.paste(spr, (int(sx - spr.width / 2), int(sy - spr.height)), spr)
        d = ImageDraw.Draw(frame, "RGBA")
        _music_notes(d, sx, sy - spr.height * 0.95, t, z * sc)
    elif k == "ghost_shadow":
        # BT-40 t713u: the ghost is never shown in openings/previews - only her black shadow sliding over the
        # wall, flickering, with two tiny red eye glints. Builds curiosity without spoiling her look.
        import drama_rig as R
        x0, x1 = float(p.get("x0", 300)), float(p.get("x1", 1600))
        gy = float(p.get("y", 980))
        x = x0 + (x1 - x0) * (u * u * (3 - 2 * u))
        flick = 0.35 if (int(t * 17) % 7 in (0, 3)) else 1.0
        layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        sx, sy = scr(x, gy)
        R.draw_character(layer, p.get("ghost", "kunti"), 6.4 * z * float(p.get("scale", 1.15)), sx, sy, dict(expr="normal"))
        a = np.asarray(layer.split()[3]).astype(np.float32) * (0.78 * flick)
        sil = Image.new("RGBA", frame.size, (6, 4, 10, 0))
        sil.putalpha(Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.GaussianBlur(max(1, int(6 * z)))))
        frame.alpha_composite(sil) if frame.mode == "RGBA" else frame.paste(sil, (0, 0), sil)
        if flick > 0.5:
            d = ImageDraw.Draw(frame, "RGBA")
            hx, hy = scr(x, gy - 150 * 1.15)
            for sd in (-1, 1):
                d.ellipse([hx + sd * 12 * z - 3 * z, hy - 3 * z, hx + sd * 12 * z + 3 * z, hy + 3 * z], fill=(255, 30, 30, 200))
    elif k == "angkot_window":
        wins = WINDOWS.get(bg) or [(220, 160, 440, 520), (1480, 160, 1700, 520)]
        sc = float(p.get("scale", 0.32))
        x = -500 + (2420 + 500) * u
        gy = float(p.get("y", 500))
        layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        dl = ImageDraw.Draw(layer, "RGBA")
        # disco light spill + the angkot itself, far away outside
        for i, (a0, b0, a1, b1) in enumerate(wins):
            p0, p1 = scr(a0, b0), scr(a1, b1)
            c = REGGAE[(i + int(t * 5)) % 3]
            dl.rectangle([p0[0], p0[1], p1[0], p1[1]], fill=c + (70,))
        spr = angkot_sprite(sc * z, t)
        sx, sy = scr(x, gy)
        layer.alpha_composite(spr, (int(sx - spr.width / 2), int(sy - spr.height)))
        _music_notes(dl, sx, sy - spr.height, t, z * sc * 1.6, 3)
        mask = Image.new("L", frame.size, 0)
        dm = ImageDraw.Draw(mask)
        for (a0, b0, a1, b1) in wins:
            p0, p1 = scr(a0 + 6, b0 + 6), scr(a1 - 6, b1 - 6)
            dm.rectangle([p0[0], p0[1], p1[0], p1[1]], fill=255)
        frame.paste(layer, (0, 0), Image.fromarray(np.minimum(np.asarray(mask), np.asarray(layer.split()[3]))))
    elif k == "angkot_ride":
        # BT-40 v2: the street really scrolls past (world-locked, continuous): sky, far buildings (slow
        # parallax), near trees + lamp posts (fast), kerb; the windscreen shows the road rushing at us.
        import drama_sets_angkot as SA
        spd = 1100.0
        for (a0, b0, a1, b1) in SA.WINDOWS:
            p0, p1 = scr(a0, b0), scr(a1, b1)
            ww, hh = int(p1[0] - p0[0]), int(p1[1] - p0[1])
            if ww <= 4 or hh <= 4:
                continue
            band = Image.new("RGBA", (ww, hh), (150, 205, 240, 255))
            db = ImageDraw.Draw(band)
            zz = ww / max(1.0, (a1 - a0))      # px per world unit inside this window
            wx0 = a0                             # world x of the window's left edge (continuity across windows)

            def layer(speed, period, draw):
                off = t * spd * speed
                n0 = int(math.floor((wx0 + off) / period)) - 1
                for n in range(n0, n0 + int((a1 - a0) / period) + 3):
                    bx = (n * period - off - wx0) * zz
                    draw(n, bx)

            def far(n, bx):
                hgt = (0.42 + 0.3 * ((n * 37) % 7) / 7) * hh
                col = ((214, 196, 170), (184, 206, 200), (230, 204, 214), (200, 190, 230))[n % 4]
                db.rectangle([bx, hh * 0.78 - hgt, bx + 150 * zz, hh * 0.78], fill=col, outline=INK, width=max(1, int(2 * zz)))
                for r_ in range(2):
                    for c_ in range(2):
                        db.rectangle([bx + (22 + c_ * 64) * zz, hh * 0.78 - hgt + (18 + r_ * 50) * zz,
                                      bx + (62 + c_ * 64) * zz, hh * 0.78 - hgt + (50 + r_ * 50) * zz], fill=(120, 170, 210))
            layer(0.35, 190.0, far)
            db.rectangle([0, hh * 0.78, ww, hh], fill=(96, 96, 104))                       # road
            db.rectangle([0, hh * 0.78, ww, hh * 0.82], fill=(220, 220, 210))              # kerb

            def near(n, bx):
                if n % 3 == 0:   # lamp post
                    db.rectangle([bx, hh * 0.05, bx + 10 * zz, hh * 0.86], fill=(70, 70, 80), outline=INK, width=1)
                    db.ellipse([bx - 14 * zz, hh * 0.02, bx + 24 * zz, hh * 0.12], fill=(250, 230, 150), outline=INK)
                else:            # roadside tree
                    db.rectangle([bx + 30 * zz, hh * 0.45, bx + 46 * zz, hh * 0.86], fill=(110, 80, 50), outline=INK, width=1)
                    db.ellipse([bx - 10 * zz, hh * 0.12, bx + 86 * zz, hh * 0.55], fill=(60, 150, 70) if n % 2 else (80, 170, 80),
                               outline=INK, width=max(1, int(2 * zz)))
            layer(1.0, 260.0, near)
            for i in range(5):   # speed streaks
                yy = hh * (0.18 + 0.15 * i)
                sx0 = (i * 211 - t * spd * 2.0 * zz) % (ww + 240) - 120
                db.line([sx0, yy, sx0 + 90 * zz, yy], fill=(255, 255, 255, 200), width=max(1, int(3 * zz)))
            frame.paste(band, (int(p0[0]), int(p0[1])))
        # windscreen (driver cabin): road with dashes rushing towards the camera
        w0, w1 = scr(1486, 176), scr(1874, 444)
        ww, hh = int(w1[0] - w0[0]), int(w1[1] - w0[1])
        if ww > 4 and hh > 4:
            band = Image.new("RGBA", (ww, hh), (160, 210, 240, 255))
            db = ImageDraw.Draw(band)
            hz = hh * 0.42
            db.polygon([(ww * 0.42, hz), (ww * 0.58, hz), (ww * 1.1, hh), (-ww * 0.1, hh)], fill=(96, 96, 104))
            for i in range(6):
                ph = ((t * 1.6) + i / 6) % 1.0
                y0_ = hz + (hh - hz) * ph ** 2
                y1_ = hz + (hh - hz) * min(1.0, (ph + 0.07)) ** 2
                wd = 2 + 10 * ph
                db.polygon([(ww / 2 - wd * 0.5, y0_), (ww / 2 + wd * 0.5, y0_), (ww / 2 + wd, y1_), (ww / 2 - wd, y1_)], fill=(250, 240, 200))
            for i in range(3):   # passing trees on both sides
                ph = ((t * 0.9) + i / 3) % 1.0
                sc_ = 0.2 + 1.6 * ph ** 2
                for sd in (-1, 1):
                    x_ = ww / 2 + sd * (ww * 0.12 + ww * 0.55 * ph ** 2)
                    y_ = hz + (hh - hz) * ph ** 2
                    db.ellipse([x_ - 26 * sc_, y_ - 70 * sc_, x_ + 26 * sc_, y_ - 20 * sc_], fill=(70, 160, 80), outline=INK)
            frame.paste(band, (int(w0[0]), int(w0[1])))


def draw_front(frame, f, t, u, anchors, fonts):
    """Front overlays in screen space. fonts=(FONT_T, FONT_B, FONT_M)."""
    FT, FB, FM = fonts
    k, p = f["kind"], f.get("p") or {}
    W, H = frame.size
    d = ImageDraw.Draw(frame, "RGBA")
    a_in = min(1.0, u * 6) * min(1.0, (1 - u) * 6) if f["t1"] - f["t0"] > 0.4 else 1.0
    A = int(255 * a_in)

    def txt(xy, s, font, fill, stroke=5, anchor="mm"):
        d.text(xy, s, font=font, fill=fill[:3] + (A,), anchor=anchor, stroke_width=stroke, stroke_fill=INK + (A,))
    if k == "now_playing":
        label = str(p.get("text", ""))[:48]
        slide = min(1.0, u * 5)
        y = -90 + 200 * slide if u < 0.85 else 110 - (u - 0.85) / 0.15 * 200
        fnt = _font(FB, 40)
        tw = d.textlength("NOW PLAYING  " + label, font=fnt)
        x0 = W / 2 - tw / 2 - 90
        d.rounded_rectangle([x0, y - 38, W / 2 + tw / 2 + 40, y + 38], radius=30, fill=(30, 30, 34, 230), outline=REGGAE[1] + (255,), width=5)
        for i in range(5):    # equalizer bars
            hh = 10 + 24 * abs(math.sin(t * 9 + i * 1.3))
            d.rectangle([x0 + 22 + i * 12, y + 22 - hh, x0 + 30 + i * 12, y + 22], fill=REGGAE[i % 3] + (255,))
        d.text((x0 + 100, y), "NOW PLAYING  ", font=fnt, fill=REGGAE[1] + (255,), anchor="lm")
        d.text((x0 + 100 + d.textlength("NOW PLAYING  ", font=fnt), y), label, font=fnt, fill=(255, 255, 255, 255), anchor="lm")
    elif k == "live_hud":
        v = int(p.get("viewers", 2))
        x0, y0 = 40, 100
        d.rounded_rectangle([x0, y0, x0 + 132, y0 + 56], radius=14, fill=(230, 30, 40, A), outline=INK + (A,), width=4)
        txt((x0 + 66, y0 + 28), "LIVE", _font(FT, 40), (255, 255, 255), 3)
        d.rounded_rectangle([x0 + 146, y0, x0 + 340, y0 + 56], radius=14, fill=(20, 20, 24, int(200 * a_in)))
        d.ellipse([x0 + 160, y0 + 16, x0 + 196, y0 + 40], outline=(255, 255, 255, A), width=4)
        d.ellipse([x0 + 172, y0 + 22, x0 + 184, y0 + 34], fill=(255, 255, 255, A))
        txt((x0 + 270, y0 + 28), f"{v} nonton", _font(FB, 30), (255, 255, 255), 2)
        if p.get("subs") is not None:
            txt((x0 + 170, y0 + 92), f"{int(p['subs'])} subscriber", _font(FB, 30), (255, 214, 70), 4)
    elif k == "heart_count":
        pop = min(1.0, u * 5)
        txt((W - 420, 300 - u * 80), str(p.get("text", "+1 PENONTON!")), _font(FT, int(80 * pop) + 1), (255, 120, 160), 7)
    elif k == "phone_dead":
        cx, cy = W / 2, H / 2 - 40
        g = random.Random(int(t * 24))
        d.rectangle([0, 0, W, H], fill=(0, 0, 0, int(110 * a_in)))
        d.rounded_rectangle([cx - 150, cy - 260, cx + 150, cy + 260], radius=36, fill=(16, 16, 20, A), outline=(200, 200, 210, A), width=8)
        for i in range(8):     # glitch bars
            yy = cy - 220 + g.random() * 440
            d.rectangle([cx - 130, yy, cx + 130, yy + 6 + g.random() * 14], fill=(g.choice([200, 60, 255]), 40, g.choice([60, 220]), int(160 * a_in)))
        txt((cx, cy - 40), str(p.get("text", "LIVE TERPUTUS")), _font(FT, 46), (255, 80, 80), 5)
        txt((cx, cy + 40), "0 nonton", _font(FB, 34), (255, 255, 255), 3)
    elif k == "zzz" and p.get("who") in anchors:
        hx, hy = anchors[p["who"]]["head"]
        for i in range(3):
            ph = (u * 3 + i / 3) % 1.0
            txt((hx + 90 + i * 40 + 20 * math.sin(ph * 6), hy - 80 - ph * 160), "Z", _font(FT, 50 + i * 16), (180, 210, 255), 5)
    elif k == "chase":
        rnd = random.Random(int(t * 24))
        d.rectangle([0, 0, W, H], fill=(120, 0, 10, int(50 * a_in)))
        for i in range(26):
            y = rnd.uniform(0, H)
            x = rnd.uniform(-200, W)
            d.line([x, y, x + rnd.uniform(200, 500), y], fill=(255, 255, 255, int(120 * a_in)), width=int(rnd.uniform(2, 6)))
        if p.get("text"):
            txt((W / 2, 140), str(p["text"]), _font(FT, 96), (255, 60, 60), 8)
    elif k == "spray" and p.get("who") in anchors:
        hx, hy = anchors[p["who"]].get("hand_r", anchors[p["who"]]["head"])
        rnd = random.Random(5)
        for i in range(30):
            vx, vy = rnd.uniform(200, 800), rnd.uniform(-500, -100)
            tt = (u * 2 + i / 30) % 1.0
            px, py = hx + vx * tt * 0.8, hy + vy * tt + 700 * tt * tt
            r = rnd.uniform(6, 13)
            d.ellipse([px - r, py - r * 1.2, px + r, py + r * 1.2], fill=(150, 200, 250, 220), outline=(30, 60, 110, 255), width=2)


# ------------------------------------------------------------------ audio
def make_sfx(name, SR=44100):
    rng = np.random.default_rng(abs(hash(name)) % 997)

    def tt(d):
        return np.arange(int(SR * d)) / SR

    def tone(f, d, kind="sine"):
        ph = 2 * np.pi * np.cumsum(np.broadcast_to(np.asarray(f, float), (int(SR * d),))) / SR
        return (2 * ((ph / (2 * np.pi)) % 1) - 1) if kind == "saw" else (np.sign(np.sin(ph)) if kind == "square" else np.sin(ph))
    if name == "ghost_reveal":   # creepy reveal: reversed breathy swell + low drone + detuned high screech
        d = 2.4
        x = tt(d)
        breath = rng.standard_normal(len(x)) * (x / d) ** 2.5
        drone = tone(46, d, "saw") * 0.5 + tone(46.7, d, "saw") * 0.5
        screech = (tone(1720 + 60 * np.sin(2 * np.pi * 7 * x), d) + tone(1810, d)) * np.clip((x - 1.6) / 0.15, 0, 1) * np.exp(-np.clip(x - 1.75, 0, None) / 0.35)
        return 0.22 * breath + 0.18 * drone * np.minimum(1, x / 0.4) + 0.16 * screech
    if name == "horn":       # 'tin tiiin' angkot klakson
        out = np.zeros(int(SR * 1.0))
        for s0, d in ((0.0, 0.18), (0.3, 0.55)):
            x = tone(415, d, "square") + tone(523, d, "square")
            out[int(s0 * SR):int(s0 * SR) + len(x)] += x * np.minimum(1, (d - tt(d)) / 0.02)
        return 0.18 * out
    if name == "engine":
        d = 2.2
        f = 38 + 20 * np.minimum(1, tt(d) / 1.2)
        x = tone(f, d, "saw") + 0.5 * tone(f * 2.02, d, "saw")
        return 0.25 * x * (0.6 + 0.4 * np.sin(2 * np.pi * 9 * tt(d))) * np.minimum(1, tt(d) / 0.2) * np.minimum(1, (d - tt(d)) / 0.3)
    if name == "brake":
        d = 0.9
        return 0.25 * tone(2300 + 300 * np.sin(2 * np.pi * 13 * tt(d)), d) * np.minimum(1, (d - tt(d)) / 0.2)
    if name == "record_scratch":
        d = 0.5
        f = 300 + 1500 * np.abs(np.sin(2 * np.pi * 3 * tt(d)))
        return 0.3 * (tone(f, d, "saw") * 0.4 + rng.standard_normal(len(tt(d))) * 0.6) * np.exp(-tt(d) / 0.25)
    if name in ("phone_off", "phone_on"):
        notes = (1318, 988, 659) if name == "phone_off" else (659, 988, 1318)
        out = np.zeros(int(SR * 0.9))
        for i, fr in enumerate(notes):
            x = tone(fr, 0.2) * np.exp(-tt(0.2) / 0.08)
            out[int(i * 0.22 * SR):int(i * 0.22 * SR) + len(x)] += x
        return 0.35 * out
    if name == "snore":     # 'grookk... fiuuu'
        d = 2.0
        t_ = tt(d)
        inhale = (t_ < 1.0) * rng.standard_normal(len(t_)) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 34 * t_)))
        exhale = (t_ >= 1.1) * tone(900 - 300 * np.clip(t_ - 1.1, 0, 1), d) * 0.5
        e = np.sin(np.pi * np.clip(t_ / 1.0, 0, 1)) + np.sin(np.pi * np.clip((t_ - 1.1) / 0.9, 0, 1))
        return 0.3 * (inhale * 0.6 + exhale) * e
    if name == "scream_f":  # ghost shriek + 'hihihi'
        d = 1.6
        t_ = tt(d)
        f = 900 + 500 * np.sin(2 * np.pi * 7 * t_) * (t_ < 0.7) + 1300 * (t_ >= 0.7)
        gate = np.where(t_ < 0.7, 1.0, (np.sin(2 * np.pi * 6 * t_) > 0).astype(float))
        x = tone(f, d, "saw") * 0.4 + tone(f * 1.5, d) * 0.4
        y = x * gate * np.minimum(1, t_ / 0.05) * np.minimum(1, (d - t_) / 0.2)
        k = int(0.09 * SR)   # cheap echo
        y[k:] += 0.45 * y[:-k]
        return 0.22 * y
    if name == "heartbeat":
        out = np.zeros(int(SR * 1.6))
        for s0 in (0.0, 0.25, 0.8, 1.05):
            x = tone(55 + 40 * np.exp(-tt(0.18) * 30), 0.18) * np.exp(-tt(0.18) / 0.06)
            out[int(s0 * SR):int(s0 * SR) + len(x)] += x
        return 0.6 * out
    if name == "run_steps":
        out = np.zeros(int(SR * 2.0))
        s0 = 0.0
        while s0 < 1.9:
            x = rng.standard_normal(int(SR * 0.06)) * np.exp(-tt(0.06) / 0.015)
            out[int(s0 * SR):int(s0 * SR) + len(x)] += x
            s0 += 0.16
        return 0.3 * out
    return None


def build_cue_layer(cues, N, SR, load_music):
    """cues: list of dict(t0, t1, track, gain, mode). Returns (layer, active_mask). 'pass' = a car passing:
    quiet -> FULL -> quiet over the cue with a small doppler pitch drop."""
    layer = np.zeros(N, np.float32)
    active = np.zeros(N, np.float32)
    cache = {}
    for c in cues:
        if not c.get("track"):
            continue
        s0, s1 = int(c["t0"] * SR), min(N, int(c["t1"] * SR))
        n = s1 - s0
        if n <= 0:
            continue
        if c["track"] not in cache:
            cache[c["track"]] = load_music(c["track"])
        m = cache[c["track"]]
        off = int(float(c.get("offset") or 0.0) * SR)
        if 0 < off < len(m) - SR:
            m = m[off:]
        if c.get("mode") == "pass":
            u = np.linspace(0, 1, n)
            rate = 1.035 - 0.07 * (1 / (1 + np.exp(-(u - 0.5) * 12)))        # doppler: higher -> lower
            idx = np.cumsum(rate)
            idx = idx % (len(m) - 2)
            seg = np.interp(idx, np.arange(len(m)), m).astype(np.float32)
            env = 0.06 + 0.94 * np.exp(-((u - 0.5) / 0.2) ** 2)                # redup - FULL - redup
        else:
            seg = np.resize(m, n).astype(np.float32)
            env = np.ones(n, np.float32)
            f = min(n // 2, int(0.08 * SR))
            if f:
                env[:f] = np.linspace(0, 1, f)
                env[-f:] = np.linspace(1, 0, f)
        layer[s0:s1] += seg * env * float(c.get("gain", 0.9))
        active[s0:s1] = np.maximum(active[s0:s1], env)
    return layer, active


def ghost_silhouette(img, cid, ppu, x, y, alpha=0.85, blur=8, eyes=True, marks=True):
    """BT-40 t713u: mystery treatment for thumbnails/openings - the ghost only as a dark blurred shadow with two
    red pin-prick eyes and a '??', never her actual face."""
    import drama_rig as R
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    R.draw_character(layer, cid, ppu, x, y, dict(expr="normal"))
    a = np.asarray(layer.split()[3]).astype(np.float32) * alpha
    bb = layer.getbbox()
    sil = Image.new("RGBA", img.size, (6, 4, 12, 0))
    sil.putalpha(Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur)))
    img.paste(sil, (0, 0), sil) if img.mode != "RGBA" else img.alpha_composite(sil)
    if bb and (eyes or marks):
        d = ImageDraw.Draw(img, "RGBA")
        hx, hy = (bb[0] + bb[2]) / 2, bb[1] + (bb[3] - bb[1]) * 0.11
        if eyes:
            for sd in (-1, 1):
                ex = hx + sd * ppu * 4.6
                d.ellipse([ex - ppu * 0.9, hy - ppu * 0.6, ex + ppu * 0.9, hy + ppu * 0.6], fill=(255, 30, 30, 230))
        if marks:
            f = ImageFont.truetype(str(Path(__file__).with_name("drama_assets") / "fonts" / "Poppins-ExtraBold.ttf"), int(ppu * 16)) \
                if (Path(__file__).with_name("drama_assets") / "fonts" / "Poppins-ExtraBold.ttf").is_file() else ImageFont.load_default()
            d.text((hx, bb[1] + (bb[3] - bb[1]) * 0.42), "??", font=f, fill=(255, 255, 255, 240), anchor="mb", stroke_width=int(ppu * 0.9),
                   stroke_fill=(20, 10, 20))
    return img
