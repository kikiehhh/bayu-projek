"""Scene-timed original Bayu/Nicol sound design; dialogue always stays centered."""
from __future__ import annotations

import re
import subprocess
from hashlib import sha256
from pathlib import Path

import numpy as np

HOSPITAL = {"rs_lorong", "rs_lobi", "rs_bangsal", "rs_toilet", "rs_tangga"}
TERROR_SETS = HOSPITAL | {"gedung_tua", "rumah_angker", "kuburan", "depan_gedung_tua"}
SCRAPE = re.compile(r"\b(?:seret\w*|ngesot|gesekan)\b", re.I)
DOOR = re.compile(r"\b(?:pintu besi|engsel|pintu berderit|pintu karatan)\b", re.I)
RELIEF_MOODS = {"fun", "comedy", "happy", "chill", "calm", "relax", "lucu"}
HORROR_LABELS = {"spooky", "horror", "horor", "seram"}
NORMAL_LABELS = RELIEF_MOODS | {"normal", "ordinary", "neutral", "netral", "komedi", "slice-of-life"}
HERO_GHOSTS = {"suster_ngesot", "kunti", "hantu_dokter"}
SHARED_SCORE_CHANNELS = {"pararel", "bayu", "diamond", "nicol"}
HORROR_FX = {"ghost_reveal", "scream_f", "heartbeat"}
# Explicit songs staged as sound coming from Suzuki's angkot, not writer music hints.
SUZUKI_TRACKS = {
    "bgm_suzuki_01", "bgm_suzuki_02", "dj_funkot_ugal", "dj_kazoo_kocak",
    "dj_cicit_bebek", "dj_koplo_mabuk", "dj_drop_dulu", "dj_kendang_kesandung",
    "dj_terompet_goyang", "dj_nanana_ngaco", "dj_funkot_jedag",
    "dj_funkot_kentongan", "dj_funkot_sirene",
}
BEDS = {"lorong-senyap-loop", "napas-dinding-loop", "kejaran-loop"}
REAL_THREAT = re.compile(r"\b(?:ngesot|hantu|arwah|mencekam|dibuntuti|mengintai|dikejar)\b", re.I)
# Keep the exact owner-approved master, not a new encode of the composition.
APPROVED_SCORE = "lorong-nada-gesek"
APPROVED_MP3 = Path(__file__).resolve().parent / "drama_assets" / "score" / "Lorong-Nada-Gesek.mp3"
APPROVED_SHA256 = "b01e5cc01c48aad773b2e358abd17f2a5ef40008a801d39570a86a4c36c0c387"

# The rest of the original score bank remains available as contrast.
SCORE_FEATURE = {"pararel": "bayu-besi-berbisik", "diamond": "nicol-denyut-tak-selesai"}
SCORE_RESERVES = {
    "fear": ("dinding-merapat", "lorong-bernapas"),
    "chase": ("lari-tanpa-jalan", "dinding-merapat"),
    "suspense": ("jejak-belum-terjawab", "lorong-bernapas"),
}
SCORE_NAMES = {APPROVED_SCORE, "padam-lorong-besi"} | set(SCORE_FEATURE.values()) | {name for bank in SCORE_RESERVES.values() for name in bank}


def palette(name, sr):
    if name == APPROVED_SCORE:
        try:
            data = APPROVED_MP3.read_bytes()
            if sha256(data).hexdigest() != APPROVED_SHA256:
                raise RuntimeError("approved score bytes changed")
            raw = subprocess.run(
                ["ffmpeg", "-v", "error", "-f", "mp3", "-i", "pipe:0",
                 "-f", "f32le", "-ac", "2", "-ar", str(sr), "pipe:1"],
                input=data, check=True, capture_output=True).stdout
        except (OSError, subprocess.CalledProcessError) as exc:
            # A stale or unreadable approved master must never get a new provenance stamp.
            raise RuntimeError("cannot decode approved score") from exc
        # ID3/LAME padding at the ends is silent and harmless; do not normalize.
        return np.frombuffer(raw, dtype="<f4").reshape(-1, 2)
    if name in SCORE_NAMES:
        from drama_horror_score import render
    else:
        from drama_horror_palette import render
    return render(name, sr)


