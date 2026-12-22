"""Master east torch checks and the exact stationary four-person reunion gate."""
from pathlib import Path
import sys
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(".")
def edit(path,old,new):
    p=base/path;s=p.read_text(encoding="utf-8")
    if new in s:return
    if s.count(old)!=1:raise RuntimeError(f"Unexpected {path} anchor {old[:85]}")
    s=s.replace(old,new,1);compile(s,str(p),"exec");p.write_text(s,encoding="utf-8")

edit("drama_satpam.py",'    if "rescue_quartet" not in sc:\n        return False','''    # The authored west/east reunion is a static four-person frame at the
    # shared mortuary locker. Require the exact existing continuity flags,
    # fixed default slots and all four real actors; no general cast increase.
    match=sc.get("reunion_match")
    if (sc.get("set")=="loker_rs" and sc.get("world")=={"map":"hospital","location":"morgue_store"}
            and isinstance(match,dict) and match.get("landmark")=="bintang" and match.get("floor")==2):
        cast=sc.get("cast") or []
        lines=sc.get("lines") or []
        steps=list(sc.get("intro") or [])+list(sc.get("steps") or [])
        for line in lines:
            steps.extend(line.get("before") or [])
            steps.extend(line.get("after") or [])
        if (cast!=["bayu","suzuki","iqbal","nicol"] or sc.get("arc_blackout") is not True
                or sc.get("review_wide_camera") is not True or sc.get("rescue_shoe_outside") is not True
                or sc.get("outage_lights")!={"iqbal":"torch","suzuki":"torch","bayu":"phone"}
                or sc.get("pos") or sc.get("rail_camera") or sc.get("ride")
                or not lines or any(l.get("who") not in RESCUE_QUARTET or l.get("enter") or l.get("exit") for l in lines)
                or any(x.get("do") in ("walk","run","board","ghost") for x in steps if isinstance(x,dict))):
            raise ValueError("Master locker reunion requires the four original stationary slots and one loose shoe")
        return True
    if "rescue_quartet" not in sc:
        return False''')

edit("drama_yt.py",'def _arc_torch_left(S,cid):\n','''def _arc_torch_left(S,cid,t=None):
    # World east is always ahead (screen right), even when a re-framed
    # character's screen X happens to exceed 1230. Check Ara behind the
    # group when she speaks, or briefly midway through a synchronized walk.
    w=S.get("world") or {}
    if w.get("map")=="hospital" and w.get("location")=="east" and cid=="iqbal":
        if t is None or "ara_hantu" not in S.get("actors",{}):return False
        if current_speaker(S,t)=="ara_hantu":return True
        for a,b,x0,x1 in S.get("walks",{}).get(cid,()):
            if x1>x0 and a+.34*(b-a)<=t<a+.66*(b-a):return True
        return False
''')
edit("drama_yt.py",'_arc_torch_left(S,cue["target"]):','_arc_torch_left(S,cue["target"],t):')
edit("drama_yt.py",'_arc_torch_left(S,ident):','_arc_torch_left(S,ident,t):')

# Same Ara rig and doll: only a uniform actor scale. At equal floor/scale,
# 0.45 of the original 417px blackout sprite is ~188px (adult pant waist).
edit("drama_auto_produce.py",'        for key in ("rescue_shoe_outside","udin_missing_left_shoe"):\n','''        if "ara_hantu" in actors and (ep.get("arc") or {}).get("id")=="arc_selamatkan_udin":
            actor=actors["ara_hantu"]
            actor["scale"]=float(actor.get("scale") or 1.0)*.45
        for key in ("rescue_shoe_outside","udin_missing_left_shoe"):
''')
# Aim physical torch down at the waist-height child, not across her forehead.
# Use the same pitch in the torch sprite and beam, no extra illumination.
edit("drama_yt.py",'        if S.get("arc_blackout") and torch and _arc_torch_left(S,cue["target"],t):\n            theta=math.pi-theta','''        if S.get("arc_blackout") and torch and _arc_torch_left(S,cue["target"],t):
            master_world=S.get("world") or {}
            if master_world.get("map")=="hospital" and master_world.get("location")=="east" and cue["target"]=="iqbal":
                theta=math.pi-.62
            else:theta=math.pi-theta''')
edit("drama_yt.py",'                if _arc_torch_left(S,ident,t):\n                    st["prop"]="senter_left"','''                if _arc_torch_left(S,ident,t):
                    st["prop"]="senter_left"
                    w=S.get("world") or {}
                    if w.get("map")=="hospital" and w.get("location")=="east" and ident=="iqbal":
                        st["senter_angle_deg"]=180+math.degrees(.62)''')
edit("drama_rig.py",'_paste_rot(frame, p[0], p[1], 180 if prop=="senter_left" else 0, S(hx, hy - 0.8))','_paste_rot(frame, p[0], p[1], st.get("senter_angle_deg",180 if prop=="senter_left" else 0), S(hx, hy - 0.8))')
# The solitary authored Sundel apparition is viewed by the same flashlight.
# Lift the physical lamp/beam so the face, not only the dress, is visible.
edit("drama_yt.py",'def _arc_torch_left(S,cid,t=None):','''def _east_sundel_reveal(S,cid,t):
    world=S.get("world") or {}
    return (world.get("map")=="hospital" and world.get("location")=="east" and cid=="iqbal"
            and any(f["kind"]=="ghost" and (f.get("p") or {}).get("variant")=="sundel_bolong_merah"
                    and f["t0"]<=t<f["t1"] for f in S.get("fx",[])))


def _arc_torch_left(S,cid,t=None):''')
edit("drama_yt.py",'        hx += (-1 if math.cos(theta)<0 else 1) * (15 if torch else 6) * zoom','''        sundel_reveal=torch and _east_sundel_reveal(S,cue["target"],t)
        if sundel_reveal:theta=-.24
        hx += (-1 if math.cos(theta)<0 else 1) * (15 if torch else 6) * zoom''')
edit("drama_yt.py",'        reach = (2240 if long_torch else (1570 if torch else 780)) * zoom','''        if sundel_reveal:spread=.66
        reach = (2240 if long_torch else (1570 if torch else 780)) * zoom''')
edit("drama_yt.py",'        for _door in (f for f in S["fx"] if f["kind"]=="inspection_door"):', '''        if (S.get("outage_lights") or {}).get(ident)=="torch" and _east_sundel_reveal(S,ident,t):
            st["senter_angle_deg"]=math.degrees(.24)
        for _door in (f for f in S["fx"] if f["kind"]=="inspection_door"):''')
