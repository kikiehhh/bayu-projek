"""One-off: chroma-key the green-screen character renders into transparent PNG sprites."""
import sys
import numpy as np
from PIL import Image, ImageFilter

def key(src, dst, height=640):
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    cand = (g > 170) & (g - np.maximum(r, b) > 90)
    reach = np.zeros_like(cand)
    reach[0, :] = cand[0, :]; reach[-1, :] = cand[-1, :]; reach[:, 0] = cand[:, 0]; reach[:, -1] = cand[:, -1]
    while True:
        n = reach.copy()
        n[1:, :] |= reach[:-1, :]; n[:-1, :] |= reach[1:, :]; n[:, 1:] |= reach[:, :-1]; n[:, :-1] |= reach[:, 1:]
        n &= cand
        if (n == reach).all():
            break
        reach = n
    hole = (g > 200) & (g - np.maximum(r, b) > 120)
    alpha = np.where(reach | hole, 0, 255).astype(np.uint8)
    al = Image.fromarray(alpha).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.0))
    out = im.convert("RGBA")
    arr = np.asarray(out).copy()
    # despill: pull stray green out of edge pixels
    rr, gg, bb = arr[..., 0].astype(np.int16), arr[..., 1].astype(np.int16), arr[..., 2].astype(np.int16)
    edge = np.asarray(al) < 250
    gg2 = np.where(edge, np.minimum(gg, np.maximum(rr, bb)), gg)
    arr[..., 1] = gg2.astype(np.uint8)
    arr[..., 3] = np.asarray(al)
    out = Image.fromarray(arr, "RGBA")
    out = out.crop(out.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())
    w = int(out.width * height / out.height)
    out.resize((w, height), Image.LANCZOS).save(dst)
    print(dst, out.size)

for n in ("bear", "bunny", "chick"):
    key(f"/workspace/kf_{n}_src.jpg", f"/workspace/fbreels/kids_assets/{n}.png")
