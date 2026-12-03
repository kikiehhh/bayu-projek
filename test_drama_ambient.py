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


if __name__ == "__main__":
    unittest.main()
