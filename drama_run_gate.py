"""t874u run-continuity gate for every film (Bayu, Nicol, crossovers).

Owner rule: when characters run they really travel - they EXIT one set and ENTER the next (transition between
rooms/sets), never run in place. Checked on the built module (what will actually be rendered):
  * a scene whose run beats are dropped (no room to move) while the script says "run"  -> reject
  * runners that start inside the frame must leave it (end off screen) and the next acted scene must be a
    DIFFERENT set (or the episode ends)                                                   -> else reject
  * an entry run (runners come in from off screen in a run_continuation scene) may stop inside the new set.
autofix(ep) makes the easy cases pass before building: exit runs get enough distance to leave the frame and the
next scene (in another set) is marked run_continuation so the runners come running in.
"""
from __future__ import annotations

import math

OFF_L, OFF_R = -150, 2070


def _script_runs(sc):
    out = [s for s in (sc.get("steps") or []) if isinstance(s, dict) and s.get("do") == "run"]
    for l in sc.get("lines") or []:
        for k in ("before", "after"):
            out += [s for s in (l.get(k) or []) if isinstance(s, dict) and s.get("do") == "run"]
    return out


def _off(x):
    return x is not None and (x < OFF_L or x > OFF_R)


def autofix(ep: dict) -> list[str]:
    fixes = []
    scenes = ep.get("scenes") or []
    for si, sc in enumerate(scenes):
        runs = _script_runs(sc)
        if not runs:
            continue
        nxt = scenes[si + 1] if si + 1 < len(scenes) else None
        for st in runs:   # scripts may say "to": "off_left"/"left"/"kiri" instead of direction (nc scripts)
            if st.get("direction") not in ("left", "right"):
                to = str(st.get("to") or "").lower()
                st["direction"] = "left" if ("left" in to or "kiri" in to) else "right"
                fixes.append(f"scene {si}: run {st.get('who')} direction <- '{to or 'default'}'")
        exit_run = not sc.get("run_continuation") or (nxt is not None and nxt.get("set") != sc.get("set"))
        if exit_run:
            for st in runs:
                if float(st.get("distance") or 0) < 2400:
                    st["distance"] = 2400.0
                    fixes.append(f"scene {si}: run distance -> exit the frame")
        if nxt is not None and nxt.get("set") != sc.get("set") and not nxt.get("run_continuation") and exit_run:
            nxt["run_continuation"] = True
            fixes.append(f"scene {si + 1}: runners enter running from scene {si} ({sc.get('set')} -> {nxt.get('set')})")
    return fixes


def _opening_stop(sc, scene):
    """Validate a genuine short parallel opening run that stops before speech."""
    intro = sc.get("intro") or []
    if not sc.get("run_continuation") or not intro or _script_runs(sc):
        return None
    step = intro[0]
    if not isinstance(step, dict) or step.get("do") != "run":
        return None
    # Only an explicit two-person opening continuation; never exempt a normal chase.
    try:
        pair = [step["who"], *step.get("with", [])]
        dist, dur = float(step["distance"]), float(step["dur"])
        if (len(pair) != 2 or len(set(pair)) != 2 or set(pair) != set(sc.get("cast") or [])
                or not set(pair) <= {line.get("who") for line in sc.get("lines") or []}
                or step.get("pursuit") or step.get("direction") not in ("left", "right")
                or not 350 <= dist <= 800 or not 1 <= dur <= 3
                or any(not isinstance(st, dict) or st.get("do") != "wait" for st in intro[1:])):
            return False
        beats = scene.get("beats") or []
        speech = next((k for k, b in enumerate(beats) if b and b[0] == "say"), len(beats))
        running = [(k, b) for k, b in enumerate(beats) if b and b[0] == "run"]
        if speech == len(beats) or len(running) != 2 or {b[1] for _, b in running} != set(pair):
            return False
        starts = {c: float(scene["actors"][c]["x"]) for c in pair}
        delta = dist * (-1 if step["direction"] == "left" else 1)
        if abs(starts[pair[0]] - starts[pair[1]]) < 330:
            return False
        if not all(k < speech and 150 <= starts[b[1]] <= 1770 and 150 <= b[2] <= 1770
                   and abs(b[2]-starts[b[1]]-delta) <= 1 and abs(b[3]-dur) <= .05 for k,b in running):
            return False
        return any(b and b[0] == "wait" and b[1] >= dur for b in beats[running[-1][0]+1:speech])
    except (KeyError, TypeError, ValueError, IndexError):
        return False


