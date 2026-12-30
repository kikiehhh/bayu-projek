#!/usr/bin/env python3
"""Automatic producer for "Bayu Vlog" episodes (runs in GitHub Actions, no bot needed).

Per run, until the ready-buffer target is met (or quota/time runs out):
  1. continue the oldest unfinished episode in drama_auto/episodes/, else write a new script (LLM)
  2. generate MISSING voice lines with fixed per-character Gemini voices (cached + committed, so
     work resumes across days when the free TTS quota runs out; never a robotic fallback)
  3. when every line exists: build the episode, render (strict: aborts if any line is missing),
     QA, thumbnail, metadata -> push video+thumb to the "drama-queue" release, mark ready.
Upload is done separately by drama_auto_publish.py at the publish slots.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pathlib import Path as _P_
import drama_auto_number as EN
from tools import drama_score_policy as Score
from drama_auto_publish import has_publish_hold, publish_hold_path, production_meta_current, short_meta_current
import human_outro
import drama_satpam as SP  # noqa: E402
import drama_crossover_review as CR
import title_pool

ROOT = Path(__file__).resolve().parent
A = ROOT / "drama_auto"
EPS = A / "episodes"
OUT = ROOT / "drama_out"
AUDIO = ROOT / "drama_assets" / "v3" / "audio"
WITA = timezone(timedelta(hours=8))
import drama_series as _SER
QUEUE_TAG = _SER.queue_tag()   # bayu: drama-queue, nicol: nicol-queue (DRAMA_QUEUE_TAG)
T_START = time.time()



def _keep_take(p):
    """Owner rule (t831u): NEVER delete generated voice audio. Rejected takes are moved to <dir>/rejected/."""
    import shutil, time as _tm
    p = _P_(p)
    if not p.exists():
        return
    rej = p.parent / "rejected"
    rej.mkdir(parents=True, exist_ok=True)
    proof = p.with_name(p.name + ".voice.json")
    if proof.is_file():
        import drama_voice_identity as VI
        VI.archive_previous(p)
    else:
        shutil.move(str(p), str(rej / f"{p.stem}.{_tm.time_ns()}{p.suffix}"))


def log(*a):
    print(*a, flush=True)


def jload(p, default=None):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def jsave(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def gh(*args, check=True):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"gh {args[0]} {args[1] if len(args) > 1 else ''} failed: {r.stderr[:300]}")
    return r.stdout


def queue_assets(offline=False) -> set[str]:
    if offline:
        return set()
    try:
        return {a["name"] for a in json.loads(gh("release", "view", QUEUE_TAG, "--json", "assets")).get("assets", [])}
    except Exception as exc:
        raise RuntimeError(f"Cannot verify reserve capacity in {QUEUE_TAG}; retry production later.") from exc


# ------------------------------------------------------------------ episode -> renderer format
REST = {"bayu": "phone_low"}
DAY_MUSIC = ["managing-mischief", "silly-boy", "happy-whistling-ukulele", "busybody"]
NIGHT_MUSIC = ["fright-night-twist", "monsters-in-hotel"]
# BT-40: max 3 characters on screen, slots wide enough that a med shot never shows half of a neighbour
SLOTS = {0: [], 1: [960], 2: [620, 1300], 3: [380, 960, 1540], 4: [390, 770, 1150, 1530]}
MAX_ON_SCREEN = 3


def _prop_for(cid, gesture):
    if gesture in ("sip", "cup_low", "cup_explain", "cup_shrug"):
        return "cup"
    if gesture == "eat_pop":
        return "eslilin"
    if gesture.startswith("phone"):
        return "phone_rec" if gesture == "phone_r" and cid == "bayu" else "phone"
    if cid == "cindy":
        return "cat"
    return "phone" if cid == "bayu" else None


def _title_cast(allc):
    """Opening line-up (max 5): humans only - the ghost is removed from the row entirely."""
    return [c for c in allc if c not in SP.GHOSTS and c not in ("tuyul_voice","sundel_voice")][:5]


try:
    import drama_sets_komplek as _SKM
    SK_SCALED = dict(_SKM.SCALED_SETS)
except Exception:   # noqa
    SK_SCALED = {}


def _public_num(ep, num):
    """In-video 'EPISODE N' must be the PUBLIC number (withdrawn ep10/ep11 shift ep12 -> Eps. 10)."""
    try:
        import drama_auto_number as EN
        return EN.public_eps_number(ep.get("id") or f"ep{int(num):02d}", num)
    except Exception:  # noqa
        return num


try:   # BT-49: MPV cabin sets (seated, fixed camera, street scrolls past the windows)
    import drama_sets as _DS  # noqa: F401  (set registry first: the extra/diamond modules import each other)
    import drama_sets_extra as _DSX  # noqa: F401
    import drama_sets_places2 as _P2
    CABIN_SETS = dict(_P2.CABINS)
except Exception:   # noqa
    CABIN_SETS = {}


def apply_acts_scene(sc):
    """BT-49: {cid: act} for the start of a scene: explicit sc["acts"], else an activity keyword in the
    scene card/action or in the character's FIRST stage direction (dir) of the scene."""
    import drama_acts as _ACT
    out = {k: v for k, v in (sc.get("acts") or {}).items() if v in _ACT.ACTS}
    for l in sc.get("lines", []):
        c = l.get("who")
        if c in out or "act" in l:
            out.setdefault(c, None)
            continue
        a = _ACT.detect(l.get("dir", ""))
        out.setdefault(c, a)
    if sc.get("action"):
        a = _ACT.detect(sc["action"])
        for c in sc.get("cast", [])[:1]:
            if a and not out.get(c):
                out[c] = a
    return {k: v for k, v in out.items() if v}