class ScoreRotation:
    def __init__(self, epc, channel):
        episode = epc.get("ambient_epid") or (epc.get("meta") or {}).get("epid") or "ep"
        self.feature = SCORE_FEATURE[channel]
        self.used_feature = False
        self.approved_uses = set()
        self.last = None
        self.index = int.from_bytes(sha256(f"{channel}:{episode}".encode()).digest()[:4], "big")

    def choose(self, mood, *, allow_primary=True):
        if allow_primary and mood not in self.approved_uses and self.last != APPROVED_SCORE:
            self.approved_uses.add(mood)
            self.last = APPROVED_SCORE
            return APPROVED_SCORE
        if mood == "fear" and not self.used_feature:
            self.used_feature = True
            self.last = self.feature
            return self.feature
        choices = [n for n in SCORE_RESERVES[mood] if n != self.last]
        if not choices:
            return None
        name = choices[self.index % len(choices)]
        self.index += 1
        self.last = name
        return name


def _first_gap(start, limit, speech, need=.65):
    pen = start
    for say in speech:
        a, b = say["t0"] - .12, say["t1"] + .12
        if b < pen:
            continue
        if a - pen >= need and pen + need <= limit:
            return pen
        pen = max(pen, b)
        if pen + need > limit:
            return None
    return pen if pen + need <= limit else None


def supernatural_fx(sc):
    return [f for f in sc.get("fx", ()) if (
        (f.get("kind") == "ghost_glitch" and f.get("who") in HERO_GHOSTS)
        or (f.get("kind") == "ghost_shadow" and (f.get("p") or {}).get("ghost") in HERO_GHOSTS))]


def horror_scene(sc):
    """Only scene-local, affirmative horror staging can enable a horror bus."""
    if sc.get("kind") != "scene" or sc.get("sound_context") is None:
        return False
    ctx = sc.get("sound_context") or {}
    override = ctx.get("horror_audio")
    if override is True or override is False:
        return override
    mood = str(ctx.get("mood") or "").strip().lower()
    genre = str(ctx.get("genre") or "").strip().lower()
    if mood in NORMAL_LABELS or genre in NORMAL_LABELS:
        return False
    # Generic writer mood alone is not enough, even if all scenes were "spooky".
    actors = sc.get("actors") or {}
    return bool(genre in HORROR_LABELS or supernatural_fx(sc) or HERO_GHOSTS.intersection(actors))


def containing_scene(scenes, time):
    return next((sc for sc in scenes if sc["t0"] <= time < sc["t1"]), None)


def phone_funkot_end(epc, scene, cue):
    """Only the staged and visible phone playback in Bayu's hospital escape."""
    start = cue["t0"]
    if (epc.get("ambient_channel") not in {"bayu", "pararel"}
            or epc.get("ambient_epid") != "ep21"
            or scene.get("bg") != "rs_kamar_mayat"
            or (scene.get("sound_context") or {}).get("phone_funkot") != "iqbal"
            or cue.get("track") != "dj_funkot_sirene" or cue.get("mode") != "loop"):
        return start
    actor = (scene.get("actors") or {}).get("iqbal") or {}
    activity, visibility = actor.get("act"), actor.get("vis")
    if activity is None or visibility is None or not 100 < actor.get("x0", -1) < 1820:
        return start
    if any(seg[0] <= start < seg[1] for seg in scene.get("walks", {}).get("iqbal", ())):
        return start
    end = min(scene["t1"], cue["t1"], start + 12)
    # When the phone goes away, the character walks off, or the shot ends,
    # do not keep its music playing like a soundtrack.
    for seg in scene.get("walks", {}).get("iqbal", ()):
        if start < seg[0] < end:
            end = seg[0]
    t = start
    while t < end:
        if activity.at(t) != "main_hp" or not visibility.at(t):
            return t
        t += .05
    return end


