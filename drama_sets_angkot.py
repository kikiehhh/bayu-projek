"""Inside Mas Suzuki's reggae angkot, REAR-SEAT POV looking forward (BT-40 / t735u):
seat backs + headrests, dashboard and steering wheel, a large windshield with the road
rushing toward the camera. Passengers and the driver are seen from behind / 3-4."""
from __future__ import annotations

from drama_sets import INK, SETS

# Cushion / hip alignment (heads sit just above the front headrests when fy is near this)
SEAT_TOP = 620
# Front windshield (world px) — the street is drawn here by angkot_ride
WINDSHIELD = (150, 118, 1770, 585)
WINDOWS = [WINDSHIELD]  # ride FX iterates WINDOWS
REGGAE = ((226, 44, 44), (250, 206, 40), (40, 160, 70))

# Front-seat headrests (drawn in the set, BEHIND the heads)
HEADREST_L = (250, 395, 690, 615)
HEADREST_R = (1230, 395, 1670, 615)
# Lower seat backs + rear-bench headrests (foreground overlay, in front of torsos)
SEATBACK_L = (40, 610, 740, 1080)
SEATBACK_R = (1500, 630, 1900, 1080)
REAR_L = (-40, 820, 480, 1120)
REAR_R = (1440, 820, 1980, 1120)

# Default character slots for the rear POV (driver right, Indonesia LHT)
# Side windows (door glass beside the A-pillars) — scenery scrolls through them (angkot_ride)
SIDE_WINDOWS = [(6, 92, 112, 520), (1808, 92, 1914, 520)]

POV_SLOTS = {
    "driver": 1460,
    "front": 560,     # front passenger
    "rear": 200,      # rear bench, closer to camera (left)
}


def set_angkot_dalam(p):
    """Rear-seat looking forward: cabin, windshield, dash, front headrests, A-pillars."""
    p.rect(0, 0, 1920, 1080, (36, 32, 38), None)
    # --- ROOF / headliner (the white roof cap of the exterior, seen from below): ribbed panels, dome lamps,
    # roof speakers, grab rail, reggae trim line at the windshield header
    p.rect(0, 0, 1920, 122, (222, 214, 200), INK, 4)
    for x in range(-200, 2200, 160):      # ribs converge toward the vanishing point
        p.line([(x, 0), (960 + (x - 960) * 0.80, 118)], (190, 182, 168), 4)
    p.line([(0, 40), (1920, 40)], (200, 192, 178), 3)
    for i, c in enumerate(REGGAE):          # reggae trim along the header
        p.rect(0, 104 + i * 6, 1920, 110 + i * 6, c, None)
    for cx in (440, 1480):                  # dome lamps (disco-coloured bulbs)
        p.rect(cx - 70, 14, cx + 70, 60, (250, 248, 236), INK, 4, 14)
        p.ell(cx, 37, 18, 14, (255, 236, 150), INK, 3)
    for cx in (250, 1670):                  # ceiling speakers = the roof speakers from outside
        p.rect(cx - 90, 12, cx + 90, 82, (36, 34, 40), INK, 4, 12)
        p.ell(cx, 47, 30, 28, (84, 80, 90), INK, 3)
        p.ell(cx, 47, 11, 10, (18, 16, 20), None)
    p.rect(330, 84, 640, 94, (206, 206, 214), INK, 3, 5)      # grab rail
    p.rect(1280, 84, 1590, 94, (206, 206, 214), INK, 3, 5)
    for rx in (340, 630, 1290, 1580):
        p.rect(rx - 4, 70, rx + 4, 86, (150, 150, 158), INK, 2)
    # sign hangs from the header
    p.rect(660, 126, 1260, 184, (250, 206, 40), INK, 4, 12)
    p.text(960, 156, "DILARANG NGUTANG!", 36, INK)
    p.line([(700, 122), (700, 128)], INK, 3)
    p.line([(1220, 122), (1220, 128)], INK, 3)
    # --- side windows (door glass) + door panels + pillars
    for (a0, b0, a1, b1) in SIDE_WINDOWS:
        p.rect(a0 - 6, b0 - 6, a1 + 6, b1 + 6, (60, 56, 64), INK, 5, 10)
        p.rect(a0, b0, a1, b1, (150, 200, 230), None)
    p.rect(0, 540, 150, 940, (122, 34, 44), INK, 5)          # door panels (same maroon as the seats)
    p.rect(1770, 540, 1920, 940, (122, 34, 44), INK, 5)
    p.rect(20, 700, 120, 744, (60, 20, 28), INK, 3, 8)       # door pull
    p.rect(1800, 700, 1900, 744, (60, 20, 28), INK, 3, 8)
    p.poly([(112, 118), (168, 126), (150, 720), (112, 720)], (46, 42, 48), INK, 5)
    p.poly([(1808, 118), (1752, 126), (1770, 720), (1808, 720)], (46, 42, 48), INK, 5)
    # windshield opening (placeholder — angkot_ride paints the road)
    x0, y0, x1, y1 = WINDSHIELD
    p.rect(x0 - 16, y0 - 16, x1 + 16, y1 + 16, (60, 56, 64), INK, 6, 20)
    p.rect(x0, y0, x1, y1, (150, 200, 230), None)
    # reggae dash trim
    for i, c in enumerate(REGGAE):
        p.rect(x0, 530 + i * 12, x1, 542 + i * 12, c, None)
    # dashboard
    p.rect(80, 575, 1840, 760, (48, 46, 54), INK, 5, 16)
    p.rect(100, 595, 1820, 640, (30, 28, 34), None)          # instrument shelf
    # radio / cassette in the center, disco lamps
    p.rect(820, 650, 1100, 740, (24, 22, 28), INK, 4, 10)
    p.text(960, 682, "SUZUKI DJ", 22, (250, 206, 40))
    for i, c in enumerate(REGGAE):
        p.ell(880 + i * 70, 720, 14, 14, c, INK, 2)
    # gauges on the right (driver side)
    for cx in (1500, 1620):
        p.ell(cx, 680, 36, 36, (20, 20, 24), INK, 3)
        p.line([(cx, 680), (cx + 18, 662)], (250, 206, 40), 3)
    # rear-view mirror + fuzzy dice
    p.rect(880, 70, 1040, 130, (30, 28, 32), INK, 4, 8)
    p.rect(892, 80, 1028, 120, (160, 200, 220), INK, 3)
    for i, c in enumerate(REGGAE):
        p.line([(1060 + i * 36, 90), (1060 + i * 36, 170 + i * 12)], (230, 230, 230), 3)
        p.rect(1048 + i * 36, 170 + i * 12, 1076 + i * 36, 200 + i * 12, c, INK, 3, 5)
    # grab handles on the pillars
    for x in (90, 1830):
        p.rect(x - 8, 200, x + 8, 360, (200, 60, 60), INK, 3, 6)
    # front headrests (behind the heads)
    for (a, b, c, d), col in ((HEADREST_L, (150, 42, 52)), (HEADREST_R, (58, 58, 68))):
        p.rect(a + 40, b, c - 40, b + 40, (200, 200, 208), INK, 4, 10)   # rail
        p.rect(a, b + 28, c, d, col, INK, 5, 28)
        p.rect(a + 18, b + 44, c - 18, d - 16, (col[0] + 20, col[1] + 10, col[2] + 10), None)
    # floor carpet between / below the seats
    p.rect(0, 900, 1920, 1080, (50, 46, 48), None)
    p.line([(0, 900), (1920, 900)], INK, 4)


