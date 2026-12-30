"""Owner-locked ordinary running profile: approved Bayu/Suzuki access sprint.

Reference: Bayu 23 V10, exact engine 0352e3a3387918cb2aee357680e4278505080249,
source scene 25, 306 world px/s, 1.35 cycles/s; each cast keeps its own rig.
No changes to locked dialogue, world paths, device grips, camera, ghost rigs,
or already-published episode assets.
"""
import re
REFERENCE_ENGINE = "0352e3a3387918cb2aee357680e4278505080249"
REFERENCE_PROFILE = "bayu23-v10-access-sprint"
REFERENCE_WORLD_SPEED = 306.0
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
def apply_approved_run(st,cid,cast,elapsed,distance,epmeta):
    if not st.get("running") or st.get("pose")!="walk" or is_special(cid,cast) or not future_episode(epmeta):
        return False
    # Use the approved pose and cadence, but tie phase to actual world travel.
    # At the reference speed this is exactly elapsed*1.35. A different authored
    # distance scales phase rather than letting the feet skate independently.
    offset=OFFSETS.get(cid,((sum(map(ord,cid))%4)*.12))
    st["phase"]=max(0.,float(distance))/REFERENCE_WORLD_SPEED*REFERENCE_HZ+offset
    if cast.get("lower")=="pants":
        st["articulated_run"]=True
        st["access_sprint"]=True
    # Retain source actor_state gaze, hand targets, free-arm state and grip.
    return True