def build_module(ep: dict, num: int, roster: dict, path: Path, cfg=None, epid=None, commit_bgm=None):
    """Turn the writer JSON into a drama_yt episode module (auto staging, camera, props, silent beats)."""
    CR.assert_render_ready(ep)
    import drama_auto_stage as ST
    from drama_rescue_sequence import validate_episode as validate_rescue_episode
    validate_rescue_episode(ep)
    import drama_master_world as MW
    MW.bind_episode(ep,cfg,num)
    import drama_bgm as BGM
    import drama_expr as EX
    EX.infer_episode(ep)   # t861u: faces follow the scene logic (run / ghost / scary / sentiment) for every film
    try:   # t859u: Mas Suzuki always blasts a random track at full volume when he drives passengers
        import drama_suzuki as SZ
        SZ.apply(ep)
    except Exception:  # noqa
        pass
    scenes = []
    first = ep["scenes"][0]
    ch = BGM.channel_id(cfg)
    _epid = epid or ep.get("id") or f"ep{int(num):02d}"
    if commit_bgm is None:
        commit_bgm = cfg is not None
    default_mood = "chill" if ch == "diamond" else "comedy"
    legacy_score = ch not in {"pararel", "bayu", "diamond", "nicol"}
    first_track = None
    if legacy_score:
        BGM.assign_episode(ep, channel=ch, epid=_epid, default=default_mood, commit=commit_bgm)
        first_track = first.get("music") or BGM.pick(default_mood, ch, epid=_epid)
    cold = bool(ep.get("cold_open"))   # t859u Tekotok style: the first line plays within 3 s, title card after scene 0
    if ep.get("recap") and not cold:
        scenes.append(dict(kind="card", bg=first["set"], grade="night" if first.get("time") == "night" else None, dur=3.6,
                           text=ep["recap"].upper()[:60], music=first_track or None))
    for si, sc in enumerate(ep["scenes"]):
        ST.CUR_MASTER[0]=sc.get("world")
        silent = sc.get("kind") == "silent"
        flashes = {}
        if "flashlight_only" in sc:
            config = sc["flashlight_only"]
            lines = sc.get("lines", [])
            if (sc["set"] != "rs_lorong" or silent or sc.get("rail_camera") or sc.get("ride")
                    or sc.get("card") or not isinstance(config, list) or not 1 <= len(config) <= 2):
                raise ValueError("Flashlight-only lighting requires a plain dialogue corridor scene")
            for cue in config:
                if not isinstance(cue, dict) or set(cue) != {"after", "who", "device"}:
                    raise ValueError("Invalid flashlight cue")
                i, who, device = cue["after"], cue["who"], cue["device"]
                if (type(i) is not int or not 0 <= i < len(lines) or i in flashes
                        or who not in sc["cast"] or lines[i]["who"] != who or device not in ("torch", "phone")):
                    raise ValueError("Invalid flashlight cue timing or holder")
                flashes[i] = (who, device)
        # This exact group walk has its own timed beats; do not inject idle fallback steps.
        tracked_group = sc.get("rescue_quartet") and sc.get("group_entry") and sc.get("rail_camera")
        panic_hard_cut = (_epid in ("ep23", "ep23_fixed")
                          and ep.get("story_revision") == "rescue-crossover-v1-bayu-lobby-panic-hard-cut"
                          and si == 9 and silent and sc["set"] == "rs_lorong"
                          and sc.get("arc_blackout") and sc.get("cast") == ["bayu", "suzuki"]
                          and not sc.get("card") and len(sc.get("steps") or []) == 2
                          and all(st.get("do") == "run" and st.get("direction") == "left"
                                  and st.get("pursuit") == "pocong_merah" for st in sc["steps"]))
        # Continuous same-lorong cut: no generated 'Malam Itu' card interrupting the pursuit.
        master_cont=bool(sc.get("world") and sc.get("run_continuation") and isinstance(sc.get("pos"),dict))
        if silent and not master_cont and not tracked_group and not panic_hard_cut and not sc.get("side_hall"):
            import drama_rig as R
            ST.prepare_silent_scene(sc, ST.EMOS, set(R.GESTURES), max_total=30.0 if sc.get("long") else None)
        night = sc.get("time") == "night" or sc.get("mood") == "spooky"
        grade = "night" if night else None
        music = (sc.get("music") or None) if legacy_score else None
        if si == 0 and not cold:
            scenes.append(dict(kind="title", bg=sc["set"], grade=grade, dur=2.3, music=music, arc_blackout=bool(sc.get("arc_blackout"))))
        if sc.get("card") and not sc.get("external_torch") and not sc.get("rescue_return_route") and not sc.get("rescue_reunion_route") and not sc.get("rear_group_route") and not sc.get("side_hall") and not sc.get("run_continuation") and not (cold and si == 0):
            scenes.append(dict(kind="card", bg=sc["set"], grade=grade, dur=2.2, text=sc["card"].upper()[:60],
                               sfx="crickets" if night and not sc.get("arc_blackout") else None, music=music, arc_blackout=bool(sc.get("arc_blackout"))))
        ST.CUR_SET[0] = sc["set"]
        ST.CUR_MASTER[0] = sc.get("world")
        quartet = SP.rescue_quartet(sc)
        ep25_chase = (ep.get("id")=="ep25" and ep.get("story_revision")=="rescue-crossover-v8-bayu23-owner-long-chase" and (sc.get("world") or {}).get("location")=="west_chase")
        ep25_reunion = ep25_chase and sc.get("set")=="rs_lorong" and list(sc.get("cast") or []) == ["bayu","suzuki","nicol","iqbal","ara_hantu"] and sc.get("pos")=={"bayu":230,"suzuki":720,"nicol":1050,"iqbal":1380,"ara_hantu":1710}
        group_approach=(ep.get("id")=="ep25" and ep.get("story_revision")=="rescue-crossover-v8-bayu23-owner-long-chase" and sc.get("hospital_follow_group") is True and (sc.get("world") or {}).get("location")=="morgue_approach" and list(sc.get("cast") or [])==["bayu","suzuki","nicol","iqbal","ara_hantu"])
        rescue_return=sc.get("rescue_return_route") is True
        rescue_reunion=sc.get("rescue_reunion_route") is True
        rear_group=sc.get("rear_group_route") is True
        if rear_group:
            from drama_yt import _rear_group_source_contract
            _rear_group_source_contract(sc,_epid,si)
        if rescue_return or rescue_reunion:
            # Verified static staging of the exact paired POV. No global pack or
            # travel clamp; reject any unreviewed episode/scene/formation.
            from drama_yt import _rescue_return_source_contract
            _rescue_return_source_contract(sc, _epid, si)
        explicit_group = CR.explicit_group(ep, sc)
        if explicit_group:
            cast, xs = explicit_group
        else:
            cast = list(sc["cast"])[:5 if ep25_reunion or group_approach else 4 if quartet or sc.get("arc_blackout") else MAX_ON_SCREEN]
            xs = [230,610,990,1370,1750] if group_approach else [230,720,1050,1380,1710] if ep25_reunion else SLOTS[len(cast)]
        pos = {c: xs[i] for i, c in enumerate(cast)}
        if isinstance(sc.get("pos"), dict):   # explicit staging (e.g. angkot seats); kept >= MIN_GAP apart
            for c, v in sc["pos"].items():
                if c in pos and isinstance(v, (int, float)):
                    pos[c] = float(v)
        sitting = set(sc.get("sit") or [])
        entering = {l["who"] for l in sc.get("lines", []) if l.get("enter")}
        sil_tgt = {}   # silent scenes: first walk target of each entering character (in step order)
        if silent:
            seen = set()
            for st in sc.get("steps", []):
                w = st.get("who")
                if w in pos and w not in seen:
                    seen.add(w)
                    if st.get("do") == "walk" and not (master_cont and str(st.get("to","")).startswith("master_group_")):
                        entering.add(w)
                        if st.get("to") not in ("off_left", "off_right"):
                            sil_tgt[w] = ST.resolve_x(st.get("to"), pos)
        order_in = [l["who"] for l in sc.get("lines", []) if l.get("enter") and l["who"] in pos]
        if not silent and not isinstance(sc.get("pos"), dict) and order_in and len(cast) > 1:
            # BT-40: entering characters must never walk THROUGH someone. Stayers keep the middle slots; the
            # earliest entrant takes the innermost free slot on its side, later ones the outer slots.
            stay = [c for c in cast if c not in order_in]
            L_, R_ = order_in[0::2], order_in[1::2]
            if not stay and len(order_in) == len(cast) and len(cast) == 2:
                L_, R_ = order_in[:1], order_in[1:]
            xs_ = sorted(xs)
            for c, x_ in zip(stay, xs_[len(L_):len(L_) + len(stay)]):
                pos[c] = x_
            for i, c in enumerate(L_):
                pos[c] = xs_[len(L_) - 1 - i]
            for i, c in enumerate(R_):
                pos[c] = xs_[len(L_) + len(stay) + i]
        if sc["set"] == "angkot_dalam":
            import drama_sets_angkot as SA
            drive = [c for c in cast if c in set(sc.get("drive") or [])] or [c for c in cast if c == "suzuki"][:1]
            others = [c for c in cast if c not in drive]
            if drive:
                pos[drive[0]] = SA.POV_SLOTS["driver"]
                sc.setdefault("drive", list(drive))
            if others:
                pos[others[0]] = SA.POV_SLOTS["front"]
            if len(others) > 1:
                pos[others[1]] = SA.POV_SLOTS["rear"]
        import drama_zones as Z
        if group_approach:
            from drama_run_gate import ep25_tracking_group_positions
            # Coordinates belong to the 7200px master strip. The actual tracking
            # camera recenters the actors; do not squash them to a 1920px plate.
            pos = ep25_tracking_group_positions(sc,MW.location("hospital","morgue_approach")["width"])
        elif not (rescue_return or rescue_reunion or rear_group) and not Z.is_cabin(sc["set"]):
            packed = (Z.pack_xs(sc["set"], [pos[c] for c in cast], min_gap=280.)
                      if explicit_group else Z.pack_xs(sc["set"], [pos[c] for c in cast]))
            for c, x_ in zip(cast, packed):
                pos[c] = x_
        _drv = (sc.get("drive") or ([c for c in cast if c == "nicol"] or list(cast)[:1]) or [None])[0]
        _seat_plan = Z.assign_seats(sc["set"], _drv, [o for o in cast if o != _drv]) if Z.is_cabin(sc["set"]) else {}
        actors = {}
        first_in = {c: i for i, c in enumerate(order_in)}
        for c in cast:
            x = pos[c]
            if c in entering:
                x = Z.entry_x(sc["set"], sil_tgt.get(c, pos[c]))
                if c in first_in:   # pick the side whose path crosses nobody already standing there
                    block = [pos[o] for o in cast if o != c and (o not in entering or first_in.get(o, 99) < first_in[c])]
                    lb = sum(1 for v in block if v < pos[c])
                    rb = sum(1 for v in block if v > pos[c])
                    if lb != rb:
                        cand = -220 if lb < rb else 2140
                        if cand == x or cand == Z.entry_x(sc["set"], sil_tgt.get(c, pos[c])):
                            x = cand
                elif c in sil_tgt:
                    order_s = list(sil_tgt)
                    tx_ = sil_tgt[c]
                    block = [pos[o] for o in cast if o != c and o not in entering] + \
                            [sil_tgt[o] for o in order_s[:order_s.index(c)]]
                    lb = sum(1 for v in block if v < tx_)
                    rb = sum(1 for v in block if v > tx_)
                    if lb != rb:
                        cand = -220 if lb < rb else 2140
                        if cand == x or cand == Z.entry_x(sc["set"], sil_tgt.get(c, pos[c])):
                            x = cand
            rest = REST.get(c, "idle")
            actors[c] = dict(x=x, gesture=rest, prop=_prop_for(c, rest),
                             expr=(sc.get("face_rest") or "normal") if c not in EX.GHOSTS else "normal")
            if explicit_group:
                actors[c]["scale"] = {4: 1.0, 5: 0.84, 6: 0.72}[len(cast)]
            _acts = apply_acts_scene(sc)          # BT-49: real activity animation for this character
            if _acts.get(c):
                actors[c]["act"] = _acts[c]
            if c in _seat_plan:   # BT-49 / t847u: driver = front seat at the wheel; passengers = front or rear
                Z.apply_seat(actors[c], _seat_plan[c])
            elif sc["set"] in CABIN_SETS:
                actors[c]["y"] = float(CABIN_SETS[sc["set"]].get("seated_y", 1000))
                actors[c]["pose"] = "sit"
            if actors[c].get("act") == "mancing":
                actors[c]["act_side"] = Z.face_water(sc["set"], actors[c]["x"], actors[c].get("y") or 1000)
            if sc["set"] in SK_SCALED:       # cutaway stairwell: smaller characters so both floors fit
                actors[c]["scale"] = SK_SCALED[sc["set"]]
                actors[c]["y"] = 1000
            if sc["set"] == "angkot_dalam" and c not in set(sc.get("drive") or []):
                sitting.add(c)
            if c in sitting:
                actors[c]["pose"] = "sit"
            if c in set(sc.get("drive") or []):
                actors[c]["pose"] = "drive"
            if sc["set"] == "angkot_dalam":
                import drama_sets_angkot as SA
                actors[c]["view"] = "back"          # rear-seat POV: seen from behind / 3-4
                actors[c]["look"] = "auto"
                actors[c]["turn"] = "auto"
                actors[c]["y"] = 1000
                # rear-bench passenger sits closer to camera (slightly larger, lower in the frame)
                drive = set(sc.get("drive") or [])
                others = [o for o in cast if o not in drive]
                if others and c == others[-1] and len(others) > 1:
                    actors[c]["y"] = 1088
                    actors[c]["scale"] = 1.22
        if "external_torch" in sc:
            from drama_yt import _REAR_CUTAWAY_POS,_REAR_CUTAWAY_Y,_rear_external_torch_contract
            _rear_external_torch_contract(sc,_epid,si)
            for c,x in _REAR_CUTAWAY_POS.items():
                actors[c].update(x=x,y=_REAR_CUTAWAY_Y[c],scale=.72)
                pos[c]=x
        occ = {c: a["x"] for c, a in actors.items()}   # where everybody actually is (entering = off screen)
        rest_of = lambda c: REST.get(c, "idle")  # noqa: E731
        beats = [("cam", "wide")]
        if not sc.get("run_continuation") and not panic_hard_cut:
            beats.append(("wait", 0.4))
        _fl = {"gedung_lantai1": "LANTAI 1", "gedung_lantai2": "LANTAI 2"}.get(sc["set"])
        if _fl:       # BT-40 t749u: every floor announces itself (lift plate) so the viewer knows where we are
            beats.append(("fx", "floor_label", None, 2.2, {"text": _fl, "wait": False}))
        safe = bool(ep.get("_safe_staging"))
        if safe and not explicit_group:   # satpam re-render: every walk ends on the walker's own slot (slots never overlap)
            for lst in [sc.get("steps") or [], sc.get("intro") or []] + [l.get("after") or [] for l in sc.get("lines", [])] + \
                       [l.get("before") or [] for l in sc.get("lines", [])]:
                for st_ in lst:
                    if isinstance(st_, dict) and st_.get("do") == "walk" and st_.get("to") not in ("off_left", "off_right"):
                        order = sorted(pos, key=pos.get)
                        nm = {1: ("center",), 2: ("left", "right"), 3: ("left", "center", "right")}[len(order)]
                        if st_.get("who") in order:
                            st_["to"] = nm[order.index(st_["who"])]
        comedy=sc.get("tuyul_comedy")
        if comedy=="escape":
            beats += [("fx","ghost",None,120.0,dict(x=1225,y=560,y1=560,size=1,mood="spooky",variant="tuyul",key_run=True,key_chase=True,ground_y=934,tease_then_run=True,chase_phase="escape",comedy_hold=True, key_rest_x=6585,key_rest_y=710))]
            beats += [("set",c,dict(expr="shock")) for c in ("bayu","suzuki")]
        elif comedy=="drop":
            pass
        elif silent and rear_group:
            from drama_yt import _rear_group_beats
            beats += _rear_group_beats(pos)
        elif silent:
            beats += ST.steps_to_beats(sc.get("steps", []), pos, rest_of, _prop_for, occ, max_total=30.0 if sc.get("long") else 12.0)
        else:
            beats += ST.steps_to_beats(sc.get("intro", []), pos, rest_of, _prop_for, occ, max_total=16.0)
        auto = {} if (silent or any(l.get("after") for l in sc.get("lines", []))) else ST.auto_reactions(sc.get("lines", []), cast)
        prev = None
        for li, l in enumerate(sc.get("lines", [])):
            c = l["who"]
            if comedy and (l.get("during_chase") or l.get("before_honde")):
                continue
            if comedy=="escape" and c=="tuyul_voice" and l.get("voice_only"):
                beats.append(("say",c,l["text"],dict(expr="scared",cam="wide",dir=l["dir"],visible_voice=True)))
                continue
            if ep25_chase and l.get("voice_only") is True and c in ("kunti","sundel_voice") and c not in pos:
                if list(cast)!=["bayu","suzuki"] or not l.get("before"):
                    raise ValueError("Ep25 apparition dialogue needs the authored paired reveal")
                beats += ST.steps_to_beats(l["before"], pos, rest_of, _prop_for, occ, max_total=10.0)
                beats.append(("say",c,l["text"],dict(expr="angry",cam="wide",dir=l["dir"],visible_voice=True)))
                if l.get("after"):
                    beats += ST.steps_to_beats(l["after"], pos, rest_of, _prop_for, occ, max_total=10.0)
                continue
            rear_voice = CR.rear_cutaway_voice_beat(ep, sc, si, li, l)
            if rear_voice is not None:
                if c in pos:
                    raise ValueError("Stationary Pocong belongs to the cutaway spirit layer")
                beats.append(rear_voice)
                continue
            if c not in pos:
                continue
            if l.get("enter") and not (-100 < occ.get(c, -999) < 2020):
                others = [v for k, v in occ.items() if k != c and -100 < v < 2020]
                tx = pos[c] if all(abs(pos[c] - v) >= ST.MIN_GAP for v in others) else ST.resolve_x("center", pos, c, occ)
                occ[c] = tx
                beats += [("cam", "wide"), ("walk", c, tx, 1.5)]
            if l.get("before"):
                prior = l["before"]
                for k, step in enumerate(prior):
                    if "approach" not in step:
                        continue
                    if (step["approach"] is not True or not quartet or sc["set"] != "rs_lorong"
                            or step.get("do") != "fx" or step.get("kind") != "inspection_door"
                            or step.get("label") != "rs-right-near" or step.get("who") != "suzuki"
                            or k != 1 or prior[0].get("who") != "suzuki"):
                        raise ValueError("Door approach is only for the practical right corridor doorway")
                    # Walk along the existing floor before reaching for the handle.
                    d = 1.10
                    x = float(occ["suzuki"]) + 62.0
                    if not 1500.0 <= x <= 1650.0:
                        raise ValueError("Door approach must finish clear of the opening")
                    beats += [("walk", "suzuki", x, d, False), ("wait", d)]
                    occ["suzuki"] = x
                clean_prior = [{k: v for k, v in step.items() if k != "approach"} for step in prior]
                staged_prior=ST.steps_to_beats(clean_prior,pos,rest_of,_prop_for,occ,max_total=10.0)
                if ep25_chase and (l.get("running_dialogue") is True or l.get("walking_dialogue") is True):
                    movement="run" if l.get("running_dialogue") else "walk"
                    if set(cast)!={"bayu","suzuki"} or len([b for b in staged_prior if b[0]==movement])!=2 or not staged_prior or staged_prior[-1][0]!="wait":
                        raise ValueError("Ep25 moving dialogue requires a two-character running stage")
                    # Run is nonblocking; the next say overlaps its first seconds.
                    # The scene finishes only after the movement duration, not mid-step.
                    run_duration=staged_prior[-1][1]
                    staged_prior=staged_prior[:-1]
                beats+=staged_prior
            if l.get("sfx"):
                beats.append(("sfx", l["sfx"]))
            emo, g = l["emo"], l["gesture"]
            if explicit_group or quartet or sc["set"] == "angkot_dalam" or l.get("cam") == "wide" or (sc.get("drive") and li % 3 == 1):
                cam = "wide"
            elif l.get("cam") == "two" and prev and prev != c:
                cam = ("two", c, prev)
            elif li % 6 == 5 and prev and prev != c:
                cam = ("two", c, prev)
            elif emo == "shock" or (emo == "angry" and li % 2 == 0):
                cam = ("close", c)
            else:
                cam = ("med", c)
            if safe and isinstance(cam, tuple) and cam[0] == "med":
                cam = "wide"
            o = dict(expr=emo if emo != "talk" else "normal", gesture=g, prop=_prop_for(c, g), cam=cam, dir=l["dir"])
            if str(l.get("beat") or "").lower() in EX.JOY_BEATS:
                o["joy"] = True   # explicit funny/happy beat: allowed to smile
            if l.get("inner"):   # t859u Tekotok-style inner voice / daydream: lips closed, '(dalam hati)' subtitle
                o["inner"] = True
                if l["gesture"] in ("explain", "talk_r", "talk_l", "both_out"):
                    o["gesture"] = "think_r"
                    o["prop"] = _prop_for(c, "think_r")
            if emo == "angry" and li % 3 == 0:
                beats.append(("fx", "anger", c, 2.6, {}))
            if emo == "worried" and li % 3 == 1:
                beats.append(("fx", "sweat", c, 2.6, {}))
            if "act" in l and sc["set"] not in CABIN_SETS:   # BT-49: activity starts/stops with this line
                beats.append(("set", c, {"act": l["act"] or None}))
            beats.append(("say", c, l["text"], o))
            if ep25_chase and (l.get("running_dialogue") is True or l.get("walking_dialogue") is True):
                beats.append(("wait", min(1.2,float(run_duration))))
            rest = REST.get(c, "idle")
            beats.append(("set", c, dict(gesture=rest, prop=_prop_for(c, rest))))
            extra = l.get("after") or ([auto[li]] if li in auto else [])
            if rescue_return and li==len(sc["lines"])-1:
                if extra!=sc["lines"][-1]["after"]:
                    raise ValueError("Rescue return movement missing")
                beats.append(("cam","wide"))
                for member in ("nicol","udin","iqbal","ara_hantu"):
                    beats.extend([("set",member,dict(expr="worried")),("run",member,pos[member]-3100.,8.,False)])
                beats.append(("wait",8.))
            elif extra:
                beats += ST.steps_to_beats(extra, pos, rest_of, _prop_for, occ, max_total=10.0)
            if l.get("exit"):
                off = -260 if pos[c] < 960 else 2180
                occ[c] = off
                beats += [("cam", "wide"), ("walk", c, off, 1.6, False)]
            if li in flashes:
                holder, device = flashes[li]
                g, prop = ("point_r", "senter") if device == "torch" else ("phone_low", "phone")
                beats.extend([("set", holder, {"gesture": g, "prop": prop}),
                              ("fx", "flashlight_on", holder, 0.1, {"device": device}),
                              ("wait", 0.9 if device == "torch" else 1.7)])
            prev = c
        if comedy in ("escape","drop"):
            extra=ST.steps_to_beats(sc["steps"],pos,rest_of,_prop_for,occ,max_total=30.0)
            speech=[l for l in sc["lines"] if l.get("during_chase")]
            if len(speech)!=1:raise ValueError("One timed chase exclamation required")
            l=speech[0]; c=l["who"]
            # Run shout overlays the already-started strides. Child phrase starts at
            # the visible startle after Honde's bass, before the wall impact.
            if comedy=="escape":
                ix=next(i for i,b in enumerate(extra) if b[:2]==("sfx","tuyul_comedy_run"))+1
            else:
                ix=next(i for i,b in enumerate(extra) if b==("wait",.62))
            extra.insert(ix,("say",c,l["text"],dict(expr=l["emo"],cam="wide",dir=l["dir"],nonadvance=True,visible_voice=c=="tuyul_voice")))
            if comedy=="drop":
                lead=[l for l in sc["lines"] if l.get("before_honde")]
                if len(lead)!=1:raise ValueError("Honde cue needs a single question before the visible angkot")
                l=lead[0]; j=next(i for i,b in enumerate(extra) if b[:2]==("sfx","honde_bass_vocal"))+1
                # A brief instrumental approach is audible before Bayu speaks.
                # Consume the same amount of the planned wait; the car, run
                # and DBUK remain at their exact previously tested times.
                if extra[j][0]!="wait" or extra[j][1]<.45:raise ValueError("Honde lead needs a real approach beat")
                extra[j:j+1]=[("wait",.45),("say",l["who"],l["text"],dict(expr="shock",cam="wide",dir=l["dir"],nonadvance=True,lead_question=True)),("wait",extra[j][1]-.45)]
            beats += extra
        travel = [b for b in beats if b[0] == "travel_card"]
        beats = [b for b in beats if b[0] != "travel_card"]
        boarded = any(b[0] == "fx" and b[1] == "angkot_door" for b in beats)
        if si == len(ep["scenes"]) - 1 and not travel:
            beats += [("sfx", "whoosh"), ("wait", 0.3), ("fx", "bersambung", None, 3.0, {}), ("wait", 2.2)]
        elif not boarded and not travel and not ep["scenes"][si + 1].get("run_continuation"):
            beats += [("sfx", "whoosh"), ("wait", 0.25)]
        # else: hard cut (door closed -> interior) or a black travel card is the transition; no linger
        if sc.get("group_entry"):
            if not (silent and sc.get("arc_blackout") and (sc["set"]=="rs_lobi" or (sc["set"]=="rs_lorong" and sc.get("rail_camera")))
                    and set(actors)=={"bayu","iqbal","nicol","suzuki"}):
                raise ValueError("Group entry requires the four hospital arrivals")
            pan_depth = tracked_group and isinstance(sc["rail_camera"], dict) and sc["rail_camera"].get("pan_left") is True
            walk_dur, travel_x = (8.05, -95.0) if pan_depth else (1.9, 105.0)
            beats=[("cam","wide"),("wait",.3)]+[("walk",c, float(actors[c]["x"])+travel_x,walk_dur,False) for c in cast]+[("wait",walk_dur),("wait",0.4 if pan_depth else 1.15)]
        beats = ST.stage_sfx(beats, cast, sc["set"])   # BT-40: every SFX gets its visible action
        beats = EX.apply_beats(beats, sc.get("face_rest"))   # t861u: no default smile in scary scenes / while running
        if sc["set"] in CABIN_SETS:        # BT-49: fixed camera inside the MPV (windows + dashboard line up)
            beats = [("cam", "wide") if b[0] == "cam" else b for b in beats]
        if sc.get("arc_blackout") and len(actors)==4 and not sc.get("run_continuation"):
            beats=[(b[0],b[1],b[2],dict(b[3],cam="wide")) if b[0]=="say" else ("cam","wide") if b[0]=="cam" else b for b in beats]
        if quartet or sc["set"] in SK_SCALED or sc.get("review_wide_camera"):  # keep the cast visible for a flagged scene
            beats = [("cam", "wide") if b[0] == "cam" else
                     (b[0], b[1], b[2],dict(b[3],cam="wide")) if b[0]=="say" else b for b in beats]
        if sc.get("world") and sc.get("review_wide_camera"):
            beats=[("cam","wide") if b[0]=="cam" else (b[0],b[1],b[2],dict(b[3],cam="wide")) if b[0]=="say" else b for b in beats]
        scn = dict(bg=sc["set"], grade=grade, music=music, actors=actors, beats=beats)
        if sc.get("side_hall"):
            hall=sc["side_hall"]
            if sc["set"]!="rs_lorong" or not sc.get("arc_blackout") or set(actors)!={"bayu","suzuki"}:
                raise ValueError("Side hall requires the two Bayu rescuers in a dark corridor")
            scn["side_hall"]=dict(hall)
        if flashes:
            scn["flashlight_only"] = True
            scn["hard_cut"] = True
        if "outage_lights" in sc:
            lights = sc["outage_lights"]
            if (sc["set"] not in ((("rs_lorong", "rs_kamar_mayat", "rs_lobi", "rs_bangsal", "loker_rs", "loker_rs_open") + __import__("drama_sets_rs_stock").STOCK_IDS) if sc.get("arc_blackout") else ("rs_lorong", "rs_kamar_mayat")) or flashes or sc.get("ride")
                    or not isinstance(lights, dict) or (not lights and not sc.get("arc_blackout")) or not set(lights) <= set(actors)
                    or any(device not in ("torch", "phone") for device in lights.values())):
                raise ValueError("Invalid portable lights for an unpowered hospital scene")
            scn["outage_lights"] = dict(lights)
            if sc.get("arc_blackout"): scn["arc_blackout"] = True
            scn["hard_cut"] = True
        if "iqbal_wide_torch" in sc:
            if sc["iqbal_wide_torch"] is not True or not (flashes or scn.get("outage_lights")):
                raise ValueError("Wide Iqbal beam requires practical outage lighting")
            scn["iqbal_wide_torch"] = True
        if "rail_camera" in sc:
            rail = sc["rail_camera"]
            if (sc["set"] != "rs_lorong" or not silent or sc.get("ride")
                    or not isinstance(rail, dict) or set(rail) not in ({"follow", "zoom"}, {"follow", "zoom", "pan_left", "walk_into_depth"})
                    or ("pan_left" in rail and (rail["pan_left"] is not True or rail.get("walk_into_depth") is not True or not tracked_group
                           or rail.get("zoom") != 1.12 or [a["x"] for a in actors.values()] != [285, 665, 1045, 1425]))
                    or not isinstance(rail["follow"], str) or rail["follow"] not in actors
                    or type(rail["zoom"]) not in (int, float) or not 1.10 <= rail["zoom"] <= 1.25):
                raise ValueError("Invalid opt-in flat corridor camera")
            if not any(b[0] == "walk" and b[1] == rail["follow"] for b in beats):
                raise ValueError("Flat corridor camera requires a real walking lead")
            scn["rail_camera"] = dict(rail)
        if "pov_insert" in sc:
            import drama_corridor_pov as POV
            spec = POV.validate(sc["pov_insert"], actors, corridor=sc["set"] == "rs_lorong",
                                silent=silent, practical_lights=bool(flashes or scn.get("outage_lights")),
                                incompatible=bool(sc.get("ride") or sc.get("rail_camera") or
                                                  sc.get("run_continuation") or travel or
                                                  si + 1 == len(ep["scenes"]) or
                                                  any(b[0] == "run" for b in beats)))
            # After the acted 2D beats; return briefly to the same angle before cutting.
            # Carry the native score/room tone straight through without creating new speech.
            if beats[-2:] == [("sfx", "whoosh"), ("wait", 0.25)]:
                beats = beats[:-2]
            scn["beats"] = beats + [("fx", "corridor_pov", spec["actor"], spec["seconds"], spec),
                                     ("wait", spec["seconds"] + .70), ("sfx", "whoosh"), ("wait", .25)]
        if flashes or scn.get("outage_lights"):
            # Back the characters into the corridor, leaving foreground room for the moving beams.
            for actor in actors.values():
                actor["y"] = 934
                actor["scale"] = float(actor.get("scale") or 1.0) * .84
        if sc.get("rescue_reveal_udin"):
            if sc.get("set")!="loker_rs" or not sc.get("rescue_shoe_outside"):
                raise ValueError("Udin reveal requires the closed rescue locker")
            scn["rescue_reveal_udin"]=True
        if sc.get("rescue_recovery"):
            # Correct placement on the existing stool, facing camera. Persist flags.
            if "udin" not in actors or sc.get("set")!="loker_rs_open":
                raise ValueError("Invalid recovery staging")
            actors["udin"].update(x=1071.0,y=906.0,pose="sit",gesture="idle",prop=None)
            scn["beats"]=[("cam","wide") if b[0]=="cam" else (b[0],b[1],b[2],dict(b[3],cam="wide")) if b[0]=="say" else b for b in scn["beats"]]
            scn["rescue_recovery"]=True
        if "ara_hantu" in actors and (ep.get("arc") or {}).get("id")=="arc_selamatkan_udin":
            actor=actors["ara_hantu"]
            actor["scale"]=float(actor.get("scale") or 1.0)*(.70 if _epid=="ep26" else .45)
        if sc.get("ara_without_doll"):
            if (ep.get("id")!="ep25" and not CR.is_revision(ep)) or "ara_hantu" not in actors:
                raise ValueError("Unrecovered Ara prop is only valid in the ep25 cast")
            scn["ara_without_doll"]=True
        if sc.get("rescue_doll_outside"):
            if not ((ep.get("id")=="ep25" and sc.get("set")=="loker_rs")
                    or (CR.is_revision(ep) and sc.get("set") in ("loker_rs","loker_rs_open"))):
                raise ValueError("Unrecovered doll belongs at the fixed rescue locker")
            scn["rescue_doll_outside"]=True
        if sc.get("rescue_doll_transfer") is True:
            expected={"initial":"brown_doll_purple_ribbon_on_floor","after_line":2,"result":"ara_hantu_holds_doll"}
            if (_epid!="ep26" or si!=11 or sc.get("set")!="loker_rs_open"
                    or sc.get("props_timeline")!=expected or not sc.get("ara_without_doll")
                    or not sc.get("rescue_doll_outside") or set(actors)!={"iqbal","nicol","udin","ara_hantu"}):
                raise ValueError("Invalid locked Bayu24 doll handoff")
            # Insert one explicit action immediately after the owner's third line.
            matches=[i for i,b in enumerate(scn["beats"]) if b[0]=="say"]
            if len(matches)!=4 or scn["beats"][matches[2]][1]!="nicol":
                raise ValueError("Bayu24 missing authored doll handoff line")
            ins=matches[2]+1
            scn["beats"][ins:ins]=[("cam","wide"),("fx","rescue_doll_transfer","nicol",3.0,{}),("wait",3.0)]
            scn["beats"]=[("cam","wide") if b[0]=="cam" else (b[0],b[1],b[2],dict(b[3],cam="wide")) if b[0]=="say" else b for b in scn["beats"]]
            actors["ara_hantu"]["scale"]=max(.70,float(actors["ara_hantu"].get("scale",1.)))
            scn["rescue_doll_transfer"]=True
        for key in ("rescue_shoe_outside","udin_missing_left_shoe"):
            if key in sc:
                if type(sc[key]) is not bool:
                    raise ValueError("Rescue shoe continuity flags must be boolean")
                if key=="rescue_shoe_outside" and sc[key] and sc["set"] not in ("loker_rs","loker_rs_open"):
                    raise ValueError("Loose left shoe is only allowed beside the rescue locker")
                scn[key]=sc[key]
        if (cfg or {}).get("soundscape_v1", True):
            text = [sc.get(key) or "" for key in ("card", "action", "desc")]
            text += [str(line.get("text") or "") for line in sc.get("lines") or []]
            scn["sound_context"] = dict(mood=str(sc.get("mood") or "").lower(),
                                        genre=str(sc.get("genre") or "").lower(),
                                        horror_audio=sc.get("horror_audio"),
                                        phone_funkot=sc.get("phone_funkot"),
                                        text=" ".join(map(str, text))[:2000])
        if sc.get("face_rest"):
            scn["face_scary"] = True   # t861u: producer face gate checks the whole scene, not only ghost / run moments
        if sc.get("ride"):
            scn["ride"] = sc["ride"]
            scn["beats"] = [("cam", "wide") if b[0] == "cam" else b for b in beats]
        if boarded and not travel:
            scn["hard_cut"] = True
        if sc.get("world"):
            scn["world"]=MW.validate_scene(sc)
        scn["source_scene"] = si
        if "external_torch" in sc:
            from drama_yt import _rear_external_torch_contract
            _rear_external_torch_contract(sc,_epid,si)
            scn["external_torch"]=dict(sc["external_torch"])
            scn["ghost_motion"]=dict(sc["ghost_motion"])
        if _epid == "ep26" and si in range(5) and sc.get("bait_phone_carry") is True:
            scn["bait_phone_carry"] = True
        if _epid == "ep26" and si == 4 and sc.get("bait_lights_off_at_stop") is True:
            scn["bait_lights_off_at_stop"] = True
        if sc.get("bait_pair_world") is True:
            if _epid!="ep26" or si not in range(1,8):
                raise ValueError("Invalid Bayu24 paired route marker")
            scn["bait_pair_world"]=True
        if rescue_return: scn["rescue_return_route"]=True
        if rescue_reunion: scn["rescue_reunion_route"]=True
        if rear_group: scn["rear_group_route"]=True
        if rescue_return or rescue_reunion or rear_group:
            # Physical actor proportions stay identical across the join.
            for c in actors:
                actors[c]["scale"]=.72*(.70 if c=="ara_hantu" else 1.)
            if rear_group:_rear_group_source_contract(sc,_epid,si)
            else:_rescue_return_source_contract(sc,_epid,si)
        if group_approach: scn["hospital_follow_group"]=True
        if group_approach and sc.get("hide_all_torches"): scn["hide_all_torches"]=True
        CR.assert_staged_dialogue(ep, sc, scn["beats"], si)
        scenes.append(scn)
        if ep25_chase and sc.get("entry_door_transition") is True:
            scenes.append(dict(kind="card",style="black",bg=sc["set"],dur=.78,text="",sfx="hall_door_open_recorded"))
        for tr in travel:
            scenes.append(dict(kind="card", style="black", bg=sc["set"], dur=tr[2], text=tr[1], music=music or None))
        if si == 0 and cold and not sc.get("side_hall"):
            scenes.append(dict(kind="title", bg=sc["set"], grade=grade, dur=2.3, music=music))
    try:   # t874u: chase runs travel - exit this set, enter the next one running (never run in place)
        import drama_run_gate as RG
        for _n in RG.stage_transitions(scenes, ep):
            print(f"  run-gate: {_n}")
    except Exception as _e:  # noqa - the gate below still rejects a run that stays in one set
        print(f"  run-gate staging skipped: {type(_e).__name__}: {_e}")
    last = ep["scenes"][-1]
    allc = list(dict.fromkeys([_SER.info(cfg)["host"]] + [l["who"] for s in ep["scenes"] for l in s.get("lines", [])]))
    scenes.append(dict(kind="end", bg=last["set"], dur=5.0, arc_blackout=bool(last.get("side_hall")),
                       music=(last.get("music") or first_track) if legacy_score else None))
    voices = {c: (roster[c]["voice"], roster[c]["voice_style"]) for c in allc}
    # Keep the missing-person reveal intact through the CTA in this hospital episode.
    end_cast = [c for c in allc if c not in ("tuyul_voice","sundel_voice")][:4]
    if ep.get("id")=="ep25" and ep.get("story_revision")=="rescue-crossover-v8-bayu23-owner-long-chase":
        end_cast = [c for c in last.get("cast",[]) if c in allc][:4]
    if ep.get("story_revision") == "rescue-bridge-v1-bayu-20":
        end_cast = [c for c in last.get("cast", []) if c in allc and c != "udin"][:4]
    end = dict(title=ep["end_question"], sub="Tulis jawabanmu di kolom komentar!",
               cast=[(c, ("happy", "smug", "worried", "shock")[i % 4]) for i, c in enumerate(end_cast)])
    nxt = "TAMAT! Cerita baru segera dimulai!" if ep.get("final") else "Nantikan episode berikutnya!"
    src = (
        "# AUTO-GENERATED by drama_auto_produce.py from drama_auto/episodes/ep%02d.json - do not edit by hand\n" % num
        + f"SERIES = {json.dumps(_SER.info(cfg)['series'])}\nTITLE = {json.dumps(ep['title'], ensure_ascii=False)}\n"
        + f"PART = {json.dumps(f'EPISODE {_public_num(ep, num)}')}\nCONT = {('TAMAT' if ep.get('final') else 'BERSAMBUNG...')!r}\nLOGO = {_SER.info(cfg)['logo']!r}\nVOICE_ENGINE = 'gemini'\nNEXT = {nxt!r}\n"
        + f"TITLE_CAST = {_title_cast(allc)!r}\nVOICES = {voices!r}\nEND = {end!r}\nEPISODE = {scenes!r}\n")
    path.write_text(src, encoding="utf-8")
    return path


