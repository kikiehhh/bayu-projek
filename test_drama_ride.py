"""BT-56 follow-up: ride scenes render through drama_yt, and car/angkot interiors have no steering wheel."""
import inspect
import unittest

from PIL import Image

import drama_acts as ACT
import drama_auto_produce as P
import drama_cabins as CB
import drama_rig as R
import drama_sets_angkot as SA
import drama_sets_places2 as P2
import drama_vehicles as V
import drama_yt as Y
from drama_yt import Track


def _actor(x, pose="sit", view="", scale=1.0, y=1000):
    A = {k: Track(v) for k, v in (("pose", pose), ("gesture", "idle"), ("expr", "normal"),
                                  ("prop", None), ("box", False), ("look", "auto"),
                                  ("turn", "auto"), ("vis", True), ("act", None))}
    A.update(x0=x, y=y, sit_facing=0, view=view, scale=scale, act_side=0)
    return A


def _scene(bg, actors, ride=None, dur=2.0):
    ids = list(actors)
    return dict(idx=0, kind="scene", bg=bg, t0=0.0, t1=dur, music=None, hard_cut=False,
                actors=actors, props={}, cams=[(0.0, "wide", 0.0)], fx=[],
                walks={c: [] for c in ids}, subs=[], speaking=[], peaks={c: [] for c in ids},
                blinks={c: [] for c in ids}, grade=None, ride=ride)


class NoSteeringWheel(unittest.TestCase):
    def test_flag_off(self):
        self.assertFalse(R.SHOW_STEERING_WHEEL)

    def test_plates_do_not_draw_a_wheel(self):
        self.assertNotIn("ellipse([440", inspect.getsource(P2.draw_mpv_front_fg))
        src = inspect.getsource(P2.set_mobil_dashboard)
        self.assertNotIn("p.ell(560, 1080", src)
        # angkot interior plate: no wheel ellipse on the dash
        src = inspect.getsource(SA.set_angkot_dalam)
        self.assertNotIn("steering", src.lower())
        self.assertNotIn("setir", src.lower())

    def test_front_cabin_driver_hands_hidden_low(self):
        st = ACT.apply({"pose": "sit"}, "nyetir", 1.0, 1.0, 1.0, "bayu", bg="mobil_depan")
        (rx, ry), (lx, ly) = st["hands"]
        self.assertLess(abs(rx - lx), 25)
        self.assertGreater(ry, -30)   # Loki v1 audit: hands low behind the dashboard, never on an invisible wheel


class RideRender(unittest.TestCase):
    def test_compile_keeps_ride(self):
        ep = [dict(bg="jalan", actors={"bayu": dict(x=960)}, beats=[("cam", "wide"), ("wait", 1.0)],
                   ride={"vehicle": "bebek_merah", "riders": {"pengemudi": "bayu"}})]
        epc = Y.compile_episode(ep)
        self.assertEqual(epc["scenes"][0]["ride"]["vehicle"], "bebek_merah")

    def test_render_motor_ride(self):
        S = _scene("jalan", {"bayu": _actor(960), "ucup": _actor(1300)},
                   ride={"vehicle": "bebek_merah", "riders": {"pengemudi": "bayu", "boncengan": "ucup"}})
        fr = Y.render_scene(0.7, S)
        self.assertEqual(fr.size, (Y.W, Y.H))
        # not a blank / unpainted frame
        self.assertGreater(len(fr.getcolors(maxcolors=256*256) or [(0, 0)]), 20)

    def test_render_angkot_interior(self):
        actors = {
            "suzuki": _actor(SA.POV_SLOTS["driver"], pose="drive", view="back"),
            "udin": _actor(SA.POV_SLOTS["front"], pose="sit", view="back"),
            "bayu": _actor(SA.POV_SLOTS["rear"], pose="sit", view="back", scale=1.22, y=1088),
        }
        S = _scene("angkot_dalam", actors)
        fr = Y.render_scene(0.8, S)
        self.assertEqual(fr.size, (Y.W, Y.H))

    def test_build_module_copies_ride(self):
        import json, tempfile
        from pathlib import Path
        ep = dict(id="t_ride", title="Tes Motor", end_question="?", scenes=[
            dict(set="jalan", time="day", cast=["bayu", "udin"],
                 ride={"vehicle": "bebek_merah", "riders": {"pengemudi": "bayu", "boncengan": "udin"}},
                 lines=[dict(who="bayu", text="Ayo!", dir="", emo="talk", gesture="idle")])])
        roster = {c: dict(voice=("id-ID-ArdiNeural", "+0Hz", "+0%"), voice_style="cheerful") for c in ("bayu", "udin")}
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "ep_ride.py"
            P.build_module(ep, 99, roster, path, cfg=None, epid="t_ride", commit_bgm=False)
            src = path.read_text()
            self.assertIn("'ride'", src)
            self.assertIn("bebek_merah", src)


if __name__ == "__main__":
    unittest.main()
