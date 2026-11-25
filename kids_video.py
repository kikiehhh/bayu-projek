"""Cartoon renderer for Kids Family (Pillow + ffmpeg pipe).

Characters (bear / bunny / chick) are keyed sprites from the channel logo
artwork. They bounce on the beat, squash and stretch with the singing level,
over procedurally drawn themed backgrounds, with karaoke lyrics.
"""
from __future__ import annotations

import math
import random
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
ASSETS = BASE / "kids_assets"
FONT = ASSETS / "fonts" / "Chewy-Regular.ttf"

SKY = {
    "sunrise": ((255, 214, 170), (140, 206, 250)),
    "bubbles": ((200, 245, 255), (150, 215, 250)),
    "rainbow": ((170, 220, 255), (225, 245, 255)),
    "night": ((20, 28, 80), (70, 60, 140)),
    "meadow": ((135, 206, 250), (215, 242, 255)),
    "garden": ((150, 215, 255), (225, 245, 255)),
    "city": ((160, 210, 250), (235, 245, 255)),
    "room": ((255, 232, 214), (255, 245, 232)),
    "sea": ((120, 200, 255), (40, 120, 200)),
    "party": ((190, 120, 230), (255, 170, 200)),
}
PALETTE = [(255, 90, 140), (255, 160, 30), (250, 205, 20), (70, 190, 90), (50, 150, 240), (150, 90, 220)]


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT), size)


def _grad(w: int, h: int, top, bot) -> Image.Image:
    a = np.linspace(0, 1, h)[:, None, None]
    arr = (np.array(top)[None, None, :] * (1 - a) + np.array(bot)[None, None, :] * a)
    arr = np.repeat(arr, w, axis=1).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def _cloud(d: ImageDraw.ImageDraw, x: int, y: int, s: float, fill=(255, 255, 255, 235)) -> None:
    for dx, dy, r in ((0, 0, 40), (45, -15, 50), (95, 0, 42), (50, 12, 44)):
        d.ellipse((x + (dx - r) * s, y + (dy - r) * s, x + (dx + r) * s, y + (dy + r) * s), fill=fill)


