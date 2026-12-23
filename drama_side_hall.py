"""Approved side-on hallway: 11000px long, fixed-size actors and physical doors."""
from functools import lru_cache
from math import cos, pi
from PIL import Image, ImageDraw, ImageFont

WIDTH,HEIGHT=11000,1080
DOORS=[(90,"PINTU CABANG KIRI"),(9150,"BANGSAL ANAK"),(10590,"GUDANG JENAZAH")]
LOCKERS=[(2620,"LOKER 1"),(3350,"LOKER 2"),(5530,"LOKER 3")]
LOCK_TOP,LOCK_BOTTOM,LOCK_HANDLE_Y=310,922,650
LOCKER_IDS={"rs-right-middle":2620,"rs-right-near":3350,"rs-locker-third":5530}
DW,TOP,BOTTOM=204,294,758
HANDLE_Y=534
TRAY_X,TRAY_Y=1285,710
TRAY_WORLD_X=6585
HONDE_WINDOW=(5980,330,6430,574)
HALL_END=6900
PICK_CONTACT=.90
KEY_SCALE=1.25
def panel_color(x):return "#858f88" if x in LOCKER_IDS.values() else "#66747a"
def door_world(label):return LOCKER_IDS[label]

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
    # Fixed environmental detail in gaps between cabinets; foreground walking
    # lane remains clear, and no prop overlaps a handle or the key tray.
    for x,y in ((442,220),(1430,480),(3220,385),(4060,205),(5310,302)):
        d.polygon([(x,y),(x+44,y-8),(x+80,y+4),(x+63,y+20),(x+15,y+32)],fill="#5a7166")
        d.line((x+17,y+6,x+52,y+15),fill="#586b61",width=4)
    for x in (1500,5170,7570,9570):
        d.line((x,126,x,498,x+28,520,x+28,704),fill="#374b44",width=20,joint="curve")
        d.line((x-4,126,x-4,495,x+24,522,x+24,702),fill="#819089",width=5,joint="curve")
        for yy in (185,390,630):d.rectangle((x-14+(28 if yy>520 else 0),yy,x+14+(28 if yy>520 else 0),yy+8),fill="#48564d")
        d.ellipse((x-46,812,x+108,852),fill="#566f68",outline="#718580",width=3)
        d.line((x-12,830,x+80,830),fill="#99a59a",width=2)
    for x in (1120,4720,7420,9700):
        # Parked hospital stretcher, parallel to wall, well behind actor ground line.
        d.rounded_rectangle((x,735,x+274,780),8,fill="#8f9990",outline="#303e38",width=4)
        d.rectangle((x+8,770,x+260,788),fill="#677b75",outline="#394a44",width=3)
        for xx in (x+32,x+240):
            d.line((xx,782,xx,856),fill="#627970",width=9)
            d.ellipse((xx-10,849,xx+10,870),fill="#333f39",outline="#84938b",width=3)
        d.line((x+32,829,x+240,829),fill="#697c74",width=6)
        d.line((x+8,730,x+8,704,x+95,704,x+95,738),fill="#a1aba2",width=5,joint="curve")
    for x,label in DOORS:
        d.rectangle((x,TOP,x+DW,BOTTOM),fill=panel_color(x),outline="#25282a",width=4)
        d.rectangle((x+60,334,x+142,413),fill="#26383e",outline="#25282a",width=3)
        d.rectangle((x+174,HANDLE_Y-5,x+192,HANDLE_Y+5),fill="#ad8741",outline="#312c20",width=3)
        d.rectangle((x+5,246,x+199,282),fill="#b1b4ac",outline="#292d2b",width=3)
        d.text((x+102,264),label,fill="#242c29",anchor="mm",font=ImageFont.load_default(size=19))
    for x,label in LOCKERS:
        # Tall metal wardrobe, planted on tile. No room behind it.
        d.rounded_rectangle((x-6,LOCK_TOP-6,x+DW+6,LOCK_BOTTOM+3),5,fill="#43524d",outline="#25302c",width=5)
        d.rectangle((x,LOCK_TOP,x+DW,LOCK_BOTTOM),fill=panel_color(x),outline="#28332e",width=4)
        for yy in (LOCK_TOP+40,LOCK_TOP+56,LOCK_TOP+72):
            d.line((x+34,yy,x+154,yy),fill="#586761",width=4)
        d.rectangle((x+174,LOCK_HANDLE_Y-7,x+192,LOCK_HANDLE_Y+7),fill="#d0b274",outline="#30342c",width=3)
        d.rectangle((x+20,LOCK_TOP+103,x+184,LOCK_TOP+135),fill="#b1b4ac",outline="#292d2b",width=3)
        d.text((x+102,LOCK_TOP+119),label,fill="#242c29",anchor="mm",font=ImageFont.load_default(size=20))
        for xx in (x+18,x+DW-18):d.rectangle((xx-7,LOCK_BOTTOM,xx+7,934),fill="#414c45",outline="#222e28",width=2)
    window(im,HONDE_WINDOW[0])
    # Fixed corner column with recessed right-turn passage: the small ghost can
    # bump the left edge, recoil, then disappear by passing BEHIND the column.
    d.rectangle((HALL_END,126,HALL_END+96,762),fill="#23332f")
    d.rectangle((HALL_END,126,HALL_END+46,762),fill="#586a61",outline="#253932",width=4)
    d.line((HALL_END+8,130,HALL_END+8,760),fill="#82948a",width=5)
    for x in (9150,10590):
        d.polygon([(x-28,400),(x-23,412),(x-10,412),(x-20,420),(x-16,433),(x-28,425),(x-40,433),(x-36,420),(x-46,412),(x-33,412)],fill="#639ac5",outline="#326084")
    return im