def lines_by_char(ep):
    out = {}
    for sc in ep["scenes"]:
        for l in sc.get("lines", []):
            out.setdefault(l["who"], [])
            if (l["text"], l["dir"]) not in out[l["who"]]:
                out[l["who"]].append((l["text"], l["dir"]))
    return out


# ------------------------------------------------------------------ voices
def asr_check(epid, by, dest, G, log=print):
    """Re-ASR every cached/archived line wav of the episode and delete mismatches (they are regenerated
    one per request). Results are cached by wav hash in <audio>/asr_verified.json so each take is
    transcribed once. Returns the list of rejected (cid, text, reason)."""
    import hashlib
    vfile = dest / "asr_verified.json"
    seen = jload(vfile, {}) or {}
    rejected = []
    for cid, items in by.items():
        texts = [t for t, _ in items]
        for t in texts:
            p = G.line_path(cid, t)
            if not p.exists():
                continue
            h = hashlib.sha1(p.read_bytes()).hexdigest()[:16]
            rec = seen.get(p.name)
            if rec and rec.get("sha") == h and rec.get("ok"):
                continue
            try:
                ok, sc, why = G.verify_line(G._read(p), t, texts)
            except Exception as e:  # noqa  (whisper missing/broken must not delete good audio)
                log(f"  ASR check skipped ({type(e).__name__})")
                return rejected
            seen[p.name] = dict(sha=h, ok=ok, score=round(sc, 2), cid=cid)
            if not ok:
                log(f"  ASR check: {cid} line rejected ({why}) -> regenerate alone: {t[:40]!r}")
                rejected.append((cid, t, why))
                _keep_take(p)
                _keep_take(dest / p.name)
    jsave(vfile, seen)
    return rejected


