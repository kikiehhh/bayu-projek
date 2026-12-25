"""Flat master-hall door opening; geometry and hand share the same knob calculation."""
from __future__ import annotations
import math
from PIL import ImageDraw
import drama_master_world as MW

PREFIX="master:"
def bound(f):
    return str((f.get("p") or {}).get("label","")).startswith(PREFIX)
def door_spec(world, label):
    if not MW.is_strip(world) or not str(label).startswith(PREFIX):
        raise ValueError("Master door requires the named master strip")
    named=label[len(PREFIX):]
    doors=[d for d in MW.location(world["map"],world["location"]).get("doors",[]) if d["to"]==named]
    if len(doors)!=1: raise ValueError(f"Master door {named}: not uniquely present on {world['location']}")
    return doors[0]
def smooth(u):
    u=max(0.,min(1.,u));return u*u*(3-2*u)
def opening(f,t):
    u=(t-f["t0"])/(f["t1"]-f["t0"])
    # Reach first, open, hold physically. The aperture remains open until the cut to the room.
    return smooth((u-.22)/.43)
def geometry(S,f,t,actor_x):
    world=S["world"]
    q=opening(f,t)
    x=door_spec(world,f["p"]["label"])["x"]-MW.camera_offset(world,S,t,actor_x)
    leafw=204*math.cos(1.2*q)
    return x,leafw,q,(x+184*math.cos(1.2*q),534.)
def draw(frame,S,f,t,actor_x):
    if t<f["t0"]:return
    x,w,q,_=geometry(S,f,t,actor_x)
    if q <= 0:return  # exact closed master plate is already underneath
    d=ImageDraw.Draw(frame)
    # unchanged jamb, top/bottom, wall label. Only leaf and exposed room change.
    d.rectangle((x,294,x+204,758),fill="#253332",outline="#25282a",width=4)
    d.polygon([(x+2,755),(x+202,755),(x+202,657),(x+w+8,625)],fill="#68756f")
    for y in (365,414,462):
        d.line((x+w+6,y,x+195,y),fill="#52605e",width=3)
    d.polygon([(x,294),(x+w,294+18*q),(x+w,758-15*q),(x,758)],fill="#66747a",outline="#25282a",width=4)
    d.polygon([(x+w*.294,334),(x+w*.696,334+8*q),(x+w*.696,413),(x+w*.294,413)],fill="#26383e",outline="#25282a")
    hx=x+w*(184/204)
    d.rectangle((hx-9,529,hx+9,539),fill="#ad8741",outline="#312c20",width=2)

def pose(st,S,ident,f,t,actor_x,feet_x,feet_y,k):
    """Right hand directly reaches the fixed master hinge-relative grip, no prop or limb added."""
    if ident!=f.get("target") or not f["t0"]<=t<f["t1"]:return st
    u=(t-f["t0"])/(f["t1"]-f["t0"])
    _,_,q,(hx,hy)=geometry(S,f,t,actor_x)
    reach=smooth(u/.18)*smooth((1-u)/.16)
    st=dict(st,tilt=0.,head_dy=0.,lean=0.,bob=0.,sway=0.)
    if S.get("horror_v8_visuals") and (S.get("world") or {}).get("location")=="west_chase" and ident=="iqbal":
        # Iqbal stands right of the actual star-marked door: the left hand
        # reaches across the short gap, his right hand retains the torch.
        old=st["hands"][1];target=((hx-feet_x)/k,(hy-feet_y)/k)
        st["hands"]=(st["hands"][0],(old[0]+(target[0]-old[0])*reach,old[1]+(target[1]-old[1])*reach))
        st["arm_front"]=(True,True);st["arm_free"]=(False,False)
        st["hand_kind"]=(st.get("hand_kind",("fist","fist"))[0],"fist")
        st["elbow_w"]=(None,-1.)
        return st
    st["prop"]=None
    old=st["hands"][0]
    target=((hx-feet_x)/k,(hy-feet_y)/k)
    st["hands"]=((old[0]+(target[0]-old[0])*reach,old[1]+(target[1]-old[1])*reach),st["hands"][1])
    st["arm_front"]=(True,False)
    st["arm_free"]=(False,True)
    st["hand_kind"]=("fist",st.get("hand_kind",("fist","fist"))[1])
    st["elbow_w"]=(1.,None)
    return st

def walk_target(world, name):
    """The named handle approach is always relative to the specific door and fixed camera."""
    if not str(name).startswith("master_door_"):return None
    label=PREFIX+name[len("master_door_"):]
    if not world or "end_offset" in world:raise ValueError("Master door staging needs a fixed camera")
    return float(door_spec(world,label)["x"]-world["offset"]-20)