def bayu24_phone_lure_end(epc, scene, cue):
    """Exact authored Bayu24 lure, only while Suzuki visibly carries his phone."""
    start, end = cue["t0"], cue["t1"]
    if (epc.get("ambient_channel") not in {"bayu", "pararel"}
            or epc.get("ambient_epid") != "ep26" or scene.get("source_scene") != 0
            or cue.get("track") != "dj_funkot_ugal" or cue.get("mode") != "loop"):
        return start
    covering = [s for s in epc["scenes"] if s["t0"] < end and start < s["t1"]]
    authored = [s for s in covering if s.get("kind") == "scene"]
    if [s.get("source_scene") for s in authored] != [0, 1, 2, 3, 4]:
        raise ValueError("Bayu24 lure: missing expected scene sequence")
    for s in authored:
        a = (s.get("actors") or {}).get("suzuki", {})
        prop, visible = a.get("prop"), a.get("vis")
        if prop is None or visible is None:
            raise ValueError("Bayu24 lure: Suzuki phone missing")
        lo, hi = max(start, s["t0"]), min(end, s["t1"])
        # Check every change as well as interval endpoints (no sampling gaps).
        times = {lo, max(lo, hi - 1e-7)}
        for track in (prop, visible):
            times.update(t for t, _ in track.keys if lo <= t < hi)
        if any(prop.at(t) != "phone" or not visible.at(t) for t in times):
            raise ValueError("Bayu24 lure: phone must stay visibly carried until stop")
    return end


def allowed_cues(epc):
    """Only keep authorized diegetic songs, bounded by their visible scene."""
    for c in epc.get("cues", ()):
        if c.get("track") not in SUZUKI_TRACKS:
            continue
        sc = containing_scene(epc["scenes"], c["t0"])
        if not sc or sc.get("kind") != "scene":
            continue
        if sc.get("bg") == "angkot_dalam" and "suzuki" in (sc.get("actors") or {}):
            end = min(c["t1"], sc["t1"])
        elif c.get("mode") == "pass":
            fx = [f for f in sc.get("fx", ()) if f.get("kind") == "angkot_pass"
                  and f["t0"] <= c["t0"] < f["t1"]]
            if not fx:
                continue
            end = min(c["t1"], sc["t1"], fx[0]["t1"])
        elif epc.get("ambient_epid")=="ep25" and c.get("track")=="dj_funkot_ugal" and c.get("mode")=="once":
            demo=next((f for f in sc.get("fx",()) if f.get("kind")=="headset_demo" and f["t0"]<=c["t0"]<f["t1"]),None)
            if not demo or "suzuki" not in sc.get("actors",{}):continue
            end=min(c["t1"],demo["t1"]-.42,sc["t1"],c["t0"]+1.25)
        elif epc.get("ambient_epid") == "ep26" and c.get("track") == "dj_funkot_ugal":
            end = bayu24_phone_lure_end(epc, sc, c)
        else:
            end = phone_funkot_end(epc, sc, c)
        if end > c["t0"]:
            yield dict(c, t1=end)


def horror_fx_stop(name, start, scenes):
    """Bound authored horror stingers; neutral sound effects keep their normal tails."""
    if name not in HORROR_FX:
        return None
    sc = containing_scene(scenes, start)
    return sc["t1"] if sc and horror_scene(sc) else start


