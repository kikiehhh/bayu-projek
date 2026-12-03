"""BT-49 producer gate + activity animations + new places (offline, no network)."""
import json
import math
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

import drama_acts as ACT
import drama_producer as PRD
import drama_prosody as PZ


def _tone(path, f0s, sr=24000, dur=2.4):
    t = np.arange(int(sr * dur)) / sr
    f = np.interp(t, np.linspace(0, dur, len(f0s)), f0s)
    ph = 2 * np.pi * np.cumsum(f) / sr
    x = 0.3 * (np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph))
    x *= 0.6 + 0.4 * np.abs(np.sin(2 * np.pi * 3.1 * t))   # syllable-ish envelope
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


class FakeG:
    def __init__(self, d):
        self.d = Path(d)

    def line_path(self, cid, text):
        return self.d / f"line_{abs(hash((cid, text))) % 10**8}.wav"


class ActsTest(unittest.TestCase):
    def test_detect(self):
        self.assertEqual(ACT.detect("santai sambil mancing di dermaga"), "mancing")
        self.assertEqual(ACT.detect("lahap makan nasi bungkus"), "makan")
        self.assertEqual(ACT.detect("push rank main game"), "main_game")
        self.assertIsNone(ACT.detect("nggak mancing hari ini"))
        self.assertIsNone(ACT.detect("marah, suara keras"))

    def test_fishing_cycle_phases(self):
        names = [ACT.fishing_phase(t)[0] for t in (0.2, 1.0, 4.0, 8.0, 10.0, 12.5)]
        self.assertEqual(names, ["windup", "cast", "wait", "nibble", "reel", "catch"])

    def test_apply_sets_tools(self):
        for a in ACT.ACTS:
            st = ACT.apply({"pose": "stand"}, a, 3.0, 3.0, 0.5, "udin")
            self.assertEqual(st["act"], a)
            if a != "nyetir":
                self.assertIn("hands", st)


class ProducerActionTest(unittest.TestCase):
    def test_missing_activity_is_auto_assigned(self):
        ep = {"scenes": [{"set": "danau_diamond", "cast": ["nicol", "udin"], "lines": [
            {"who": "nicol", "text": "Sabar, Din.", "dir": "santai sambil mancing, pelan", "emo": "normal"},
            {"who": "udin", "text": "Bang, lagi makan dulu ya.", "dir": "ceria", "emo": "happy"}]}]}
        rep = PRD.review_actions(ep)
        # nicol's dir keyword is implicitly assigned (build_module reads it); udin says "lagi makan" -> required
        self.assertEqual([(r["who"], r["act"]) for r in rep["missing"]], [("udin", "makan")])
        fixes = PRD.fix_actions(ep, rep)
        self.assertTrue(fixes)
        self.assertEqual(ep["scenes"][0]["acts"]["udin"], "makan")
        self.assertFalse(PRD.review_actions(ep)["missing"])

    def test_build_module_carries_acts_and_render(self):
        import drama_auto_produce as P
        roster = {c["id"]: c for c in P.jload(P.A / "roster.json")["cast"]}
        ep = {"title": "T", "yt_title": "T", "end_question": "Q?", "recap": "", "scenes": [
            {"set": "sungai_mancing", "time": "day", "cast": ["bayu", "udin"], "acts": {"udin": "mancing"},
             "lines": [{"who": "bayu", "text": "Din, dapet?", "emo": "happy", "gesture": "phone_r", "dir": "santai"},
                       {"who": "udin", "text": "Belum, Bang.", "emo": "normal", "gesture": "idle", "dir": "kalem", "act": "mancing"}]}]}
        with tempfile.TemporaryDirectory() as td:
            mp = Path(td) / "m.py"
            P.build_module(ep, 1, roster, mp)
            src = mp.read_text()
            self.assertIn("'act': 'mancing'", src)
        self.assertTrue({"mobil_belakang", "mobil_dashboard", "mobil_depan"} <= set(P.CABIN_SETS))   # BT-56 adds more cabins

    def test_render_fishing_frame(self):
        import drama_yt as Y
        actors = {"udin": dict(x=600, gesture="idle", prop=None, expr="normal", act="mancing")}
        S = Y.compile_episode([dict(bg="danau_diamond", grade=None, music=None, actors=actors,
                                    beats=[("cam", "wide"), ("wait", 15.0)])])["scenes"][0]
        a = np.asarray(Y.render_scene(4.0, S)).astype(int)
        b = np.asarray(Y.render_scene(12.5, S)).astype(int)
        self.assertGreater(np.abs(a - b).mean(), 0.3)   # the rod/line/fish really move


class ProsodyTest(unittest.TestCase):
    def test_flat_vs_lively(self):
        with tempfile.TemporaryDirectory() as td:
            _tone(Path(td) / "flat.wav", [140, 141, 140, 141])
            _tone(Path(td) / "live.wav", [130, 190, 150, 220, 140, 180, 120])
            mf = PZ.prosody(*PRD._read_wav(Path(td) / "flat.wav"))
            ml = PZ.prosody(*PRD._read_wav(Path(td) / "live.wav"))
            self.assertGreater(ml["st_std"], mf["st_std"] + 1.0)
            self.assertGreaterEqual(PZ.robot_score(mf, "angry")[0], 0.7)
            self.assertLess(PZ.robot_score(ml, "angry")[0], 0.7)

    def test_review_voices_offline_flags_flat_and_missing(self):
        with tempfile.TemporaryDirectory() as td:
            G = FakeG(td)
            ep = {"scenes": [{"cast": ["bayu"], "lines": [
                {"who": "bayu", "text": "Halo semua!", "emo": "angry"},
                {"who": "bayu", "text": "Kok sepi?", "emo": "happy"},
                {"who": "bayu", "text": "Tidak ada.", "emo": "normal"}]}]}
            _tone(G.line_path("bayu", "Halo semua!"), [140, 141, 140, 141])
            _tone(G.line_path("bayu", "Kok sepi?"), [130, 190, 150, 220, 140, 180, 120])
            rep = PRD.review_voices(ep, td, G, {}, judge=False)
            self.assertEqual(rep["failing"], ["s0l0", "s0l2"])


class PlacesTest(unittest.TestCase):
    def test_places_registered_day_night(self):
        import drama_sets as D
        import drama_sets_extra  # noqa: F401
        import drama_sets_places2 as P2
        for n in list(P2.ALL):
            self.assertIn(n, D.SETS)
        for n in ("danau_diamond", "mall", "mobil_depan"):
            d, nn = D.plate(n, 0.25), D.plate(n, 0.25, night=True)
            self.assertGreater(np.abs(np.asarray(d).astype(int) - np.asarray(nn).astype(int)).mean(), 5)


if __name__ == "__main__":
    unittest.main()