def make_bg(theme: str, W: int, H: int) -> Image.Image:
    top, bot = SKY.get(theme, SKY["meadow"])
    img = _grad(W, H, top, bot).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    rnd = random.Random(theme)
    g = int(H * 0.78)
    if theme == "night":
        for _ in range(90):
            x, y, r = rnd.randrange(W), rnd.randrange(int(H * 0.7)), rnd.choice((2, 2, 3, 4))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 250, 200, 230))
        d.ellipse((W * 0.78, H * 0.08, W * 0.78 + 150, H * 0.08 + 150), fill=(255, 245, 200, 255))
        d.ellipse((W * 0.78 + 35, H * 0.08 - 8, W * 0.78 + 185, H * 0.08 + 142), fill=top + (255,))
        d.ellipse((-200, g, W + 200, H + 400), fill=(40, 60, 110, 255))
    elif theme == "sea":
        for k in range(5):
            y = int(H * (0.45 + k * 0.1))
            for x in range(-60, W + 60, 90):
                d.arc((x, y, x + 90, y + 40), 200, 340, fill=(255, 255, 255, 140), width=4)
        d.rectangle((0, int(H * 0.9), W, H), fill=(235, 215, 160, 255))
        for _ in range(14):
            x, y, r = rnd.randrange(W), rnd.randrange(int(H * 0.2), int(H * 0.8)), rnd.randrange(8, 22)
            d.ellipse((x - r, y - r, x + r, y + r), outline=(255, 255, 255, 190), width=3)
    elif theme == "city":
        for i in range(0, W, 110):
            bh = rnd.randrange(int(H * 0.2), int(H * 0.45))
            col = rnd.choice([(255, 170, 160), (255, 214, 120), (170, 200, 255), (190, 235, 190)])
            d.rectangle((i, g - bh, i + 100, g), fill=col + (255,))
            for wy in range(g - bh + 20, g - 20, 40):
                for wx in range(i + 14, i + 90, 34):
                    d.rectangle((wx, wy, wx + 18, wy + 22), fill=(255, 255, 255, 200))
        d.rectangle((0, g, W, H), fill=(110, 115, 130, 255))
        for x in range(0, W, 120):
            d.rectangle((x, g + (H - g) // 2 - 4, x + 60, g + (H - g) // 2 + 4), fill=(255, 235, 120, 255))
    elif theme == "room":
        d.rectangle((0, g, W, H), fill=(222, 184, 135, 255))
        d.rectangle((W * 0.08, H * 0.1, W * 0.08 + 260, H * 0.1 + 220), fill=(170, 220, 255, 255), outline=(255, 255, 255, 255), width=10)
        for i, c in enumerate(PALETTE):
            d.rectangle((W * 0.62 + i * 52, g - 52 - (i % 2) * 20, W * 0.62 + i * 52 + 48, g), fill=c + (255,))
    elif theme == "garden":
        d.ellipse((-200, g - 40, W + 200, H + 400), fill=(120, 190, 90, 255))
        d.rectangle((0, int(H * 0.88), W, H), fill=(139, 94, 60, 255))
        for x in range(30, W, 120):
            d.ellipse((x, int(H * 0.84), x + 44, int(H * 0.84) + 44), fill=rnd.choice([(235, 80, 60), (255, 150, 30), (80, 180, 80)]) + (255,))
    elif theme == "rainbow":
        cx, cy = W // 2, int(H * 0.78)
        for i, c in enumerate(PALETTE):
            r = int(H * 0.72) - i * 26
            d.arc((cx - r * 1.1, cy - r, cx + r * 1.1, cy + r), 180, 360, fill=c + (255,), width=26)
        d.ellipse((-200, g, W + 200, H + 400), fill=(130, 200, 100, 255))
    elif theme == "party":
        for _ in range(60):
            x, y, r = rnd.randrange(W), rnd.randrange(H), rnd.randrange(5, 12)
            d.ellipse((x - r, y - r, x + r, y + r), fill=rnd.choice(PALETTE) + (210,))
        d.rectangle((0, g, W, H), fill=(255, 220, 240, 255))
    elif theme == "bubbles":
        for _ in range(26):
            x, y, r = rnd.randrange(W), rnd.randrange(H), rnd.randrange(14, 48)
            d.ellipse((x - r, y - r, x + r, y + r), outline=(255, 255, 255, 200), width=4)
        d.ellipse((-200, g, W + 200, H + 400), fill=(180, 235, 220, 255))
    else:  # sunrise / meadow
        if theme == "sunrise":
            d.ellipse((W * 0.62, g - 160, W * 0.62 + 240, g + 80), fill=(255, 210, 90, 255))
        else:
            d.ellipse((W * 0.78, H * 0.08, W * 0.78 + 130, H * 0.08 + 130), fill=(255, 225, 90, 255))
        d.ellipse((-300, g - 60, W * 0.7, H + 400), fill=(110, 200, 100, 255))
        d.ellipse((W * 0.3, g - 20, W + 300, H + 400), fill=(90, 185, 90, 255))
        for _ in range(26):
            x, y = rnd.randrange(W), rnd.randrange(g + 20, H - 10)
            d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=rnd.choice([(255, 255, 255), (255, 120, 160), (255, 220, 70)]) + (255,))
    return img.convert("RGB")


def make_clouds(W: int, H: int, theme: str) -> Image.Image:
    layer = Image.new("RGBA", (W * 2, int(H * 0.45)), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer, "RGBA")
    rnd = random.Random("c" + theme)
    col = (255, 255, 255, 200) if theme != "night" else (190, 190, 230, 90)
    for i in range(6):
        _cloud(d, int(i * W / 3 + rnd.randrange(60)), rnd.randrange(30, int(H * 0.3)), rnd.uniform(0.7, 1.3), col)
    # wrap seam
    return layer


def _note_sprite(color, size=46) -> Image.Image:
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((4, size - 20, 24, size - 6), fill=color)
    d.rectangle((20, 6, 24, size - 12), fill=color)
    d.polygon([(24, 6), (40, 14), (24, 22)], fill=color)
    return im


def circle_logo(size: int) -> Image.Image:
    lg = Image.open(ASSETS / "logo.jpg").convert("RGBA").resize((size, size), Image.LANCZOS)
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).ellipse((int(size * 0.012), int(size * 0.012), int(size * 0.988), int(size * 0.988)), fill=255)
    lg.putalpha(m)
    return lg


