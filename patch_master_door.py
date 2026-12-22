"""Only the named master door branch; old shots stay unchanged."""
from pathlib import Path
import sys
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(".")
def patch(path,old,new):
    p=base/path;s=p.read_text(encoding="utf-8")
    if new in s:return
    if s.count(old)!=1:raise RuntimeError(f"Unexpected {path} anchor {old[:80]}")
    s=s.replace(old,new,1);compile(s,str(p),"exec");p.write_text(s,encoding="utf-8")
patch("drama_auto_stage.py",'CUR_SET = [None]','CUR_SET = [None]\nCUR_MASTER = [None]')
patch("drama_auto_stage.py",'    sx_ = SET_X.get(CUR_SET[0], {})','    from drama_master_door import walk_target\n    named=walk_target(CUR_MASTER[0],to)\n    if named is not None:return named\n    sx_ = SET_X.get(CUR_SET[0], {})')
patch("drama_auto_stage.py",'            d["to"] = st.get("to") if st.get("to") in POS_NAMES else "center"','''            name=st.get("to")
            if name=="master_group_east":
                if not CUR_MASTER[0] or CUR_MASTER[0].get("location")!="east":raise ValueError("East walk needs east master")
                members=st.get("with") or []
                if not isinstance(members,list) or any(c not in valid_ids or c==who for c in members):
                    raise ValueError("Invalid east walk group")
                d["group_east"]=list(dict.fromkeys(members))
                d["to"]=name
            elif isinstance(name,str) and name.startswith("master_door_"):
                from drama_master_door import walk_target
                walk_target(CUR_MASTER[0],name)
                d["to"]=name
            else:d["to"] = name if name in POS_NAMES else "center"''')
patch("drama_auto_produce.py",'        ST.CUR_SET[0] = sc["set"]','        ST.CUR_SET[0] = sc["set"]\n        ST.CUR_MASTER[0] = sc.get("world")')
anchor='        for door in (f for f in S["fx"] if f["kind"] == "inspection_door"):\n'
patch("drama_yt.py",anchor,anchor+'            from drama_master_door import bound,draw\n            if bound(door):\n                draw(frame,S,door,t,actor_x)\n                continue\n')
# Follow the same geometry for Nicol’s actual right hand, before drawing the existing character.
anchor='        if powerless and (ident in GHOST_IDS or ident.startswith(("hantu_", "pocong", "sundel", "tuyul", "kuntilanak"))):'
patch("drama_yt.py",anchor,'''        for _door in (f for f in S["fx"] if f["kind"]=="inspection_door"):
            from drama_master_door import bound,pose
            if bound(_door) and _door.get("target")==ident and _door["t0"]<=t<_door["t1"]:
                k=PPU*z*R.CAST[ident]["height"]*actor_scale(S,ident,t)
                st=pose(st,S,ident,_door,t,actor_x,sx,sy,k)
'''+anchor)
# A parallel walk is authored as a regular walk with this single explicit target.

patch("drama_auto_stage.py",'        if do == "walk" and who in pos:\n            x = resolve_x(st["to"], pos, who, occ)','''        if do == "walk" and who in pos and "group_east" in st:
            current=occ if occ is not None else dict(pos)
            group=[who]+st["group_east"]
            if any(c not in current for c in group):raise ValueError("Off-screen actor in east walk")
            if any(current[c]+350>1770 for c in group):raise ValueError("East walk outside frame")
            if any(abs(current[c]-current[a])<MIN_GAP for j,c in enumerate(group) for a in group[j+1:]):
                raise ValueError("East group overlaps")
            beats.append(("cam","wide"))
            for c in group:
                beats.extend([("set",c,dict(expr=emo)),("walk",c,current[c]+350,dur,False)])
            beats.append(("wait",dur))
            for c in group:current[c]+=350
            i+=1
            continue
        if do == "walk" and who in pos:
            x = resolve_x(st["to"], pos, who, occ)''')
patch("drama_auto_stage.py",'            beats.append(("fx", st["kind"], who, dur, p))\n            if st.get("sfx"):', '''            beats.append(("fx", st["kind"], who, dur, p))
            if st["kind"]=="inspection_door" and str(p.get("label","")).startswith("master:"):
                if st.get("wait") is False:raise ValueError("Master door action cannot skip wait")
                if st.get("sfx"):
                    beats.extend([("wait",dur*.22),("sfx",st["sfx"]),("wait",dur*.78)])
                else:beats.append(("wait",dur))
                i+=1
                continue
            if st.get("sfx"):''')

patch("tools/drama_visual_preflight.py",'                frames.append((idx,t-t0,frame.resize((320,180))))','''                from drama_master_door import bound,geometry
                for fx in S["fx"]:
                    if fx["kind"]=="inspection_door" and bound(fx) and fx["t0"]<=t<fx["t1"]:
                        u=(t-fx["t0"])/(fx["t1"]-fx["t0"])
                        if .20<=u<=.82:
                            target=geometry(S,fx,t,Y.actor_x)[3]
                            dist=math.dist(seen[fx["target"]]["hand_r"],target)
                            if dist>40:raise RuntimeError(f"scene {idx}: master door free hand misses knob {dist:.1f}px")
                            contact.append(round(dist,1))
                frames.append((idx,t-t0,frame.resize((320,180))))''')
