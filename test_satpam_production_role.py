import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from tools import satpam_guard as G

now = datetime.now(timezone.utc)
def run(rid, minutes, result="success", status="completed"):
    age=(now-timedelta(minutes=minutes)).isoformat()
    return dict(databaseId=rid,status=status,conclusion=result,updatedAt=age,createdAt=age)
def jobs(voice,render,publish):
    return {"jobs":[{"name":n,"conclusion":v} for n,v in (
        ("2 · Naskah & Suara",voice),("3 · Render & Fisika + QA produser",render),
        ("4 · Publikasi YouTube Pararel Story",publish))]}

class SatpamProductionRoleTests(unittest.TestCase):
    def classify(self, rows, docs):
        with patch.object(G,"gh",side_effect=lambda *_a: json.dumps(docs[int(_a[2])])):
            return list(G.completed_production_runs(rows,now))
    def test_publish_success_does_not_hide_real_production_failure(self):
        rows=[run(1,5),run(2,20,"failure")]
        done=self.classify(rows,{1:jobs("skipped","skipped","success"),
                                 2:jobs("success","failure","skipped")})
        self.assertEqual([(r["databaseId"],r["conclusion"]) for r in done],[(2,"failure")])
    def test_publish_failed_is_never_a_production_failure(self):
        done=self.classify([run(1,5,"failure"),run(2,7,"failure")],
            {1:jobs("skipped","skipped","failure"),2:jobs("success","success","failure")})
        self.assertEqual([(r["databaseId"],r["conclusion"]) for r in done],[(2,"success")])
    def test_unavailable_job_roles_do_not_trigger_blind_dispatch(self):
        import sys
        with patch.object(G,"runs",return_value=[run(1,2)]),patch.object(G,"gh",return_value='{"jobs":[]}') as gh, \
             patch.object(sys,"argv",["guard","--workflow","drama_yt.yml","--dispatch","task=produce"]):
            with self.assertRaisesRegex(RuntimeError,"ambiguous"):
                G.main()
            self.assertTrue(all(c.args[:2]==("run","view") for c in gh.call_args_list))
    def test_active_run_keeps_existing_concurrency_behavior(self):
        import sys
        with patch.object(G,"runs",return_value=[run(1,2,status="in_progress")]),patch.object(G,"gh") as gh, \
             patch.object(sys,"argv",["guard","--workflow","drama_yt.yml","--dispatch","task=produce"]):
            self.assertEqual(G.main(),0)
            gh.assert_not_called()
