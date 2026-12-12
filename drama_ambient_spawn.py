#!/usr/bin/env python3
"""BT-55: per-place ambient spawner + comedy hooks + overlay renderer (uses drama_ambient sprites).

spawn(place, seed, night=False, chars=[(x,feet_y,scale)], avoid=[rects], recent=[...]) -> [instance dict]
state(inst, t) -> dict(x,y,flip,state,phase,rot,scale,alpha,visible)
render_overlay(instances, t, size=(1920,1080)) -> RGBA (back to front by y)
hook(id, place, target_x, ...) -> instance + cue (script comedy hooks)

Physics rules (enforced by validate()):
  water species (ikan, teratai) only inside "water" rects; a fish jump starts AND ends in water;
  land animals only inside walkable "ground" rects and never inside water;
  ducks swim only on water, walk only on ground; plants/pots rooted on ground (pots may sit on indoor floor);
  birds fly in the sky band / perch on tree crowns or hop on ground; nothing overlaps a character's face/body
  rect (+margin) or the caller's focus rect, along its WHOLE path.
Zones use the same rect schema as drama_zones.ZONES ("ground"/"water"); drama_zones wins when importable.
"""
from __future__ import annotations

import math
import random

from PIL import Image

import drama_ambient as A

W, H = 1920, 1080
SIZE = {"kucing": 2.0, "burung": 1.8, "tupai": 2.0, "ikan": 2.2, "tikus": 1.8, "kecoa": 2.2, "bunga": 1.55,
        "kupu_kupu": 2.0, "ayam": 2.2, "bebek": 2.2, "katak": 1.8, "capung": 2.0, "cicak": 2.0, "semut": 3.0,
        "pohon": 2.0, "tanaman_pot": 2.2, "rumput": 2.5}

ZONES = {
    "danau_diamond": {"ground": [(40, 880, 1170, 1080)], "water": [(0, 600, 1920, 878), (1170, 878, 1920, 1080)]},
    "pemancingan": {"ground": [(0, 640, 1070, 1080)], "water": [(1080, 660, 1920, 1080)]},
    "sungai_mancing": {"ground": [(0, 640, 1080, 1080)], "water": [(1100, 560, 1920, 1080)]},
    "waduk": {"ground": [(0, 760, 1120, 1080)], "water": [(0, 500, 1920, 758), (1120, 758, 1920, 1080)]},
    "pantai": {"ground": [(0, 760, 1920, 1080)], "water": [(0, 520, 1920, 758)]},
    "sungai": {"ground": [(0, 900, 1920, 1080)], "water": [(0, 700, 1920, 898)]},
}
try:  # the physics worker's table (same schema) wins when present
    import drama_zones as _Z
    ZONES.update(_Z.ZONES)
    HAS_ZONES = True
except Exception:
    _Z = None
    HAS_ZONES = False
DEFAULT_GROUND = list(getattr(_Z, "DEFAULT_GROUND", None) or [(0, 820, 1920, 1080)])
INDOOR_FLOOR = [(0, 880, 1920, 1080)]
INDOOR = {"kamar", "kamar_bayu", "dapur_kos", "gudang", "ruang_tamu", "gedung_tua", "rumah_angker", "kelurahan",
          "kantor_rw", "bengkel", "bengkel_mobil", "rental_ps", "polres_skck", "studio_podcast", "puskesmas",
          "rumah_sakit", "minimarket", "kafe", "mall", "angkot_dalam", "mobil_depan", "mobil_belakang", "mobil_dashboard",
          "gedung_lantai1", "gedung_lantai2", "gedung_tangga", "tangga", "musala", "kua"}
NO_AMBIENT = {"mobil_depan", "mobil_belakang", "mobil_dashboard", "angkot_dalam", "komplek_map", "peta_kota", "gedung_tangga", "tangga"}
SKY = (0, 40, 1920, 360)
# Clear wall strips in set coordinates, inset from windows, posters and doors.
WALL_PATHS = {
    "ruang_tamu": (360, 94, 690, 114),
    "kamar": (790, 155, 1190, 240),
    "kamar_bayu": (470, 65, 860, 78),
    "dapur_kos": (360, 68, 670, 85),
    "gudang": (380, 150, 730, 205),
}
FOLIAGE = {"pohon", "tanaman_pot", "rumput"}
LEAF_VARIANTS = {"rumput": ["rumput", "semak"],
                 "tanaman_pot": ["monstera", "lidah_mertua", "puring", "pucuk_merah"]}
MAX_ANIMALS = 2
ROAD = {"jalan", "jalan_tol", "jalan_angkot", "bandara_dropoff", "pom_bensin", "cuci_mobil"}
QUIET = {"puskesmas", "rumah_sakit", "polres_skck", "mall", "minimarket", "musala", "kua",
         "kantor_rw", "kelurahan", "studio_podcast", "rental_ps", "kafe", "bengkel_mobil"}


def wall_path(place, rnd):
    left, top, right, bottom = WALL_PATHS[place]
    a, b = rnd.uniform(left, left + 60), rnd.uniform(right - 60, right)
    if rnd.randrange(2):
        a, b = b, a
    return a, b, rnd.uniform(top, bottom)