class Cartoon:
    def __init__(self, W: int, H: int, fps: int = 24):
        self.W, self.H, self.fps = W, H, fps
        self.vertical = H > W
        self.bg_cache: dict[str, tuple[Image.Image, Image.Image]] = {}
        self.sprites_src = {n: Image.open(ASSETS / f"{n}.png").convert("RGBA") for n in ("bear", "bunny", "chick")}
        hh = {"bear": 0.50, "bunny": 0.53, "chick": 0.42}
        scale_h = 0.70 if self.vertical else 1.0
        self.base_sprites = {}
        for n, im in self.sprites_src.items():
            h = int(H * hh[n] * (0.70 if self.vertical else 1.0))
            self.base_sprites[n] = im.resize((int(im.width * h / im.height), h), Image.LANCZOS)
        self.var_cache: dict[tuple, Image.Image] = {}
        self.logo_small = circle_logo(int(min(W, H) * 0.15))
        self.logo_big = circle_logo(int(min(W, H) * (0.34 if not self.vertical else 0.5)))
        self.notes = [_note_sprite(c) for c in PALETTE]
        self.line_key = None
        self.line_cache: dict[int, Image.Image] = {}
        self.font_l = _font(int(W * (0.088 if self.vertical else 0.056)))
        self.font_t = _font(int(W * (0.115 if self.vertical else 0.075)))
        self.font_s = _font(int(W * (0.05 if self.vertical else 0.034)))
        xs = (0.22, 0.5, 0.78) if self.vertical else (0.2, 0.5, 0.8)
        self.pos = dict(zip(("bear", "bunny", "chick"), xs))

    # ---- backgrounds
    def bg(self, theme: str):
        if theme not in self.bg_cache:
            self.bg_cache[theme] = (make_bg(theme, self.W, self.H), make_clouds(self.W, self.H, theme))
        return self.bg_cache[theme]

    # ---- sprites with squash/tilt
    def sprite(self, name: str, lvl: int, tilt: int) -> Image.Image:
        key = (name, lvl, tilt)
        if key not in self.var_cache:
            im = self.base_sprites[name]
            e = lvl / 5.0
            sx, sy = 1.0 - 0.05 * e, 1.0 + 0.09 * e
            im2 = im.resize((max(1, int(im.width * sx)), max(1, int(im.height * sy))), Image.BICUBIC)
            if tilt:
                im2 = im2.rotate(tilt * 3, resample=Image.BICUBIC, expand=True, center=(im2.width / 2, im2.height))
            self.var_cache[key] = im2
        return self.var_cache[key]

    # ---- text helpers
    def _outline_text(self, d, xy, text, font, fill, sw):
        d.text(xy, text, font=font, fill=fill, stroke_width=sw, stroke_fill=(255, 255, 255, 255))

    def layout(self, text_words: list[str], font, maxw: int):
        sp = font.getlength(" ")
        rows, cur, curw = [], [], 0.0
        for i, w in enumerate(text_words):
            wl = font.getlength(w)
            add = wl if not cur else sp + wl
            if cur and curw + add > maxw:
                rows.append(cur)
                cur, curw = [], 0.0
                add = wl
            cur.append(i)
            curw += add
        if cur:
            rows.append(cur)
        return rows, sp

    def line_image(self, line: dict, k: int) -> Image.Image:
        key = id(line)
        if self.line_key != key:
            self.line_key = key
            self.line_cache = {}
        if k in self.line_cache:
            return self.line_cache[k]
        words = [w["text"] for w in line["words"]]
        font = self.font_l
        maxw = int(self.W * 0.9)
        rows, sp = self.layout(words, font, maxw)
        lh = int(font.size * 1.25)
        pad = 26
        wid = int(self.W * 0.94)
        hei = lh * len(rows) + pad * 2
        img = Image.new("RGBA", (wid, hei), (0, 0, 0, 0))
        d = ImageDraw.Draw(img, "RGBA")
        d.rounded_rectangle((0, 0, wid - 1, hei - 1), radius=44, fill=(255, 255, 255, 150))
        for ri, row in enumerate(rows):
            tw = sum(font.getlength(words[i]) for i in row) + sp * (len(row) - 1)
            x = (wid - tw) / 2
            y = pad + ri * lh
            for i in row:
                if i < k - 1:
                    col = (230, 60, 120, 255)      # already sung
                elif i == k - 1:
                    col = (255, 140, 0, 255)       # singing now
                else:
                    col = (40, 70, 150, 255)       # coming up
                self._outline_text(d, (x, y), words[i], font, col, 5)
                x += font.getlength(words[i]) + sp
        self.line_cache[k] = img
        return img

    def title_image(self, title: str, sub: str | None = None) -> Image.Image:
        words = title.split()
        font = self.font_t
        maxw = int(self.W * 0.9)
        rows, sp = self.layout(words, font, maxw)
        lh = int(font.size * 1.2)
        hei = lh * len(rows) + (int(self.font_s.size * 1.6) if sub else 0) + 30
        img = Image.new("RGBA", (self.W, hei), (0, 0, 0, 0))
        d = ImageDraw.Draw(img, "RGBA")
        ci = 0
        for ri, row in enumerate(rows):
            tw = sum(font.getlength(words[i]) for i in row) + sp * (len(row) - 1)
            x = (self.W - tw) / 2
            for i in row:
                for ch in words[i]:
                    self._outline_text(d, (x, 10 + ri * lh), ch, font, PALETTE[ci % len(PALETTE)] + (255,), 8)
                    x += font.getlength(ch)
                    ci += 1
                x += sp
        if sub:
            tw = self.font_s.getlength(sub)
            self._outline_text(d, ((self.W - tw) / 2, 10 + lh * len(rows)), sub, self.font_s, (60, 80, 150, 255), 5)
        return img

    def center_text(self, text: str, y: int, base: Image.Image, font=None, color=(60, 80, 150, 255)) -> None:
        font = font or self.font_s
        words = text.split()
        rows, sp = self.layout(words, font, int(self.W * 0.88))
        d = ImageDraw.Draw(base)
        lh = int(font.size * 1.25)
        for ri, row in enumerate(rows):
            line = " ".join(words[i] for i in row)
            tw = font.getlength(line)
            d.text(((self.W - tw) / 2, y + ri * lh), line, font=font, fill=color, stroke_width=5, stroke_fill=(255, 255, 255))

    # ---- frame
    def frame(self, seg: dict, lt: float, env: float, gt: float) -> bytes:
        W, H = self.W, self.H
        theme = seg.get("theme", "meadow")
        bgi, clouds = self.bg(theme)
        f = bgi.copy()
        off = int((gt * 14) % W)
        f.paste(clouds.crop((off, 0, off + W, clouds.height)), (0, int(H * 0.02)), clouds.crop((off, 0, off + W, clouds.height)))
        # floating notes
        for i, n in enumerate(self.notes):
            ph = (gt * 0.12 + i / len(self.notes)) % 1.0
            x = int(W * (0.08 + 0.84 * ((i * 0.37) % 1.0)) + 24 * math.sin(gt * 1.6 + i))
            y = int(H * (0.92 - 0.82 * ph))
            f.paste(n, (x, y), n)
        kind = seg["type"]
        plan = seg.get("plan")
        beat = plan["beat"] if plan else 0.6
        phase = (lt / beat) % 1.0
        active = {"bear": 0.0, "bunny": 0.0, "chick": 0.0}
        line = None
        k = 0
        title = seg.get("title")
        if kind == "song":
            lines = plan["lines"]
            for i, ln in enumerate(lines):
                nxt = lines[i + 1]["t0"] if i + 1 < len(lines) else ln["t1"] + 2.0
                if ln["t0"] - 0.45 <= lt < min(nxt - 0.45, ln["t1"] + 1.4):
                    line = ln
                    k = sum(1 for w in ln["words"] if w["t0"] <= lt + 0.02)
                    singers = ("bear", "bunny", "chick") if ln["chorus"] else (("bear", "bunny", "chick")[(i + ln["li"]) % 3],)
                    for s in singers:
                        active[s] = env
                    break
        ys = H - int(H * 0.015)
        for j, name in enumerate(("bear", "bunny", "chick")):
            a = active[name]
            lvl = int(round(min(a, 1.0) * 5))
            amp = (0.012 + 0.03 * a) * H
            bob = abs(math.sin(math.pi * ((phase + 0.18 * j) % 1.0))) * amp
            tilt = int(round(math.sin(2 * math.pi * (phase + 0.25 * j)) * (1 + 1.5 * a)))
            tilt = max(-2, min(2, tilt))
            sp = self.sprite(name, lvl, tilt)
            cx = int(self.pos[name] * W)
            f.paste(sp, (cx - sp.width // 2, int(ys - sp.height - bob)), sp)
        ly = int(H * (0.14 if self.vertical else 0.17))
        if kind == "song":
            if line is not None and k >= 0:
                img = self.line_image(line, k)
                f.paste(img, ((W - img.width) // 2, ly + (int(H * 0.04) if self.vertical else 0)), img)
            elif lt < plan["lines"][0]["t0"] - 0.45 and title:
                ti = self.title_image(title, "Lagu baru Kids Family")
                f.paste(ti, (0, ly + int(H * 0.04)), ti)
            elif lt >= plan["lines"][-1]["t1"] + 0.5 and seg.get("outro_text"):
                self.center_text(seg["outro_text"], ly + int(H * 0.06), f, self.font_l)
        else:  # card (greeting / outro)
            lg = self.logo_big
            f.paste(lg, ((W - lg.width) // 2, int(H * (0.03 if not self.vertical else 0.08))), lg)
            self.center_text(seg["text"], int(H * (0.03 if not self.vertical else 0.08)) + lg.height + 6, f, self.font_l, (230, 60, 120, 255))
        lg = self.logo_small
        f.paste(lg, (W - lg.width - 16, 14), lg)
        return f.convert("RGB").tobytes()


def render_video(cart: Cartoon, segments: list[dict], total: float, env: np.ndarray, audio_wav: Path, out: Path, progress=print) -> None:
    W, H, fps = cart.W, cart.H, cart.fps
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
        "-i", "-", "-i", str(audio_wav), "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p",
        "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-movflags", "+faststart", "-t", f"{total:.3f}", str(out),
    ]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(total * fps)
    si = 0
    try:
        for i in range(n):
            t = i / fps
            while si + 1 < len(segments) and t >= segments[si + 1]["t0"]:
                si += 1
            seg = segments[si]
            ei = min(int(t * fps), len(env) - 1)
            p.stdin.write(cart.frame(seg, t - seg["t0"], float(env[ei]), t))
            if i % (fps * 60) == 0:
                progress(f"render {t:6.1f}s / {total:.1f}s")
    finally:
        p.stdin.close()
        rc = p.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg video encode failed rc={rc}")
