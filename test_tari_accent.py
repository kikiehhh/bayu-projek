import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import drama_v3_tts as TTS
import drama_voice_identity as Voice


class TariAccentTests(TestCase):
    def test_real_locked_tts_entry_keeps_timbre_and_requests_sunda_only_for_tari(self):
        for actor in ("tari", "udin"):
            base = Voice.REGISTRY["voices"][actor]
            with TemporaryDirectory() as d, patch.object(TTS, "CACHE", Path(d)):
                with patch.object(TTS, "tts_rotate", return_value=False) as api:
                    TTS.gen_lines(actor, base["voice"], base["voice_style"], [("Kopi sudah siap, ya.", "ramah")],
                                  log=lambda *_: None, identity_lock=True)
                prompt, used_voice, _ = api.call_args.args[:3]
                self.assertEqual(api.call_args.kwargs["locked_model"], Voice.MODEL)
                self.assertEqual(used_voice, base["voice"])
                if actor == "tari":
                    self.assertEqual(used_voice, "Sulafat")
                    self.assertIn("logat Sunda ringan", prompt)
                    self.assertNotIn(base["voice_style"], prompt)
                else:
                    self.assertIn(base["voice_style"], prompt)

    def test_existing_tari_take_is_not_sunda_proof_but_other_voices_stay_identical(self):
        for actor in ("tari", "udin"):
            base = Voice.REGISTRY["voices"][actor]
            expected = Voice.identity(actor, base["voice"], base["voice_style"], "Dua, ya.", "normal")
            old = {**expected, "style_sha256": hashlib.sha256(base["voice_style"].encode()).hexdigest()}
            with TemporaryDirectory() as d:
                wav = Path(d)/"line.wav"
                wav.write_bytes(b"hypothetical older audio")
                Voice.bind(wav, old)
                self.assertEqual(Voice.matches(wav, expected), actor != "tari")
        self.assertEqual(Voice.contract_id(), "9a21f0a0fcb190942d7fa390c995dbbd522ff87eca6627def096977a11954049")
        base = Voice.REGISTRY["voices"]["tari"]
        with self.assertRaises(ValueError):
            Voice.identity("tari", "Alnilam", base["voice_style"], "Dua, ya.", "normal")
