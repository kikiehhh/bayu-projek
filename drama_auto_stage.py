"""Silent staging for Bayu Vlog episodes: reaction shots, walks, ghost gags, captions and b-roll scenes.
These add screen time (4-8 min episodes) WITHOUT extra TTS requests. Pure data -> renderer beats."""
from __future__ import annotations

SFX_OK = {"boing", "sting", "sad_trombone", "ding", "giggle", "gulp", "thump", "crickets", "pop", "creak", "token_beep",
          "whoosh", "rattle", "hum"}
DOS = ("react", "walk", "ghost", "caption", "wait")
POS_NAMES = ("left", "center", "right", "off_left", "off_right")
EMOS = ["normal", "happy", "shock", "angry", "sad", "smug", "worried", "talk"]
GHOST_MOODS = ("spooky", "cute", "shy", "angry")


def clamp(v, lo, hi, default):
    try:
        return max(lo, min(hi, float(v)))
    except (TypeError, ValueError):
        return default


def resolve_x(to, pos):
    xs = sorted(pos.values()) or [960]
    return {"left": xs[0], "right": xs[-1], "center": 960, "mid": 960, "off_left": -260, "off_right": 2180}.get(to, 960)


def sanitize_steps(steps, valid_ids, emos, gestures, max_total=12.0):
    """Keep only well-formed steps; clamp durations. Returns a clean list."""
    out, total = [], 0.0
    for st in steps or []:
        if not isinstance(st, dict) or st.get("do") not in DOS:
            continue
        do = st["do"]
        who = st.get("who")
        if do in ("react", "walk") and who not in valid_ids:
            continue
        d = dict(do=do, dur=clamp(st.get("dur", 1.5), 0.6, 7.0, 1.5))
        if who in valid_ids:
            d["who"] = who
        d["emo"] = st.get("emo") if st.get("emo") in emos else "normal"
        if st.get("gesture") in gestures:
            d["gesture"] = st["gesture"]
        if st.get("sfx") in SFX_OK:
            d["sfx"] = st["sfx"]
        if do == "walk":
            d["to"] = st.get("to") if st.get("to") in POS_NAMES else "center"
            d["dur"] = clamp(st.get("dur", 2.0), 1.0, 5.0, 2.0)
        if do == "ghost":
            d["at"] = st.get("at") if st.get("at") in ("left", "center", "right") else "center"
            d["mood"] = st.get("mood") if st.get("mood") in GHOST_MOODS else "spooky"
            d["size"] = clamp(st.get("size", 1.3), 0.6, 2.2, 1.3)
            d["reactors"] = [r for r in (st.get("reactors") or []) if r in valid_ids][:3]
        if do == "caption":
            t = " ".join(str(st.get("text", "")).split())[:34]
            if not t:
                continue
            d["text"] = t
            d["dur"] = clamp(st.get("dur", 2.4), 2.0, 5.0, 2.4)
        if total + d["dur"] > max_total:
            break
        total += d["dur"]
        out.append(d)
    return out


def steps_to_beats(steps, pos, rest_of, prop_for):
    """pos: {cid: x} slots of the cast in this scene. rest_of(cid) -> resting gesture. prop_for(cid, gesture)."""
    import drama_rig as R
    steps = sanitize_steps(steps, set(pos), EMOS, set(R.GESTURES))
    beats = []
    for st in steps:
        do, who, dur = st["do"], st.get("who"), st["dur"]
        emo = st.get("emo", "normal")
        if do == "walk" and who in pos:
            beats += [("cam", "wide"), ("walk", who, resolve_x(st["to"], pos), dur)]
        elif do == "react" and who in pos:
            g = st.get("gesture") or {"shock": "shock", "angry": "point_r", "sad": "clasp", "worried": "scratch_r",
                                      "happy": "both_out", "smug": "akimbo"}.get(emo, rest_of(who))
            cam = ("close", who) if emo in ("shock", "angry") else ("med", who)
            beats.append(("cam", cam))
            beats.append(("set", who, dict(expr=emo, gesture=g, prop=prop_for(who, g))))
            if st.get("sfx"):
                beats.append(("sfx", st["sfx"]))
            if emo == "shock":
                beats.append(("fx", "exclaim", None, min(dur, 1.2), {}))
            elif emo == "worried":
                beats.append(("fx", "sweat", who, dur, {}))
            elif emo == "angry":
                beats.append(("fx", "anger", who, dur, {}))
            beats.append(("wait", dur))
            r = rest_of(who)
            beats.append(("set", who, dict(expr="normal", gesture=r, prop=prop_for(who, r))))
        elif do == "ghost":
            x = resolve_x(st["at"], pos)
            beats += [("cam", "wide"), ("sfx", st.get("sfx", "creak")),
                      ("fx", "ghost", None, dur, dict(x=x, y=560, y1=520, size=st["size"], mood=st["mood"],
                                                      flip=x > 960, look=-1.0 if x > 960 else 1.0))]
            for r in st.get("reactors", []):
                if r in pos:
                    beats.append(("set", r, dict(expr="shock", gesture="shock", prop=prop_for(r, "shock"))))
            beats.append(("wait", dur))
            for r in st.get("reactors", []):
                if r in pos:
                    g = rest_of(r)
                    beats.append(("set", r, dict(expr="normal", gesture=g, prop=prop_for(r, g))))
        elif do == "caption":
            beats += [("cam", "wide"), ("fx", "text", None, dur, {"text": st["text"]}), ("wait", dur)]
        else:
            beats += [("cam", "wide"), ("wait", dur)]
        if st.get("sfx") and do not in ("react", "ghost"):
            beats.insert(len(beats) - 1, ("sfx", st["sfx"]))
    return beats


def auto_reactions(lines, cast, every=3):
    """Programmatic listener reactions after punchy lines when the writer gave none. Returns {line_idx: step}."""
    out = {}
    for li, l in enumerate(lines):
        if li % every != every - 1 or li + 1 >= len(lines):
            continue
        others = [c for c in cast if c != l["who"]]
        if not others:
            continue
        who = others[li % len(others)]
        emo = {"angry": "worried", "shock": "shock", "happy": "smug", "sad": "worried", "worried": "worried"}.get(l.get("emo"), "smug")
        out[li] = dict(do="react", who=who, emo=emo, dur=1.4)
    return out

SILENT_SCENE_MAX = 12.0
SILENT_SCENE_MIN = 6.0


def prepare_silent_scene(sc, emos, gestures):
    """Cap a silent/b-roll scene to ~8-12s and guarantee a readable caption + some SFX.

    Music-only stretches without a card/caption confuse viewers (Ep.3 jemuran).
    """
    if not (sc.get("card") or "").strip():
        sc["card"] = "MALAM ITU..." if sc.get("time") == "night" else "SEMENTARA ITU..."
    sc["card"] = sc["card"].strip()[:60]
    steps = list(sc.get("steps") or [])
    if not any(isinstance(s, dict) and s.get("do") == "caption" and str(s.get("text", "")).strip() for s in steps):
        steps.insert(0, dict(do="caption", text=sc["card"][:34], dur=2.4))
    if not any(isinstance(s, dict) and s.get("sfx") for s in steps):
        if steps and isinstance(steps[0], dict):
            steps[0] = dict(steps[0])
            steps[0]["sfx"] = "whoosh"
    sc["steps"] = sanitize_steps(steps, set(sc.get("cast") or []), emos, gestures, max_total=SILENT_SCENE_MAX)
    return sc
