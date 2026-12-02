#!/usr/bin/env python3
"""t781u: spoken action verbs must be visible on screen; auto_fix adds staging."""
import unittest
import drama_satpam as SP

NAMES = {"suzuki": "Mas Suzuki", "bayu": "Bayu"}


def ep_with(text, set_="angkot_dalam", steps=None, after=None):
    line = {"who": "suzuki", "text": text, "emo": "happy"}
    if after:
        line["after"] = after
    sc = {"set": set_, "cast": ["suzuki", "bayu"], "drive": ["suzuki"] if set_ == "angkot_dalam" else [],
          "sit": ["bayu"] if set_ == "angkot_dalam" else [], "lines": [line], "steps": steps or []}
    return {"scenes": [sc], "yt_title": "Tes", "logline": "Tes"}


class ActionVerbStagingTest(unittest.TestCase):
    def test_ngedrift_fails_until_fixed(self):
        ep = ep_with("PEGANGAN, CONG! ENGKOK MAU NGEDRIFT!")
        self.assertTrue(any("drift" in p for p in SP.check_script(ep, NAMES)))
        fixes = SP.auto_fix(ep, NAMES, {})
        self.assertTrue(any("angkot_drift" in f for f in fixes))
        self.assertFalse(any("'drift'" in p or "describes 'drift'" in p for p in SP.check_script(ep, NAMES)))
        before = ep["scenes"][0]["lines"][0].get("before") or []
        self.assertTrue(any(x.get("kind") == "angkot_drift" for x in before))

    def test_already_staged_drift_ok(self):
        ep = ep_with("Ayo ngedrift, Cong!", after=[dict(do="fx", kind="angkot_drift", dur=2.0, wait=False)])
        self.assertFalse(any("drift" in p for p in SP.check_script(ep, NAMES)))
        n = len(SP.auto_fix(ep, NAMES, {}))
        # may still add sit marks etc., but must not add a second drift
        drifts = [x for x in (ep["scenes"][0]["lines"][0].get("before") or []) + (ep["scenes"][0]["lines"][0].get("after") or [])
                  if x.get("kind") == "angkot_drift"]
        self.assertEqual(len(drifts), 1)

    def test_ngebut_and_ngerem(self):
        ep = ep_with("Gaspol, ngebut!")
        SP.auto_fix(ep, NAMES, {})
        self.assertFalse(any("speed" in p for p in SP.check_script(ep, NAMES)))
        ep2 = ep_with("Woi, ngerem, Cong!")
        SP.auto_fix(ep2, NAMES, {})
        self.assertFalse(any("brake" in p for p in SP.check_script(ep2, NAMES)))

    def test_public_numbers_untouched(self):
        # sanity: this file does not break imports of numbering
        import drama_auto_number as N
        self.assertEqual(N.public_eps_number("ep12"), 10)


if __name__ == "__main__":
    unittest.main()
