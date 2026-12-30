"""Owner-locked ordinary running profile: approved Bayu/Suzuki access sprint.

Reference: Bayu 23 V10, exact engine 0352e3a3387918cb2aee357680e4278505080249,
source scene 25, 1.35 cycles/s. Calibrate travel to the planted sole using actual scale; each cast keeps its own rig.
No changes to locked dialogue, world paths, device grips, camera, ghost rigs,
or already-published episode assets.
"""
import re
REFERENCE_ENGINE = "0352e3a3387918cb2aee357680e4278505080249"
REFERENCE_PROFILE = "bayu23-v10-access-sprint"
REFERENCE_PPU = 6.4
PLANTED_REACH = 8.4
PLANTED_DUTY = .38
REFERENCE_HZ = 1.35
OFFSETS = {"bayu": 0.0, "suzuki": .24, "nicol": 0.0, "iqbal": .24}
SPECIAL_IDS = ("suster_ngesot", "pocong", "tuyul", "_ep25_guard_")
def is_special(cid, cast):
    return any(x in cid.lower() for x in SPECIAL_IDS) or bool(
        cast.get("ngesot") or cast.get("pocong_wrap") or cast.get("special_motion"))
def future_episode(epmeta):
    # Keep historical published scene renders unchanged. Both series use this engine.
    serie=str(epmeta.get("series") or "").lower()
    match=re.search(r"(?:ep)?(\d+)$",str(epmeta.get("epid") or "").lower())
    if not match:return False
    n=int(match.group(1))
    return ("bayu" in serie and n>=26) or ("nicol" in serie and n>=9)
def reference_world_speed(cast,ppu=REFERENCE_PPU):
    # During the planted 38% phase the ankle travels 8.4 body units
    # backwards relative to the hip. Match horizontal world speed to that sole.
    return PLANTED_REACH*float(ppu)*float(cast.get("height",1.0))*REFERENCE_HZ/PLANTED_DUTY

def apply_approved_run(st,cid,cast,elapsed,distance,epmeta,ppu=REFERENCE_PPU):
    if not st.get("running") or st.get("pose")!="walk" or is_special(cid,cast) or not future_episode(epmeta):
        return False
    # Use the approved pose and cadence, but tie phase to actual world travel.
    # At the reference speed this is exactly elapsed*1.35. A different authored
    # distance scales phase rather than letting the feet skate independently.
    offset=OFFSETS.get(cid,((sum(map(ord,cid))%4)*.12))
    if cast.get("lower")=="pants":
        st["phase"]=max(0.,float(distance))/reference_world_speed(cast,ppu)*REFERENCE_HZ+offset
        st["articulated_run"]=True
        st["access_sprint"]=True
    else:
        # Preserve the original normal non-pants rig stride, not the trouser-specific ankle cycle.
        st["phase"]=max(0.,float(distance))/(40.*float(ppu)*float(cast.get("height",1.0))*1.35)+offset
    # Retain source actor_state gaze, hand targets, free-arm state and grip.
    return True
