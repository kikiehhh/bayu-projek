"""Narrow, idempotent integration; only hospital art and optional animated water."""
from pathlib import Path
import sys

root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(".")
def edit(name,a,b):
    p=root/name; s=p.read_text(encoding="utf8")
    if b in s:return
    if s.count(a)!=1:raise RuntimeError(f"Expected one anchor in {name}: {a}")
    s=s.replace(a,b,1);compile(s,str(p),"exec");p.write_text(s,encoding="utf8")
# No change to door drawings or their coordinates.
edit("drama_master_world.py",'    return im\n\n@lru_cache(maxsize=1)\ndef hospital_master_plate',
     '    from drama_master_props import dress\n    dress(im,wing,W,loc["doors"])\n    return im\n\n@lru_cache(maxsize=1)\ndef hospital_master_plate')
edit("drama_master_world.py",'def view(w,offset,size=(1920,1080)):','def view(w,offset,size=(1920,1080),time=None):')
# Animate local crop before resizing; unknown non-hospital master strips untouched.
edit("drama_master_world.py",'        return hospital_strip("stock").crop((x,0,x+VIEW,1080)).resize(size,Image.Resampling.BILINEAR)',
     '        from drama_master_props import animate_drip\n        crop=hospital_strip("stock").crop((x,0,x+VIEW,1080))\n        return animate_drip(crop,"stock",x,time).resize(size,Image.Resampling.BILINEAR)')
edit("drama_master_world.py",'    return hospital_master_plate().crop((base+x,0,base+x+VIEW,1080)).resize(size,Image.Resampling.BILINEAR)',
     '    from drama_master_props import animate_drip\n    crop=hospital_master_plate().crop((base+x,0,base+x+VIEW,1080))\n    return animate_drip(crop,loc["strip"],x,time).resize(size,Image.Resampling.BILINEAR)')
edit("drama_yt.py",'fr=MW.view(S["world"],MW.camera_offset(S["world"],S,t,actor_x),(W,H))',
     'fr=MW.view(S["world"],MW.camera_offset(S["world"],S,t,actor_x),(W,H),time=t)')
print("hospital props: fixed geometry plus optional timed water drop; no route/door edits")
