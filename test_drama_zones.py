"""Walkable ground + car seats (BT-49 / t847u)."""
import unittest

import drama_zones as Z


class WalkableTest(unittest.TestCase):
    def test_dock_not_water(self):
        self.assertTrue(Z.is_walkable("danau_diamond", 700, 1000))
        self.assertFalse(Z.is_walkable("danau_diamond", 1350, 1000))  # Udin's old demo slot: on the lake
        self.assertTrue(Z.is_water("danau_diamond", 1350, 1000))
        self.assertTrue(Z.is_water("danau_diamond", 700, 750))        # open water behind the dock
        self.assertFalse(Z.is_walkable("danau_diamond", 700, 400))    # sky

    def test_banks(self):
        self.assertTrue(Z.is_walkable("pemancingan", 600, 1000))
        self.assertFalse(Z.is_walkable("pemancingan", 1400, 1000))
        self.assertTrue(Z.is_walkable("sungai_mancing", 500, 1000))
        self.assertFalse(Z.is_walkable("sungai_mancing", 1500, 1000))
        self.assertTrue(Z.is_walkable("waduk", 400, 1000))
        self.assertFalse(Z.is_walkable("waduk", 1500, 1000))
        self.assertTrue(Z.is_walkable("pantai", 960, 1000))           # sand
        self.assertFalse(Z.is_walkable("pantai", 960, 600))           # sea / sky
        self.assertTrue(Z.is_walkable("sungai", 960, 1000))
        self.assertFalse(Z.is_walkable("sungai", 960, 800))           # river mid-plate

    def test_pack_moves_udin_onto_dock(self):
        a, b = Z.pack_xs("danau_diamond", [700, 1350])
        self.assertTrue(Z.is_walkable("danau_diamond", a, 1000))
        self.assertTrue(Z.is_walkable("danau_diamond", b, 1000))
        self.assertGreaterEqual(abs(a - b), 300)
        self.assertLess(b, 1170)

    def test_default_ground(self):
        self.assertTrue(Z.is_walkable("warung", 960, 1000))
        self.assertFalse(Z.is_walkable("warung", 960, 200))

    def test_face_and_landing(self):
        self.assertEqual(Z.face_water("danau_diamond", 500), 1)
        lx, ly = Z.landing_local("danau_diamond", 500, 1000, 1)
        # landing is ahead into the lake (up the plate = negative local y) and to the right
        self.assertLess(ly, -20)
        wx, wy = Z.landing_world("danau_diamond", 500, 1000, 1)
        self.assertTrue(Z.is_water("danau_diamond", wx, wy))

    def test_footing_message(self):
        self.assertIsNone(Z.check_footing("danau_diamond", "nicol", 700, 1000))
        self.assertIn("water", Z.check_footing("danau_diamond", "udin", 1350, 1000))


class SeatTest(unittest.TestCase):
    def test_driver_is_front_at_wheel(self):
        plan = Z.assign_seats("mobil_depan", "nicol", ["udin"])
        self.assertEqual(plan["nicol"]["role"], "driver")
        self.assertEqual(plan["nicol"]["row"], "front")
        self.assertEqual(plan["nicol"]["x"], 620)
        self.assertEqual(plan["udin"]["role"], "front")
        self.assertEqual(plan["udin"]["row"], "front")

    def test_rear_view_driver_is_not_in_the_back(self):
        plan = Z.assign_seats("mobil_belakang", "nicol", ["udin"])
        self.assertEqual(plan["nicol"]["row"], "front")
        self.assertEqual(plan["nicol"]["pose"], "drive")
        self.assertEqual(plan["udin"]["role"], "front")  # first passenger = front passenger seat
        self.assertEqual(plan["nicol"]["scale"], plan["udin"]["scale"])
        plan2 = Z.assign_seats("mobil_belakang", "nicol", ["udin", "cindy"])
        self.assertEqual(plan2["udin"]["row"], "front")
        self.assertEqual(plan2["cindy"]["row"], "rear")
        self.assertLess(plan2["nicol"]["scale"], plan2["cindy"]["scale"])
        self.assertLess(plan2["nicol"]["y"], plan2["cindy"]["y"])
        self.assertNotEqual(plan2["nicol"]["row"], "rear")

    def test_check_rejects_driver_in_rear(self):
        rear = Z.SEATS["mobil_belakang"]["rear_r"]
        msg = Z.check_footing("mobil_belakang", "nicol", rear["x"], rear["y"], pose="drive")
        self.assertIsNotNone(msg)
        self.assertIn("front seat", msg)
        drv = Z.SEATS["mobil_belakang"]["driver"]
        self.assertIsNone(Z.check_footing("mobil_belakang", "nicol", drv["x"], drv["y"], pose="drive"))


class ProduceHooksTest(unittest.TestCase):
    def test_build_module_snaps_water_and_seats(self):
        import json, tempfile
        from pathlib import Path
        import drama_auto_produce as P
        roster = {c["id"]: c for c in P.jload(P.A / "roster.json")["cast"]}
        ep = {"title": "T", "yt_title": "T", "end_question": "Q?", "recap": "", "scenes": [
            {"set": "danau_diamond", "time": "day", "cast": ["bayu", "udin"],
             "acts": {"bayu": "mancing", "udin": "makan"},
             "pos": {"bayu": 700, "udin": 1350},
             "lines": [{"who": "bayu", "text": "Sabar, Din.", "emo": "happy", "gesture": "idle", "dir": "santai"}]},
            {"set": "mobil_belakang", "time": "day", "cast": ["bayu", "udin"], "drive": ["bayu"],
             "lines": [{"who": "bayu", "text": "Pegangan ya.", "emo": "normal", "gesture": "idle", "dir": "santai"}]},
        ]}
        with tempfile.TemporaryDirectory() as td:
            mp = Path(td) / "m.py"
            P.build_module(ep, 1, roster, mp)
            src = mp.read_text()
        # udin must not be left at 1350 (in the lake)
        self.assertNotIn("'x': 1350", src)
        self.assertIn("'act': 'mancing'", src)
        # driver is the front-row rear-view seat, not a full-size back-bench body
        self.assertIn("'pose': 'drive'", src)
        self.assertIn("'scale': 0.72", src)


if __name__ == "__main__":
    unittest.main()