def plan(epc):
    """Return (scene-anchored events, available legacy reveal times)."""
    channel = epc.get("ambient_channel") or "pararel"
    nicol = channel in {"nicol", "diamond"}
    speech = sorted(epc["speech"], key=lambda s: s["t0"])
    events = []
    scrape = door = steps = reveal = relief = rise = False
    prev_tension = False
    score_rotation = ScoreRotation(epc, "diamond" if nicol else "pararel")
    legacy = [float(t) for t, name in epc.get("sfx", []) if name == "ghost_reveal"]
    staged_reveal = any(horror_scene(sc) and any(f["kind"] == "ghost_glitch" for f in supernatural_fx(sc))
                        for sc in epc["scenes"])
    first_score_reveal = next((sc for sc in epc["scenes"]
                               if horror_scene(sc) and sc["t1"] - sc["t0"] >= 4
                               and any(f["kind"] == "ghost_glitch" for f in supernatural_fx(sc))), None)

    def add(name, start, end, gain, role, pan=0):
        if end > start:
            events.append(dict(name=name, t0=start, t1=end, gain=gain, role=role, pan=pan))

    for scene_idx, sc in enumerate(epc["scenes"]):
        if sc.get("kind") != "scene":
            continue
        start, end = sc["t0"], sc["t1"]
        ctx = sc.get("sound_context") or {}
        bg = sc.get("bg") or ""
        mood = ctx.get("mood") or ""
        body = ctx.get("text") or ""
        gl = [f["t0"] for f in supernatural_fx(sc) if f["kind"] == "ghost_glitch"]
        tension = horror_scene(sc)
        running = bool(sc.get("runs")) and tension
        if tension and sc.get("flashlight_only"):
            ignition = min((f["t0"] for f in sc.get("fx", []) if f["kind"] == "flashlight_on"
                            and start <= f["t0"] < end), default=end)
            # Leave the blackout to voices and practical Foley. The cue builds only with light.
            add("napas-dinding-loop", ignition, end, .16, "bed")
            add("padam-lorong-besi", ignition + .16, end, .67, "underscore")
            prev_tension = True
            continue
        if tension:
            if nicol:
                bed = "napas-dinding-loop"
            else:
                bed = "kejaran-loop" if running else "lorong-senyap-loop"
            add(bed, start, end, .31 if nicol else .38, "bed")
            # Extra harmonic underscore is a separate bus, never a replacement for spot SFX.
            fear = bool(supernatural_fx(sc) or mood in HORROR_LABELS or REAL_THREAT.search(body))
            if end - start >= 4.0 and mood not in RELIEF_MOODS:
                cue_class = "fear" if gl else ("chase" if running and fear else ("fear" if fear else "suspense"))
                # Leave contrast leading up to the first staged reveal; use the
                # approved theme there rather than spending it on the preceding cue.
                early = first_score_reveal is not None and start < first_score_reveal["t0"]
                name = score_rotation.choose(cue_class, allow_primary=not early)
                if name:
                    gain = ({"fear": .60, "chase": .55, "suspense": .34} if not nicol else
                            {"fear": .49, "chase": .43, "suspense": .27})[cue_class]
                    # Use the original dissonant hospital cue for the quiet lead-in.
                    # Retain the approved reveal theme and chase palette.
                    if bg in HOSPITAL and cue_class == "suspense":
                        name = "padam-lorong-besi"
                    add(name, start, end, min(.82, gain * 1.42), "underscore")
            if not nicol and not staged_reveal and not scrape and bg in HOSPITAL and SCRAPE.search(body):
                gap = _first_gap(start + .5, min(end - .1, start + 22), speech)
                if gap is not None:
                    add("seretan-jauh", gap, min(end, gap + 2.8), .40, "foley", -.34)
                    scrape = True
            if nicol and not door and DOOR.search(body):
                gap = _first_gap(start + .5, min(end - .1, start + 16), speech)
                if gap is not None:
                    add("pintu-besi", gap, min(end, gap + 1.8), .29, "foley", .34)
                    door = True
            if nicol and not rise and not gl and prev_tension:
                t = _first_gap(start + .6, min(end, start + 7), speech, need=1.05)
                if t is not None:
                    add("tegang-naik", t, min(end, t + 2.25), .24, "foley", -.16)
                    rise = True
            # Accent on an actual staged walk, not a random loop over every character/line.
            tracks = list(sc.get("walks", {}).values())
            walks = sorted(t for segs in tracks for t, _, _, _ in segs if start + .3 < t < end - .6)
            if not steps and walks and (bg in TERROR_SETS or nicol):
                t = walks[0]
                if _first_gap(t, min(end, t + .68), speech, need=.60) is not None:
                    add("langkah-semen", t, min(end, t + 1.2), .21 if nicol else .27, "foley", .21)
                    steps = True
            # One alert for the actual appearance. Bed dips before the accent for contrast.
            if gl and not reveal:
                t = min(gl)
                # Build-up may cross only a continuous border between two eligible
                # horror scenes, never into an ordinary scene or a neutral card.
                opening = start
                for previous in reversed(epc["scenes"][:scene_idx]):
                    if not horror_scene(previous) or abs(previous["t1"] - opening) > .001:
                        break
                    opening = previous["t0"]
                if not nicol and bg in HOSPITAL and not scrape:
                    gap = _first_gap(max(opening, t - 3.4), t - .48, speech, need=.7)
                    if gap is not None:
                        add("seretan-jauh", gap, min(t - .43, gap + 2.8), .40, "foley", -.34)
                        scrape = True
                if t >= .45:
                    add("", max(opening, t - .7), t, .17, "dip")
                add("sosok-muncul", t, min(end, t + 1.7), .39 if nicol else .55, "reveal")
                reveal = True
        elif prev_tension and mood in RELIEF_MOODS and not relief:
            t = _first_gap(start + .24, min(end, start + 5), speech, need=.8)
            if t is not None:
                add("reda-komedi", t, min(end, t + 1.5), .24, "relief")
                relief = True
        prev_tension = tension
    return events, legacy


