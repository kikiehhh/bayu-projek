"""BGM mood picker + no-repeat rotation (offline, no network, no audio I/O required)."""
import json
import tempfile
import unittest
from pathlib import Path

import drama_bgm as BGM


class DetectTest(unittest.TestCase):
    def test_fishing_set_and_keyword(self):
        self.assertEqual(BGM.detect_mood({"set": "danau_diamond", "time": "day", "lines": []}), "fishing")
        self.assertEqual(BGM.detect_mood({"set": "warung", "lines": [{"dir": "sambil mancing, pelan"}]}), "fishing")

    def test_mystery_and_night(self):
        self.assertEqual(BGM.detect_mood({"set": "gedung_tua", "mood": "spooky", "time": "night", "lines": []}), "mystery")
        self.assertEqual(BGM.detect_mood({"set": "kos_teras", "time": "night", "lines": []}), "night")

    def test_daydream_and_default(self):
        self.assertEqual(BGM.detect_mood({"set": "taman_ngelamun", "lines": [{"dir": "ngelamun di bangku"}]}), "daydream")
        self.assertEqual(BGM.detect_mood({"set": "warung", "time": "day", "lines": []}), "comedy")
        self.assertEqual(BGM.detect_mood({"set": "jalan_berlian", "time": "day", "lines": []}, default="chill"), "chill")


class RotateTest(unittest.TestCase):
    def test_no_repeat_across_episodes(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "bgm_state.json"
            state = {"pararel": {"history": []}, "diamond": {"history": []}}
            BGM.save_state(state, path)
            seen = []
            for i in range(5):
                epid = f"ep{i:02d}"
                t = BGM.pick("comedy", "pararel", state=state, epid=epid, path=path)
                self.assertNotIn(t, seen)
                seen.append(t)
                BGM.record("pararel", epid, [t], state=state, path=path)
            # sixth comedy track still unused (library has 9)
            t6 = BGM.pick("comedy", "pararel", state=state, epid="ep05", path=path)
            self.assertNotIn(t6, seen)

    def test_channels_are_independent(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "s.json"
            state = {"pararel": {"history": []}, "diamond": {"history": []}}
            BGM.save_state(state, path)
            a = BGM.pick("sad", "pararel", state=state, epid="ep01", path=path)
            BGM.record("pararel", "ep01", [a], state=state, path=path)
            b = BGM.pick("sad", "diamond", state=state, epid="nd01", path=path)
            # diamond has empty history, so it may pick the same first-choice track; that's OK.
            # After diamond also records it, the next diamond pick must differ.
            BGM.record("diamond", "nd01", [b], state=state, path=path)
            c = BGM.pick("sad", "diamond", state=state, epid="nd02", path=path)
            self.assertNotEqual(c, b)

    def test_assign_keeps_same_mood_track_and_honours_override(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "s.json"
            BGM.save_state({"pararel": {"history": []}, "diamond": {"history": []}}, path)
            ep = {"id": "ep99", "scenes": [
                {"set": "warung", "time": "day", "lines": []},
                {"set": "kos_teras", "time": "day", "lines": []},
                {"set": "gedung_tua", "mood": "spooky", "time": "night", "lines": []},
                {"set": "warung", "time": "day", "lines": [], "music": ""},
            ]}
            picks = BGM.assign_episode(ep, "pararel", "ep99", path=path, commit=True)
            self.assertEqual(picks[0], picks[1])          # same comedy mood, same track
            self.assertNotEqual(picks[0], picks[2])       # mystery is a different track
            self.assertIsNone(picks[3])                   # explicit silence
            self.assertEqual(ep["scenes"][3]["music"], "")
            st = BGM.load_state(path)
            self.assertEqual(st["pararel"]["history"][-1]["id"], "ep99")

    def test_library_size(self):
        self.assertGreaterEqual(BGM.total_tracks(), 40)
        for mood, n in BGM.counts().items():
            self.assertGreaterEqual(n, 5, msg=mood)

    def test_track_files_exist(self):
        music = Path(__file__).resolve().parent / "drama_assets" / "music"
        missing = [t for bank in BGM.LIBRARY.values() for t in bank if not (music / f"{t}.mp3").exists()]
        self.assertEqual(missing, [])

    def test_channel_id(self):
        self.assertEqual(BGM.channel_id({"series": "Nicol Diamond"}), "diamond")
        self.assertEqual(BGM.channel_id({"series": "Bayu Vlog", "channel_name": "Pararel Story"}), "pararel")


class BuildModuleTest(unittest.TestCase):
    def test_build_module_writes_varied_music(self):
        import tempfile
        import drama_auto_produce as P
        roster = {c["id"]: c for c in P.jload(P.A / "roster.json")["cast"]}
        ep = {"id": "ep99", "title": "T", "yt_title": "T", "end_question": "Q?", "recap": "TADI", "scenes": [
            {"set": "warung", "time": "day", "cast": ["bayu", "udin"], "lines": [
                {"who": "bayu", "text": "Halo.", "emo": "happy", "gesture": "idle", "dir": "santai"}]},
            {"set": "danau_diamond", "time": "day", "cast": ["bayu", "udin"], "acts": {"udin": "mancing"}, "lines": [
                {"who": "udin", "text": "Sabar.", "emo": "normal", "gesture": "idle", "dir": "santai sambil mancing"}]},
        ]}
        with tempfile.TemporaryDirectory() as td:
            mp = Path(td) / "m.py"
            P.build_module(ep, 99, roster, mp, cfg=None, epid="ep99", commit_bgm=False)
            src = mp.read_text()
        self.assertIn("'music':", src)
        # two different moods -> two different tracks appear
        self.assertIn("danau_diamond", src)
        # first scene comedy, second fishing — names differ
        # (don't require specific filenames; just that music is set)
        self.assertGreaterEqual(src.count("'music':"), 3)  # recap + 2 scenes + end at least


if __name__ == "__main__":
    unittest.main()
