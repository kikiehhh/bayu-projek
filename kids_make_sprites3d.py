"""One-off: key the soft-3D green-screen character renders into transparent sprites."""
import sys
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

def key(src: Path, dst: Path):
    im = np.asarray(Image.open(src).convert("RGB")).astype(np.int32)
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    gness = g - np.maximum(r, b)
    bg = (g > 150) & (gness > 110)
    H, W = bg.shape
    reach = np.zeros_like(bg)
    q = deque()
    for x in range(W):
        for y in (0, H - 1):
            if bg[y, x]: reach[y, x] = True; q.append((y, x))
    for y in range(H):
        for x in (0, W - 1):
            if bg[y, x] and not reach[y, x]: reach[y, x] = True; q.append((y, x))
    while q:
        y, x = q.popleft()
        for dy, dx in ((1,0),(-1,0),(0,1),(0,-1)):
            ny, nx = y+dy, x+dx
            if 0 <= ny < H and 0 <= nx < W and bg[ny, nx] and not reach[ny, nx]:
                reach[ny, nx] = True; q.append((ny, nx))
    # enclosed pockets of pure background green (e.g. between mic and body)
    seen = reach.copy()
    for y0, x0 in zip(*np.nonzero(bg & ~reach)):
        if seen[y0, x0]:
            continue
        comp = [(y0, x0)]; seen[y0, x0] = True; q = deque(comp)
        while q:
            y, x = q.popleft()
            for dy, dx in ((1,0),(-1,0),(0,1),(0,-1)):
                ny, nx = y+dy, x+dx
                if 0 <= ny < H and 0 <= nx < W and bg[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True; q.append((ny, nx)); comp.append((ny, nx))
        if len(comp) > 150:
            ys, xs = zip(*comp); reach[list(ys), list(xs)] = True
    a = np.where(reach, 0, 255).astype(np.uint8)
    am = Image.fromarray(a).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
    a = np.asarray(am).astype(np.float32) / 255
    # despill edges: clamp green to max(r,b)+small where partially transparent / near edge
    rgb = im.astype(np.float32)
    edge = (a < 0.99) | (np.asarray(Image.fromarray(np.where(reach,255,0).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))) > 0)
    lim = np.maximum(rgb[..., 0], rgb[..., 2]) + 12
    gfix = np.where(edge & (rgb[..., 1] > lim), lim, rgb[..., 1])
    rgb[..., 1] = gfix
    out = np.dstack([np.clip(rgb, 0, 255), a * 255]).astype(np.uint8)
    img = Image.fromarray(out, "RGBA")
    img = img.crop(img.getbbox())
    img.save(dst)
    print(dst, img.size)

if __name__ == "__main__":
    s, d = Path(sys.argv[1]), Path(sys.argv[2])
    d.mkdir(parents=True, exist_ok=True)
    for n in ("bear", "bunny", "chick"):
        key(s / f"{n}.jpg", d / f"{n}3d.png")
