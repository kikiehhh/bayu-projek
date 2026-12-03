import unittest
import drama_ambient as A
import drama_ambient_spawn as S

CH = [(500, 1000, 1.0), (900, 1000, 1.0)]


class T(unittest.TestCase):
    def test_every_sprite_renders(self):
        for sp, d in A.SPECIES.items():
            for v in d["variants"]:
                for st in d["states"]:
                    for ph in (0, .3, .6):
                        img, piv = A.sprite(sp, v, st, ph)
                        self.assertGreater(img.width, 2)

    def test_physics_all_places(self):
        places = sorted(set(S.P) | set(S.ZONES))
        for pl in places:
            for night in (False, True):
                for seed in range(4):
                    for i in S.spawn(pl, seed, night, chars=CH):
                        ok, why = S.validate(i, pl, S.char_rects(CH), S.head_rects(CH))
                        self.assertTrue(ok, (pl, i["species"], why))
                        if i["species"] == "ikan":
                            self.assertTrue(S.on_water(pl, i["x0"], i["y"]))
                            if i["mode"] == "jump":
                                self.assertTrue(S.on_water(pl, i["x1"], i["y"]))
                        if i["species"] in ("kucing", "tikus", "kecoa", "tupai", "katak", "ayam") :
                            self.assertFalse(S.on_water(pl, i["x0"], i["y"]))

    def test_place_fit(self):
        d = S.describe(S.spawn("danau_diamond", 1, False, chars=CH))
        self.assertGreaterEqual(d["ikan"], 1)
        n = S.describe(S.spawn("kos_teras", 1, True, chars=CH))
        self.assertGreaterEqual(n["kecoa"], 1)
        self.assertNotIn("ikan", S.describe(S.spawn("warung", 1, False, chars=CH)))
        self.assertEqual(S.spawn("mobil_depan", 1), [])

    def test_variation_and_recent(self):
        a = {(i["species"], i["variant"]) for i in S.spawn("taman", 1, False)}
        b = {(i["species"], i["variant"]) for i in S.spawn("taman", 2, False, recent=a)}
        self.assertNotEqual(a, b)

    def test_hook(self):
        inst, cue = S.hook("kecoa_kaget_rara", "kos_teras", 900, 1000, chars=CH[1:])
        self.assertTrue(cue["valid"], cue)

    def test_zones_table(self):
        import drama_zones as Z
        self.assertTrue(S.HAS_ZONES)
        self.assertTrue(S.on_water("danau_diamond", 1350, 1000))
        self.assertFalse(S.on_ground("danau_diamond", 1350, 1000))
        self.assertTrue(S.on_ground("danau_diamond", 700, 1000))
        self.assertEqual(S.on_water("danau_diamond", 1350, 1000), Z.is_water("danau_diamond", 1350, 1000))

    def test_attach_and_state(self):
        import tempfile, os
        fd, path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        try:
            scenes = [
                dict(kind="title", bg="danau_diamond", idx=0),
                dict(kind="scene", bg="danau_diamond", idx=1, grade=None,
                     actors={"bayu": {"x0": 520, "y": 1000, "scale": 1.0}}, walks={}),
                dict(kind="scene", bg="kos_teras", idx=2, grade="night",
                     actors={"rara": {"x0": 800, "y": 1000, "scale": 1.0}}, walks={}),
            ]
            used = S.attach_to_scenes(scenes, channel="pararel", epid="t1", path=path, commit=True)
            self.assertEqual(scenes[0]["ambient"], [])
            self.assertGreater(len(scenes[1]["ambient"]), 0)
            self.assertGreaterEqual(S.describe(scenes[1]["ambient"]).get("ikan", 0), 1)
            self.assertGreaterEqual(S.describe(scenes[2]["ambient"]).get("kecoa", 0), 1)
            self.assertTrue(any(p[0] == "ikan" for p in used))
            rec = S.recent_used("pararel", path=path)
            self.assertTrue(rec)
            # a later episode avoids the same variants when it can
            used2 = S.attach_to_scenes([
                dict(kind="scene", bg="danau_diamond", idx=1, grade=None,
                     actors={"bayu": {"x0": 520, "y": 1000, "scale": 1.0}}, walks={}),
            ], channel="pararel", epid="t2", path=path, commit=False)
            self.assertTrue(used2)
        finally:
            os.remove(path)

    def test_compile_wires_ambient(self):
        import drama_yt as Y
        Y.EPMETA.update(series="Bayu Vlog", part=0, title="t", logo="BAYU VLOG", epid="wire-test")
        epc = Y.compile_episode([
            dict(kind="title", bg="danau_diamond", dur=1.0),
            dict(bg="danau_diamond", actors={"bayu": dict(x=520), "udin": dict(x=900)},
                 beats=[("cam", "wide"), ("wait", 0.4)]),
            dict(bg="mobil_depan", actors={"bayu": dict(x=620, pose="sit")},
                 beats=[("cam", "wide"), ("wait", 0.4)]),
        ])
        self.assertEqual(epc["ambient_channel"], "pararel")
        self.assertEqual(epc["scenes"][0]["ambient"], [])
        self.assertGreater(len(epc["scenes"][1]["ambient"]), 0)
        self.assertEqual(epc["scenes"][2]["ambient"], [])  # cabin: no ambient
        # overlay + camera must produce a non-empty layer
        cam = (960, 700, 1.0)
        ov = S.render_overlay(epc["scenes"][1]["ambient"], 0.5, cam=cam)
        self.assertEqual(ov.size, (1920, 1080))
        self.assertGreater(ov.getbbox() is not None, 0)


if __name__ == "__main__":
    unittest.main()
