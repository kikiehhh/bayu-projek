"""Apply same torch directive at sprite and light, on both actual engines."""
from pathlib import Path
import sys
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(".")
def edit(path,old,new):
    p=base/path;s=p.read_text(encoding="utf-8")
    if new in s:return
    if s.count(old)!=1:raise RuntimeError(f"Unexpected {path} anchor {old[:90]}")
    s=s.replace(old,new,1);compile(s,str(p),"exec");p.write_text(s,encoding="utf-8")
edit("drama_yt.py",'        hx += (-1 if math.cos(theta)<0 else 1) * (15 if torch else 6) * zoom','''        from drama_finale_torch import directive
        master_torch=directive(S,cue["target"],t,actor_x,current_speaker) if torch else None
        if master_torch:theta=master_torch[0]
        hx += (-1 if math.cos(theta)<0 else 1) * (15 if torch else 6) * zoom''')
edit("drama_yt.py",'        reach = (2240 if long_torch else (1570 if torch else 780)) * zoom','''        if master_torch:spread=master_torch[1]
        reach = (2240 if long_torch else (1570 if torch else 780)) * zoom''')
edit("drama_yt.py",'        for _door in (f for f in S["fx"] if f["kind"]=="inspection_door"):', '''        if (S.get("outage_lights") or {}).get(ident)=="torch":
            from drama_finale_torch import directive
            master_torch=directive(S,ident,t,actor_x,current_speaker)
            if master_torch:
                angle=master_torch[0]
                left=math.cos(angle)<0
                st["prop"]="senter_left" if left else "senter"
                st["hands"]=((-15.,-52.) if left else R.GESTURES["point_r"][0],st["hands"][1])
                st["arm_front"]=(True,False)
                st["arm_free"]=(False,st["arm_free"][1])
                st["senter_angle_deg"]=-math.degrees(angle)
        for _door in (f for f in S["fx"] if f["kind"]=="inspection_door"):''')
# Pinned Nicol already supports this override; Bayu legacy defaults unchanged.
p=base/"drama_rig.py";s=p.read_text()
if 'st.get("senter_angle_deg",180 if prop=="senter_left" else 0)' not in s:
 edit("drama_rig.py",'_paste_rot(frame, p[0], p[1], 180 if prop=="senter_left" else 0, S(hx, hy - 0.8))','_paste_rot(frame, p[0], p[1], st.get("senter_angle_deg",180 if prop=="senter_left" else 0), S(hx, hy - 0.8))')
