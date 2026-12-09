#!/usr/bin/env python3
"""BT-40: swapped dialogue. A multi-line Gemini take whose split pieces do not match their own
lines must be discarded and those lines regenerated one per request; the produce-time check
must reject an archived wav that says another line."""
from __future__ import annotations

import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

import numpy as np

import drama_v3_tts as G

LINES = ["Udin kamu mau ikut ke gedung tua", "Mau asal dikasih cokelat tiga biji", "Oke deal kita berangkat sekarang"]
FREQ = {LINES[0]: 300.0, LINES[1]: 520.0, LINES[2]: 760.0}


def tone(f, dur=1.2):
    t = np.arange(int(G.SR_G * dur)) / G.SR_G
    return 0.4 * np.sin(2 * np.pi * f * t)


def fake_asr(x):
    """'Transcribe' by dominant frequency -> the line that tone stands for."""
    spec = np.abs(np.fft.rfft(x))
    f = np.argmax(spec) * G.SR_G / len(x)
    return min(FREQ, key=lambda k: abs(FREQ[k] - f))


class GateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = mock.patch.object(G, "CACHE", Path(self.tmp.name))
        self.cache.start()
        self.requests = []

    def tearDown(self):
        self.cache.stop()
        self.tmp.cleanup()

    def fake_tts(self, prompt, voice, out, keyvar=None, model=None):
        said = [l for l in LINES if l in prompt]
        self.requests.append(len(said))
        if len(said) > 1:      # Gemini batch take with lines 1 and 2 SWAPPED (the BT-40 bug)
            said = [said[1], said[0]] + said[2:]
        gap = np.zeros(int(G.SR_G * 1.0))
        x = np.concatenate([np.concatenate([gap, tone(FREQ[l])]) for l in said] + [gap])
        with wave.open(out, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(G.SR_G)
            w.writeframes((x * 32767).astype(np.int16).tobytes())
        return True

    def test_swapped_batch_is_discarded_and_regenerated_one_per_request(self):
        items = [(l, "ceria") for l in LINES]
        with mock.patch.object(G, "tts", self.fake_tts), mock.patch.object(G, "asr", fake_asr), \
             mock.patch.object(G, "align_split", side_effect=ValueError("no whisper")), \
             mock.patch.object(G, "delivery_ok", lambda d, x: True), mock.patch("time.sleep"):
            out = G.gen_lines("udin", "Alnilam", "persona", items, keyvars=("K",), log=lambda *a: None)
        self.assertEqual(self.requests[0], 3)                      # one batch request first
        self.assertTrue(all(n == 1 for n in self.requests[1:]))    # then one line per request
        self.assertEqual(len(self.requests), 4)
        for l in LINES:                                            # every archived wav says ITS line
            x = G._read(G.line_path("udin", l))
            self.assertEqual(fake_asr(x), l)
        self.assertEqual(sorted(st for _, st, _ in out), ["generated"] * 3)

    def test_split_mismatches_flags_swap(self):
        parts = [tone(FREQ[LINES[1]]), tone(FREQ[LINES[0]]), tone(FREQ[LINES[2]])]
        with mock.patch.object(G, "asr", fake_asr):
            self.assertEqual(G.split_mismatches(parts, LINES), [0, 1])
            self.assertEqual(G.split_mismatches([tone(FREQ[l]) for l in LINES], LINES), [])

    def test_verify_line_rejects_other_lines_audio(self):
        with mock.patch.object(G, "asr", fake_asr):
            ok, _, why = G.verify_line(tone(FREQ[LINES[1]]), LINES[0], LINES)
            self.assertFalse(ok)
            self.assertIn("another line", why)
            ok, sc, _ = G.verify_line(tone(FREQ[LINES[0]]), LINES[0], LINES)
            self.assertTrue(ok)
            self.assertGreaterEqual(sc, 0.99)


class ProduceCheckTest(unittest.TestCase):
    def test_asr_check_deletes_swapped_archive(self):
        import drama_auto_produce as P
        with tempfile.TemporaryDirectory() as raw, mock.patch.object(G, "CACHE", Path(raw) / "c"), \
                mock.patch.object(G, "asr", fake_asr):
            G.CACHE.mkdir()
            dest = Path(raw) / "ep99"
            dest.mkdir()
            G._write(G.line_path("bayu", LINES[0]), tone(FREQ[LINES[2]]))   # swapped take
            G._write(G.line_path("bayu", LINES[2]), tone(FREQ[LINES[2]]))   # good take
            by = {"bayu": [(LINES[0], ""), (LINES[2], "")]}
            rej = P.asr_check("ep99", by, dest, G, log=lambda *a: None)
            self.assertEqual([r[1] for r in rej], [LINES[0]])
            self.assertFalse(G.line_path("bayu", LINES[0]).exists())
            self.assertTrue(G.line_path("bayu", LINES[2]).exists())
            self.assertTrue((dest / "asr_verified.json").exists())


if __name__ == "__main__":
    unittest.main()
