"""Original friendly cartoon ghost ("Hantu Kenari") drawn procedurally as an overlay (no TTS, no extra assets).
Used by the 'ghost' fx in drama_yt.py: floats, bobs, blinks; moods: spooky | cute | shy | angry."""
from __future__ import annotations

import math

from PIL import Image, ImageDraw

INK = (38, 28, 30, 255)


def draw_ghost(frame, sx, sy, scale, t, mood="spooky", alpha=0.9, flip=False, look=0.0):
    """sx, sy = centre of the ghost's body in screen px; scale 1.0 = ~300 px tall."""
    s = scale
    W, H = frame.size
    layer = Image.new("RGBA", (int(520 * s), int(560 * s)), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = layer.width / 2, layer.height / 2
    sway = math.sin(t * 2.6) * 12 * s
    bob = math.sin(t * 3.1) * 8 * s
    top, bot = cy - 150 * s, cy + 150 * s
    wid = 105 * s
    hem = []
    n = 7
    for k in range(n + 1):
        x = cx + wid - (2 * wid) * k / n
        y = bot + (18 * s if k % 2 == 0 else -14 * s) + math.sin(t * 5 + k) * 7 * s
        hem.append((x, y))
    # simpler, robust: dome (left->right over the top) + right edge + hem right->left
    dome = [(cx - wid * math.cos(math.radians(a)), top + 105 * s - 105 * s * math.sin(math.radians(a)))
            for a in range(0, 181, 6)]
    shape = dome + [(cx + wid, bot)] + [(x, y) for x, y in hem[1:]] + [(cx - wid, bot)]
    shape = [(x + sway * max(0.0, (y - top - 105 * s) / (bot - top)) * 0.9, y + bob) for x, y in shape]
    d.polygon(shape, fill=(246, 249, 255, 255))
    d.line(shape + [shape[0]], fill=INK, width=max(2, int(6 * s)), joint="curve")
    # arms (stubby, waving)
    wave = math.sin(t * 4.5) * 14 * s
    for side in (-1, 1):
        ax = cx + side * (wid - 4 * s) + sway * 0.5
        ay = cy + 10 * s + bob
        d.ellipse([ax + side * 18 * s - 30 * s, ay - 20 * s + (wave if side == 1 else -wave * 0.5) - 16 * s - 20 * s * (mood == "spooky"),
                   ax + side * 18 * s + 30 * s, ay + 22 * s + (wave if side == 1 else -wave * 0.5) - 16 * s - 20 * s * (mood == "spooky")],
                  fill=(246, 249, 255, 255), outline=INK, width=max(2, int(5 * s)))
    # face
    fx = cx + sway * 0.3 + look * 8 * s
    fy = cy - 60 * s + bob
    blink = (t % 3.7) < 0.12
    for side in (-1, 1):
        ex = fx + side * 42 * s
        if blink:
            d.line([ex - 18 * s, fy, ex + 18 * s, fy], fill=INK, width=max(2, int(5 * s)))
        else:
            rx, ry = (24 * s, 34 * s) if mood != "cute" else (26 * s, 30 * s)
            d.ellipse([ex - rx, fy - ry, ex + rx, fy + ry], fill=(255, 255, 255, 255), outline=INK, width=max(2, int(5 * s)))
            px = ex + look * 8 * s
            d.ellipse([px - 11 * s, fy - 12 * s, px + 11 * s, fy + 14 * s], fill=INK)
            d.ellipse([px - 4 * s, fy - 8 * s, px + 2 * s, fy - 2 * s], fill=(255, 255, 255, 255))
        if mood == "angry":
            d.line([ex - side * 26 * s, fy - 46 * s + side * 8 * s, ex + side * 26 * s, fy - 30 * s - side * 8 * s], fill=INK, width=max(2, int(7 * s)))
    my = fy + 62 * s
    if mood == "spooky":
        d.ellipse([fx - 22 * s, my - 6 * s, fx + 22 * s, my + 40 * s + math.sin(t * 6) * 5 * s], fill=(70, 30, 50, 255), outline=INK, width=max(2, int(5 * s)))
    elif mood in ("cute", "shy"):
        d.arc([fx - 28 * s, my - 22 * s, fx + 28 * s, my + 18 * s], 15, 165, fill=INK, width=max(2, int(6 * s)))
        d.ellipse([fx - 78 * s, my - 24 * s, fx - 46 * s, my - 4 * s], fill=(255, 170, 190, 200))
        d.ellipse([fx + 46 * s, my - 24 * s, fx + 78 * s, my - 4 * s], fill=(255, 170, 190, 200))
    else:
        d.arc([fx - 28 * s, my - 4 * s, fx + 28 * s, my + 36 * s], 195, 345, fill=INK, width=max(2, int(6 * s)))
    if alpha < 1.0:
        a = layer.getchannel("A").point(lambda v: int(v * alpha))
        layer.putalpha(a)
    if flip:
        layer = layer.transpose(Image.FLIP_LEFT_RIGHT)
    frame.paste(layer, (int(sx - layer.width / 2), int(sy - layer.height / 2)), layer)