def _key_chase_stop(sc, scene, nxt):
    """Explicit physical chase, not an exemption for stationary loops."""
    key_steps=[v for v in sc.get("steps",[]) if v.get("key_chase") is True]
    if not key_steps:return None
    if len(key_steps)!=1 or not scene.get("side_hall") or not nxt:return False
    runners=("bayu","suzuki")
    beats=scene["beats"]
    chase=[b for b in beats if b[0]=="fx" and b[1]=="ghost" and b[4].get("key_chase")]
    chase=[b for b in chase if not b[4].get("comedy_hold")]
    if len(chase)!=1 or chase[0][3]<6 or chase[0][4].get("ground_y")!=934:return False
    runs=[b for b in beats if b[0]=="run"]
    one_way=bool(key_steps[0].get("tease_then_run"))
    if one_way!=bool(chase[0][4].get("tease_then_run")):return False
    if len(runs)!=(2 if one_way else 6):return False
    phase=key_steps[0].get("chase_phase")
    if phase!=chase[0][4].get("chase_phase"):return False
    if key_steps[0].get("honde_cameo"):
        # Sound and matching clipped window pass must precede second human run.
        cameo=[i for i,b in enumerate(beats) if b[0]=="fx" and b[1]=="angkot_window" and b[4].get("label")=="honde-west-glass"]
        bass=[i for i,b in enumerate(beats) if b==("sfx","honde_bass_window")]
        # Compiled beats may be lists as well as tuples.
        bass=[i for i,b in enumerate(beats) if b[0]=="sfx" and b[1] in ("honde_bass_window","honde_bass_vocal")]
        first_run=next((i for i,b in enumerate(beats) if b[0]=="run"),-1)
        if len(cameo)!=1 or len(bass)!=1 or not cameo[0]<bass[0]<first_run:return False
        if not chase[0][4].get("honde_cameo"):return False
    if phase in ("escape","drop"):
        if scene["side_hall"].get("end_offset",0)<=scene["side_hall"]["offset"]:return False
        if phase=="escape" and nxt.get("side_hall",{}).get("key_rest"):return False
        if phase=="drop" and not nxt.get("side_hall",{}).get("key_rest"):return False
    for c in runners:
        start=scene["actors"][c]["x"]
        a=[b for b in runs if b[1]==c]
        ds=[a[0][2]-start] if one_way else [a[0][2]-start,a[1][2]-a[0][2],a[2][2]-a[1][2]]
        expected=[420] if phase=="drop" and key_steps[0].get("honde_cameo") else [220] if phase=="drop" else [700] if one_way else [350,-350,700]
        if ds!=expected or any(not 1<=b[3]<=(6.5 if key_steps[0].get("comedy_escape") else 5 if phase else 4 if one_way else 3) for b in a):return False
        if not all(100<=b[2]<=1810 for b in a):return False
        if nxt["actors"][c]["x"]!=a[-1][2]:return False
    return True

def _ep25_long_route(ep):
    return bool(ep and ep.get("id")=="ep25" and ep.get("story_revision")=="rescue-crossover-v8-bayu23-owner-long-chase")


def _ep25_world_run(sc,scene,nxt):
    """The approved long corridor moves the camera with two actual running
    actors; verify world displacement rather than demand an offscreen cut."""
    authored=_script_runs(sc)
    if not authored:return None
    w=scene.get("world") or {}
    if w.get("map")!="hospital" or w.get("location")!="west_chase":return None
    nw=(nxt or {}).get("world") or {}
    # The final approved west-chase shot runs inside a static strip before
    # the east crosscut. Static camera offset still provides real world travel.
    terminal_cut=(nw.get("location")=="east" and nw.get("transition")=="crosscut")
    if len(authored)!=1 or set(scene.get("actors") or {})!={"bayu","suzuki"} or ("end_offset" not in w and not terminal_cut):
        return False
    step=authored[0]
    if step.get("who")!="bayu" or step.get("with")!=["suzuki"] or step.get("direction") not in ("left","right"):return False
    sign=1 if step["direction"]=="right" else -1
    distance=float(step["distance"]);duration=float(step["dur"])
    access=step.get("v10_access_run") is True
    if access:
        if not (distance==530. and duration==5. and sign==1 and w.get("offset")==27440 and w.get("end_offset")==28440 and terminal_cut):return False
    elif not 350<=distance<=800 or not 1<=duration<=3:return False
    start={c:float(scene["actors"][c]["x"]) for c in ("bayu","suzuki")}
    run=[b for b in scene["beats"] if b[0]=="run"]
    if len(run)!=2 or {b[1] for b in run}!={"bayu","suzuki"} or abs(start["suzuki"]-start["bayu"]-490)>1:return False
    end={b[1]:float(b[2]) for b in run}
    if not all(abs(end[b[1]]-start[b[1]]-sign*distance)<1 and abs(float(b[3])-duration)<.01
               and 100<=end[b[1]]<=1810 and not b[4] for b in run):return False
    worlds={c:end[c]+float(w.get("end_offset",w["offset"])) for c in end}
    if not all((worlds[c]-start[c]-float(w["offset"]))*sign>350 for c in end):return False
    if nw.get("location")=="west_chase":
        if not all(c in nxt["actors"] and abs(nxt["actors"][c]["x"]+nw["offset"]-worlds[c])<2 for c in end):return False
    elif not (nw.get("location")=="east" and nw.get("transition")=="crosscut" and worlds=={"bayu":29570.,"suzuki":30060.}):
        return False
    return True


