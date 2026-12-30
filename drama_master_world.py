"""Fixed shooting map, shared by Bayu and Nicol. No random location fallback."""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
import json, math
from PIL import Image, ImageDraw, ImageFont
ROOT=Path(__file__).with_name("drama_master_locations.json")
MASTER=json.loads(ROOT.read_text(encoding="utf-8"))
MAPS=MASTER["maps"]
VIEW=1920

def location(map_id, loc_id):
    try: return MAPS[map_id]["locations"][loc_id]
    except KeyError as exc: raise ValueError(f"Unknown master location: {map_id}/{loc_id}") from exc

def linked(map_id, a, b):
    return a==b or any({a,b}==set(edge) for edge in MAPS[map_id]["links"])

def validate_scene(sc):
    w=sc.get("world")
    if w is None:return None
    if not isinstance(w,dict) or set(w)-{"map","location","offset","end_offset","follow","via","transition"}:
        raise ValueError("Invalid world scene fields")
    m,l=w.get("map"),w.get("location")
    loc=location(m,l)
    bg=sc.get("set",sc.get("bg"))
    if bg not in [loc["set"],*loc.get("alternate_sets",[])]:
        raise ValueError(f"Master location {m}/{l} cannot use {bg}")
    if m=="hospital" and l!="exterior" and not sc.get("arc_blackout"):
        raise ValueError("Hospital interior master requires blackout")
    if loc.get("strip"):
        if sc.get("rail_camera") or sc.get("ride"):raise ValueError("Master side corridor cannot use another moving camera")
        if type(w.get("offset")) not in (int,float):raise ValueError("Master corridor requires explicit camera offset")
        for k in ("offset","end_offset"):
            if k in w and (type(w[k]) not in (int,float) or not math.isfinite(w[k]) or not 0<=w[k]<=loc["width"]-VIEW):
                raise ValueError(f"Master camera {k} outside corridor")
        if "end_offset" in w and w.get("follow") not in sc.get("cast",sc.get("actors",{})):
            raise ValueError("Master camera follow must be an on-screen actor")
    elif any(k in w for k in ("offset","end_offset","follow")):
        raise ValueError("Camera travel is only supported on master side strips")
    if "via" in w and (not isinstance(w["via"],list) or not all(isinstance(x,str) for x in w["via"])):
        raise ValueError("Master route via must be a list of location IDs")
    return dict(w)

def validate_episode(ep, require_master=False):
    last=None
    for i,sc in enumerate(ep.get("scenes",[])):
        w=validate_scene(sc)
        if not w:
            if require_master and any(sc.get("set") in [v["set"],*v.get("alternate_sets",[])] for m in MAPS.values() for v in m["locations"].values()):
                raise ValueError(f"Scene {i+1}: missing master location")
            last=None
            continue
        if last:
            if last["map"]!=w["map"] and w.get("transition")!="travel":
                raise ValueError(f"Scene {i+1}: new map needs visible travel transition")
            if last["map"]==w["map"]:
                route=[last["location"],*w.get("via",[]),w["location"]]
                if w.get("transition") not in ("travel","crosscut") and not all(linked(w["map"],a,b) for a,b in zip(route,route[1:])):
                    raise ValueError(f"Scene {i+1}: disconnected route {route}")
        last=w

def bind_episode(ep, cfg=None, num=None):
    """Resolve only already-known static plates; never guess a hospital corridor.
    Older episodes remain unchanged unless they already explicitly use the master.
    """
    cfg=cfg or {}
    begin=cfg.get("world_master_from_ep")
    if begin is None or num is None or int(num)<int(begin):
        validate_episode(ep)
        return
    for i,sc in enumerate(ep.get("scenes",[])):
        if sc.get("world"):continue
        actual=sc.get("set")
        if actual in ("rs_lorong","rs_lorong_cadangan"):
            raise ValueError(f"Scene {i+1}: select the appropriate west/east/stock master and exact camera offset; no random corridor")
        if actual in ("kenari_jalan_master","kenari_teras_master"):
            raise ValueError(f"Scene {i+1}: select Kenari master and exact camera offset")
        candidates=[(m,l) for m,world in MAPS.items() for l,v in world["locations"].items()
                    if actual in [v["set"],*v.get("alternate_sets",[])]]
        if actual=="rs_kamar_mayat":
            candidates=[("hospital","morgue_store")] # same rescue room requested by owner
        if len(candidates)!=1:
            raise ValueError(f"Scene {i+1}: register exact master location for {actual}")
        m,l=candidates[0]
        sc["world"]={"map":m,"location":l}
        # Existing travel card is explicit authored evidence, not an invented shortcut.
        if sc.get("card"):
            sc["world"]["transition"]="travel"
    validate_episode(ep,require_master=True)

