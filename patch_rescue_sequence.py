"""Idempotent narrow integration for Bayu engine and Nicol's pinned overlay."""
from pathlib import Path
import sys
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(".")
def edit(name, changes):
    p=root/name
    src=p.read_text(encoding="utf-8")
    for old,new in changes:
        if new in src:continue
        if src.count(old)!=1:raise RuntimeError(f"Unexpected source in {name}: {old[:80]}")
        src=src.replace(old,new,1)
    compile(src,str(p),"exec")
    p.write_text(src,encoding="utf-8")

edit("drama_auto_stage.py", [
('MIN_GAP = 330.0', 'from drama_rescue_sequence import FX as RESCUE_SEQUENCE_FX\nFX_OK.update(RESCUE_SEQUENCE_FX)\nMIN_GAP = 330.0'),
])
edit("drama_auto_produce.py", [
('    import drama_auto_stage as ST\n', '    import drama_auto_stage as ST\n    from drama_rescue_sequence import validate_episode as validate_rescue_episode\n    validate_rescue_episode(ep)\n'),
('sc["set"]!="loker_rs":','sc["set"] not in ("loker_rs","loker_rs_open"):'),
('                    raise ValueError("Loose left shoe is only allowed beside the closed locker")','                    raise ValueError("Loose left shoe is only allowed beside the rescue locker")'),
('        for key in ("rescue_shoe_outside","udin_missing_left_shoe"):\n', '''        if sc.get("rescue_reveal_udin"):
            if sc.get("set")!="loker_rs" or not sc.get("rescue_shoe_outside"):
                raise ValueError("Udin reveal requires the closed rescue locker")
            scn["rescue_reveal_udin"]=True
        if sc.get("rescue_recovery"):
            # Correct placement on the existing stool, facing camera. Persist flags.
            if "udin" not in actors or sc.get("set")!="loker_rs_open":
                raise ValueError("Invalid recovery staging")
            actors["udin"].update(x=1071.0,y=906.0,pose="sit",gesture="idle",prop=None)
            scn["beats"]=[("cam","wide") if b[0]=="cam" else (b[0],b[1],b[2],dict(b[3],cam="wide")) if b[0]=="say" else b for b in scn["beats"]]
            scn["rescue_recovery"]=True
        for key in ("rescue_shoe_outside","udin_missing_left_shoe"):
'''),
])
edit("drama_yt.py", [
('sc["bg"] != "loker_rs":','sc["bg"] not in ("loker_rs","loker_rs_open"):'),
('            raise ValueError("Loose left shoe is only allowed beside the closed locker")','            raise ValueError("Loose left shoe is only allowed beside the rescue locker")'),
('        t = S["t1"]\n        scenes.append(S)\n    for a, b in zip(scenes, scenes[1:]):','''        if sc.get("rescue_recovery"):
            from drama_rescue_sequence import effect, WAKE, WEAR
            wake,wear=effect(S,WAKE),effect(S,WEAR)
            if not (wake and wear and wake["t1"]<=wear["t0"]<wear["t1"]<=S["t1"]):
                raise ValueError("Recovery effects missing or invalid order in compiled scene")
            # The next scene starts with both shoes; same-scene state is frame-timed.
            udin_missing_left_shoe=False
        t = S["t1"]
        scenes.append(S)
    for a, b in zip(scenes, scenes[1:]):'''),
('        if sc.get("arc_blackout"): S["arc_blackout"] = True', '        if sc.get("rescue_reveal_udin"): S["rescue_reveal_udin"]=True\n        if sc.get("arc_blackout"): S["arc_blackout"] = True'),
('    return st, x\n\n\ndef draw_prop_world','    from drama_rescue_sequence import actor_pose as rescue_actor_pose\n    rescue_actor_pose(S,cid,t,st)\n    from drama_rescue_sequence import opening_hand\n    opening_hand(S,cid,t,st,x,actor_y(S,cid,t),PPU*R.CAST[cid]["height"]*actor_scale(S,cid,t))\n    return st, x\n\n\ndef draw_prop_world'),
('def render_scene(t, S, info=None):\n','''def render_scene(t, S, info=None):
    from drama_rescue_sequence import effect, WEAR, closeup_frame
    wear=effect(S,WEAR)
    if wear and wear["t0"]<=t<wear["t1"]:
        fr=closeup_frame((W,H),wear,t,R.CAST["udin"])
        draw_logo(fr)
        draw_subs(fr,S,t)
        if info is not None: info["fast"]=False
        return fr
'''),
])
edit("drama_rescue_art.py",[
('    # Hinge stays at right jamb. After the swing is open, interior remains visibly EMPTY.', '    # Udin is physically inside this one authored reveal, behind the moving door.\n    if scene.get("rescue_reveal_udin"):\n        from drama_rescue_sequence import draw_udin_inside\n        draw_udin_inside(frame,cam,(l+14,top+22,r-13,bot-14))\n    # Hinge stays at right jamb. The locker is empty only after the recovery cut.'),

('    if scene.get("rescue_shoe_outside") and opened < .05:', '    from drama_rescue_sequence import loose_visible\n    if loose_visible(scene,t):'),
])