_EP25_TRACK_GROUP=("bayu","suzuki","nicol","iqbal","ara_hantu")


def ep25_tracking_group_positions(sc, width):
    """Validate exact five-person tracking-shot coordinates on the long master strip.

    These are local world coordinates, not the cropped 1920px viewport. Static
    plate packing would incorrectly squeeze/teleport the group, even though its
    centered .90 zoom camera keeps all five characters visible.
    """
    w=sc.get("world") or {}
    raw=sc.get("pos")
    if (sc.get("hospital_follow_group") is not True or w.get("map")!="hospital"
            or w.get("location")!="morgue_approach" or tuple(sc.get("cast") or ())!=_EP25_TRACK_GROUP
            or not isinstance(raw,dict) or set(raw)!=set(_EP25_TRACK_GROUP)):
        raise ValueError("Invalid exact five-person hospital tracking group")
    if any(type(raw[c]) not in (int,float) or not math.isfinite(raw[c]) for c in _EP25_TRACK_GROUP):
        raise ValueError("Non-finite tracking position")
    positions={c:float(raw[c]) for c in _EP25_TRACK_GROUP}
    centers=list(positions.values())
    if any(abs((b-a)-380.)>1e-6 for a,b in zip(centers,centers[1:])):
        raise ValueError("Hospital tracking group must retain the approved 380px formation")
    offset=float(w["offset"])
    if not all(80<=offset+x<=float(width)-80 for x in centers):
        raise ValueError("Hospital tracking group leaves physical master floor")
    return positions


def _ep25_group_world_run(sc,scene,nxt):
    """Validate the real leftward five-person retreat, never a same-frame loop."""
    authored=_script_runs(sc)
    w=scene.get("world") or {}
    if not authored or w.get("location")!="morgue_approach":return None
    try:
        from drama_master_world import location
        width=location("hospital","morgue_approach")["width"]
        expected=ep25_tracking_group_positions(sc,width)
        if (scene.get("hospital_follow_group") is not True or set(scene.get("actors") or {})!=set(expected)
                or w.get("map")!="hospital" or w.get("follow")!="bayu" or len(authored)!=1 or not nxt):
            return False
        step=authored[0]
        if (step.get("who")!="bayu" or tuple(step.get("with") or ())!=_EP25_TRACK_GROUP[1:]
                or step.get("direction")!="left" or float(step.get("distance",0))!=350.
                or float(step.get("dur",0))!=3. or step.get("pursuit")):return False
        offset,end_offset=float(w["offset"]),float(w["end_offset"])
        if abs(end_offset-offset+700.)>1e-6:return False
        runs=[(i,b) for i,b in enumerate(scene["beats"]) if b and b[0]=="run"]
        if len(runs)!=len(expected) or {b[1] for _,b in runs}!=set(expected):return False
        # Non-advancing run beats execute together; a matching wait covers all strides.
        if not any(b and b[0]=="wait" and float(b[1])>=3. for b in scene["beats"][runs[-1][0]+1:]):return False
        nw=nxt.get("world") or {}
        if (nw.get("map"),nw.get("location"))!=("hospital","morgue_approach") or nxt.get("hospital_follow_group") is not True:
            return False
        for _,b in runs:
            c=b[1]
            start=float(scene["actors"][c]["x"])
            end=float(b[2])
            world_end=end+end_offset
            if (abs(start-expected[c])>1e-6 or abs(end-start+350.)>1e-6
                    or abs(float(b[3])-3.)>1e-6 or b[4]
                    or not 80<=world_end<=float(width)-80
                    or abs(world_end-(offset+start)+1050.)>1e-6):return False
            if c not in nxt["actors"] or abs(world_end-float(nw["offset"])-float(nxt["actors"][c]["x"]))>1e-6:
                return False
        return True
    except (ValueError, KeyError, IndexError, TypeError):
        return False


