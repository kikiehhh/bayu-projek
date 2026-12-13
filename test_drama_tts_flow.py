"""Synthesis-only speech-flow regressions (no Gemini credentials or network needed)."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import drama_v3_tts as tts


class DialogueFlowTests(unittest.TestCase):
    def test_name_is_spoken_without_punctuation_but_source_stays_two_words(self):
        for text in ("Ada suster ngesot!", "Ada suster... ngesot!", "Ada suster\nngesot!"):
            with self.subTest(text=text):
                self.assertEqual(tts.spoken_text(text), "Ada susterngesot!")
                self.assertIn("ngesot", text)
        self.assertEqual(tts.spoken_text("Iya, Din… tunggu!"), "Iya, Din… tunggu!")
        self.assertEqual(tts.sim("Ada susterngesot!", "Ada suster ngesot!"), 1.0)

    def test_old_unaffected_lines_keep_their_cache_keys(self):
        good = "Jangan ke sana, Din."
        old = hashlib.sha1(f"g1|bayu|{good}".encode()).hexdigest()[:16]
        self.assertEqual(tts.line_key("bayu", good), old)
        special = "Ada suster ngesot!"
        blocked_old = hashlib.sha1(f"g1|bayu|{special}".encode()).hexdigest()[:16]
        self.assertNotEqual(tts.line_key("bayu", special), blocked_old)

    def test_batch_prompt_preserves_other_punctuation_and_has_no_internal_name_pause(self):
        script = [("Ada suster... ngesot!", "panik"), ("Bal, jangan jawab.", "serius")]
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(tts, "CACHE", Path(tmp)), \
                patch.object(tts, "tts_rotate", return_value=False) as provider, \
                patch.object(tts, "edge_enabled", return_value=False):
            tts.gen_lines("bayu", "Puck", "suara Bayu", script, log=lambda *_: None)
        self.assertEqual(provider.call_count, 1)
        self.assertIn("Ada susterngesot!\nBal, jangan jawab.", provider.call_args.args[0])
        self.assertEqual(script[0][0], "Ada suster... ngesot!")

    def test_word_timestamps_use_only_the_protected_boundary(self):
        def w(word, start, end):
            return SimpleNamespace(word=word, start=start, end=end)
        words = [w("Ada", 0.0, 0.3), w("suster", 0.8, 1.0),
                 w("ngesot!", 1.45, 1.72), w("lalu", 2.0, 2.2)]
        with patch.object(tts, "_to16", return_value=[]), patch.object(tts, "_whisper") as model:
            model.return_value.transcribe.return_value = ([SimpleNamespace(words=words)], None)
            self.assertAlmostEqual(tts.protected_pause_seconds([]), 0.45)
            words[2].start = 1.10
            self.assertAlmostEqual(tts.protected_pause_seconds([]), 0.10)
            words[1:3] = [w("susterngesot!", 0.8, 1.72)]
            self.assertEqual(tts.protected_pause_seconds([]), 0.0)


if __name__ == "__main__":
    unittest.main()
