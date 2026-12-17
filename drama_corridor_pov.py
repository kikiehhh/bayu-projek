"""Short eye-level corridor cutaway; main cast stays on the original 2D rigs."""
import math
from PIL import Image, ImageDraw

ACTORS = {"bayu": "Bayu", "iqbal": "Iqbal", "nicol": "Nicol", "suzuki": "Suzuki"}

def validate(spec, actors, *, corridor, silent, practical_lights, incompatible=False):
    if (not corridor or not silent or practical_lights or incompatible
            or not isinstance(spec, dict) or set(spec) != {"actor", "seconds"}
            or not isinstance(spec["actor"], str)
            or spec["actor"] not in actors or spec["actor"] not in ACTORS
            or type(spec["seconds"]) not in (int, float)
            or not 1.8 <= spec["seconds"] <= 3.2):
        raise ValueError("POV needs a named on-screen witness and a short, lit, silent corridor beat")
    return dict(spec)

def render(size, elapsed, spec, font):
    w, h = size
    u = min(1.0, max(0.0, elapsed / spec["seconds"]))
    smooth = u*u*(3-2*u)
    advance = .52*smooth
    eye = 1.58 + .028*math.sin(u*math.tau)*math.sin(u*math.pi)
    sway = .19*smooth
    focal = w*.66
    def p(x, y, z):
        depth = z - advance
        return (w*.5 + focal*(x-sway)/depth, h*.45 + focal*(eye-y)/depth)
    im = Image.new("RGB", size, "#121917")
    d = ImageDraw.Draw(im)
    ink = "#111714"
    def quad(a, color, edge=ink, width=3):
        d.polygon([p(*v) for v in a], fill=color)
        if edge:
            v = [p(*v) for v in a]
            d.line(v+[v[0]], fill=edge, width=width, joint="curve")
    near, far, side, top = .68, 20.0, 1.8, 3.15
    quad([(-side,0,near),(side,0,near),(side,0,far),(-side,0,far)], "#353d39")
    quad([(-side,top,near),(side,top,near),(side,top,far),(-side,top,far)], "#252d29")
    for sign in (-1, 1):
        x=sign*side
        quad([(x,0,near),(x,top,near),(x,top,far),(x,0,far)], "#35443e" if sign<0 else "#303d38")
        quad([(x,.13,near),(x,.31,near),(x,.31,far),(x,.13,far)], "#192823")
        for i,z in enumerate((13.4,9.6,6.25,3.45)):
            quad([(x,0,z),(x,2.51,z),(x,2.51,z+1.34),(x,0,z+1.34)], "#54625c",width=5)
            quad([(x,.02,z+.12),(x,2.38,z+.12),(x,2.38,z+1.23),(x,.02,z+1.23)], "#35443d")
            quad([(x,1.61,z+.48),(x,1.99,z+.48),(x,1.99,z+.89),(x,1.61,z+.89)], "#1b2825")
            d.line([p(x,1.0,z+.92),p(x,1.0,z+1.15)], fill="#a2a391",width=max(2, int(w*.013/z)))
            if i==2:
                d.text(p(x,2.70,z+.65), "203" if sign<0 else "213",font=font,anchor="mm",fill="#b7c3b5")
    for k in range(1,20):
        z=k*.90
        d.line([p(-side,0,z),p(side,0,z)],fill="#282f2c",width=2)
    for x in (-.9,0,.9):
        d.line([p(x,0,near),p(x,0,far)],fill="#282f2c",width=2)
    for z in (14,10,6,3.2):
        quad([(-.44,top-.035,z),(.44,top-.035,z),(.44,top-.035,z+.39),(-.44,top-.035,z+.39)],"#727e69" if z != 6 else "#384840")
    quad([(-.62,0,far),(-.62,2.48,far),(.62,2.48,far),(.62,0,far)],"#0a120f",width=4)
    d.line([p(0,0,far),p(0,2.48,far)],fill="#26312a",width=3)
    # Old hospital stretcher frame, kept deep in the shot and never blocking passage.
    for z in (8.1,9.25):
        d.line([p(.90,.66,z),p(.90,.12,z)],fill="#626d62",width=4)
        x,y=p(.90,.08,z); rr=w*.004
        d.ellipse((x-rr,y-rr,x+rr,y+rr),fill="#141b17",outline="#677569",width=2)
    quad([(.78,.72,7.95),(1.56,.72,7.95),(1.56,.72,9.48),(.78,.72,9.48)],"#657565",width=4)
    label=f"Dari sudut pandang {ACTORS[spec['actor']]}"
    x,y=int(w*.055),int(h*.076)
    box=d.textbbox((x,y),label,font=font)
    d.rounded_rectangle((x-20,y-10,box[2]+22,box[3]+13),radius=11,fill="#14231e",outline="#64786b",width=2)
    d.text((x,y),label,font=font,fill="#eef1df")
    return im