TREE_CROWN = {"mangga": (0, -260), "kelapa": (10, -330), "beringin": (0, -300), "pisang": (0, -150),
              "cemara": (0, -330), "ketapang": (0, -250)}

# place -> rules: (species, lo, hi, opts). opts: variants, night (True night-only / False day-only), zone
P = {}
def _p(places, rules):
    for k in places.split():
        P[k] = rules
WATER_FISH = [("ikan", 4, 7, {}), ("bebek", 1, 3, {"zone": "water"}), ("capung", 2, 4, {"night": False}),
              ("burung", 1, 3, {"variants": ["pipit", "kutilang", "murai", "jalak", "burung_biru"]}),
              ("katak", 1, 2, {"zone": "ground"}),
              ("pohon", 1, 2, {"variants": ["kelapa", "ketapang", "mangga", "pisang"]}), ("rumput", 2, 4, {}),
              ("kupu_kupu", 1, 2, {"night": False})]
_p("danau_diamond pemancingan waduk", WATER_FISH)
_p("sungai_mancing sungai", WATER_FISH)
_p("pantai", [("burung", 2, 4, {"variants": ["merpati", "pipit", "gagak"]}), ("pohon", 1, 2, {"variants": ["kelapa"]}),
              ("rumput", 1, 2, {}), ("kucing", 0, 1, {})])
_p("warung warung_kopi warkop_pinggir", [("kucing", 1, 2, {}), ("cicak", 1, 3, {}), ("ayam", 1, 2, {"night": False}),
              ("tanaman_pot", 1, 2, {}), ("semut", 1, 1, {"night": False}), ("kecoa", 1, 2, {"night": True}),
              ("burung", 1, 1, {"night": False})])
_p("kos_teras gang_kos gang gudang", [("kecoa", 2, 3, {"night": True}), ("tikus", 1, 2, {"night": True}),
              ("cicak", 1, 3, {}), ("kucing", 0, 1, {"night": False}), ("tanaman_pot", 1, 2, {}), ("semut", 1, 1, {})])
_p("taman", [("kupu_kupu", 2, 4, {"night": False}), ("capung", 1, 2, {"night": False}),
              ("burung", 2, 3, {}), ("tupai", 1, 2, {"night": False}), ("pohon", 1, 3, {}), ("rumput", 3, 5, {}),
              ("tanaman_pot", 1, 2, {}), ("katak", 0, 1, {}), ("kucing", 0, 1, {})])
_p("rumah_bu_yati rumah_bayu rumah_darmi rumah_pak_rt rumah_suzuki rumah_udin", [
              ("tanaman_pot", 0, 1, {}), ("kucing", 1, 1, {}), ("burung", 1, 2, {}),
              ("kupu_kupu", 1, 2, {"night": False}), ("rumput", 2, 3, {}), ("pohon", 1, 1, {}), ("ayam", 0, 1, {"night": False})])
_p("sawah", [("burung", 3, 5, {"variants": ["pipit", "kutilang", "merpati", "jalak"]}), ("capung", 2, 3, {"night": False}),
              ("katak", 1, 3, {}), ("ayam", 0, 1, {}), ("bebek", 1, 2, {}), ("rumput", 3, 5, {}), ("pohon", 1, 2, {"variants": ["kelapa", "pisang"]})])
_p("pasar pasar_malam alun_alun", [("kucing", 1, 2, {}), ("burung", 2, 3, {"variants": ["merpati", "pipit", "gagak"]}),
              ("tikus", 0, 1, {"night": True}), ("ayam", 0, 1, {"night": False}), ("tanaman_pot", 1, 2, {})])
_p("pom_bensin cuci_mobil bengkel_mobil pangkalan_ojol jalan jalan_tol bandara_dropoff polres_skck jalan_angkot", [
              ("burung", 1, 2, {"variants": ["merpati", "pipit", "gagak"]}), ("kucing", 0, 1, {}), ("rumput", 1, 2, {}),
              ("tanaman_pot", 0, 1, {}), ("kecoa", 0, 1, {"night": True})])
_p("kafe minimarket mall puskesmas rumah_sakit kelurahan kantor_rw kampus sekolah_sd sekolah_sma musala kua", [
              ("tanaman_pot", 2, 3, {}), ("cicak", 1, 2, {}), ("kucing", 0, 1, {}), ("burung", 0, 1, {"night": False})])
_p("ruang_tamu kamar_bayu kamar dapur_kos", [("cicak", 0, 1, {})])
_p("rumah_angker gedung_tua gedung_lantai1 gedung_lantai2 depan_gedung_tua", [
    ("cicak", 0, 1, {}), ("tikus", 0, 1, {"night": True}), ("kecoa", 0, 1, {"night": True})])
_p("rental_ps studio_podcast", [("tanaman_pot", 1, 2, {}), ("cicak", 1, 2, {}),
              ("kecoa", 0, 1, {"night": True}), ("tikus", 0, 1, {"night": True}), ("kucing", 0, 1, {})])


# ------------------------------------------------------------------ geometry
def zones(place):
    z = ZONES.get(place) or {}
    g = z.get("ground") or (INDOOR_FLOOR if place in INDOOR else DEFAULT_GROUND)
    return list(g), list(z.get("water") or [])


