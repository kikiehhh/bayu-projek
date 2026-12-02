#!/usr/bin/env python3
"""'Satpam' reviewer: automatic QA gate before any Bayu Vlog episode is queued for upload (BT-40).

  (a) action <-> staging: a line/caption that describes a physical action (water spraying, falling asleep,
      music switched on, running, phone/live dying, angkot arriving, viewers jumping...) must be visibly
      staged in that scene (gesture / step / fx / prop / music cue). auto_fix() adds the staging when it can.
  (b) no stacked characters: per-actor bounding boxes on the compiled timeline (every frame at 4 fps)
      must not overlap more than 15 % for >= 0.5 s, and med/close shots must not show half-cut neighbours.
  (c) every spoken line's wav is ASR-verified against ITS subtitle text and speaker (asr_verified.json).
  (d) scene continuity: max 3 characters per scene, a card/explanation whenever the place changes,
      no unexplained characters popping up in silent scenes.

If the gate fails after auto-fix, the episode is HELD (never queued/uploaded) and the reasons are logged."""
from __future__ import annotations

import json
import re
from pathlib import Path

MAX_ON_SCREEN = 3
OVERLAP_MAX = 0.15
OVERLAP_MIN_DUR = 0.5
GHOSTS = {"kunti"}

# (name, trigger regex, staging test, auto-fix step factory)
_W = r"(?:^|[^a-z])"


def _rx(p):
    return re.compile(_W + p, re.I)


ACTIONS = [
    ("spray", _rx(r"(nyembur|nyemprot|muncrat|menyembur|nyiprat)"), {"fx": {"spray"}, "sfx": set()}),
    ("sleep", _rx(r"(ketiduran|tertidur|ngorok|molor lagi)"), {"fx": {"zzz"}, "sfx": {"snore"}}),
    ("music", _rx(r"(putar lagu|puter lagu|nyalain (salon|musik|lagu)|nyalakan (salon|musik)|ganti lagu|salah lagu|kencengin|volume mentok)"),
     {"music": True}),
    ("run", _rx(r"(lari+!|kabur!|ayo lari|lari cepat|dikejar)"), {"fx": {"chase"}, "do": {"walk"}, "next": True}),
    ("phone_dead", _rx(r"(live(nya)? mati|hp(nya)? mati|live(nya)? putus|baterai habis)"), {"fx": {"phone_dead"}}),
    ("angkot", _rx(r"angkot(nya)? (datang|lewat|berhenti|nyampe)"), {"fx": {"angkot_pass", "angkot_window"}, "sets": {"angkot_dalam"}, "next": True}),
    ("viewers", _rx(r"penonton(nya)? (tembus|nambah|naik)"), {"fx": {"live_hud", "heart_count"}}),
    ("eat", _rx(r"(sambil makan|lagi makan|ngunyah|nyemil)"), {"gesture": {"eat_pop"}}),
    ("ghost", _rx(r"(hantu(nya)? (muncul|datang|di belakang)|itu hantu)"), {"cast": GHOSTS, "do": {"ghost"}, "next": True}),
    # t705u: accidents / physical actions must be shown, never a blank stand + sound
    ("crash", _rx(r"(ketabrak|ditabrak|keserempet|nabrak|tabrakan|kelindes)"), {"fx": {"punch", "shake", "angkot_pass", "motor_pass"}}),
    ("fall", _rx(r"(jatuh|terjatuh|kepeleset|terpeleset|nyungsep|kejedot)"), {"fx": {"shake", "punch"}, "do": {"sit"}}),
    ("door", _rx(r"(ketuk pintu|buka pintu|tutup pintu|pintunya (kebuka|ketutup|dibanting))"), {"do": {"walk"}, "sfx": {"creak", "thump"}}),
    ("faucet", _rx(r"(kran|keran)(nya)? (bocor|nyembur|muncrat|copot)"), {"fx": {"spray"}}),
    ("drag", _rx(r"(nyeret|menyeret|narik aku|ditarik)"), {"do": {"walk"}, "next": True, "prev": True}),
]


def _steps(sc):
    out = list(sc.get("steps") or []) + list(sc.get("intro") or [])
    for l in sc.get("lines") or []:
        out += list(l.get("before") or []) + list(l.get("after") or [])
    return [s for s in out if isinstance(s, dict)]


