"""LAMBORGINI angkot (BT-40 v2): one drawing used by every exterior shot and the parked prop.

Side view, front = RIGHT. Proper minivan body: white roof cap + rack, hood, slanted windshield, door seams,
wheel arches, bumpers, lights, side mirror, reggae stripes, big 'LAMBORGINI' text. Maroon seat backs are visible
through the windows in the same layout as the interior POV (front pair behind the driver, bench in the middle,
long rear bench), and Mas Suzuki drives (spiky ash-brown hair, headset, Santa mustache, ONE HEART tee).
Returns an RGBA image whose bottom-centre is the road contact point.
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

INK = (20, 16, 18)
_FD = Path(__file__).resolve().parent / "drama_assets" / "fonts"
REGGAE = ((226, 44, 44), (250, 206, 40), (40, 160, 70))
BODY = (30, 32, 40)
BODY_HI = (58, 62, 78)
ROOF = (232, 232, 236)
SEAT = (150, 40, 62)
SEAT_HI = (186, 66, 88)
GLASS = (146, 204, 236)

# world design units (y up): total drawing 1000 x 680
W0, H0 = 1000, 680
SS = 2   # supersampling


def _font(name, size):
    try:
        return ImageFont.truetype(str(_FD / name), max(8, int(size)))
    except Exception:  # noqa
        return ImageFont.load_default()


# windows (design units): (x0, x1) with the glass between y 328..452; the driver window is slanted at the front
WIN_Y0, WIN_Y1 = 328, 452
REAR_WIN = (58, 226)
MID_WIN = (262, 478)
B_WIN = (514, 640)
DRV_WIN = (672, 792)
WINDSHIELD = [(796, 452), (872, 336), (862, 330), (796, 330)]
BELT = 326          # beltline (top of the lower body)
ROOF_Y = 470


def angkot_sprite(scale, t=0.0, lights=True, doors=None, split=False, driver=True):
    s = float(scale)
    k = s * SS
    Wd, Hd = int(W0 * k) + 8, int(H0 * k) + 8
    ox, base = 14 * k, Hd - 4 * k
    im = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lw = max(1, int(4 * k))

    def P(x, y):
        return (ox + x * k, base - y * k)

    def poly(pts, fill, ol=INK, w=4):
        d.polygon([P(*q) for q in pts], fill=fill)
        if ol:
            d.line([P(*q) for q in list(pts) + [pts[0]]], fill=ol, width=max(1, int(w * k)), joint="curve")

    def rr(x0, y0, x1, y1, fill, r=0, w=4, ol=INK):
        d.rounded_rectangle([ox + x0 * k, base - y1 * k, ox + x1 * k, base - y0 * k], radius=int(r * k), fill=fill,
                            outline=ol, width=max(1, int(w * k)) if ol else 0)

    def ell(cx, cy, rx, ry, fill, ol=INK, w=3):
        d.ellipse([ox + (cx - rx) * k, base - (cy + ry) * k, ox + (cx + rx) * k, base - (cy - ry) * k], fill=fill,
                  outline=ol, width=max(1, int(w * k)) if ol else 0)

    beat = 0.5 + 0.5 * math.sin(t * 2 * math.pi * 2.1)
    bob = 3.0 * beat           # body lifts a little on the kick (wheels stay on the road)

    # ground shadow
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([ox + 10 * k, base - 12 * k, ox + 960 * k, base + 10 * k], fill=(0, 0, 0, 70))
    im.alpha_composite(sh)
    d = ImageDraw.Draw(im)

    # ---- wheels first (behind the body sills)
    wheels = (200, 760)
    for cx in wheels:
        ell(cx, 64, 64, 64, (24, 22, 26), INK, 4)

    # ---- body silhouette (lower body + cab)
    y0b = 42 + bob
    lower = [(26, y0b + 16), (34, y0b), (924, y0b), (936, y0b + 22), (938, 230 + bob), (926, 308 + bob),
             (864, 322 + bob), (24, 322 + bob), (22, 90)]
    poly(lower, BODY, INK, 5)
    # cab: rear wall, roof, windshield pillar
    cab = [(24, 322 + bob), (22, 440 + bob), (36, ROOF_Y + bob - 8), (70, ROOF_Y + bob), (792, ROOF_Y + bob),
           (876, 334 + bob), (864, 322 + bob)]
    poly(cab, BODY, INK, 5)
    # glossy light panel on the lower body
    d.polygon([P(40, 300 + bob), P(860, 300 + bob), P(860, 310 + bob), P(40, 310 + bob)], fill=BODY_HI)

    # ---- reggae stripes (over the wheel arches line) + text panel
    for i, c in enumerate(REGGAE):
        rr(26, 150 + bob + i * 22, 934, 170 + bob + i * 22, c, 0, 0, None)
    # wheel arches (cut into the body, over the stripes)
    for cx in wheels:
        d.pieslice([ox + (cx - 78) * k, base - (64 + 78) * k, ox + (cx + 78) * k, base - (64 - 78) * k], 180, 360,
                   fill=(14, 12, 16), outline=INK, width=lw)
        d.rectangle([ox + (cx - 79) * k, base - 44 * k, ox + (cx + 79) * k, base - 0 * k], fill=(0, 0, 0, 0))
    # redraw wheels over arches
    for cx in wheels:
        ell(cx, 64, 62, 62, (26, 24, 28), INK, 4)
        ell(cx, 64, 34, 34, (178, 180, 188), INK, 3)
        ell(cx, 64, 14, 14, (90, 92, 100), INK, 2)
        a0 = t * 14
        for j in range(5):
            a = a0 + j * 2 * math.pi / 5
            d.line([P(cx, 64), P(cx + 31 * math.cos(a), 64 + 31 * math.sin(a))], fill=INK, width=max(1, int(3 * k)))
    # sills: re-draw bottom edge trim above wheels bottom
    rr(30, 38 + bob, 930, 54 + bob, (20, 20, 24), 6, 3)

    # ---- sliding door seams + handle
    for x in (240, 522):
        d.line([P(x, 322 + bob), P(x, 70 + bob)], fill=(10, 10, 14), width=max(1, int(3 * k)))
    d.line([P(240, 70 + bob), P(522, 70 + bob)], fill=(10, 10, 14), width=max(1, int(3 * k)))
    rr(488, 280 + bob, 512, 290 + bob, (190, 190, 196), 3, 2)
    rr(770, 280 + bob, 792, 290 + bob, (190, 190, 196), 3, 2)       # driver door handle
    d.line([P(660, 322 + bob), P(660, 70 + bob)], fill=(10, 10, 14), width=max(1, int(3 * k)))

    # ---- the big text: LAMBORGINI (sic) on the side panel, ANGKOT GOYANG on the yellow stripe
    fL = _font("Poppins-ExtraBold.ttf", 74 * k)
    d.text(P(480, 246 + bob), "LAMBORGINI", font=fL, fill=(255, 255, 255), anchor="mm",
           stroke_width=max(2, int(6 * k)), stroke_fill=INK)
    fA = _font("Poppins-ExtraBold.ttf", 17 * k)
    d.text(P(480, 181 + bob), "ANGKOT GOYANG", font=fA, fill=INK, anchor="mm")

    # ---- windows (glass) with seats / driver clipped inside
    def glass_poly(x0, x1, slant=False):
        top = ROOF_Y - 18 + bob if not slant else ROOF_Y - 18 + bob
        if slant:
            return [(x0, BELT + 6 + bob), (x1 + 4, BELT + 6 + bob), (x1 + 4, WIN_Y1 + bob), (x0, WIN_Y1 + bob)]
        return [(x0, BELT + 6 + bob), (x1, BELT + 6 + bob), (x1, WIN_Y1 + bob), (x0, WIN_Y1 + bob)]

    wins = [(REAR_WIN, False), (MID_WIN, False), (B_WIN, False), (DRV_WIN, True)]
    inner = Image.new("RGBA", im.size, (0, 0, 0, 0))
    di = ImageDraw.Draw(inner)
    mask = Image.new("L", im.size, 0)
    dm = ImageDraw.Draw(mask)
    for (x0, x1), sl in wins:
        pts = [P(*q) for q in glass_poly(x0, x1, sl)]
        dm.polygon(pts, fill=255)
    # windshield (slanted)
    ws = [(796, BELT + 6 + bob), (864, BELT + 6 + bob), (872, 336 + bob), (792, WIN_Y1 + bob)]
    dm.polygon([P(*q) for q in ws], fill=255)
    # interior backdrop: warm cabin tone + ceiling shade at the top
    di.rectangle([0, 0, im.width, im.height], fill=(92, 64, 70, 255))
    di.rectangle([0, base - (WIN_Y1 + bob) * k, im.width, base - (WIN_Y1 - 22 + bob) * k], fill=(200, 196, 188, 255))  # headliner

    def ie(cx, cy, rx, ry, fill, ol=INK):
        di.ellipse([ox + (cx - rx) * k, base - (cy + ry) * k, ox + (cx + rx) * k, base - (cy - ry) * k], fill=fill,
                   outline=ol, width=max(1, int(3 * k)))

    def ir(x0, y0, x1, y1, fill, r=8, ol=INK):
        di.rounded_rectangle([ox + x0 * k, base - y1 * k, ox + x1 * k, base - y0 * k], radius=int(r * k), fill=fill,
                             outline=ol, width=max(1, int(3 * k)))
    # seats seen through the windows (same layout as the interior POV):
    # rear bench (backrest + headrests), middle bench, front pair behind the driver
    sway = 3 * math.sin(t * 5.0)
    for hx in (100, 168):
        ir(hx - 26, BELT + 6 + bob, hx + 26, 410 + bob, SEAT, 12)
        ir(hx - 17, 410 + bob, hx + 17, 438 + bob, SEAT_HI, 10)
    for hx in (320, 400, 464):
        ir(hx - 26, BELT + 6 + bob, hx + 26, 404 + bob, SEAT, 12)
        ir(hx - 15, 404 + bob, hx + 15, 430 + bob, SEAT_HI, 10)
    # a grab rail along the ceiling
    di.line([P(60, 442 + bob), P(792, 442 + bob)], fill=(200, 200, 206), width=max(1, int(4 * k)))
    for hx in (560, 604):
        ir(hx - 22, BELT + 6 + bob, hx + 22, 400 + bob, SEAT, 12)
        ir(hx - 14, 400 + bob, hx + 14, 426 + bob, SEAT_HI, 10)
    # DRIVER: Mas Suzuki (compact), hands on the wheel, wheel turning with the road
    ir(hx - 54, BELT + 6 + bob, hx - 4, 392 + bob, (60, 30, 40), 10)     # his seat back (darker)
    if driver:  # parked prop: empty driver seat (Suzuki stands outside / boards)
        hx, hy = 744, 388 + bob + 2 * math.sin(t * 9)
        poly_ = lambda pts, fill, ol=INK: di.polygon([P(*q) for q in pts], fill=fill, outline=ol)  # noqa: E731
        poly_([(hx - 28, BELT + 6 + bob), (hx + 34, BELT + 6 + bob), (hx + 28, hy - 22), (hx - 22, hy - 22)], (214, 40, 52))
        ie(hx + 2, hy, 25, 27, (196, 140, 98))
        spikes = [(-26, -4), (-36, 14), (-22, 18), (-32, 38), (-10, 28), (-6, 50), (6, 32), (18, 48), (18, 26), (36, 32), (26, 8),
                  (30, -4), (20, 6), (10, 14), (-2, 8), (-12, 16)]
        poly_([(hx + 2 + x, hy + y + 8) for x, y in spikes], (138, 116, 102))
        di.arc([*P(hx - 22, hy + 22), *P(hx + 26, hy - 14)], 180, 360, fill=(28, 28, 32), width=max(2, int(6 * k)))   # headset
        ir(hx - 32, hy - 18, hx - 20, hy + 2, (28, 28, 32), 5, (28, 28, 32))
        ie(hx + 12, hy - 11, 15, 5, (255, 255, 255), INK)       # santa moustache
        st_ = 24 * math.sin(t * 2 * math.pi / 2.7)
        wc = (hx + 52, hy - 36)
        di.ellipse([*P(wc[0] - 8, wc[1] + 28), *P(wc[0] + 8, wc[1] - 28)], outline=INK, width=max(2, int(5 * k)))
        for ang in (90, 210, 330):
            a_ = math.radians(ang + st_)
            di.line([P(*wc), P(wc[0] + 3 * math.cos(a_), wc[1] + 26 * math.sin(a_))], fill=INK, width=max(1, int(3 * k)))
        ie(wc[0] - 2, wc[1] + 24 * math.cos(math.radians(st_)), 7, 7, (196, 140, 98))
    inner.putalpha(mask)
    im.alpha_composite(inner)
    d = ImageDraw.Draw(im)
    # glass sheen + frames
    for (x0, x1), sl in wins:
        pts = glass_poly(x0, x1, sl)
        d.line([P(*q) for q in pts + [pts[0]]], fill=INK, width=max(1, int(4 * k)))
        d.line([P(x0 + 14, WIN_Y1 - 8 + bob), P(x0 + 44, BELT + 24 + bob)], fill=(255, 255, 255, 150), width=max(1, int(5 * k)))
        d.line([P(x0 + 26, WIN_Y1 - 8 + bob), P(x0 + 50, BELT + 40 + bob)], fill=(255, 255, 255, 110), width=max(1, int(3 * k)))
    d.line([P(*q) for q in ws + [ws[0]]], fill=INK, width=max(1, int(4 * k)))
    d.line([P(814, WIN_Y1 - 10 + bob), P(846, BELT + 30 + bob)], fill=(255, 255, 255, 140), width=max(1, int(5 * k)))

    # ---- white roof cap (curved) + rack + roof gear
    cap = [(34, ROOF_Y - 10 + bob), (60, ROOF_Y + 16 + bob), (800, ROOF_Y + 16 + bob), (880, 340 + bob), (856, 330 + bob),
           (792, 452 + bob), (70, 454 + bob), (36, 440 + bob)]
    poly(cap, ROOF, INK, 5)
    d.line([P(70, ROOF_Y + 9 + bob), P(796, ROOF_Y + 9 + bob)], fill=(200, 200, 206), width=max(1, int(3 * k)))
    rack_y = ROOF_Y + 16 + bob
    for x in (90, 240, 390, 540, 690):
        d.line([P(x, rack_y), P(x, rack_y + 14)], fill=(70, 70, 78), width=max(2, int(5 * k)))
    d.line([P(80, rack_y + 14), P(790, rack_y + 14)], fill=(70, 70, 78), width=max(2, int(6 * k)))
    # two big speakers (cones pulse with the beat)
    for x0 in (96, 430):
        rr(x0, rack_y + 14, x0 + 220, rack_y + 164, (36, 34, 40), 14, 5)
        d.line([P(x0 + 10, rack_y + 156), P(x0 + 210, rack_y + 156)], fill=(78, 74, 86), width=max(1, int(3 * k)))
        for cx, cy, r_ in ((x0 + 110, rack_y + 60, 44), (x0 + 110, rack_y + 128, 18)):
            r2 = r_ * (1 + 0.12 * beat)
            ell(cx, cy, r2, r2, (84, 80, 90), INK, 4)
            ell(cx, cy, r2 * 0.38, r2 * 0.38, (18, 16, 20), INK, 2)
        rr(x0 + 94, rack_y + 142, x0 + 126, rack_y + 154, (250, 206, 40), 3, 2)
    # route board + disco lamp bar at the front of the roof
    rr(668, rack_y + 14, 800, rack_y + 62, (250, 206, 40), 8, 4)
    d.text(P(734, rack_y + 38), "KENARI-PASAR", font=_font("Poppins-Bold.ttf", 15 * k), fill=INK, anchor="mm")
    if lights:
        for i in range(9):
            c = REGGAE[(i + int(t * 6)) % 3]
            ell(80 + i * 90, ROOF_Y - 2 + bob, 9, 7, c, INK, 2)
        for i in range(3):
            c = REGGAE[(i + int(t * 8)) % 3]
            ell(690 + i * 46, rack_y + 76, 12, 12, c, INK, 2)
            ell(690 + i * 46, rack_y + 76, 5, 5, (255, 255, 255), None, 0)

    # ---- front: hood, headlight, grille, bumper; rear: taillight + bumper; mirror
    poly([(868, 322 + bob), (926, 308 + bob), (938, 230 + bob), (900, 230 + bob), (862, 322 + bob)], BODY_HI, INK, 3)
    ell(922, 214 + bob, 12, 20, (255, 244, 184), INK, 3)
    d.line([P(880, 120 + bob), P(932, 120 + bob)], fill=(120, 120, 130), width=max(1, int(3 * k)))
    for yy in (136, 152, 168):
        d.line([P(900, yy + bob), P(934, yy + bob)], fill=(20, 20, 26), width=max(1, int(3 * k)))
    rr(868, 56 + bob, 946, 84 + bob, (200, 200, 208), 8, 4)             # front bumper (chrome)
    rr(8, 56 + bob, 62, 82 + bob, (200, 200, 208), 8, 4)                # rear bumper
    rr(24, 232 + bob, 44, 296 + bob, (226, 44, 44), 5, 3)               # taillight
    rr(24, 206 + bob, 44, 228 + bob, (250, 206, 40), 5, 3)
    rr(810, 340 + bob, 850, 372 + bob, BODY, 8, 4)                      # side mirror
    d.line([P(806, 352 + bob), P(792, 346 + bob)], fill=INK, width=max(1, int(4 * k)))
    # plate
    rr(70, 96 + bob, 150, 124 + bob, (250, 246, 230), 4, 2)
    d.text(P(110, 110 + bob), "L 1234 GS", font=_font("Poppins-Bold.ttf", 11 * k), fill=INK, anchor="mm")

    # ---- t772u: animated sliding / driver doors (0 closed .. 1 fully open)
    door_im = Image.new("RGBA", im.size, (0, 0, 0, 0))
    doors = doors or {}
    g_amt = max(0.0, min(1.0, float(doors.get("geser", doors.get("slide", 0)) or 0)))
    d_amt = max(0.0, min(1.0, float(doors.get("supir", doors.get("driver", 0)) or 0)))

    def _box(x0, y0, x1, y1):
        """Design (x right, y up) -> pixel box (left, top, right, bottom)."""
        return [int(ox + x0 * k), int(base - y1 * k), int(ox + x1 * k), int(base - y0 * k)]

    def _open_door(x0, x1, y0, y1, amt, direction):
        """Slide the door panel (`direction` -1 = rear/left, +1 = front/right). Paint a dark cabin in the gap."""
        if amt < 0.02:
            return
        box = _box(x0, y0, x1, y1)
        L, T, R, B = box
        # pad a little so the seam is included
        pad = max(2, int(3 * k))
        L, T, R, B = L - pad, T - pad, R + pad, B + pad
        L = max(0, L); T = max(0, T); R = min(im.width, R); B = min(im.height, B)
        if R - L < 8 or B - T < 8:
            return
        panel = im.crop((L, T, R, B)).copy()
        shift = int(direction * amt * (R - L) * 0.82)
        # cabin interior in the opening
        cab = ImageDraw.Draw(im)
        cab.rectangle([L + pad, T + pad, R - pad, B - pad], fill=(28, 22, 26, 255), outline=INK)
        # floor step + a maroon seat hint so it reads as "inside"
        step_y = B - int(36 * k)
        cab.rectangle([L + pad, step_y, R - pad, B - pad], fill=(50, 46, 48, 255))
        cab.rectangle([L + int((R - L) * 0.2), T + int(20 * k), R - int((R - L) * 0.25), step_y],
                      fill=(136, 36, 46, 255), outline=INK)
        cab.rectangle([L + int((R - L) * 0.28), T + int(8 * k), R - int((R - L) * 0.32), T + int(28 * k)],
                      fill=(186, 66, 88, 255), outline=INK)
        # paste the sliding panel (clipped)
        dest = (L + shift, T)
        im.paste(panel, dest, panel)
        # door layer (just the moving panel + a rim) for occlusion in front of the character
        door_im.paste(panel, dest, panel)
        dd = ImageDraw.Draw(door_im)
        dd.rectangle([dest[0], T, dest[0] + (R - L), B], outline=INK + (255,), width=max(2, int(4 * k)))

    if g_amt or d_amt:
        d = ImageDraw.Draw(im)   # noqa: keep after composites
        _open_door(240, 522, 70, 452, g_amt, -1)    # sliding passenger door -> slides rearward
        _open_door(660, 800, 70, 452, d_amt, +1)    # driver door -> slides / swings forward

    out = im.resize((int(Wd / SS), int(Hd / SS)), Image.LANCZOS)
    if split:
        return out, door_im.resize(out.size, Image.LANCZOS)
    return out


# Parked layout (world px, y down). x is the left edge, y is the wheel contact, matching `_angkot_parked`.
PARK_SCALE = 1.45          # door/window taller than a standing character
PARKED = {
    "jalan_angkot": (470, 1030, 1.0),
    "rumah_suzuki": (690, 1060, 0.85),
}
# design-unit door apertures (x right, y up)
DOOR_DESIGN = {
    "geser": (240, 70, 522, 452),
    "pintu_geser": (240, 70, 522, 452),
    "supir": (660, 70, 800, 452),
    "pintu_supir": (660, 70, 800, 452),
}


def sprite_metrics(scale):
    s = float(scale)
    k = s * SS
    Wd, Hd = int(W0 * k) + 8, int(H0 * k) + 8
    fw, fh = int(Wd / SS), int(Hd / SS)
    ox, base = 14 * s, (Hd - 4 * k) / SS
    return dict(fw=fw, fh=fh, ox=ox, base=base, s=s)


def parked_paste(x, y, s=1.0):
    """Top-left of the parked sprite in world px, plus metrics at the komplek park scale."""
    sc = PARK_SCALE * s
    m = sprite_metrics(sc)
    px = int(x - 14 * sc)
    py = int(y - m["fh"])
    return px, py, m, sc


def door_world(bg, which="geser"):
    """Door aperture in world px (x0, y0, x1, y1), y down. None if this set has no parked angkot."""
    park = PARKED.get(bg)
    if not park:
        return None
    x, y, s = park
    px, py, m, sc = parked_paste(x, y, s)
    key = which if which in DOOR_DESIGN else ("geser" if "geser" in which else "supir")
    dx0, dy0, dx1, dy1 = DOOR_DESIGN[key]
    return (px + m["ox"] + dx0 * sc, py + m["base"] - dy1 * sc,
            px + m["ox"] + dx1 * sc, py + m["base"] - dy0 * sc)


def parked_of(bg):
    return PARKED.get(bg)