def _inr(x, y, r):
    return r[0] <= x <= r[2] and r[1] <= y <= r[3]


def on_water(place, x, y):
    if HAS_ZONES:
        return _Z.is_water(place, x, y)
    return any(_inr(x, y, r) for r in zones(place)[1])


def on_ground(place, x, y):
    if HAS_ZONES:
        return _Z.is_walkable(place, x, y)
    g, w = zones(place)
    return any(_inr(x, y, r) for r in g) and not any(_inr(x, y, r) for r in w)


def char_rects(chars, margin=70):
    """chars [(x, feet_y, scale)] -> body rect (head included, ~640px tall at scale 1)."""
    out = []
    for x, y, s in chars:
        out.append((x - 150 * s - margin, y - 660 * s - margin, x + 150 * s + margin, y + 40 + margin))
    return out


def head_rects(chars, margin=90):
    """Face/head zone only (top ~230px of a standing body): flyers may pass in front of / behind bodies, never over faces."""
    return [(x - 120 * s - margin, y - 700 * s - margin, x + 120 * s + margin, y - 430 * s + margin) for x, y, s in chars]


def _hit(rects, x, y, rad):
    return any(r[0] - rad < x < r[2] + rad and r[1] - rad < y < r[3] + rad for r in rects)


# ------------------------------------------------------------------ instance motion
def _depth(y):
    return max(.7, min(1.1, .7 + .4 * (y - 700) / 340.0))