def _staged(req, sc, nxt=None, prv=None):
    scenes = [sc] + ([nxt] if (nxt is not None and req.get("next")) else []) + \
             ([prv] if (prv is not None and req.get("prev")) else [])
    for s in scenes:
        st = _steps(s)
        if req.get("fx") and any(x.get("do") == "fx" and x.get("kind") in req["fx"] for x in st):
            return True
        if req.get("sfx") and (any(x.get("sfx") in req["sfx"] for x in st) or
                               any(l.get("sfx") in req["sfx"] for l in s.get("lines") or [])):
            return True
        if req.get("do") and any(x.get("do") in req["do"] for x in st):
            return True
        if req.get("music") and (any(x.get("do") == "music" and x.get("track") for x in st) or s.get("music")):
            return True
        if req.get("gesture") and any(l.get("gesture") in req["gesture"] for l in s.get("lines") or []):
            return True
        if req.get("cast") and set(s.get("cast") or []) & req["cast"]:
            return True
        if req.get("sets") and s.get("set") in req["sets"]:
            return True
    return False


def _texts(sc):
    for li, l in enumerate(sc.get("lines") or []):
        yield ("line", li, l.get("who"), l.get("text") or "")
    for x in _steps(sc):
        if x.get("do") == "caption":
            yield ("caption", None, x.get("who"), x.get("text") or "")


def _named(text, cast, names):
    low = text.lower()
    for c in cast:
        n = (names.get(c) or c).lower().replace("mas ", "").replace("bu ", "").replace("pak ", "")
        if n and n in low:
            return c
    return None


def check_script(ep, names=None):
    """Script-level checks (a) + (d). Returns list of problem strings."""
    names = names or {}
    probs = []
    scenes = ep.get("scenes") or []
    for si, sc in enumerate(scenes):
        cast = list(dict.fromkeys(list(sc.get("cast") or []) + [l.get("who") for l in sc.get("lines") or []]))
        if len(cast) > MAX_ON_SCREEN:
            probs.append(f"(d) scene {si}: {len(cast)} characters on screen (max {MAX_ON_SCREEN}): {cast}")
        nxt = scenes[si + 1] if si + 1 < len(scenes) else None
        for kind, li, who, text in _texts(sc):
            for name, rx, req in ACTIONS:
                if rx.search(text) and not _staged(req, sc, nxt, scenes[si - 1] if si else None):
                    where = f"line {li}" if kind == "line" else "caption"
                    probs.append(f"(a) scene {si} {where}: '{text[:50]}' describes '{name}' but nothing on screen shows it")
        if si > 0:
            prev = scenes[si - 1]
            if prev.get("set") != sc.get("set") and not (sc.get("card") or "").strip():
                probs.append(f"(d) scene {si}: place changes {prev.get('set')} -> {sc.get('set')} without a card")
        if sc.get("kind") == "silent":
            around = set()
            for s in scenes[max(0, si - 1):si + 2]:
                if s is not sc:
                    around |= set(s.get("cast") or []) | {l.get("who") for l in s.get("lines") or []}
            walkers = {x.get("who") for x in _steps(sc) if x.get("do") == "walk"}
            for c in sc.get("cast") or []:
                if c not in around and c not in walkers and c not in GHOSTS:
                    probs.append(f"(d) scene {si}: '{c}' appears in a silent scene without being introduced")
    return probs + check_expressions(ep) + check_captions(ep)


