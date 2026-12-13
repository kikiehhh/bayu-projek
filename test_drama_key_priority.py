import ast
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import drama_keys as K

HERE = Path(__file__).resolve().parent
POOL = {"GEMINI_API_KEY_2": "opaque-A", "GEMINI_API_KEY_3": "opaque-B",
        "GEMINI_API_KEY_7": "opaque-C", "GEMINI_API_KEY_8": "opaque-D",
        "GEMINI_API_KEY_9": "opaque-A", "GEMINI_API_KEY_10": "  ",
        "DRAMA_KEY_POOL": " GEMINI_API_KEY_3,GEMINI_API_KEY_2 "}


class KeyPriorityTests(unittest.TestCase):
    def test_primary_precedes_only_for_urgent(self):
        for priority, names in [
            ("urgent", [3, 2, 7, 8]), ("background", [7, 8, 3, 2]), ("", [3, 2, 7, 8]),
        ]:
            with patch.dict(os.environ, {**POOL, "DRAMA_GEMINI_PRIORITY": priority}, clear=True):
                self.assertEqual(K.gemini_key_names(), [f"GEMINI_API_KEY_{i}" for i in names])

    def test_background_keeps_primary_fallback_but_not_disabled_or_same_secret(self):
        with patch.dict(os.environ, {**POOL, "DRAMA_GEMINI_PRIORITY": "background"}, clear=True):
            self.assertEqual(K.gemini_key_names(preferred=["GEMINI_API_KEY_2"], disabled=["GEMINI_API_KEY_8"]),
                             ["GEMINI_API_KEY_3", "GEMINI_API_KEY_7", "GEMINI_API_KEY_2"])
            self.assertNotIn("GEMINI_API_KEY_9", K.gemini_key_names(disabled=["GEMINI_API_KEY_2"]))
        with patch.dict(os.environ, {"GEMINI_API_KEY_2":"only", "DRAMA_KEY_POOL":"GEMINI_API_KEY_2",
                                     "DRAMA_GEMINI_PRIORITY":"background"}, clear=True):
            self.assertEqual(K.gemini_key_names(), ["GEMINI_API_KEY_2"])

    def test_cooldown_resolves_historical_alias_without_persisting_values(self):
        with patch.dict(os.environ, {**POOL, "DRAMA_GEMINI_PRIORITY": "background"}, clear=True):
            with patch.object(K, "_load", return_value={"model|GEMINI_API_KEY_9": 200, "other|GEMINI_API_KEY_8": 5}):
                pairs = K.cooled_pairs(now=100)
        self.assertEqual(pairs, {("model", "GEMINI_API_KEY_9"), ("model", "GEMINI_API_KEY_2")})

    def test_voice_qa_retry_rotates_inside_tiers_only(self):
        with patch.dict(os.environ, {**POOL, "DRAMA_GEMINI_PRIORITY": "background"}, clear=True):
            ordered = K.gemini_key_names()
            self.assertEqual(K.rotate_key_names(ordered, 1), ("GEMINI_API_KEY_8", "GEMINI_API_KEY_7",
                                                              "GEMINI_API_KEY_2", "GEMINI_API_KEY_3"))

    def test_actual_tts_rotation_walks_ordered_distinct_keys_with_locked_model(self):
        source = ast.parse((HERE / "drama_v3_tts.py").read_text())
        source.body = [n for n in source.body if isinstance(n, ast.FunctionDef) and n.name == "tts_rotate"]
        # Supply only a simulated remote edge; run the production TTS rotation function.
        ns = {"_COOLDOWNS_LOADED": [True], "DEAD_KEYS": set(), "DEAD_PAIRS": set(),
              "DEAD_MODELS": set(), "LAST_HTTP": 429, "LAST_DELAY": 8,
              "_refresh_dead_keys": lambda *a: None, "time": __import__("time")}
        attempted = []
        def tts(prompt, voice, output, *, model, keyvar):
            attempted.append((model, keyvar))
            return keyvar == "GEMINI_API_KEY_3"
        ns["tts"] = tts
        exec(compile(source, "drama_v3_tts.py", "exec"), ns)
        with patch.dict(os.environ, {**POOL, "DRAMA_GEMINI_PRIORITY": "background"}, clear=True):
            self.assertTrue(ns["tts_rotate"]("test", "locked", "unused", K.gemini_key_names(),
                                             log=lambda *_: None, _sleep=lambda _: None, locked_model="same-model"))
        self.assertEqual(attempted, [("same-model", f"GEMINI_API_KEY_{i}") for i in [7,8,3]])
