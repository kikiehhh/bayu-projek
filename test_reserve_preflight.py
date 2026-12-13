import json
import sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
import hashlib

import bayu_review_drive as review


class ReservePreflightTests(TestCase):
    def test_dry_run_does_not_change_script_and_preserves_main_qa(self):
        cfg = {}
        roster = {"bayu": {"name": "Bayu"}}
        ep = {"scenes": [
            {"set": "kost_depan", "lines":[{"who": "bayu", "text":"Halo semua."}]},
            {"set": "warung", "lines":[{"who": "bayu", "text":"Sini dulu."}]},
        ]}
        before = deepcopy(ep)
        self.assertEqual(review.check_reserve_script("ep19", ep, roster, cfg), [])
        self.assertEqual(ep, before)

    def test_invalid_script_in_actual_private_entry_stops_before_tts(self):
        with TemporaryDirectory() as d:
            work = Path(d)
            score_master = work / "score"
            score_master.write_bytes(b"fixture")
            script = work / "ep19.json"
            script.write_text(json.dumps({"scenes":[{"lines":[{"who":c,"text":"Halo"} for c in ["bayu","udin","suzuki","dewi"]]}]}))
            produce = SimpleNamespace(A=work, OUT=work / "absent", jload=lambda _p, *fallback: fallback[0] if fallback else {"cast": []},
                                      voices_stage=Mock(), finish_episode=Mock())
            sound = SimpleNamespace(APPROVED_MP3=score_master, APPROVED_SHA256=hashlib.sha256(b"fixture").hexdigest())
            with patch.dict(sys.modules, {"drama_auto_produce": produce, "drama_soundscape": sound}):
                with self.assertRaisesRegex(review.ReserveScriptHold, "before TTS"):
                    review.produce_review_pair("ep19", {}, script)
            self.assertFalse(produce.voices_stage.called)
            self.assertFalse(produce.finish_episode.called)

    def test_valid_script_still_needs_authentic_voices(self):
        with TemporaryDirectory() as d:
            work = Path(d)
            score_master = work / "score"
            score_master.write_bytes(b"fixture")
            script = work / "ep19.json"
            script.write_text(json.dumps({"scenes":[{"set":"kost_depan","lines":[{"who":"bayu","text":"Halo semua."}]}]}))
            produce = SimpleNamespace(A=work, OUT=work / "absent", jload=lambda _p, *fallback: fallback[0] if fallback else {"cast": [{"id":"bayu","name":"Bayu"}]},
                                      voices_stage=Mock(return_value=(1, 0, 1)), finish_episode=Mock())
            sound = SimpleNamespace(APPROVED_MP3=score_master, APPROVED_SHA256=hashlib.sha256(b"fixture").hexdigest())
            with patch.dict(sys.modules, {"drama_auto_produce": produce, "drama_soundscape": sound}):
                with self.assertRaisesRegex(RuntimeError, "Authentic voice"):
                    review.produce_review_pair("ep19", {}, script)
            self.assertTrue(produce.voices_stage.called)
            self.assertFalse(produce.finish_episode.called)
