"""No-network checks for scene-aware sound and the production audio entry point."""
import ast
import json
import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import drama_horror_palette as P
import drama_soundscape as H

HERE = Path(__file__).resolve().parent
SR = 44100


def scene(start, end, bg, text="", mood="", **more):
    return dict(kind="scene", t0=start, t1=end, bg=bg, music=None,
                sound_context={"mood": mood, "text": text}, **more)


def example(ch):
    speech = [dict(t0=3.6, t1=5.1, room="dry", cid="test", off=False,
                   sm=(.09 * np.sin(2 * np.pi * 280 * np.arange(int(1.5 * SR)) / SR)).astype(np.float32))]
    if ch == "diamond":
        scenes = [scene(0, 7, "stasiun", "Pintu besi berderit.", "tense"),
                  scene(7, 11, "ruang_tamu", "Panggilan misterius.", "mystery"),
                  scene(11, 14, "ruang_tamu", "Sar, sudah makan?", "fun")]
        sfx = []
    else:
        scenes = [scene(0, 7, "rs_lorong", "Suara seretan", "spooky",
                        walks={"bayu": [(2, 2.8, 165, 500)]}),
                  scene(7, 10, "rs_lorong", "Hantu", "spooky",
                        fx=[{"kind": "ghost_glitch", "t0": 8.0}]),
                  scene(10, 14, "warung", "Mau makan?", "fun")]
        sfx = [(7.95, "ghost_reveal"), (8.95, "ghost_reveal")]
    return dict(ambient_channel=ch, speech=speech, scenes=scenes, sfx=sfx, cues=[], total=14)


