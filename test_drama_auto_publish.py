#!/usr/bin/env python3
"""Unit tests for drama_auto_publish candidate selection and skip-and-continue."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import drama_auto_publish as P


def _meta(tmp: Path, *ids: str) -> Path:
    d = tmp / "meta"
    d.mkdir()
    for i in ids:
        asset = tmp / f"{i}.mp4"
        asset.write_bytes(b"fixture")
        meta = {**P.Score.stamp(asset), "voice_identity_policy": P.VI.POLICY,
                "voice_contract_sha256": P.VI.contract_id(), "voice_takes_sha256": "f"*64,
                "voice_identity_lines": 1}
        (d / f"{i}.json").write_text(json.dumps(meta), encoding="utf-8")
    return d


class ReadyEpisodeIdsTest(unittest.TestCase):
    def test_skips_fixed_asset_when_base_already_published(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            meta = _meta(tmp, "ep03", "ep03_fixed", "ep04", "ep05")
            assets = {
                "ep03.mp4", "ep03_fixed.mp4", "ep04.mp4", "ep05.mp4",
                "short_ep03.mp4",
            }
            done = {"ep01", "ep02", "ep03"}
            self.assertEqual(P.ready_episode_ids(meta, assets, done), ["ep04", "ep05"])

    def test_fixed_stays_ready_if_base_not_published(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            meta = _meta(tmp, "ep03", "ep03_fixed", "ep04")
            assets = {"ep03_fixed.mp4", "ep04.mp4"}
            self.assertEqual(
                P.ready_episode_ids(meta, assets, done=set()),
                ["ep03_fixed", "ep04"],
            )

    def test_excludes_already_published_and_missing_mp4(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            meta = _meta(tmp, "ep04", "ep05", "ep06")
            assets = {"ep04.mp4", "ep06.mp4"}
            self.assertEqual(
                P.ready_episode_ids(meta, assets, done={"ep04"}),
                ["ep06"],
            )

    def test_replaced_suffix_also_filtered(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            meta = _meta(tmp, "ep02_replaced", "ep03")
            assets = {"ep02_replaced.mp4", "ep03.mp4"}
            self.assertEqual(
                P.ready_episode_ids(meta, assets, done={"ep02"}),
                ["ep03"],
            )


class SkipAndContinueTest(unittest.TestCase):
    def test_same_title_skip_advances_to_next_ready(self):
        calls = []

        def attempt(ep):
            calls.append(ep)
            return "skipped" if ep == "ep03_fixed" else "uploaded"

        got = P.first_successful_publish(["ep03_fixed", "ep04", "ep05"], attempt)
        self.assertEqual(got, "ep04")
        self.assertEqual(calls, ["ep03_fixed", "ep04"])

    def test_all_skipped_returns_none(self):
        got = P.first_successful_publish(
            ["ep03_fixed"], lambda ep: "skipped"
        )
        self.assertIsNone(got)

    def test_first_uploaded_stops(self):
        calls = []

        def attempt(ep):
            calls.append(ep)
            return "uploaded"

        got = P.first_successful_publish(["ep04", "ep05"], attempt)
        self.assertEqual(got, "ep04")
        self.assertEqual(calls, ["ep04"])


class BaseIdTest(unittest.TestCase):
    def test_base_episode_id(self):
        self.assertEqual(P.base_episode_id("ep03_fixed"), "ep03")
        self.assertEqual(P.base_episode_id("ep03"), "ep03")
        self.assertEqual(P.base_episode_id("ep10_repaired"), "ep10")


class PublicNumberAndWithdrawnTest(unittest.TestCase):
    def test_public_numbers_skip_withdrawn_ep10_ep11(self):
        import drama_auto_number as N
        self.assertEqual(N.public_eps_number("ep09"), 9)
        self.assertEqual(N.public_eps_number("ep10"), 10)
        self.assertEqual(N.public_eps_number("ep11"), 11)
        self.assertEqual(N.public_eps_number("ep12"), 10)
        self.assertEqual(N.public_eps_number("ep13"), 11)
        self.assertEqual(N.public_eps_number("short_ep12"), 10)
        self.assertTrue(N.is_withdrawn("ep10") and N.is_withdrawn("short_ep11"))
        self.assertFalse(N.is_withdrawn("ep12"))

    def test_withdrawn_never_ready_even_if_not_in_done(self):
        import drama_auto_number as N
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            meta = _meta(tmp, "ep10", "ep11", "ep12")
            assets = {"ep10.mp4", "ep11.mp4", "ep12.mp4"}
            # even if someone dropped them from published.json (`done` empty), they stay blocked
            self.assertTrue(N.is_withdrawn("ep10"))
            self.assertEqual(P.ready_episode_ids(meta, assets, done=set()), ["ep12"])


if __name__ == "__main__":
    unittest.main()
