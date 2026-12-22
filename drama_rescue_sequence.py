"""Udin's shared rescue sequence. Explicit states and a same-room shoe close-up.

The close-up is a physical action insert between dialogue, not an object that
teleports onto the rig. Eye state and footwear state are evaluated at frame time.
"""
from math import sin, pi
from PIL import Image, ImageDraw, ImageChops, ImageFilter

WAKE = "rescue_wake"
WEAR = "rescue_shoe_wear"
FX = frozenset((WAKE, WEAR))

def effect(scene, kind):
    return next((f for f in scene.get("fx", ()) if f["kind"] == kind), None)

def progress(f, t):
    return max(0.0, min(1.0, (t-f["t0"])/max(.01,f["t1"]-f["t0"])))

def smooth(t):
    t=max(0.,min(1.,t))
    return t*t*(3-2*t)

def footwear_recovered(scene, t):
    f=effect(scene, WEAR)
    return bool(f and t >= f["t1"])

def loose_visible(scene,t):
    """One prop follows the wearer; no second shoe during opening or after pickup."""
    f=effect(scene, WEAR)
    return bool(scene.get("rescue_shoe_outside") and (not f or t < f["t0"]))

def opening_hand(scene,cid,t,st,actor_x,actor_y,k):
    """Nicol grasps the same moving door handle, releases after a visible push.
    Right arm tracks the actual hinge geometry until the reachable release.
    """
    if cid!="nicol" or not scene.get("rescue_reveal_udin"):return
    f=effect(scene,"rescue_locker")
    if not f or not f["t0"]-.22<=t<f["t1"]:return
    p=progress(f,t); u=smooth(min(.32,p))
    l,r=1292.,1548.  # LOCK_X +/-128, same as drama_rescue_art
    end=l+14+(r-l-28)*u*1.37
    hx=end+(r-14-end)*.15;hy=330+297
    weight=smooth((t-f["t0"]+.22)/.22)*(1-smooth((p-.32)/.34))
    hands=st["hands"]; local=((hx-actor_x)/k,(hy-actor_y)/k)
    st["hands"]=((hands[0][0]*(1-weight)+local[0]*weight,
                  hands[0][1]*(1-weight)+local[1]*weight),hands[1])
    st["arm_front"]=(True,st["arm_front"][1]);st["arm_free"]=(False,st["arm_free"][1])
    st["hand_kind"]=("fist",st["hand_kind"][1])

def actor_pose(scene,cid,t,st):
    if cid!="udin":
        return
    f=effect(scene,WAKE)
    if f and t < f["t1"]:
        p=progress(f,t)
        r=smooth((p-.22)/.70)
        st.update(pose="sit",blink=2 if r<.45 else 1 if r<.74 else 0,
                  expr="worried" if r>=.45 else "normal",mouth=0,
                  lean=17*(1-r),tilt=18*(1-r),head_dy=8.8*(1-r),
                  hands=((13.,-29.),(-13.,-29.)),arm_free=(False,False),
                  arm_front=(True,True),hand_kind=("open","open"),prop=None)
    if footwear_recovered(scene,t):
        st.pop("missing_left_shoe",None)

def validate_scene(sc):
    """Fail closed if the authored recovery action is incomplete or misplaced."""
    effects=[]
    for group in [sc.get("intro") or [],sc.get("steps") or []]+[l.get(key) or [] for l in sc.get("lines",[]) for key in ("before","after")]:
        effects += [x for x in group if x.get("do")=="fx" and x.get("kind") in FX]
    if not effects: return
    assert sc.get("set")=="loker_rs_open" and sc.get("arc_blackout"), "Udin recovery only at dark open locker"
    assert set(sc.get("cast",[]))=={"nicol","iqbal","udin"}, "Udin recovery cast must match"
    assert sc.get("rescue_shoe_outside") is True and sc.get("udin_missing_left_shoe") is True, "Recovery must start with one loose left shoe and bare left foot"
    assert [x["kind"] for x in effects]==[WAKE,WEAR], "Recovery must contain wake then shoe wear exactly once"
    assert all(x.get("who")=="udin" and 1.5<=x.get("dur",0)<=6 for x in effects)
    assert effects[0].get("wait") is False and effects[1].get("wait",True), "Wake overlaps calling, wear finishes before speech"
    assert (sc.get("intro") or [])[0]["kind"]==WAKE, "Wake begins on the first frame"

