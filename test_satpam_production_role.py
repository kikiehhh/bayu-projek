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
    return dict(databaseId=rid,status=status,conclusion=result,updatedAt=age,createdAt=age,headBranch="main")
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

    def test_review_branch_completion_not_counted(self):
        row=dict(run(42,5,"failure"),headBranch="review/fixes")
        with patch.object(G,"gh") as gh:
            self.assertEqual(list(G.completed_production_runs([row],now)),[])
            gh.assert_not_called()

    def guard(self, rows, active_jobs=None, extra=()):
        import sys
        args=["guard","--workflow","drama_yt.yml","--dispatch","task=produce",*extra]
        with patch.object(G,"runs",return_value=rows), \
             patch.object(G,"gh",return_value=json.dumps({"jobs":active_jobs or []})) as gh, \
             patch.object(sys,"argv",args):
            self.assertEqual(G.main(),0)
            return [call.args for call in gh.call_args_list]

    def active_job(self, name, minutes, status="in_progress"):
        return {"name":name,"status":status,"startedAt":(now-timedelta(minutes=minutes)).isoformat()}

    def test_multiple_active_runs_are_not_cancelled_or_restarted(self):
        self.assertEqual(self.guard([run(1,400,status="in_progress"),run(2,1,status="queued")]), [])

    def test_aged_review_run_is_not_cancelled(self):
        review=dict(run(1,400,status="in_progress"),headBranch="review/fixes")
        self.assertEqual(self.guard([review]), [])

    def test_aged_main_run_with_recent_render_job_is_not_cancelled(self):
        calls=self.guard([run(1,400,status="in_progress")],[self.active_job("3 · Render & Fisika",10)])
        self.assertEqual(calls,[("run","view","1","--json","jobs")])

    def test_aged_publish_job_is_not_cancelled(self):
        calls=self.guard([run(1,400,status="in_progress")],[self.active_job("4 · Publikasi YouTube Pararel Story",400)])
        self.assertEqual(calls,[("run","view","1","--json","jobs")])

    def test_actual_stuck_main_job_requests_cancel_but_does_not_dispatch(self):
        calls=self.guard([run(1,400,status="in_progress")],[self.active_job("3 · Render & Fisika",400)])
        self.assertEqual(calls,[("run","view","1","--json","jobs"),("run","cancel","1")])

    def test_dry_mode_never_cancels(self):
        calls=self.guard([run(1,400,status="in_progress")],[self.active_job("3 · Render & Fisika",400)],extra=["--dry"])
        self.assertEqual(calls,[("run","view","1","--json","jobs")])

    def test_cancellation_failure_does_not_dispatch(self):
        import sys
        side_effect=[json.dumps({"jobs":[self.active_job("3 · Render & Fisika",400)]}),RuntimeError("cancel rejected")]
        with patch.object(G,"runs",return_value=[run(1,400,status="in_progress")]), \
             patch.object(G,"gh",side_effect=side_effect) as gh, \
             patch.object(sys,"argv",["guard","--workflow","drama_yt.yml"]):
            with self.assertRaisesRegex(RuntimeError,"cancel rejected"):
                G.main()
            self.assertEqual([c.args[:2] for c in gh.call_args_list],[("run","view"),("run","cancel")])

    def test_startup_failures_count_toward_retry_limit(self):
        import sys
        rows=[run(i,5+i,"startup_failure") for i in range(1,5)]
        response=json.dumps(jobs("startup_failure","skipped","skipped"))
        with patch.object(G,"runs",return_value=rows),patch.object(G,"gh",return_value=response) as gh, \
             patch.object(sys,"argv",["guard","--workflow","drama_yt.yml","--dispatch","task=produce"]):
            self.assertEqual(G.main(),0)
            self.assertTrue(all(c.args[:2]==("run","view") for c in gh.call_args_list))

    def check_cooldown(self, configured, exhausted, config=None):
        import os,time
        model="gemini-2.5-flash-preview-tts|"
        ledger={model+k:time.time()+600 for k in exhausted}
        with patch.dict(os.environ,configured,clear=True), \
             patch.object(Path,"read_text",side_effect=[json.dumps(ledger),json.dumps(config or {})]):
            return G.all_keys_cooled("drama_auto/key_cooldown.json",list(configured))

    def test_identical_presence_markers_do_not_hide_cooled_ordinary_keys(self):
        configured={"GEMINI_API_KEY_2":"set","GEMINI_API_KEY_3":"set","GEMINI_API_KEY_13":"set"}
        self.assertTrue(self.check_cooldown(configured,["GEMINI_API_KEY_2","GEMINI_API_KEY_3"]))
        self.assertFalse(self.check_cooldown(configured,["GEMINI_API_KEY_2"]))

    def test_disabled_name_does_not_hide_other_present_names(self):
        configured={"GEMINI_API_KEY_2":"set","GEMINI_API_KEY_3":"set","GEMINI_API_KEY_13":"set"}
        self.assertTrue(self.check_cooldown(configured,["GEMINI_API_KEY_2"],{"tts_keys_disabled":["GEMINI_API_KEY_3"]}))
        self.assertFalse(self.check_cooldown(configured,["GEMINI_API_KEY_13"],{"tts_keys_disabled":["GEMINI_API_KEY_3"]}))

    def test_explicit_reserve_opt_in_requires_reserved_name_cooled(self):
        configured={"GEMINI_API_KEY_2":"set","GEMINI_API_KEY_13":"set","DRAMA_GEMINI_USE_RESERVE":"true"}
        self.assertFalse(self.check_cooldown(configured,["GEMINI_API_KEY_2"]))
        self.assertTrue(self.check_cooldown(configured,["GEMINI_API_KEY_2","GEMINI_API_KEY_13"]))

    def test_terminal_cancelled_run_allows_next_idle_check_to_dispatch(self):
        import sys
        row=run(1,5,"cancelled")
        response=json.dumps(jobs("success","cancelled","skipped"))
        with patch.object(G,"runs",return_value=[row]),patch.object(G,"gh",return_value=response) as gh, \
             patch.object(sys,"argv",["guard","--workflow","drama_yt.yml","--dispatch","task=produce"]):
            self.assertEqual(G.main(),0)
            self.assertEqual(gh.call_args_list[-1].args,
                             ("workflow","run","drama_yt.yml","-f","task=produce"))
