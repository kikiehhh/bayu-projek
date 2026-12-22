"""Approved side-on hallway: 5600px long, fixed-size actors and physical doors."""
from functools import lru_cache
from math import cos, pi
from PIL import Image, ImageDraw, ImageFont

WIDTH,HEIGHT=5600,1080
DOORS=[(730,"BANGSAL ANAK"),(1950,"PINTU SERVIS"),(2660,"PINTU KUNING"),(4350,"TANGGA DARURAT")]
DW,TOP,BOTTOM=204,294,758
HANDLE_Y=534
TRAY_X,TRAY_Y=1285,710
TRAY_WORLD_X=5185
PICK_CONTACT=.90
KEY_SCALE=1.25
def panel_color(x):return "#94865b" if x==2660 else "#66747a"

@lru_cache(maxsize=1)
def plate():
    im=Image.new("RGB",(WIDTH,HEIGHT),"#63786f");d=ImageDraw.Draw(im)
    d.rectangle((0,0,WIDTH,126),fill="#777b79")
    d.rectangle((0,126,WIDTH,594),fill="#687d73")
    d.rectangle((0,594,WIDTH,760),fill="#52645c")
    d.line((0,594,WIDTH,594),fill="#7b8a81",width=3)
    d.rectangle((0,762,WIDTH,HEIGHT),fill="#858f8b")
    for x in range(0,WIDTH,118):d.line((x,762,x,HEIGHT),fill="#66726c",width=3)
    for y in range(762,HEIGHT,60):d.line((0,y,WIDTH,y),fill="#68736e",width=3)
    for x in range(80,WIDTH,520):d.rounded_rectangle((x,94,x+176,116),3,fill="#707570",outline="#252928",width=3)
    for x,label in DOORS:
        d.rectangle((x,TOP,x+DW,BOTTOM),fill=panel_color(x),outline="#25282a",width=4)
        d.rectangle((x+60,334,x+142,413),fill="#26383e",outline="#25282a",width=3)
        d.rectangle((x+174,HANDLE_Y-5,x+192,HANDLE_Y+5),fill="#ad8741",outline="#312c20",width=3)
        d.rectangle((x+5,246,x+199,282),fill="#b1b4ac",outline="#292d2b",width=3)
        d.text((x+102,264),label,fill="#242c29",anchor="mm",font=ImageFont.load_default(size=19))
    x=730
    d.polygon([(x-28,400),(x-23,412),(x-10,412),(x-20,420),(x-16,433),(x-28,425),(x-40,433),(x-36,420),(x-46,412),(x-33,412)],fill="#639ac5",outline="#326084")
    return im

def view(offset,w=1920,h=1080):
    x=max(0,min(WIDTH-1920,int(round(offset))))
    return plate().crop((x,0,x+1920,1080)).resize((w,h),Image.Resampling.BILINEAR)

def opening(u):
    # Reach, deliberate open, sufficient held view, close. No long idle pause.
    a=max(0.,min(1.,(u-.12)/.21,(.96-u)/.20))
    return a*a*(3-2*a)

def handle(door_x,u,offset):
    a=opening(u)
    return door_x+184*cos(a*pi*.325)-offset,HANDLE_Y

def door(frame,door_x,u,offset):
    a=opening(u)
    if a<=.001:return
    x=door_x-offset
    d=ImageDraw.Draw(frame)
    # Fixed, dark room behind opened door. Interior props only in clear gap.
    d.rectangle((x,TOP,x+DW,BOTTOM),fill="#293b39",outline="#182523",width=4)
    d.rectangle((x+4,TOP+8,x+DW-4,BOTTOM-8),fill="#42524d")
    if door_x==2660:
        # Empty shelf and bucket are the only contents (exact locked dialogue).
        d.rounded_rectangle((x+111,399,x+194,635),3,fill="#52625c",outline="#1e2d2a",width=3)
        for y in (409,482,557,627):d.line((x+114,y,x+191,y),fill="#b8c0b8",width=8)
        for xx in (x+116,x+188):d.line((xx,411,xx,677),fill="#929d97",width=6)
        d.ellipse((x+123,555,x+187,593),fill="#7fa2a9",outline="#20383f",width=4)
        d.polygon([(x+125,572),(x+185,572),(x+177,629),(x+133,629)],fill="#739aa2",outline="#273d40",width=4)
        d.arc((x+126,540,x+184,603),180,360,fill="#c1c4b7",width=4)
        d.ellipse((x+123,555,x+187,571),fill="#334e50",outline="#8caba9",width=3)
    else:
        # Service room carries utilities and blue clue, not another yellow storeroom.
        for yy in (401,482,565):d.line((x+112,yy,x+194,yy),fill="#909f98",width=7)
        d.rectangle((x+128,592,x+188,735),fill="#87948c",outline="#2b3834",width=4)
        d.rectangle((x+142,614,x+173,630),fill="#b8c2b8",outline="#495651",width=3)
        d.line((x+186,385,x+186,547,x+152,547),fill="#a3b3a7",width=8)
        d.polygon([(x+165,463),(x+169,474),(x+181,474),(x+172,481),(x+176,493),(x+165,486),(x+154,493),(x+158,481),(x+149,474),(x+161,474)],fill="#70aada",outline="#203e52",width=2)
    right=x+DW*cos(a*pi*.325)
    d.polygon([(x,TOP),(right,TOP+22*a),(right,BOTTOM-12*a),(x,BOTTOM)],fill=panel_color(door_x),outline="#262a2b",width=4)
    # Panel/window and handle move together with hinge; not an attached character prop.
    w=right-x
    d.rectangle((x+w*.30,TOP+42,x+w*.70,TOP+111),fill="#26383e",outline="#262a2b",width=3)
    d.line((right,TOP+22*a,right,BOTTOM-12*a),fill="#a4ada5",width=3)
    hx,hy=handle(door_x,u,offset)
    d.rectangle((hx-8,hy-5,hx+8,hy+5),fill="#d4aa5f",outline="#312c20",width=2)

def tray(frame,x=TRAY_X):
    """Fixed metal table: recessed tray lip and real legs planted to floor."""
    d=ImageDraw.Draw(frame)
    for xx in (x-78,x+78):
        d.rectangle((xx-8,739,xx+8,934),fill="#879b9d",outline="#344244",width=3)
        d.line((xx-4,746,xx-4,928),fill="#becbc8",width=3)
        d.rounded_rectangle((xx-17,925,xx+17,936),3,fill="#4c6263",outline="#283b3b",width=2)
    d.line((x-79,868,x+79,868),fill="#607578",width=13)
    d.polygon([(x-108,699),(x+108,699),(x+93,733),(x-93,733)],fill="#bac8ca",outline="#283d40",width=4)
    d.polygon([(x-92,704),(x+92,704),(x+80,722),(x-80,722)],fill="#475b5f",outline="#819699",width=3)
    d.rectangle((x-93,727,x+93,745),fill="#8ea3a6",outline="#283d40",width=3)
    d.line((x-84,730,x+84,730),fill="#d4ddda",width=3)

def resting_key(frame,x=TRAY_X):
    """Key lies flat on tray, same ring and teeth as carried key."""
    from drama_rescue_art import key_ring
    im=Image.new("RGBA",(166,166));key_ring(ImageDraw.Draw(im,"RGBA"),83,83,KEY_SCALE)
    im=im.rotate(90,resample=Image.Resampling.BICUBIC)
    frame.paste(im,(round(x)-83,TRAY_Y-83),im)