def check_scenes(module_scenes: list, ep: dict | None = None) -> list[str]:
    acted = [s for s in module_scenes if s.get("kind") not in ("title", "card", "end") and s.get("beats") is not None]
    ep_scenes = (ep or {}).get("scenes") or []
    aligned = len(ep_scenes) == len(acted)
    issues = []
    for i, s in enumerate(acted):
        runs = [b for b in s.get("beats") or [] if isinstance(b, (list, tuple)) and b and b[0] == "run"]
        if s.get("source_scene", i if aligned else None) == 0 and ep_scenes:
            opening = _opening_stop(ep_scenes[0], s)
            if opening is not None:
                if not opening:
                    issues.append(f"scene {i} ({s.get('bg')}): pembuka lari belum utuh, searah, terlihat atau berhenti sebelum dialog")
                continue
        if aligned and _ep25_long_route(ep):
            physical=_ep25_world_run(ep_scenes[i],s,acted[i+1] if i+1<len(acted) else None)
            if physical is not None:
                if not physical:issues.append(f"scene {i}: long west chase physical run or continuity mismatch")
                continue
            group=_ep25_group_world_run(ep_scenes[i],s,acted[i+1] if i+1<len(acted) else None)
            if group is not None:
                if not group:issues.append(f"scene {i}: hospital five-person retreat physical run or continuity mismatch")
                continue
        if aligned:
            pursuit=_key_chase_stop(ep_scenes[i],s,acted[i+1] if i+1<len(acted) else None)
            if pursuit is not None:
                if not pursuit:issues.append(f"scene {i}: kejar Tuyul tidak menyambung/menapak atau posisi akhir tidak cocok")
                continue
        if aligned and _script_runs(ep_scenes[i]) and not runs:
            issues.append(f"scene {i} ({s.get('bg')}): naskah bilang lari tapi tokoh diam di tempat (lari dibuang)")
            continue
        if not runs:
            continue
        start = {c: (a or {}).get("x") for c, a in (s.get("actors") or {}).items()}
        end = {}
        arrived = set()
        for b in runs:
            if b[1] in arrived:
                continue                    # runs after a run-in are the same arrival (they came in and stop here)
            if s.get("run_entry") and _off(start.get(b[1])) and b[1] not in end:
                arrived.add(b[1])           # came running in from off screen = travelled from the previous set
                continue
            end[b[1]] = b[2]
        nxt = acted[i + 1] if i + 1 < len(acted) else None
        for c, x1 in end.items():
            x0 = start.get(c)
            entered, exited = _off(x0), _off(x1)
            if exited:
                # leaving is fine if the camera stays in the room on OTHER characters; the runner himself must
                # not show up again in the same set (that would be running in place)
                if nxt is not None and nxt.get("bg") == s.get("bg") and c in (nxt.get("actors") or {}):
                    issues.append(f"scene {i} ({s.get('bg')}): {c} lari keluar tapi adegan berikut di set yang sama - "
                                  "harus pindah ke ruangan/set lain")
            elif not entered:
                issues.append(f"scene {i} ({s.get('bg')}): {c} lari di tempat (mulai & berhenti di set yang sama, "
                              "tidak keluar frame / pindah set)")
    return list(dict.fromkeys(issues))


