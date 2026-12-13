from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import bayu_review_encrypted as R
import drama_voice_identity as V


class EncryptedReviewTests(unittest.TestCase):
    def test_invalid_key_stops_before_production(self):
        with TemporaryDirectory() as tmp, patch.object(R, "produce_review_pair") as produce:
            with patch.object(sys, "argv", ["x", "--episode", "ep19", "--recipient", "AGE-SECRET-KEY-fake",
                                           "--artifact-dir", str(Path(tmp) / "artifact")]):
                with self.assertRaises(RuntimeError):
                    R.main()
                produce.assert_not_called()

    def test_held_pair_creates_no_artifact(self):
        with TemporaryDirectory() as tmp, patch.object(R, "check_recipient"), \
             patch.object(R, "production_context", return_value=({}, Path("fake"))), \
             patch.object(R, "produce_review_pair", side_effect=RuntimeError("mock hold")), \
             patch.object(R, "secure_package") as package:
            out = Path(tmp) / "artifact"
            with patch.object(sys, "argv", ["x", "--episode", "ep19", "--recipient", "unused",
                                           "--artifact-dir", str(out)]):
                with self.assertRaisesRegex(RuntimeError, "mock hold"):
                    R.main()
                package.assert_not_called()
                self.assertEqual(list(out.iterdir()), [])

    @unittest.skipUnless(shutil.which("age") and shutil.which("age-keygen"), "age tools needed")
    def test_real_ciphertext_roundtrip_wrong_key_and_tamper(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            identity, wrong = base / "identity", base / "wrong"
            dest = base / "artifact"
            for key in [identity, wrong]:
                subprocess.run(["age-keygen", "-o", str(key)], check=True, capture_output=True)
            recipient = subprocess.check_output(["age-keygen", "-y", str(identity)], text=True).strip()
            R.check_recipient(recipient)
            full, short = base / "full", base / "short"
            expected = {"ep19.mp4": b"TEST-FULL-PAYLOAD!!!" * 9000, "short_ep19.mp4": b"TEST-SHORT-PAYLOAD!!!" * 9000}
            full.write_bytes(expected["ep19.mp4"])
            short.write_bytes(expected["short_ep19.mp4"])
            proof = dict(voice_identity_policy=V.POLICY, voice_contract_sha256=V.contract_id(),
                         voice_takes_sha256="c"*64, voice_identity_lines=7)
            with self.assertRaisesRegex(RuntimeError, "cast-voice proof"):
                R.secure_package("ep19", full, short, recipient, dest, {})
            R.secure_package("ep19", full, short, recipient, dest, proof)
            raw = dest / R.CIPHERTEXT
            self.assertEqual(sorted(p.name for p in dest.iterdir()), [R.CIPHERTEXT])
            self.assertNotIn(b"TEST-FULL-PAYLOAD!!!", raw.read_bytes())
            self.assertNotIn(b"manifest.json", raw.read_bytes())
            plain = subprocess.check_output(["age", "-d", "-i", str(identity), str(raw)])
            with tarfile.open(fileobj=BytesIO(plain)) as tar:
                self.assertEqual(set(tar.getnames()), {"manifest.json", *expected})
                manifest = json.load(tar.extractfile("manifest.json"))
                self.assertEqual(manifest["voice_proof"], proof)
                self.assertEqual(manifest["score_policy"], "lorong-nada-gesek-horror-only-v3")
                for name, payload in expected.items():
                    self.assertEqual(tar.extractfile(name).read(), payload)
                    self.assertEqual(manifest["files"][name], {"sha256": sha256(payload).hexdigest(), "size": len(payload)})
            self.assertNotEqual(subprocess.run(["age", "-d", "-i", str(wrong), str(raw)],
                                                capture_output=True).returncode, 0)
            corrupt = bytearray(raw.read_bytes())
            corrupt[len(corrupt)//2] ^= 1
            tampered = subprocess.run(["age", "-d", "-i", str(identity)], input=bytes(corrupt),
                                      capture_output=True)
            self.assertNotEqual(tampered.returncode, 0)

    def test_workflow_only_exports_ciphertext(self):
        wf = Path(".github/workflows/bayu_review_encrypted.yml").read_text()
        self.assertEqual(wf.count("uses: actions/upload-artifact@"), 1)
        self.assertEqual(wf.count("path: ${{ runner.temp }}/bayu-review-ciphertext/bayu-review.tar.age"), 1)
        self.assertIn("retention-days: 1", wf)
        self.assertIn("contents: read", wf)
        self.assertIn("persist-credentials: false", wf)
        for value in ("save_state", "gh release", "repository_dispatch", "LOKI_GDRIVE", "drama_auto_publish"):
            self.assertNotIn(value, wf)
        self.assertNotIn("\n  push:", wf)
        self.assertNotIn("\n  schedule:", wf)


if __name__ == "__main__":
    unittest.main()
