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

edit("drama_auto_produce.py",'        for key in ("rescue_shoe_outside","udin_missing_left_shoe"):\n','''        if "ara_hantu" in actors and (ep.get("arc") or {}).get("id")=="arc_selamatkan_udin":
            actor=actors["ara_hantu"]
            actor["scale"]=float(actor.get("scale") or 1.0)*.45
        for key in ("rescue_shoe_outside","udin_missing_left_shoe"):
''')