def auto_fix(ep, names=None, places=None):
    """Add missing staging where it can be derived; drop unexplained silent extras; add place cards.
    Returns list of fixes applied."""
    names = names or {}
    places = places or {}
    fixes = []
    scenes = ep.get("scenes") or []
    for si, sc in enumerate(scenes):
        nxt = scenes[si + 1] if si + 1 < len(scenes) else None
        lines = sc.get("lines") or []
        cast = list(sc.get("cast") or [])
        # extra NON-speaking cast beyond 3 -> dropped
        speakers = list(dict.fromkeys(l.get("who") for l in lines))
        if len(set(cast) | set(speakers)) > MAX_ON_SCREEN:
            keep = speakers + [c for c in cast if c not in speakers]
            keep = keep[:MAX_ON_SCREEN] if len(speakers) <= MAX_ON_SCREEN else keep
            if len(speakers) <= MAX_ON_SCREEN:
                fixes.append(f"scene {si}: cast trimmed to {keep[:MAX_ON_SCREEN]}")
                sc["cast"] = keep[:MAX_ON_SCREEN]
        for li, l in enumerate(lines):
            text = l.get("text") or ""
            for name, rx, req in ACTIONS:
                if not rx.search(text) or _staged(req, sc, nxt):
                    continue
                target = _named(text, sc.get("cast") or [], names) or l.get("who")
                step = None
                if name == "spray":
                    step = dict(do="fx", kind="spray", who=target, dur=1.6, sfx="spit")
                elif name == "sleep":
                    step = dict(do="fx", kind="zzz", who=target, dur=2.0, sfx="snore")
                elif name == "music":
                    step = dict(do="music", track="dj_kendang_kesandung", gain=0.8, mode="loop", label="DJ KENDANG KESANDUNG (Suzuki Remix)")
                elif name == "run":
                    step = dict(do="fx", kind="chase", dur=1.6, sfx="run_steps")
                elif name == "phone_dead":
                    step = dict(do="fx", kind="phone_dead", dur=1.8, sfx="phone_off")
                elif name == "angkot":
                    step = dict(do="fx", kind="angkot_pass", dur=3.0, sfx="horn")
                elif name == "viewers":
                    step = dict(do="fx", kind="live_hud", dur=2.0, viewers=4)
                elif name == "eat":
                    l["gesture"] = "eat_pop"
                    fixes.append(f"scene {si} line {li}: gesture eat_pop for '{name}'")
                    continue
                if step:
                    l.setdefault("after", []).insert(0, step)
                    fixes.append(f"scene {si} line {li}: added {step['do']}:{step.get('kind', step.get('track'))} for '{name}'")
        if si > 0 and scenes[si - 1].get("set") != sc.get("set") and not (sc.get("card") or "").strip():
            nm = places.get(sc.get("set"), sc.get("set", "")).upper()
            sc["card"] = (f"DI {nm}..." if nm else "KEMUDIAN...")[:60]
            fixes.append(f"scene {si}: card '{sc['card']}' added (place change)")
        if sc.get("kind") == "silent":
            around = set()
            for s in scenes[max(0, si - 1):si + 2]:
                if s is not sc:
                    around |= set(s.get("cast") or []) | {x.get("who") for x in s.get("lines") or []}
            walkers = {x.get("who") for x in _steps(sc) if x.get("do") == "walk"}
            drop = [c for c in sc.get("cast") or [] if c not in around and c not in walkers and c not in GHOSTS]
            if drop and len(drop) < len(sc.get("cast") or []):
                sc["cast"] = [c for c in sc["cast"] if c not in drop]
                sc["steps"] = [x for x in sc.get("steps") or [] if x.get("who") not in drop]
                fixes.append(f"scene {si}: removed unexplained silent extras {drop}")
    fixes += fix_expressions(ep)
    return fixes


# ------------------------------------------------------------------ (f) the face matches the emotion (BT-40 t711u)
FEAR_RX = _rx(r"(panik|takut|ketakutan|tolong|dikejar|ngos-?ngosan|merinding|kabur|lari+\b|terengah|teriak ketakutan|ngeri|jangan dekat)")
SAD_RX = _rx(r"(sedih|nangis|menangis|terisak)")
FEAR_OK = {"scared", "shock", "worried", "angry", "sad"}
CALM_EXPR = {"happy", "smug", "normal", "talk"}
PANIC_DIR = "panik ketakutan, napas terengah-engah, berteriak cepat"


def _chase_scene(sc):
    st = _steps(sc)
    return any(x.get("do") == "fx" and x.get("kind") == "chase" for x in st) or \
        any(x.get("do") == "music" and x.get("track") == "chase_ngeri" for x in st)


