"""Offline unit coverage: no provider calls, file writes, or repository credentials."""
import copy
from io import BytesIO
import json
from types import SimpleNamespace
import unittest
import warnings
import zipfile

from tools import bayu21_extra_guard as guard


class Bayu21GuardTest(unittest.TestCase):
    def setUp(self):
        self.rule = json.loads(guard.DESCRIPTOR.read_bytes())
        cast = self.rule["cast"]
        queue = [{"who": name, "text": f"TEST {name} {i}", "direction": "TEST normal"}
                 for name, profile in cast.items() for i in range(profile["count"])]
        self.queue = queue + [{"who": "pocong_merah", "text": "TEST excluded", "direction": "TEST whisper"}]
        self.manifest = {"scenes": [{"lines": [{"who": item["who"], "text": item["text"],
                                               "dir": item["direction"]} for item in queue]}]}
        self.rule["manifest_sha256"] = guard.digest(guard.canonical(self.manifest))

    def archive(self, queue=None, duplicate=False):
        raw = guard.canonical({"voice_queue_additions": self.queue if queue is None else queue})
        self.rule["source_sha256"] = guard.digest(raw)
        buf = BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(self.rule["source_member"], raw)
            if duplicate:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    z.writestr(self.rule["source_member"], raw)
        buf.seek(0)
        return buf

    def test_materializes_six_and_keeps_ghost_separate(self):
        self.assertEqual(guard.manifest_from_handoff(self.archive(), self.rule), self.manifest)

    def test_wrong_source_hash_fails(self):
        archive = self.archive()
        self.rule["source_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "source hash mismatch"):
            guard.manifest_from_handoff(archive, self.rule)

    def test_wrong_manifest_hash_fails(self):
        archive = self.archive()
        self.rule["manifest_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "manifest hash mismatch"):
            guard.manifest_from_handoff(archive, self.rule)

    def test_duplicate_and_missing_role_fails(self):
        amended = copy.deepcopy(self.queue)
        amended[1] = amended[0].copy()
        with self.assertRaisesRegex(ValueError, "duplicate"):
            guard.manifest_from_handoff(self.archive(amended), self.rule)
        with self.assertRaisesRegex(ValueError, "dialogue count"):
            guard.manifest_from_handoff(self.archive(self.queue[:-1]), self.rule)

    def test_duplicate_archive_member_fails(self):
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            guard.manifest_from_handoff(self.archive(duplicate=True), self.rule)

    def test_voice_contract_drift_fails_without_opening_audio(self):
        wrong_registry = SimpleNamespace(POLICY=self.rule["voice_policy"], MODEL=self.rule["voice_model"],
                                         contract_id=lambda: "wrong")
        with self.assertRaisesRegex(ValueError, "voice contract changed"):
            guard.verify_audio(self.manifest, None, {}, wrong_registry, None, self.rule)


if __name__ == "__main__":
    unittest.main()