def validate_episode(ep):
    worn=False
    for sc in ep.get("scenes",[]):
        if worn and (sc.get("udin_missing_left_shoe") or sc.get("rescue_shoe_outside")):
            raise ValueError("Shoe cannot disappear or duplicate after Udin wears it")
        validate_scene(sc)
        if sc.get("rescue_recovery"):
            if worn: raise ValueError("Duplicate recovery")
            worn=True

def draw_udin_inside(frame, cam, bounds):
    """The actual Udin rig, slumped inside the locker, clipped to its cavity.
    Call BEFORE drawing the moving door: panel naturally occludes him until open.
    He wears his right shoe only. No transparent ghost or duplicate body.
    """
    from drama_rig import draw_character
    cx,cy,z=cam
    w,h=frame.size
    x0,y0,x1,y1=bounds
    def pt(x,y): return ((x-cx)*z+w/2,(y-cy)*z+h/2)
    layer=Image.new("RGBA",frame.size)
    fx,fy=pt(1420,875)
    # Slightly reduced scale only for the physical back of the locker.
    st=dict(pose="sit",expr="normal",blink=2,mouth=0,lean=15,tilt=18,
            head_dy=8,hands=((13.,-29.),(-13.,-29.)),
            arm_free=(False,False),arm_front=(True,True),
            hand_kind=("open","open"),prop=None,missing_left_shoe=True)
    draw_character(layer,"udin",round(4.8*z,2),fx,fy,st)
    mask=Image.new("L",frame.size)
    ImageDraw.Draw(mask).rectangle([pt(x0,y0),pt(x1,y1)],fill=255)
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"),mask))
    frame.paste(layer,(0,0),layer)

def _shoe(d,x,y,color,trim,scale=1.0):
    def p(a,b): return (round(x+a*scale),round(y+b*scale))
    ink=(25,31,39)
    pts=[p(-96,-16),p(-88,-64),p(-51,-84),p(-10,-62),p(65,-24),p(94,-5),p(94,17),p(77,31),p(-89,26)]
    d.polygon(pts,fill=color,outline=ink,width=max(2,round(6*scale)))
    d.line([p(-88,18),p(84,21)],fill=tuple(int(v*.65) for v in color),width=max(3,round(13*scale)))
    d.line([p(-50,-58),p(4,-28)],fill=trim,width=max(2,round(9*scale)))