class SoundscapeTests(unittest.TestCase):
    def test_all_assets_are_stereo_safe(self):
        for k in P.PALETTE:
            x = P.render(k, 48000)
            self.assertEqual(x.shape[1], 2)
            self.assertTrue(np.isfinite(x).all())
            self.assertLessEqual(float(np.max(np.abs(x))), 0.317)
            self.assertGreater(float(np.sqrt(np.mean((x[:,0] - x[:,1]) ** 2))), .0001)

    def test_scene_cues_differ_and_do_not_repeat_reveals(self):
        bayu = H.plan(example("pararel"))[0]
        nicol = H.plan(example("diamond"))[0]
        names = lambda a: [e["name"] for e in a]
        self.assertIn("seretan-jauh", names(bayu))
        self.assertIn("langkah-semen", names(bayu))
        self.assertEqual(names(bayu).count("sosok-muncul"), 1)
        self.assertIn("napas-dinding-loop", names(nicol))
        self.assertIn("pintu-besi", names(nicol))
        self.assertIn("tegang-naik", names(nicol))
        self.assertNotIn("sosok-muncul", names(nicol))
        self.assertIn("reda-komedi", names(bayu))
        self.assertIn("reda-komedi", names(nicol))

    def test_dialogue_time_ducking_and_legacy_reveal_fallback(self):
        e = example("pararel")
        n = 15 * SR
        x, score, replace = H.render_layers(e, n, SR, P.render, lambda *_: None)
        no_speech, _, _ = H.render_layers({**e, "speech": []}, n, SR, P.render, lambda *_: None)
        span = slice(round(3.9 * SR), round(4.9 * SR))
        self.assertLess(np.linalg.norm(x[span]), .19 * np.linalg.norm(no_speech[span]))
        self.assertLess(score[int(7.6 * SR)], .35)
        self.assertEqual(replace, {7.95, 8.95})
        def missing(name, sr):
            if name == "sosok-muncul":
                raise OSError("sample unavailable")
            return P.render(name, sr)
        self.assertEqual(H.render_layers(e, n, SR, missing, lambda *_: None)[2], set())
        e["scenes"] = [scene(0, 14, "warung", "Mau berapa?", "fun")]
        self.assertEqual(H.plan(e)[0], [])

    def test_stronger_score_rotates_only_on_fitting_scenes(self):
        def horror(ch):
            e = example(ch)
            e["scenes"] = [
                scene(0, 7, "rs_lorong", "Ada bayangan hantu.", "spooky"),
                scene(7, 14, "rumah_angker", "Hantu melangkah ke pintu.", "horror"),
                scene(14, 22, "rs_bangsal", "Sosok mengejar.", "spooky"),
                scene(22, 28, "warung", "Makan dulu.", "fun"),
            ]
            return e
        for ch in ("pararel", "diamond"):
            events = H.plan(horror(ch))[0]
            beds = [r for r in events if r["role"] == "underscore"]
            self.assertEqual(beds[0]["name"], H.SCORE_FEATURE[ch])
            self.assertEqual(len(beds), 3)
            choices = [r["name"] for r in beds[:3]]
            self.assertTrue(all(a != b for a,b in zip(choices, choices[1:])))
            self.assertTrue(all(r["t1"] <= 22 for r in beds))
        # Ambient command should not turn an everyday comedy scene into a horror beat.
        neutral = {**example("diamond"), "scenes": [scene(0,14,"warung","Eh, panik karena makanannya habis.","fun")]}
        self.assertFalse(any(r["role"] == "underscore" for r in H.plan(neutral)[0]))

    def test_new_original_tracks_render_and_survive_voice_ducking(self):
        for k in H.SCORE_NAMES:
            x = H.palette(k, 48000)
            self.assertTrue(np.isfinite(x).all())
            self.assertEqual(x.shape[1], 2)
            self.assertGreater(float(np.max(np.abs(x))), .014)
            self.assertLessEqual(float(np.max(np.abs(x))), .60)
            self.assertGreater(float(np.sqrt(np.mean((x[:,0] - x[:,1]) ** 2))), .0001)
        # Check only added underscore, relative to the same timeline with the original mix intact.
        e = example("pararel")
        normal = H.render_layers(e, 15*SR, SR, H.palette, lambda *_: None)[0]
        def legacy(k, sr):
            if k in H.SCORE_NAMES:
                raise KeyError(k)
            return P.render(k, sr)
        main = H.render_layers(e, 15*SR, SR, legacy, lambda *_: None)[0]
        delta = normal - main
        speech = np.linalg.norm(delta[4*SR:5*SR])
        room = np.linalg.norm(delta[int(2.5*SR):int(3.5*SR)])
        self.assertGreater(room, .02)
        self.assertLess(speech, .24*room)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required for actual mixer")
    def test_render_entry_point_output(self):
        # Use the exact build_audio function and FFmpeg processing from drama_yt, while
        # bypassing visual/UI imports and substituting only an empty legacy DJ-cue lane.
        body = ast.parse((HERE / "drama_yt.py").read_text())
        names = {"build_audio", "fill_dead_air", "dead_air_runs"}
        body.body = [node for node in body.body
                     if isinstance(node, ast.FunctionDef) and node.name in names]
        ns = dict(SR=SR, wave=wave, np=np, DEAD_AIR_DB=-36.0, DEAD_AIR_MAX_S=2.5,
                  EARLY_QA={}, _run=lambda args: subprocess.run(args, check=True, capture_output=True),
                  log=lambda *_: None, V=None, make_sfx=lambda _: np.zeros(20, np.float32),
                  load_music=lambda _: np.zeros(SR, dtype=np.float32),
                  FXX=SimpleNamespace(build_cue_layer=lambda cs,n,s,l:(np.zeros(n), np.zeros(n))))
        exec(compile(body, "drama_yt.py", "exec"), ns)
        for ch in ("pararel", "diamond"):
            with self.subTest(channel=ch), tempfile.TemporaryDirectory() as tmp:
                dest = Path(tmp) / "mix.wav"
                ns["build_audio"](example(ch), dest)
                with wave.open(str(dest)) as f:
                    self.assertEqual(f.getnchannels(), 2)
                    x = np.frombuffer(f.readframes(f.getnframes()), np.int16).reshape(-1, 2) / 32768
                self.assertLess(float(np.max(np.abs(x))), .86)
                self.assertGreater(float(np.max(np.abs(x))), .08)
                self.assertGreater(float(np.sqrt(np.mean((x[:,0] - x[:,1]) ** 2))), .0001)
                # At the known voice frequency, speech should clearly dominate simultaneous residue.
                speech = x[4*SR:5*SR].mean(axis=1)
                t = np.arange(len(speech)) / SR
                i = np.sin(2 * np.pi * 280 * t)
                q = np.cos(2 * np.pi * 280 * t)
                voice = i * np.dot(speech, i) / np.dot(i, i) + q * np.dot(speech, q) / np.dot(q, q)
                self.assertGreater(np.linalg.norm(voice), 4 * np.linalg.norm(speech - voice))


if __name__ == "__main__":
    unittest.main()