def view(offset,w=1920,h=1080,time=None):
    x=max(0,min(WIDTH-1920,int(round(offset))))
    fr=plate().crop((x,0,x+1920,1080))
    if time is not None:
        d=ImageDraw.Draw(fr)
        for px,phase in ((1528,0.),(5198,.8),(7598,.3),(9598,1.1)):
            u=(float(time)+phase)%1.65
            if u<.8 and 0<px-x<1920:
                yy=706+120*(u/.8)**2
                d.ellipse((px-x-2,yy-5,px-x+2,yy+3),fill="#a4b5ad")
    return fr.resize((w,h),Image.Resampling.BILINEAR)

def opening(u):
    # Reach, deliberate open, sufficient held view, close. No long idle pause.
    a=max(0.,min(1.,(u-.12)/.21,(.96-u)/.20))
    return a*a*(3-2*a)

def handle(door_x,u,offset):
    a=opening(u)
    return door_x+184*cos(a*pi*.325)-offset,LOCK_HANDLE_Y if door_x in LOCKER_IDS.values() else HANDLE_Y

def door(frame,door_x,u,offset):
    """Open a tall wardrobe locker panel around a fixed hinge; not a doorway to a room."""
    if door_x not in LOCKER_IDS.values():raise ValueError("Only fixed physical locker IDs can be opened")
    a=opening(u)
    if a<=.001:return
    x=door_x-offset
    d=ImageDraw.Draw(frame)
    top,bottom=LOCK_TOP,LOCK_BOTTOM
    # Finite cabinet cavity and empty bottom shelf, no room illusion.
    d.rectangle((x,top,x+DW,bottom),fill="#333e3c",outline="#24322e",width=4)
    d.rectangle((x+8,top+9,x+DW-8,bottom-8),fill="#495750")
    d.line((x+12,top+17,x+DW-12,top+17),fill="#9da9a0",width=5)
    # Actual clothing rail, two small empty hangers, and shelf at the base.
    d.line((x+14,top+95,x+DW-14,top+95),fill="#a9b4ae",width=7)
    for xx in (x+63,x+144):
        d.arc((xx-8,top+85,xx+8,top+105),0,290,fill="#a9b4ae",width=3)
        d.line((xx,top+100,xx,top+111,xx-27,top+130,xx+27,top+130,xx,top+111),fill="#9ba6a0",width=3)
    d.rectangle((x+9,bottom-22,x+DW-9,bottom-8),fill="#85928a",outline="#303f39",width=3)
    d.line((x+15,top+18,x+15,bottom-24),fill="#697b71",width=5)
    right=x+DW*cos(a*pi*.325)
    d.polygon([(x,top),(right,top+14*a),(right,bottom-8*a),(x,bottom)],fill=panel_color(door_x),outline="#26332d",width=4)
    w=right-x
    for yy in (top+40,top+55,top+70):
        d.line((x+w*.15,yy,x+w*.75,yy),fill="#52625a",width=3)
    d.line((right,top+14*a,right,bottom-8*a),fill="#adb6aa",width=3)
    hx,hy=handle(door_x,u,offset)
    d.rectangle((hx-8,hy-6,hx+8,hy+6),fill="#d4bd7d",outline="#312c20",width=2)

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

def window(frame,x):
    """The same real four-pane west corridor window at one world coordinate."""
    x0,y0,x1,y1=HONDE_WINDOW
    w=x1-x0;mid=x+w/2;my=(y0+y1)/2
    d=ImageDraw.Draw(frame)
    d.rounded_rectangle((x-10,y0-10,x+w+10,y1+10),5,fill="#4d625d",outline="#283937",width=5)
    d.rectangle((x,y0,x+w,y1),fill="#172c35",outline="#273d43",width=4)
    d.rectangle((x+8,y0+8,x+w-8,y1-8),fill="#233944")
    d.line((x+8,y1-48,x+w-8,y1-48),fill="#394a4e",width=4)
    d.line((mid,y0+4,mid,y1-4),fill="#536a67",width=12)
    d.line((x+4,my,x+w-4,my),fill="#536a67",width=12)
    d.line((x+10,y0+10,x+w-12,y0+9),fill="#708183",width=3)

