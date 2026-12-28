"""Activity animations for the drama rig (BT-49, t836u): a character that the script says is fishing,
eating, sweeping, cooking, gaming or on the phone REALLY does it on screen (tool prop in the hands +
a looping motion cycle), instead of standing idle.

Pure helpers, no I/O. Used by:
  drama_yt.actor_state  -> apply(st, act, t_in, t, seed, cid)   (hands / prop / head while the act runs)
  drama_rig.draw_character -> draw_tools(frame, st, arm_draws, S, kk)  (rod + line + bobber + fish, broom, ...)
  drama_auto_produce / drama_producer -> detect(text) keyword -> act id

Units: rig body units, origin at the feet, x screen-right +, y up = negative (same as GESTURES).
"""
from __future__ import annotations

import math
import re
from functools import lru_cache

INK = (38, 28, 30)

# act id -> human label (the producer asks the vision model "is <who> visibly <label>?")
ACTS = {
    "mancing": "fishing with a fishing rod (rod in hands, line in the water, bobber, casting or reeling)",
    "makan": "eating (plate in one hand, spoon going to the mouth, chewing)",
    "ngopi": "drinking coffee/tea from a cup",
    "nyetir": "driving a car (both hands on the steering wheel)",
    "main_hp": "using a phone (looking down at the phone, thumbs tapping)",
    "main_game": "playing a video game (holding a game controller or a phone sideways, thumbs mashing)",
    "nyapu": "sweeping the floor with a broom",
    "masak": "cooking (holding a wok/pan and stirring with a spatula, steam rising)",
}

# script keyword -> act. Matched on stage directions / scene actions / cards (not on spoken dialogue).
KEYWORDS = [
    (r"\b(mancing|memancing|pancing(an)?|ngail|kail|lempar kail|nunggu umpan|strike)\b", "mancing"),
    (r"\b(makan|menyantap|nyuap|lahap|nasi bungkus|sarapan|makan siang|makan malam)\b", "makan"),
    (r"\b(ngopi|minum kopi|menyeruput|nyeruput|minum teh|seruput)\b", "ngopi"),
    (r"\b(nyetir|menyetir|nyopir|mengemudi|setir mobil|pegang setir)\b", "nyetir"),
    (r"\b(main game|nge-?game|push rank|mabar|main ps|joystick|stik ps|gaming|ranked)\b", "main_game"),
    (r"\b(main hp|scroll(ing)? hp|ngetik di hp|chat(t)?ing|buka aplikasi|cek orderan|lihat hp|pegang hp|balas chat)\b", "main_hp"),
    (r"\b(nyapu|menyapu|sapu lantai|bersih-bersih halaman)\b", "nyapu"),
    (r"\b(masak|memasak|menggoreng|goreng|numis|tumis|ngaduk wajan|bikin nasi goreng|masak mie)\b", "masak"),
]
_KW = [(re.compile(p, re.I), a) for p, a in KEYWORDS]


def detect(text: str) -> str | None:
    """First activity keyword found in a stage direction / action text, else None."""
    t = (text or "").lower()
    if re.search(r"\b(tidak|nggak|gak|ga|belum|berhenti|selesai|batal)\s+(\w+\s+)?(mancing|makan|masak|nyapu|nyetir|main)\b", t):
        return None
    for rx, a in _KW:
        candidate = t
        if a == "nyapu":
            # A flashlight beam sweeps the corridor, not the floor with a broom.
            candidate = re.sub(r"\b(?:senter|sorotan(?:\s+senter)?|cahaya(?:\s+senter)?|berkas(?:\s+cahaya)?)\s+(?:saling\s+)?(?:menyapu|nyapu)\b", "", candidate)
            candidate = re.sub(r"\b(?:menyapu|nyapu)\s+(?:dengan\s+)?(?:senter|sorotan(?:\s+senter)?|cahaya(?:\s+senter)?)\b", "", candidate)
        if rx.search(candidate):
            return a
    return None


def _ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def _lerp(a, b, u):
    return a + (b - a) * u


# ------------------------------------------------------------------ fishing timeline
FISH_PERIOD = 14.0