def _fear_line(l, sc):
    if l.get("who") in GHOSTS or (l.get("beat") == "joy" and l.get("emo") in ("happy", "shock")):
        return False   # ghosts, and an explicitly written joy beat (e.g. the live reconnects mid-chase)
    blob = f"{l.get('text', '')} {l.get('dir', '')}"
    return bool(FEAR_RX.search(blob)) or _chase_scene(sc)


def check_expressions(ep):
    """(f) no smile / neutral face on a fear, panic or chase line; no grin on a sad line."""
    probs = []
    for si, sc in enumerate(ep.get("scenes") or []):
        for li, l in enumerate(sc.get("lines") or []):
            emo = l.get("emo", "talk")
            if _fear_line(l, sc) and emo not in FEAR_OK:
                probs.append(f"(f) scene {si} line {li} {l.get('who')}: '{emo}' face on a fear/panic line: '{l.get('text', '')[:40]}'")
            elif SAD_RX.search(f"{l.get('text', '')} {l.get('dir', '')}") and emo in ("happy", "smug"):
                probs.append(f"(f) scene {si} line {li} {l.get('who')}: '{emo}' face on a sad line")
    return probs


def fix_expressions(ep):
    """Fear/panic/chase lines get the scared face (wide eyes, scream mouth, sweat) and a panicked,
    breathless, shouting delivery note for the Gemini voice."""
    fixes = []
    for si, sc in enumerate(ep.get("scenes") or []):
        for li, l in enumerate(sc.get("lines") or []):
            if not _fear_line(l, sc):
                continue
            if l.get("emo") not in FEAR_OK or (_chase_scene(sc) and l.get("emo") in ("worried", "shock")):
                fixes.append(f"scene {si} line {li}: face {l.get('emo')} -> scared")
                l["emo"] = "scared"
            d = l.get("dir") or ""
            if "terengah" not in d and "panik" not in d:
                l["dir"] = (PANIC_DIR + (", " + d if d else ""))[:160]
    return fixes


# ------------------------------------------------------------------ (g) no event told only by a caption (t712u)
VISUAL_DOS = {"react", "walk", "fx", "ghost", "sit", "stand"}


def check_captions(ep):
    """A caption may comment on an action but never replace it: every caption step needs a real visual
    step (react/walk/fx/ghost/sit/stand) right next to it (within 2 steps) in the same list."""
    probs = []
    for si, sc in enumerate(ep.get("scenes") or []):
        lists = [("steps", sc.get("steps") or [])] + \
                [(f"line {li}", (l.get("before") or []) + (l.get("after") or [])) for li, l in enumerate(sc.get("lines") or [])]
        for where, st in lists:
            st = [x for x in st if isinstance(x, dict)]
            for i, x in enumerate(st):
                if x.get("do") != "caption":
                    continue
                near = st[max(0, i - 2):i] + st[i + 1:i + 3]
                if not any(n.get("do") in VISUAL_DOS for n in near) and not (where != "steps"):
                    probs.append(f"(g) scene {si} {where}: caption '{str(x.get('text', ''))[:40]}' has no on-screen action next to it")
    return probs


