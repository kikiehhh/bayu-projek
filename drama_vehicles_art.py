"""BT-56: vehicle art for the drama channel - flat-vector, same outline/colour language as drama_rig.

Side views face RIGHT (flip the image for left). Everything is drawn in CENTIMETRES (y down, ground = y 0,
x 0 = rear wheel contact area) on a supersampled RGBA canvas, so every vehicle shares ONE real-world scale with the
characters (a 100-unit rig character = 170 cm).  Each draw_* returns (back, front, origin_px): two same-size RGBA
layers (riders go BETWEEN them) and the pixel position of the cm origin inside the layers.
Wheels are drawn from a rotation angle (deg) so a caller can roll them: angle = distance_cm / radius_cm * 57.3.
"""
from __future__ import annotations

import math

from PIL import Image, ImageDraw, ImageFont

INK = (38, 28, 30)
SS = 2
GLASS = (150, 200, 230)
GLASS_N = (60, 80, 110)


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3])


class Cn:
    """cm-space RGBA canvas, supersampled; (ox, oy) cm of the canvas' top-left corner."""

    def __init__(self, x0, y0, x1, y1, ppc):
        self.ppc, self.k = ppc, ppc * SS
        self.x0, self.y0 = x0, y0
        self.im = Image.new("RGBA", (int((x1 - x0) * self.k) + 2, int((y1 - y0) * self.k) + 2), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def p(self, x, y):
        return ((x - self.x0) * self.k, (y - self.y0) * self.k)

    def w(self, cm):
        return max(1, int(round(cm * self.k)))

    def poly(self, pts, fill, ol=INK, w=1.6):
        P = [self.p(*q) for q in pts]
        if fill is not None:
            self.d.polygon(P, fill=fill)
        if ol:
            self.d.line(P + [P[0]], fill=ol, width=self.w(w), joint="curve")

    def line(self, pts, fill, w=1.6):
        self.d.line([self.p(*q) for q in pts], fill=fill, width=self.w(w), joint="curve")

    def ell(self, cx, cy, rx, ry, fill, ol=INK, w=1.6):
        a, b = self.p(cx - rx, cy - ry), self.p(cx + rx, cy + ry)
        self.d.ellipse([a, b], fill=fill, outline=ol, width=self.w(w) if ol else 0)

    def rect(self, x0, y0, x1, y1, fill, ol=INK, w=1.6, r=0):
        a, b = self.p(min(x0, x1), min(y0, y1)), self.p(max(x0, x1), max(y0, y1))
        if r:
            self.d.rounded_rectangle([a, b], radius=r * self.k, fill=fill, outline=ol, width=self.w(w) if ol else 0)
        else:
            self.d.rectangle([a, b], fill=fill, outline=ol, width=self.w(w) if ol else 0)

    def hole(self, pts):
        """Punch a transparent hole (window / wheel arch)."""
        self.d.polygon([self.p(*q) for q in pts], fill=(0, 0, 0, 0))

    def hole_ell(self, cx, cy, r):
        a, b = self.p(cx - r, cy - r), self.p(cx + r, cy + r)
        self.d.ellipse([a, b], fill=(0, 0, 0, 0))

    def text(self, x, y, s, cm, fill, bold=True):
        try:
            from drama_sets import FONT_BOLD
            f = ImageFont.truetype(str(FONT_BOLD), max(8, int(cm * self.k)))
        except Exception:  # noqa
            f = ImageFont.load_default()
        self.d.text(self.p(x, y), s, fill=fill, font=f, anchor="mm")

    def finish(self):
        im = self.im.resize((self.im.width // SS, self.im.height // SS), Image.LANCZOS)
        return im


def pair(bounds, ppc):
    x0, y0, x1, y1 = bounds
    a, b = Cn(x0, y0, x1, y1, ppc), Cn(x0, y0, x1, y1, ppc)
    return a, b


def origin_px(bounds, ppc):
    return (-bounds[0] * ppc, -bounds[1] * ppc)


def done(a, b, bounds, ppc):
    return a.finish(), b.finish(), origin_px(bounds, ppc)


# ------------------------------------------------------------------ wheels
def wheel(c, cx, cy, r, ang, tire=(30, 30, 34), rim=(196, 196, 204), spokes=12, tire_w=None, hub=0.28, thin=False):
    """Wheel with a visibly rotating spoke pattern + a valve dot. thin=True -> bicycle tyre."""
    tw = tire_w or (r * (0.07 if thin else 0.30))
    c.ell(cx, cy, r, r, None if thin else tire, tire, 1.4) if not thin else None
    if thin:
        c.ell(cx, cy, r, r, None, tire, tw * 1.0 + 0.8)
        c.ell(cx, cy, r - tw * 0.9, r - tw * 0.9, None, rim, 0.9)
    else:
        c.ell(cx, cy, r, r, tire, INK, 1.4)
        c.ell(cx, cy, r - tw, r - tw, rim, INK, 1.2)
    ri = r - (tw * 1.0 if not thin else tw * 0.9)
    for i in range(spokes):
        a = math.radians(ang + i * 360.0 / spokes)
        x1, y1 = cx + math.cos(a) * ri, cy + math.sin(a) * ri
        c.line([(cx, cy), (x1, y1)], shade(rim, 0.55) if not thin else (170, 170, 176), 0.5 if thin else 1.1)
    if not thin:
        c.ell(cx, cy, r * hub, r * hub, shade(rim, 0.8), INK, 1.0)
        # valve / lug nut = a clear rotation marker
        a = math.radians(ang)
        c.ell(cx + math.cos(a) * (r * 0.62), cy + math.sin(a) * (r * 0.62), 1.6, 1.6, (230, 60, 60), None)
    else:
        a = math.radians(ang)
        c.ell(cx + math.cos(a) * (r * 0.9), cy + math.sin(a) * (r * 0.9), 1.1, 1.1, (230, 60, 60), None)
        c.ell(cx, cy, 2.6, 2.6, (150, 150, 156), INK, 0.8)


# ------------------------------------------------------------------ bicycles
BIKE_VARIANTS = {
    "ontel_hitam": dict(body=(34, 34, 40), acc=(210, 210, 215), sad=(120, 74, 44)),
    "ontel_hijau": dict(body=(70, 104, 62), acc=(236, 226, 190), sad=(110, 70, 44)),
    "ontel_krem": dict(body=(232, 220, 176), acc=(150, 60, 50), sad=(100, 60, 40)),
    "biasa_merah": dict(body=(214, 56, 58), acc=(240, 240, 240), sad=(40, 40, 46)),
    "biasa_biru": dict(body=(54, 112, 204), acc=(250, 214, 60), sad=(40, 40, 46)),
    "biasa_kuning": dict(body=(246, 196, 44), acc=(60, 60, 66), sad=(40, 40, 46)),
    "biasa_hitam": dict(body=(46, 48, 56), acc=(220, 80, 70), sad=(40, 40, 46)),
}
BIKE_GEOM = {   # wheel radius, wheelbase, saddle-top height, bottom-bracket x/y, grip (x, y)
    "ontel": dict(r=36.0, wb=112.0, bbx=48.0, bby=-30.0, sad=(34.0, -94.0), grip=(66.0, -106.0), crank=17.0),
    "biasa": dict(r=33.0, wb=106.0, bbx=47.0, bby=-28.0, sad=(34.0, -90.0), grip=(74.0, -102.0), crank=17.0),
}


def bike_pose(kind):
    g = BIKE_GEOM[kind]
    return g


def crank_angle(wheel_ang):
    return wheel_ang * 0.42


def pedal_xy(kind, wheel_ang, which=0):
    g = BIKE_GEOM[kind]
    a = math.radians(crank_angle(wheel_ang) + (180 if which else 0))
    return g["bbx"] + math.cos(a) * g["crank"], g["bby"] + math.sin(a) * g["crank"]


def bike_bounds(kind):
    g = BIKE_GEOM[kind]
    return (-g["r"] - 22, -260, g["wb"] + g["r"] + 14, 3)


def draw_bike(vid, ang=0.0, ppc=3.0, night=False):
    kind = "ontel" if vid.startswith("ontel") else "biasa"
    v = BIKE_VARIANTS[vid]
    g = BIKE_GEOM[kind]
    r, wb = g["r"], g["wb"]
    B = bike_bounds(kind)
    back, front = pair(B, ppc)
    R_, F_ = (0.0, -r), (wb, -r)
    bb = (g["bbx"], g["bby"])
    sadx, sady = g["sad"]
    body, acc = v["body"], v["acc"]
    head_t, head_b = (wb - 14, -92 if kind == "ontel" else -88), (wb - 18, -70)
    seat_top = (sadx - 2, sady + 10)
    seat_top_x = (bb[0] - 14, sady + 6)
    c = back
    # far pedal/crank first (behind frame)
    px, py = pedal_xy(kind, ang, 1)
    c.line([bb, (px, py)], (120, 120, 126), 2.4)
    c.rect(px - 7, py - 1.2, px + 7, py + 1.6, (40, 40, 46), INK, 1.0)
    # wheels
    for cxy in (R_, F_):
        wheel(c, cxy[0], cxy[1], r, ang, tire=(30, 30, 34), rim=(206, 206, 212), spokes=18, thin=True)
    # mudguards (ontel: full black fenders)
    if kind == "ontel":
        for (cx, cy), s in ((R_, -1), (F_, 1)):
            pts = [(cx + math.cos(math.radians(a)) * (r + 3.5), cy + math.sin(math.radians(a)) * (r + 3.5)) for a in range(200, 345, 8)]
            c.line(pts, (30, 30, 36), 3.0)
    # frame
    tube = 3.6
    for a, b in ((bb, seat_top_x), (bb, head_b), (seat_top_x, head_t) if kind == "biasa" else ((seat_top_x[0] + 4, -88), (head_t[0], head_t[1] + 4)),
                 (R_, bb), (R_, (seat_top_x[0] + 1, seat_top_x[1] + 22)), (head_b, F_)):
        c.line([a, b], INK, tube + 1.8)
        c.line([a, b], body, tube)
    if kind == "ontel":     # classic: second top tube dipping, chain guard, rack
        c.line([(seat_top_x[0] + 2, -80), (head_b[0], head_b[1] - 2)], INK, 4.4)
        c.line([(seat_top_x[0] + 2, -80), (head_b[0], head_b[1] - 2)], body, 2.6)
        c.rect(-26, -63, 18, -60, (36, 36, 42), INK, 1.0)                  # boncengan rack
        c.line([(-22, -61), (R_[0], R_[1] - 2)], (60, 60, 66), 1.4)
        c.poly([(bb[0] - 30, bb[1] - 3), (bb[0] + 2, bb[1] - 7), (bb[0] + 2, bb[1] + 4), (bb[0] - 30, bb[1] + 1)], (34, 34, 40), INK, 1.0)  # chain guard
        c.ell(F_[0] - 4, -58, 4.0, 4.0, (254, 240, 180), INK, 1.0)           # lamp on fork
    # chainring (turns) + chain
    ca = crank_angle(ang)
    c.ell(bb[0], bb[1], 9, 9, (150, 150, 158), INK, 1.0)
    for i in range(5):
        a = math.radians(ca + i * 72)
        c.line([bb, (bb[0] + math.cos(a) * 8, bb[1] + math.sin(a) * 8)], (110, 110, 118), 0.9)
    c.line([(bb[0], bb[1] + 9), (R_[0], R_[1] + 4.2)], (60, 60, 66), 0.9)
    c.line([(bb[0], bb[1] - 9), (R_[0], R_[1] - 4.2)], (60, 60, 66), 0.9)
    # saddle + seatpost
    c.line([seat_top_x, (seat_top_x[0], sady + 4)], (150, 150, 158), 3.0)
    c.poly([(seat_top_x[0] - 13, sady + 2), (seat_top_x[0] + 6, sady + 1), (seat_top_x[0] + 15, sady + 4),
            (seat_top_x[0] + 7, sady + 7), (seat_top_x[0] - 12, sady + 7)], v["sad"], INK, 1.2)
    # stem + handlebar
    gx, gy = g["grip"]
    c.line([head_t, (head_t[0] - 2, head_t[1] - 12)], INK, 4.4)
    c.line([head_t, (head_t[0] - 2, head_t[1] - 12)], (170, 170, 178), 2.6)
    hb = (head_t[0] - 2, head_t[1] - 12)
    if kind == "ontel":
        c.line([hb, (hb[0] + 8, hb[1] + 2), (gx + 6, gy + 6), (gx, gy)], INK, 3.4)
        c.line([hb, (hb[0] + 8, hb[1] + 2), (gx + 6, gy + 6), (gx, gy)], (190, 190, 198), 1.8)
    else:
        c.line([hb, (gx, gy)], INK, 3.4)
        c.line([hb, (gx, gy)], (190, 190, 198), 1.8)
    c.ell(gx, gy, 5.5, 2.4, (36, 36, 40), INK, 0.8)
    if kind == "biasa":
        c.ell(F_[0] + 6, -74, 2.6, 2.6, (254, 240, 180), INK, 0.8)
    c.rect(hb[0] + 3, hb[1] - 3, hb[0] + 8, hb[1] + 1, acc, INK, 0.8, 1)   # bell
    # near pedal drawn in FRONT layer
    f = front
    px, py = pedal_xy(kind, ang, 0)
    f.line([bb, (px, py)], INK, 3.4)
    f.line([bb, (px, py)], (150, 150, 158), 2.2)
    f.rect(px - 7, py - 1.2, px + 7, py + 1.6, (40, 40, 46), INK, 1.0)
    return done(back, front, B, ppc)


# ------------------------------------------------------------------ motorcycles
MOTOR_VARIANTS = {
    "bebek_merah": dict(kind="bebek", body=(206, 48, 48), acc=(236, 236, 236)),
    "bebek_biru": dict(kind="bebek", body=(52, 104, 200), acc=(240, 240, 240)),
    "matic_putih": dict(kind="matic", body=(238, 238, 242), acc=(60, 150, 220)),
    "matic_hitam": dict(kind="matic", body=(44, 46, 54), acc=(230, 170, 40)),
    "matic_ojol": dict(kind="ojol", body=(30, 170, 80), acc=(250, 250, 250), box=True),
    "matic_ojol_polos": dict(kind="ojol", body=(30, 170, 80), acc=(250, 250, 250), box=False),
    "sport_merah": dict(kind="sport", body=(220, 36, 44), acc=(30, 30, 34)),
    "sport_biru": dict(kind="sport", body=(34, 90, 214), acc=(240, 240, 240)),
}
# seat hip anchor (cm), foot-rest (x,y), hand grip (x,y), wheel r, wheelbase.  hip is where the rider's pelvis sits.
MOTOR_GEOM = {
    "bebek": dict(r=29.0, wb=124.0, hip=(40.0, -88.0), pillion=(0.0, -88.0), grip=(92.0, -112.0), lean=16.0),
    "matic": dict(r=25.0, wb=122.0, hip=(42.0, -86.0), pillion=(4.0, -86.0), grip=(92.0, -112.0), lean=18.0),
    "ojol": dict(r=25.0, wb=122.0, hip=(42.0, -86.0), pillion=(4.0, -86.0), grip=(92.0, -112.0), lean=18.0),
    "sport": dict(r=31.0, wb=137.0, hip=(44.0, -88.0), pillion=(6.0, -92.0), grip=(90.0, -106.0), lean=20.0),
}


def motor_bounds(kind):
    g = MOTOR_GEOM[kind]
    return (-g["r"] - 50, -260, g["wb"] + g["r"] + 24, 3)


def draw_motor(vid, ang=0.0, ppc=3.0, night=False):
    v = MOTOR_VARIANTS[vid]
    kind = v["kind"]
    g = MOTOR_GEOM[kind]
    r, wb = g["r"], g["wb"]
    B = motor_bounds(kind)
    back, front = pair(B, ppc)
    body, acc = v["body"], v["acc"]
    dark = (38, 38, 44)
    R_, F_ = (0.0, -r), (wb, -r)
    c, f = back, front
    # --- back layer: wheels, engine, frame, seat, tail
    wheel(c, R_[0], R_[1], r, ang, tire=(28, 28, 32), rim=(190, 190, 198), spokes=8)
    # rear fender
    c.poly([(-r - 4, -r - 2), (-r + 2, -r - 18), (r - 6, -r - 20), (r + 2, -r - 6), (r - 6, -r - 9), (-r + 8, -r - 8)], shade(body, 0.85), INK, 1.4)
    c.line([F_, (wb - 12, -88), (wb - 16, -96)], INK, 6)
    c.line([F_, (wb - 12, -88), (wb - 16, -96)], (176, 176, 184), 3.4)       # fork
    wheel(c, F_[0], F_[1], r, ang, tire=(28, 28, 32), rim=(190, 190, 198), spokes=8)
    c.poly([(wb - 10, -r - 8), (wb + 4, -r - 14), (wb + r - 2, -r - 4), (wb + r - 8, -r + 2), (wb + 6, -r - 6)], body, INK, 1.4)  # front fender
    hx, hy = g["hip"]
    if kind == "bebek":
        c.line([(wb - 14, -100), (84, -72), (50, -56), (R_[0] + 6, -r - 4)], INK, 7)
        c.line([(wb - 14, -100), (84, -72), (50, -56), (R_[0] + 6, -r - 4)], dark, 4)       # underbone frame
        c.rect(40, -62, 86, -32, (120, 122, 132), INK, 1.4, 4)        # engine block under the frame
        c.rect(46, -56, 80, -38, (150, 152, 162), INK, 1.0, 3)
        c.poly([(-18, -92), (4, -97), (70, -92), (66, -80), (6, -78), (-16, -82)], dark, INK, 1.4)        # seat
        c.poly([(60, -94), (96, -97), (102, -86), (62, -84)], body, INK, 1.4)                              # tank cover
        c.poly([(wb - 28, -100), (wb - 8, -104), (wb + 6, -66), (wb - 12, -60), (wb - 26, -62)], body, INK, 1.4)   # leg shield
        c.poly([(-26, -90), (-12, -98), (10, -96), (18, -78), (0, -70), (-22, -78)], body, INK, 1.4)    # side cover / tail
        c.rect(-34, -86, -26, -80, (230, 40, 40), INK, 0.8)           # tail light
        c.line([(R_[0] + 4, -r - 3), (50, -34)], (170, 170, 178), 3)  # swing arm
        c.poly([(-24, -74), (-44, -70), (-44, -66), (-22, -68)], (150, 150, 158), INK, 1.0)    # exhaust
    elif kind in ("matic", "ojol"):
        # scooter: rear body under the seat, low floorboard, leg shield up to the handlebar
        c.poly([(-22, -90), (6, -100), (62, -98), (68, -80), (62, -48), (36, -30), (-2, -34), (-20, -58)], body, INK, 1.6)       # rear body
        c.poly([(54, -46), (108, -42), (112, -30), (58, -28)], shade(body, 0.9), INK, 1.4)                                       # floorboard
        c.poly([(104, -42), (wb - 24, -108), (wb - 8, -110), (wb - 2, -72), (wb - 10, -40), (112, -30)], body, INK, 1.6)          # leg shield
        c.poly([(-20, -97), (8, -103), (64, -100), (64, -92), (4, -90), (-18, -90)], dark, INK, 1.4)                             # seat
        c.rect(60, -47, 104, -43, (60, 60, 68), INK, 1.0)                                                                         # floor mat
        c.ell(wb - 4, -96, 5.0, 5.5, (254, 244, 190), INK, 1.0)                                                                   # headlamp
        c.rect(-26, -92, -18, -86, (230, 40, 40), INK, 0.8)
        c.line([(R_[0] + 2, -r - 2), (36, -36)], (150, 150, 158), 3.4)
        c.rect(22, -52, 50, -34, (120, 122, 132), INK, 1.2, 3)
        if kind == "ojol":
            c.poly([(30, -97), (58, -100), (58, -92), (30, -90)], acc, INK, 0.9)                                    # green stripe
            if v.get("box"):
                c.poly([(-48, -92), (-48, -146), (2, -148), (6, -92)], (24, 150, 70), INK, 1.6)                    # delivery top box
                c.rect(-42, -138, 0, -122, (255, 255, 255), INK, 0.8, 2)
                c.text(-21, -130, "OJOL", 12, (24, 150, 70))
                c.rect(-48, -96, 8, -90, (20, 120, 56), INK, 1.0)
    else:  # sport: full fairing
        c.rect(40, -64, 86, -30, (110, 112, 122), INK, 1.4, 4)
        c.poly([(-26, -94), (-18, -104), (26, -102), (24, -92), (0, -88), (-22, -88)], body, INK, 1.4)             # tail unit
        c.poly([(20, -94), (22, -104), (70, -110), (84, -104), (86, -88), (60, -84), (24, -84)], acc, INK, 1.4)    # tank
        c.poly([(30, -86), (28, -104), (70, -108), (28, -98)], dark, INK, 1.0)
        c.poly([(40, -84), (96, -92), (wb - 8, -100), (wb + 4, -86), (wb - 4, -50), (80, -38), (46, -36), (44, -54)], body, INK, 1.6)   # fairing
        c.poly([(wb - 30, -120), (wb - 14, -118), (wb - 2, -92), (wb - 20, -96)], (190, 226, 244), INK, 1.2)         # screen
        c.ell(wb + 1, -88, 5.0, 4.0, (254, 244, 190), INK, 1.0)
        c.poly([(-20, -88), (6, -90), (40, -84), (30, -80), (-18, -80)], dark, INK, 1.0)
        c.line([(R_[0] + 2, -r - 2), (36, -36)], (150, 150, 158), 3.6)
        c.poly([(-30, -76), (-62, -66), (-62, -60), (-28, -66)], (170, 170, 178), INK, 1.0)            # exhaust can
    for fx_ in (g["hip"][0] + 36, g["pillion"][0] + 36):      # footpegs for driver + pillion (no floating feet)
        if kind in ("matic", "ojol") and fx_ == g["hip"][0] + 36:
            continue   # the scooter floorboard carries the driver's feet
        c.rect(fx_ - 12, -42, fx_ + 14, -37, (56, 56, 62), INK, 1.0, 1)
        c.line([(fx_ - 12, -40), (fx_ - 20, -52)], (120, 120, 126), 2.0)
    # handlebar (behind the hands)
    gx, gy = g["grip"]
    c.line([(wb - 14, -98), (gx - 6, gy + 6), (gx, gy)], INK, 4.4)
    c.line([(wb - 14, -98), (gx - 6, gy + 6), (gx, gy)], (180, 180, 188), 2.2)
    c.ell(gx, gy, 6, 2.6, (36, 36, 40), INK, 0.8)
    c.poly([(gx + 2, gy - 4), (gx + 14, gy - 9), (gx + 14, gy - 3), (gx + 4, gy)], (190, 220, 240), INK, 0.8) if kind != "sport" else None
    c.ell(gx + 12, gy - 1, 3.6, 3.0, (200, 200, 210), INK, 0.8)   # mirror
    # front layer: small bits drawn over a rider's calves
    f.rect(wb - 3, -r - 1, wb + 2, -r + 1, (0, 0, 0, 0), None, 0)
    return done(back, front, B, ppc)


# ------------------------------------------------------------------ cars (side)
CAR_VARIANTS = {
    "mpv_putih": dict(kind="mpv", body=(246, 246, 248), stripe=(60, 220, 120)),
    "sedan_biru": dict(kind="sedan", body=(54, 104, 190), stripe=None),
    "sedan_merah": dict(kind="sedan", body=(204, 52, 56), stripe=None),
    "sedan_perak": dict(kind="sedan", body=(188, 192, 200), stripe=None),
    "pickup_hijau": dict(kind="pickup", body=(70, 128, 84), stripe=None, load=True),
    "pickup_putih": dict(kind="pickup", body=(238, 238, 240), stripe=None, load=False),
    "angkot_hijau": dict(kind="angkot", body=(60, 168, 92), stripe=(250, 214, 60)),
    "angkot_biru": dict(kind="angkot", body=(60, 120, 214), stripe=(240, 240, 240)),
}
# seats (cm hip anchor, facing right), wheel positions, steering wheel position; geometry per kind
CAR_GEOM = {
    "mpv": dict(L=452, wx=(90, 356), r=37, sc=0.74,
                body=[(0, -30), (0, -111), (30, -118), (89, -185), (318, -189), (385, -122), (444, -111), (451, -44), (444, -30)],
                win=[[(96, -178), (192, -179), (192, -122), (44, -120)], [(204, -179), (311, -181), (370, -126), (204, -122)]],
                seats=dict(driver=(280, -76), front=(240, -76), rear=(150, -76), rear2=(108, -76))),
    "sedan": dict(L=452, wx=(92, 352), r=32, sc=1.0,
                  body=[(0, -30), (2, -78), (14, -88), (88, -96), (128, -132), (150, -146), (262, -146), (320, -104), (434, -96), (452, -76), (452, -30)],
                  win=[[(142, -137), (196, -139), (196, -100), (112, -98)], [(208, -139), (272, -139), (310, -102), (208, -100)]],
                  seats=dict(driver=(256, -58), front=(226, -58), rear=(164, -58))),
    "pickup": dict(L=540, wx=(92, 408), r=37, sc=1.0,
                   body=[(0, -34), (0, -108), (206, -108), (208, -150), (222, -168), (322, -170), (376, -112), (500, -106), (538, -92), (538, -34)],
                   win=[[(228, -161), (316, -163), (352, -118), (222, -118)]],
                   seats=dict(driver=(312, -70), front=(266, -70))),
    "angkot": dict(L=430, wx=(86, 340), r=33, sc=1.0,
                   body=[(0, -30), (0, -170), (22, -182), (300, -184), (356, -150), (418, -126), (428, -50), (418, -30)],
                   win=[[(40, -168), (150, -169), (150, -118), (40, -118)], [(160, -169), (262, -170), (262, -118), (160, -118)],
                        [(272, -170), (322, -168), (372, -128), (272, -118)]],
                   seats=dict(driver=(318, -76), front=(288, -76), mid=(232, -76), mid2=(190, -76), rear=(100, -76), rear2=(58, -76))),
}


def car_bounds(kind):
    g = CAR_GEOM[kind]
    return (-20, -240 if kind in ("angkot", "mpv") else -200, g["L"] + 30, 3)


def draw_car(vid, ang=0.0, ppc=2.6, night=False):
    v = CAR_VARIANTS[vid]
    kind = v["kind"]
    g = CAR_GEOM[kind]
    r = g["r"]
    B = car_bounds(kind)
    back, front = pair(B, ppc)
    body = v["body"]
    c, f = back, front
    # wheel wells + wheels (back)
    for wx in g["wx"]:
        c.ell(wx, -r - 6, r + 8, r + 8, (22, 20, 24), None)
        wheel(c, wx, -r, r, ang, tire=(28, 28, 32), rim=(200, 200, 208), spokes=10)
    # interior backdrop in the windows: glass colour + seat silhouettes (riders are drawn over this)
    for w_ in g["win"]:
        c.poly(w_, GLASS_N if night else GLASS, None)
    # body (front layer, windows punched out)
    f.poly(g["body"], body, INK, 1.8)
    if kind == "pickup":
        # bed: inner wall visible + load; cab separated
        f.poly([(0, -108), (206, -108), (206, -118), (6, -118)], shade(body, 0.7), INK, 1.4)
        if v.get("load"):
            f.rect(20, -150, 70, -112, (190, 150, 90), INK, 1.4, 2)
            f.rect(76, -138, 126, -112, (170, 130, 76), INK, 1.4, 2)
            f.ell(150, -128, 18, 14, (226, 218, 170), INK, 1.4)
        f.rect(228, -104, 360, -102, shade(body, 0.8), None)
    for w_ in g["win"]:
        f.hole(w_)
    for wx in g["wx"]:
        f.hole_ell(wx, -r, r + 7)
        f.d.arc([f.p(wx - r - 7, -r - r - 7), f.p(wx + r + 7, -r + r + 7)], 180, 360, fill=INK, width=f.w(1.6))
    # window frames + pillars
    for w_ in g["win"]:
        f.line(w_ + [w_[0]], INK, 1.6)
    # details
    L = g["L"]
    if v.get("stripe"):
        s = v["stripe"]
        if kind == "mpv":
            f.line([(4, -66), (L - 4, -66)], s, 4.4)
        else:
            f.line([(4, -86), (L - 6, -86)], s, 5.0)
            f.line([(4, -96), (L - 6, -96)], shade(s, 0.7), 2.4)
    # doors + handles
    seams = {"mpv": (200, 308), "sedan": (212, 140), "pickup": (222, 352), "angkot": (156, 266)}[kind]
    for sx in seams:
        f.line([(sx, g["win"][0][0][1] if kind != "mpv" else -118), (sx, -36)], shade(body, 0.7), 1.0)
    hy = -110 if kind not in ("angkot",) else -112
    for hx in (seams[0] + 8, seams[1] - 28):
        f.rect(hx, hy, hx + 14, hy + 3, shade(body, 0.55), INK, 0.6, 1)
    # lights, bumpers
    f.rect(L - 12, -84, L + 2, -64, (255, 240, 190) if not night else (255, 250, 150), INK, 1.0, 3)
    f.rect(-3, -84, 8, -62, (226, 40, 40), INK, 1.0, 3)
    f.rect(-6, -48, 14, -34, (66, 66, 72), INK, 1.0, 3)
    f.rect(L - 18, -48, L + 6, -34, (66, 66, 72), INK, 1.0, 3)
    if kind == "mpv":
        f.rect(133, -214, 247, -192, (40, 40, 44), INK, 1.2, 4)       # roof sign (same as Nicol's plate art)
        f.text(190, -203, "OJOL", 15, v["stripe"])
    if kind == "angkot":
        f.rect(150, -200, 280, -186, (40, 40, 44), INK, 1.2, 3)
        f.text(215, -193, "ANGKOT 07", 11, (250, 214, 60))
        f.line([(30, -188), (300, -190)], (210, 210, 214), 1.6)       # roof rack
    # side mirror
    mx = {"mpv": 372, "sedan": 304, "pickup": 356, "angkot": 360}[kind]
    my = {"mpv": -130, "sedan": -112, "pickup": -118, "angkot": -126}[kind]
    f.rect(mx, my, mx + 10, my + 8, shade(body, 0.8), INK, 1.0, 2)
    return done(back, front, B, ppc)


def draw_car_front(vid, ppc=2.6, night=False, ang=0.0):
    """Front view (facing the camera): grille, lights, windscreen, tyres."""
    v = CAR_VARIANTS[vid]
    kind = v["kind"]
    W_ = {"mpv": 180, "sedan": 178, "pickup": 190, "angkot": 170}[kind]
    Hh = {"mpv": 185, "sedan": 148, "pickup": 175, "angkot": 190}[kind]
    B = (-W_ / 2 - 12, -Hh - 30, W_ / 2 + 12, 3)
    c = Cn(*B, ppc)
    body = v["body"]
    hw = W_ / 2
    # tyres
    for s in (-1, 1):
        c.rect(s * (hw - 14) - 11, -62, s * (hw - 14) + 11, 0, (28, 28, 32), INK, 1.2, 4)
    roof_w = {"mpv": 70, "sedan": 64, "pickup": 66, "angkot": 76}[kind]
    c.poly([(-hw, -34), (-hw, -Hh * 0.52), (-hw + 8, -Hh * 0.56), (-roof_w - 8, -Hh), (roof_w + 8, -Hh), (hw - 8, -Hh * 0.56), (hw, -Hh * 0.52), (hw, -34)], body, INK, 1.8)
    gl = GLASS_N if night else GLASS
    c.poly([(-roof_w, -Hh + 6), (roof_w, -Hh + 6), (hw - 16, -Hh * 0.58), (-hw + 16, -Hh * 0.58)], gl, INK, 1.4)
    c.line([(0, -Hh + 6), (0, -Hh * 0.58)], INK, 1.0)
    c.rect(-hw + 8, -Hh * 0.52 + 2, hw - 8, -34, shade(body, 0.92), INK, 1.2, 5)                       # hood / front
    for s in (-1, 1):
        c.rect(s * (hw - 30) - 18, -Hh * 0.42 - 6, s * (hw - 30) + 18, -Hh * 0.42 + 12, (255, 244, 190) if not night else (255, 252, 150), INK, 1.2, 5)
    c.rect(-34, -Hh * 0.42 - 2, 34, -Hh * 0.42 + 14, (50, 50, 56), INK, 1.2, 3)                        # grille
    for gx in range(-28, 30, 8):
        c.line([(gx, -Hh * 0.42), (gx, -Hh * 0.42 + 12)], (110, 110, 116), 0.8)
    c.rect(-hw + 4, -52, hw - 4, -36, (70, 70, 78), INK, 1.2, 4)                                        # bumper
    c.rect(-22, -50, 22, -39, (250, 250, 250), INK, 0.8, 1)
    c.text(0, -44.5, "DK 1234 AB" if kind != "angkot" else "KB 07 AN", 7, (30, 30, 30))
    if kind == "mpv":
        c.rect(-34, -Hh - 22, 34, -Hh - 2, (40, 40, 44), INK, 1.0, 3)
        c.text(0, -Hh - 12, "OJOL", 12, v["stripe"])
    if kind == "angkot":
        c.rect(-40, -Hh - 16, 40, -Hh - 2, (40, 40, 44), INK, 1.0, 3)
        c.text(0, -Hh - 9, "ANGKOT 07", 9, (250, 214, 60))
        c.rect(-hw + 6, -Hh * 0.42 + 24, hw - 6, -Hh * 0.42 + 30, v["stripe"], None)
    if kind == "pickup":
        c.rect(-hw + 8, -Hh * 0.5 - 4, hw - 8, -Hh * 0.5, shade(body, 0.7), None)
    for s in (-1, 1):
        c.rect(s * (hw + 4) - 6, -Hh * 0.6, s * (hw + 4) + 6, -Hh * 0.6 + 12, shade(body, 0.8), INK, 1.0, 2)
    return c.finish(), origin_px(B, ppc)


# ------------------------------------------------------------------ train
TRAIN_BODY = (222, 226, 232)


def train_bounds():
    return (-40, -440, 4180, 10)


def draw_train(ang=0.0, ppc=0.42, night=False, variant="krl"):
    """Commuter train (cab car on the right + one coach), side view. ~42 m long."""
    B = train_bounds()
    back, front = pair(B, ppc)
    c, f = back, front
    col = {"krl": ((222, 226, 232), (222, 56, 52), (36, 90, 170)), "eksekutif": ((226, 226, 230), (24, 70, 150), (230, 180, 40))}[variant]
    body, s1, s2 = col
    # coupling + underframe
    c.rect(1980, -120, 2060, -100, (60, 60, 66), INK, 3)
    for x0, x1 in ((0, 2000), (2060, 4060)):
        c.rect(x0 + 20, -140, x1 - 20, -90, (60, 60, 68), INK, 3)
        # bogies: two wheels each, rotating spokes
        for bx in (x0 + 330, x0 + 560, x0 + 1440, x0 + 1670):
            wheel(c, bx, -52, 52, ang, tire=(40, 40, 46), rim=(150, 150, 158), spokes=8, tire_w=10)
        c.rect(x0 + 270, -80, x0 + 620, -64, (50, 50, 56), INK, 2)
        c.rect(x0 + 1380, -80, x0 + 1730, -64, (50, 50, 56), INK, 2)
    # rails (ground)
    c.rect(-40, -2, 4180, 8, (110, 110, 118), None)
    # coach (left)
    f.poly([(0, -140), (0, -380), (30, -400), (1970, -400), (2000, -380), (2000, -140)], body, INK, 5)
    # cab car (right): sloped nose
    f.poly([(2060, -140), (2060, -380), (2090, -400), (3860, -400), (3990, -392), (4090, -330), (4100, -260), (4090, -140)], body, INK, 5)
    for x0, x1 in ((0, 2000), (2060, 4060)):
        f.rect(x0 + 2, -250, x1 - 2, -214, s1, None)
        f.rect(x0 + 2, -214, x1 - 2, -198, s2, None)
        f.rect(x0 + 40, -418, x1 - 40, -398, (170, 174, 182), INK, 3, 6)     # AC units
    # doors + windows
    gl = GLASS_N if night else GLASS
    rnd = __import__("random").Random(7)
    heads = [(226, 150, 110), (190, 130, 90), (246, 200, 160), (170, 112, 76)]
    cl = [(220, 80, 80), (60, 120, 200), (240, 200, 60), (90, 170, 100), (160, 90, 190)]
    for x0, x1, nose in ((0, 2000, False), (2060, 4060, True)):
        doors = [x0 + 250, x0 + 1000, x0 + 1750] if not nose else [x0 + 250, x0 + 1000, x0 + 1750]
        for dx in doors:
            f.hole_rect = None
            f.rect(dx - 70, -372, dx + 70, -146, shade(body, 0.86), INK, 3)
            f.rect(dx - 52, -350, dx - 6, -230, gl, INK, 2.5)
            f.rect(dx + 6, -350, dx + 52, -230, gl, INK, 2.5)
            f.line([(dx, -372), (dx, -146)], INK, 2.5)
        wins = []
        for wx in range(x0 + 360, x1 - 120, 330):
            if all(abs(wx + 105 - dd) > 190 for dd in doors):
                wins.append(wx)
        for wx in wins:
            f.hole([(wx, -352), (wx + 210, -352), (wx + 210, -232), (wx, -232)])
            c.rect(wx, -352, wx + 210, -232, gl, None)
            # passengers behind the glass (heads + shoulders)
            for j in range(2):
                hx = wx + 55 + j * 100 + rnd.randint(-8, 8)
                c.ell(hx, -278, 20, 22, rnd.choice(heads), INK, 2)
                c.poly([(hx - 34, -232), (hx - 28, -262), (hx + 28, -262), (hx + 34, -232)], rnd.choice(cl), INK, 2)
            f.rect(wx, -352, wx + 210, -232, None, INK, 4)
    # nose windscreen + lights + number
    f.poly([(3880, -378), (3990, -372), (4066, -326), (4070, -290), (3880, -290)], gl, INK, 4)
    f.rect(4060, -240, 4094, -214, (255, 244, 190), INK, 3, 4)
    f.rect(4064, -200, 4098, -176, (226, 50, 50), INK, 3, 4)
    f.text(3420, -300, "KRL 8123", 46, (40, 40, 48))
    return done(back, front, B, ppc)


def draw_train_front(ppc=1.0, night=False, variant="krl"):
    B = (-170, -440, 170, 8)
    c = Cn(*B, ppc)
    body = (222, 226, 232)
    c.rect(-150, -30, 150, 0, (60, 60, 68), INK, 3)
    for s in (-1, 1):
        c.rect(s * 70 - 22, -40, s * 70 + 22, 0, (40, 40, 46), INK, 3, 4)
    c.poly([(-150, -40), (-150, -330), (-120, -400), (120, -400), (150, -330), (150, -40)], body, INK, 5)
    gl = GLASS_N if night else GLASS
    c.poly([(-105, -370), (105, -370), (112, -250), (-112, -250)], gl, INK, 4)
    c.line([(0, -370), (0, -250)], INK, 3)
    c.rect(-150, -240, 150, -212, (222, 56, 52), None)
    c.rect(-150, -212, 150, -196, (36, 90, 170), None)
    for s in (-1, 1):
        c.ell(s * 100, -168, 18, 18, (255, 244, 190), INK, 3)
        c.ell(s * 100, -122, 12, 12, (226, 50, 50), INK, 3)
    c.rect(-46, -168, 46, -128, (250, 250, 250), INK, 2, 3)
    c.text(0, -148, "8123", 28, (30, 30, 30))
    c.rect(-60, -420, 60, -400, (170, 174, 182), INK, 3, 5)
    return c.finish(), origin_px(B, ppc)


# ------------------------------------------------------------------ airplane
def plane_bounds():
    return (-60, -500, 3900, 40)


def draw_plane(ang=0.0, ppc=0.48, night=False, gear=True, pitch=0.0):
    """Narrow-body airliner (fictional 'NUSA AIR'), side view. Wheel rotation shows on the gear (takeoff roll)."""
    B = plane_bounds()
    back, front = pair(B, ppc)
    c, f = back, front
    white = (244, 246, 250)
    blue = (30, 90, 190)
    # far wing + tail plane
    c.poly([(1500, -250), (2250, -250), (1850, -330), (1560, -330)], shade(white, 0.82), INK, 4)
    c.poly([(250, -330), (620, -330), (300, -470), (220, -470)], shade(white, 0.82), INK, 4)
    # landing gear (wheels) - main + nose
    if gear:
        for gx, n in ((1700, 2), (2900, 1)):
            c.line([(gx, -250), (gx, -62)], INK, 24)
            c.line([(gx, -250), (gx, -62)], (150, 150, 158), 14)
            wheel(c, gx, -50, 52 if n == 2 else 44, ang, tire=(30, 30, 34), rim=(190, 190, 198), spokes=6, tire_w=14)
    # fuselage
    f.poly([(0, -330), (50, -420), (180, -470), (3000, -470), (3500, -400), (3780, -300), (3760, -230), (3480, -150),
            (3000, -130), (600, -130), (250, -170), (40, -250)], white, INK, 6)
    f.rect(120, -330, 3500, -318, blue, None)
    f.rect(120, -318, 3500, -300, (230, 180, 40), None)
    # tail fin
    f.poly([(40, -440), (110, -700), (330, -700), (520, -460)], blue, INK, 6)
    f.text(250, -590, "NA", 80, (255, 255, 255))
    # nose cone + cockpit
    f.poly([(3560, -420), (3700, -360), (3730, -330), (3560, -330)], (170, 210, 236), INK, 4)
    gl = GLASS_N if night else (170, 214, 240)
    # cabin windows (round) + door
    for wx in range(420, 3350, 120):
        f.ell(wx, -380, 24, 28, gl, INK, 4)
    f.rect(3260, -430, 3340, -250, shade(white, 0.88), INK, 4, 14)
    f.text(1750, -420, "NUSA AIR", 96, blue)
    # near wing + engine
    f.poly([(1450, -250), (2400, -250), (1900, -200), (1500, -200)], shade(white, 0.92), INK, 5)
    f.poly([(1380, -230), (2300, -230), (1850, -330), (1600, -330)], white, INK, 5)
    f.ell(1900, -170, 170, 56, (206, 210, 218), INK, 5)
    f.ell(2060, -170, 24, 46, (60, 62, 70), INK, 4)
    f.poly([(300, -360), (600, -360), (300, -450), (230, -450)], white, INK, 5)
    return done(back, front, B, ppc)


def draw_plane_front(ppc=0.9, night=False):
    B = (-760, -760, 760, 30)
    c = Cn(*B, ppc)
    white = (244, 246, 250)
    c.poly([(-740, -300), (740, -300), (740, -250), (-740, -240)], shade(white, 0.88), INK, 6)
    for s in (-1, 1):
        c.ell(s * 330, -170, 82, 82, (206, 210, 218), INK, 6)
        c.ell(s * 330, -170, 46, 46, (60, 62, 70), INK, 5)
    c.ell(0, -330, 210, 220, white, INK, 7)
    c.poly([(-150, -400), (150, -400), (130, -330), (-130, -330)], (150, 200, 232), INK, 5)
    c.line([(0, -400), (0, -330)], INK, 4)
    c.rect(-18, -110, 18, 0, (90, 90, 96), INK, 4)
    c.ell(0, -30, 30, 30, (30, 30, 34), INK, 4)
    c.poly([(-40, -540), (40, -540), (30, -700), (-30, -700)], (30, 90, 190), INK, 5)
    return c.finish(), origin_px(B, ppc)
