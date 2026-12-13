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
from tools import drama_score_policy as Score

HERE = Path(__file__).resolve().parent
SR = 44100


def scene(start, end, bg, text="", mood="", *, horror_audio=None, **more):
    return dict(kind="scene", t0=start, t1=end, bg=bg, music=None,
                sound_context={"mood": mood, "text": text, "horror_audio": horror_audio}, **more)


def example(ch):
    speech = [dict(t0=3.6, t1=5.1, room="dry", cid="test", off=False,
                   sm=(.09 * np.sin(2 * np.pi * 280 * np.arange(int(1.5 * SR)) / SR)).astype(np.float32))]
    if ch == "diamond":
        scenes = [scene(0, 7, "stasiun", "Pintu besi berderit.", "horor", horror_audio=True),
                  scene(7, 11, "ruang_tamu", "Panggilan misterius.", "spooky", horror_audio=True),
                  scene(11, 14, "ruang_tamu", "Sar, sudah makan?", "fun")]
        sfx = []
    else:
        scenes = [scene(0, 7, "rs_lorong", "Suara seretan", "spooky", horror_audio=True,
                        walks={"bayu": [(2, 2.8, 165, 500)]}),
                  scene(7, 10, "rs_lorong", "Hantu", "spooky",
                        fx=[{"kind": "ghost_glitch", "who": "suster_ngesot", "t0": 8.0}]),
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
        self.assertEqual(replace, {7.95})
        def missing(name, sr):
            if name == "sosok-muncul":
                raise OSError("sample unavailable")
            return P.render(name, sr)
        self.assertEqual(H.render_layers(e, n, SR, missing, lambda *_: None)[2], set())
        e["scenes"] = [scene(0, 14, "warung", "Mau berapa?", "fun")]
        self.assertEqual(H.plan(e)[0], [])

    def test_ordinary_adjacent_to_horror_does_not_inherit_tension(self):
        before = scene(0,6,"rs_lorong","Hantu? Aku panik ketinggalan bus!", "spooky",
                       runs={("bayu",1):2}, fx=[{"kind":"ghost_glitch","who":"bayu","t0":3}])
        horror = scene(6,12,"rumah_angker","Mereka melihat hantu.", "mystery",
                       fx=[{"kind":"ghost_glitch","who":"kunti","t0":6.15}])
        after = scene(12,18,"warung","Lomba lari: siapa yang takut?", "fun",
                      runs={("bayu",13):14}, fx=[{"kind":"ghost_glitch","who":"kunti","t0":13}])
        after2 = scene(18,24,"stasiun","Pintu besi berderit! Misteri hadiah!", "mystery")
        for ch in ("pararel", "diamond"):
            e = {**example(ch), "total":24, "scenes":[before,horror,after,after2], "speech":[], "sfx":[]}
            events,_ = H.plan(e)
            harsh = [x for x in events if x["role"] != "relief"]
            self.assertTrue(any(x["name"] == H.APPROVED_SCORE for x in harsh))
            self.assertTrue(all(6 <= x["t0"] < x["t1"] <= 12 for x in harsh))
            mix, _, _ = H.render_layers(e, 24*SR, SR, H.palette, lambda *_: None)
            self.assertEqual(float(np.max(np.abs(mix[:6*SR]))), 0)
            self.assertEqual(float(np.max(np.abs(mix[18*SR:]))), 0)
            self.assertGreater(float(np.max(np.abs(mix[6*SR:12*SR]))), .008)
            self.assertEqual(H.horror_fx_stop("ghost_reveal",5.9,e["scenes"]), 5.9)
            self.assertEqual(H.horror_fx_stop("scream_f",11.9,e["scenes"]), 12)
            self.assertEqual(H.horror_fx_stop("heartbeat",12.1,e["scenes"]), 12.1)
            self.assertIsNone(H.horror_fx_stop("run_steps",3.3,e["scenes"]))
        tagged = scene(0,7,"gang","Pintu gelap.", "mystery")
        tagged["sound_context"]["genre"] = "horror"
        self.assertTrue(H.horror_scene(tagged))
        self.assertFalse(H.horror_scene({**tagged, "kind":"card"}))
        self.assertFalse(H.horror_scene(scene(0,7,"gang","Cerita hantu lucu.", "spooky")))
        self.assertTrue(H.horror_scene(scene(0,7,"gang","Ada yang benar-benar mengikuti.", horror_audio=True)))
        horror["sound_context"]["horror_audio"] = False
        self.assertFalse(H.horror_scene(horror))

    def test_diegetic_suzuki_audio_stays_inside_action(self):
        def fake(start, stop, tr, mode):
            return dict(t0=start,t1=stop,track=tr,mode=mode)
        e = {"scenes": [
            scene(0,7,"angkot_dalam",actors={"suzuki":{}}),
            scene(7,14,"jalan",fx=[{"kind":"angkot_pass","t0":8,"t1":9}]),
            scene(14,21,"warung"),
        ], "cues":[fake(1,13,"dj_funkot_jedag","loop"),fake(2,7,"dj_horor_unknown","loop"),
                   fake(8,14,"dj_funkot_ugal","pass"),fake(9,12,"bgm_suzuki_01","pass"),
                   fake(16,19,"bgm_suzuki_01","loop")]}
        self.assertEqual([(x["track"],x["t0"],x["t1"]) for x in H.allowed_cues(e)],
                         [("dj_funkot_jedag",1,7),("dj_funkot_ugal",8,9)])

    def test_stronger_score_rotates_only_on_fitting_scenes(self):
        def horror(ch):
            e = example(ch)
            e["scenes"] = [
                scene(0, 7, "rs_lorong", "Ada bayangan hantu.", "spooky", horror_audio=True),
                scene(7, 14, "rumah_angker", "Hantu melangkah ke pintu.", "horror", horror_audio=True),
                scene(14, 22, "rs_bangsal", "Sosok mengejar.", "spooky", horror_audio=True),
                scene(22, 28, "warung", "Makan dulu.", "fun"),
            ]
            return e
        for ch in ("pararel", "diamond"):
            events = H.plan(horror(ch))[0]
            beds = [r for r in events if r["role"] == "underscore"]
            self.assertEqual(beds[0]["name"], H.APPROVED_SCORE)
            self.assertEqual(beds[1]["name"], H.SCORE_FEATURE[ch])
            self.assertEqual(len(beds), 3)
            choices = [r["name"] for r in beds[:3]]
            self.assertTrue(all(a != b for a,b in zip(choices, choices[1:])))
            self.assertTrue(all(r["t1"] <= 22 for r in beds))
        # Ambient command should not turn an everyday comedy scene into a horror beat.
        neutral = {**example("diamond"), "scenes": [scene(0,14,"warung","Eh, panik karena makanannya habis.","fun")]}
        self.assertFalse(any(r["role"] == "underscore" for r in H.plan(neutral)[0]))

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required for approved MP3")
    def test_approved_score_is_exact_primary_for_both_series(self):
        from hashlib import sha256
        self.assertEqual(sha256(H.APPROVED_MP3.read_bytes()).hexdigest(), H.APPROVED_SHA256)
        x = H.palette(H.APPROVED_SCORE, SR)
        self.assertAlmostEqual(len(x) / SR, 22.0, delta=.1)
        self.assertLess(np.abs(x[-100:]).max(), .005)
        for ch in ("pararel", "diamond"):
            e = example(ch)
            e["scenes"] = [
                scene(0, 7, "rs_lorong", "Ada suara misterius.", "tense"),
                scene(7, 14, "rs_lorong", "Hantu menoleh.", "horror",
                      fx=[{"kind": "ghost_glitch", "who": "suster_ngesot", "t0": 10.0}]),
                scene(14, 22, "rs_lorong", "Ada hantu lain.", "horror", horror_audio=True),
            ]
            beds = [ev for ev in H.plan(e)[0] if ev["role"] == "underscore"]
            self.assertEqual(len(beds), 2)
            self.assertEqual([ev["t0"] for ev in beds], [7,14])
            self.assertEqual(beds[0]["name"], H.APPROVED_SCORE)
            self.assertEqual(beds[1]["name"], H.SCORE_FEATURE[ch])
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "changed.mp3"
            fake.write_bytes(b"different sound")
            with patch.object(H, "APPROVED_MP3", fake):
                with self.assertRaisesRegex(RuntimeError, "bytes changed"):
                    H.palette(H.APPROVED_SCORE, SR)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required for approved MP3")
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

    def test_no_legacy_score_policy_is_bound_to_actual_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            full = w / "ep01.mp4"
            full.write_bytes(b"new render bytes")
            stamp = Score.stamp(full)
            self.assertTrue(Score.current(stamp, full))
            self.assertFalse(Score.current({}))
            self.assertFalse(Score.current({**stamp, "score_policy": "lorong-nada-gesek-no-legacy-v2"}, full))
            self.assertFalse(Score.current({**stamp, "score_policy": "previous"}, full))
            full.write_bytes(b"old music bytes from stale release asset")
            self.assertFalse(Score.current(stamp, full))
            self.assertFalse(Score.current(stamp, w / "missing.mp4"))

    def test_queue_excludes_stale_without_touching_live_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            directory = w / "meta"
            directory.mkdir()
            (w / "config.json").write_text(json.dumps({"episode_min_seconds": 300}))
            ledger = w / "published.json"
            previous = {"videos": [{"episode_id": "ep01"}]}
            ledger.write_text(json.dumps(previous))
            old = directory / "ep02.json"
            old.write_text(json.dumps({"duration_s": 340, "music": "bgm_mystery_05"}))
            names = {"ep02.mp4","ep02_marks.json","short_ep02.mp4"}
            sd = ast.parse((HERE / "tools" / "satpam_guard.py").read_text())
            sd.body = [node for node in sd.body if isinstance(node, ast.FunctionDef) and node.name == "reserve_counts"]
            import drama_voice_identity as VI
            env = dict(Path=Path, json=json, Score=Score, VI=VI, gh=lambda *a: json.dumps(
                {"assets": [{"name": n, "size": 1} for n in names]}))
            exec(compile(sd, "satpam_guard.py", "exec"), env)
            status = env["reserve_counts"]
            self.assertEqual(status("demo", ledger), (0, 0, 0, 5))
            fake = w / "ep02.mp4"
            fake.write_bytes(b"current")
            old.write_text(json.dumps({"duration_s": 340, **Score.stamp(fake)}))
            self.assertEqual(status("demo", ledger), (0, 0, 0, 5))
            proof = dict(voice_identity_policy=VI.POLICY, voice_contract_sha256=VI.contract_id(),
                         voice_takes_sha256="f"*64, voice_identity_lines=1)
            old.write_text(json.dumps({"duration_s": 340, **Score.stamp(fake), **proof}))
            self.assertEqual(status("demo", ledger), (1, 0, 0, 5))
            (w / "episodes").mkdir()
            (w / "episodes" / "ep02.json").touch()
            self.assertEqual(status("demo", ledger), (1, 0, 1, 5))
            (directory / "short_ep02.json").write_text(json.dumps(
                {**Score.stamp(fake), **proof, "source_episode":"ep02"}))
            self.assertEqual(status("demo", ledger), (1, 1, 0, 5))
            self.assertEqual(json.loads(ledger.read_text()), previous)
            pub = ast.parse((HERE / "drama_auto_publish.py").read_text())
            fs = {"ready_episode_ids", "base_episode_id", "publish_hold_path", "has_publish_hold",
                  "production_meta_current"}
            pub.body = [node for node in pub.body if isinstance(node, ast.FunctionDef) and node.name in fs]
            ex = dict(Path=Path, Score=Score, VI=VI, EN=SimpleNamespace(is_withdrawn=lambda _:False), json=json,
                      _REPLACED_SUFFIXES=("_fixed",))
            exec(compile(pub, "publisher.py", "exec"), ex)
            self.assertEqual(ex["ready_episode_ids"](directory, names, {"ep01"}), ["ep02"])
            old.write_text("{}")
            self.assertEqual(ex["ready_episode_ids"](directory, names, {"ep01"}), [])

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required for actual mixer")
    def test_legacy_stays_off_on_palette_failure(self):
        body = ast.parse((HERE / "drama_yt.py").read_text())
        names = {"build_audio", "fill_dead_air", "dead_air_runs"}
        body.body = [node for node in body.body
                     if isinstance(node, ast.FunctionDef) and node.name in names]
        def do_not_load(track):
            self.fail(f"Legacy track {track} leaked through on palette failure")
        def missing(*args, **kwargs):
            return None, None, set()
        ns = dict(SR=SR, wave=wave, np=np, DEAD_AIR_DB=-36.0, DEAD_AIR_MAX_S=2.5,
                  EARLY_QA={}, _run=lambda args: subprocess.run(args, check=True, capture_output=True),
                  log=lambda *_: None, V=None, make_sfx=lambda _: np.zeros(20, np.float32),
                  load_music=do_not_load,
                  FXX=SimpleNamespace(build_cue_layer=lambda cs,n,s,l:(np.zeros(n), np.zeros(n))))
        exec(compile(body, "drama_yt.py", "exec"), ns)
        from unittest.mock import patch
        for ch in ("pararel", "diamond"):
            with self.subTest(channel=ch), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(H, "render_layers", side_effect=missing):
                e = example(ch)
                for sc in e["scenes"]:
                    sc["music"] = "bgm_mystery_05"
                ns["build_audio"](e, Path(tmp) / "offline.wav")
                self.assertTrue((Path(tmp) / "offline.wav").is_file())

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
                  FXX=SimpleNamespace(build_cue_layer=lambda cs,n,s,l:(np.zeros(n), np.zeros(n))))
        # Hard assertion: old scene credits, card and fallback must not load the legacy tune.
        calls, layers, effects = [], [], []
        ns["log"] = layers.append
        def audio_effect(name):
            effects.append(name)
            return np.zeros(20, np.float32)
        ns["make_sfx"] = audio_effect
        def on_screen_only(name):
            calls.append(name)
            self.assertEqual(name, "bgm_suzuki_01")
            return np.zeros(SR, dtype=np.float32)
        ns["load_music"] = on_screen_only
        def cue_layer(cues, n, sr, loader):
            for cue in cues:
                loader(cue["track"])
            return np.zeros(n), np.zeros(n)
        ns["FXX"].build_cue_layer = cue_layer
        exec(compile(body, "drama_yt.py", "exec"), ns)
        for ch in ("pararel", "diamond"):
            with self.subTest(channel=ch), tempfile.TemporaryDirectory() as tmp:
                dest = Path(tmp) / "mix.wav"
                e = example(ch)
                e["scenes"].append(dict(kind="card", t0=13.8, t1=14, music="bgm_mystery_05"))
                for sc in e["scenes"]:
                    sc["music"] = "bgm_mystery_05"  # archived Ep17's bell-like background
                e["scenes"][-2].update(bg="angkot_dalam", actors={"suzuki": {}}, t1=13.8)
                e["cues"] = [dict(track="bgm_suzuki_01", t0=11, t1=14.0, mode="loop"),
                             dict(track="rs_horor_lorong", t0=10.2,t1=13,mode="loop"),
                             dict(track="chase_ngeri", t0=.2,t1=8,mode="loop")]
                layers.clear()
                effects.clear()
                e["sfx"].extend([(11.01,"heartbeat"),(11.1,"crickets"),(11.2,"run_steps"),(12.1,"scream_f")])
                ns["build_audio"](e, dest)
                self.assertNotIn("heartbeat", effects)
                self.assertNotIn("scream_f", effects)
                self.assertIn("crickets", effects)
                self.assertIn("run_steps", effects)
                self.assertTrue(any(f"{H.APPROVED_SCORE} underscore" in line for line in layers))
                self.assertEqual(calls[-1], "bgm_suzuki_01")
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
