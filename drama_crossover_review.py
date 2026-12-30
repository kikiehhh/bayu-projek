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


def assert_staged_dialogue(ep, sc, beats, scene_index):
    """Fail closed if an exact crossover scene loses, adds or reorders a line.

    Voice-only lines are authored dialogue too. This deliberately does not
    invent a voice profile or silently make the line an on-screen actor.
    """
    if not is_revision(ep):
        return
    expected = [(l["who"], l["text"]) for l in sc.get("lines", ())]
    actual = [(b[1], b[2]) for b in beats if b[0] == "say"]
    if actual != expected:
        first = next((i for i, pair in enumerate(zip(expected, actual)) if pair[0] != pair[1]),
                     min(len(expected), len(actual)))
        speaker = expected[first][0] if first < len(expected) else "<unexpected extra>"
        raise ValueError(
            f"{ep['id']} scene {scene_index}: staged dialogue mismatch at line {first} "
            f"(expected speaker {speaker}; {len(expected)} authored vs {len(actual)} staged). "
            "Preserve exact order and all dialogue; unsupported voice-only roles require verified staging and locked voice."
        )

def rear_cutaway_voice_beat(ep, sc, scene_index, line_index, line):
    """Stage the visible, stationary Pocong without pretending a locked take exists.

    The cutaway renderer owns visibility from scene start to cut. Do not add
    a timed apparition (it would disappear while the original lines continue).
    This is a staging-only contract; assert_render_ready remains mandatory.
    """
    if not is_revision(ep) or scene_index != 16 or not sc.get("external_torch"):
        return None
    if line.get("who") != "pocong_voice":
        return None
    expected = {0: "Bukain kainku!", 3: "Bukain kainku...!"}
    first_reveal = [{"do": "ghost", "variant": "pocong_merah", "at": "left",
                     "dur": 7, "mood": "spooky", "size": 1.1, "reactors": []}]
    if (line_index not in expected or line.get("text") != expected[line_index]
            or line.get("voice_only") is not True or line.get("emo") != "angry"
            or line.get("enter") or line.get("exit") or line.get("after")
            or line.get("before", []) != (first_reveal if line_index == 0 else [])
            or sc.get("required_voice_asset") != "pocong_voice"
            or sc.get("cast") != ["hantu_dokter", "suster_ngesot"]
            or not isinstance(line.get("dir"), str) or not line["dir"].strip()):
        raise ValueError("Invalid authored rear cutaway Pocong dialogue")
    return ("say", "pocong_voice", line["text"],
            dict(expr=line["emo"], cam="wide", dir=line["dir"], visible_voice=True))
