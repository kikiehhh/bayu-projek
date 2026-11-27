#!/usr/bin/env python3
"""Contact sheet of the backup cast (and a backgrounds preview). Usage: python drama_auto_castsheet.py OUTDIR"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import drama_rig as R
import drama_sets as S
import drama_sets_extra as X
import drama_v3_sheets as V

ROOT = Path(__file__).resolve().parent
POSES = {"sumi": ("think_r", "smug"), "gondo": ("cross", "smug"), "joko": ("wave_r", "happy"), "rara": ("facepalm_r", "sad"),
         "wiryo": ("scratch_r", "worried"), "bambang": ("explain", "normal"), "asep": ("both_out", "happy"),
         "doni": ("fist_up", "happy"), "ucup": ("phone_low", "normal"), "ratna": ("clasp", "smug"),
         "tole": ("point_r", "happy"), "tari": ("clasp", "normal"), "kevin": ("phone_r", "smug")}


def cast_sheet(out):
    roster = {c["id"]: c for c in json.loads((ROOT / "drama_auto" / "roster.json").read_text())["cast"]}
    ids = [c for c in R.BACKUP_CAST]
    cols, tw, th = 5, 500, 760
    rows = (len(ids) + cols - 1) // cols
    img = Image.new("RGB", (cols * tw + 40, rows * th + 170), (247, 241, 230))
    d = ImageDraw.Draw(img)
    fT, fN = V.font(V._find("luckiest"), 72), V.font(V._find("luckiest"), 40)
    fB, fs = V.font(V._find("poppins-bold"), 21), V.font(V._find("poppins-bold"), 18)
    d.rectangle([0, 0, img.width, 120], fill=(230, 150, 30))
    d.text((40, 62), "BAYU VLOG - PEMERAN CADANGAN", font=fT, fill=(255, 255, 255), anchor="lm", stroke_width=4, stroke_fill=(40, 26, 26))
    d.text((img.width - 40, 62), f"{len(ids)} karakter orisinal", font=fB, fill=(255, 245, 220), anchor="rm")
    for i, cid in enumerate(ids):
        r = roster[cid]
        x0, y0 = 20 + (i % cols) * tw, 150 + (i // cols) * th
        V.panel(d, (x0 + 10, y0, x0 + tw - 10, y0 + th - 20), r=24)
        g, ex = POSES.get(cid, ("idle", "normal"))
        st = dict(hands=R.GESTURES[g], expr=ex, turn=0.35, look=0.35)
        if g in ("facepalm_r", "scratch_r", "think_r"):
            st["arm_front"] = (True, False)
        if g.startswith("phone"):
            st["prop"] = "phone"
        V.floor_shadow(img, x0 + tw / 2, y0 + 440, 90)
        hpx = 380 * R.CAST[cid]["height"]
        V.character(img, cid, x0 + tw / 2, y0 + 440, hpx, **st)
        d = ImageDraw.Draw(img)
        d.text((x0 + tw / 2, y0 + 478), r["name"].upper(), font=fN, fill=(60, 40, 36), anchor="mm")
        yy = y0 + 512
        for ln in V.wrap(d, f"{r['role']} ({r['age']} th)", fB, tw - 60)[:2]:
            d.text((x0 + tw / 2, yy), ln, font=fB, fill=(180, 80, 40), anchor="mm"); yy += 26
        for ln in V.wrap(d, r["bio"], fs, tw - 60)[:4]:
            d.text((x0 + tw / 2, yy), ln, font=fs, fill=(60, 48, 44), anchor="mm"); yy += 23
        d.text((x0 + tw / 2, y0 + th - 78), f"\u201c{r['catchphrases'][0]}\u201d", font=fs, fill=(40, 90, 160), anchor="mm")
        d.text((x0 + tw / 2, y0 + th - 48), f"Suara: Gemini \"{r['voice']}\"", font=fB, fill=(90, 66, 60), anchor="mm")
    img.save(out)
    return out


def sets_sheet(out):
    names = ["kos_teras", "gudang"] + list(X.EXTRA)
    W, H = 760, 428
    cols = 4
    rows = (len(names) + cols - 1) // cols
    img = Image.new("RGB", (cols * W + 50, rows * (H + 60) + 130), (30, 26, 30))
    d = ImageDraw.Draw(img)
    d.text((30, 60), "BAYU VLOG - LATAR (BACKGROUND)", font=V.font(V._find("luckiest"), 64), fill=(255, 214, 70), anchor="lm")
    f = V.font(V._find("poppins-bold"), 28)
    for i, n in enumerate(names):
        x, y = 10 + (i % cols) * (W + 10), 120 + (i // cols) * (H + 60)
        img.paste(S.plate(n, 1.0).resize((W, H), Image.LANCZOS), (x, y))
        d.text((x + W / 2, y + H + 28), n + ("  (baru)" if n in X.EXTRA else ""), font=f, fill=(255, 255, 255), anchor="mm")
    img.save(out)
    return out


if __name__ == "__main__":
    o = Path(sys.argv[1] if len(sys.argv) > 1 else "/workspace/drama_v3/chars")
    o.mkdir(parents=True, exist_ok=True)
    print(cast_sheet(o / "backup_cast_sheet.png"))
    print(sets_sheet(o / "backgrounds_preview.png"))