def honde_pass(frame,offset,u,natural=False):
    """Reuse Honde's original blue/pink vehicle geometry, behind real panes only."""
    import math
    from PIL import ImageChops
    x=HONDE_WINDOW[0]-offset
    y0,y1=HONDE_WINDOW[1],HONDE_WINDOW[3];w=HONDE_WINDOW[2]-HONDE_WINDOW[0]
    mid=x+w/2;my=(y0+y1)/2
    panes=[(x+8,y0+8,mid-7,my-7),(mid+7,y0+8,x+w-8,my-7),
           (x+8,my+7,mid-7,y1-8),(mid+7,my+7,x+w-8,y1-8)]
    layer=Image.new("RGBA",frame.size);d=ImageDraw.Draw(layer,"RGBA")
    # Reflection only trembles INSIDE panes, no shaking whole hall or characters.
    strength=(.18+.82*math.exp(-((u*4.75-1.90)/1.02)**2))
    jitter=math.sin(u*56)*strength*2
    for a,b,c,e in panes:
        d.line((a+3,b+9,c-8,b+11+jitter),fill=(134,157,169,100),width=3)
    arrive,depart=(.34,.94) if natural else (.19,.84)
    if arrive<u<depart:
        f=(u-arrive)/(depart-arrive)
        # Original Honde muted pink/blue shape enlarged uniformly in the distant window.
        scale=2.05;veh_x=x-155+(w+310)*f;base=y1-25
        def at(dx,dy):return veh_x+dx*scale,base+(dy-391)*scale
        def shape(vertices,fill):d.polygon([at(dx,dy) for dx,dy in vertices],fill=fill)
        shape([(-73,385),(-69,364),(-46,358),(-31,342),(20,342),(44,360),(66,363),(72,385)],(183,107,158,255))
        shape([(-67,378),(66,376),(61,391),(-64,391)],(89,151,201,255))
        shape([(-37,356),(-26,345),(-6,345),(-6,356)],(51,73,91,255))
        shape([(0,345),(19,345),(36,357),(0,357)],(43,59,84,255))
        for ww in (-43,44):
            sx,sy=at(ww,390);rad=9*scale
            d.ellipse((sx-rad,sy-rad,sx+rad,sy+rad),fill=(20,24,31,255))
        a,b=at(61,370),at(69,376);d.rectangle((a,b),fill=(228,218,155,255))
        # Honde's name is on the vehicle, not a floating title or face in hallway.
        tx,ty=at(-6,371)
        d.text((tx,ty),"HONDE",font=ImageFont.load_default(size=18),anchor="mm",fill="#efdbcc")
    mask=Image.new("L",frame.size);md=ImageDraw.Draw(mask)
    for a,b,c,e in panes:md.rectangle((a,b,c,e),fill=255)
    frame.paste(layer,(0,0),ImageChops.multiply(mask,layer.getchannel("A")))

def door_tuyul_position(u,offset):
    """Physical reveal inside cavity then along tiled floor to the next scene.
    World x4155 at exit is EXACT first-chase start; no arbitrary spawn.
    """
    u=max(0.,min(1.,u))
    x0=3350+170
    if u<.48:return x0-offset,905.,0.
    q=min(1.,(u-.48)/.44)
    x=x0+(4155-x0)*q
    floor=905.+39.*min(1.,q/.35)
    return x-offset,floor,x-x0

def draw_door_tuyul(frame,u,offset):
    """Real tiny Udin-rescue apparition behind second door panel, carrying key."""
    from drama_rescue_art import spirit,key_ring
    from PIL import ImageChops
    if u<.33:return
    sx,fy,dist=door_tuyul_position(u,offset)
    layer=Image.new("RGBA",frame.size)
    k={}
    inside=u<.48
    spirit(layer,"tuyul",sx,fy-180,.9,0,.95,authored_size=1,key_run=True,
           carry_keys=True,key_anchor_out=k,ground_y=fy,key_direction=-1 if inside else 1,
           run_distance=dist,taunt=inside,inline_key=False)
    if k:
        key_ring(ImageDraw.Draw(layer,"RGBA"),k["x"],k["y"],KEY_SCALE)
    if inside:
        # Panel has already opened; only its true exposed aperture may reveal body.
        x=3350-offset
        right=x+DW*cos(opening(u)*pi*.325)
        m=Image.new("L",frame.size)
        ImageDraw.Draw(m).rectangle((right+3,LOCK_TOP+4,x+DW-3,LOCK_BOTTOM-4),fill=255)
        layer.putalpha(ImageChops.multiply(m,layer.getchannel("A")))
    frame.paste(layer,(0,0),layer)
