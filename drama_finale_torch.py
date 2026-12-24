"""Resolve one existing physical torch along master world route, not screen heuristic."""
from math import pi
def directive(S,cid,t,actor_x,current_speaker):
    w=S.get("world") or {}
    if w.get("map")!="hospital" or S.get("side_hall"):return None
    loc=w.get("location")
    if loc=="morgue_store" and cid=="iqbal" and any(f.get("p",{}).get("rescue_group") for f in S.get("fx",[])):
        return (0.03,.85)
    if loc=="fork" and cid in ("iqbal","suzuki"):
        pursuit=any(f["kind"]=="ghost" and f["t0"]<=t<min(f["t1"],f["t0"]+1.8) for f in S.get("fx",[]))
        return (pi+.25,.68) if pursuit else (.12,.55)
    if not ((loc=="west" and cid=="suzuki") or (loc=="east" and cid=="iqbal")
            or (loc=="morgue_store" and cid=="suzuki" and set(S.get("actors",{}))=={"bayu","suzuki"})):
        return None
    moves=S.get("walks",{}).get(cid,[])
    # The new east rescue escort travels LEFT to lobby; the earlier search
    # travels RIGHT. The Bayu branch search travels RIGHT to warehouse, return LEFT.
    escort=loc=="east" and "udin" in S.get("actors",{})
    left=escort
    if moves:
        x0,x1=moves[0][2:4]
        if abs(x1-x0)>60:left=x1<x0
    ara_check=False
    if loc=="east" and "ara_hantu" in S.get("actors",{}):
        ara_check=(current_speaker(S,t)=="ara_hantu" or any(a+.34*(b-a)<=t<a+.66*(b-a) for a,b,_,_ in moves))
        if ara_check:left=actor_x(S,"ara_hantu",t)<actor_x(S,cid,t)
    reveal=any(f["kind"]=="ghost" and (f.get("p") or {}).get("variant") in ("kuntilanak","sundel_bolong_merah")
               and f["t0"]<=t<f["t1"] for f in S.get("fx",[]))
    if reveal:
        # Both parallel rescue corridors reveal ahead RIGHT.
        left=False
        return ((pi+.24) if left else -.24,.66)
    if ara_check:return (pi-.62 if left else .98,.60)
    return (pi-.09 if left else .09,.50)
