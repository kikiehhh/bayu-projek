"""Explicit shared Bayu24 group protection. No change to approved earlier episodes."""
EP_ID = "ep26"
REVISION = "rescue-crossover-v7-pinset-parkir-11siang-review"
HUMANS = frozenset(("bayu", "suzuki", "nicol", "iqbal", "udin"))
ALLOWED = {
    4: (frozenset(("nicol", "iqbal", "udin", "ara_hantu")),),
    5: (HUMANS,),
    6: (HUMANS | {"ara_hantu"}, HUMANS | {"tari"}),
}
POSITIONS = {4: (390, 770, 1150, 1530),
             5: (300, 630, 960, 1290, 1620),
             6: (250, 534, 818, 1102, 1386, 1670)}

def is_revision(ep):
    return ep.get("id") == EP_ID and ep.get("story_revision") == REVISION

def assert_render_ready(ep):
    if is_revision(ep) and ep.get("render_ready") is not True:
        raise ValueError("Bayu24 review-only: staging/voice/POV not verified; no TTS or render")

def explicit_group(ep, sc):
    """Return complete group + slots only for the exact authored revision."""
    if not is_revision(ep) or "required_visible_count" not in sc:
        return None
    n = sc["required_visible_count"]
    cast = sc.get("cast")
    if (type(n) is not int or n not in ALLOWED or not isinstance(cast, list)
            or len(cast) != n or len(set(cast)) != n or frozenset(cast) not in ALLOWED[n]
            or sc.get("review_wide_camera") is not True):
        raise ValueError("Bayu24 explicit group roster invalid; do not trim it")
    expected_set = "warung_kopi" if "tari" in cast else None
    if expected_set and sc.get("set") != expected_set:
        raise ValueError("Tari is visible only at Warkop")
    if "ara_hantu" in cast and sc.get("set") not in ("rs_lorong", "rs_parkir", "loker_rs_open"):
        raise ValueError("Ara group must stay within hospital or parking")
    if any(line.get("who") not in cast or line.get("enter") or line.get("exit")
           for line in sc.get("lines", [])):
        raise ValueError("Bayu24 explicit group has unlisted or changing voices")
    return list(cast), list(POSITIONS[n])
