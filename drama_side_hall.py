"""Side-on hallway geometry recovered from the approved 20-Dec Bayu tests.
One 5600px corridor, camera at 1920x1080; matching 2D door and tile proportions.
"""
from functools import lru_cache
from math import cos, pi
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 5600, 1080
# Leftward route away from lobby: the two original doors are the same size and 710px apart.
DOORS = [(730, "BANGSAL ANAK"), (1950, "PINTU SERVIS"), (2660, "PINTU KUNING"), (4350, "TANGGA DARURAT")]
DW, TOP, BOTTOM = 204, 294, 758
HANDLE_Y = 534

@lru_cache(maxsize=1)
def plate():
    im=Image.new("RGB",(WIDTH,HEIGHT),"#63786f")
    d=ImageDraw.Draw(im)
    d.rectangle((0,0,WIDTH,126),fill="#777b79")
    d.rectangle((0,126,WIDTH,594),fill="#687d73")
    d.rectangle((0,594,WIDTH,760),fill="#52645c")
    d.line((0,594,WIDTH,594),fill="#7b8a81",width=3)
    d.rectangle((0,762,WIDTH,HEIGHT),fill="#858f8b")
    for x in range(0,WIDTH,118):
        d.line((x,762,x,HEIGHT),fill="#66726c",width=3)
    for y in range(762,HEIGHT,60):
        d.line((0,y,WIDTH,y),fill="#68736e",width=3)
    for x in range(80,WIDTH,520):
        d.rounded_rectangle((x,94,x+176,116),3,fill="#707570",outline="#252928",width=3)
    for x,label in DOORS:
        d.rectangle((x,TOP,x+DW,BOTTOM),fill="#66747a",outline="#25282a",width=4)
        d.rectangle((x+60,334,x+142,413),fill="#26383e",outline="#25282a",width=3)
        d.rectangle((x+174,HANDLE_Y-5,x+192,HANDLE_Y+5),fill="#ad8741",outline="#312c20",width=3)
        d.rectangle((x+10,250,x+194,282),fill="#b1b4ac",outline="#292d2b",width=3)
        d.text((x+102,266),label,fill="#242c29",anchor="mm",font=ImageFont.load_default(size=17))
    x=730
    d.polygon([(x-28,400),(x-23,412),(x-10,412),(x-20,420),(x-16,433),(x-28,425),(x-40,433),(x-36,420),(x-46,412),(x-33,412)],fill="#639ac5",outline="#326084")
    return im

def view(offset,w=1920,h=1080):
    x=max(0,min(WIDTH-1920,int(round(offset))))
    return plate().crop((x,0,x+1920,1080)).resize((w,h),Image.Resampling.BILINEAR)

def opening(u):
    # Small reach, open, hold, close exactly as the approved test.
    a=max(0.,min(1.,(u-.12)/.25,(.96-u)/.22))
    return a*a*(3-2*a)

def handle(door_x,u,offset):
    a=opening(u)
    x=door_x + 184*cos(a*pi*.30)-offset
    y=HANDLE_Y
    return x,y

def door(frame,door_x,u,offset):
    a=opening(u)
    if a<=.001:return
    x=door_x-offset
    d=ImageDraw.Draw(frame)
    d.rectangle((x,TOP,x+DW,BOTTOM),fill="#26332f",outline="#242a28",width=4)
    if door_x==1950:
        for y in (405,485,565,645):d.line((x+25,y,x+DW-12,y),fill="#899691",width=5)
        # Small clue only at the service opening.
        d.polygon([(x+165,463),(x+169,474),(x+181,474),(x+172,481),(x+176,493),(x+165,486),(x+154,493),(x+158,481),(x+149,474),(x+161,474)],fill="#568fbb")
    else:
        for y in (420,530,640):d.line((x+20,y,x+DW-12,y),fill="#71817b",width=4)
    right=x+DW*cos(a*pi*.30)
    d.polygon([(x,TOP),(right,TOP+22*a),(right,BOTTOM-12*a),(x,BOTTOM)],fill="#66747a",outline="#262a2b",width=4)
    hx,hy=handle(door_x,u,offset)
    d.rectangle((hx-8,hy-5,hx+8,hy+5),fill="#ad8741",outline="#312c20",width=2)
