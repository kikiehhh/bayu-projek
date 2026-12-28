"""Future-only, bounded atmospheric reveals. Never invent visibility.

Actor/FX arrival schedules a candidate. The caller checks actual screen/beam
visibility. Continuations, friendly Ara, physically hidden and gradual arrivals
are not jumpscares. Visual cue never redraws the apparition or moves its world
position; it only adds a short, non-strobing camera response to the rendered room.
"""
from __future__ import annotations
import math
import re
from PIL import Image

FUTURE_BAYU_MIN=26
MODES={"sudden","continuous","gentle","gradual"}
CUE="future_ghost_reveal"
SFX_NAMES={"ghost_reveal","kunti_voice_laugh","sundel_voice_laugh","scream_f","sting"}
GHOSTS={"kunti","kuntilanak","sundel_bolong_merah","sundel_bolong","pocong","pocong_merah",
        "suster_ngesot","hantu_dokter","tuyul","generic"}
FRIENDLY={"ara","ara_hantu","hantu_ara"}

def enabled(epid,series,min_episode=None):
    m=re.fullmatch(r"ep(\d+)(?:_fixed)?",str(epid or ""))
    if not m:return False
    series=str(series or "").lower()
    if "bayu" in series:
        cutoff=max(FUTURE_BAYU_MIN,int(min_episode)) if min_episode and str(min_episode).isdigit() else FUTURE_BAYU_MIN
    elif ("nicol" in series or "diamon" in series) and min_episode and str(min_episode).isdigit() and int(min_episode)>0:
        cutoff=max(9,int(min_episode))
    else:return False
    return int(m.group(1))>=cutoff

def ghost_id(value):
    v=str(value or "generic").lower()
    if v in FRIENDLY or "ara_hantu" in v:return None
    if v=="kunti":return "kuntilanak"
    if v=="pocong":return "pocong_merah"
    if v in GHOSTS or v.startswith(("hantu_","pocong_","sundel_","tuyul_","kuntilanak_")):return v
    return None

def dark_scene(s):
    return bool(s.get("flashlight_only") or s.get("outage_lights") or s.get("arc_blackout"))

def events(s):
    """Return onset, end, canonical identity, mode and actual actor/FX descriptor."""
    out=[]
    for cid,a in s.get("actors",{}).items():
        g=ghost_id(cid)
        if not g:continue
        keys=a["vis"].keys
        prior=False
        for i,(at,vis) in enumerate(keys):
            at=max(s["t0"],at)
            if vis and not prior and at<s["t1"]:
                end=min(s["t1"],next((max(at,tk) for tk,v in keys[i+1:] if not v),s["t1"]))
                if end>at:out.append((at,end,g,a.get("reveal_mode","sudden"),("actor",cid)))
            prior=bool(vis)
    for f in s.get("fx",[]):
        if f["kind"]!="ghost":continue
        p=f.get("p") or {}
        g=ghost_id(p.get("variant"))
        if not g:continue
        mode=p.get("reveal_mode","sudden")
        if p.get("mood") in ("cute","friendly","playful","sad","shy") or p.get("comedy_hold") or p.get("comedy_escape"):
            mode="gentle"
        out.append((max(s["t0"],f["t0"]),min(s["t1"],f["t1"]),g,mode,("fx",f)))
    return sorted(out,key=lambda e:e[0])