def fishing_phase(t_in):
    """-> (phase, u, cycle). phases: windup, cast, wait, nibble, reel, catch."""
    cyc = int(t_in // FISH_PERIOD)
    tt = t_in - cyc * FISH_PERIOD
    for name, a, b in (("windup", 0.0, 0.7), ("cast", 0.7, 1.25), ("wait", 1.25, 7.4), ("nibble", 7.4, 8.6),
                       ("reel", 8.6, 11.4), ("catch", 11.4, FISH_PERIOD)):
        if tt < b:
            return name, (tt - a) / (b - a), cyc
    return "catch", 1.0, cyc


def _rod_angle(phase, u, t):
    """Rod elevation (deg above horizontal, toward the fishing side)."""
    if phase == "windup":
        return _lerp(38, 112, _ease(u))
    if phase == "cast":
        return _lerp(112, 30, 1 - (1 - u) ** 3)
    if phase == "wait":
        return 30 + 1.5 * math.sin(2 * math.pi * t / 3.1)
    if phase == "nibble":
        return 30 - 4.0 * max(0.0, math.sin(2 * math.pi * u * 2.0))
    if phase == "reel":
        return _lerp(30, 58, _ease(min(1.0, u * 2.2))) + 2.0 * math.sin(2 * math.pi * t * 1.7)
    return _lerp(58, 64, _ease(u)) + 1.5 * math.sin(2 * math.pi * t * 0.9)


ROD_LEN = 62.0


def _rod_geom(side, ang, seated):
    bx, by = side * 3.5, (-44.0 if not seated else -44.0)
    th = math.radians(ang)
    ux, uy = side * math.cos(th), -math.sin(th)
    return (bx, by), (ux, uy)


# ------------------------------------------------------------------ state
def apply(st: dict, act: str, t_in: float, t: float, seed: float, cid: str, side: int = 1, talking: bool = False, bg=None):
    """Override hands / prop / head of a rig state dict while `act` runs (t_in = seconds since it started)."""
    if act not in ACTS:
        return st
    seated = st.get("pose") in ("sit", "drive")
    st["act"] = act
    st["act_t"] = t_in
    st["act_side"] = side
    st["elbow_w"] = None
    st["arm_front"] = (False, False)
    st["arm_free"] = (False, False)
    st["prop"] = None
    n = lambda f, s: 0.5 * math.sin(2 * math.pi * f * t + seed + s)   # noqa: E731
    if act == "mancing":
        ph, u, cyc = fishing_phase(t_in)
        ang = _rod_angle(ph, u, t)
        (bx, by), (ux, uy) = _rod_geom(side, ang, seated)
        front = (bx + ux * 10.0, by + uy * 10.0)
        rear = (bx + ux * 1.0, by + uy * 1.0 + 1.0)
        if ph == "reel":       # rear hand cranks the reel (small circles)
            a = 2 * math.pi * t * 2.4
            rear = (bx + ux * 3.2 + 2.2 * math.cos(a), by + uy * 3.2 + 3.0 + 2.2 * math.sin(a))
        hs = (front, rear) if side > 0 else (rear, front)
        st["hands"] = hs
        st["hand_kind"] = ("fist", "fist")
        st["rod"] = dict(base=(bx, by), u=(ux, uy), phase=ph, pu=u, cycle=cyc)
        st["lean"] = st.get("lean", 0.0) + (-side * 4.0 * math.sin(math.pi * u) if ph == "cast" else 0.0) + \
            (side * 2.0 if ph == "reel" else 0.0)
        if not talking:
            st["turn"] = side * 0.45
            st["look"] = side * 0.6
            if ph == "catch" and cyc % 2 == 0:
                st["expr"] = "happy"
            elif ph == "nibble":
                st["expr"] = "shock"
    elif act == "makan":
        cyc = 2.8
        tt = (t_in % cyc) / cyc
        plate = (-side * 9.0, -43.0)
        at_plate = (plate[0] + side * 7.0, plate[1] - 1.5)
        mouth = (side * 3.5, -58.0)
        if tt < 0.30:
            r = (at_plate[0] + 1.2 * math.sin(2 * math.pi * tt / 0.3), at_plate[1])
        elif tt < 0.50:
            e = _ease((tt - 0.30) / 0.20)
            r = (_lerp(at_plate[0], mouth[0], e), _lerp(at_plate[1], mouth[1], e))
        elif tt < 0.68:
            r = mouth
        else:
            e = _ease((tt - 0.68) / 0.32)
            r = (_lerp(mouth[0], at_plate[0], e), _lerp(mouth[1], at_plate[1], e))
        hs = (r, plate) if side > 0 else (plate, r)
        st["hands"] = hs
        st["hand_kind"] = ("fist", "open") if side > 0 else ("open", "fist")
        st["tools"] = dict(plate=1 if side > 0 else 0, spoon=0 if side > 0 else 1)
        if not talking:
            st["look"] = 0.0
            st["head_dy"] = st.get("head_dy", 0.0) + 0.6
            if 0.5 <= tt or tt < 0.1:
                st["mouth"] = 1 + int((t * 6) % 2)    # chewing
    elif act == "ngopi":
        cyc = 4.5
        tt = (t_in % cyc) / cyc
        low, up = (15.0, -47.0), (6.0, -68.0)
        e = _ease(min(1.0, max(0.0, (tt - 0.55) / 0.15))) * (1 - _ease(min(1.0, max(0.0, (tt - 0.85) / 0.15))))
        st["hands"] = ((_lerp(low[0], up[0], e), _lerp(low[1], up[1], e)), (-14.0, -46.0))
        st["prop"] = "cup"
        st["hand_kind"] = ("fist", "fist")
        st["arm_front"] = (e > 0.3, False)
    elif act == "main_hp":
        # A held phone is still; explicit gestures can move it.
        r, l = (7.0, -50.0), (-3.5, -49.0)
        st["hands"] = (r, l)
        st["prop"] = "phone"
        st["hand_kind"] = ("fist", "fist")
        if not talking:
            st["head_dy"] = st.get("head_dy", 0.0) + 1.4
            st["look"] = 0.0
    elif act == "main_game":
        jerk = math.sin(2 * math.pi * t / 2.3 + seed)
        r = (6.5 + 0.7 * math.sin(2 * math.pi * 7.0 * t), -50.0 + 0.5 * math.sin(2 * math.pi * 6.0 * t))
        l = (-6.5 + 0.7 * math.sin(2 * math.pi * 6.3 * t + 1), -50.0 + 0.5 * math.sin(2 * math.pi * 5.1 * t))
        dx = 2.0 * jerk
        st["hands"] = ((r[0] + dx, r[1]), (l[0] + dx, l[1]))
        st["tools"] = dict(gamepad=1)
        st["hand_kind"] = ("fist", "fist")
        st["lean"] = st.get("lean", 0.0) + 2.5 * jerk
        if not talking:
            st["head_dy"] = st.get("head_dy", 0.0) + 0.8
            st["look"] = 0.0
            if jerk > 0.92:
                st["expr"] = "shock"
    elif act == "nyapu":
        per = 1.3
        sw = math.sin(2 * math.pi * t_in / per)
        bx = side * 15.0 + 11.0 * sw
        bristle = (bx, -1.5)
        top_dir = (-side * 3.0 - bx, -60.0 + 1.5)
        L = math.hypot(*top_dir)
        ux, uy = top_dir[0] / L, top_dir[1] / L
        low = (bristle[0] + ux * 26.0, bristle[1] + uy * 26.0)
        high = (bristle[0] + ux * 44.0, bristle[1] + uy * 44.0)
        st["hands"] = (low, high) if side > 0 else (high, low)
        st["hand_kind"] = ("fist", "fist")
        st["broom"] = dict(bristle=bristle, u=(ux, uy), sw=sw)
        st["lean"] = st.get("lean", 0.0) + 3.0 * sw
        st["bob"] = st.get("bob", 0.0) + 0.5 * abs(sw)
        if not talking:
            st["look"] = side * 0.3
            st["head_dy"] = st.get("head_dy", 0.0) + 0.8
    elif act == "masak":
        toss = max(0.0, math.sin(2 * math.pi * t_in / 2.4)) ** 6
        wok_c = (-side * 2.0, -47.0 - 4.0 * toss)
        handle = (wok_c[0] - side * 11.0, wok_c[1] + 1.0)
        a = 2 * math.pi * t_in / 1.1
        stir = (wok_c[0] + side * 2.0 + 3.0 * math.cos(a), wok_c[1] - 4.0 + 1.2 * math.sin(a))
        st["hands"] = (stir, handle) if side > 0 else (handle, stir)
        st["hand_kind"] = ("fist", "fist")
        st["wok"] = dict(c=wok_c, toss=toss, stir=stir, t=t)
        if not talking:
            st["look"] = 0.0
            st["head_dy"] = st.get("head_dy", 0.0) + 0.9
    elif act in ("naik_sepeda", "naik_motor", "naik_kereta", "di_pesawat"):   # BT-56: the vehicle itself carries the motion
        st["pose"] = "sit"
        st.setdefault("hands", ((15.1, -34.8), (-15.1, -34.8)))
    elif act == "nyetir":
        if bg in ("mobil_depan", "mobil_sedan_depan", "mobil_pickup_depan"):   # front view of the cabin
            # t854u: no steering-wheel graphic - seated in the front seat, BOTH arms reach forward (hands together
            # in front of the chest, a slight sway with the road), like holding an invisible wheel.
            import drama_cabins as CB
            stw = CB.steer_angle(t)
            sway = 0.07 * stw
            # Loki v1 audit: hands low behind the dashboard (no visible hands on an invisible wheel)
            st["hands"] = ((9.0 + sway, -22.0), (-9.0 + sway, -22.0))
            st["hand_kind"] = ("fist", "fist")
            st["pose"] = "sit"
            st["lean"] = st.get("lean", 0.0) - 0.15 * stw
            if not talking:
                st["look"] = 0.0
                st["turn"] = 0.0
        else:
            st["pose"] = "drive"
    return st


# ------------------------------------------------------------------ sprites
@lru_cache(maxsize=32)
def _rod_sprite(kk):
    import drama_rig as R
    cv = R.Cv(-3, -3, 3, ROD_LEN + 2, kk)
    cv.line([(0, 0), (0, ROD_LEN)], (60, 44, 36), 1.6)          # blank
    cv.line([(0, ROD_LEN * 0.5), (0, ROD_LEN)], (200, 60, 50), 1.0)  # red tip section
    cv.line([(0, -1.5), (0, 9.0)], (40, 40, 44), 1.9)               # cork/EVA grip
    cv.ell(1.8, 3.2, 1.9, 1.9, (190, 190, 200), INK, 0.3)           # reel
    cv.ell(1.8, 3.2, 0.7, 0.7, (90, 90, 100))
    for g in (18, 32, 46, 58):
        cv.ell(-0.6, g, 0.5, 0.5, (210, 210, 220))                  # guides
    return cv.finish(outline=0.45, pivot=(0, 0))


@lru_cache(maxsize=16)
def _bobber_sprite(kk):
    import drama_rig as R
    cv = R.Cv(-2, -3, 2, 3, kk)
    cv.ell(0, -0.9, 1.3, 1.3, (230, 50, 40))
    cv.ell(0, 0.6, 1.3, 1.1, (250, 250, 250))
    cv.line([(0, -2.6), (0, -1.9)], (250, 250, 250), 0.35)
    return cv.finish(outline=0.3, pivot=(0, 0))


@lru_cache(maxsize=16)
def _fish_sprite(kk, big=0):
    import drama_rig as R
    s = 2.3 if big else 1.7
    cv = R.Cv(-3 * s, -1, 3 * s, 13 * s, kk)
    body = (150, 190, 210) if not big else (230, 150, 70)
    cv.ell(0, 5.5 * s, 2.4 * s, 4.8 * s, body)
    cv.ell(-0.7 * s, 5.5 * s, 1.0 * s, 3.6 * s, (220, 236, 240) if not big else (250, 210, 150))
    cv.poly([(0, 10 * s), (-2.6 * s, 12.8 * s), (2.6 * s, 12.8 * s)], body)
    cv.ell(0.8 * s, 2.2 * s, 0.55, 0.55, (255, 255, 255))
    cv.ell(0.9 * s, 2.2 * s, 0.28, 0.28, (20, 20, 20))
    cv.poly([(1.9 * s, 6 * s), (3.0 * s, 5.0 * s), (2.6 * s, 7.4 * s)], (120, 160, 180) if not big else (210, 120, 60))
    return cv.finish(outline=0.4, pivot=(0, 0))


@lru_cache(maxsize=16)
def _plate_sprite(kk):
    import drama_rig as R
    cv = R.Cv(-11, -6, 11, 4, kk)
    cv.ell(0, 0, 10.5, 3.0, (246, 246, 240))
    cv.ell(0, -0.8, 7.6, 2.6, (255, 255, 252))
    cv.ell(-1.4, -2.4, 4.2, 2.6, (255, 252, 240))      # rice mound
    cv.ell(3.8, -1.4, 2.4, 1.3, (200, 110, 50))        # lauk (ayam/tempe)
    cv.ell(-5.0, -1.2, 1.8, 1.0, (90, 160, 70))        # sayur
    cv.ell(1.6, -3.4, 1.2, 0.8, (250, 220, 80))        # telur
    return cv.finish(outline=0.5, pivot=(0, 0))


@lru_cache(maxsize=16)
def _spoon_sprite(kk):
    import drama_rig as R
    cv = R.Cv(-2, -1, 2, 11, kk)
    cv.line([(0, 0), (0, 7.5)], (200, 200, 210), 0.9)
    cv.ell(0, 8.6, 1.5, 2.0, (215, 215, 225))
    cv.ell(0, 8.2, 1.0, 1.0, (255, 252, 240))
    return cv.finish(outline=0.3, pivot=(0, 0))


@lru_cache(maxsize=16)
def _gamepad_sprite(kk):
    import drama_rig as R
    cv = R.Cv(-10, -4, 10, 5, kk)
    cv.rrect(-8.5, -2.6, 8.5, 2.2, 2.2, (40, 42, 50))
    cv.ell(-6.5, 1.8, 2.4, 2.4, (40, 42, 50))
    cv.ell(6.5, 1.8, 2.4, 2.4, (40, 42, 50))
    cv.ell(-4.2, -0.4, 1.0, 1.0, (90, 90, 100))
    cv.ell(2.0, -0.4, 1.0, 1.0, (90, 90, 100))
    for dx, dy, c in ((5.6, -1.4, (240, 80, 80)), (6.8, -0.4, (80, 200, 90)), (4.4, -0.4, (80, 140, 240)), (5.6, 0.6, (240, 210, 70))):
        cv.ell(dx, dy, 0.45, 0.45, c)
    cv.ell(0, -1.6, 0.5, 0.35, (110, 240, 200))
    return cv.finish(outline=0.45, pivot=(0, 0))


@lru_cache(maxsize=16)
def _broom_sprite(kk):
    """Sapu lidi-ish broom: stick from pivot (bristle end at 0,0) upward along -y."""
    import drama_rig as R
    cv = R.Cv(-6, -52, 6, 4, kk)
    cv.line([(0, 0), (0, -50)], (190, 130, 70), 1.7)
    cv.poly([(-1.6, -1.5), (1.6, -1.5), (7.0, 4.0), (-7.0, 4.0)], (230, 196, 110))
    for x in (-3.5, -1.8, 0, 1.8, 3.5):
        cv.line([(x * 0.35, -0.5), (x, 3.4)], (180, 150, 80), 0.3)
    cv.rrect(-1.6, -3.0, 1.6, -0.6, 0.4, (200, 60, 50))
    return cv.finish(outline=0.45, pivot=(0, 0))


@lru_cache(maxsize=16)
def _wok_sprite(kk):
    import drama_rig as R
    cv = R.Cv(-24, -6, 12, 8, kk)
    cv.poly([(-11, -1.6), (11, -1.6), (8.5, 4.0), (4, 6.2), (-4, 6.2), (-8.5, 4.0)], (150, 154, 166))
    cv.ell(0, -1.6, 11, 2.2, (90, 92, 104))
    cv.ell(-2.0, -2.6, 3.0, 1.3, (240, 200, 90))       # nasi goreng / telur
    cv.ell(3.6, -2.3, 2.3, 1.0, (200, 110, 60))
    cv.ell(-5.6, -2.1, 1.4, 0.7, (90, 160, 70))
    cv.line([(-11, -0.8), (-23, 0.4)], (150, 96, 50), 1.6)
    return cv.finish(outline=0.45, pivot=(0, 0))


@lru_cache(maxsize=16)
def _spatula_sprite(kk):
    import drama_rig as R
    cv = R.Cv(-2, -1, 2, 11, kk)
    cv.line([(0, 0), (0, 7)], (120, 80, 50), 0.8)
    cv.rrect(-1.6, 7, 1.6, 10, 0.3, (190, 190, 200))
    return cv.finish(outline=0.35, pivot=(0, 0))


def _seg_angle(x0, y0, x1, y1):
    return math.degrees(math.atan2(x1 - x0, y1 - y0))


def draw_tools(frame, st, arm_draws, S, kk, hip_off=(0.0, 0.0)):
    """Draw the act's tools under the hands. arm_draws = rig arm tuples (unit coords);
    S(x, y) -> screen px; kk = px per unit. hip_off shifts act coordinates the same way the rig
    shifts hand targets (seated characters: hands follow the hip)."""
    import drama_rig as R
    from PIL import ImageDraw
    act = st.get("act")
    if not act:
        return
    ox, oy = hip_off
    d = ImageDraw.Draw(frame)
    lw = max(1, int(round(kk * 0.22)))
    if act == "mancing" and st.get("rod"):
        rd = st["rod"]
        (bx, by), (ux, uy) = rd["base"], rd["u"]
        bx, by = bx + ox, by + oy
        # the rod rides in the hands: base = between the two hands' real positions
        hr, hl = arm_draws[0][4:6], arm_draws[1][4:6]
        side = st.get("act_side", 1)
        rear = hl if side > 0 else hr
        bx, by = rear[0] - ux * 1.0, rear[1] - uy * 1.0
        tipx, tipy = bx + ux * ROD_LEN, by + uy * ROD_LEN
        spr = _rod_sprite(kk)
        R._paste_rot(frame, spr[0], spr[1], _seg_angle(bx, by, tipx, tipy), S(bx, by))
        ph, pu = rd["phase"], rd["pu"]
        t = float(st.get("act_t", 0.0))
        land = rd.get("land") or (tipx + side * 16.0, -6.0 + oy * 0.0)
        tx, ty = S(tipx, tipy)
        if ph == "windup":
            return
        if ph == "cast":       # bobber flies from the tip to the water on an arc
            e = 1 - (1 - pu) ** 2
            px = _lerp(tipx, land[0], e)
            py = _lerp(tipy, land[1], e) - 18.0 * math.sin(math.pi * e)
            bxs, bys = S(px, py)
            d.line([(tx, ty), (bxs, bys)], fill=(235, 235, 235), width=lw)
            b = _bobber_sprite(kk)
            R._paste_rot(frame, b[0], b[1], 0, (bxs, bys))
            return
        if ph in ("wait", "nibble", "reel"):
            if ph == "reel":
                e = _ease(pu)
                px, py = _lerp(land[0], tipx + side * 4.0, e), _lerp(land[1], tipy + 22.0, e)
            else:
                px, py = land
            dip = 0.0
            if ph == "wait":
                dip = 0.5 * math.sin(2 * math.pi * t / 1.7)
            elif ph == "nibble":
                dip = 2.4 * max(0.0, math.sin(2 * math.pi * pu * 2.0))
            bxs, bys = S(px, py + dip)
            # slack line in the wait phase (a gentle sag), straight + tight while reeling
            if ph == "reel":
                d.line([(tx, ty), (bxs, bys)], fill=(240, 240, 240), width=lw)
            else:
                mx, my = (tx + bxs) / 2, (ty + bys) / 2 + kk * 3.5
                pts = []
                for i in range(13):
                    q = i / 12
                    pts.append(((1 - q) ** 2 * tx + 2 * (1 - q) * q * mx + q * q * bxs,
                                (1 - q) ** 2 * ty + 2 * (1 - q) * q * my + q * q * bys))
                d.line(pts, fill=(240, 240, 240), width=lw)
            # ripples on the water around the bobber
            rr = kk * (2.5 + 1.5 * ((t * 0.8) % 1.0)) * (1.8 if ph == "nibble" else 1.0)
            wc = (230, 244, 250)
            d.ellipse([bxs - rr * 1.8, bys + kk * 0.8 - rr * 0.35, bxs + rr * 1.8, bys + kk * 0.8 + rr * 0.35], outline=wc, width=lw)
            if ph == "reel":   # the fish splashes on the line
                for k_ in range(3):
                    a = t * 9 + k_ * 2.1
                    d.ellipse([bxs + math.cos(a) * kk * 3 - lw * 2, bys - abs(math.sin(a)) * kk * 3 - lw * 2,
                               bxs + math.cos(a) * kk * 3 + lw * 2, bys - abs(math.sin(a)) * kk * 3 + lw * 2], fill=wc)
            b = _bobber_sprite(kk)
            R._paste_rot(frame, b[0], b[1], 0, (bxs, bys))
            return
        # catch: fish dangling from the rod tip (every other cycle the fish escapes -> empty hook)
        cyc = rd.get("cycle", 0)
        hang = 14.0
        sw = 10.0 * math.sin(2 * math.pi * t * 1.6)
        fxx = tipx + hang * math.sin(math.radians(sw))
        fyy = tipy + hang * math.cos(math.radians(sw))
        fxs, fys = S(fxx, fyy)
        d.line([(tx, ty), (fxs, fys)], fill=(240, 240, 240), width=lw)
        if cyc % 2 == 0:
            f = _fish_sprite(kk, 1 if cyc % 4 == 2 else 0)
            R._paste_rot(frame, f[0], f[1], sw + 25 * math.sin(2 * math.pi * t * 3.2), (fxs, fys))
        else:
            d.line([(fxs, fys), (fxs + kk, fys + kk * 1.6), (fxs - kk * 0.4, fys + kk * 1.6)], fill=(200, 200, 210), width=lw)
        return
    tools = st.get("tools") or {}
    if act == "makan":
        pi, si = tools.get("plate", 1), tools.get("spoon", 0)
        px, py = arm_draws[pi][4:6]
        p = _plate_sprite(kk)
        R._paste_rot(frame, p[0], p[1], 0, S(px, py - 2.2))
        sx, sy = arm_draws[si][4:6]
        s_ = _spoon_sprite(kk)
        R._paste_rot(frame, s_[0], s_[1], _seg_angle(0, 0, -0.5 if si == 0 else 0.5, 1), S(sx, sy - 0.5))
        return
    if act == "main_game" and tools.get("gamepad"):
        (rx, ry), (lx, ly) = arm_draws[0][4:6], arm_draws[1][4:6]
        g = _gamepad_sprite(kk)
        R._paste_rot(frame, g[0], g[1], -math.degrees(math.atan2(ry - ly, rx - lx)) * 0.6, S((rx + lx) / 2, (ry + ly) / 2 - 1.0))
        return
    if act == "nyapu" and st.get("broom"):
        br = st["broom"]
        (bx, by), (ux, uy) = br["bristle"], br["u"]
        bx, by = bx + ox, by + oy
        b = _broom_sprite(kk)
        R._paste_rot(frame, b[0], b[1], _seg_angle(0, 0, -ux, -uy), S(bx, by))
        # dust puffs at the bristles
        t = float(st.get("act_t", 0.0))
        for k_ in range(3):
            q = (t * 1.5 + k_ / 3) % 1.0
            cx, cy = S(bx - br["sw"] * 6 * q, by - 3 * q)
            r = kk * (0.6 + 1.6 * q)
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(200, 190, 170), width=lw)
        return
    if act == "masak" and st.get("wok"):
        w = st["wok"]
        side = st.get("act_side", 1)
        hx, hy = (arm_draws[1] if side > 0 else arm_draws[0])[4:6]
        wk = _wok_sprite(kk)
        cx, cy = hx + side * 15.0, hy - 1.0
        R._paste_rot(frame, wk[0], wk[1], 0, S(cx, cy))
        if w["toss"] > 0.2:   # food bits hop out of the wok on the toss
            for k_ in range(4):
                fx_, fy_ = S(cx - 3 + k_ * 2.0, cy - 3 - 6 * w["toss"] - (k_ % 2) * 1.5)
                d.ellipse([fx_ - kk * 0.6, fy_ - kk * 0.6, fx_ + kk * 0.6, fy_ + kk * 0.6], fill=(240, 200, 90) if k_ % 2 else (200, 110, 60))
        t = w["t"]
        for k_ in range(3):   # steam
            q = (t * 0.6 + k_ / 3) % 1.0
            sx_, sy_ = S(cx - 3 + k_ * 3 + 1.5 * math.sin(t * 2 + k_), cy - 4 - 16 * q)
            r = kk * (1.0 + 2.2 * q)
            d.ellipse([sx_ - r, sy_ - r, sx_ + r, sy_ + r], outline=(236, 236, 236), width=lw)
        shx, shy = (arm_draws[0] if side > 0 else arm_draws[1])[4:6]
        sp = _spatula_sprite(kk)
        R._paste_rot(frame, sp[0], sp[1], _seg_angle(shx, shy, cx, cy - 1), S(shx, shy))
        return


try:   # BT-56: vehicle acts (naik_sepeda / naik_motor / naik_kereta / di_pesawat) join the keyword table + vision labels
    import drama_vehicles as _VEH
    _VEH.install()
except Exception:   # noqa - a broken vehicle library must never break rendering
    pass
