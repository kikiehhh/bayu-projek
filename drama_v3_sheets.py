#!/usr/bin/env python3
"""Character design sheets for drama v3 ("Kos Bu Darmi"). Original designs only.
Usage: python drama_v3_sheets.py [cid ...]  -> /workspace/drama_v3/chars/<cid>_sheet.png
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import drama_rig as R

FONTS = Path(__file__).parent / "drama_assets" / "fonts"
OUT = Path("/workspace/drama_v3/chars")
W, H = 1920, 1080

INFO = {
    "darmi": dict(
        title="Bu Darmi", age="52 tahun", role="Ibu kos, pemilik \"Kos Darmi\"",
        pers="Galak, judes, perhitungan, hafal tanggal jatuh tempo semua anak kos. "
             "Aslinya peduli: diam-diam suka masakin anak kos yang lagi sakit.",
        speak="Ngomel cepat, suara rendah-berat dan tegas (tidak melengking), suka nyindir, "
              "logat Jawa (\"to\", \"lho\", \"piye\"). Andalan: \"Token bunyi lagi?!\"",
        exprs=[("normal", 0, "Judes"), ("angry", 3, "Ngomel"), ("shock", 2, "Kaget"), ("happy", 0, "Senyum")],
        pose=dict(hands=R.GESTURES["akimbo"], expr="angry", turn=0.55, look=0.6, mouth=2),
        accent=(124, 34, 60), voice="Gemini TTS \"Pulcherrima\" (suara bawaan, bukan kloning)"),
    "karto": dict(
        title="Pak Karto", age="58 tahun", role="Suami Bu Darmi, pensiunan satpam",
        pers="Santai, kalem, humoris. Pecinta burung perkutut \"Si Jambul\". "
             "Selalu punya rahasia kecil yang bikin Bu Darmi naik darah.",
        speak="Pelan, serak dan hangat, suka peribahasa ngawur. Andalan: \"Sabar to, Bu...\"",
        exprs=[("normal", 0, "Santai"), ("happy", 2, "Ketawa"), ("worried", 0, "Ketahuan"), ("shock", 2, "Kaget")],
        pose=dict(hands=R.GESTURES["cup_low"], prop="cup", expr="happy", turn=-0.5, look=-0.6, mouth=2),
        accent=(112, 72, 50), voice="Gemini TTS \"Rasalgethi\" (suara bawaan, bukan kloning)"),
    "bayu": dict(
        title="Bayu", age="22 tahun", role="Anak kos kamar 3, vlogger \"BayuVlog\"",
        pers="Pede tingkat dewa, banyak alasan, langganan telat bayar kos. "
             "Semua kejadian di kos dijadikan konten.",
        speak="Cepat, santai, logat Jakarta, suka \"sumpah\", \"guys\", \"beneran\".",
        exprs=[("normal", 0, "Pede"), ("happy", 2, "Ngonten"), ("worried", 1, "Ngeles"), ("shock", 3, "Panik")],
        pose=dict(hands=R.GESTURES["phone_r"], prop="phone_rec", expr="happy", turn=0.5, look=0.6),
        accent=(220, 150, 30), voice="Gemini TTS \"Fenrir\" (suara bawaan, bukan kloning)"),
    "dewi": dict(
        title="Mbak Dewi", age="23 tahun", role="Anak kos kamar 2, admin olshop",
        pers="Kepo, ceria, ratu gosip kos. Jadi detektif dadakan tiap ada kejadian aneh.",
        speak="Cepat dan ekspresif, logat Jakarta, \"ih\", \"eh, tau nggak?\".",
        exprs=[("normal", 0, "Ramah"), ("smug", 0, "Kepo"), ("happy", 2, "Ceria"), ("shock", 2, "Kaget")],
        pose=dict(hands=R.GESTURES["think_r"], expr="smug", turn=-0.5, look=-0.6),
        accent=(78, 150, 84), voice="Gemini TTS \"Laomedeia\" (suara bawaan, bukan kloning)"),
}


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def _find(prefix):
    for f in FONTS.iterdir():
        if f.name.lower().startswith(prefix):
            return f.name
    raise FileNotFoundError(prefix)


def wrap(d, text, f, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    lines.append(cur)
    return lines


def background(accent):
    bg = Image.new("RGB", (W, H), (247, 241, 230))
    d = ImageDraw.Draw(bg)
    for x in range(-H, W, 46):
        d.line([(x, H), (x + H, 0)], fill=(242, 235, 222), width=18)
    # top banner
    d.rectangle([0, 0, W, 118], fill=accent)
    d.rectangle([0, 118, W, 126], fill=tuple(max(0, int(c * 0.7)) for c in accent))
    return bg


def floor_shadow(img, cx, y, rx):
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([cx - rx, y - rx * 0.12, cx + rx, y + rx * 0.12], fill=(60, 40, 30, 70))
    img.paste(sh.filter(ImageFilter.GaussianBlur(6)), (0, 0), sh.filter(ImageFilter.GaussianBlur(6)))


def panel(d, box, fill=(255, 252, 245), r=28):
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0 + 6, y0 + 8, x1 + 6, y1 + 8], radius=r, fill=(222, 212, 196))
    d.rounded_rectangle(box, radius=r, fill=fill, outline=(60, 44, 40), width=4)


def character(img, cid, cx, feet_y, height_px, **st):
    ch = R.CAST[cid]
    ppu = height_px / (100.0 * ch["height"])
    base = dict(pose="stand", hands=R.GESTURES["idle"], expr="normal")
    base.update(st)
    return R.draw_character(img, cid, ppu, cx, feet_y, base)


def bust(cid, expr, mouth, size=(250, 270)):
    ch = R.CAST[cid]
    ppu = 13.0
    k = ppu * ch["height"]
    tmp = Image.new("RGB", (int(80 * k), int(120 * k)), (255, 252, 245))
    a = R.draw_character(tmp, cid, ppu, tmp.width / 2, tmp.height - 10,
                         dict(pose="stand", hands=R.GESTURES["idle"], expr=expr, mouth=mouth, turn=0.18, look=0.2))
    hx, hy = a["head"]
    box = (hx - 21 * k, hy - 22 * k, hx + 21 * k, hy + 23.5 * k)
    im = tmp.crop(tuple(int(v) for v in box))
    return im.resize(size, Image.LANCZOS)


def sheet(cid):
    info = INFO[cid]
    acc = info["accent"]
    img = background(acc)
    d = ImageDraw.Draw(img)
    fT = font(_find("luckiest"), 76)
    fB = font(_find("poppins-extrabold"), 30)
    fb = font(_find("poppins-bold"), 26)
    fs = font(_find("poppins-bold"), 22)
    d.text((48, 60), info["title"].upper(), font=fT, fill=(255, 255, 255), anchor="lm",
           stroke_width=4, stroke_fill=(40, 26, 26))
    d.text((W - 48, 44), "KOS BU DARMI", font=fB, fill=(255, 240, 200), anchor="rm")
    d.text((W - 48, 84), "Desain karakter v3 · orisinal", font=fs, fill=(255, 236, 220), anchor="rm")

    # front view (big) + 3/4 pose
    panel(d, (36, 150, 700, 1050))
    d.text((60, 184), "Tampak depan", font=fb, fill=(90, 66, 60), anchor="lm")
    floor_shadow(img, 368, 1006, 170)
    character(img, cid, 368, 1006, 790)
    panel(d, (724, 150, 1150, 1050))
    d.text((748, 184), "Pose khas", font=fb, fill=(90, 66, 60), anchor="lm")
    floor_shadow(img, 937, 1006, 120)
    character(img, cid, 937, 1006, 600, **info["pose"])

    # expressions
    panel(d, (1174, 150, 1884, 520))
    d.text((1198, 184), "Ekspresi", font=fb, fill=(90, 66, 60), anchor="lm")
    for i, (ex, mo, lab) in enumerate(info["exprs"]):
        b = bust(cid, ex, mo, (156, 178))
        x = 1200 + i * 170
        d.rounded_rectangle([x - 4, 214, x + 160, 396], radius=18, fill=(250, 242, 228), outline=(170, 150, 136), width=2)
        img.paste(b, (x, 216))
        d.text((x + 78, 430), lab, font=fs, fill=(70, 50, 46), anchor="mm")
    # profile text
    panel(d, (1174, 544, 1884, 1050))
    y = 576
    rows = [("Umur", info["age"]), ("Peran", info["role"]), ("Kepribadian", info["pers"]), ("Gaya bicara", info["speak"])]
    if info.get("voice"):
        rows.append(("Suara", info["voice"]))
    for lab, val in rows:
        d.text((1204, y), lab, font=fb, fill=acc, anchor="lm")
        y += 33
        for ln in wrap(d, val, fs, 640):
            d.text((1204, y), ln, font=fs, fill=(52, 40, 38), anchor="lm")
            y += 30
        y += 10
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"{cid}_sheet.png"
    img.save(out)
    return out


if __name__ == "__main__":
    for c in sys.argv[1:] or list(INFO):
        print(sheet(c))
