#!/usr/bin/env python3
"""2D cut-out cartoon renderer for the Pararel Story channel.

Original Indonesian human + folklore-spirit designs (not copies of any
existing YouTube cast). Prefers cached generated character sheets and
painted background plates in horror_assets/, with a procedural fallback.
Limited animation: expression swaps, lip flap, hops, bob/breathing,
Ken Burns camera, flicker, fog, and jump-scare punches.
"""
from __future__ import annotations

import math
import os
import subprocess
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = Path(__file__).resolve().parent
FONT_TITLE = Path("/usr/share/fonts/truetype/sand-box/google/Sarabun/Sarabun-ExtraBold.ttf")
FONT_UI = Path("/usr/share/fonts/truetype/sand-box/google/Sarabun/Sarabun-Bold.ttf")
FONT_BODY = Path("/usr/share/fonts/truetype/sand-box/google/Sarabun/Sarabun-Medium.ttf")
FONT_FALLBACK = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")

CHANNEL = "Pararel Story"

# Display names (original; not taken from any existing cartoon).
NAMES = {
    "narrator": "Narator",
    "raka": "Raka",
    "mira": "Mira",
    "lestari": "Bu Lestari",
    "pocong": "Dedi",
    "nyai": "Nyai",
    "cilik": "Cilik",
    "rang": "Mang Rang",
}

# kind: human | pocong | kuntilanak | tuyul | leak
CHARS = {
    "raka": {
        "kind": "human", "sex": "m", "scale": 1.0,
        "skin": (214, 164, 122), "skin2": (196, 140, 100),
        "hair": (28, 20, 16), "cloth": (226, 112, 42), "cloth2": (186, 78, 28),
        "pants": (44, 50, 72), "shoes": (36, 30, 28),
        "eye": (28, 22, 18),
    },
    "mira": {
        "kind": "human", "sex": "f", "scale": 0.96,
        "skin": (200, 146, 110), "skin2": (184, 126, 94),
        "hair": (22, 16, 14), "cloth": (28, 138, 138), "cloth2": (18, 100, 104),
        "pants": (48, 52, 74), "shoes": (188, 44, 54),
        "eye": (28, 22, 18), "clip": (220, 48, 58),
    },
    "lestari": {
        "kind": "human", "sex": "f", "scale": 0.92,
        "skin": (186, 134, 100), "skin2": (168, 114, 84),
        "hair": (62, 44, 36), "gray": (140, 132, 124),
        "cloth": (122, 48, 78), "cloth2": (88, 32, 56),
        "pants": (42, 62, 70), "shoes": (40, 32, 28),
        "eye": (28, 22, 18), "glasses": True,
    },
    "pocong": {
        "kind": "pocong", "sex": "m", "scale": 0.95,
        "skin": (226, 210, 188), "skin2": (200, 188, 168),
        "hair": (40, 34, 30), "cloth": (244, 244, 236), "cloth2": (220, 220, 210),
        "rope": (118, 96, 64), "eye": (32, 24, 20),
    },
    "nyai": {
        "kind": "kuntilanak", "sex": "f", "scale": 1.08,
        "skin": (228, 234, 226), "skin2": (204, 214, 206),
        "hair": (10, 10, 12), "cloth": (246, 246, 248), "cloth2": (210, 214, 220),
        "lips": (150, 48, 60), "eye": (20, 16, 16), "glow": (210, 30, 36),
    },
    "cilik": {
        "kind": "tuyul", "sex": "m", "scale": 0.58,
        "skin": (222, 176, 128), "skin2": (200, 150, 108),
        "hair": (28, 20, 16), "cloth": (204, 40, 44), "cloth2": (160, 24, 30),
        "pants": (204, 40, 44), "shoes": (222, 176, 128),
        "eye": (28, 22, 18),
    },
    "rang": {
        "kind": "leak", "sex": "m", "scale": 1.0,
        "skin": (176, 132, 92), "skin2": (150, 108, 74),
        "hair": (236, 232, 224), "cloth": (28, 28, 30), "cloth2": (240, 236, 228),
        "pants": (36, 36, 38), "shoes": (30, 26, 22),
        "eye": (20, 14, 12), "glow": (180, 30, 30),
    },
}

BACKGROUNDS = ("kos", "lorong", "kampung", "rumah_tua", "kuburan")

ASSET_DIR = BASE / "horror_assets"
EXPRS = ("normal", "talk", "kaget", "takut", "ketawa")


def _asset_cutout_path(name: str, expr: str) -> Path | None:
    for key in (f"{name}_{expr}", f"{name}_normal"):
        path = ASSET_DIR / "chars" / f"{key}.png"
        if path.is_file():
            return path
    return None


@lru_cache(maxsize=64)
def _asset_cutout(name: str, expr: str) -> Image.Image | None:
    path = _asset_cutout_path(name, expr)
    if path is None:
        return None
    return Image.open(path).convert("RGBA")


@lru_cache(maxsize=16)
def _asset_bg(name: str) -> Image.Image | None:
    path = ASSET_DIR / "bg" / f"{name}.jpg"
    if not path.is_file():
        path = ASSET_DIR / "bg" / f"{name}.png"
    if path.is_file():
        return Image.open(path).convert("RGB")
    return None


def expr_for(action: str, lvl: int = 0, scare: bool = False) -> str:
    if scare or action in {"scare", "kaget"}:
        return "kaget"
    if action in {"scared", "takut"}:
        return "takut"
    if action in {"laugh", "ketawa"}:
        return "ketawa"
    if lvl >= 2 or action in {"talk", "point", "wave"}:
        return "talk"
    return "normal"


def has_asset(name: str, expr: str = "normal") -> bool:
    return _asset_cutout_path(name, expr) is not None



def _font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    for p in (path, FONT_FALLBACK):
        if p.is_file():
            try:
                return ImageFont.truetype(str(p), size)
            except OSError:
                continue
    return ImageFont.load_default()


def _aa_canvas(w: int, h: int, scale: int = 2) -> tuple[Image.Image, ImageDraw.ImageDraw, int]:
    im = Image.new("RGBA", (max(2, w * scale), max(2, h * scale)), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im), scale