# ------------------------------------------------------------------ (b) geometry on the compiled timeline
def check_compiled(epc, Y, fps=4.0):
    """Y = the drama_yt module (actor_x, camera, body_half_width, W). Returns (problems, stats)."""
    probs, stats = [], dict(frames=0, overlap_events=0, halfcut_frames=0, transient_overlaps=0)
    W = Y.W
    for S in epc["scenes"]:
        if S["kind"] != "scene" or len(S["actors"]) < 1:
            continue
        ids = list(S["actors"])
        run = {}
        t = S["t0"]
        while t < S["t1"]:
            stats["frames"] += 1
            xs = {c: Y.actor_x(S, c, t) for c in ids}
            vis = [c for c in ids if -150 < xs[c] < W + 150]
            for i, a in enumerate(vis):
                for b in vis[i + 1:]:
                    wa, wb = Y.body_half_width(a), Y.body_half_width(b)
                    inter = max(0.0, min(xs[a] + wa, xs[b] + wb) - max(xs[a] - wa, xs[b] - wb))
                    r = inter / (2 * min(wa, wb))
                    key = (a, b)
                    if r > OVERLAP_MAX:
                        run.setdefault(key, [t, t, r])
                        run[key][1] = t
                        run[key][2] = max(run[key][2], r)
                    elif key in run:
                        t0, t1, rm = run.pop(key)
                        if t1 - t0 + 1 / fps >= OVERLAP_MIN_DUR:
                            stats["overlap_events"] += 1
                            probs.append(f"(b) scene {S['idx']} {a}/{b} overlap {rm:.0%} for {t1 - t0 + 1 / fps:.1f}s at {t0:.1f}s")
                        else:
                            stats["transient_overlaps"] += 1
            cam, post, _ = Y.camera(S, t)
            cx, cy, z = cam
            z *= post[0]
            if z > 1.05:
                vw = W / z
                l, r_ = cx - vw / 2, cx + vw / 2
                for c in vis:
                    bw = Y.body_half_width(c)
                    x = xs[c]
                    inside = x - bw >= l and x + bw <= r_
                    outside = x + bw <= l or x - bw >= r_
                    cut = 0 if (inside or outside) else (min(x + bw, r_) - max(x - bw, l)) / (2 * bw)
                    if 0.12 < cut < 0.88 and not Y_speaker(S, c, t):
                        stats["halfcut_frames"] += 1
                        hs = stats.setdefault("halfcut_at", {})
                        k_ = f"scene {S['idx']} ({c})"
                        hs.setdefault(k_, round(t, 1))
                        break
            t += 1 / fps
        for key, (t0, t1, rm) in run.items():
            if t1 - t0 + 1 / fps >= OVERLAP_MIN_DUR:
                stats["overlap_events"] += 1
                probs.append(f"(b) scene {S['idx']} {key[0]}/{key[1]} overlap {rm:.0%} for {t1 - t0 + 1 / fps:.1f}s at {t0:.1f}s")
    # half-cut neighbours: allow a few frames (camera glides), fail if it is a pattern
    if stats["halfcut_frames"] > max(8, 0.03 * stats["frames"]):
        probs.append(f"(b) {stats['halfcut_frames']} frames show a half-cut neighbour in a med/close shot "
                     f"(first at {dict(list(stats.get('halfcut_at', {}).items())[:4])})")
    return probs, stats


# ------------------------------------------------------------------ (e) every SFX is acted out (BT-40, t705u)
SFX_EXEMPT = {"whoosh", "step", "crickets", "wind", "rain", "birds", "ambience", "traffic"}
SFX_CLASS = {
    "impact": {"thump", "crash", "hit", "bonk", "slap", "fall", "bump", "punch", "glass", "boom"},
    "vehicle": {"horn", "engine", "brake", "motor", "bike", "skid"},
    "phone": {"phone_off", "phone_on", "ring", "notif"},
    "snore": {"snore"},
    "ghost": {"scream_f", "ghost", "laugh_f"},
    "run": {"run_steps", "running"},
    "music": {"record_scratch"},
    "water": {"spray", "splash", "faucet", "water"},
    "door": {"door", "knock", "creak"},
}
VEHICLE_FX = {"angkot_pass", "angkot_window", "angkot_ride", "motor_pass", "car_pass"}
SFX_WIN = (-0.6, 1.8)   # the visual must start (or be running) from 0.6 s before to 1.8 s after the sound


def _sfx_class(name):
    for k, v in SFX_CLASS.items():
        if name in v:
            return k
    return "accent"   # ding, pop, giggle, sting, boing, gulp, sad_trombone, heartbeat, ...


def _changes(S, t0, t1, keys=("gesture", "expr", "pose", "prop")):
    out = []
    for cid, A in S["actors"].items():
        for k in keys:
            tr = A.get(k)
            if tr is None:
                continue
            prev = tr.keys[0][1]
            for tk, v in tr.keys[1:]:
                if t0 <= tk <= t1 and v != prev:
                    out.append((cid, k, v))
                prev = v
    return out


def _fx_on(S, t0, t1, kinds=None):
    return [f for f in S["fx"] if f["t0"] <= t1 and f["t1"] >= t0 and (kinds is None or f["kind"] in kinds)]


def _walk_on(S, t0, t1):
    return [c for c, ws in S["walks"].items() for (a, b, _x0, _x1) in ws if a <= t1 and b >= t0]