def is_strip(w):
    return bool(w and location(w["map"],w["location"]).get("strip"))

def camera_offset(w,S,t,actor_x):
    a=float(w["offset"])
    if "end_offset" not in w:return a
    walks=S.get("walks",{}).get(w["follow"],[])
    if not walks:return a
    # Progress along actual distance travelled, including reversals.
    total=sum(abs(x1-x0) for _,_,x0,x1 in walks)
    if total<=0:return a
    gone=0.
    for t0,t1,x0,x1 in walks:
        if t>=t1:gone+=abs(x1-x0)
        elif t>t0:gone+=abs(actor_x(S,w["follow"],t)-x0)
    return a+(float(w["end_offset"])-a)*max(0.,min(1.,gone/total))

@lru_cache(maxsize=3)
def hospital_strip(wing):
    # Same wall, ceiling, tile, door geometry as the accepted side-on Bayu asset.
    if wing not in ("west","east","stock","fork","rear_service_exit"):raise ValueError("Unknown hospital wing")
    loc=location("hospital",wing)
    if wing=="west":
        from drama_side_hall import plate,tray,TRAY_WORLD_X
        im=plate().copy()
        if im.size!=(loc["width"],1080):raise ValueError("West master size mismatch")
        tray(im,TRAY_WORLD_X)
        return im
    im=Image.new("RGB",(loc["width"],1080),"#63786f")
    d=ImageDraw.Draw(im); W=loc["width"]
    d.rectangle((0,0,W,126),fill="#777b79")
    d.rectangle((0,126,W,594),fill="#687d73")
    d.rectangle((0,594,W,760),fill="#52645c")
    d.line((0,594,W,594),fill="#7b8a81",width=3)
    d.rectangle((0,762,W,1080),fill="#858f8b")
    for x in range(0,W,118):d.line((x,762,x,1080),fill="#66726c",width=3)
    for y in range(762,1080,60):d.line((0,y,W,y),fill="#68736e",width=3)
    for x in range(80,W,520):d.rounded_rectangle((x,94,x+176,116),3,fill="#707570",outline="#252928",width=3)
    for entry in loc["doors"]:
        x,label=entry["x"],entry["label"]
        d.rectangle((x,294,x+204,758),fill="#66747a",outline="#25282a",width=4)
        d.rectangle((x+60,334,x+142,413),fill="#26383e",outline="#25282a",width=3)
        d.rectangle((x+174,529,x+192,539),fill="#ad8741",outline="#312c20",width=3)
        d.rectangle((x+5,247,x+199,282),fill="#b1b4ac",outline="#292d2b",width=3)
        d.text((x+102,266),label,fill="#242c29",anchor="mm",font=ImageFont.load_default(size=15))
        if entry["to"]=="morgue_store" or (wing=="west" and x==730):
            d.polygon([(x-28,400),(x-23,412),(x-10,412),(x-20,420),(x-16,433),(x-28,425),(x-40,433),(x-36,420),(x-46,412),(x-33,412)],fill="#639ac5",outline="#326084")
    if wing=="east":
        d.rectangle((1000,215,1270,254),fill="#aeb9b0",outline="#293d36",width=3)
        d.text((1135,234),"LORONG SERVIS",font=ImageFont.load_default(size=21),fill="#263b31",anchor="mm")
    if wing=="fork":
        # Open portals into the two right-running branches. Door labels stay readable.
        for entry in loc["doors"]:
            x=entry["x"]
            d.rectangle((x,294,x+300,758),fill="#202f31",outline="#25282a",width=5)
            d.polygon([(x,294),(x+58,310),(x+58,742),(x,758)],fill="#66747a",outline="#25282a",width=4)
            d.rectangle((x+270,310,x+291,741),fill="#36494b")
        return im
    if wing=="rear_service_exit":
        # Same door leaf/jamb/floor as the accepted hospital strip. Keep all
        # props clear of the two physical door openings and the pursuit lane.
        for x in (1050, 2850, 4220):
            d.line((x,126,x,498,x+28,520,x+28,704), fill="#374b44", width=20)
        for x,label in ((1750,"LORONG SERVIS BELAKANG"),(4490,"KELUAR >")):
            d.rectangle((x,225,x+370,267), fill="#b1b4ac", outline="#292d2b", width=3)
            d.text((x+185,246),label,anchor="mm",font=ImageFont.load_default(size=16),fill="#242c29")
        return im
    from drama_master_props import dress
    dress(im,wing,W,loc["doors"])
    return im

