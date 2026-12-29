"""Offline timeline/visible-dependency regression for held Bayu24. No TTS/render/upload."""
import unittest
from unittest.mock import patch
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
    def test_authored_carry_through_run_and_stop(self):
        x=fixture()
        for i,sc in enumerate(x):
            sc["bait_phone_carry"]=True
            sc["actors"]["suzuki"]["prop"]=None
            if i<4: sc["outage_lights"]={"suzuki":"torch","bayu":"phone"}
        x[1]["beats"]=[("run","suzuki",750,3,False),("run","bayu",350,3,True),
                       ("set","suzuki",{"prop":None}),("wait",7.)]
        p=self.compile(x)
        cue=list(allowed_cues(p))[0]
        s=p["scenes"][1]
        draw=renderer.R.draw_character
        seen=[]
        def capture(fr,cid,ppu,fx,fy,st):
            if cid=="suzuki": seen.append((st.get("prop"),st.get("bait_phone_left"),st.get("running")))
            return draw(fr,cid,ppu,fx,fy,st)
        with patch.object(renderer.R,"draw_character",side_effect=capture):
            for u in (.2,1.1,2.5):
                self.assertEqual(renderer.render_scene(s["t0"]+u,s).size,(1920,1080))
        self.assertEqual(len(seen),3)
        self.assertTrue(all(a in ("senter","senter_left") and b and c for a,b,c in seen))
        a=p["scenes"][4]["actors"]["suzuki"]["prop"]
        self.assertEqual(a.at(cue["t1"]-.01),"phone")
        self.assertIsNone(a.at(cue["t1"]+.01))
        seen.clear()
        with patch.object(renderer.R,"draw_character",side_effect=capture):
            renderer.render_scene(cue["t1"]-.3,p["scenes"][4])
            renderer.render_scene(cue["t1"]+.3,p["scenes"][4])
        self.assertEqual(seen,[(None,True,None),(None,None,None)])
    def test_lights_and_song_stop_together_actual_frames(self):
        import numpy as np
        x=fixture()
        for sc in x:
            sc["bait_phone_carry"]=True
            sc["actors"]["suzuki"]["prop"]=None
            sc["outage_lights"]={"suzuki":"torch","bayu":"phone"}
            sc["arc_blackout"]=True
        x[4]["bait_lights_off_at_stop"]=True
        p=self.compile(x)
        cue=list(allowed_cues(p))[0]
        s=p["scenes"][4]; t=cue["t1"]
        self.assertEqual(s["bait_lights_off_time"],t)
        f1=renderer.render_scene(t-.12,s); f2=renderer.render_scene(t+.12,s)
        # Actual pixel luminance, exclude subtitle and channel logo regions.
        a=np.asarray(f1)[150:900,200:1750,:].mean()
        b=np.asarray(f2)[150:900,200:1750,:].mean()
        self.assertGreater(a,b*1.20)
        self.assertGreater(b,0.)  # approved faint dark ambience remains
    def test_missing_lamp_rejected(self):
        x=fixture()
        for sc in x:sc["bait_phone_carry"]=True
        x[4]["bait_lights_off_at_stop"]=True
        x[4]["outage_lights"]={"bayu":"phone"}
        with self.assertRaises(ValueError):self.compile(x)
    def test_light_stop_marker_without_phone_rejected(self):
        x=fixture();x[4]["bait_lights_off_at_stop"]=True
        with self.assertRaises(ValueError):self.compile(x)
    def test_missing_carry_marker_holds(self):
        x=fixture()
        for i,sc in enumerate(x):
            sc["actors"]["suzuki"]["prop"]=None
            if i!=2: sc["bait_phone_carry"]=True
        with self.assertRaises(ValueError): list(allowed_cues(self.compile(x)))
    def test_preexisting_episode_still_scene_local(self):
        p=self.compile(fixture(),"ep25")
        self.assertEqual(p["cues"][0]["t1"],p["scenes"][0]["t1"])
if __name__ == "__main__":
    unittest.main()

