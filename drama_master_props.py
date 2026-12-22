"""Fixed world-coordinate dressing for the Pararel hospital master.

Props stay against the rear wall, away from door jambs and the running lane.
No randomness, no new audio, no change to the original episode/legacy plate.
"""
from __future__ import annotations
from PIL import ImageDraw
import math

# x is the left edge of a deliberately fixed extent, in wing-local coordinates.
# Keep these positions unchanged when extending another arc.
POSITIONS = {
    "west": [
        ("damp", 390), ("stretcher", 1110), ("pipe", 2295),
        ("wheelchair", 3170), ("damp", 3850), ("bench", 4690)],
    "east": [
        ("damp", 280), ("stretcher", 1120), ("pipe", 2305),
        ("wheelchair", 3240), ("bench", 3960), ("damp", 4750)],
    "stock": [
        ("stretcher", 380), ("damp", 1405), ("bench", 2160),
        ("wheelchair", 3090), ("pipe", 4100), ("damp", 5000),
        ("stretcher", 5840), ("bench", 6750), ("damp", 7780),
        ("wheelchair", 8630)],
}
WIDTH = {"damp": 140, "stretcher": 415, "pipe": 146, "wheelchair": 180, "bench": 300}
INK = "#354641"
METAL = "#98a59e"
DARK_METAL = "#596963"
CLOTH = "#aeb8b1"
CLOTH_SHADOW = "#899b94"
PUDDLE = "#687e7b"


def validate(wing, width, doors):
    if wing not in POSITIONS:
        raise ValueError("Unknown hospital dressing")
    for kind, x in POSITIONS[wing]:
        right = x + WIDTH[kind]
        if not 0 <= x < right < width:
            raise ValueError(f"{wing}: off-plate prop {kind} at {x}")
        for door in doors:
            dx = door["x"]
            # Space for the door label, star, moving leaf and arm reach.
            if not (right < dx - 52 or x > dx + 204 + 52):
                raise ValueError(f"{wing}: {kind} blocks door {door['label']}")
    for i, (k, x) in enumerate(POSITIONS[wing]):
        for k2, x2 in POSITIONS[wing][i+1:]:
            if not (x + WIDTH[k] < x2 or x2 + WIDTH[k2] < x):
                raise ValueError(f"{wing}: fixed props overlap")
    return True


def _wheel(d, x, y, r=14):
    d.ellipse((x-r,y-r,x+r,y+r),fill="#3a4945",outline=INK,width=3)
    d.ellipse((x-6,y-6,x+6,y+6),fill="#8c9992",outline=INK,width=2)


def _stretcher(d,x):
    # Parked parallel to the wall, with its wheels on the rear floor strip.
    d.ellipse((x+10,831,x+400,864),fill="#77847d")
    d.rounded_rectangle((x+16,701,x+397,752),8,fill=CLOTH,outline=INK,width=4)
    d.rounded_rectangle((x+28,710,x+105,741),5,fill="#c6cec6",outline="#82928b",width=2)
    d.rectangle((x+124,713,x+385,745),fill="#9eaca5")
    d.line((x+35,772,x+380,772),fill=METAL,width=12)
    d.line((x+43,750,x+65,839),fill=INK,width=7)
    d.line((x+366,750,x+350,839),fill=INK,width=7)
    d.line((x+58,805,x+358,805),fill=DARK_METAL,width=7)
    for wx in (x+67,x+350):
        _wheel(d,wx,842,15)
    # Folded side rail with two clearly attached feet.
    d.line((x+125,700,x+125,674,x+314,674,x+314,700),fill=INK,width=6)
    d.line((x+18,700,x+18,659,x+53,659),fill=DARK_METAL,width=6)


def _wheelchair(d,x):
    d.ellipse((x+5,830,x+174,867),fill="#77847d")
    # Main wheel, small caster and stable metal frame.
    d.ellipse((x+20,740,x+112,850),fill="#67736b",outline=INK,width=7)
    d.ellipse((x+37,756,x+95,835),fill="#86948d",outline=INK,width=3)
    for x2,y2 in ((x+66,760),(x+38,789),(x+96,789),(x+66,830)):
        d.line((x+66,795,x2,y2),fill=DARK_METAL,width=3)
    d.line((x+18,662,x+37,662,x+48,739,x+119,739,x+139,801),fill=INK,width=8)
    d.line((x+56,753,x+115,805,x+147,805),fill=METAL,width=8)
    d.rounded_rectangle((x+44,681,x+80,742),5,fill="#576c67",outline=INK,width=3)
    d.rounded_rectangle((x+52,728,x+121,748),4,fill="#617873",outline=INK,width=3)
    _wheel(d,x+146,838,12)


