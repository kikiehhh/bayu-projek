"""Extend tested master group staging for the two *return* routes only."""
from pathlib import Path
import sys
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(".")
def edit(path,old,new):
    p=base/path;s=p.read_text(encoding="utf-8")
    if new in s:return
    if s.count(old)!=1:raise RuntimeError(f"Unexpected {path} anchor {old[:90]}")
    s=s.replace(old,new,1);compile(s,str(p),"exec");p.write_text(s,encoding="utf-8")

edit("drama_auto_stage.py",'''            if name=="master_group_east":
                if not CUR_MASTER[0] or CUR_MASTER[0].get("location")!="east":raise ValueError("East walk needs east master")
                members=st.get("with") or []''','''            if name in ("master_group_east","master_group_lobby_west","master_group_lobby_east"):
                loc,sign={"master_group_east":("east",1),"master_group_lobby_west":("west",1),"master_group_lobby_east":("east",-1)}[name]
                if not CUR_MASTER[0] or CUR_MASTER[0].get("location")!=loc or CUR_MASTER[0].get("map")!="hospital":
                    raise ValueError("Group walk needs its fixed hospital master")
                d["group_shift"]=350*sign
                members=st.get("with") or []''')
edit("drama_auto_stage.py",'''            if any(current[c]+350>1770 for c in group):raise ValueError("East walk outside frame")''','''            shift=st.get("group_shift",350)
            if any(not 150<=current[c]+shift<=1770 for c in group):raise ValueError("Master group walk outside frame")''')
edit("drama_auto_stage.py",'("walk",c,current[c]+350,dur,False)','("walk",c,current[c]+shift,dur,False)')
edit("drama_auto_stage.py",'            for c in group:current[c]+=350','            for c in group:current[c]+=shift')
# Escort is exact four-person rescue group, not a general cast exception.
edit("drama_satpam.py",'    if "rescue_quartet" not in sc:\n        return False','''    if sc.get("rescue_escort") is True:
        cast=sc.get("cast") or []
        world=sc.get("world") or {}
        poses=sc.get("pos") or {}
        lines=sc.get("lines") or []
        steps=list(sc.get("intro") or [])+list(sc.get("steps") or [])
        for line in lines:
            steps.extend(line.get("before") or [])
            steps.extend(line.get("after") or [])
        if (cast!=["nicol","udin","iqbal","ara_hantu"] or world.get("map")!="hospital"
                or world.get("location")!="east" or sc.get("set")!="rs_lorong"
                or sc.get("arc_blackout") is not True or sc.get("review_wide_camera") is not True
                or sc.get("outage_lights")!={"iqbal":"torch"} or sc.get("rescue_shoe_outside") or sc.get("udin_missing_left_shoe")
                or set(poses)!=set(cast) or any(not isinstance(poses[c],(int,float)) for c in cast)
                or not all(150<=poses[c]<=1770 for c in cast)
                or any(poses[b]-poses[a]<330 for a,b in zip(cast,cast[1:]))
                or any(l.get("who") not in cast or l.get("enter") or l.get("exit") for l in lines)
                or any(x.get("do") in ("run","board","ghost") for x in steps if isinstance(x,dict))):
            raise ValueError("Master east escort requires the exact rescued four, shoes complete, one torch and safe ordered slots")
        return True
    if "rescue_quartet" not in sc:
        return False''')
# Silent master group shots go through sanitize twice; carry their authored
# members through both passes, and bind the master before the first pass.
edit("drama_auto_stage.py",'                d["group_east"]=list(dict.fromkeys(members))','                d["group_east"]=list(dict.fromkeys(members))\n                d["with"]=d["group_east"]')
edit("drama_auto_produce.py",'    for si, sc in enumerate(ep["scenes"]):\n','    for si, sc in enumerate(ep["scenes"]):\n        ST.CUR_MASTER[0]=sc.get("world")\n')
# An authored fixed-position master continuation is not a generic silent
# character entrance. Keep its real steps and avoid injecting bumper cards.
# Existing unbound silent scenes retain the legacy preparation.
p=base/"drama_auto_produce.py";s=p.read_text(encoding="utf-8")
old='        if silent and not tracked_group and not panic_hard_cut'
new='        master_cont=bool(sc.get("world") and sc.get("run_continuation") and isinstance(sc.get("pos"),dict))\n        if silent and not master_cont and not tracked_group and not panic_hard_cut'
if new not in s:
 if s.count(old)!=1:raise RuntimeError("No exact silent master anchor")
 s=s.replace(old,new,1)
 old='                    if st.get("do") == "walk":\n                        entering.add(w)'
 new='                    if st.get("do") == "walk" and not (master_cont and str(st.get("to","")).startswith("master_group_")):\n                        entering.add(w)'
 if s.count(old)!=1:raise RuntimeError("No exact entering anchor")
 s=s.replace(old,new,1);compile(s,str(p),"exec");p.write_text(s,encoding="utf-8")
# Pinned Nicol historically reset only separate camera beats, while Bayu also
# reset per-line cameras. The exact shared wide master shot needs both.
edit("drama_auto_produce.py",'        scn = dict(bg=sc["set"], grade=grade, music=music, actors=actors, beats=beats)','''        if sc.get("world") and sc.get("review_wide_camera"):
            beats=[("cam","wide") if b[0]=="cam" else (b[0],b[1],b[2],dict(b[3],cam="wide")) if b[0]=="say" else b for b in beats]
        scn = dict(bg=sc["set"], grade=grade, music=music, actors=actors, beats=beats)''')
# Same production preflight continuity check already installed in Nicol.
# Apply to Bayu if its checked-out engine predates that hook.
p=base/"tools/drama_visual_preflight.py";s=p.read_text(encoding="utf-8")
if "master_previous=None" not in s:
    edit("tools/drama_visual_preflight.py",'        preceding=None\n        for S in compiled["scenes"]:', '        preceding=None\n        master_previous=None\n        from drama_master_world import is_strip,camera_offset\n        for S in compiled["scenes"]:')
    edit("tools/drama_visual_preflight.py",'            else:preceding=None\n            times=', '''            else:preceding=None
            world=S.get("world")
            if is_strip(world):
                key=(world["map"],world["location"])
                start={c:Y.actor_x(S,c,t0)+camera_offset(world,S,t0,Y.actor_x) for c in S["actors"]}
                finish={c:Y.actor_x(S,c,t1-.001)+camera_offset(world,S,t1-.001,Y.actor_x) for c in S["actors"]}
                if master_previous and master_previous[0]==key and start:
                    for c in set(start)&set(master_previous[1]):
                        if abs(start[c]-master_previous[1][c])>2:
                            raise RuntimeError(f"scene {idx}: master world continuity {c} jumped from {master_previous[1][c]:.1f} to {start[c]:.1f}")
                if start:master_previous=(key,finish)
                elif master_previous and master_previous[0]!=key:master_previous=None
            else:master_previous=None
            times=''')