def visual_before_voice(epid, ep, roster, cfg):
    # No real TTS or audio quota is used; this is a separate visual verification.
    # Keep the authored episode immutable until the check has passed.
    import copy
    from tools import drama_visual_preflight as PV
    try:
        result=PV.run(copy.deepcopy(ep),roster,cfg,OUT/f"{epid}_visual_preflight")
    except Exception as exc:
        raise SatpamHold(epid,[f"PREFLIGHT VISUAL (0 Gemini): {type(exc).__name__}: {exc}"]) from exc
    log(f"  visual preflight {epid}: {result['sampled_frames']} frames, 0 Gemini requests; continue only with verified voice cache")
    return result

def voices_stage(epid, ep, roster, cfg, budget):
    CR.assert_render_ready(ep)
    import drama_v3_tts as G
    import drama_keys
    keys = drama_keys.gemini_key_names(cfg.get("tts_keys", []), cfg.get("tts_keys_disabled", []))
    log(f"  Gemini keys available: {len(keys)} ({', '.join(keys)})")
    dest = AUDIO / epid
    dest.mkdir(parents=True, exist_ok=True)
    by = lines_by_char(ep)
    import drama_voice_identity as VI
    VI_contract = {}
    for cid, items in by.items():
        character = roster.get(cid) or {}
        for t, direction in items:
            expected = VI.identity(cid, character.get("voice"), character.get("voice_style"),
                                   t, G.delivery_class(direction))
            previous = VI_contract.setdefault((cid, t), expected)
            if previous != expected:
                raise ValueError(f"kunci suara: {cid} memakai teks sama untuk dua register")
    bank = VI.bank_index(AUDIO)
    # Incomplete proof or an old voice is kept for review, never relabeled.
    for (cid, t), expected in VI_contract.items():
        p = G.line_path(cid, t)
        if VI.matches(p, expected):
            continue
        if p.is_file():
            VI.archive_previous(p)
        archived = dest / p.name
        if not VI.copy_verified(archived, p, expected) and not G.protected_phrase(t):
            if VI.from_bank(bank, p, expected, exclude=dest):
                log(f"  voice bank: bukti suara cocok; reused {cid}")
    # ASR re-check of every finished line (BT-40): the wav must say ITS line, not a neighbour's.
    alone = {c for c, _, _ in asr_check(epid, by, dest, G, log)}
    # Voice QA on lines already on disk: reject whisper-bleed, hiss, or too-long takes (never keep bad audio)
    import drama_audio_qa as QA
    for cid, items in by.items():
        for t, d in items:
            p = G.line_path(cid, t)
            if not p.exists():
                continue
            x = G._read(p)
            drop = False
            if not G.delivery_ok(d, x):
                log(f"  QA: {cid} line is whispered but not marked whisper -> discard and regenerate: {t[:40]!r}")
                drop = True
            else:
                probs, dur, db = QA.line_audio_problems(t, x, G.SR_G)
                if probs:
                    log(f"  QA: {cid} reject cached line ({'; '.join(probs)}): {t[:40]!r}")
                    drop = True
            if drop:
                _keep_take(p)
                _keep_take(dest / p.name)
    report = {}
    for cid, items in by.items():
        missing = [(t, d) for t, d in items if not G.line_path(cid, t).exists()]
        if not missing:
            continue
        # A zero cap lets the current episode finish on any remaining key.
        left = len(missing) if budget == 0 else budget - len(getattr(G, "SUCCESS", G.REQUESTS))
        if left <= 0 or len(G.DEAD_KEYS) >= len(keys):
            log(f"  quota/budget exhausted; {cid}: {len(missing)} lines wait for the next run")
            break
        take = missing[: left * 7]
        voice, persona = roster[cid]["voice"], roster[cid]["voice_style"]
        log(f"  {cid} ({voice}): generating {len(take)} of {len(missing)} missing lines")
        res = G.gen_lines(cid, voice, persona, take, keyvars=tuple(keys), max_per_req=1 if cid in alone else int(cfg.get("tts_lines_per_request", 7)), log=log, identity_lock=True)
        report[cid] = res
    # archive (committed) + count missing
    missing_total, low = 0, []
    status_of = {(cid, t): st for cid, rows in report.items() for t, st, _ in rows}
    for cid, items in by.items():
        nm = (roster.get(cid) or {}).get("name") or cid
        for k, (t, _) in enumerate(items, 1):
            p = G.line_path(cid, t)
            expected = VI_contract[(cid, t)]
            archive = dest / p.name
            if VI.matches(p, expected):
                if not VI.matches(archive, expected) or VI.sha256(archive) != VI.sha256(p):
                    if not VI.copy_verified(p, archive, expected):
                        raise RuntimeError(f"kunci suara: bukti arsip gagal untuk {cid}")
                st = status_of.get((cid, t), "bank/cache")
                log(f"  {nm} suara {k}/{len(items)} OK ({st})")
            else:
                missing_total += 1
                log(f"  {nm} suara {k}/{len(items)} BELUM ({status_of.get((cid, t), 'menunggu kuota')})")
        for t, st, sc in report.get(cid, []):
            if sc is not None and sc < 0.35:
                low.append(dict(cid=cid, text=t, asr_score=sc))
    # verify the takes made in this run too (gen-time gate already ran; this records asr_verified.json)
    late = asr_check(epid, by, dest, G, log)
    missing_total += len(late)
    bad = sum(1 for cid, items in by.items() for t, d in items
              if G.line_path(cid, t).exists() and not G.delivery_ok(d, G._read(G.line_path(cid, t))))
    nwh = sum(1 for items in by.values() for t, d in items if G.delivery_class(d) == "whisper")
    log(f"  delivery QA: {nwh} lines marked whisper, {bad} unmarked lines whispered (must be 0)")
    if bad:
        missing_total += bad
    return missing_total, low, len(G.REQUESTS)