def _bench(d,x):
    d.ellipse((x+8,821,x+292,852),fill="#77847d")
    # Three late-90s plastic waiting chairs, all feet at wall-side.
    for cx in (x+6,x+104,x+202):
        d.rounded_rectangle((cx+3,668,cx+83,740),10,fill="#82978f",outline=INK,width=3)
        d.rounded_rectangle((cx,735,cx+89,763),5,fill="#a0aca4",outline=INK,width=3)
        d.line((cx+12,762,cx+12,823),fill=INK,width=6)
        d.line((cx+76,762,cx+76,823),fill=INK,width=6)
    d.line((x+16,787,x+282,787),fill=DARK_METAL,width=7)


def _damp(d,x):
    # Small irregular moisture stains, not blood, masked to wall above skirting.
    d.polygon([(x+4,305),(x+26,291),(x+48,304),(x+67,294),
               (x+93,309),(x+128,300),(x+137,324),(x+121,354),
               (x+96,346),(x+81,375),(x+57,354),(x+34,367),
               (x+18,341)],fill="#62776a")
    d.line((x+34,367,x+39,404,x+32,423),fill="#5d7166",width=3)
    d.line((x+81,375,x+79,418),fill="#5e7366",width=3)
    d.line((x+121,354,x+124,383),fill="#5d7166",width=2)


def _pipe(d,x):
    # Utility conduit with real downward valve; dry walls elsewhere.
    d.line((x+21,175,x+21,560,x+74,560,x+74,694,x+104,694),fill=INK,width=15,joint="curve")
    d.line((x+21,175,x+21,560,x+74,560,x+74,694,x+104,694),fill="#84938a",width=9,joint="curve")
    for y in (235,430,541):
        d.rectangle((x+9,y,x+32,y+10),fill="#687c70",outline=INK,width=2)
    d.rounded_rectangle((x+65,605,x+82,630),4,fill="#a49c70",outline=INK,width=3)
    d.line((x+56,616,x+91,616),fill="#8f8660",width=5)
    # Stain where water tracked down the wall and a shallow stationary puddle.
    d.line((x+105,701,x+107,753),fill="#55746e",width=2)
    d.ellipse((x+24,814,x+141,846),fill=PUDDLE,outline="#596f6a",width=2)
    d.arc((x+43,823,x+122,837),195,346,fill="#b1bcb1",width=2)


def dress(im, wing, width, doors):
    """Add only fixed background props. Draw before actors, lighting or doors animate."""
    validate(wing, width, doors)
    d = ImageDraw.Draw(im)
    drawers = {"damp": _damp, "stretcher": _stretcher, "pipe": _pipe,
               "wheelchair": _wheelchair, "bench": _bench}
    for k,x in POSITIONS[wing]:
        drawers[k](d, x)
    return im


def animate_drip(crop, wing, offset, time):
    """Gravity-like small drop, optional. No motion when outside the actual camera crop."""
    if time is None or not math.isfinite(float(time)):
        return crop
    d = ImageDraw.Draw(crop)
    # Fixed phase per wing so there is no random moving geometry.
    for k, wx in POSITIONS.get(wing, []):
        if k != "pipe":
            continue
        x = wx + 104 - offset
        if not -20 <= x <= crop.width + 20:
            continue
        phase = float(time) % 2.3
        if phase <= .71:
            y = round(705 + 121 * (phase / .71) ** 2)
            d.ellipse((x-2,y-3,x+2,y+4),fill="#b0c0bc",outline="#5b756f")
        elif phase < .98:
            r = 5 + int(20 * (phase-.71)/.27)
            d.ellipse((x-r,832-r*.18,x+r,832+r*.18),outline="#a5b4aa",width=1)
    return crop
