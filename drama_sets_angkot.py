"""Inside Mas Suzuki's reggae angkot (BT-40): side cut-away, long passenger bench (seat top y~840, matches the
rig's seated hip height), driver seat + dashboard + steering wheel on the right, 2 big speakers on the back
wall, fuzzy dice, reggae stripes. Windows (WINDOWS) show the street scrolling by (fx 'angkot_ride')."""
from __future__ import annotations

from drama_sets import INK, SETS

WINDOWS = [(120, 170, 520, 470), (580, 170, 980, 470), (1040, 170, 1380, 470)]
REGGAE = ((226, 44, 44), (250, 206, 40), (40, 160, 70))


def set_angkot_dalam(p):
    p.rect(0, 0, 1920, 1080, (44, 40, 46), None)
    p.rect(0, 0, 1920, 110, (30, 28, 32), INK, 4)                # roof lining
    for i, c in enumerate(REGGAE):                                # reggae band under the windows
        p.rect(0, 500 + i * 34, 1920, 534 + i * 34, c, None)
    for (x0, y0, x1, y1) in WINDOWS:
        p.rect(x0 - 14, y0 - 14, x1 + 14, y1 + 14, (70, 66, 74), INK, 5, 16)
        p.rect(x0, y0, x1, y1, (150, 205, 240), INK, 5, 10)
    # handrail + hanging straps
    p.line([(60, 140), (1420, 140)], (190, 190, 196), 10)
    for x in range(200, 1400, 260):
        p.line([(x, 140), (x, 200)], (200, 60, 60), 6)
        p.ell(x, 214, 18, 16, None, (200, 60, 60), 6)
    p.rect(1440, 110, 1920, 860, (36, 34, 40), INK, 5)            # driver cabin wall
    p.rect(1480, 170, 1880, 450, (170, 220, 245), INK, 6, 24)     # windscreen
    p.rect(1450, 640, 1900, 720, (60, 56, 62), INK, 5, 14)        # dashboard
    p.ell(1600, 600, 90, 90, None, (20, 18, 22), 18)               # steering wheel
    p.line([(1600, 600), (1600, 690)], (20, 18, 22), 14)
    for i, c in enumerate(REGGAE):                                 # fuzzy dice / hanging charm
        p.line([(1700 + i * 40, 170), (1700 + i * 40, 260 + i * 10)], (230, 230, 230), 3)
        p.rect(1686 + i * 40, 260 + i * 10, 1714 + i * 40, 288 + i * 10, c, INK, 3, 6)
    p.text(1680, 520, "SUZUKI", 64, (250, 206, 40), stroke=5)
    p.text(1680, 580, "DJ JALANAN", 36, (255, 255, 255), stroke=4)
    # passenger bench (long seat along the side) + driver seat
    p.rect(60, 800, 1400, 850, (150, 40, 50), INK, 5, 18)
    p.rect(60, 850, 1400, 880, (110, 30, 40), INK, 4)
    p.rect(1480, 790, 1700, 850, (60, 60, 70), INK, 5, 16)
    p.rect(1480, 650, 1530, 850, (60, 60, 70), INK, 5, 12)
    # floor
    p.rect(0, 880, 1920, 1080, (70, 66, 64), None)
    p.line([(0, 880), (1920, 880)], INK, 4)
    for x in range(0, 1920, 120):
        p.line([(x, 900), (x + 60, 1080)], (90, 86, 84), 3)
    # sign
    p.rect(560, 40, 1100, 96, (250, 206, 40), INK, 4, 14)
    p.text(830, 68, "DILARANG NGUTANG!", 40, INK)


def set_angkot_speakers(p):
    """Angkot interior seen from the front looking back: the 2 big speakers fill the back door."""
    set_angkot_dalam(p)


SETS.update({"angkot_dalam": set_angkot_dalam})
ROOMS = {"angkot_dalam": "indoor"}
LAMPS = {"angkot_dalam": (760, 120)}