def _down(im: Image.Image, scale: int) -> Image.Image:
    if scale <= 1:
        return im
    return im.resize((max(1, im.width // scale), max(1, im.height // scale)), Image.LANCZOS)


def _outline_ellipse(d: ImageDraw.ImageDraw, box, fill, outline, width: int) -> None:
    d.ellipse(box, fill=fill, outline=outline, width=max(1, width))


def _outline_poly(d: ImageDraw.ImageDraw, pts, fill, outline, width: int) -> None:
    d.polygon(pts, fill=fill, outline=outline)
    if width > 1:
        d.line(pts + [pts[0]], fill=outline, width=width, joint="curve")


def _capsule(d: ImageDraw.ImageDraw, x0, y0, x1, y1, r, fill, outline, width: int) -> None:
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    pts = [
        (x0 + px * r, y0 + py * r),
        (x1 + px * r, y1 + py * r),
        (x1 - px * r, y1 - py * r),
        (x0 - px * r, y0 - py * r),
    ]
    d.polygon(pts, fill=fill)
    d.ellipse((x0 - r, y0 - r, x0 + r, y0 + r), fill=fill)
    d.ellipse((x1 - r, y1 - r, x1 + r, y1 + r), fill=fill)
    d.line([(x0 + px * r, y0 + py * r), (x1 + px * r, y1 + py * r)], fill=outline, width=width)
    d.line([(x0 - px * r, y0 - py * r), (x1 - px * r, y1 - py * r)], fill=outline, width=width)
    d.arc((x0 - r, y0 - r, x0 + r, y0 + r), 0, 360, fill=outline, width=width)
    d.arc((x1 - r, y1 - r, x1 + r, y1 + r), 0, 360, fill=outline, width=width)


def _shade(c, k: float) -> tuple[int, int, int]:
    return tuple(max(0, min(255, int(v * k))) for v in c)  # type: ignore[return-value]


def _mix(a, b, t: float) -> tuple[int, int, int]:
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))  # type: ignore[return-value]


# ---------------------------------------------------------------- backgrounds

def _stars(d: ImageDraw.ImageDraw, W: int, H: int, n: int = 80, seed: int = 1) -> None:
    rng = (seed * 1103515245 + 12345) & 0x7FFFFFFF
    for i in range(n):
        rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
        x = rng % W
        rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
        y = int((rng % max(1, int(H * 0.55))))
        rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
        r = 1 + (rng % 3)
        a = 140 + (rng % 100)
        col = (255, 250, 220, a) if False else (255, 250, 220)
        d.ellipse((x - r, y - r, x + r, y + r), fill=col)


def _moon(d: ImageDraw.ImageDraw, cx, cy, r, outline, width) -> None:
    _outline_ellipse(d, (cx - r, cy - r, cx + r, cy + r), (250, 244, 210), outline, width)
    _outline_ellipse(d, (cx - r * 0.15, cy - r * 0.2, cx + r * 0.45, cy + r * 0.4), (232, 222, 180), None, 0)
    _outline_ellipse(d, (cx - r * 0.55, cy + r * 0.1, cx - r * 0.25, cy + r * 0.35), (232, 222, 180), None, 0)


def draw_background(name: str, W: int, H: int, t: float = 0.0) -> Image.Image:
    """Paint a stylized night scene larger than the frame so the camera can pan."""
    name = name if name in BACKGROUNDS else "kampung"
    pad_x, pad_y = int(W * 0.22), int(H * 0.16)
    BW, BH = W + 2 * pad_x, H + 2 * pad_y
    im = Image.new("RGB", (BW, BH), (8, 10, 22))
    d = ImageDraw.Draw(im)
    ink = (12, 10, 16)
    w = max(2, BW // 500)

    if name in ("kampung", "kuburan"):
        for y in range(BH):
            u = y / max(1, BH - 1)
            if u < 0.62:
                col = _mix((10, 14, 36), (36, 28, 62), u / 0.62)
            else:
                col = _mix((22, 28, 24), (10, 16, 14), (u - 0.62) / 0.38)
            d.line([(0, y), (BW, y)], fill=col)
        _stars(d, BW, int(BH * 0.55), 90, 11 if name == "kampung" else 29)
        _moon(d, int(BW * 0.78), int(BH * 0.18), int(min(BW, BH) * 0.07), ink, w)
        # fog band
        fog = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
        fd = ImageDraw.Draw(fog)
        fd.ellipse((-BW * 0.1, BH * 0.62, BW * 1.1, BH * 1.05), fill=(180, 190, 200, 40))
        im = Image.alpha_composite(im.convert("RGBA"), fog).convert("RGB")
        d = ImageDraw.Draw(im)
        ground_y = int(BH * 0.72)
        d.rectangle((0, ground_y, BW, BH), fill=(18, 22, 18))
        if name == "kampung":
            # dirt path
            d.polygon(
                [(BW * 0.38, ground_y), (BW * 0.62, ground_y), (BW * 0.78, BH), (BW * 0.22, BH)],
                fill=(42, 34, 24),
            )
            houses = [
                (0.08, 0.46, 0.22, 0.72, (62, 44, 36)),
                (0.28, 0.50, 0.20, 0.72, (48, 56, 52)),
                (0.62, 0.48, 0.24, 0.72, (70, 48, 40)),
                (0.82, 0.52, 0.16, 0.72, (52, 42, 48)),
            ]
            for x, y0, ww, y1, col in houses:
                x0, x1 = int(x * BW), int((x + ww) * BW)
                ya, yb = int(y0 * BH), int(y1 * BH)
                d.rectangle((x0, ya + (yb - ya) * 0.28, x1, yb), fill=col, outline=ink, width=w)
                peak = ((x0 + x1) // 2, ya)
                d.polygon([(x0 - 8, ya + (yb - ya) * 0.32), peak, (x1 + 8, ya + (yb - ya) * 0.32)], fill=_shade(col, 0.7), outline=ink)
                # window glow
                wx = (x0 + x1) // 2
                wy = ya + int((yb - ya) * 0.58)
                d.rectangle((wx - 10, wy - 12, wx + 10, wy + 12), fill=(255, 200, 90), outline=ink, width=max(1, w - 1))
            # banana / palm silhouettes
            for px, sx in ((0.18, 1.0), (0.90, 1.15), (0.02, 0.8)):
                tx = int(px * BW)
                top = int(BH * 0.38 * sx)
                d.line([(tx, ground_y), (tx, top)], fill=(16, 24, 16), width=8)
                for ang in range(-3, 4):
                    a = math.radians(ang * 22 - 90)
                    d.line([(tx, top), (tx + int(70 * math.cos(a) * sx), top + int(28 * math.sin(a)))], fill=(16, 24, 16), width=6)
        else:
            # gravestones — simple cartoon stones, no graphic content
            stones = [(0.18, 0.78), (0.32, 0.82), (0.55, 0.80), (0.70, 0.84), (0.86, 0.78)]
            for i, (sx, sy) in enumerate(stones):
                x = int(sx * BW)
                y = int(sy * BH)
                ww, hh = 38 + (i % 3) * 8, 58 + (i % 2) * 10
                d.rounded_rectangle((x - ww // 2, y - hh, x + ww // 2, y), radius=14, fill=(70, 74, 72), outline=ink, width=w)
                d.ellipse((x - 6, y - hh + 14, x + 6, y - hh + 26), outline=(50, 52, 50), width=2)
            # trees
            for px in (0.08, 0.48, 0.92):
                tx = int(px * BW)
                d.line([(tx, ground_y), (tx, int(BH * 0.28))], fill=(14, 20, 14), width=10)
                d.ellipse((tx - 70, int(BH * 0.16), tx + 70, int(BH * 0.46)), fill=(16, 28, 18))

    elif name == "kos":
        # messy kosan bedroom at night
        d.rectangle((0, 0, BW, BH), fill=(36, 32, 40))
        # back wall
        d.rectangle((0, 0, BW, int(BH * 0.68)), fill=(58, 48, 54))
        # dirty wall patches
        d.rectangle((int(BW * 0.7), int(BH * 0.1), int(BW * 0.86), int(BH * 0.32)), fill=(66, 56, 60))
        # floor
        d.rectangle((0, int(BH * 0.68), BW, BH), fill=(42, 32, 26))
        for i in range(8):
            x = int(BW * i / 8)
            d.line([(x, int(BH * 0.68)), (x, BH)], fill=(34, 26, 20), width=2)
        # window + moonlight
        wx0, wy0, wx1, wy1 = int(BW * 0.62), int(BH * 0.12), int(BW * 0.92), int(BH * 0.48)
        d.rectangle((wx0, wy0, wx1, wy1), fill=(28, 40, 72), outline=ink, width=w + 2)
        d.line([((wx0 + wx1) // 2, wy0), ((wx0 + wx1) // 2, wy1)], fill=ink, width=w)
        d.line([(wx0, (wy0 + wy1) // 2), (wx1, (wy0 + wy1) // 2)], fill=ink, width=w)
        moon_glow = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
        ImageDraw.Draw(moon_glow).rectangle((wx0, wy0, wx1, wy1), fill=(160, 190, 255, 50))
        ImageDraw.Draw(moon_glow).polygon(
            [(wx1, wy1), (int(BW * 0.95), BH), (int(BW * 0.5), BH), (wx0, wy1)],
            fill=(140, 170, 230, 28),
        )
        im = Image.alpha_composite(im.convert("RGBA"), moon_glow).convert("RGB")
        d = ImageDraw.Draw(im)
        # mattress
        d.rounded_rectangle((int(BW * 0.04), int(BH * 0.62), int(BW * 0.48), int(BH * 0.88)), radius=12, fill=(90, 78, 70), outline=ink, width=w)
        d.rounded_rectangle((int(BW * 0.06), int(BH * 0.58), int(BW * 0.22), int(BH * 0.70)), radius=10, fill=(200, 196, 188), outline=ink, width=w)
        # desk + lamp
        d.rectangle((int(BW * 0.72), int(BH * 0.58), int(BW * 0.96), int(BH * 0.70)), fill=(86, 62, 44), outline=ink, width=w)
        d.rectangle((int(BW * 0.74), int(BH * 0.70), int(BW * 0.78), int(BH * 0.88)), fill=(70, 50, 36), outline=ink, width=w)
        d.rectangle((int(BW * 0.90), int(BH * 0.70), int(BW * 0.94), int(BH * 0.88)), fill=(70, 50, 36), outline=ink, width=w)
        d.ellipse((int(BW * 0.86), int(BH * 0.42), int(BW * 0.94), int(BH * 0.58)), fill=(255, 210, 120), outline=ink, width=w)
        d.line([(int(BW * 0.90), int(BH * 0.58)), (int(BW * 0.90), int(BH * 0.62))], fill=ink, width=w + 1)
        # door
        d.rectangle((int(BW * 0.04), int(BH * 0.18), int(BW * 0.20), int(BH * 0.68)), fill=(72, 52, 42), outline=ink, width=w)
        d.ellipse((int(BW * 0.16), int(BH * 0.42), int(BW * 0.185), int(BH * 0.46)), fill=(200, 170, 80), outline=ink, width=max(1, w - 1))
        # poster
        d.rectangle((int(BW * 0.24), int(BH * 0.16), int(BW * 0.40), int(BH * 0.40)), fill=(40, 70, 90), outline=ink, width=w)

    elif name == "lorong":
        d.rectangle((0, 0, BW, BH), fill=(28, 24, 26))
        # perspective hallway
        d.polygon([(int(BW * 0.28), int(BH * 0.18)), (int(BW * 0.72), int(BH * 0.18)), (BW, BH), (0, BH)], fill=(44, 38, 40))
        d.polygon([(int(BW * 0.28), int(BH * 0.18)), (int(BW * 0.72), int(BH * 0.18)), (int(BW * 0.66), int(BH * 0.58)), (int(BW * 0.34), int(BH * 0.58))], fill=(36, 32, 34))
        # far door
        d.rectangle((int(BW * 0.42), int(BH * 0.28), int(BW * 0.58), int(BH * 0.58)), fill=(30, 24, 22), outline=ink, width=w)
        # side doors
        for side, label in ((0.08, "3A"), (0.78, "3B")):
            x0 = int(side * BW)
            d.polygon(
                [(x0, int(BH * 0.22)), (x0 + int(BW * 0.14), int(BH * 0.26)), (x0 + int(BW * 0.14), int(BH * 0.78)), (x0, int(BH * 0.88))],
                fill=(70, 52, 44), outline=ink,
            )
        # flickering bulb
        flick = 0.75 + 0.25 * math.sin(t * 11.0) * math.sin(t * 3.7)
        br = int(220 * flick)
        cx, cy = int(BW * 0.5), int(BH * 0.14)
        d.ellipse((cx - 18, cy - 10, cx + 18, cy + 16), fill=(br, br - 20, 120), outline=ink, width=w)
        glow = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse((cx - 120, cy - 40, cx + 120, cy + 180), fill=(255, 220, 120, int(28 * flick)))
        im = Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")
        d = ImageDraw.Draw(im)
        # stairs hint
        for i in range(5):
            y = int(BH * 0.70 + i * BH * 0.05)
            d.rectangle((int(BW * 0.34), y, int(BW * 0.66), y + 8), fill=(50, 42, 40), outline=ink, width=1)

    else:  # rumah_tua
        d.rectangle((0, 0, BW, BH), fill=(40, 32, 28))
        d.rectangle((0, 0, BW, int(BH * 0.70)), fill=(64, 48, 40))
        # wood planks
        for i in range(6):
            y = int(BH * 0.08 + i * BH * 0.10)
            d.line([(0, y), (BW, y)], fill=(50, 38, 32), width=2)
        d.rectangle((0, int(BH * 0.70), BW, BH), fill=(48, 36, 28))
        # window
        wx0, wy0, wx1, wy1 = int(BW * 0.08), int(BH * 0.16), int(BW * 0.32), int(BH * 0.48)
        d.rectangle((wx0, wy0, wx1, wy1), fill=(24, 30, 48), outline=ink, width=w + 2)
        d.line([((wx0 + wx1) // 2, wy0), ((wx0 + wx1) // 2, wy1)], fill=ink, width=w)
        d.line([(wx0, (wy0 + wy1) // 2), (wx1, (wy0 + wy1) // 2)], fill=ink, width=w)
        # clock
        cx, cy, r = int(BW * 0.78), int(BH * 0.22), 36
        _outline_ellipse(d, (cx - r, cy - r, cx + r, cy + r), (210, 200, 170), ink, w)
        d.line([(cx, cy), (cx + 8, cy - 18)], fill=ink, width=3)
        d.line([(cx, cy), (cx + 16, cy + 6)], fill=ink, width=3)
        # cabinet
        d.rectangle((int(BW * 0.68), int(BH * 0.40), int(BW * 0.94), int(BH * 0.78)), fill=(70, 48, 36), outline=ink, width=w)
        d.line([(int(BW * 0.81), int(BH * 0.40)), (int(BW * 0.81), int(BH * 0.78))], fill=ink, width=w)
        # hanging bulb
        d.line([(int(BW * 0.5), 0), (int(BW * 0.5), int(BH * 0.12))], fill=ink, width=w)
        d.ellipse((int(BW * 0.47), int(BH * 0.12), int(BW * 0.53), int(BH * 0.22)), fill=(255, 200, 110), outline=ink, width=w)
        glow = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse((int(BW * 0.3), int(BH * 0.08), int(BW * 0.7), int(BH * 0.55)), fill=(255, 200, 100, 30))
        im = Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")

    # vignette baked lightly so crop still has edges
    vig = Image.new("L", (BW, BH), 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse((-int(BW * 0.05), -int(BH * 0.08), int(BW * 1.05), int(BH * 1.12)), fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(radius=max(8, BW // 40)))
    dark = Image.new("RGB", (BW, BH), (4, 4, 8))
    im = Image.composite(im, dark, vig)
    return im


@lru_cache(maxsize=16)
def background_plate(name: str, W: int, H: int) -> Image.Image:
    # Prefer painted cache plates (kept large for Ken Burns). Fallback is procedural.
    asset = _asset_bg(name if name in BACKGROUNDS else "kos")
    if asset is not None:
        return asset
    return draw_background(name, W, H, t=0.0)

def _mouth_box(mx, my, lvl: int, shape: int, scare: bool = False):
    """shape 0=open A, 1=wide E/I, 2=round O/U. lvl 0..4."""
    if scare:
        lvl = max(lvl, 4)
        shape = 0
    if lvl <= 0:
        return ("line", mx, my, 16, 2)
    wmul, hmul = [(1.15, 1.2), (1.45, 0.62), (0.78, 1.15)][shape if shape in (0, 1, 2) else 0]
    mw = 16 * wmul * (0.75 + 0.35 * lvl / 4)
    mh = 13 * hmul * (0.45 + 0.7 * lvl / 4)
    if scare:
        mw, mh = 22, 26
    return ("open", mx, my, mw, mh)


def _draw_face(d, cx, cy, s, ch: dict, lvl: int, shape: int, blink: bool, scare: bool, look: float = 0.0) -> None:
    ink = (18, 14, 16)
    skin, skin2 = ch["skin"], ch["skin2"]
    # head
    hw, hh = 78 * s, 88 * s
    box = (cx - hw, cy - hh, cx + hw, cy + hh)
    _outline_ellipse(d, box, skin, ink, max(2, int(5 * s)))
    # ear
    _outline_ellipse(d, (cx - hw - 14 * s, cy - 8 * s, cx - hw + 10 * s, cy + 28 * s), skin2, ink, max(2, int(3 * s)))
    # blush
    d.ellipse((cx - 54 * s, cy + 10 * s, cx - 28 * s, cy + 28 * s), fill=_mix(skin, (220, 80, 90), 0.22))
    d.ellipse((cx + 28 * s, cy + 10 * s, cx + 54 * s, cy + 28 * s), fill=_mix(skin, (220, 80, 90), 0.22))
    # eyes
    eye_y = cy - 10 * s
    ox = 28 * s
    rx, ry = 14 * s, 16 * s
    if scare:
        rx, ry = 16 * s, 20 * s
        eye_y -= 4 * s
    for sign in (-1, 1):
        ex = cx + sign * ox + look * 6 * s
        if blink and not scare:
            d.arc((ex - rx, eye_y - ry * 0.4, ex + rx, eye_y + ry * 0.8), 10, 170, fill=ink, width=max(2, int(4 * s)))
        else:
            _outline_ellipse(d, (ex - rx, eye_y - ry, ex + rx, eye_y + ry), (250, 250, 248), ink, max(2, int(3 * s)))
            iris_c = ch.get("glow") if scare and ch.get("glow") else ch["eye"]
            ir = 7.2 * s if not scare else 8.5 * s
            _outline_ellipse(d, (ex - ir + look * 2 * s, eye_y - ir + 1 * s, ex + ir + look * 2 * s, eye_y + ir + 1 * s), iris_c, ink, max(1, int(2 * s)))
            d.ellipse((ex - ir * 0.45, eye_y - ir * 0.45, ex - ir * 0.05, eye_y - ir * 0.05), fill=(255, 255, 255))
            # brow
            by = eye_y - ry - 8 * s
            tilt = -12 if scare else (-4 if sign < 0 else 4)
            if scare:
                tilt = 18 * sign
            d.line(
                [(ex - 12 * s, by + (2 * s if tilt > 0 else -2 * s)), (ex + 12 * s, by + (-2 * s if tilt > 0 else 2 * s))],
                fill=ink, width=max(2, int(4 * s)),
            )
    # nose
    d.line([(cx, cy + 2 * s), (cx - 4 * s, cy + 14 * s), (cx + 5 * s, cy + 14 * s)], fill=_shade(skin2, 0.75), width=max(2, int(3 * s)))
    # mouth
    kind, mx, my, mw, mh = _mouth_box(cx, cy + 38 * s, lvl, shape, scare)
    if kind == "line":
        d.arc((mx - 16 * s, my - 6 * s, mx + 16 * s, my + 14 * s), 200, 340, fill=ink, width=max(2, int(3 * s)))
    else:
        boxm = (mx - mw * s, my - mh * 0.2 * s, mx + mw * s, my + mh * 1.05 * s)
        _outline_ellipse(d, boxm, (72, 18, 28), ink, max(2, int(4 * s)))
        # teeth bar (top)
        tw0, tw1 = mx - mw * 0.62 * s, mx + mw * 0.62 * s
        ty0, ty1 = my - mh * 0.12 * s, my + mh * 0.28 * s
        d.rounded_rectangle((tw0, ty0, tw1, ty1), radius=max(1, int(2 * s)), fill=(255, 252, 248))
        # tongue (bottom)
        d.ellipse((mx - mw * 0.42 * s, my + mh * 0.35 * s, mx + mw * 0.42 * s, my + mh * 0.98 * s), fill=(214, 86, 96))


def _draw_hair_raka(d, cx, cy, s, ch):
    ink = (18, 14, 16)
    hair = ch["hair"]
    # messy tufts
    spikes = [(-70, 10, -40, -78), (-40, -20, -8, -92), (-5, -30, 22, -96), (20, -22, 50, -86), (48, -8, 74, -50)]
    for x0, y0, x1, y1 in spikes:
        _outline_poly(
            d,
            [(cx + x0 * s, cy + y0 * s), (cx + x1 * s, cy + y1 * s), (cx + (x1 + 18) * s, cy + (y0 - 6) * s)],
            hair, ink, max(2, int(3 * s)),
        )
    _outline_ellipse(d, (cx - 78 * s, cy - 70 * s, cx + 78 * s, cy + 10 * s), hair, ink, max(2, int(4 * s)))
    # fringe
    d.polygon([(cx - 60 * s, cy - 20 * s), (cx - 20 * s, cy - 48 * s), (cx + 10 * s, cy - 8 * s), (cx - 8 * s, cy + 6 * s)], fill=hair)


def _draw_hair_mira(d, cx, cy, s, ch):
    ink = (18, 14, 16)
    hair = ch["hair"]
    _outline_ellipse(d, (cx - 86 * s, cy - 70 * s, cx + 86 * s, cy + 36 * s), hair, ink, max(2, int(4 * s)))
    # bob sides
    _outline_ellipse(d, (cx - 96 * s, cy - 10 * s, cx - 50 * s, cy + 50 * s), hair, ink, max(2, int(3 * s)))
    _outline_ellipse(d, (cx + 50 * s, cy - 10 * s, cx + 96 * s, cy + 50 * s), hair, ink, max(2, int(3 * s)))
    # fringe
    d.polygon([(cx - 70 * s, cy - 18 * s), (cx - 20 * s, cy - 50 * s), (cx + 40 * s, cy - 16 * s), (cx + 20 * s, cy + 4 * s), (cx - 30 * s, cy + 8 * s)], fill=hair)
    # red clip
    clip = ch.get("clip", (220, 48, 58))
    d.rounded_rectangle((cx + 40 * s, cy - 58 * s, cx + 68 * s, cy - 42 * s), radius=4 * s, fill=clip, outline=ink)


def _draw_hair_lestari(d, cx, cy, s, ch):
    ink = (18, 14, 16)
    hair = ch["hair"]
    _outline_ellipse(d, (cx - 80 * s, cy - 60 * s, cx + 80 * s, cy + 20 * s), hair, ink, max(2, int(4 * s)))
    # bun
    _outline_ellipse(d, (cx + 20 * s, cy - 100 * s, cx + 78 * s, cy - 44 * s), hair, ink, max(2, int(4 * s)))
    # gray streak
    d.arc((cx - 50 * s, cy - 70 * s, cx + 10 * s, cy - 10 * s), 200, 320, fill=ch.get("gray", (140, 132, 124)), width=max(2, int(5 * s)))
    d.polygon([(cx - 60 * s, cy - 8 * s), (cx - 10 * s, cy - 36 * s), (cx + 30 * s, cy - 6 * s), (cx - 8 * s, cy + 10 * s)], fill=hair)



def _draw_hair_cap(d, name: str, cx, cy, s, ch) -> None:
    """Cover the crown after the face ellipse is drawn."""
    ink = (18, 14, 16)
    hair = ch["hair"]
    if name == "raka":
        # thick messy cap
        d.polygon(
            [
                (cx - 78 * s, cy - 10 * s), (cx - 82 * s, cy - 40 * s), (cx - 60 * s, cy - 86 * s),
                (cx - 20 * s, cy - 102 * s), (cx + 18 * s, cy - 104 * s), (cx + 58 * s, cy - 88 * s),
                (cx + 80 * s, cy - 44 * s), (cx + 74 * s, cy - 8 * s),
                (cx + 40 * s, cy - 28 * s), (cx + 8 * s, cy - 8 * s), (cx - 28 * s, cy - 22 * s),
            ],
            fill=hair, outline=ink,
        )
        d.line(
            [(cx - 78 * s, cy - 10 * s), (cx - 82 * s, cy - 40 * s), (cx - 60 * s, cy - 86 * s),
             (cx - 20 * s, cy - 102 * s), (cx + 18 * s, cy - 104 * s), (cx + 58 * s, cy - 88 * s),
             (cx + 80 * s, cy - 44 * s), (cx + 74 * s, cy - 8 * s)],
            fill=ink, width=max(2, int(4 * s)),
        )
        # fringe spikes
        for pts in (
            [(cx - 50 * s, cy - 18 * s), (cx - 28 * s, cy - 58 * s), (cx - 6 * s, cy - 6 * s)],
            [(cx - 8 * s, cy - 16 * s), (cx + 10 * s, cy - 62 * s), (cx + 28 * s, cy - 4 * s)],
            [(cx + 22 * s, cy - 12 * s), (cx + 48 * s, cy - 50 * s), (cx + 58 * s, cy + 2 * s)],
        ):
            d.polygon(pts, fill=hair, outline=ink)
    elif name == "mira":
        d.pieslice((cx - 86 * s, cy - 88 * s, cx + 86 * s, cy + 70 * s), 200, 340, fill=hair, outline=ink, width=max(2, int(3 * s)))
        d.polygon(
            [(cx - 72 * s, cy - 16 * s), (cx - 30 * s, cy - 58 * s), (cx + 16 * s, cy - 52 * s),
             (cx + 58 * s, cy - 14 * s), (cx + 30 * s, cy + 6 * s), (cx - 16 * s, cy + 10 * s), (cx - 48 * s, cy + 2 * s)],
            fill=hair, outline=ink,
        )
        clip = ch.get("clip", (220, 48, 58))
        d.rounded_rectangle((cx + 40 * s, cy - 58 * s, cx + 68 * s, cy - 42 * s), radius=4 * s, fill=clip, outline=ink)
    elif name == "lestari":
        d.pieslice((cx - 80 * s, cy - 78 * s, cx + 80 * s, cy + 60 * s), 200, 340, fill=hair, outline=ink, width=max(2, int(3 * s)))
        d.polygon(
            [(cx - 60 * s, cy - 10 * s), (cx - 16 * s, cy - 40 * s), (cx + 36 * s, cy - 12 * s), (cx - 4 * s, cy + 8 * s)],
            fill=hair,
        )
        _outline_ellipse(d, (cx + 18 * s, cy - 108 * s, cx + 80 * s, cy - 48 * s), hair, ink, max(2, int(4 * s)))

def _draw_human(ch: dict, name: str, s: float, lvl, shape, blink, scare, pose: dict) -> Image.Image:
    """Return RGBA character (feet near bottom). s is overall scale in px/unit."""
    W, H = int(360 * s), int(620 * s)
    im, d, k = _aa_canvas(W, H, 2)
    s2 = s * k
    ink = (18, 14, 16)
    cx = (W * k) / 2
    foot = H * k - 8 * k
    # proportions in "units" (~1 unit = 1 px at s=1 before aa)
    body_h = 210 * s2
    head_cy = foot - body_h - 70 * s2 + pose.get("bob", 0) * s2
    # squash for hops
    squash = pose.get("squash", 1.0)
    # legs
    hip_y = head_cy + 88 * s2 + 70 * s2
    hip_y = foot - 200 * s2 * squash
    head_cy = hip_y - 155 * s2
    lean = pose.get("lean", 0) * s2
    cx += lean
    lw = 16 * s2
    stance = 28 * s2
    _capsule(d, cx - stance, hip_y + 20 * s2, cx - stance - pose.get("lleg", 0) * s2, foot - 8 * s2, lw, ch["pants"], ink, max(2, int(3 * s2)))
    _capsule(d, cx + stance, hip_y + 20 * s2, cx + stance + pose.get("rleg", 0) * s2, foot - 8 * s2, lw, ch["pants"], ink, max(2, int(3 * s2)))
    # shoes
    for sign, extra in ((-1, -pose.get("lleg", 0)), (1, pose.get("rleg", 0))):
        sx = cx + sign * stance + extra * s2
        _outline_ellipse(d, (sx - 22 * s2, foot - 18 * s2, sx + 22 * s2, foot + 6 * s2), ch["shoes"], ink, max(2, int(3 * s2)))
    # torso
    tw, th = 70 * s2, 120 * s2 * squash
    torso = (cx - tw, hip_y - th + 20 * s2, cx + tw, hip_y + 24 * s2)
    d.rounded_rectangle(torso, radius=28 * s2, fill=ch["cloth"], outline=ink, width=max(2, int(4 * s2)))
    # hoodie pocket / kebaya line
    if name == "raka":
        d.rounded_rectangle((cx - 28 * s2, hip_y - 40 * s2, cx + 28 * s2, hip_y + 6 * s2), radius=8 * s2, outline=ink, width=max(2, int(3 * s2)))
        # hood
        d.arc((cx - 78 * s2, head_cy + 20 * s2, cx + 78 * s2, head_cy + 110 * s2), 200, 340, fill=ch["cloth2"], width=max(3, int(10 * s2)))
    elif name == "mira":
        d.line([(cx, hip_y - th + 28 * s2), (cx, hip_y - 8 * s2)], fill=ink, width=max(2, int(3 * s2)))
    elif name == "lestari":
        # batik dots
        for i in range(5):
            for j in range(3):
                d.ellipse(
                    (cx - 40 * s2 + i * 20 * s2, hip_y - 90 * s2 + j * 28 * s2,
                     cx - 32 * s2 + i * 20 * s2, hip_y - 82 * s2 + j * 28 * s2),
                    fill=ch["cloth2"],
                )
    # arms
    sh_y = hip_y - th + 36 * s2
    sh_x = 62 * s2
    L = 95 * s2
    for side, key in ((-1, "larm"), (1, "rarm")):
        ang = pose.get(key, 110 if side < 0 else -110)
        rad = math.radians(ang)
        # angle: 90 = down, 0 = right, 180 = left
        hx = cx + side * sh_x + L * math.cos(rad)
        hy = sh_y + L * math.sin(rad)
        _capsule(d, cx + side * sh_x, sh_y, hx, hy, 13 * s2, ch["skin"] if name != "lestari" else ch["cloth"], ink, max(2, int(3 * s2)))
        _outline_ellipse(d, (hx - 14 * s2, hy - 14 * s2, hx + 14 * s2, hy + 14 * s2), ch["skin"], ink, max(2, int(3 * s2)))
    # neck
    d.rectangle((cx - 12 * s2, head_cy + 60 * s2, cx + 12 * s2, sh_y + 8 * s2), fill=ch["skin"], outline=ink, width=max(1, int(2 * s2)))
    # head + hair (hair behind face: draw hair first then face then fringe already in hair fn)
    if name == "raka":
        _draw_hair_raka(d, cx, head_cy, s2 / s / k * s, ch)  # wrong scale - fix below
    # Use s2 as pixel scale where 1 unit ~ 1*s*k
    # Redraw hair with s2/1.0 meaning unit is already scaled: pass s2 as 's' where functions expect s as unit scale
    # The hair functions use `s` as the unit. At aa canvas, unit = s*k = s2.
    # I already used s2 for body. For hair I'll call with s=s2/1 — wait I used s in hair as unit. Let me just call properly.

    im = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # restart clean with consistent s2
    return _draw_human_final(ch, name, s, lvl, shape, blink, scare, pose)


def _draw_human_final(ch, name, s, lvl, shape, blink, scare, pose) -> Image.Image:
    k = 2
    W, H = int(360 * s), int(640 * s)
    im = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s2 = s * k
    ink = (18, 14, 16)
    foot = H * k - 6 * k
    squash = pose.get("squash", 1.0)
    lean = pose.get("lean", 0) * s2
    cx = W * k / 2 + lean
    hip_y = foot - 200 * s2 * squash
    head_cy = hip_y - 160 * s2
    lw = 16 * s2
    stance = 28 * s2
    _capsule(d, cx - stance, hip_y + 16 * s2, cx - stance - pose.get("lleg", 0) * s2, foot - 8 * s2, lw, ch["pants"], ink, max(2, int(3 * s2)))
    _capsule(d, cx + stance, hip_y + 16 * s2, cx + stance + pose.get("rleg", 0) * s2, foot - 8 * s2, lw, ch["pants"], ink, max(2, int(3 * s2)))
    for sign, extra in ((-1, -pose.get("lleg", 0)), (1, pose.get("rleg", 0))):
        sx = cx + sign * stance + extra * s2
        _outline_ellipse(d, (sx - 22 * s2, foot - 18 * s2, sx + 22 * s2, foot + 6 * s2), ch["shoes"], ink, max(2, int(3 * s2)))
    tw, th = 70 * s2, 118 * s2 * squash
    d.rounded_rectangle((cx - tw, hip_y - th + 18 * s2, cx + tw, hip_y + 22 * s2), radius=28 * s2, fill=ch["cloth"], outline=ink, width=max(2, int(4 * s2)))
    if name == "raka":
        d.rounded_rectangle((cx - 28 * s2, hip_y - 40 * s2, cx + 28 * s2, hip_y + 6 * s2), radius=8 * s2, outline=ink, width=max(2, int(3 * s2)))
    elif name == "mira":
        d.line([(cx, hip_y - th + 28 * s2), (cx, hip_y - 8 * s2)], fill=ink, width=max(2, int(3 * s2)))
    elif name == "lestari":
        for i in range(5):
            for j in range(3):
                d.ellipse((cx - 40 * s2 + i * 20 * s2, hip_y - 90 * s2 + j * 28 * s2, cx - 32 * s2 + i * 20 * s2, hip_y - 82 * s2 + j * 28 * s2), fill=ch["cloth2"])
    sh_y = hip_y - th + 36 * s2
    sh_x = 62 * s2
    L = 95 * s2
    for side, key in ((-1, "larm"), (1, "rarm")):
        ang = pose.get(key, 110 if side < 0 else 70)
        # convention: degrees from +x axis, clockwise-ish screen (y down): 90 is down
        rad = math.radians(ang)
        hx = cx + side * sh_x + L * math.cos(rad)
        hy = sh_y + L * math.sin(rad)
        col = ch["cloth"] if name == "lestari" else ch["skin"]
        _capsule(d, cx + side * sh_x, sh_y, hx, hy, 13 * s2, col, ink, max(2, int(3 * s2)))
        _outline_ellipse(d, (hx - 14 * s2, hy - 14 * s2, hx + 14 * s2, hy + 14 * s2), ch["skin"], ink, max(2, int(3 * s2)))
    # neck
    d.rectangle((cx - 12 * s2, head_cy + 62 * s2, cx + 12 * s2, sh_y + 8 * s2), fill=ch["skin"], outline=ink, width=max(1, int(2 * s2)))
    # hair behind
    if name == "raka":
        _draw_hair_raka(d, cx, head_cy, s2, ch)
    elif name == "mira":
        _draw_hair_mira(d, cx, head_cy, s2, ch)
    else:
        _draw_hair_lestari(d, cx, head_cy, s2, ch)
    _draw_face(d, cx, head_cy, s2, ch, lvl, shape, blink, scare, pose.get("look", 0))
    if name == "lestari" and ch.get("glasses"):
        # glasses
        for sign in (-1, 1):
            ex = cx + sign * 28 * s2
            d.ellipse((ex - 18 * s2, head_cy - 26 * s2, ex + 18 * s2, head_cy + 8 * s2), outline=ink, width=max(2, int(3 * s2)))
        d.line([(cx - 10 * s2, head_cy - 8 * s2), (cx + 10 * s2, head_cy - 8 * s2)], fill=ink, width=max(2, int(3 * s2)))
    if name == "raka":
        # hoodie collar over neck
        d.arc((cx - 50 * s2, head_cy + 40 * s2, cx + 50 * s2, head_cy + 100 * s2), 200, 340, fill=ch["cloth2"], width=max(3, int(8 * s2)))
    # Hair cap on top of the skull so characters are not bald.
    _draw_hair_cap(d, name, cx, head_cy, s2, ch)
    return _down(im, k)


def _draw_pocong(ch, s, lvl, shape, blink, scare, pose) -> Image.Image:
    k = 2
    W, H = int(320 * s), int(620 * s)
    im = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s2 = s * k
    ink = (18, 14, 16)
    bob = pose.get("bob", 0) * s2
    squash = pose.get("squash", 1.0)
    cx = W * k / 2
    foot = H * k - 10 * k - bob
    top = foot - 480 * s2 * squash
    # shroud body
    d.rounded_rectangle((cx - 90 * s2, top + 40 * s2, cx + 90 * s2, foot - 10 * s2), radius=70 * s2, fill=ch["cloth"], outline=ink, width=max(3, int(5 * s2)))
    # head wrap
    _outline_ellipse(d, (cx - 80 * s2, top - 10 * s2, cx + 80 * s2, top + 150 * s2), ch["cloth"], ink, max(3, int(5 * s2)))
    # knot on top
    _outline_ellipse(d, (cx - 22 * s2, top - 40 * s2, cx + 22 * s2, top + 10 * s2), ch["rope"], ink, max(2, int(3 * s2)))
    d.line([(cx, top - 40 * s2), (cx, top - 70 * s2)], fill=ch["rope"], width=max(3, int(8 * s2)))
    d.polygon([(cx - 16 * s2, top - 68 * s2), (cx, top - 92 * s2), (cx + 16 * s2, top - 68 * s2)], fill=ch["rope"], outline=ink)
    # waist rope
    wy = top + 260 * s2 * squash
    d.arc((cx - 92 * s2, wy - 18 * s2, cx + 92 * s2, wy + 18 * s2), 0, 360, fill=ch["rope"], width=max(3, int(8 * s2)))
    # face opening
    fy = top + 80 * s2
    _outline_ellipse(d, (cx - 48 * s2, fy - 55 * s2, cx + 48 * s2, fy + 58 * s2), ch["skin"], ink, max(2, int(4 * s2)))
    # mini face
    if blink and not scare:
        d.arc((cx - 28 * s2, fy - 12 * s2, cx - 8 * s2, fy + 8 * s2), 10, 170, fill=ink, width=max(2, int(3 * s2)))
        d.arc((cx + 8 * s2, fy - 12 * s2, cx + 28 * s2, fy + 8 * s2), 10, 170, fill=ink, width=max(2, int(3 * s2)))
    else:
        for sign in (-1, 1):
            ex = cx + sign * 18 * s2
            _outline_ellipse(d, (ex - 10 * s2, fy - 16 * s2, ex + 10 * s2, fy + 10 * s2), (250, 250, 248), ink, max(2, int(2 * s2)))
            ir = ch.get("eye", (32, 24, 20))
            d.ellipse((ex - 5 * s2, fy - 8 * s2, ex + 5 * s2, fy + 5 * s2), fill=ir)
            d.ellipse((ex - 3 * s2, fy - 8 * s2, ex - 0 * s2, fy - 5 * s2), fill=(255, 255, 255))
    kind, mx, my, mw, mh = _mouth_box(cx, fy + 22 * s2, lvl, shape, scare)
    if kind == "line":
        d.arc((cx - 14 * s2, fy + 14 * s2, cx + 14 * s2, fy + 30 * s2), 200, 340, fill=ink, width=max(2, int(3 * s2)))
    else:
        _outline_ellipse(d, (cx - mw * s2, fy + 16 * s2, cx + mw * s2, fy + 16 * s2 + mh * s2), (90, 28, 40), ink, max(2, int(3 * s2)))
    # tiny feet
    _outline_ellipse(d, (cx - 50 * s2, foot - 16 * s2, cx - 10 * s2, foot + 8 * s2), (40, 32, 28), ink, max(2, int(3 * s2)))
    _outline_ellipse(d, (cx + 10 * s2, foot - 16 * s2, cx + 50 * s2, foot + 8 * s2), (40, 32, 28), ink, max(2, int(3 * s2)))
    return _down(im, k)


def _draw_nyai(ch, s, lvl, shape, blink, scare, pose) -> Image.Image:
    k = 2
    W, H = int(420 * s), int(700 * s)
    im = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s2 = s * k
    ink = (18, 14, 16)
    bob = pose.get("bob", 0) * s2
    cx = W * k / 2
    foot = H * k - 20 * k - bob
    head_cy = foot - 430 * s2
    # huge hair behind
    hair = ch["hair"]
    d.ellipse((cx - 160 * s2, head_cy - 130 * s2, cx + 160 * s2, foot - 40 * s2), fill=hair)
    d.ellipse((cx - 200 * s2, head_cy - 40 * s2, cx - 40 * s2, foot + 10 * s2), fill=hair)
    d.ellipse((cx + 40 * s2, head_cy - 40 * s2, cx + 200 * s2, foot + 10 * s2), fill=hair)
    if scare:
        # hair parts slightly to reveal face
        pass
    else:
        # bangs cover part of face — drawn later
        pass
    # dress
    d.polygon(
        [(cx - 30 * s2, head_cy + 80 * s2), (cx + 30 * s2, head_cy + 80 * s2), (cx + 110 * s2, foot), (cx - 110 * s2, foot)],
        fill=ch["cloth"], outline=ink,
    )
    d.line([(cx - 30 * s2, head_cy + 80 * s2), (cx - 110 * s2, foot), (cx + 110 * s2, foot), (cx + 30 * s2, head_cy + 80 * s2)], fill=ink, width=max(2, int(4 * s2)))
    # arms (hanging / raised if scare)
    L = 120 * s2
    sh_y = head_cy + 90 * s2
    for side, key, default in ((-1, "larm", 100), (1, "rarm", 80)):
        ang = pose.get(key, default)
        rad = math.radians(ang)
        hx = cx + side * 28 * s2 + L * math.cos(rad)
        hy = sh_y + L * math.sin(rad)
        _capsule(d, cx + side * 28 * s2, sh_y, hx, hy, 11 * s2, ch["skin"], ink, max(2, int(3 * s2)))
        _outline_ellipse(d, (hx - 12 * s2, hy - 12 * s2, hx + 12 * s2, hy + 12 * s2), ch["skin"], ink, max(2, int(3 * s2)))
    # neck + head
    d.rectangle((cx - 10 * s2, head_cy + 60 * s2, cx + 10 * s2, sh_y), fill=ch["skin"], outline=ink, width=max(1, int(2 * s2)))
    _outline_ellipse(d, (cx - 72 * s2, head_cy - 80 * s2, cx + 72 * s2, head_cy + 80 * s2), ch["skin"], ink, max(3, int(5 * s2)))
    _draw_face(d, cx, head_cy, s2 * 0.92, ch, lvl, shape, blink, scare, pose.get("look", 0))
    # lips tint already in mouth; add bangs
    if not scare:
        d.polygon(
            [(cx - 70 * s2, head_cy - 70 * s2), (cx - 20 * s2, head_cy - 90 * s2), (cx + 50 * s2, head_cy - 60 * s2),
             (cx + 20 * s2, head_cy + 10 * s2), (cx - 10 * s2, head_cy + 40 * s2), (cx - 40 * s2, head_cy + 8 * s2)],
            fill=hair,
        )
    else:
        d.polygon(
            [(cx - 70 * s2, head_cy - 70 * s2), (cx + 50 * s2, head_cy - 80 * s2), (cx + 40 * s2, head_cy - 20 * s2), (cx - 50 * s2, head_cy - 16 * s2)],
            fill=hair,
        )
    # bare feet peek
    _outline_ellipse(d, (cx - 50 * s2, foot - 10 * s2, cx - 10 * s2, foot + 12 * s2), ch["skin"], ink, max(2, int(3 * s2)))
    _outline_ellipse(d, (cx + 10 * s2, foot - 10 * s2, cx + 50 * s2, foot + 12 * s2), ch["skin"], ink, max(2, int(3 * s2)))
    return _down(im, k)


def _draw_cilik(ch, s, lvl, shape, blink, scare, pose) -> Image.Image:
    k = 2
    W, H = int(300 * s), int(420 * s)
    im = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s2 = s * k
    ink = (18, 14, 16)
    bob = pose.get("bob", 0) * s2
    cx = W * k / 2
    foot = H * k - 8 * k - bob
    head_cy = foot - 200 * s2
    # ears
    _outline_ellipse(d, (cx - 90 * s2, head_cy - 20 * s2, cx - 50 * s2, head_cy + 40 * s2), ch["skin"], ink, max(2, int(3 * s2)))
    _outline_ellipse(d, (cx + 50 * s2, head_cy - 20 * s2, cx + 90 * s2, head_cy + 40 * s2), ch["skin"], ink, max(2, int(3 * s2)))
    # legs
    _capsule(d, cx - 22 * s2, foot - 80 * s2, cx - 26 * s2, foot, 12 * s2, ch["skin"], ink, max(2, int(3 * s2)))
    _capsule(d, cx + 22 * s2, foot - 80 * s2, cx + 26 * s2, foot, 12 * s2, ch["skin"], ink, max(2, int(3 * s2)))
    # body / red shorts (clothed — no nudity)
    d.rounded_rectangle((cx - 48 * s2, foot - 130 * s2, cx + 48 * s2, foot - 70 * s2), radius=16 * s2, fill=ch["cloth"], outline=ink, width=max(2, int(4 * s2)))
    # polka dots
    for px, py in ((-20, -110), (8, -100), (-6, -88), (22, -112)):
        d.ellipse((cx + px * s2, foot + py * s2, cx + (px + 10) * s2, foot + (py + 10) * s2), fill=(250, 246, 246))
    # belly
    _outline_ellipse(d, (cx - 42 * s2, foot - 175 * s2, cx + 42 * s2, foot - 110 * s2), ch["skin"], ink, max(2, int(3 * s2)))
    # arms
    L = 70 * s2
    sh_y = foot - 150 * s2
    for side, key, default in ((-1, "larm", 120), (1, "rarm", 60)):
        ang = pose.get(key, default)
        rad = math.radians(ang)
        hx = cx + side * 36 * s2 + L * math.cos(rad)
        hy = sh_y + L * math.sin(rad)
        _capsule(d, cx + side * 36 * s2, sh_y, hx, hy, 10 * s2, ch["skin"], ink, max(2, int(3 * s2)))
    # bald shiny head
    _outline_ellipse(d, (cx - 70 * s2, head_cy - 70 * s2, cx + 70 * s2, head_cy + 70 * s2), ch["skin"], ink, max(3, int(5 * s2)))
    d.ellipse((cx - 30 * s2, head_cy - 50 * s2, cx - 8 * s2, head_cy - 28 * s2), fill=(255, 255, 255, 180) if False else (255, 255, 255))
    _draw_face(d, cx, head_cy, s2 * 0.85, ch, lvl, shape, blink, scare, pose.get("look", 0))
    return _down(im, k)


def _draw_rang(ch, s, lvl, shape, blink, scare, pose) -> Image.Image:
    # Stylized leak uncle: messy white hair, checkered kain, cartoon face.
    # Scare may widen the mouth and show a long cartoon tongue — never graphic.
    k = 2
    W, H = int(380 * s), int(640 * s)
    im = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s2 = s * k
    ink = (18, 14, 16)
    cx = W * k / 2 + pose.get("lean", 0) * s2
    foot = H * k - 8 * k
    hip_y = foot - 190 * s2
    head_cy = hip_y - 155 * s2
    # legs + kain
    d.polygon([(cx - 80 * s2, hip_y), (cx + 80 * s2, hip_y), (cx + 60 * s2, foot), (cx - 60 * s2, foot)], fill=(30, 30, 32), outline=ink)
    # checkered band
    for i in range(6):
        col = (30, 30, 32) if i % 2 == 0 else (240, 236, 228)
        x0 = cx - 80 * s2 + i * 26 * s2
        d.rectangle((x0, hip_y, x0 + 26 * s2, hip_y + 28 * s2), fill=col, outline=ink)
    # torso
    d.rounded_rectangle((cx - 70 * s2, hip_y - 120 * s2, cx + 70 * s2, hip_y + 16 * s2), radius=24 * s2, fill=(40, 38, 42), outline=ink, width=max(2, int(4 * s2)))
    sh_y = hip_y - 100 * s2
    L = 95 * s2
    for side, key, default in ((-1, "larm", 110), (1, "rarm", 70)):
        ang = pose.get(key, default)
        rad = math.radians(ang)
        hx = cx + side * 60 * s2 + L * math.cos(rad)
        hy = sh_y + L * math.sin(rad)
        _capsule(d, cx + side * 60 * s2, sh_y, hx, hy, 13 * s2, ch["skin"], ink, max(2, int(3 * s2)))
    # wild white hair behind
    for dx, dy, r in ((-70, -40, 50), (0, -80, 60), (70, -40, 50), (-40, -90, 40), (40, -90, 40)):
        _outline_ellipse(d, (cx + (dx - r) * s2, head_cy + (dy - r) * s2, cx + (dx + r) * s2, head_cy + (dy + r) * s2), ch["hair"], ink, max(2, int(3 * s2)))
    _draw_face(d, cx, head_cy, s2, ch, lvl, shape, blink, scare, pose.get("look", 0))
    if scare:
        # long cartoon tongue (bean shape), not gore
        d.rounded_rectangle((cx - 10 * s2, head_cy + 40 * s2, cx + 10 * s2, head_cy + 130 * s2), radius=8 * s2, fill=(220, 80, 90), outline=ink, width=max(2, int(3 * s2)))
    return _down(im, k)


def pose_for(name: str, action: str, t: float, speaking: bool) -> dict:
    """Arm angles in degrees (0=right, 90=down, 180=left)."""
    idle = 0.0
    sway = math.sin(t * 2.2) * 4
    bob = math.sin(t * 2.4) * 3
    look = math.sin(t * 0.7) * 0.3
    pose = {"larm": 110 + sway, "rarm": 70 - sway, "bob": bob, "squash": 1.0, "lean": sway * 0.4, "look": look, "lleg": 0, "rleg": 0}
    kind = CHARS.get(name, {}).get("kind", "human")
    if kind == "pocong":
        # hop cycle
        phase = (t * 2.1) % 1.0
        if action in ("hop", "talk", "idle", "scare"):
            up = math.sin(min(1.0, phase / 0.45) * math.pi) if phase < 0.45 else 0.0
            pose["bob"] = up * 48
            pose["squash"] = 1.0 - 0.08 * up + (0.12 if 0.45 <= phase < 0.55 else 0.0)
        if action == "scare":
            pose["squash"] = 0.92
    elif kind == "kuntilanak":
        pose["bob"] = math.sin(t * 1.6) * 10 + 8
        pose["larm"] = 100 + math.sin(t * 1.3) * 8
        pose["rarm"] = 80 - math.sin(t * 1.3) * 8
        if action == "scare":
            pose["larm"], pose["rarm"] = 220, -40
            pose["bob"] = 16
    elif kind == "tuyul":
        pose["bob"] = abs(math.sin(t * 6)) * 8
        pose["larm"] = 140 + math.sin(t * 8) * 20
        pose["rarm"] = 40 - math.sin(t * 8) * 20
        if action == "sneak":
            pose["lean"] = 10
        if action == "scare":
            pose["larm"], pose["rarm"] = 230, -50
    else:
        if action == "talk" or speaking:
            pose["rarm"] = 40 + math.sin(t * 7) * 18
            pose["larm"] = 115
        elif action == "scared":
            pose["larm"], pose["rarm"] = 230, -50
            pose["squash"] = 0.96
            pose["look"] = 0.4
        elif action == "think":
            pose["rarm"] = -20
            pose["larm"] = 120
        elif action == "point":
            pose["rarm"] = 10
            pose["lean"] = 8
        elif action == "laugh":
            pose["larm"], pose["rarm"] = 200, -20
            pose["bob"] = math.sin(t * 10) * 4
        elif action == "wave":
            pose["rarm"] = -20 + math.sin(t * 8) * 25
        if action == "scare":
            pose["larm"], pose["rarm"] = 230, -50
            pose["squash"] = 0.94
    return pose



@lru_cache(maxsize=1024)
def cached_character(name: str, height_px: int, lvl: int, shape: int, blink: bool,
                     scare: bool, action: str, flip: bool, tick: int) -> Image.Image:
    """Prefer generated cutouts; fall back to procedural poses."""
    expr = expr_for(action, lvl, scare)
    cut = _asset_cutout(name, expr)
    if cut is None and expr != "normal":
        cut = _asset_cutout(name, "normal")
    if cut is not None:
        height_px = max(8, int(height_px))
        k = height_px / float(cut.height)
        im = cut.resize((max(1, int(cut.width * k)), height_px), Image.LANCZOS)
        if flip:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        return im
    return draw_character(name, float(height_px), lvl, shape, blink, scare,
                          pose=None, flip=flip, action=action, t=tick / 8.0)

def draw_character(name: str, height_px: float, lvl: int = 0, shape: int = 0, blink: bool = False,
                   scare: bool = False, pose: dict | None = None, flip: bool = False, action: str = "idle", t: float = 0.0) -> Image.Image:
    ch = CHARS[name]
    pose = pose or pose_for(name, action, t, speaking=lvl > 0)
    # s is tuned so the default human is ~height_px tall
    s = (height_px / 640.0) * float(ch.get("scale") or 1.0)
    kind = ch["kind"]
    if kind == "pocong":
        im = _draw_pocong(ch, s, lvl, shape, blink, scare, pose)
    elif kind == "kuntilanak":
        im = _draw_nyai(ch, s, lvl, shape, blink, scare, pose)
    elif kind == "tuyul":
        im = _draw_cilik(ch, s, lvl, shape, blink, scare, pose)
    elif kind == "leak":
        im = _draw_rang(ch, s, lvl, shape, blink, scare, pose)
    else:
        im = _draw_human_final(ch, name, s, lvl, shape, blink, scare, pose)
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return im


# ---------------------------------------------------------------- scene + camera

def camera_crop(plate: Image.Image, W: int, H: int, t: float, cam: dict) -> Image.Image:
    """Ken Burns + optional shake/punch. cam may include zoom0/zoom1 and cx0/cx1."""
    t0 = float(cam.get("t0", t))
    t1 = float(cam.get("t1", t + 0.001))
    u = 0.0 if t1 <= t0 else max(0.0, min(1.0, (t - t0) / (t1 - t0)))
    u = u * u * (3.0 - 2.0 * u)
    zoom0 = float(cam.get("zoom0", cam.get("zoom", 1.08)))
    zoom1 = float(cam.get("zoom1", zoom0 + float(cam.get("pan", 0.03))))
    zoom = (zoom0 + (zoom1 - zoom0) * u) * float(cam.get("punch") or 1.0)
    zoom = max(1.02, min(1.55, zoom))
    cx0 = float(cam.get("cx0", cam.get("cx", 0.50)))
    cx1 = float(cam.get("cx1", cx0))
    cy0 = float(cam.get("cy0", cam.get("cy", 0.48)))
    cy1 = float(cam.get("cy1", cy0))
    cx = cx0 + (cx1 - cx0) * u
    cy = cy0 + (cy1 - cy0) * u
    if "cx1" not in cam and "cx0" not in cam:
        cx += math.sin(t * 0.17) * float(cam.get("pan", 0.02))
    shake = float(cam.get("shake") or 0.0)
    if shake:
        cx += shake * 0.012 * math.sin(t * 70)
        cy += shake * 0.010 * math.cos(t * 63)
    pw, ph = plate.size
    cw, ch = int(W * zoom), int(H * zoom)
    if pw < cw or ph < ch:
        k = max(cw / pw, ch / ph)
        plate = plate.resize((int(pw * k) + 2, int(ph * k) + 2), Image.LANCZOS)
        pw, ph = plate.size
    x = int(cx * pw - cw / 2)
    y = int(cy * ph - ch / 2)
    x = max(0, min(pw - cw, x))
    y = max(0, min(ph - ch, y))
    crop = plate.crop((x, y, x + cw, y + ch))
    if crop.size != (W, H):
        crop = crop.resize((W, H), Image.LANCZOS)
    return crop

def _paste_char(frame: Image.Image, sprite: Image.Image, foot_x: float, foot_y: float) -> None:
    x = int(foot_x - sprite.width / 2)
    y = int(foot_y - sprite.height)
    sw = max(8, int(sprite.width * 0.28))
    sh = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((int(foot_x - sw), int(foot_y - 8), int(foot_x + sw), int(foot_y + 16)), fill=(0, 0, 0, 90))
    frame.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
    frame.alpha_composite(sprite, (x, y))

def _subtitle(frame: Image.Image, speaker: str, text: str, vertical: bool) -> None:
    if not text:
        return
    W, H = frame.size
    pad = int(W * 0.04)
    max_w = W - 2 * pad
    size = 36 if not vertical else 42
    font = _font(FONT_BODY, size)
    name_font = _font(FONT_UI, 22 if not vertical else 26)
    # wrap
    words = text.split()
    lines: list[str] = []
    cur = ""
    d = ImageDraw.Draw(frame)
    for w in words:
        trial = (cur + " " + w).strip()
        if d.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    lines = lines[:3]
    line_h = size + 8
    box_h = line_h * len(lines) + 36
    y0 = H - box_h - (40 if not vertical else 80)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rounded_rectangle((pad - 8, y0 - 8, W - pad + 8, y0 + box_h), radius=14, fill=(0, 0, 0, 150))
    frame.alpha_composite(overlay)
    d = ImageDraw.Draw(frame)
    label = NAMES.get(speaker, speaker)
    if speaker != "narrator":
        d.text((pad + 8, y0 - 2), label, font=name_font, fill=(255, 210, 90), stroke_width=2, stroke_fill=(0, 0, 0))
        ty = y0 + 22
    else:
        ty = y0 + 8
    for i, line in enumerate(lines):
        d.text((pad + 8, ty + i * line_h), line, font=font, fill=(255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0))


def _title_card(W: int, H: int, title: str, hook: str, t: float, dur: float, bg: str = "kos") -> Image.Image:
    plate = background_plate(bg or "kos", W, H)
    cam = {
        "t0": 0.0, "t1": max(dur, 0.2),
        "zoom0": 1.08, "zoom1": 1.16,
        "cx0": 0.46, "cx1": 0.54, "cy0": 0.48, "cy1": 0.46,
    }
    rgb = camera_crop(plate, W, H, t, cam)
    frame = Image.alpha_composite(rgb.convert("RGBA"), Image.new("RGBA", (W, H), (0, 0, 0, 145)))
    d = ImageDraw.Draw(frame)
    fade = 1.0
    if t < 0.25:
        fade = t / 0.25
    if t > dur - 0.35:
        fade = max(0.0, (dur - t) / 0.35)
    title_font = _font(FONT_TITLE, 72 if H < W else 62)
    hook_font = _font(FONT_UI, 34 if H < W else 32)
    ch_font = _font(FONT_UI, 26)
    d.text((W // 2, int(H * 0.18)), CHANNEL.upper(), font=ch_font, fill=(255, 210, 90), anchor="mm", stroke_width=2, stroke_fill=(0, 0, 0))
    words = title.split()
    lines, cur = [], ""
    max_w = int(W * 0.88)
    for w in words:
        trial = (cur + " " + w).strip()
        if d.textlength(trial, font=title_font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    y = int(H * 0.40)
    for line in lines[:3]:
        d.text((W // 2, y), line, font=title_font, fill=(255, 250, 240), anchor="mm", stroke_width=5, stroke_fill=(0, 0, 0))
        y += 80
    if hook:
        d.text((W // 2, y + 10), hook, font=hook_font, fill=(230, 220, 200), anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
    im = frame.convert("RGB")
    if fade < 1:
        im = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), im, fade)
    return im

def _end_card(W: int, H: int, t: float, dur: float, bg: str = "kos") -> Image.Image:
    plate = background_plate(bg or "kos", W, H)
    cam = {"t0": 0.0, "t1": max(dur, 0.2), "zoom0": 1.10, "zoom1": 1.16, "cx0": 0.50, "cx1": 0.52, "cy0": 0.48, "cy1": 0.46}
    rgb = camera_crop(plate, W, H, t, cam)
    frame = Image.alpha_composite(rgb.convert("RGBA"), Image.new("RGBA", (W, H), (0, 0, 0, 155)))
    d = ImageDraw.Draw(frame)
    font = _font(FONT_TITLE, 64)
    sub = _font(FONT_UI, 30)
    d.text((W // 2, int(H * 0.42)), CHANNEL.upper(), font=font, fill=(255, 250, 240), anchor="mm", stroke_width=5, stroke_fill=(0, 0, 0))
    d.text((W // 2, int(H * 0.56)), "Cerita berikutnya, besok malam.", font=sub, fill=(255, 210, 90), anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
    return frame.convert("RGB")


def _fog_layer(W: int, H: int, t: float, bg: str) -> Image.Image:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if bg not in {"lorong", "kuburan", "kampung", "rumah_tua"}:
        return layer
    d = ImageDraw.Draw(layer)
    n = 7 if bg == "kuburan" else 5
    for i in range(n):
        seed = (i + 1) * 17.3
        x = int((0.1 + 0.8 * ((t * 0.03 + seed * 0.11) % 1.0)) * W)
        y = int(H * (0.62 + 0.08 * math.sin(t * 0.4 + seed)))
        rw = int(W * (0.12 + 0.05 * (i % 3)))
        rh = int(H * 0.05)
        d.ellipse((x - rw, y - rh, x + rw, y + rh), fill=(210, 220, 230, 28 if bg == "kuburan" else 18))
    return layer.filter(ImageFilter.GaussianBlur(8))

def frame_from_plan(plan: dict, W: int, H: int, t: float) -> Image.Image:
    kind = plan.get("kind") or "scene"
    bg_name = plan.get("bg") or "kos"
    if kind == "title":
        return _title_card(W, H, plan.get("title") or "", plan.get("hook") or "", t - plan["t0"], plan["t1"] - plan["t0"], bg=bg_name)
    if kind == "end":
        return _end_card(W, H, t - plan["t0"], plan["t1"] - plan["t0"], bg=bg_name)
    plate = background_plate(bg_name, W, H)
    if bg_name == "lorong":
        flick = 0.86 + 0.14 * math.sin(t * 11.0) * math.sin(t * 3.7)
        if flick < 0.97:
            dark = Image.new("RGB", plate.size, (0, 0, 0))
            plate = Image.blend(dark, plate, max(0.72, flick))
    cam = dict(plan.get("cam") or {})
    cam.setdefault("t0", plan.get("t0", t))
    cam.setdefault("t1", plan.get("t1", t + 0.2))
    rgb = camera_crop(plate, W, H, t, cam)
    frame = rgb.convert("RGBA")
    frame = Image.alpha_composite(frame, _fog_layer(W, H, t, bg_name))
    vertical = bool(plan.get("vertical"))
    ground = int(H * (0.90 if not vertical else 0.80))
    for c in plan.get("chars") or []:
        nm = c["name"]
        if nm not in CHARS:
            continue
        hpx = float(c.get("h") or (H * 0.62))
        sprite = cached_character(
            nm, int(hpx),
            int(c.get("lvl") or 0),
            int(c.get("shape") or 0),
            bool(c.get("blink")),
            bool(c.get("scare")),
            str(c.get("action") or "idle"),
            bool(c.get("flip")),
            int(t * 8),
        )
        fy = float(c.get("y", 0.9)) * H if c.get("y") else ground
        fy += math.sin(t * 2.4 + (hash(nm) % 11) * 0.5) * (5.0 if nm != "pocong" else 2.0)
        action = str(c.get("action") or "idle")
        if nm == "pocong":
            phase = (t * 1.55) % 1.0
            if action == "hop" or (action == "talk" and phase < 0.5):
                u = min(1.0, phase / 0.45) if action == "hop" else (phase / 0.50)
                fy -= math.sin(u * math.pi) * (52 if vertical else 44)
        if c.get("scare") and (t - plan.get("t0", t)) < 0.6:
            fy += math.sin(t * 55) * 6
        _paste_char(frame, sprite, float(c.get("x", 0.5)) * W, fy)
    if plan.get("flash"):
        white = Image.new("RGBA", (W, H), (255, 255, 255, int(220 * float(plan["flash"]))))
        frame = Image.alpha_composite(frame, white)
    if plan.get("line"):
        _subtitle(frame, plan.get("speaker") or "", plan["line"], vertical)
    return frame.convert("RGB")

def _render_chunk(args):
    W, H, fps, plans, i0, i1, out = args
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
        "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-threads", "1", str(out),
    ]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    si = 0
    prev = None
    try:
        for i in range(i0, i1):
            # Hold on twos (duplicate odd frames) for a kartun cadence and faster encode.
            if prev is not None and i % 2 == 1:
                p.stdin.write(prev)
                continue
            t = i / fps
            while si + 1 < len(plans) and t >= plans[si + 1]["t0"] - 1e-6:
                si += 1
            fr = frame_from_plan(plans[si], W, H, t)
            prev = fr.tobytes()
            p.stdin.write(prev)
    finally:
        if p.stdin:
            p.stdin.close()
        rc = p.wait()
    if rc:
        raise RuntimeError(f"chunk encode failed rc={rc}")
    return str(out)


def render_video(W: int, H: int, fps: int, plans: list[dict], total: float, audio_wav: Path, out: Path, progress=print, workers: int | None = None) -> None:
    """Render limited-animation cartoon (unique frames on twos when fps=24)."""
    n = int(round(total * fps))
    workers = workers or max(1, len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else (os.cpu_count() or 2))
    workers = max(1, min(workers, 4))
    step = math.ceil(n / workers)
    tmp = out.parent / (out.stem + "_parts")
    tmp.mkdir(parents=True, exist_ok=True)
    jobs = [(W, H, fps, plans, a, min(n, a + step), tmp / f"p{k:02d}.mp4") for k, a in enumerate(range(0, n, step))]
    progress(f"render {n} frames ({W}x{H} @ {fps}fps) in {len(jobs)} chunks, {total:.1f}s")
    if workers == 1 or len(jobs) == 1:
        parts = [Path(_render_chunk(jobs[0]))]
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            parts = [Path(p) for p in ex.map(_render_chunk, jobs)]
    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in parts), encoding="utf-8")
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(lst),
            "-i", str(audio_wav),
            "-map", "0:v", "-map", "1:a",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", "-t", f"{total:.3f}",
            str(out),
        ],
        check=True,
    )
    for p in parts:
        p.unlink(missing_ok=True)
    lst.unlink(missing_ok=True)
    try:
        tmp.rmdir()
    except OSError:
        pass


def preview_frame(path: Path, bg: str = "kos", names: tuple[str, ...] = ("raka", "mira", "pocong"), vertical: bool = False) -> Path:
    W, H = (1080, 1920) if vertical else (1920, 1080)
    plan = {
        "kind": "scene", "t0": 0, "t1": 1, "bg": bg, "vertical": vertical,
        "cam": {"zoom0": 1.08, "zoom1": 1.12, "cx0": 0.48, "cx1": 0.52, "cy0": 0.50, "cy1": 0.48, "t0": 0, "t1": 1},
        "speaker": "raka", "line": "Suara itu... dari kamar atas, ya?",
        "chars": [],
    }
    xs = [0.28, 0.52, 0.78] if not vertical else [0.28, 0.70, 0.50]
    ys = [0.96, 0.96, 0.96] if not vertical else [0.82, 0.82, 0.70]
    hs = [0.78, 0.76, 0.80] if not vertical else [0.50, 0.48, 0.46]
    for i, n in enumerate(names):
        plan["chars"].append({
            "name": n, "x": xs[i % len(xs)], "y": ys[i % len(ys)],
            "h": H * hs[i % len(hs)], "lvl": 3 if i == 0 else 0, "shape": 0,
            "action": "talk" if i == 0 else "idle", "flip": False,
        })
    im = frame_from_plan(plan, W, H, 0.4)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)
    return path


if __name__ == "__main__":
    dest = Path("/tmp/pararel_story_preview.png")
    preview_frame(dest)
    print(dest)