# ------------------------------------------------------------------ render + QA + thumbnail
def episode_voice_proof(ep, roster, G):
    import drama_voice_identity as VI
    records = []
    for cid, items in lines_by_char(ep).items():
        character = roster.get(cid) or {}
        for t, d in items:
            expected = VI.identity(cid, character.get("voice"), character.get("voice_style"),
                                   t, G.delivery_class(d))
            p = G.line_path(cid, t)
            if not VI.matches(p, expected):
                raise ValueError(f"kunci suara: {cid} belum punya rekaman dengan identitas terverifikasi")
            records.append(dict(expected, wav_sha256=VI.sha256(p)))
    import hashlib
    signature = hashlib.sha256(json.dumps(records, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return dict(voice_identity_policy=VI.POLICY, voice_contract_sha256=VI.contract_id(),
                voice_takes_sha256=signature, voice_identity_lines=len(records))


def ffprobe_dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                                capture_output=True, text=True).stdout.strip() or 0)


def loudness(p):
    r = subprocess.run(["ffmpeg", "-i", str(p), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True)
    for ln in reversed(r.stderr.splitlines()):
        if ln.strip().startswith("I:"):
            return float(ln.split()[1])
    return None


def thumbnail(ep, num, out):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    import drama_rig as R
    import drama_sets as S
    import drama_sets_extra  # noqa: F401  (registers extra sets)
    W, H = 1920, 1080
    layout = title_pool.choose_layout(f"{num}:{ep.get('yt_title') or ep.get('title') or ''}", n=3)
    ep["thumb_layout"] = layout
    sc = max(ep["scenes"], key=lambda s: len(s.get("lines", [])))
    bg = S.plate(sc["set"], 1.0).copy().resize((W, H)).filter(ImageFilter.GaussianBlur(3))
    d = ImageDraw.Draw(bg, "RGBA")
    d.rectangle([0, 0, W, H], fill=(20, 10, 30, 50 if sc.get("time") != "night" else 120))
    for r, a in ((900, 40), (650, 50), (420, 60)):
        cy = H * (0.55 if layout == 2 else 0.62)
        d.ellipse([W * 0.5 - r, cy - r * 0.7, W * 0.5 + r, cy + r * 0.7], fill=(255, 200, 80, a))
    cnt = {}
    for s in ep["scenes"]:
        for l in s.get("lines", []):
            # A speech-only apparition is not an ordinary character rig.
            if l.get("voice_only") is True:
                continue
            cnt[l["who"]] = cnt.get(l["who"], 0) + 1
    import drama_satpam as SP
    import drama_fx_extra as FXX
    ghosts = [c for c in cnt if c in SP.GHOSTS]
    # t713u: the ghost is never drawn on a thumbnail - she only appears as a shadow with '??'.
    _host = _SER.info()["host"]
    if _host not in cnt and cnt:
        _host = "bayu" if "bayu" in cnt else max(cnt, key=cnt.get)
    other = [c for c in sorted(cnt, key=cnt.get, reverse=True) if c != _host and c not in SP.GHOSTS][:2 - bool(ghosts)]
    ppu = 11.5
    poses = [("angry", "point_r", 1.0), ("worried", "scratch_r", -1.0)]
    # Shift characters slightly per layout so thumbs don't share one pose frame.
    bayu_x = {0: 450, 1: 520, 2: 1280}[layout]
    other_xs = {0: (1440, 980), 1: (1500, 1100), 2: (480, 820)}[layout]
    bayu_y = 1190 if layout != 2 else 1180
    for i, c in enumerate(other):
        ex, g, lk = poses[i]
        x = other_xs[i]
        st = dict(expr=ex, hands=R.GESTURES[g], look=-1.0, turn=-0.35)
        if g == "scratch_r":
            st["arm_front"] = (True, False)
        R.draw_character(bg, c, ppu * (0.95 if i == 0 else 0.8), x, 1200, st)
    if ghosts:
        gx = other_xs[1] if other else other_xs[0]
        FXX.ghost_silhouette(bg, ghosts[0], ppu * 0.9, gx, 1200, blur=10)
    _hst = dict(prop=_SER.info()["host_prop"]) if _host == _SER.info()["host"] and _SER.info()["host_prop"] else {}
    R.draw_character(bg, _host, ppu * 0.92, bayu_x, bayu_y, dict(**_hst, expr="scared" if ghosts else "shock",
                                                              hands=R.GESTURES["phone_r" if _hst else "point_r"],
                                                              look=1.0 if layout != 2 else -1.0, turn=0.35 if layout != 2 else -0.25))
    d = ImageDraw.Draw(bg, "RGBA")
    fonts = [
        str(S.FONT_SIGN),
        str(Path(S.FONT_SIGN).parent / "Poppins-ExtraBold.ttf"),
        str(Path(S.FONT_SIGN).parent / "Poppins-Bold.ttf"),
    ]
    F = fonts[layout] if Path(fonts[layout]).is_file() else str(S.FONT_SIGN)
    fills = [(255, 220, 60), (255, 255, 255), (255, 214, 170)]
    fill = fills[layout]

    def txt(xy, s, size, col, stroke=14, anchor="mm"):
        fnt = ImageFont.truetype(F, size)
        while d.textlength(s, font=fnt) > W - 120 and size > 60:
            size -= 6
            fnt = ImageFont.truetype(F, size)
        d.text(xy, s, font=fnt, fill=col, anchor=anchor, stroke_width=stroke, stroke_fill=(20, 14, 18))

    _si = _SER.info()
    label = f"{_si['logo']} EPS. {num}"
    _bf, _bt = tuple(_si["badge_fill"]), tuple(_si["badge_text"])
    if layout == 0:
        txt((W / 2, 125), ep["thumb_text"], 140, fill)
        d.rounded_rectangle([40, 950, 640, 1050], radius=26, fill=_bf, outline=(20, 14, 18), width=7)
        txt((340, 1000), label, 50, _bt, 5)
    elif layout == 1:
        # Bottom title bar, badge top-left, different type.
        d.rectangle([0, 820, W, H], fill=(12, 10, 18, 200))
        txt((W / 2, 920), ep["thumb_text"], 120, fill)
        d.rounded_rectangle([40, 40, 640, 140], radius=26, fill=_bf, outline=(20, 14, 18), width=7)
        txt((340, 90), label, 50, _bt, 5)
    else:
        # Left-stacked title, characters on the right.
        d.rectangle([0, 0, 820, H], fill=(12, 10, 18, 140))
        txt((60, 200), ep["thumb_text"], 110, fill, anchor="lt")
        d.rounded_rectangle([40, 950, 700, 1050], radius=26, fill=(20, 14, 18), outline=_bf, width=7)
        txt((370, 1000), label, 50, _bf, 5)
    bg = bg.convert("RGB")
    bg.resize((1280, 720), Image.LANCZOS).save(out)
    return out



class SatpamHold(RuntimeError):
    """The satpam QA gate refused the episode: it is NOT queued/uploaded; reasons are logged + alerted."""
    def __init__(self, epid, reasons):
        super().__init__(f"satpam hold {epid}: {reasons[:4]}")
        self.reasons = reasons


def make_episode_short(epid, out_id, ep, pub_n, cfg, mp4, marks, write_meta=True, voice_proof=None):
    try:   # Short/Reel cut from the funny moment (no TTS); failure must never block the episode
        import drama_auto_short as SH
        sp = OUT / f"short_{out_id}.mp4"
        info = SH.make_short(ep, pub_n, mp4, marks, sp, log=log)
        hook = info["hook"].title()
        sid = f"short_{out_id}"
        smeta = dict(episode_id=sid, source_episode=epid if write_meta else out_id, kind="short",
                     title=f"{hook} | {_SER.info(cfg)['series']} Eps. {pub_n} #Shorts"[:100],
                     description=(f"{ep['description']}\n\nEpisode lengkap: {{FULL_URL}}\n\n"
                                  + _SER.info(cfg)["short_about"] + "\n#Shorts " + _SER.info(cfg)["hashtags"] + " #kartunlucu"),
                     tags=list(dict.fromkeys(["Shorts"] + list(_SER.info(cfg)["series_tags"])[:1] + ["kartun lucu", "komedi indonesia"]
                                             + [t for t in ep.get("tags", []) if isinstance(t, str)]))[:15],
                     playlist=_SER.info(cfg)["short_playlist"], window=info)
        smeta.update(voice_proof or {})
        if ep.get("story_revision"):
            smeta["story_revision"] = ep["story_revision"]
        smeta.update(Score.stamp(sp))
        jsave(A / "meta" / f"{sid}.json", smeta)
        return sp
    except Exception as e:  # noqa
        log(f"  WARN short not made: {type(e).__name__}: {e}")
    return None


def refill_shorts(assets, pub, cfg):
    published = {row["episode_id"] for row in pub.get("videos", [])}
    ready = {Path(name).stem for name in assets if re.fullmatch(r"short_ep[0-9]+[.]mp4", name)
             and short_meta_current(Path(name).stem, Score.read_meta(A / "meta" / f"{Path(name).stem}.json"), A / "meta")}
    available = int(cfg.get("max_short_backlog", 10)) - len(ready - published)
    if available <= 0:
        return
    from tempfile import TemporaryDirectory

    episodes = sorted(
        (Path(name).stem for name in assets if re.fullmatch(r"ep[0-9]+[.]mp4", name)),
        key=lambda episode: int(episode[2:]),
    )
    for epid in episodes:
        sid = f"short_{epid}"
        if (sid in ready or sid in published or EN.is_withdrawn(epid, cfg, pub)
                or has_publish_hold(A / "meta", epid)):
            continue
        source_meta = Score.read_meta(A / "meta" / f"{epid}.json")
        if not production_meta_current(source_meta):
            continue
        script = EPS / f"{epid}.json"
        marks = f"{epid}_marks.json"
        if not script.is_file() or marks not in assets:
            continue
        with TemporaryDirectory(prefix="short-refill-") as directory:
            folder = Path(directory)
            gh("release", "download", QUEUE_TAG, "-p", f"{epid}.mp4",
               "-p", marks, "-D", directory)
            if not production_meta_current(source_meta, folder / f"{epid}.mp4"):
                log(f"{epid}: release source does not match the current no-legacy-score render; no Short refill.")
                continue
            short = make_episode_short(
                epid, epid, jload(script), EN.public_eps_number(epid, cfg=cfg, pub=pub),
                cfg, folder / f"{epid}.mp4", folder / marks,
                voice_proof={k:v for k,v in source_meta.items() if k.startswith("voice_")},
            )
            if short is None:
                continue
            gh("release", "upload", QUEUE_TAG, str(short), "--clobber")
            assets.add(short.name)
            available -= 1
            if available <= 0:
                break


def finish_episode(epid, num, ep, roster, cfg, offline, release_name=None, write_meta=True,
                   make_short=True, require_short=False, *, queue_release=True):
    CR.assert_render_ready(ep)
    import importlib
    import drama_audio_qa as QA
    import drama_v3_tts as G
    out_id = release_name or epid
    build = ROOT / "drama_auto_build"
    build.mkdir(exist_ok=True)
    (build / "__init__.py").write_text("")
    OUT.mkdir(exist_ok=True)
    # ---- SATPAM gate, part 1 (script + audio): auto-fix staging/continuity, then (a)(c)(d) must pass
    import drama_satpam as SP
    names = {c: roster[c]["name"] for c in roster}
    try:
        import drama_world as Wd
        places = {p_["id"]: p_["name"] for p_ in Wd.bible().get("places", [])}
    except Exception:  # noqa
        places = {}
    # ---- BT-49 PRODUCER gate, part 1 (before render): robot-sounding voices are regenerated (bounded),
    # script activities (mancing/makan/nyetir/...) are assigned to the rig. Unresolved -> HOLD, never queued.
    prod = None
    if cfg.get("producer_enabled", True):
        import drama_producer as PRD
        prod = PRD.pre_render(out_id, ep, AUDIO / epid, G, roster, cfg, names, log=log,
                              judge=bool(cfg.get("producer_judge", True)), budget=cfg.get("producer_tts_budget"))
        if prod.get("voice_regen"):
            asr_check(epid, lines_by_char(ep), AUDIO / epid, G, log)   # record the new takes for satpam (c)
        jsave(OUT / f"{out_id}_producer.json", prod)
        log(f"  PRODUCER pre-render {out_id}: voice fail={len(prod['voice']['failing'])}/{prod['voice']['total']} "
            f"judged={prod['voice'].get('judged')} regen={prod.get('voice_regen')} act_fixes={len(prod.get('action_fixes') or [])}")
        if not prod["voice"].get("judge_available"):
            import drama_auto_review as _RV
            raise _RV.ReviewDeferred(out_id, "penilai suara produser (Gemini audio) tidak tersedia")
    fixes = SP.auto_fix(ep, names, places)
    try:
        voice_proof = episode_voice_proof(ep, roster, G)
    except ValueError as exc:
        raise SatpamHold(out_id, [str(exc)]) from exc
    sp = dict(episode=out_id, fixes=fixes)
    sp["script_problems"] = SP.check_script(ep, names)
    try:   # t881u phrase gate also on owner-written scripts (stale phrases, repeats, never-cast 'niko')
        import drama_auto_writer as _Wr
        sp["script_problems"] += _Wr.phrase_gate(dict(ep, id=epid))
    except Exception:  # noqa
        pass
    asr_probs, sp["asr"] = SP.check_asr(ep, AUDIO / epid, G)
    sp["asr_problems"] = asr_probs
    for f_ in fixes:
        log(f"  satpam auto-fix: {f_}")
    mp4 = OUT / f"{out_id}.mp4"
    workers = str(int(os.environ.get("DRAMA_WORKERS") or max(2, os.cpu_count() or 2)))
    held = sp["script_problems"] + asr_probs
    if prod:
        held += [f"(produser) {r}" for r in prod["hold_reasons"]]
    try:   # t874u gate: reject 'running' that stays in one set (checked on the module that will be rendered)
        import drama_run_gate as RG
        for _f in RG.autofix(ep):
            log(f"  run-gate auto-fix: {_f}")
        build_module(ep, num, roster, build / f"auto_{out_id}.py", cfg=cfg, epid=out_id)
        _rg = RG.check_module(build / f"auto_{out_id}.py", ep)
        sp["run_gate"] = _rg
        held += [f"(lari) {r}" for r in _rg]
    except Exception as _e:  # noqa
        log(f"  run-gate check failed to run: {type(_e).__name__}: {_e}")
    # t875u prop-check hook: the auto-prop module (drama-yt PR, pending) is vendored as drama_props.py.
    # Until then this is a no-op. Contract: drama_props.check(ep, module_path) -> list[str] hold reasons.
    try:
        import importlib.util as _ilu
        if _ilu.find_spec("drama_props") is not None:
            import drama_props as _DP
            _pp = list(_DP.check(ep, build / f"auto_{out_id}.py") or [])
            sp["prop_gate"] = _pp
            held += [f"(properti) {r}" for r in _pp]
    except Exception as _e:  # noqa  a broken prop module must never block production
        log(f"  prop-check hook failed: {type(_e).__name__}: {_e}")
    rc = None
    if not held:
        # ---- part 2 (geometry on the compiled timeline); one auto-fix re-render with safe staging
        for attempt, safe in enumerate((False, True)):
            ep["_safe_staging"] = safe
            build_module(ep, num, roster, build / f"auto_{out_id}.py", cfg=cfg, epid=out_id)
            log(f"  rendering {out_id} with {workers} workers{' (satpam safe staging)' if safe else ''} ...")
            env = os.environ.copy()
            env["DRAMA_AMBIENT_COMMIT"] = "1"
            env["DRAMA_AMBIENT_EPID"] = str(out_id)
            env["DRAMA_VOICE_LOCKED"] = "1"
            r = subprocess.run([sys.executable, "drama_yt.py", "--episode", f"drama_auto_build.auto_{out_id}", "--strict",
                                "--out", str(mp4), "--workers", workers, "--marks", str(OUT / f"{out_id}_marks.json"),
                                "--satpam", str(OUT / f"{out_id}_satpam_geo.json"),
                                "--commit-ambient"], cwd=ROOT, env=env)
            rc = r.returncode
            geo = jload(OUT / f"{out_id}_satpam_geo.json", {}) or {}
            sp["geometry" if not safe else "geometry_safe"] = geo
            if rc != 3:
                break
            log(f"  satpam: geometry failed {geo.get('problems', [])[:3]} -> re-render with safe staging")
        ep.pop("_safe_staging", None)
        if rc == 3:
            held.append("(b) " + "; ".join((sp.get("geometry_safe") or {}).get("problems", [])[:4]))
    sp["ok"] = not held
    sp["held_reasons"] = held
    jsave(OUT / f"{out_id}_satpam.json", sp)
    log(f"  SATPAM {out_id}: {'PASS' if not held else 'HOLD'} fixes={len(fixes)} asr={sp['asr']} "
        f"geo={(sp.get('geometry_safe') or sp.get('geometry') or {}).get('stats')} reasons={held[:4]}")
    if held:
        raise SatpamHold(out_id, held)
    if rc or not mp4.exists():
        raise RuntimeError(f"render failed for {out_id}")
    dur, lufs = ffprobe_dur(mp4), loudness(mp4)
    qa = dict(episode=out_id, source=epid, duration_s=round(dur, 1), loudness_lufs=lufs, ok=True, problems=[],
              satpam=dict(ok=True, fixes=len(sp["fixes"]), asr=sp["asr"],
                          geometry=(sp.get("geometry_safe") or sp.get("geometry") or {}).get("stats")))
    if not 150 <= dur <= 600:
        qa["problems"].append(f"duration {dur:.0f}s out of range")
    if lufs is None or not -20 <= lufs <= -11:
        qa["problems"].append(f"loudness {lufs} LUFS out of range")
    voice_probs = QA.check_episode_voices(ep, AUDIO / epid, G.line_path, G.SR_G, G._read)
    qa["problems"].extend(voice_probs)
    gaps = QA.silence_scan(mp4, min_gap=QA.SILENCE_MAX_GAP)
    qa["silence_gaps"] = gaps
    # t859u owner: loosen QA. Gaps 3s..qa_silence_hold_s are warnings (tense pauses, action beats);
    # only longer dead air holds the episode.
    hold_s = float(cfg.get("qa_silence_hold_s", 6.0))
    long_gaps = [g for g in gaps if g.get("duration") is None or g["duration"] > hold_s]
    if gaps and not long_gaps:
        qa.setdefault("warnings", []).append("silence/hiss gaps >3s (allowed): " + QA.format_gaps(gaps))
    if long_gaps:
        qa["problems"].append(f"silence/hiss gaps >{hold_s:g}s: " + QA.format_gaps(long_gaps))
    qa["ok"] = not qa["problems"]
    import drama_auto_number as EN
    pub_n = EN.public_eps_number(epid if write_meta else out_id, num)
    thumb = thumbnail(ep, pub_n, OUT / f"{out_id}_thumb.png")
    jsave(OUT / f"{out_id}_qa.json", qa)
    log(f"  QA {out_id}: {qa}")
    if not qa["ok"]:
        raise RuntimeError(f"QA failed: {qa['problems']}")
    # ---- t790u vision reviewer (after satpam, before outro / queue / upload)
    import drama_auto_review as RV
    marks_path = OUT / f"{out_id}_marks.json"
    rev = RV.gate_after_satpam(out_id, mp4, ep, marks_path, cfg, names, log=log, allow_fix=True)
    qa["review"] = dict(status=rev.get("status"), ok=rev.get("ok"), issues=len(rev.get("issues") or []),
                        calls=rev.get("calls"), cached=rev.get("cached"), fixes=rev.get("fixes") or [])
    if rev.get("needs_rerender"):
        log(f"  review auto-fix {rev.get('fixes')}: re-rendering once ...")
        ep["_safe_staging"] = False
        build_module(ep, num, roster, build / f"auto_{out_id}.py", cfg=cfg, epid=out_id)
        env = os.environ.copy()
        env["DRAMA_AMBIENT_COMMIT"] = "1"
        env["DRAMA_AMBIENT_EPID"] = str(out_id)
        env["DRAMA_VOICE_LOCKED"] = "1"
        r = subprocess.run([sys.executable, "drama_yt.py", "--episode", f"drama_auto_build.auto_{out_id}",
                            "--strict", "--out", str(mp4), "--workers", workers,
                            "--marks", str(marks_path),
                            "--satpam", str(OUT / f"{out_id}_satpam_geo.json"),
                            "--commit-ambient"], cwd=ROOT, env=env)
        ep.pop("_safe_staging", None)
        if r.returncode:
            raise RuntimeError(f"review re-render failed for {out_id} (exit {r.returncode})")
        rev = RV.gate_after_satpam(out_id, mp4, ep, marks_path, cfg, names, log=log, allow_fix=False)
        qa["review"] = dict(status=rev.get("status"), ok=rev.get("ok"), issues=len(rev.get("issues") or []),
                            calls=rev.get("calls"), cached=rev.get("cached"), fixes=rev.get("fixes") or [],
                            rerendered=True)
    jsave(OUT / f"{out_id}_review.json", rev)
    if prod is not None:   # ---- BT-49 PRODUCER gate, part 2: is every scripted activity visible on screen?
        prod = PRD.post_render(prod, mp4, build / f"auto_{out_id}.py", names, log=log,
                               vision=bool(cfg.get("producer_vision", True)) and not offline)
        PRD.save(prod, OUT / f"{out_id}_producer.json")
        log(prod["summary"])
        qa["producer"] = dict(verdict=prod["verdict"], reasons=prod["hold_reasons"][:4])
        if prod["verdict"] != "ACCEPT":
            raise SatpamHold(out_id, [f"(produser) {r}" for r in prod["hold_reasons"]])
    # After the in-video end card: owner's real handheld outro. Never on Shorts.
    human_outro.append_outro(mp4, mp4, base=ROOT)
    dur = ffprobe_dur(mp4)
    qa["duration_s"] = round(dur, 1)
    qa["loudness_lufs"] = loudness(mp4)
    if dur > 600 + human_outro.reserved_seconds(ROOT) + 1:
        raise RuntimeError(f"duration {dur:.0f}s after human outro is too long")
    minimum = float(cfg.get("episode_min_seconds", 0))
    if dur < minimum:
        raise SatpamHold(out_id, [f"Episode {dur:.1f}s kurang dari {minimum:g}s. Tambah bagian cerita sebelum rilis."])
    log(f"  human outro appended, now {dur:.1f}s")
    meta = dict(episode_id=epid, duration_s=round(dur, 3),
                title=f"{ep['yt_title'][:70]} | {_SER.info(cfg)['series']} Eps. {pub_n}",
                description=(ep["description"] + "\n\n" + ep["end_question"].capitalize() + " Tulis di kolom komentar!\n\n"
                             + _SER.info(cfg)["about"] + "\n\n"
                             "Cerita, karakter dan gambar orisinal. Suara karakter dibuat dengan AI text-to-speech (suara bawaan, "
                             "bukan tiruan suara orang).\n\n" + _SER.info(cfg)["hashtags"] + " #kartunlucu #komediindonesia #animasiindonesia"),
                tags=list(dict.fromkeys(list(_SER.info(cfg)["series_tags"]) + ["kartun lucu", "animasi indonesia", "komedi indonesia",
                                         "Pararel Story"] + [t for t in ep.get("tags", []) if isinstance(t, str)]))[:20],
                playlist=cfg.get("playlist", _SER.info(cfg)["series"]))
    meta.update(voice_proof)
    if ep.get("story_revision"):
        meta["story_revision"] = ep["story_revision"]
    meta.update(Score.stamp(mp4))
    if write_meta:
        jsave(A / "meta" / f"{epid}.json", meta)
    else:
        jsave(A / "meta" / f"{out_id}.json", dict(meta, episode_id=out_id, source_episode=epid, kind="fixed"))
    short_file = make_episode_short(epid, out_id, ep, pub_n, cfg, mp4,
                                    OUT / f"{out_id}_marks.json", write_meta, voice_proof) if make_short else None
    if require_short and (not short_file or not (OUT / f"{out_id}_marks.json").is_file()):
        raise SatpamHold(out_id, ["Short dari render pengganti belum lolos; aset lama tetap ditahan."])
    if not offline and queue_release and not ep.get("owner_review_required"):
        dest = OUT / f"{out_id}_thumb.png"
        if Path(thumb).resolve() != dest.resolve():
            shutil.copy2(thumb, dest)
        gh("release", "upload", QUEUE_TAG, str(mp4), str(dest), "--clobber")
        if (OUT / f"{out_id}_marks.json").exists():   # for the publish-time vision gate
            gh("release", "upload", QUEUE_TAG, str(OUT / f"{out_id}_marks.json"), "--clobber", check=require_short)
        if short_file:
            gh("release", "upload", QUEUE_TAG, str(short_file), "--clobber", check=require_short)
        log(f"  {out_id} queued in release {QUEUE_TAG}")
    return qa


def selftest():
    OUT.mkdir(exist_ok=True)
    res = {}
    r = subprocess.run([sys.executable, "drama_yt.py", "--episode", "drama_episode_kos1_full", "--strict", "--start", "0",
                        "--end", "20", "--out", str(OUT / "selftest_ep02_20s.mp4"), "--workers", str(max(2, os.cpu_count() or 2))],
                       cwd=ROOT)
    res["render_ok"] = r.returncode == 0 and (OUT / "selftest_ep02_20s.mp4").exists()
    if res["render_ok"]:
        res["duration_s"] = round(ffprobe_dur(OUT / "selftest_ep02_20s.mp4"), 1)
        res["loudness_lufs"] = loudness(OUT / "selftest_ep02_20s.mp4")
    pend = sorted(p for p in EPS.glob("ep*.json") if jload(p).get("status") != "ready")
    if pend:
        ep = jload(pend[0])
        roster = {c["id"]: c for c in jload(A / "roster.json")["cast"]}
        build = ROOT / "drama_auto_build"
        build.mkdir(exist_ok=True)
        (build / "__init__.py").write_text("")
        cfg = jload(A / "config.json")
        build_module(ep, int(pend[0].stem[2:]), roster, build / f"auto_{pend[0].stem}.py", cfg=cfg, epid=pend[0].stem, commit_bgm=False)
        thumbnail(ep, int(pend[0].stem[2:]), OUT / f"selftest_{pend[0].stem}_thumb.png")
        by = lines_by_char(ep)
        res["next_episode"] = dict(id=pend[0].stem, title=ep["title"], lines=sum(len(v) for v in by.values()),
                                   cast=list(by), tts_requests_needed=sum(math.ceil(len(v) / 7) for v in by.values()))
    import drama_v3_tts  # noqa: F401  (imports whisper helpers)
    import faster_whisper  # noqa: F401
    res["whisper_import_ok"] = True
    jsave(OUT / "selftest.json", res)
    log(json.dumps(res, ensure_ascii=False))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write("### Bayu Vlog selftest\n```\n" + json.dumps(res, indent=1, ensure_ascii=False) + "\n```\n")
    return 0 if res["render_ok"] else 1


def repair_episode(epid, output_id, roster, cfg, offline, budget):
    """Re-voice bad lines and re-render a published episode to {output_id}.mp4 (does not touch the live YouTube video)."""
    src = EPS / f"{epid}.json"
    if not src.exists():
        log(f"repair: {epid} script missing"); return dict(episode=output_id, status="skipped")
    ep = jload(src)
    num = int(epid[2:])
    log(f"repair {epid} -> {output_id}")
    visual_before_voice(epid,ep,roster,cfg)
    missing, low, used = voices_stage(epid, ep, roster, cfg, budget)
    if missing:
        log(f"  repair {epid}: {missing} lines still missing after voice QA / regen")
        return dict(episode=output_id, status="voices_pending", missing=missing, tts_requests=used)
    qa = finish_episode(epid, num, ep, roster, cfg, offline,
                        release_name=output_id, write_meta=False,
                        make_short=bool(ep.get("short",{}).get("teaser")),
                        queue_release=not bool(ep.get("owner_review_required")))
    return dict(episode=output_id, status="ready", qa=qa, tts_requests=used)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="no gh/release (local test)")
    ap.add_argument("--max-episodes", type=int, default=2)
    ap.add_argument("--no-render", action="store_true", help="script + voices only")
    ap.add_argument("--plan-only", action="store_true", help="write script, count TTS requests, spend no TTS quota")
    ap.add_argument("--selftest", action="store_true",
                    help="CI check without TTS quota: plan the next episode + render a 20 s excerpt of Eps.2 from archived voices + QA")
    ap.add_argument("--rerender", default="", help="existing episode id to re-voice/re-render (e.g. ep03)")
    ap.add_argument("--output-id", default="", help="release/file id for --rerender (e.g. ep03_fixed)")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    cfg, roster = jload(A / "config.json"), {c["id"]: c for c in jload(A / "roster.json")["cast"]}
    if not cfg.get("enabled", True):
        # Paused production still permits the one explicitly dispatched owner-review render.
        manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
        paused_review = (
            manual and a.rerender == "ep25" and a.output_id == "ep25"
            and a.max_episodes == 0 and not a.plan_only and not a.no_render
            and cfg.get("upload_enabled") is False
            and (jload(EPS / "ep25.json", {}) or {}).get("owner_review_required") is True
        )
        if not paused_review:
            if manual and a.rerender:
                log("config.enabled=false -> manual rerender refused: not the isolated ep25 owner-review request")
                return 2
            log("config.enabled=false -> nothing to do"); return 0
        log("config.enabled=false -> explicit ep25 owner-review-only rerender; upload and schedule stay off")
    pub = jload(A / "published.json", {"videos": []})
    next_episode = EN.next_full_episode(pub, cfg)
    assets = queue_assets(a.offline)
    if not (a.offline or a.no_render or a.plan_only or a.rerender):
        try:
            refill_shorts(assets, pub, cfg)
        except Exception as exc:
            log(f"Short reserve refill deferred: {type(exc).__name__}: {exc}")
    elog = jload(A / "episodes_log.json", {"episodes": []})
    budget = int(cfg.get("tts_max_requests_per_run", 18))
    summary = []
    rerender = (a.rerender or "").strip()
    if rerender and not a.plan_only:
        out_id = (a.output_id or "").strip() or f"{rerender}_fixed"
        try:
            rec = repair_episode(rerender, out_id, roster, cfg, a.offline, budget)
        except Exception as e:  # QA hold must be recorded, not crash silently
            reasons = getattr(e, "reasons", None) or [f"{type(e).__name__}: {e}"]
            rec = dict(episode=out_id, status="held",
                       reasons=[str(r)[:500] for r in list(reasons)[:12]])
            jsave(A / "meta" / f"{out_id}_qa_hold.json",
                  dict(rec, rerender=rerender,
                       checked_wita=datetime.now(WITA).strftime("%Y-%m-%d %H:%M")))
            log(f"{out_id}: HELD by QA (not queued, never uploaded): {rec['reasons'][:6]}")
            if cfg.get("alert_on_failure", True) and not a.offline:
                try:
                    import drama_auto_alert
                    drama_auto_alert.alert(
                        f"QA rerender menahan {out_id}",
                        "Rerender tidak di-upload karena gagal QA:\n- "
                        + "\n- ".join(rec["reasons"][:12]))
                except Exception:  # noqa
                    pass
        summary.append(rec)
        if rec.get("status") == "ready":
            assets.add(f"{out_id}.mp4")
    for _ in range(min(a.max_episodes, 1)):
        EPS.mkdir(parents=True, exist_ok=True)
        path = EPS / f"{next_episode}.json"
        # t866u: production is decoupled from publishing. Finished episodes wait in the drama-queue release for
        # their slot; production keeps going on the next episode until `max_backlog` finished ones are waiting.
        backlog = []
        max_backlog = int(cfg.get("max_backlog", 4))
        withdrawn = EN.withdrawn_ids(cfg=cfg, pub=pub)
        minimum = float(cfg.get("episode_min_seconds", 0))
        while f"{next_episode}.mp4" in assets and (A / "meta" / path.name).is_file():
            if has_publish_hold(A / "meta", next_episode):
                log(f"{next_episode}: upload review rejected queued render; produce replacement.")
                break
            queued_meta = jload(A / "meta" / path.name)
            if not production_meta_current(queued_meta):
                log(f"{next_episode}: old score policy in queued render; re-render full and Short.")
                break
            if minimum and float(queued_meta.get("duration_s") or 0) < minimum:
                log(f"{next_episode}: render antrean belum memenuhi durasi minimum {minimum:g}s")
                break
            backlog.append(next_episode)
            n_ = EN.internal_eps_number(next_episode) + 1
            while f"ep{n_:02d}" in withdrawn:
                n_ += 1
            next_episode = f"ep{n_:02d}"
            path = EPS / f"{next_episode}.json"
        if backlog:
            log(f"backlog ready in queue (waiting for their slots): {backlog}")
        if len(backlog) >= max_backlog and not a.plan_only:
            log(f"backlog full ({len(backlog)}/{max_backlog}) -> nothing to produce until a slot publishes one.")
            summary.append(dict(episode=next_episode, status="backlog_full", backlog=backlog))
            break
        if path.is_file():
            ep = jload(path)
            log(f"continuing {path.stem} ({ep.get('status')})")
        elif cfg.get("auto_write", True) is False:
            # series overlay without an LLM writer (Kisah Nicol: owner-written arcs only)
            log(f"no script for {next_episode} and auto_write=false -> nothing to produce.")
            summary.append(dict(episode=next_episode, status="no_script"))
            break
        else:
            num = EN.internal_eps_number(next_episode)
            import drama_auto_writer as Wr
            import drama_world as Wd
            arc, aidx, atotal, alast, astate = Wd.next_arc_slot(num, cfg, log=log, llm_fn=Wr.llm)
            log(f"writing ep{num:02d}: arc '{arc['title']}' part {aidx}/{atotal}{' (FINALE)' if alast else ''}")
            try:
                ep = Wr.write_episode(num, None, log=log, arc_ctx=dict(arc=arc, index=aidx, total=atotal, is_last=alast))
            except Exception as e:  # noqa  (LLM overloaded / invalid scripts): keep what is already produced, report, retry next run
                log(f"script for ep{num:02d} failed: {type(e).__name__}: {str(e)[:200]}")
                summary.append(dict(episode=f"ep{num:02d}", status="script_failed", error=type(e).__name__))
                if cfg.get("alert_on_failure", True) and not a.offline:
                    try:
                        import drama_auto_alert
                        drama_auto_alert.alert("Penulis naskah gagal (Gemini)", f"Naskah ep{num:02d} gagal dibuat: {type(e).__name__}. "
                                               "Mungkin kuota/overload Gemini atau naskah tidak lolos validasi. Run berikutnya mencoba lagi.")
                    except Exception:  # noqa
                        pass
                break
            ep.update(id=f"ep{num:02d}", status="script", arc=dict(id=arc["id"], title=arc["title"], index=aidx, total=atotal),
                      final=alast, written_wita=datetime.now(WITA).strftime("%Y-%m-%d %H:%M"))
            path = EPS / f"ep{num:02d}.json"
            jsave(path, ep)
            Wd.commit_slot(astate, f"ep{num:02d}")
        epid, num = path.stem, int(path.stem[2:])
        hold_path = publish_hold_path(A / "meta", epid)
        repairing_score = (f"{epid}.mp4" in assets and
                           not production_meta_current(Score.read_meta(A / "meta" / f"{epid}.json")))
        repairing = has_publish_hold(A / "meta", epid) and not a.offline and not a.plan_only
        if repairing and not a.no_render:
            import drama_auto_review as RV
            hold = jload(hold_path, {})
            # Apply allowlisted staging corrections once, even across the voice/render split.
            if not hold.get("applied"):
                names = {c: v["name"] for c, v in roster.items()}
                RV.apply_review_fixes(ep, hold, names)
                for scene in hold.get("scenes", []):
                    si = scene.get("si")
                    if isinstance(si, int) and 0 <= si < len(ep["scenes"]):
                        if any(x.get("kind") == "vanish" for x in scene.get("issues", [])):
                            ep["scenes"][si]["review_wide_camera"] = True
                jsave(path, ep)
                hold["applied"] = True
                jsave(hold_path, hold)
        try:   # t861u: infer faces + panicked delivery notes BEFORE the voices are made
            import drama_expr as EX
            _ff = EX.infer_episode(ep)
            import drama_suzuki as SZ
            _ff += SZ.apply(ep)
            if _ff:
                log(f"  faces: {len(_ff)} expression fix(es) from scene logic")
                jsave(path, ep)
        except Exception as e:  # noqa
            log(f"  faces: inference failed ({type(e).__name__}: {e})")
        nlines = sum(len(s.get("lines", [])) for s in ep["scenes"])
        by = lines_by_char(ep)
        need = sum(math.ceil(len(v) / 7) for v in by.values())
        log(f"{epid}: '{ep['title']}' {len(ep['scenes'])} scenes, {nlines} lines, cast {list(by)}; ~{need} TTS requests")
        if a.plan_only:
            summary.append(dict(episode=epid, status="planned", lines=nlines, tts_requests_needed=need))
            break
        try:
            visual_before_voice(epid,ep,roster,cfg)
        except SatpamHold as exc:
            ep["status"]="held"
            ep["held_reasons"]=exc.reasons[:12]
            jsave(path,ep)
            summary.append(dict(episode=epid,status="held",reasons=exc.reasons[:12],tts_requests=0))
            log(f"{epid}: held before any Gemini requests: {exc.reasons[:6]}")
            break
        missing, low, used = voices_stage(epid, ep, roster, cfg, budget)
        ep["voice_missing"], ep["voice_low_asr"] = missing, low
        if missing:
            ep["status"] = "voices_pending"
            jsave(path, ep)
            log(f"{epid}: {missing} lines still missing -> resume next run (TTS quota resets 16:00 WITA)")
            summary.append(dict(episode=epid, status="voices_pending", missing=missing, tts_requests=used))
            break
        ep["status"] = "voiced"
        jsave(path, ep)
        if a.no_render:
            summary.append(dict(episode=epid, status="voiced")); break
        if time.time() - T_START > 3.3 * 3600:
            log("time budget used -> render next run"); break
        try:
            import drama_auto_review
            published_ids = {row.get("episode_id") for row in pub.get("videos", [])}
            short_backlog = sum(
                1 for name in assets if re.fullmatch(r"short_ep[0-9]+[.]mp4", name)
                and Path(name).stem not in published_ids
                and short_meta_current(Path(name).stem, Score.read_meta(A / "meta" / f"{Path(name).stem}.json"), A / "meta")
            )
            qa = finish_episode(epid, num, ep, roster, cfg, a.offline,
                                make_short=(repairing or repairing_score
                                            or short_backlog < int(cfg.get("max_short_backlog", 10))),
                                require_short=repairing or repairing_score)
        except SatpamHold as e:
            ep["status"] = "held"
            ep["held_reasons"] = e.reasons[:12]
            jsave(path, ep)
            log(f"{epid}: HELD by satpam QA (not queued, never uploaded): {e.reasons[:6]}")
            summary.append(dict(episode=epid, status="held", reasons=e.reasons[:6]))
            if cfg.get("alert_on_failure", True) and not a.offline:
                try:
                    import drama_auto_alert
                    drama_auto_alert.alert(f"Satpam QA menahan {epid}", "Episode tidak di-upload karena gagal pemeriksaan satpam:\n- "
                                           + "\n- ".join(e.reasons[:12]))
                except Exception:  # noqa
                    pass
            break
        except drama_auto_review.ReviewHold as e:
            ep["status"] = "held"
            ep["held_reasons"] = e.reasons[:12]
            jsave(path, ep)
            log(f"{epid}: HELD by vision reviewer (not queued, never uploaded): {e.reasons[:6]}")
            summary.append(dict(episode=epid, status="held_review", reasons=e.reasons[:6]))
            if cfg.get("alert_on_failure", True) and not a.offline:
                try:
                    import drama_auto_alert
                    drama_auto_alert.alert(f"Peninjau video menahan {epid}",
                                           "Episode tidak di-upload karena peninjau AI (setelah satpam) menemukan masalah:\n- "
                                           + "\n- ".join(e.reasons[:12]))
                except Exception:  # noqa
                    pass
            break
        except drama_auto_review.ReviewDeferred as e:
            ep["status"] = "review_deferred"
            ep["held_reasons"] = e.reasons[:8]
            jsave(path, ep)
            log(f"{epid}: vision reviewer unavailable -> deferred (will not upload blind): {e.detail}")
            summary.append(dict(episode=epid, status="review_deferred", reasons=e.reasons[:4]))
            if cfg.get("alert_on_failure", True) and not a.offline:
                try:
                    import drama_auto_alert
                    drama_auto_alert.alert(f"Peninjau video menunda {epid}",
                                           "API peninjau video (Gemini vision) sedang down/kuota. Episode TIDAK di-upload buta; coba lagi nanti. "
                                           + (e.detail or "")[:400])
                except Exception:  # noqa
                    pass
            break
        if repairing:
            # Save-state only stages existing paths on both repos; mark repaired first.
            # Keep the JSON history for audit, but do not gate the replacement with it.
            jsave(hold_path, {"episode": epid, "cleared": True})
        ep["status"] = "ready"
        ep.pop("held_reasons", None)
        jsave(path, ep)
        elog["episodes"] = [row for row in elog["episodes"] if row["id"] != epid]
        elog["episodes"].append(dict(id=epid, title=ep["yt_title"], status="ready",
                                     cast=list(by), sets=[s["set"] for s in ep["scenes"]], summary=ep["summary"],
                                     cliffhanger=ep.get("cliffhanger", ""), facts=ep.get("facts", [])[:6],
                                     arc=ep.get("arc")))
        jsave(A / "episodes_log.json", elog)
        try:
            import drama_world as Wd
            Wd.update_after_episode(epid, ep)
        except Exception as e:  # noqa  (memory update must never block a finished episode)
            log("WARN world update failed:", type(e).__name__, e)
        assets.add(f"{epid}.mp4")
        summary.append(dict(episode=epid, status="ready", qa=qa))
    jsave(OUT / "produce_summary.json", summary)
    try:    # stall detector: 2+ runs in a row without a single ready episode -> GitHub issue
        stt = jload(A / "state.json", {"premises_used": []})
        ready_now = any(x.get("status") == "ready" for x in summary)
        stalled = any(x.get("status") == "voices_pending" for x in summary) and not ready_now
        stt["stall_runs"] = stt.get("stall_runs", 0) + 1 if stalled else 0
        jsave(A / "state.json", stt)
        if stt["stall_runs"] >= 2 and cfg.get("alert_on_failure", True) and not a.offline:
            import drama_auto_alert
            drama_auto_alert.alert("Produksi macet (kuota suara / kunci Gemini)",
                                   f"{stt['stall_runs']} run produksi berturut-turut belum menghasilkan episode siap. "
                                   "Biasanya kuota gratis TTS Gemini habis. Tambah secret GEMINI_API_KEY_N (kunci akun lain) "
                                   "atau tunggu reset 16:00 WITA.\n\n```\n" + json.dumps(summary, ensure_ascii=False)[:1500] + "\n```")
    except Exception as e:  # noqa
        log("WARN stall check failed:", type(e).__name__)
    log(json.dumps(summary, ensure_ascii=False))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write("### Bayu Vlog produce\n```\n" + json.dumps(summary, indent=1, ensure_ascii=False) + "\n```\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())



