import contextlib
import datetime as dt
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import drama_short_refill as fill

A = "a"*64
GOOD = {"state": "accepted", "short_sha256": A, "verified_receipt_sha256": A}
BASE = dt.datetime(2026, 12, 14, 1, 20, tzinfo=dt.timezone.utc)

class Tests(unittest.TestCase):
    def test_initial_both_series(self):
        for start in (19, 4):
            index = {f"ep{i:02}": GOOD for i in range(start, start+4)}
            index[f"ep{start+5:02}"] = {"state":"approved_source", "source_sha256":A}
            self.assertIsNone(fill.select(start, index)[0])
            index[f"ep{start+4:02}"] = GOOD
            self.assertEqual(fill.select(start, index)[0], (f"ep{start+5:02}", A))

    def test_first_gap_never_skips(self):
        index = {f"ep{i:02}": GOOD for i in range(4, 9)}
        index["ep10"] = {"state": "approved_source", "source_sha256": A}
        for row in (None, {"state":"held"}, {"state":"delivered"},
                    {"state":"accepted", "short_sha256":A}):
            if row:
                index["ep09"] = row
            self.assertIsNone(fill.select(4, index)[0])
        index["ep09"] = GOOD
        self.assertEqual(fill.select(4, index)[0], ("ep10", A))

    def test_stop_at_ten(self):
        index = {f"ep{i:02}":GOOD for i in range(19, 29)}
        index["ep29"] = {"state":"approved_source", "source_sha256":A}
        self.assertEqual(fill.select(19,index), (None,"target of ten accepted Shorts reached"))

    def test_readiness_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            eps = root / "drama_auto" / "episodes"
            eps.mkdir(parents=True)
            ledger = eps.parent/"published.json"
            ledger.write_text('{"videos":[]}')
            source = eps/"ep24.json"
            digest = hashlib.sha256(b"{}").hexdigest()
            index = {f"ep{i:02}":GOOD for i in range(19,24)}
            index["ep24"] = {"state":"approved_source", "source_sha256":digest}
            env = {"GITHUB_REPOSITORY":"kikiehhh/bayu-projek","GITHUB_REF":"refs/heads/main",
                   "GITHUB_RUN_ID":"123","GH_TOKEN":"simulated"}
            state = {"version":1,"series":env["GITHUB_REPOSITORY"],"enabled":True,"receipts":index,
                     "lease":{"date_wita":"2026-12-14","epoch":"ab"*10},
                     "age_recipient":"age1"+"a"*58}
            def set_state(obj):
                (eps.parent/"short_refill.json").write_text(json.dumps(obj))
            set_state(state)
            def no_calls(*args, **kwargs):
                self.fail("Reached remote gate incorrectly")
            self.assertIn("missing or changed",fill.admit(env,BASE,root,no_calls)[1])
            source.write_text("{}")
            set_state({**state, "enabled": False})
            self.assertIn("disabled",fill.admit(env,BASE,root,no_calls)[1])
            set_state({**state,"lease":{**state["lease"],"date_wita":"2026-12-13"}})
            self.assertIn("receiver lease",fill.admit(env,BASE,root,no_calls)[1])
            set_state(state)
            self.assertIn("outside",fill.admit(env,BASE.replace(hour=5),root,no_calls)[1])
            self.assertIn("authenticated",fill.admit({**env,"GH_TOKEN":""},BASE,root,no_calls)[1])
            query = lambda *a,**kw: {"workflow_runs":[],"total_count":0}
            result = fill.admit(env,BASE,root,query)[0]
            self.assertEqual(result[:2], ("ep24",digest))
            self.assertEqual(len(result[2]),32)
            ledger.write_text('{"videos":[{"episode_id":"short_ep24"}]}')
            self.assertIn("publication record",fill.admit(env,BASE,root,no_calls)[1])

    def test_normal_priority_and_lease(self):
        query = lambda *a,**kw: {"workflow_runs":[{"id":2,"status":"queued"}]}
        self.assertTrue(fill.normal_active("repo","1",["wf"],query))
        self.assertFalse(fill.normal_active("repo","2",["wf"],query))
        def marker(count):
            return lambda *a, **kw: {"total_count":count}
        self.assertTrue(fill.lease_used("repo","opaque",marker(1)))
        self.assertFalse(fill.lease_used("repo","opaque",marker(0)))
        with self.assertRaises(KeyError):
            fill.lease_used("repo","opaque",lambda *a, **kw:{})
        for series in ("bayu","nicol"):
            seed=json.loads(Path(series+".short_refill.json").read_text())
            self.assertTrue(seed["enabled"])
            self.assertEqual(seed["receipts"],{})
            self.assertEqual(seed["lease"],{})
            self.assertIsNone(fill.select(19 if series=="bayu" else 4,seed["receipts"])[0])

if __name__ == "__main__":
    unittest.main()