@lru_cache(maxsize=1)
def hospital_master_plate():
    """One unrolled strip: west -> lobby junction -> east.
    Both outer endpoints link back to the same mortuary-store room.
    """
    west,east=hospital_strip("west"),hospital_strip("east")
    im=Image.new("RGB",(west.width+east.width,1080))
    im.paste(west,(0,0));im.paste(east,(west.width,0))
    return im

def west_chase_view(offset,size=(1920,1080),time=None,span=1920,access_open=0.):
    """Fixed extension of the original west route; entrance and terminal use
    precisely the original artwork at x0..10000 and x29880..30880."""
    from drama_side_hall import plate,tray,TRAY_WORLD_X
    x=int(round(offset)); W=int(span)
    fr=Image.new("RGB",(W,1080),"#63786f");d=ImageDraw.Draw(fr)
    d.rectangle((0,0,W,126),fill="#777b79")
    d.rectangle((0,126,W,594),fill="#687d73")
    d.rectangle((0,594,W,760),fill="#52645c")
    d.line((0,594,W,594),fill="#7b8a81",width=3)
    d.rectangle((0,762,W,1080),fill="#858f8b")
    for px in range((x//118)*118,x+W+118,118):d.line((px-x,762,px-x,1080),fill="#66726c",width=3)
    for yy in range(762,1080,60):d.line((0,yy,W,yy),fill="#68736e",width=3)
    for px in range(10080,32000,520):
        q=px-x
        if -176<q<W:d.rounded_rectangle((q,94,q+176,116),3,fill="#707570",outline="#252928",width=3)
    # Unique fixed landmarks beside the wall, away from the hiding tables.
    for px in (11100,15100,17500,21800,26100,28600):
        q=px-x
        if -130<q<W+130:
            d.line((q,126,q,498,q+28,520,q+28,704),fill="#374b44",width=20,joint="curve")
            d.line((q-4,126,q-4,495,q+24,522,q+24,702),fill="#819089",width=5,joint="curve")
            d.ellipse((q-46,812,q+108,852),fill="#566f68",outline="#718580",width=3)
            if time is not None:
                u=(float(time)+px*.001)%1.65
                if u<.8:
                    yy=706+120*(u/.8)**2
                    d.ellipse((q+26,yy-5,q+30,yy+3),fill="#a4b5ad")
    for px,n in ((12200,"LOKER OBAT"),(18800,"LOKER STAF"),(24700,"LOKER KAIN")):
        q=px-x
        if -278<q<W:
            d.rounded_rectangle((q,310,q+228,934),5,fill="#43524d",outline="#25302c",width=5)
            d.rectangle((q+8,319,q+220,918),fill="#858f88",outline="#28332e",width=4)
            for yy in (355,371,387):d.line((q+42,yy,q+180,yy),fill="#586761",width=4)
            d.rectangle((q+180,642,q+198,659),fill="#d0b274",outline="#30342c",width=3)
            d.rectangle((q+18,412,q+210,446),fill="#b1b4ac",outline="#292d2b",width=3)
            d.text((q+114,429),n,fill="#242c29",anchor="mm",font=ImageFont.load_default(size=19))
    for px in (13400,19550,23600,27700):
        q=px-x
        if -274<q<W:
            d.rounded_rectangle((q,735,q+274,780),8,fill="#8f9990",outline="#303e38",width=4)
            d.rectangle((q+8,770,q+260,788),fill="#677b75",outline="#394a44",width=3)
            for xx in (q+32,q+240):
                d.line((xx,782,xx,856),fill="#627970",width=9)
                d.ellipse((xx-10,849,xx+10,870),fill="#333f39",outline="#84938b",width=3)
    for px,txt in ((14350,"LORONG BARAT / B"),(21000,"LORONG BARAT / C"),(26950,"GUDANG JENAZAH >")):
        q=px-x
        if -340<q<W:
            d.rectangle((q,250,q+340,305),fill="#b1b4ac",outline="#292d2b",width=4)
            d.text((q+170,277),txt,fill="#242c29",anchor="mm",font=ImageFont.load_default(size=23))
    old=plate()
    for lo,hi,src in ((0,10000,0),(29880,30880,10000)):
        l=max(lo,x);r=min(hi,x+W)
        if l<r:fr.paste(old.crop((src+l-lo,0,src+r-lo,1080)),(l-x,0))
    # Separate west access door, before the canonical blue-star morgue door.
    q=29180-x
    if -270<q<W:
        d.rectangle((q,294,q+250,758),fill="#263c39",outline="#24282a",width=6)
        d.rectangle((q+3,244,q+247,282),fill="#b1b4ac",outline="#292d2b",width=4)
        d.text((q+125,263),"AKSES LORONG",fill="#242c29",anchor="mm",font=ImageFont.load_default(size=22))
        u=max(0.,min(1.,access_open)); thick=round(245*(1.-.86*u))
        d.polygon([(q+4,298),(q+4+thick,298+round(36*u)),(q+4+thick,754-round(32*u)),(q+4,754)],fill="#66747a",outline="#303639",width=5)
        d.rectangle((q+thick-27,528,q+thick-15,546),fill="#ad8741",outline="#312c20",width=2)
    tx=TRAY_WORLD_X-x
    if -125<tx<W+125:tray(fr,tx)
    return fr.resize(size,Image.Resampling.BILINEAR)


def west_chase_wide_view(center,zoom,size=(1920,1080),time=None,access_open=0.):
    """A wider physical strip, centered on the protagonists' actual world midpoint."""
    span=round(size[0]/zoom)
    raw_h=round(size[1]/zoom)
    x=round(center-span/2)
    if not 0<=x<=location("hospital","west_chase")["width"]-span:
        raise ValueError("West chase pair camera left master strip")
    raw=west_chase_view(x,(span,1080),time=time,span=span,access_open=access_open)
    pad=(raw_h-1080)//2
    canvas=Image.new("RGB",(span,raw_h),"#777b79")
    canvas.paste(raw,(0,pad))
    ImageDraw.Draw(canvas).rectangle((0,pad+1080,span,raw_h),fill="#858f8b")
    return canvas.resize(size,Image.Resampling.BILINEAR)


def morgue_approach_wide_view(center,zoom,size=(1920,1080),time=None):
    """Connected, fixed 7200px service corridor. Udin's room is beyond the right door."""
    span=round(size[0]/zoom); raw_h=round(size[1]/zoom);x=round(center-span/2)
    raw=Image.new("RGB",(span,raw_h),"#777b79");d=ImageDraw.Draw(raw)
    pad=(raw_h-1080)//2
    d.rectangle((0,pad+126,span,pad+594),fill="#63786f")
    d.rectangle((0,pad+594,span,pad+760),fill="#52645c")
    d.rectangle((0,pad+762,span,raw_h),fill="#858f8b")
    for wx in range((x//118)*118,x+span+118,118):d.line((wx-x,pad+762,wx-x,raw_h),fill="#66726c",width=3)
    for yy in range(pad+762,raw_h,60):d.line((0,yy,span,yy),fill="#68736e",width=3)
    for wx in range(80,7200,520):
        q=wx-x
        if -180<q<span:d.rounded_rectangle((q,pad+94,q+176,pad+116),3,fill="#707570",outline="#252928",width=3)
    for door in location("hospital","morgue_approach")["doors"]:
        q=door["x"]-x
        if -280<q<span:
            d.rectangle((q,pad+294,q+254,pad+758),fill="#66747a",outline="#25282a",width=5)
            d.rectangle((q+75,pad+334,q+168,pad+413),fill="#26383e",outline="#25282a",width=3)
            d.rectangle((q+224,pad+530,q+242,pad+545),fill="#ad8741",outline="#312c20",width=3)
            d.rectangle((q,pad+244,q+254,pad+282),fill="#b1b4ac",outline="#292d2b",width=3)
            d.text((q+127,pad+262),door["label"],anchor="mm",font=ImageFont.load_default(size=17),fill="#242c29")
    for wx in (850,3700,6600):
        q=wx-x
        if -200<q<span:
            d.line((q,pad+126,q,pad+498,q+28,pad+520,q+28,pad+704),fill="#374b44",width=20)
    return raw.resize(size,Image.Resampling.BILINEAR)


def rear_service_exit_leaf(plate, openness):
    """Physical rear exterior portal, not a camera or fade effect.

    A closed leaf is pixel-identical to the fixed plate; the opening geometry
    is painted only within that door's jamb.  No change to the other door,
    labels, floor, or shared hospital plate.  The caller must synchronize
    openness with a verified physical action before using it in production.
    """
    if type(openness) not in (int,float) or not math.isfinite(openness) or not 0<=openness<=1:
        raise ValueError("Invalid rear exit leaf openness")
    if openness==0:
        return plate
    entry=next(d for d in location("hospital","rear_service_exit")["doors"] if d["to"]=="exterior")
    x=entry["x"]
    if plate.size!=(location("hospital","rear_service_exit")["width"],1080):
        raise ValueError("Invalid rear service plate dimensions")
    im=plate.copy()
    d=ImageDraw.Draw(im)
    # Hinge remains fixed: the door leaf compresses horizontally into the
    # left hinge as the unlit opening expands.  Keep perimeter and threshold.
    l,r,top,bottom=x+4,x+200,298,754
    d.rectangle((l,top,r,bottom),fill="#1a2529")
    span=max(9,round((r-l)*math.cos(openness*math.pi/2)))
    edge=l+span
    d.rectangle((l,top,edge,bottom),fill="#66747a",outline="#25282a",width=2)
    if span>=30:
        wx1=l+round(span*56/196);wx2=l+round(span*138/196)
        d.rectangle((wx1,334,wx2,413),fill="#26383e",outline="#25282a",width=2)
    if span>=36:
        h=l+round(span*179/196)
        d.rectangle((h-4,529,min(edge-1,h+4),539),fill="#ad8741")
    return im


def rear_service_wide_view(center,zoom,size=(1920,1080),time=None,exit_open=0.):
    """Keep rear exit door/pipe/tiles in their fixed world positions while tracking six actors."""
    span=round(size[0]/zoom)
    raw_h=round(size[1]/zoom)
    x=round(center-span/2)
    plate=rear_service_exit_leaf(hospital_strip("rear_service_exit"),exit_open)
    if not 0<=x<=plate.width-span:
        raise ValueError("Rear group camera left master strip")
    pad=(raw_h-1080)//2
    canvas=Image.new("RGB",(span,raw_h),"#777b79")
    canvas.paste(plate.crop((x,0,x+span,1080)),(0,pad))
    ImageDraw.Draw(canvas).rectangle((0,pad+1080,span,raw_h),fill="#858f8b")
    return canvas.resize(size,Image.Resampling.BILINEAR)

def view(w,offset,size=(1920,1080),time=None):
    loc=location(w["map"],w["location"])
    x=int(round(offset))
    if not loc.get("strip") or not 0<=x<=loc["width"]-VIEW:raise ValueError("Invalid side master camera")
    if loc["strip"]=="west_chase":
        return west_chase_view(x,size,time=time)
    if loc["strip"]=="morgue_approach":
        return morgue_approach_wide_view(x+VIEW/2,1.,size,time=time)
    if loc["strip"]=="west":
        from drama_side_hall import view as west_view,tray,TRAY_WORLD_X
        crop=west_view(x,1920,1080,time=time)
        tx=TRAY_WORLD_X-x
        if -125<tx<VIEW+125:tray(crop,tx)
        return crop.resize(size,Image.Resampling.BILINEAR)
    if loc["strip"]=="rear_service_exit":
        return hospital_strip("rear_service_exit").crop((x,0,x+VIEW,1080)).resize(size,Image.Resampling.BILINEAR)
    if loc["strip"]=="fork":
        return hospital_strip("fork").crop((x,0,x+VIEW,1080)).resize(size,Image.Resampling.BILINEAR)
    if loc["strip"]=="stock":
        from drama_master_props import animate_drip
        crop=hospital_strip("stock").crop((x,0,x+VIEW,1080))
        return animate_drip(crop,"stock",x,time).resize(size,Image.Resampling.BILINEAR)
    if w["map"]=="kenari":
        from drama_sets_kenari_master import kenari_strip
        return kenari_strip(loc["strip"]).crop((x,0,x+VIEW,1080)).resize(size,Image.Resampling.BILINEAR)
    base=0 if loc["strip"]=="west" else location("hospital","west")["width"]
    from drama_master_props import animate_drip
    crop=hospital_master_plate().crop((base+x,0,base+x+VIEW,1080))
    return animate_drip(crop,loc["strip"],x,time).resize(size,Image.Resampling.BILINEAR)