def schedule(scenes,sfx,visible_at):
    """Pure scheduling (visibility callback supplied by actual renderer).

    The original soundtrack's authored voice/laugh stays in place. A standard
    ghost_reveal sting at an apparition onset is relocated to the visible
    instant; duplicate/hidden/continuous stings are suppressed.
    """
    prior_end={}; last_cue=-1e9; variant_index=0; result=list(sfx)
    for s in scenes:
        if s.get("kind")!="scene":continue
        s["future_ghost_reveals"]=True
        candidates=events(s)
        buckets=[]
        for e in candidates:
            if buckets and abs(e[0]-buckets[-1][0][0])<=.10:buckets[-1].append(e)
            else:buckets.append([e])
        for group in buckets:
            starts=[]; actor_intro=[]
            at=group[0][0]
            # This named sound is the stage's default reveal sting, not a
            # recording/dialogue. Align it to actual visible onset, not a hidden target.
            result=[row for row in result if not (row[1]=="ghost_reveal" and abs(row[0]-at)<=.10)]
            for start,end,g,mode,target in group:
                if mode not in MODES:raise ValueError("Invalid future ghost reveal_mode")
                continuous=start<=prior_end.get(g,-1e9)+.35
                prior_end[g]=max(end,prior_end.get(g,-1e9))
                if mode!="sudden" or continuous or end-start<.16:continue
                if s.get("hide_all_torches") or (dark_scene(s) and not any(f["kind"]=="flashlight_on" for f in s.get("fx",[]))):
                    continue
                # An ordinary walk onto screen is not a sudden teleportation.
                if target[0]=="actor" and any(a<=start+.1<b for a,b,*_ in s.get("walks",{}).get(target[1],[])):
                    if not visible_at(s,target,start):continue
                for delta in (0.,.125,.25,.375,.5,.625,.75):
                    t=start+delta
                    if t>=end or t>=s["t1"]:break
                    if visible_at(s,target,t):
                        starts.append(t)
                        if target[0]=="actor":actor_intro.append((target[1],t))
                        break
            if not starts:continue
            onset=min(starts)
            # Close clustered surprises get one event, not strobe or loud repeats.
            if onset-last_cue<2.2:continue
            variant=("shadow","rgb","torch")[variant_index%3]
            if variant=="torch" and not dark_scene(s):variant="shadow"
            variant_index+=1;last_cue=onset
            end=min(s["t1"],onset+(.58 if variant=="torch" else .46))
            if end-onset<.12:continue
            s["fx"].append(dict(kind=CUE,t0=onset,t1=end,variant=variant,actor_intro=actor_intro))
            # Keep explicit laugh/scream/sting and spoken words clean.
            spoken=any(a<=onset+.30 and b>=onset-.10 for a,b,*_ in s.get("speaking",[]))
            if not spoken and not all(e[4][0]=="fx" and e[4][1].get("p",{}).get("silent_reveal") for e in group) and not any(abs(t-onset)<.7 and name in SFX_NAMES for t,name in result):
                result.append((onset,"ghost_reveal"))
    return sorted(result,key=lambda row:row[0])

def active(s,t):
    return next((f for f in s.get("fx",[]) if f["kind"]==CUE and f["t0"]<=t<f["t1"]),None)

def torch_gain(s,t):
    f=active(s,t)
    if not f or f["variant"]!="torch":return 1.
    u=(t-f["t0"])/(f["t1"]-f["t0"])
    # One small smooth dip. Never flashes white or switches the beam off.
    return 1.-.18*math.sin(math.pi*u)**2

def camera_effect(frame,s,t):
    f=active(s,t)
    if not f:return frame
    u=(t-f["t0"])/(f["t1"]-f["t0"])
    env=math.sin(math.pi*u)**2
    v=f["variant"]
    amp={"shadow":4.,"rgb":7.,"torch":5.}[v]
    dx=amp*env*math.sin(2*math.pi*u*1.3)
    dy=amp*.45*env*math.sin(2*math.pi*u*.85)
    w,h=frame.size
    # Slight crop (no edge gaps/wrap), low frequency, original scene occlusion.
    scale=1.+.012*env
    ox=(w-w/scale)/2.-dx; oy=(h-h/scale)/2.-dy
    out=frame.transform(frame.size,Image.Transform.AFFINE,(1/scale,0,ox,0,1/scale,oy),Image.Resampling.BILINEAR)
    if v=="rgb":
        r,g,b=out.convert("RGB").split()
        d=1.8*env
        def shift(c,sgn):
            # Small chromatic fringe, no transformed ghost mask or new opacity.
            return c.transform(c.size,Image.Transform.AFFINE,(1,0,sgn*d,0,1,0),Image.Resampling.BILINEAR)
        out=Image.merge("RGB",(shift(r,1),g,shift(b,-1)))
    return out

def actor_gain(s,cid,t):
    if not s.get("future_ghost_reveals"):return 1.
    for f in s.get("fx",[]):
        if f["kind"]!=CUE:continue
        for actor,start in f.get("actor_intro",[]):
            if actor==cid and start<=t<start+.22:
                u=(t-start)/.22
                return .20+.80*u*u*(3.-2.*u)
    return 1.
