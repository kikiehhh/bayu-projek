"""Royalty-free / original underscoring library and no-repeat picker (BT-49, t845u/t846u).

Tracks are either CC0 FreePD files already in drama_assets/music/, or original loops
synthesized by drama_bgm_synth.py (oscillators + noise, no samples, no existing melodies).
DJ gag cues (dj_*) stay out of this library: they are on-screen Suzuki cues, not underscore.

Pick by scene mood. The same mood in consecutive scenes keeps the same track (the mixer
already continues a track across a cut). A track is not reused for this channel in the last
N episodes, and not twice in the same episode unless that mood's library is exhausted.
State: drama_auto/bgm_state.json, one history per channel (pararel / diamond).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
N_RECENT = 6

# mood -> track names (no extension). Existing CC0 / already-shipped tracks are listed first.
LIBRARY = {
    "comedy": [
        "managing-mischief", "silly-boy", "happy-whistling-ukulele", "busybody",
        "bgm_pentatonic_01", "bgm_comedy_01", "bgm_comedy_02", "bgm_comedy_03", "bgm_comedy_04", "bgm_comedy_05",
    ],
    "tense": [
        "bgm_tense_01", "bgm_tense_02", "bgm_tense_03", "bgm_tense_04", "bgm_tense_05",
    ],
    "sad": [
        "bgm_sad_01", "bgm_sad_02", "bgm_sad_03", "bgm_sad_04", "bgm_sad_05",
    ],
    "romantic": [
        "bgm_romantic_01", "bgm_romantic_02", "bgm_romantic_03", "bgm_romantic_04", "bgm_romantic_05",
    ],
    "action": [
        "chase_ngeri",
        "bgm_action_01", "bgm_action_02", "bgm_action_03", "bgm_action_04", "bgm_action_05",
    ],
    "chill": [
        "bgm_pentatonic_02",
        "bgm_chill_01", "bgm_chill_02", "bgm_chill_03", "bgm_chill_04", "bgm_chill_05",
    ],
    "night": [
        "fright-night-twist",
        "bgm_night_01", "bgm_night_02", "bgm_night_03", "bgm_night_04", "bgm_night_05",
    ],
    "fishing": [
        "bgm_fishing_01", "bgm_fishing_02", "bgm_fishing_03", "bgm_fishing_04", "bgm_fishing_05",
    ],
    "mystery": [
        "monsters-in-hotel",
        "bgm_mystery_01", "bgm_mystery_02", "bgm_mystery_03", "bgm_mystery_04", "bgm_mystery_05",
    ],
    "daydream": [
        "bgm_daydream_01", "bgm_daydream_02", "bgm_daydream_03", "bgm_daydream_04", "bgm_daydream_05",
    ],
}

# aliases from script "mood" / keywords -> library mood
MOOD_ALIAS = {
    "fun": "comedy", "funny": "comedy", "happy": "comedy", "comedy": "comedy", "lucu": "comedy",
    "tense": "tense", "tegang": "tense", "panik": "tense", "angry": "tense", "marah": "tense",
    "sad": "sad", "sedih": "sad", "melancholy": "sad", "cry": "sad",
    "romantic": "romantic", "romance": "romantic", "cinta": "romantic", "mesra": "romantic",
    "action": "action", "chase": "action", "lari": "action", "fight": "action",
    "chill": "chill", "santai": "chill", "calm": "chill", "relax": "chill",
    "night": "night", "malam": "night",
    "fishing": "fishing", "mancing": "fishing", "lake": "fishing",
    "mystery": "mystery", "spooky": "mystery", "horor": "mystery", "horror": "mystery",
    "ghost": "mystery", "hantu": "mystery", "cute": "mystery", "shy": "mystery",
    "daydream": "daydream", "ngelamun": "daydream", "lamunan": "daydream", "dreamy": "daydream",
}

FISHING_SETS = {
    "danau_diamond", "pemancingan", "sungai_mancing", "waduk", "sungai",
}
MYSTERY_SETS = {
    "gedung_tua", "kuburan", "rumah_angker", "depan_gedung_tua",
}
NIGHT_HINT_SETS = {"pasar_malam", "jalan_tol"}


def state_path(root=None):
    return Path(root or ROOT) / "drama_auto" / "bgm_state.json"


def counts():
    return {m: len(v) for m, v in LIBRARY.items()}


def total_tracks():
    return len({t for v in LIBRARY.values() for t in v})


def channel_id(cfg=None, series=None):
    text = " ".join(str(x or "") for x in (
        series,
        (cfg or {}).get("series"),
        (cfg or {}).get("channel_name"),
        (cfg or {}).get("playlist"),
    )).lower()
    if "diamond" in text or "nicol" in text:
        return "diamond"
    return "pararel"


def _blob(sc):
    bits = [sc.get("mood") or "", sc.get("card") or "", sc.get("action") or "", sc.get("set") or ""]
    for l in sc.get("lines") or []:
        bits.append(l.get("dir") or "")
        bits.append(l.get("act") or "")
    for a in (sc.get("acts") or {}) if isinstance(sc.get("acts"), dict) else []:
        bits.append(str((sc.get("acts") or {}).get(a) or ""))
    return " ".join(bits).lower()


def detect_mood(sc, default="comedy"):
    """Mood for one script scene. Explicit sc['score_mood'] wins, then script mood, set, time, keywords."""
    if sc.get("score_mood") in LIBRARY:
        return sc["score_mood"]
    raw = (sc.get("mood") or "").lower().strip()
    if raw in MOOD_ALIAS:
        return MOOD_ALIAS[raw]
    bg = sc.get("set") or sc.get("bg") or ""
    if bg in FISHING_SETS or (sc.get("acts") and "mancing" in (sc.get("acts") or {}).values()):
        return "fishing"
    if bg in MYSTERY_SETS:
        return "mystery"
    blob = _blob(sc)
    # more specific keywords first
    for key, mood in (
        ("ngelamun", "daydream"), ("lamunan", "daydream"), ("daydream", "daydream"),
        ("mancing", "fishing"), ("memancing", "fishing"), ("pancing", "fishing"),
        ("hantu", "mystery"), ("spooky", "mystery"), ("horor", "mystery"),
        ("kejar", "action"), ("dikejar", "action"), ("ngebut", "action"), ("drift", "action"),
        ("cinta", "romantic"), ("peluk", "romantic"), ("mesra", "romantic"),
        ("sedih", "sad"), ("nangis", "sad"), ("menangis", "sad"),
        ("tegang", "tense"), ("panik", "tense"), ("bahaya", "tense"),
    ):
        if re.search(rf"\b{key}\b", blob):
            return mood
    if sc.get("time") == "night" or bg in NIGHT_HINT_SETS:
        return "night"
    return default


def load_state(path=None):
    p = Path(path or state_path())
    if not p.exists():
        return {"pararel": {"history": []}, "diamond": {"history": []}}
    try:
        d = json.loads(p.read_text())
    except Exception:
        d = {}
    d.setdefault("pararel", {}).setdefault("history", [])
    d.setdefault("diamond", {}).setdefault("history", [])
    return d


def save_state(state, path=None):
    p = Path(path or state_path())
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n")


def _recent_used(state, channel, n=N_RECENT, except_id=None):
    """Tracks used in the last n finished episodes of this channel (oldest -> newest)."""
    hist = (state.get(channel) or {}).get("history") or []
    used = []
    for rec in hist[-n:]:
        if except_id and rec.get("id") == except_id:
            continue
        used.extend(rec.get("used") or [])
    return used


def pick(mood, channel="pararel", used_in_episode=None, state=None, epid=None, path=None):
    """Choose a track for this mood, avoiding recent and already-picked-in-this-episode tracks."""
    mood = MOOD_ALIAS.get(mood, mood)
    if mood not in LIBRARY:
        mood = "comedy"
    bank = list(LIBRARY[mood])
    state = state if state is not None else load_state(path)
    recent = _recent_used(state, channel, except_id=epid)
    already = list(used_in_episode or [])
    blocked = set(already) | set(recent)
    for cand in bank:
        if cand not in blocked:
            return cand
    # library exhausted: least recently used (not already in this episode if possible)
    order = []
    for rec in (state.get(channel) or {}).get("history") or []:
        if epid and rec.get("id") == epid:
            continue
        order.extend(rec.get("used") or [])
    # oldest first
    for cand in order:
        if cand in bank and cand not in already:
            return cand
    for cand in bank:
        if cand not in already:
            return cand
    return bank[0]


def record(channel, epid, used, state=None, path=None):
    """Append or replace this episode's used-track list in the state file."""
    state = state if state is not None else load_state(path)
    hist = state.setdefault(channel, {}).setdefault("history", [])
    rec = {"id": epid, "used": list(dict.fromkeys(used))}
    for i, old in enumerate(hist):
        if old.get("id") == epid:
            hist[i] = rec
            break
    else:
        hist.append(rec)
    # keep a little extra history past N_RECENT
    if len(hist) > 24:
        state[channel]["history"] = hist[-24:]
    save_state(state, path)
    return state


def assign_episode(ep, channel="pararel", epid=None, default="comedy", state=None, path=None, commit=True):
    """Set sc['music'] for every scene that does not already have an explicit override.
    Consecutive scenes with the same mood share a track. Returns the list of picks."""
    state = state if state is not None else load_state(path)
    epid = epid or ep.get("id") or "ep00"
    used = []
    prev_mood = None
    prev_track = None
    picks = []
    for sc in ep.get("scenes") or []:
        if "music" in sc:          # explicit, including "" = silence
            track = sc["music"] or None
            mood = detect_mood(sc, default)
            if track:
                used.append(track)
            prev_mood, prev_track = mood, track
            picks.append(track)
            continue
        mood = detect_mood(sc, default)
        if mood == prev_mood and prev_track:
            sc["music"] = prev_track
            picks.append(prev_track)
            continue
        track = pick(mood, channel, used_in_episode=used, state=state, epid=epid, path=path)
        sc["music"] = track
        used.append(track)
        prev_mood, prev_track = mood, track
        picks.append(track)
    if commit:
        record(channel, epid, used, state=state, path=path)
    return picks