def _range(event, count, sr):
    return max(0, round(event["t0"] * sr)), min(count, round(event["t1"] * sr))


def _faded(n, ramp):
    v = np.ones(n, np.float32)
    r = min(ramp, n // 2)
    if r:
        v[:r] = np.linspace(0, 1, r, dtype=np.float32)
        v[-r:] = np.linspace(1, 0, r, dtype=np.float32)
    return v


def render_layers(epc, count, sr, synth, log=print):
    """Quiet ambience and bounded stereo events; never replace score on missing audio."""
    events, legacy_reveals = plan(epc)
    if not events:
        return None, None, set()
    stereo = np.zeros((count, 2), np.float32)
    score = np.ones(count, np.float32)
    under_speech = np.ones(count, np.float32)
    for line in epc["speech"]:
        a = max(0, round((line["t0"] - .08) * sr))
        b = min(count, round((line["t1"] + .13) * sr))
        if b > a:
            v = 1 - .83 * _faded(b - a, round(sr * .065))
            np.minimum(under_speech[a:b], v, out=under_speech[a:b])
    cache, suppressed = {}, set()
    for row in events:
        a, b = _range(row, count, sr)
        n = b - a
        if n <= 0:
            continue
        role = row["role"]
        key = row["name"]
        if role == "dip":
            continue  # applied only if the original reveal asset actually loaded
        try:
            if key not in cache:
                x = np.asarray(synth(key, sr), dtype=np.float32)
                if x.ndim != 2 or x.shape[1] != 2 or len(x) < 64 or not np.isfinite(x).all():
                    raise ValueError("invalid stereo palette data")
                peak = float(np.max(np.abs(x)))
                if not peak or peak > 1.0:
                    raise ValueError("invalid palette peak")
                if role not in {"bed", "underscore"} and peak > .62:
                    x = x * (.62 / peak)
                if role == "underscore" and peak > .43:
                    x = x * (.43 / peak)
                cache[key] = x
            x = cache[key]
        except (ImportError, ValueError, OSError, KeyError) as ex:
            log(f"soundscape fallback for {key}: {type(ex).__name__}")
            continue
        if key in BEDS or role == "underscore":
            # Absolute timeline phase: whenever a bed continues across cuts it never restarts on beat one.
            # Ep25 uses one long recorded soundscape. Never reset its underscore at cuts.
            phase=(a+37*sr if role=="underscore" else a) if epc.get("ambient_epid")=="ep25" else (0 if role=="underscore" else a)
            idx = (np.arange(n) + phase) % len(x)
            y = x[idx]
        else:
            n = min(n, len(x))
            b = a + n
            y = x[:n]
        ramp = {"bed": .50, "underscore": .78}.get(role, .028)
        env = _faded(n, round(sr * ramp))
        speech_gain = under_speech[a:b]
        if role == "underscore":
            # Dampen harmonics more than Foley during words, including whispered dialogue.
            # ~15 dB dialogue duck; the old double duck was ~19 dB.
            # Keep a bounded, audible floor without changing the voice bus.
            speech_gain = speech_gain ** 1.02
            # Keep the old room texture audible but get its rhythmic material out of the way.
            stereo[a:b] *= (1 - .43 * env)[:, None]
            np.minimum(score[a:b], 1 - .63 * env, out=score[a:b])
        y = y * (row["gain"] * env * speech_gain)[:, None]
        if row["pan"]:
            pan = row["pan"]
            y = y * np.asarray([1 - max(0, pan), 1 + min(0, pan)], np.float32)
        stereo[a:b] += y
        if role == "bed":
            bed_target = .54 if epc.get("ambient_channel") in {"diamond", "nicol"} else .46
            gain = 1 - (1 - bed_target) * env
            np.minimum(score[a:b], gain, out=score[a:b])
        if role == "reveal":
            suppressed.update(t for t in legacy_reveals if abs(t - row["t0"]) <= .10)
            for dip in (r for r in events if r["role"] == "dip"):
                l, r = _range(dip, count, sr)
                if r > l:
                    gain = 1 - (1 - dip["gain"]) * _faded(r - l, round(sr * .08))
                    np.minimum(score[l:r], gain, out=score[l:r])
                    stereo[l:r] *= gain[:, None]
        log(f"soundscape: {key} {role} {a/sr:.2f}s")
    return stereo, score, suppressed
