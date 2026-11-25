"""One-off: key the rig parts (armless bodies, arms, props) into transparent sprites.
Sources are the generated green-screen renders in /workspace/kids_src3d (see README in kids_video2)."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
from collections import deque
sys.path.insert(0, str(Path(__file__).parent))
from kids_make_sprites3d import key  # noqa: E402

def components(img: Image.Image, min_area=1500):
    a = np.asarray(img)[..., 3] > 40
    H, W = a.shape
    seen = np.zeros_like(a)
    out = []
    for y0, x0 in zip(*np.nonzero(a)):
        if seen[y0, x0]:
            continue
        q = deque([(y0, x0)]); seen[y0, x0] = True; ys = [y0]; xs = [x0]
        while q:
            y, x = q.popleft()
            for dy, dx in ((1,0),(-1,0),(0,1),(0,-1)):
                ny, nx = y+dy, x+dx
                if 0 <= ny < H and 0 <= nx < W and a[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True; q.append((ny, nx)); ys.append(ny); xs.append(nx)
        if len(ys) >= min_area:
            out.append((min(xs), min(ys), max(xs) + 1, max(ys) + 1, len(ys)))
    return out

if __name__ == "__main__":
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    (dst / "props").mkdir(parents=True, exist_ok=True)
    tmp = dst / "_tmp.png"
    for n in ("bear", "bunny", "chick"):
        key(src / f"rig_{n}_body.jpg", dst / f"{n}_body.png")
        key(src / f"rig_{n}_arm.jpg", tmp)
        im = Image.open(tmp)
        comps = sorted(components(im), key=lambda c: c[0])
        x0, y0, x1, y1, _ = comps[0]  # leftmost arm
        im.crop((x0, y0, x1, y1)).save(dst / f"{n}_arm.png")
        print(n, "arm", x1 - x0, y1 - y0, "parts", len(comps))
    key(src / "rig_props.jpg", tmp)
    im = Image.open(tmp)
    names = ["toothbrush", "spoon", "bowl", "ball", "book", "wateringcan", "drum", "sponge", "paddle", "carrot", "pillow", "apple"]
    comps = [c for c in components(im, 800)]
    # assign by grid cell (4x3)
    W, H = im.size
    cells = {}
    for c in comps:
        cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
        k = int(cy / (H / 3)) * 4 + int(cx / (W / 4))
        if k not in cells or c[4] > cells[k][4]:
            cells[k] = c
    for k, nm in enumerate(names):
        c = cells.get(k)
        if c:
            # include everything inside the cell bbox (e.g. drum sticks)
            im.crop(c[:4]).save(dst / "props" / f"{nm}.png")
            print("prop", nm, c[2] - c[0], c[3] - c[1])
        else:
            print("MISSING prop", nm)
    tmp.unlink()