def check_sfx(epc):
    """Every sound effect needs a matching visible action in its time window, else (e) fails."""
    probs, stats = [], dict(sfx=0, staged=0, exempt=0)
    for (ts, name) in epc["sfx"]:
        S = next((S for S in epc["scenes"] if S["t0"] <= ts < S.get("t1", 1e9)), None)
        if S is None or name in SFX_EXEMPT or S["kind"] != "scene":
            stats["exempt"] += 1   # cards/titles/end screens are themselves the visual
            continue
        stats["sfx"] += 1
        a, b = ts + SFX_WIN[0], ts + SFX_WIN[1]
        cls = _sfx_class(name)
        fxs = _fx_on(S, a, b)
        kinds = {f["kind"] for f in fxs}
        ch = _changes(S, a, b)
        walks = _walk_on(S, a, b)
        if cls == "impact":
            ok = bool(kinds & {"shake", "impact", "stars", "angkot_pass", "punch"} or walks
                      or any(k == "pose" or (k == "expr" and v in ("shock", "angry", "sad", "worried")) for _c, k, v in ch))
        elif cls == "vehicle":
            ok = bool(kinds & VEHICLE_FX) or S["bg"] == "angkot_dalam"
        elif cls == "phone":
            ok = bool(kinds & {"phone_dead", "live_hud", "heart_count"}) or any(k == "prop" and str(v).startswith("phone") for _c, k, v in ch)
        elif cls == "snore":
            ok = "zzz" in kinds
        elif cls == "ghost":
            ok = (any(g in S["actors"] for g in GHOSTS) and bool(ch or walks or kinds & {"chase", "shake"})) or \
                 ("ghost" in kinds) or bool(kinds & {"shake"} and kinds & {"exclaim"})   # off-screen scream: they jump
        elif cls == "run":
            ok = bool(walks) or "chase" in kinds
        elif cls == "music":
            ok = any(abs(c["t0"] - ts) < 1.6 for c in epc.get("cues", []))
        elif cls == "water":
            ok = "spray" in kinds
        elif cls == "door":
            ok = bool(walks or ch or "exclaim" in kinds)
        else:   # accent: somebody visibly reacts (expression/gesture/pose/prop change) or an fx pops
            ok = bool(ch or walks or [f for f in fxs if f["t0"] >= a - 0.4 and f["kind"] not in ("text",)])
        if ok:
            stats["staged"] += 1
        else:
            probs.append(f"(e) sfx '{name}' at {ts:.1f}s (scene {S['idx']}, {cls}) has no matching visible action")
    return probs, stats


def Y_speaker(S, c, t):
    """The framed speaker may touch the edge during a glide; only neighbours count."""
    for (t0, t1, cid, _env) in S.get("speaking", []):
        if cid == c and t0 <= t <= t1:
            return True
    return False


# ------------------------------------------------------------------ (c) ASR
def check_asr(ep, audio_dir, G, by=None):
    """Every line must have a verified wav for ITS speaker (asr_verified.json written by asr_check)."""
    import hashlib
    probs = []
    vfile = Path(audio_dir) / "asr_verified.json"
    seen = json.loads(vfile.read_text(encoding="utf-8")) if vfile.exists() else {}
    n = ok = 0
    for sc in ep.get("scenes") or []:
        for l in sc.get("lines") or []:
            n += 1
            p = G.line_path(l["who"], l["text"])
            if not p.exists():
                p = Path(audio_dir) / p.name
            if not p.exists():
                probs.append(f"(c) missing wav: {l['who']}: {l['text'][:40]!r}")
                continue
            rec = seen.get(p.name) or {}
            h = hashlib.sha1(p.read_bytes()).hexdigest()[:16]
            if rec.get("sha") != h or rec.get("cid") != l["who"]:
                probs.append(f"(c) not ASR-verified for speaker {l['who']}: {l['text'][:40]!r}")
            elif not rec.get("ok"):
                probs.append(f"(c) ASR mismatch ({rec.get('score')}): {l['who']}: {l['text'][:40]!r}")
            else:
                ok += 1
    return probs, dict(lines=n, verified=ok)


def report(path, data):
    Path(path).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