def draw_cabin_fg(frame, cam):
    """Foreground: front seat backs (cover torsos, not heads or the wheel) + rear bench headrests."""
    from PIL import Image, ImageDraw
    cx, cy, z = cam
    W, H = frame.size

    def scr(x, y):
        return (x - cx) * z + W / 2, (y - cy) * z + H / 2

    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer, "RGBA")

    def box(rect, fill, r=28, w=5):
        a, b, c, e = rect
        p0, p1 = scr(a, b), scr(c, e)
        d.rounded_rectangle([p0[0], p0[1], p1[0], p1[1]], radius=int(r * z), fill=fill + (255,),
                            outline=(20, 16, 18, 255), width=max(2, int(w * z)))

    # lower front seat backs — tops sit just under the headrests so heads stay visible
    box((60, 630, 730, 1120), (136, 36, 46), 36)
    box((90, 655, 700, 900), (160, 50, 58), 24)
    box((1480, 730, 1900, 1120), (52, 52, 62), 36)
    box((1510, 755, 1870, 960), (70, 70, 82), 24)
    # rear bench headrests (closest to camera, bottom corners)
    box((-60, 800, 500, 1160), (110, 30, 40), 40)
    box((200, 820, 460, 1000), (140, 44, 52), 28)
    box((1420, 800, 2000, 1160), (110, 30, 40), 40)
    box((1460, 820, 1760, 1000), (140, 44, 52), 28)
    if frame.mode == "RGBA":
        frame.alpha_composite(layer)
    else:
        frame.paste(layer, (0, 0), layer)


def set_angkot_speakers(p):
    set_angkot_dalam(p)


SETS.update({"angkot_dalam": set_angkot_dalam})
ROOMS = {"angkot_dalam": "indoor"}
LAMPS = {"angkot_dalam": (960, 80)}
