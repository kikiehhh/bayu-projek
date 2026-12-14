import datetime as dt
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import drama_auto_publish as P
import drama_voice_identity as V

class RescueGates(unittest.TestCase):
    def test_old_media_cannot_release_as_revised_story(self):
        with TemporaryDirectory() as d:
            pp=Path(d)
            (pp/'ep19.json').write_text(json.dumps({'story_revision':'rescue-v1'}))
            self.assertFalse(P.story_revision_current({'episode_id':'ep19'},pp))
            self.assertFalse(P.story_revision_current({'episode_id':'short_ep19','story_revision':'stale'},pp))
            self.assertTrue(P.story_revision_current({'episode_id':'ep19','story_revision':'rescue-v1'},pp))
            self.assertTrue(P.story_revision_current({'episode_id':'short_ep19','story_revision':'rescue-v1'},pp))
            self.assertTrue(P.story_revision_current({'episode_id':'ep18'},pp))

    def test_nicol_crossover_waits_for_already_public_matching_bayu_only(self):
        cfg={'crossover_release_after':{'ep05':'ep22'}}
        now=dt.datetime(2026,12,14,10,tzinfo=P.WITA)
        row={'episode_id':'ep22','video_id':'NFzjxluU33M','published_wita':'2026-12-14 09:32'}
        self.assertFalse(P.crossover_release_hold(cfg, 'ep04', lambda: self.fail(), now))
        self.assertTrue(P.crossover_release_hold(cfg, 'ep05', lambda: {'scheduled':[row]}, now))
        self.assertTrue(P.crossover_release_hold(cfg, 'ep05', lambda: {'videos':[dict(row,privacy='private')]}, now))
        self.assertTrue(P.crossover_release_hold(cfg, 'ep05', lambda: {'videos':[dict(row,published_wita='2026-12-15 09:32')]}, now))
        self.assertFalse(P.crossover_release_hold(cfg, 'ep05', lambda: {'videos':[row]}, now))

    def test_new_role_is_separate_from_living_rara_without_affecting_approved_voices(self):
        self.assertEqual(V.approved_profile('ara_hantu')['voice'],'Aoede')
        self.assertEqual(V.approved_profile('rara')['voice'],'Autonoe')
        self.assertIsNone(V.approved_profile('niko'))
        self.assertEqual(V.contract_id(),'9a21f0a0fcb190942d7fa390c995dbbd522ff87eca6627def096977a11954049')