def closeup_frame(size, f, t, style):
    """A directed torch close-up of the seated feet on the same tiled floor.

    Physical continuity: right shoe stays put; loose left shoe initially lies
    beside the sock, hand grasps it, moves it onto the left foot and releases.
    The full-scene renderer resumes only after its footwear state changes.
    """
    p=progress(f,t); W,H=1920,1080
    im=Image.new("RGB",(W,H),(77,88,90))
    d=ImageDraw.Draw(im)
    d.rectangle((0,0,W,405),fill=(93,111,117))
    d.line((0,404,W,404),fill=(45,58,67),width=18)
    d.rectangle((0,420,W,H),fill=(132,146,145))
    for x in range(0,W,220):d.line((x,420,x,H),fill=(97,112,109),width=6)
    for y in range(420,H,124):d.line((0,y,W,y),fill=(97,112,109),width=6)
    # Same stool legs and gray seat as the wide locker shot, viewed from below.
    d.rounded_rectangle((590,7,1270,207),radius=25,fill=(125,140,143),outline=(25,31,39),width=12)
    for x in (640,1220):d.line((x,189,x,671),fill=(62,78,87),width=30)
    # Seated trouser legs: anatomical left is screen-right, no extra leg.
    ink=(25,31,39); pants=tuple(style["low_c"]); skin=tuple(style["skin"])
    d.polygon([(675,0),(879,0),(840,493),(808,673),(650,672),(680,453)],fill=pants,outline=ink,width=12)
    d.polygon([(943,0),(1147,0),(1120,502),(1101,673),(940,663),(957,448)],fill=pants,outline=ink,width=12)
    # Both feet anchored on the floor, right shoe never moves.
    right=(731,748); left=(1039,748); start=(1410,810)
    c=tuple(style["shoe"]); trim=tuple(style.get("shoe2",(240,240,236)))
    _shoe(d,*right,c,trim,1.0)
    # Sock rests in the exact footprint the shoe will cover.
    if p<.84:
        d.rounded_rectangle((976,628,1094,745),radius=35,fill=(231,234,237),outline=ink,width=7)
        d.rounded_rectangle((968,715,1124,782),radius=28,fill=(240,243,245),outline=ink,width=6)
        d.line((987,651,1081,651),fill=(132,162,177),width=8)
    else:
        # Sock cuff remains visible above the fitted shoe.
        d.rounded_rectangle((976,638,1094,708),radius=24,fill=(231,234,237),outline=ink,width=6)
    pull=smooth((p-.24)/.54)
    lift=sin(pi*pull)*73
    x=start[0]*(1-pull)+left[0]*pull
    y=start[1]*(1-pull)+left[1]*pull-lift
    _shoe(d,x,y,c,trim)
    # Bend the orange torso forward toward the shoe. The arms begin at
    # moving shoulders, not at the top edge; realistic reach without stretching.
    reach=smooth(p/.24)*(1-smooth((p-.80)/.20))
    bx=960+reach*(x-960)*.32
    by=170+reach*224
    # Shirt hem stays over thighs; shoulders move with the lean.
    # Upper body remains intentionally cropped, not a second character.
    d.polygon([(bx-240,-100),(bx+240,-100),(bx+212,by-30),
               (bx+155,by+58),(bx-165,by+58),(bx-220,by-17)],
              fill=tuple(style["top_c"]),outline=ink,width=10)
    d.line((bx-163,by+43,bx+152,by+43),fill=tuple(style.get("top_c2",style["top_c"])),width=10)
    for a,base in enumerate(((bx-170,by-18),(bx+170,by-18))):
        start_h=((bx-140,by+105),(bx+140,by+105))[a]
        contact=(x+(-61 if a==0 else 63),y-31)
        hx=start_h[0]*(1-reach)+contact[0]*reach
        hy=start_h[1]*(1-reach)+contact[1]*reach
        ex=base[0]+(hx-base[0])*.46+(-62 if a==0 else 62)
        ey=base[1]+(hy-base[1])*.44
        d.line((base[0],base[1],ex,ey,hx,hy),fill=ink,width=78,joint="curve")
        d.line((base[0],base[1],ex,ey,hx,hy),fill=skin,width=60,joint="curve")
        sx,sy=base
        d.line((sx,sy,sx+(ex-sx)*.30,sy+(ey-sy)*.30),fill=tuple(style["top_c"]),width=110)
        d.rounded_rectangle((hx-31,hy-24,hx+31,hy+25),radius=19,fill=skin,outline=ink,width=6)
    # Actual scene is blacked out; only the torch directed at the shoe and legs
    # reveals detail. Leave the perimeter at ten percent, not room lighting.
    mask=Image.new("L",(W,H),26); md=ImageDraw.Draw(mask)
    md.ellipse((160,-130,1810,1150),fill=236)
    mask=mask.filter(ImageFilter.GaussianBlur(130))
    im=ImageChops.multiply(im,Image.merge("RGB",(mask,mask,mask)))
    return im.resize(size,Image.Resampling.LANCZOS) if size!=(W,H) else im
