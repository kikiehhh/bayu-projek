"""Apply master-location hooks without replacing episode-specific renderer or QA."""
from pathlib import Path
import sys
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(".")
def edit(name, fn):
    p=base/name;s=p.read_text(encoding="utf-8");n=fn(s)
    compile(n,str(p),"exec");p.write_text(n,encoding="utf-8")
def patch(s,a,b):
    if s.count(a)!=1:raise RuntimeError("Master integration anchor mismatch: "+a[:100])
    return s.replace(a,b,1)
def producer(s):
    s=patch(s,'    import drama_auto_stage as ST\n','    import drama_auto_stage as ST\n    import drama_master_world as MW\n    MW.validate_episode(ep)\n')
    s=patch(s,'        scn["source_scene"] = si\n','        if sc.get("world"):\n            scn["world"]=MW.validate_scene(sc)\n        scn["source_scene"] = si\n')
    return s
def renderer(s):
    anchor='        if sc.get("arc_blackout"): S["arc_blackout"] = True'
    s=patch(s,anchor,'        if sc.get("world"):\n            from drama_master_world import validate_scene\n            S["world"]=validate_scene(sc)\n'+anchor)
    anchor='    rail = S.get("rail_camera")'
    s=patch(s,anchor,'    if S.get("world"):\n        from drama_master_world import is_strip\n        if is_strip(S["world"]):\n            return (960.,540.,1.), (1.,0.,0.,0.), True\n'+anchor)
    # Only the normal scene entry point. Never replace title/ride/outro code.
    start=s.index('def render_scene(t, S, info=None):')
    pre,body=s[:start],s[start:]
    if '        fr = bg_view(S["bg"], cx, cy, z)' in body:
        # Bayu side_hall branch stays first, so approved current render is unchanged.
        a='    else:\n        fr = bg_view(S["bg"], cx, cy, z)'
        b='    elif S.get("world") and __import__("drama_master_world").is_strip(S["world"]):\n        import drama_master_world as MW\n        fr=MW.view(S["world"],MW.camera_offset(S["world"],S,t,actor_x),(W,H))\n    else:\n        fr = bg_view(S["bg"], cx, cy, z)'
    else:
        a='    fr = bg_view(S["bg"], cx, cy, z)'
        b='    if S.get("world") and __import__("drama_master_world").is_strip(S["world"]):\n        import drama_master_world as MW\n        fr=MW.view(S["world"],MW.camera_offset(S["world"],S,t,actor_x),(W,H))\n    else:\n        fr = bg_view(S["bg"], cx, cy, z)'
    # render_scene segment only, not later functions
    end=body.index('\ndef ',5) if '\ndef ' in body[5:] else len(body)
    segment,rest=body[:end],body[end:]
    return pre+patch(segment,a,b)+rest
def writer(s):
    s=patch(s,'    return system, user\n','    from drama_master_world import writer_rule\n    return system, user+"\\n"+writer_rule()\n')
    # Scope check to new authoring only; old published scripts still compile.
    start=s.index('def validate(ep:'); pre,body=s[:start],s[start:]
    body=patch(body,'    errs = []\n','    errs = []\n    try:\n        from drama_master_world import validate_episode\n        validate_episode(ep,require_master=True)\n    except ValueError as exc:\n        errs.append(str(exc))\n')
    return pre+body
for name,fn in [('drama_auto_produce.py',producer),('drama_yt.py',renderer),('drama_auto_writer.py',writer)]:edit(name,fn)