def state(inst, t):
    """Pose of an instance at time t (seconds)."""
    m = inst["mode"]
    tt = t + inst["t0"]
    sc = inst["scale"]
    out = dict(x=inst["x0"], y=inst["y"], flip=False, state=inst["state"], phase=tt * inst.get("fps", 1.0), rot=0.0,
               scale=sc, alpha=1.0, visible=True, ripple=None)
    if m == "static":
        out["phase"] = tt * .35
    elif m in ("walk", "swim", "scurry"):
        x0, x1, sp = inst["x0"], inst["x1"], inst["speed"]
        L = abs(x1 - x0)
        if m == "scurry":   # idle pause, then dash, repeat
            cyc = inst["cycle"]
            u = tt % cyc
            dash = inst["dash"]
            if u < cyc - dash:
                out.update(state="idle", x=x0 if int(tt // cyc) % 2 == 0 else x1, flip=int(tt // cyc) % 2 == 1)
                out["flip"] = (int(tt // cyc) % 2 == 1) ^ (x1 < x0)
                return out
            f = (u - (cyc - dash)) / dash
            fwd = int(tt // cyc) % 2 == 0
            xx = x0 + (x1 - x0) * f if fwd else x1 + (x0 - x1) * f
            out.update(state=inst["move_state"], x=xx, flip=(x1 < x0) ^ (not fwd), phase=tt * 5)
            return out
        d = (tt * sp) % (2 * L) if L > 1 else 0
        fwd = d < L
        pos = d if fwd else 2 * L - d
        sgn = 1 if x1 >= x0 else -1
        out.update(x=x0 + sgn * pos, flip=(sgn < 0) ^ (not fwd))
        out["state"] = inst["move_state"]
        out["phase"] = tt * inst.get("fps", 1.6)
        if m == "swim":
            out["y"] = inst["y"] + math.sin(tt * .7 + inst["t0"]) * inst.get("bob", 6)
            if inst["species"] == "ikan":
                out["alpha"] = .8
            if inst["species"] == "bebek":
                out["state"] = "swim"
    elif m == "fly":
        cyc = inst["cycle"]
        u = (tt % cyc) / cyc
        x0, x1 = inst["x0"], inst["x1"]
        out.update(x=x0 + (x1 - x0) * u, y=inst["y"] + math.sin(u * math.pi * inst["waves"]) * inst["amp"],
                   flip=x1 < x0, phase=tt * inst.get("fps", 3.0))
        if inst["species"] in ("kupu_kupu", "capung"):
            out["y"] = inst["y"] + math.sin(u * math.pi * inst["waves"]) * inst["amp"]
    elif m == "perch":     # bird on a perch: mostly idle, occasional peck / hop in place
        u = tt % 6.0
        out["state"] = "peck" if 3.0 < u < 4.2 else "perch"
        out["flip"] = inst.get("flip", False)
        out["phase"] = tt * 1.5
    elif m == "hop":       # frog / squirrel / chicken in short bursts
        cyc = inst["cycle"]
        u = tt % cyc
        n = int(tt // cyc)
        fwd = (n % 2 == 0)
        x0, x1 = inst["x0"], inst["x1"]
        hopt = inst["dash"]
        if u > cyc - hopt:
            f = (u - (cyc - hopt)) / hopt
            xx = (x0 + (x1 - x0) * f) if fwd else (x1 + (x0 - x1) * f)
            out.update(x=xx, y=inst["y"] - math.sin(f * math.pi) * inst["arc"], state=inst["move_state"], phase=f * 1.0)
        else:
            out.update(x=x1 if fwd else x0, state=inst["state"], phase=tt * .5)
        out["flip"] = (x1 < x0) ^ (not fwd)
    elif m == "jump":      # fish: swims under water, jumps in a parabola, splash on both ends
        cyc = inst["cycle"]
        u = tt % cyc
        j = inst["dash"]
        n = int(tt // cyc)
        if u > cyc - j:
            f = (u - (cyc - j)) / j
            x0, x1 = inst["x0"], inst["x1"]
            out.update(x=x0 + (x1 - x0) * f, y=inst["y"] - math.sin(f * math.pi) * inst["arc"], state="jump", alpha=1.0,
                       phase=f * 1.5, flip=x1 < x0)
            slope = -math.cos(f * math.pi) * inst["arc"] * math.pi / j
            out["rot"] = math.degrees(math.atan2(slope, (x1 - x0) / j)) * (1 if x1 >= x0 else -1) * (1 if x1 >= x0 else 1)
            if f < .12 or f > .88:
                out["ripple"] = (out["x"], inst["y"])
        else:
            out.update(state="swim", alpha=.7, x=inst["x0"] + (inst["x1"] - inst["x0"]) * ((u / cyc) * .2) + math.sin(tt) * 14, phase=tt * 1.6,
                       y=inst["y"] + 8 + math.sin(tt * .8) * 4)
            out["flip"] = inst["x1"] < inst["x0"]
    return out


def _path_samples(inst, n=24):
    # sample over one cycle-ish span of 40s to cover periodic motion
    return [state(inst, k * 40.0 / n) for k in range(n)]


# ------------------------------------------------------------------ validation
def validate(inst, place, avoid, avoid_air=None):
    """True if the whole path respects physics + avoid rects. Returns (ok, reason)."""
    sp = inst["species"]
    for st in _path_samples(inst):
        x, y = st["x"], st["y"]
        rad = 30 * inst["scale"]
        rects = (avoid_air if avoid_air is not None else avoid) if inst["zone"] in ("air", "tree") or sp in ("kupu_kupu", "capung") else avoid
        if _hit(rects, x, y - (0 if sp in ("pohon", "tanaman_pot") else 20 * inst["scale"]), rad):
            return False, "avoid"
        z = inst["zone"]
        if z == "water":
            base_y = inst["y"]
            if not on_water(place, x, base_y if st["state"] != "jump" else base_y):
                return False, "water-leave"
        elif z == "ground":
            if not on_ground(place, x, inst["y"]):
                return False, "ground-leave"
        elif z == "air":
            if y < SKY[1] - 20 or y > 880:
                return False, "air-band"
    if inst["species"] == "ikan" and inst["mode"] == "jump":
        if not (on_water(place, inst["x0"], inst["y"]) and on_water(place, inst["x1"], inst["y"])):
            return False, "jump-not-water"
    return True, ""


# ------------------------------------------------------------------ spawning
def _spans(rects, water, y, margin):
    out = []
    for r in rects:
        if r[1] <= y <= r[3]:
            a, b = r[0] + margin, r[2] - margin
            cuts = [a]
            for w in water:
                if w[1] <= y <= w[3] and w[0] < b and w[2] > a:
                    cuts += [w[0], w[2]]
            cuts += [b]
            cuts.sort()
            for i in range(0, len(cuts) - 1, 2):
                if cuts[i + 1] - cuts[i] > 60:
                    out.append((cuts[i], cuts[i + 1]))
    return out


def _pick_variant(rnd, species, opts, used, recent):
    vs = list(opts.get("variants") or A.SPECIES[species]["variants"])
    fresh = [v for v in vs if (species, v) not in recent and (species, v) not in used] or \
            [v for v in vs if (species, v) not in used] or vs
    v = rnd.choice(fresh)
    used.add((species, v))
    return v


def _make(species, variant, **kw):
    d = dict(species=species, variant=variant, mode="static", state=A.SPECIES[species]["states"][0], move_state=None,
             x0=0.0, x1=0.0, y=0.0, speed=0.0, t0=0.0, scale=SIZE[species], zone="ground", cycle=4.0, dash=1.0, arc=0.0,
             waves=2, amp=0.0, fps=1.6, bob=6)
    d.update(kw)
    return d


def _ground_y(rnd, rects, water):
    cand = [r for r in rects]
    r = rnd.choice(cand)
    return rnd.uniform(max(r[1] + 20, 880 if r[3] > 900 else r[1] + 20), r[3] - 25)


def _try_one(rnd, place, species, opts, night, avoid, used, recent, trees, avoid_air=None, tries=40):
    gr, wr = zones(place)
    zone_kind = opts.get("zone") or A.SPECIES[species]["zone"]
    sc_m = SIZE[species]
    for _ in range(tries):
        v = _pick_variant(rnd, species, opts, set(), recent) if False else None
        variants_used = used.setdefault(species, set())
        vs = list(opts.get("variants") or A.SPECIES[species]["variants"])
        fresh = [x for x in vs if (species, x) not in recent and x not in variants_used] or \
                [x for x in vs if x not in variants_used] or vs
        v = rnd.choice(fresh)
        t0 = rnd.uniform(0, 12)
        inst = None
        if zone_kind in ("ground", "plant", "pot", "ground_or_water", "wall", "water") and species not in ("ikan",):
            if species in ("bebek",) and (opts.get("zone") == "water" or (wr and rnd.random() < .7)) and wr:
                w = rnd.choice(wr)
                y = rnd.uniform(w[1] + 60, min(w[3] - 40, w[1] + 260))
                xa = rnd.uniform(w[0] + 80, w[2] - 400); xb = xa + rnd.uniform(150, 380)
                inst = _make(species, v, mode="swim", state="swim", move_state="swim", x0=xa, x1=min(xb, w[2] - 60), y=y, speed=22,
                             zone="water", t0=t0, scale=SIZE[species] * _depth(y))
            elif species == "cicak":
                x, end, y = wall_path(place, rnd)
                inst = _make(species, v, mode="scurry", state="idle", move_state="walk", x0=x, x1=end,
                             scale=1.2, y=y, cycle=rnd.uniform(5, 8), dash=1.2, zone="wall", t0=t0)
            else:
                y = _ground_y(rnd, gr, wr)
                if species in ("pohon",):
                    side = rnd.choice(("L", "R"))
                    spans = _spans(gr, wr, y, 60)
                    if not spans:
                        continue
                    sp = min(spans, key=lambda s: s[0]) if side == "L" else max(spans, key=lambda s: s[1])
                    x = sp[0] + 40 if side == "L" else sp[1] - 40
                    y = max(y, min(r[1] for r in gr) + 50) if False else y
                    inst = _make(species, v, mode="static", x0=x, y=min(y, 940), zone="ground", t0=t0, scale=SIZE[species] * (.9 + .2 * _depth(y)) )
                else:
                    spans = _spans(gr, wr, y, 100)
                    if not spans:
                        continue
                    a, b = rnd.choice(spans)
                    x = rnd.uniform(a, b)
                    sc = SIZE[species] * _depth(y)
                    moving = species in ("kucing", "tupai", "tikus", "kecoa", "ayam", "bebek", "katak", "semut")
                    if species in ("bunga", "rumput", "tanaman_pot") or (not moving):
                        inst = _make(species, v, mode="static", x0=x, y=y, zone="ground", t0=t0, scale=sc)
                    elif species == "kucing":
                        if rnd.random() < .5:
                            inst = _make(species, v, mode="static", state=rnd.choice(("sit", "sleep")), x0=x, y=y, zone="ground", t0=t0, scale=sc)
                        else:
                            x1 = min(b, max(a, x + rnd.choice((-1, 1)) * rnd.uniform(160, 420)))
                            inst = _make(species, v, mode="walk", state="sit", move_state="walk", x0=x, x1=x1, y=y, speed=40, zone="ground", t0=t0, scale=sc)
                    elif species in ("tikus", "kecoa"):
                        x1 = min(b, max(a, x + rnd.choice((-1, 1)) * rnd.uniform(250, 600)))
                        inst = _make(species, v, mode="scurry", state="idle", move_state="run" if species == "tikus" else "scurry",
                                     x0=x, x1=x1, y=y, cycle=rnd.uniform(5, 9), dash=rnd.uniform(.9, 1.5), zone="ground", t0=t0, scale=sc)
                    elif species == "tupai":
                        x1 = min(b, max(a, x + rnd.choice((-1, 1)) * rnd.uniform(200, 500)))
                        inst = _make(species, v, mode="scurry", state=rnd.choice(("idle", "nibble")), move_state="run", x0=x, x1=x1, y=y,
                                     cycle=rnd.uniform(5, 8), dash=1.1, zone="ground", t0=t0, scale=sc)
                    elif species in ("ayam", "bebek"):
                        x1 = min(b, max(a, x + rnd.choice((-1, 1)) * rnd.uniform(160, 380)))
                        inst = _make(species, v, mode="walk", state="peck" if species == "ayam" else "idle", move_state="walk", x0=x, x1=x1, y=y,
                                     speed=30, zone="ground", t0=t0, scale=sc)
                    elif species == "katak":
                        x1 = min(b, max(a, x + rnd.choice((-1, 1)) * rnd.uniform(120, 260)))
                        inst = _make(species, v, mode="hop", state="idle", move_state="hop", x0=x, x1=x1, y=y, cycle=rnd.uniform(3, 5),
                                     dash=.8, arc=60, zone="ground", t0=t0, scale=sc)
                    elif species == "semut":
                        x1 = min(b, max(a, x + rnd.choice((-1, 1)) * 200))
                        inst = _make(species, v, mode="walk", move_state="walk", x0=x, x1=x1, y=y, speed=24, fps=3, zone="ground", t0=t0, scale=SIZE[species])
        elif species == "ikan":
            if not wr:
                continue
            w = rnd.choice(wr)
            y = rnd.uniform(w[1] + 70, min(w[3] - 40, w[1] + 280))
            xa = rnd.uniform(w[0] + 120, max(w[0] + 121, w[2] - 300))
            xb = min(w[2] - 60, xa + rnd.uniform(140, 260))
            sc = 2.0 * _depth(y)
            if rnd.random() < .5:
                inst = _make(species, v, mode="jump", state="swim", x0=xa, x1=xb, y=y, cycle=rnd.uniform(5, 9), dash=1.0,
                             arc=rnd.uniform(90, 150), zone="water", t0=t0, scale=sc)
            else:
                inst = _make(species, v, mode="swim", state="swim", move_state="swim", x0=xa, x1=min(w[2] - 60, xa + rnd.uniform(200, 500)),
                             y=y, speed=rnd.uniform(25, 55), zone="water", t0=t0, scale=sc, fps=2.2)
        elif zone_kind == "air":
            y = rnd.uniform(80, 330) if species == "capung" or species == "kupu_kupu" else rnd.uniform(80, 280)
            if species in ("kupu_kupu", "capung") and (gr and not wr):
                y = rnd.uniform(560, 800)
            if species == "capung" and wr:
                y = rnd.uniform(690, 840)
            ltr = rnd.random() < .5
            inst = _make(species, v, mode="fly", state="fly", x0=-80 if ltr else W + 80, x1=W + 80 if ltr else -80, y=y,
                         cycle=rnd.uniform(18, 30), waves=rnd.choice((6, 8, 10)), amp=rnd.uniform(18, 50), zone="air", t0=t0,
                         scale=SIZE[species] * _depth(y + 200), fps=4 if species == "capung" else 3)
        elif zone_kind == "perch":
            r = rnd.random()
            if place in ROAD or r < .35:
                y = rnd.uniform(70, 300)
                ltr = rnd.random() < .5
                inst = _make(species, v, mode="fly", state="fly", x0=-80 if ltr else W + 80, x1=W + 80 if ltr else -80, y=y,
                             cycle=rnd.uniform(9, 16), waves=rnd.choice((2, 3, 4)), amp=rnd.uniform(10, 40), zone="air", t0=t0, fps=2.6)
            elif r < .75 and trees:
                tx, ty, tv, ts = rnd.choice(trees)
                ox, oy = TREE_CROWN[tv]
                inst = _make(species, v, mode="perch", state="perch", x0=tx + ox * ts + rnd.uniform(-40, 40), y=ty + oy * ts * .85 + 10, zone="tree",
                             t0=t0, scale=SIZE[species], flip=rnd.random() < .5)
            else:
                y = _ground_y(rnd, gr, wr)
                spans = _spans(gr, wr, y, 100)
                if not spans:
                    continue
                a, b = rnd.choice(spans); x = rnd.uniform(a, b)
                x1 = min(b, max(a, x + rnd.choice((-1, 1)) * rnd.uniform(100, 300)))
                inst = _make(species, v, mode="walk", state="peck", move_state="hop", x0=x, x1=x1, y=y, speed=30, zone="ground",
                             t0=t0, scale=SIZE[species] * _depth(y), fps=2.4)
        if inst is None:
            continue
        ok, why = validate(inst, place, avoid, avoid_air)
        if ok:
            used[species].add(v)
            return inst
    return None


def spawn(place, seed=0, night=False, chars=(), avoid=(), focus=None, density=1.0, recent=(), animal_limit=MAX_ANIMALS):
    """Pick at most two animals total, without flowers, for `place`. `recent` = [(species, variant)] used in neighbouring episodes (avoided)."""
    if place in NO_AMBIENT:
        return []
    rnd = random.Random(f"{place}|{seed}|{int(night)}")
    foc = [tuple(focus)] if focus else []
    avoid_air = list(avoid) + head_rects(chars) + foc
    avoid = list(avoid) + char_rects(chars) + foc
    rules = P.get(place, ())
    recent = set(map(tuple, recent))
    used, out, trees = {}, [], []
    # One budget for all animals, including insects and fish. Keep trees first.
    budget = min(MAX_ANIMALS, max(0, animal_limit))
    plants = [r for r in rules if r[0] in FOLIAGE]
    animals = [r for r in rules if r[0] not in FOLIAGE and r[0] != "bunga"]
    rnd.shuffle(animals)
    for species, lo, hi, opts in plants + animals:
        animal = species not in FOLIAGE
        if animal and (budget == 0 or place in QUIET):
            continue
        if animal and place in ROAD and species != "burung":
            continue
        if species == "cicak" and place not in WALL_PATHS:
            continue
        if species == "kupu_kupu" and place != "taman":
            continue
        if species == "burung" and (night or place in INDOOR):
            continue
        if species in LEAF_VARIANTS:
            opts = dict(opts, variants=LEAF_VARIANTS[species])
        if opts.get("night") is True and not night:
            continue
        if opts.get("night") is False and night:
            continue
        if night and species in ("kupu_kupu", "capung", "ayam") :
            continue
        n = int(round(rnd.randint(lo, hi) * density))
        if animal:
            n = min(n, budget)
        for _ in range(n):
            inst = _try_one(rnd, place, species, opts, night, avoid, used, recent, trees, avoid_air)
            if inst and any(o["species"] == species and abs(o["x0"] - inst["x0"]) < 110 and abs(o["y"] - inst["y"]) < 50 for o in out):
                inst = None
            if inst:
                inst["id"] = f"{species}-{len(out)}"
                out.append(inst)
                if animal:
                    budget -= 1
                if species == "pohon":
                    trees.append((inst["x0"], inst["y"], inst["variant"], inst["scale"]))
    return out


# ------------------------------------------------------------------ comedy hooks
HOOKS = {
    "kecoa_kaget_rara": dict(species="kecoa", variant="coklat", needs="floor", night=True,
                             who="Rara", emote="kaget", sfx="jeritan_kaget+kresek", line="KECOAAA! Bayu, usir, cepetan!",
                             note="kecoa lari dari pojok ke arah kaki Rara lalu berhenti; Rara loncat mundur"),
    "tikus_lewat_warung": dict(species="tikus", variant="abu", needs="floor", night=True, who="Bu Ningsih", emote="kaget",
                               sfx="cit_cit", line="Tikus! Pak Harjo, tolong!", note="tikus lari lintas depan warung"),
    "kucing_curi_ikan": dict(species="kucing", variant="oren", needs="floor", night=False, who="Nicol", emote="marah",
                             sfx="meong", line="Eh! Ikan hasil mancing gue!", note="kucing oren lari membawa ikan (pakai prop ikan) menjauh"),
    "katak_loncat_kaget": dict(species="katak", variant="hijau", needs="floor", night=False, who="Udin", emote="kaget",
                               sfx="kungkung", line="Astaga, kodok!", note="katak loncat ke arah kaki karakter di tepi danau"),
    "cicak_jatuh": dict(species="cicak", variant="abu", needs="wall", night=False, who="Pak Harjo", emote="kaget", sfx="cicak_cuit",
                        line="Cicaknya ngomong! Berarti bener, Mbak Dewi.", note="cicak berbunyi pas ada yang ngomong bohong"),
    "ayam_masuk_warung": dict(species="ayam", variant="jago", needs="floor", night=False, who="Bu Ningsih", emote="marah",
                              sfx="kokok", line="Husss! Ayam siapa ini?!", note="jago lewat depan etalase"),
}


def hook(hook_id, place, target_x, target_y=980, t_start=1.0, side=None, chars=()):
    """Comedy hook: returns (instance, cue). The creature runs from the screen side toward target_x, stopping ~260px
    before the character, on walkable ground only. cue = script metadata (line / reaction / sfx / time)."""
    h = HOOKS[hook_id]
    gr, wr = zones(place)
    side = side or ("L" if target_x > 960 else "R")
    stop = target_x - 260 if side == "L" else target_x + 260
    if h["needs"] == "floor":
        y = target_y + 30
        spans = _spans(gr, wr, y, 60)
        if not spans:
            raise ValueError("no walkable floor in " + place)
        a, b = min(spans, key=lambda s: abs((s[0] + s[1]) / 2 - target_x))
        start = a if side == "L" else b
        stop = max(a, min(b, stop))
    else:
        if place not in WALL_PATHS:
            raise ValueError("no clear wall in " + place)
        start, stop, y = wall_path(place, random.Random(str(target_x)))
    inst = _make(h["species"], h["variant"], mode="scurry", state="idle", move_state={"kecoa": "scurry", "tikus": "run", "cicak": "walk",
                 "kucing": "walk", "katak": "hop", "ayam": "walk"}[h["species"]], x0=start, x1=stop, y=y, cycle=7.0, dash=1.6, t0=-(7.0 - 1.6) + 0.0 - (-t_start) * 0 + 0.0,
                 zone="wall" if h["needs"] == "wall" else "ground", scale=1.2 if h["needs"] == "wall" else SIZE[h["species"]] * _depth(y))
    inst["t0"] = 5.4 - t_start      # dash begins at t_start
    inst["id"] = hook_id
    ok, why = validate(inst, place, char_rects(chars, 20))
    cue = dict(hook=hook_id, t=t_start, who=h["who"], emote=h["emote"], sfx=h["sfx"], line=h["line"], note=h["note"], valid=ok, why=why)
    return inst, cue


# ------------------------------------------------------------------ render
def render_overlay(instances, t, size=(W, H), place=None, cam=None):
    """World-space sprites. `cam` is (cx, cy, z) in the same convention as drama_yt.bg_view / characters.
    Default cam is identity so 1920x1080 world == screen (sheet, demo, tests)."""
    cx, cy, z = cam if cam is not None else (W / 2.0, H / 2.0, 1.0)
    sx, sy = size[0] / W, size[1] / H
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    from PIL import ImageDraw
    for inst in sorted(instances, key=lambda i: state(i, t)["y"]):
        st = state(inst, t)
        if not st.get("visible", True):
            continue
        spr, (px, py) = A.sprite(inst["species"], inst["variant"], st["state"], st["phase"], st["flip"])
        if abs(st["rot"]) > .5:
            spr, (px, py) = A._rot((spr, (px, py)), st["rot"])
        if inst["species"] == "bebek" and inst["zone"] == "water":
            spr = spr.crop((0, 0, spr.width, max(1, int(py + 2))))
        sc = st["scale"] * z * sx
        spr2 = spr.resize((max(1, int(spr.width * sc)), max(1, int(spr.height * sc))), Image.LANCZOS)
        if st["alpha"] < 1:
            a = spr2.getchannel("A").point(lambda v: int(v * st["alpha"]))
            spr2.putalpha(a)
        x = int((st["x"] - cx) * z * sx + size[0] / 2 - px * sc)
        y = int((st["y"] - cy) * z * sy + size[1] / 2 - py * sc)
        _paste_clip(im, spr2, x, y)
        if st.get("ripple"):
            rx, ry = st["ripple"]
            rx = (rx - cx) * z * sx + size[0] / 2
            ry = (ry - cy) * z * sy + size[1] / 2
            rw, rh = 50 * z * sx, 10 * z * sy
            ImageDraw.Draw(im).ellipse([rx - rw, ry - rh, rx + rw, ry + rh],
                                       outline=(235, 245, 255, 200), width=max(1, int(3 * sx * z)))
    return im


def _paste_clip(im, spr, x, y):
    if 0 <= x and 0 <= y and x + spr.width <= im.width and y + spr.height <= im.height:
        im.alpha_composite(spr, (x, y))
        return
    if x >= im.width or y >= im.height or x + spr.width <= 0 or y + spr.height <= 0:
        return
    tmp = Image.new("RGBA", im.size, (0, 0, 0, 0))
    tmp.paste(spr, (x, y), spr)
    im.alpha_composite(tmp)


def describe(instances):
    from collections import Counter
    return Counter(i["species"] for i in instances)


# ------------------------------------------------------------------ per-channel recent-variant state (drama_auto/ambient_state.json)
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
N_RECENT = 40
HIST_KEEP = 24


def state_path(root=None):
    return Path(root or ROOT) / "drama_auto" / "ambient_state.json"


def channel_id(cfg=None, series=None, logo=None):
    try:
        import drama_bgm as BGM
        ch = BGM.channel_id(cfg, series)
        extra = " ".join(str(x or "") for x in (logo, series, (cfg or {}).get("logo"))).lower()
        if ch == "pararel" and ("diamond" in extra or "nicol" in extra):
            return "diamond"
        return ch
    except Exception:
        text = " ".join(str(x or "") for x in (
            series, logo,
            (cfg or {}).get("series"), (cfg or {}).get("channel_name"), (cfg or {}).get("playlist"),
        )).lower()
        if "diamond" in text or "nicol" in text:
            return "diamond"
        return "pararel"


def load_state(path=None):
    p = Path(path) if path else state_path()
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    if not isinstance(d, dict):
        d = {}
    d.setdefault("pararel", {}).setdefault("history", [])
    d.setdefault("diamond", {}).setdefault("history", [])
    return d


def save_state(state, path=None):
    p = Path(path) if path else state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def recent_used(channel="pararel", n=N_RECENT, path=None, except_id=None):
    """Flattened [(species, variant), ...] from the last episodes of this channel."""
    out = []
    for rec in reversed((load_state(path).get(channel) or {}).get("history") or []):
        if except_id and rec.get("epid") == except_id:
            continue
        for pair in rec.get("used") or []:
            if isinstance(pair, (list, tuple)) and len(pair) >= 2:
                out.append((pair[0], pair[1]))
        if len(out) >= n:
            break
    return out[:n]


def record(channel, epid, used, path=None):
    """Append this episode's variants to the channel history (replaces a previous row with the same epid)."""
    st = load_state(path)
    hist = st.setdefault(channel, {}).setdefault("history", [])
    hist[:] = [r for r in hist if r.get("epid") != epid]
    hist.append({"epid": epid, "used": [[a, b] for a, b in used]})
    st[channel]["history"] = hist[-HIST_KEEP:]
    save_state(st, path)
    return st


def chars_from_compiled(S):
    """Standing + walk endpoints from a compiled drama_yt scene, for spawn() avoid rects."""
    out = []
    for cid, A in (S.get("actors") or {}).items():
        y = float(A["y"] if isinstance(A, dict) and "y" in A else 1000.0)
        sc = 1.0
        if isinstance(A, dict):
            sc = 1.0 if A.get("view") else float(A.get("scale") or 1.0)
            xs = [float(A.get("x0", 960))]
            for w in (S.get("walks") or {}).get(cid) or []:
                if len(w) >= 4:
                    xs += [float(w[2]), float(w[3])]
        else:
            xs = [960.0]
        for x in xs:
            out.append((x, y, sc))
    return out


def attach_to_scenes(scenes, channel="pararel", epid="", recent=None, commit=False, path=None, density=1.0):
    """Spawn a per-scene ambient layer onto compiled scenes (kind=='scene' only). Returns used pairs."""
    if recent is None:
        recent = list(recent_used(channel, path=path, except_id=epid))
    used = []
    remaining_animals = MAX_ANIMALS
    for S in scenes:
        if S.get("kind") not in (None, "scene"):
            S["ambient"] = []
            continue
        seed = int(hashlib.md5(f"{epid}|{S.get('idx')}|{S.get('bg')}|{S.get('grade')}".encode()).hexdigest()[:8], 16)
        insts = spawn(S.get("bg") or "jalan", seed, night=S.get("grade") == "night",
                      chars=chars_from_compiled(S), recent=list(recent) + used, density=density,
                      animal_limit=min(1, remaining_animals))
        S["ambient"] = insts
        remaining_animals -= sum(i["species"] not in FOLIAGE for i in insts)
        used.extend((i["species"], i["variant"]) for i in insts)
    if commit:
        record(channel, epid or "unknown", used, path=path)
    return used
