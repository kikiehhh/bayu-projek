"""Contact sheet of every ambient prop (variant x state)."""
import sys
from PIL import Image, ImageDraw, ImageFont
import drama_ambient as A

def build(out, bg=(236, 232, 214)):
    cells = []
    for sp, d in A.SPECIES.items():
        for v in d["variants"]:
            cells.append((sp, v, d["states"]))
    CW, CH = 150, 130
    cols = 8  # variant-state cells per row
    items = [(sp, v, st) for sp, v, sts in cells for st in sts]
    rows = (len(items) + cols - 1) // cols
    W, H = cols * CW, rows * CH + 60
    im = Image.new("RGB", (W, H), bg)
    dr = ImageDraw.Draw(im)
    f = ImageFont.load_default()
    dr.text((10, 10), f"BT-55 ambient library: {sum(A.counts().values())} variants, {len(items)} variant-states", fill=(30, 30, 30), font=f)
    for i, (sp, v, st) in enumerate(items):
        x, y = (i % cols) * CW, 40 + (i // cols) * CH
        dr.rectangle([x + 2, y + 2, x + CW - 3, y + CH - 3], outline=(200, 195, 175))
        s, (px, py) = A.sprite(sp, v, st, 0.0 if sp == "kupu_kupu" else .25)
        k = min(1.0, (CW - 20) / s.width, (CH - 36) / s.height)
        if k < 1: s = s.resize((max(1, int(s.width * k)), max(1, int(s.height * k)))); px, py = px * k, py * k
        im.paste(s, (int(x + (CW - s.width) / 2), int(y + 6 + (CH - 36 - s.height) / 2)), s)
        dr.text((x + 6, y + CH - 24), f"{sp}/{v}", fill=(20, 20, 20), font=f)
        dr.text((x + 6, y + CH - 14), st, fill=(110, 90, 60), font=f)
    im.convert("RGB").save(out, quality=88)
    return im.size

if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else "/workspace/bt55/props_sheet.jpg"))
