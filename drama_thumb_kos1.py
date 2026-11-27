#!/usr/bin/env python3
"""YouTube thumbnail for Kos Bu Darmi Ep.1 (original art, drawn with the same rig/sets)."""
import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import drama_rig as R
import drama_sets as SETS

out = sys.argv[1] if len(sys.argv) > 1 else "/workspace/drama_v3/kos_darmi_ep1_thumb.png"
W, H = 1920, 1080
bg = SETS.plate("gudang", 1.0).copy().resize((W, H))
bg = bg.crop((300, 120, 300 + 1560, 120 + 878)).resize((W, H)).filter(ImageFilter.GaussianBlur(2))
d = ImageDraw.Draw(bg, "RGBA")
d.rectangle([0, 0, W, H], fill=(20, 10, 30, 60))
# warm radial burst behind the characters
for r, a in ((900, 40), (650, 50), (420, 60)):
    d.ellipse([W * 0.5 - r, H * 0.62 - r * 0.7, W * 0.5 + r, H * 0.62 + r * 0.7], fill=(255, 200, 80, a))
ppu = 11.5
R.draw_character(bg, "karto", ppu * 0.98, 1430, 1180, dict(expr="worried", hands=R.GESTURES["explain"],
                 hand_kind=("fist", "fist"), prop="eslilin", look=-1.0, turn=-0.35))
R.draw_character(bg, "darmi", ppu, 650, 1200, dict(expr="angry", hands=R.GESTURES["point_r"],
                 hand_kind=("fist", "fist"), look=1.0, turn=0.4))
R.draw_character(bg, "bayu", ppu * 0.8, 170, 1130, dict(expr="shock", hands=R.GESTURES["phone_r"], prop="phone_rec", look=1.0, turn=0.3))
d = ImageDraw.Draw(bg, "RGBA")
F = str(SETS.FONT_SIGN)
def txt(xy, s, size, fill, stroke=14, anchor="mm"):
    d.text(xy, s, font=ImageFont.truetype(F, size), fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=(20, 14, 18))
txt((W / 2, 120), "SIAPA NYOLONG LISTRIK?!", 128, (255, 220, 60))
# sweat drops on Karto
for (x, y, s) in ((1590, 330, 1.0), (1640, 420, 0.7)):
    r = 22 * s
    d.polygon([(x, y - r * 2), (x + r, y), (x - r, y)], fill=(140, 200, 255))
    d.ellipse([x - r, y - r, x + r, y + r], fill=(140, 200, 255), outline=(30, 60, 110), width=4)
# token meter badge
d.rounded_rectangle([1580, 860, 1880, 1040], radius=24, fill=(230, 232, 236), outline=(20, 14, 18), width=8)
d.rounded_rectangle([1615, 890, 1845, 980], radius=10, fill=(240, 70, 60), outline=(20, 14, 18), width=5)
d.text((1730, 935), "0,0", font=ImageFont.truetype(str(SETS.FONT_BOLD), 64), fill=(255, 240, 230), anchor="mm")
txt((1730, 1010), "TOKEN!", 40, (255, 90, 70), 6)
d.rounded_rectangle([40, 950, 560, 1050], radius=26, fill=(255, 214, 70), outline=(20, 14, 18), width=7)
txt((300, 1000), "BAYU VLOG EPS. 2", 50, (200, 40, 50), 5)
bg.convert("RGB").save(out)
bg.convert("RGB").resize((1280, 720), Image.LANCZOS).save(out.replace(".png", "_1280.png"))
print(out)
