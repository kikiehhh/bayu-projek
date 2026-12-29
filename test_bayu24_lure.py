"""Offline timeline/visible-dependency regression for held Bayu24. No TTS/render/upload."""
import unittest
import drama_yt as renderer
from drama_soundscape import allowed_cues

START = ("music", "dj_funkot_ugal", 1.15, "loop", 0, "", 8)
STOP = ("music", None, 0, "loop", 0, "", 0)

def fixture():
    beats = [[START, ("wait", 8.)], [("wait", 10.)], [("wait", 10.)],
             [("wait", 10.)], [("wait", 2.), STOP, ("set", "suzuki", {"prop": None}), ("wait", 4.)]]
    return [dict(bg="rs_lorong", source_scene=i,
                 actors={"bayu":{"x":620}, "suzuki":{"x":1010, "prop":"phone"}},
                 beats=b) for i,b in enumerate(beats)]

class Lure(unittest.TestCase):
    def setUp(self):
        self.old = dict(renderer.EPMETA)
    def tearDown(self):
        renderer.EPMETA.clear()
        renderer.EPMETA.update(self.old)
    def compile(self, x, ep="ep26"):
        renderer.EPMETA.update(epid=ep, series="Bayu Vlog")
        return renderer.compile_episode(x)
    def test_long_lure_is_not_cut_by_scene_or_thirty_seconds(self):
        p=self.compile(fixture())
        c=list(allowed_cues(p))
        self.assertEqual(len(c),1)
        self.assertGreater(c[0]["t1"],30)
        self.assertEqual(c[0]["t1"],p["cues"][1]["t0"])
    def test_missing_stop(self):
        x=fixture(); x[4]["beats"].remove(STOP)
        with self.assertRaises(ValueError): self.compile(x)
    def test_replacement(self):
        x=fixture(); x[2]["beats"].insert(0,START)
        with self.assertRaises(ValueError): self.compile(x)
    def test_missing_chase(self):
        x=fixture(); x.pop(2)
        with self.assertRaises(ValueError): self.compile(x)
    def test_wrong_prop(self):
        x=fixture(); x[2]["actors"]["suzuki"]["prop"]="senter"
        with self.assertRaises(ValueError): list(allowed_cues(self.compile(x)))
    def test_phone_put_away_even_briefly(self):
        x=fixture(); x[1]["beats"].extend([("set","suzuki",{"prop":None}),("wait",.1)])
        with self.assertRaises(ValueError): list(allowed_cues(self.compile(x)))
    def test_preexisting_episode_still_scene_local(self):
        p=self.compile(fixture(),"ep25")
        self.assertEqual(p["cues"][0]["t1"],p["scenes"][0]["t1"])
if __name__ == "__main__":
    unittest.main()
