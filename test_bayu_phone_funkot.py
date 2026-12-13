import ast
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
import drama_soundscape as H

HERE=Path(__file__).resolve().parent

class RecordingTests(unittest.TestCase):
    def fixture(self):
        sc = dict(kind="scene",bg="rs_kamar_mayat",t0=3,t1=30,
                  sound_context={"phone_funkot":"iqbal"},
                  actors={"iqbal":{"x0":900,"act":SimpleNamespace(at=lambda t:"main_hp" if t<11 else None),
                                   "vis":SimpleNamespace(at=lambda t:True)}})
        cue = dict(t0=6,t1=30,track="dj_funkot_sirene",mode="loop")
        return {"ambient_channel":"pararel","ambient_epid":"ep21","scenes":[sc],"cues":[cue]},sc,cue

    def test_actual_episode_source_requires_visible_phone_and_ends_playback(self):
        ep=json.loads((HERE/"drama_auto/episodes/ep21.json").read_text())
        sc=ep["scenes"][1]
        self.assertEqual(sc["phone_funkot"],"iqbal")
        self.assertTrue(sc["review_wide_camera"])
        self.assertEqual(sc["lines"][2]["act"],"main_hp")
        self.assertEqual(sc["lines"][2]["after"][0]["track"],"dj_funkot_sirene")
        self.assertEqual(sc["lines"][5]["act"],"")
        self.assertIn('phone_funkot=sc.get("phone_funkot")',(HERE/"drama_auto_produce.py").read_text())

    def test_only_bayu_episode_21_genuine_phone_can_play_bounded_track(self):
        e,s,c=self.fixture()
        play=list(H.allowed_cues(e))[0]
        self.assertAlmostEqual(play["t1"],11,delta=.06)
        self.assertEqual(play["track"],"dj_funkot_sirene")
        for field,value in [("ambient_channel","diamond"),("ambient_epid","ep20")]:
            self.assertEqual(list(H.allowed_cues({**e,field:value})),[])
        self.assertEqual(list(H.allowed_cues({**e,"cues":[{**c,"track":"rs_horor_lorong"}]})),[])
        s["actors"]["iqbal"]["vis"]=SimpleNamespace(at=lambda t:False)
        self.assertEqual(list(H.allowed_cues(e)),[])
        s["actors"]["iqbal"]["vis"]=SimpleNamespace(at=lambda t:True)
        s["walks"]={"iqbal":[(5,8,900,1700)]}
        self.assertEqual(list(H.allowed_cues(e)),[])
