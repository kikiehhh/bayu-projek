#!/usr/bin/env python3
"""t790u: vision reviewer gate — sampling, cache, auto-fix, defer/block. No live API in CI."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import drama_auto_review as RV
import drama_satpam as SP


def _tiny_mp4(path: Path, seconds=2.0):
    # 2 solid-color seconds, no audio needed for sampling
    import subprocess
    subprocess.check_call([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=red:s=320x180:d={seconds}",
        "-pix_fmt", "yuv420p", str(path),
    ])


class SceneWindowTest(unittest.TestCase):
    def test_windows_use_marks(self):
        ep = {"scenes": [
            {"set": "jalan_angkot", "lines": [{"who": "bayu", "text": "A"}, {"who": "suzuki", "text": "B"}]},
            {"set": "angkot_dalam", "lines": [{"who": "suzuki", "text": "ENGKOK MAU NGEDRIFT!"}]},
        ]}
        marks = {"total": 14.0, "lines": [
            {"t0": 0.4, "t1": 4.0, "cid": "bayu", "text": "A"},
            {"t0": 4.2, "t1": 6.0, "cid": "suzuki", "text": "B"},
            {"t0": 10.5, "t1": 12.7, "cid": "suzuki", "text": "ENGKOK MAU NGEDRIFT!"},
        ]}
        w = RV.scene_windows(ep, marks, 14.0)
        self.assertEqual(len(w), 2)
        self.assertAlmostEqual(w[0][1], 0.4)
        self.assertAlmostEqual(w[0][2], 10.5)  # stretches to next scene (includes post-line boarding)
        self.assertAlmostEqual(w[1][1], 10.5)
        self.assertAlmostEqual(w[1][2], 14.0)


        self.assertAlmostEqual(w[0][4], 6.0)  # dialogue core before stretch
        self.assertAlmostEqual(w[1][4], 12.7)

    def test_sample_times_weights_core(self):
        ts = RV.sample_times(10.47, 14.88, 4, core_end=12.71)
        self.assertEqual(len(ts), 4)
        # three samples in/near the spoken drift, one coda after
        self.assertLess(ts[2], 13.4)
        self.assertGreater(ts[-1], 14.0)
    def test_sample_times_inside_window(self):
        ts = RV.sample_times(10.0, 14.0, 4)
        self.assertEqual(len(ts), 4)
        self.assertGreater(ts[0], 10.0)
        self.assertLess(ts[-1], 14.0)


class ContactSheetAndGateTest(unittest.TestCase):
    def test_contact_sheet_and_cached_review(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            mp4 = tmp / "t.mp4"
            _tiny_mp4(mp4, 2.0)
            sheet = tmp / "s.jpg"
            self.assertTrue(RV.contact_sheet(mp4, [0.3, 1.0, 1.6], sheet))
            self.assertGreater(sheet.stat().st_size, 500)

            ep = {"scenes": [{"set": "lab", "lines": [{"who": "bayu", "text": "Halo"}]}]}
            marks = {"total": 2.0, "lines": [{"t0": 0.2, "t1": 1.8, "cid": "bayu", "text": "Halo"}]}
            fake = {"ok": True, "issues": []}
            with mock.patch.object(RV, "CACHE", tmp / "cache"), \
                 mock.patch.object(RV, "_vision_once", return_value=json.dumps(fake)) as vis:
                r1 = RV.review_episode("ep_test", mp4, ep, marks, {"review_enabled": True}, {"bayu": "Bayu"})
                r2 = RV.review_episode("ep_test", mp4, ep, marks, {"review_enabled": True}, {"bayu": "Bayu"})
            self.assertEqual(r1["status"], "ok")
            self.assertEqual(r1["calls"], 1)
            self.assertEqual(r2["cached"], 1)
            self.assertEqual(vis.call_count, 1)

    def test_block_and_auto_fix_drift(self):
        ep = {"scenes": [{"set": "angkot_dalam", "cast": ["suzuki"], "drive": ["suzuki"],
                          "lines": [{"who": "suzuki", "text": "PEGANGAN, CONG! ENGKOK MAU NGEDRIFT!", "emo": "happy"}]}]}
        report = {"scenes": [{"si": 0, "issues": [
            {"severity": "block", "kind": "action_mismatch", "fix": "add_fx:angkot_drift",
             "detail": "says ngedrift but no lean/skid"}]}]}
        fixes = RV.apply_review_fixes(ep, report, {"suzuki": "Mas Suzuki"})
        self.assertTrue(any("angkot_drift" in f or "drift" in f.lower() for f in fixes)
                        or any(x.get("kind") == "angkot_drift"
                               for x in (ep["scenes"][0]["lines"][0].get("before") or [])))
        self.assertFalse(any("drift" in p for p in SP.check_script(ep, {"suzuki": "Mas Suzuki"})))

    def test_defer_when_api_down(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            mp4 = tmp / "t.mp4"
            _tiny_mp4(mp4, 1.0)
            ep = {"scenes": [{"set": "lab", "lines": [{"who": "bayu", "text": "Hai"}]}]}
            marks = {"total": 1.0, "lines": [{"t0": 0.1, "t1": 0.8, "cid": "bayu", "text": "Hai"}]}
            with mock.patch.object(RV, "CACHE", tmp / "cache"), \
                 mock.patch.object(RV, "_vision_once", side_effect=RuntimeError("HTTP 503")):
                r = RV.review_episode("ep_x", mp4, ep, marks, {"review_enabled": True}, {})
                self.assertEqual(r["status"], "deferred")
                self.assertRaises(RV.ReviewDeferred,
                                  RV.gate_after_satpam, "ep_x", mp4, ep, None, {"review_enabled": True},
                                  allow_fix=False)


    def test_soften_staged_drift_and_figurative(self):
        sc_drift = {"set": "angkot_dalam", "drive": ["suzuki"],
                    "lines": [{"who": "suzuki", "text": "ENGKOK MAU NGEDRIFT!",
                               "before": [{"do": "fx", "kind": "angkot_drift", "sfx": "skid"}]}]}
        issues = [{"severity": "block", "kind": "lean", "si": 1,
                   "detail": "Dialogue mentions ngedrift but the outside view is straight"}]
        out = RV.soften_staged_false_positives(sc_drift, issues)
        self.assertEqual(out[0]["severity"], "warn")
        self.assertEqual(out[0]["downgraded"], "angkot_drift")
        # vanish must not be downgraded
        vanish = RV.soften_staged_false_positives(sc_drift, [
            {"severity": "block", "kind": "vanish", "detail": "Bayu disappears"}])
        self.assertEqual(vanish[0]["severity"], "block")
        sc_park = {"set": "jalan_angkot", "drive": [],
                   "steps": [{"do": "board", "who": "bayu"}],
                   "lines": [{"who": "bayu", "text": "Funkot paling ugal-ugalan se-Konoha, Cong!"}]}
        fig = RV.soften_staged_false_positives(sc_park, [
            {"severity": "block", "kind": "action_mismatch",
             "detail": "Dialogue mentions ugal-ugalan (reckless/fast driving) but the angkot is stationary"}])
        self.assertEqual(fig[0]["severity"], "warn")
        self.assertEqual(fig[0]["downgraded"], "figurative")

    def test_gate_upload_ok_and_disabled(self):
        self.assertEqual(RV.gate_upload("ep12", "/nope.mp4", {"review_enabled": False}), "ok")


if __name__ == "__main__":
    unittest.main()
