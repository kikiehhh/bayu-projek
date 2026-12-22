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
    if wing not in ("west","east","stock","fork"):raise ValueError("Unknown hospital wing")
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

def view(w,offset,size=(1920,1080),time=None):
    loc=location(w["map"],w["location"])
    x=int(round(offset))
    if not loc.get("strip") or not 0<=x<=loc["width"]-VIEW:raise ValueError("Invalid side master camera")
    if loc["strip"]=="west":
        from drama_side_hall import view as west_view,tray,TRAY_WORLD_X
        crop=west_view(x,1920,1080,time=time)
        tx=TRAY_WORLD_X-x
        if -125<tx<VIEW+125:tray(crop,tx)
        return crop.resize(size,Image.Resampling.BILINEAR)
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