def check_module(module_path, ep=None) -> list[str]:
    import importlib.util
    spec = importlib.util.spec_from_file_location("_run_gate_mod", module_path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return check_scenes(list(getattr(m, "EPISODE", [])), ep)


def _is_run(b):
    return isinstance(b, (list, tuple)) and len(b) >= 4 and b[0] == "run"


def stage_transitions(module_scenes: list, ep: dict | None = None) -> list[str]:
    """Make chase runs travel: the last run group of a scene carries every runner OUT of the frame (when nobody of
    them speaks afterwards in that scene and the next acted scene is another set); in that next scene the same
    characters come running IN from the opposite edge to their marks. Mutates the module scene dicts in place."""
    notes = []
    acted_idx = [i for i, s in enumerate(module_scenes)
                 if s.get("kind") not in ("title", "card", "end") and s.get("beats") is not None]
    for n, i in enumerate(acted_idx):
        s = module_scenes[i]
        beats = list(s["beats"])
        run_pos = [k for k, b in enumerate(beats) if _is_run(b)]
        if not run_pos:
            continue
        nxt = module_scenes[acted_idx[n + 1]] if n + 1 < len(acted_idx) else None
        if nxt is None:
            continue
        if _ep25_long_route(ep):
            route=(s.get("world") or {}).get("location")
            if route=="west_chase":
                # Authored on-camera pair actually crosses world metres; keep
                # its exact endpoints for the dedicated strict gate below.
                continue
        same_set = nxt.get("bg") == s.get("bg")
        # every runner's LAST run in this scene carries them out (not only the final consecutive group);
        # run-in beats added for a run_entry scene are never turned into exits.
        acts = s.get("actors") or {}
        entry_ks, seen = set(), set()
        if s.get("run_entry"):
            for k in run_pos:
                c = beats[k][1]
                if c not in seen:
                    seen.add(c)
                    if _off((acts.get(c) or {}).get("x")):
                        entry_ks.add(k)
        last_by, pos_before = {}, {}
        cur = {c: (a or {}).get("x", 960) for c, a in acts.items()}
        for k, bt in enumerate(beats):
            if isinstance(bt, (list, tuple)) and bt and bt[0] in ("run", "walk") and len(bt) >= 3:
                if bt[0] == "run" and k not in entry_ks:
                    last_by[bt[1]] = k
                    pos_before[k] = cur.get(bt[1], 960)
                cur[bt[1]] = bt[2]
        for c in [c for c, k0 in last_by.items() if any(isinstance(bt, (list, tuple)) and bt and bt[0] == "say"
                                                        and bt[1] == c for bt in beats[k0 + 1:])]:
            last_by.pop(c)      # they still talk here after running -> no exit (gate decides)
        if same_set:   # camera stays in this room: only runners who are NOT in the next shot may leave
            for c in [c for c in last_by if c in (nxt.get("actors") or {})]:
                last_by.pop(c)
        if not last_by:
            continue
        group = sorted(last_by.values())
        runners = [beats[k][1] for k in group]
        start = {beats[k][1]: pos_before[k] for k in group}
        d = sum(beats[k][2] - pos_before[k] for k in group)
        left = d < 0
        # Translate the formation as a unit. Reversing the endpoint order
        # made runners pass through each other just before the cut.
        shift = -260 - max(start.values()) if left else 2180 - min(start.values())
        for k in group:
            c = beats[k][1]
            off = start[c] + shift
            bl = list(beats[k])
            bl[2] = off
            # Parallel runs have a matching wait. Extending just the motion
            # causes a cut before the last runner clears the frame.
            if len(bl) < 5 or bl[4]:
                bl[3] = max(float(bl[3]), 1.8)
            beats[k] = tuple(bl)
        s["beats"] = beats
        notes.append(f"{s.get('bg')}: {runners} lari keluar frame ({'kiri' if left else 'kanan'})")
        # entry: each runner comes running IN (from the opposite edge) in the next shot he appears in, when that
        # shot is in another set (the next scene, or a later one after a cutaway to other characters)
        targets = {}
        for c in runners:
            for j2 in acted_idx[n + 1:]:
                sc2 = module_scenes[j2]
                if c in (sc2.get("actors") or {}):
                    if sc2.get("bg") != s.get("bg"):
                        targets.setdefault(j2, []).append(c)
                    break
        for j2, entering in targets.items():
            ns = module_scenes[j2]
            na = ns.get("actors") or {}
            pre = [("cam", "wide")]
            marks = [na[c].get("x", 960) for c in entering if not _off(na[c].get("x", 960))]
            if not marks:
                continue
            offset = 2180 - min(marks) if left else -260 - max(marks)
            for c in entering:
                target = na[c].get("x", 960)
                if _off(target):
                    continue
                na[c]["x"] = target + offset
                pre.append(("run", c, target, 1.6, False))
            if len(pre) > 1:
                pre.append(("wait", 1.7))
                ns["beats"] = pre + list(ns.get("beats") or [])
                ns["run_entry"] = True
                notes.append(f"{ns.get('bg')}: {entering} masuk berlari dari {'kanan' if left else 'kiri'}")
    return notes



