import ast
from pathlib import Path
import unittest
from unittest.mock import patch
from types import SimpleNamespace

import bayu_review_drive as R
import drama_voice_identity as V


class ReviewTests(unittest.TestCase):
    def test_requires_exact_destination_and_creds(self):
        cfg = dict.fromkeys(("enabled", "producer_enabled", "producer_judge", "producer_vision", "review_enabled"), True)
        cfg["drive_archive_folder_id"] = R.APPROVED_FOLDER
        env = dict.fromkeys((*R.OAUTH, R.GEMINI[0]), "stub")
        R.require_inputs(R.APPROVED_FOLDER, cfg, env)
        with self.assertRaises(RuntimeError):
            R.require_inputs("wrong", cfg, env)
        with self.assertRaises(RuntimeError):
            R.require_inputs(R.APPROVED_FOLDER, cfg, {})
        with self.assertRaises(RuntimeError):
            R.require_inputs(R.APPROVED_FOLDER, {**cfg, "producer_vision": False}, env)

    def test_missing_or_wrong_pair_fails_before_short_probe(self):
        qa = dict(episode="ep19", source="ep19", ok=True, satpam={"ok": True},
                  producer={"verdict": "ACCEPT"}, review={"ok": True, "status": "ok", "issues": 0})
        proof = dict(voice_identity_policy=V.POLICY, voice_contract_sha256=V.contract_id(),
                     voice_takes_sha256="c"*64, voice_identity_lines=8)
        score = SimpleNamespace(SCORE_POLICY="lorong-nada-gesek-horror-only-v3",
                                read_meta=lambda p: {"episode_id": "ep19", "source_episode": "ep19",
                                                      "score_media_sha256": "f"*64, **proof}, current=lambda m,p: True)
        directory = Path(".")
        with patch.object(R, "verify_short") as short:
            self.assertEqual(R.verify_pair("ep19",qa,score,directory,Path("f"),Path("s")), ("f"*12,"f"*12))
            short.assert_called_once()
        with patch.object(R, "verify_short") as short:
            for bad in ({"review": {"ok": False}}, {"producer": {"verdict": "HOLD"}}, {"ok":False}):
                with self.assertRaises(RuntimeError):
                    R.verify_pair("ep19",{**qa,**bad},score,directory,Path("f"),Path("s"))
            score.current = lambda m,p: False
            with self.assertRaises(RuntimeError):
                R.verify_pair("ep19",qa,score,directory,Path("f"),Path("s"))
            short.assert_not_called()

    def test_voice_pair_requires_equal_verified_cast(self):
        base = dict(voice_identity_policy=V.POLICY, voice_contract_sha256=V.contract_id(),
                    voice_takes_sha256="a"*64, voice_identity_lines=5)
        self.assertEqual(R.voice_review_proof(base, base), base)
        for bad in ({}, {**base, "voice_contract_sha256": "b"*64}, {**base, "voice_takes_sha256": "b"*64},
                    {**base, "voice_identity_policy": "other"}, {**base, "voice_identity_lines": 6}):
            with self.assertRaisesRegex(RuntimeError, "cast-voice proof"):
                R.voice_review_proof(base, bad)

    def test_default_workflow_and_gate_transport_are_isolated(self):
        wf=Path(".github/workflows/bayu_review_drive.yml").read_text()
        for forbidden in ("upload-artifact", "repository_dispatch", "gh release", "save_state", "drama_auto_publish"):
            self.assertNotIn(forbidden, wf)
        self.assertIn("contents: read",wf)
        self.assertIn("persist-credentials: false",wf)
        src=ast.parse(Path("drama_auto_produce.py").read_text())
        fn=next(node for node in src.body if isinstance(node, ast.FunctionDef) and node.name=="finish_episode")
        guards=[node for node in ast.walk(fn) if isinstance(node,ast.If)
                and "queue_release" in ast.unparse(node.test)]
        self.assertEqual(len(guards),1)
        self.assertIn('gh(\'release\', \'upload\'',ast.unparse(guards[0]))
        self.assertTrue(fn.args.kw_defaults[0].value)
        self.assertIn("offline=False",Path("bayu_review_drive.py").read_text())
        self.assertIn("queue_release=False",Path("bayu_review_drive.py").read_text())


if __name__ == "__main__":
    unittest.main()
