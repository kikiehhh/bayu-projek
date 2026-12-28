"""No-API regression test for the paused Bayu23 review-only manual gate."""
import ast
import json
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "drama_auto_produce.py"
ARGS = ["--rerender", "ep25", "--output-id", "ep25", "--max-episodes", "0"]

def run_main(args, *, event="workflow_dispatch", enabled=False, upload=False, owner=True):
    # Extract the real command entry point to avoid loading renderer libraries or
    # hitting GitHub/voice APIs. All operation seams are monitored stubs.
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    main = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "main")
    code = compile(ast.Module(body=[main], type_ignores=[]), str(SOURCE), "exec")
    touched = []
    saved = []
    sentinel = Path("/unused")
    cfg = {"enabled": enabled, "upload_enabled": upload, "alert_on_failure": False}
    fixtures = {
        "config.json": cfg, "roster.json": {"cast": []},
        "published.json": {"videos": []}, "episodes_log.json": {"episodes": []},
        "ep25.json": {"owner_review_required": owner}, "state.json": {},
    }
    def jload(path, default=None):
        return fixtures.get(path.name, default)
    def jsave(path, obj):
        saved.append((path.name, obj))
    def repair(*params):
        touched.append(params)
        return {"episode": params[1], "status": "ready"}
    runtime = {
        "sys": sys, "os": os, "A": sentinel, "EPS": sentinel / "episodes",
        "OUT": sentinel / "out", "EN": types.SimpleNamespace(next_full_episode=lambda *a: "ep25"),
        "queue_assets": lambda *a: set(), "repair_episode": repair,
        "jload": jload, "jsave": jsave, "log": lambda *args: None, "json": json,
    }
    exec(code, runtime)
    with patch.object(sys, "argv", [str(SOURCE), *args]), patch.dict(os.environ, {"GITHUB_EVENT_NAME": event}, clear=False):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GITHUB_STEP_SUMMARY", None)
            rc = runtime["main"]()
    return rc, touched, saved

class PausedReviewRerenderTests(unittest.TestCase):
    def test_approved_request_only_produces_ep25(self):
        rc, touched, saved = run_main(ARGS)
        self.assertEqual(rc, 0)
        self.assertEqual([p[:2] for p in touched], [("ep25", "ep25")])
        self.assertIn(("produce_summary.json", [{"episode": "ep25", "status": "ready"}]), saved)

    def test_ordinary_pause_remains_noop(self):
        for event in ("schedule", "push", "repository_dispatch", "workflow_dispatch"):
            with self.subTest(event=event):
                self.assertEqual(run_main([], event=event), (0, [], []))
        for event in ("schedule", "push", "repository_dispatch"):
            with self.subTest(event=event):
                self.assertEqual(run_main(ARGS, event=event), (0, [], []))

    def test_wrong_manual_requests_fail_not_green(self):
        for args, kwargs in (
            (["--rerender", "ep26", "--output-id", "ep26", "--max-episodes", "0"], {}),
            (["--rerender", "ep25", "--output-id", "ep25_fixed", "--max-episodes", "0"], {}),
            (["--rerender", "ep25", "--output-id", "ep25", "--max-episodes", "1"], {}),
            (ARGS + ["--no-render"], {}),
            (ARGS + ["--plan-only"], {}),
            (ARGS, {"upload": True}),
            (ARGS, {"upload": None}),
            (ARGS, {"owner": None}),
            (ARGS, {"owner": False}),
        ):
            with self.subTest(args=args, kwargs=kwargs):
                self.assertEqual(run_main(args, **kwargs), (2, [], []))

    def test_unpaused_existing_rerender_path_unchanged(self):
        rc, touched, _ = run_main(["--rerender", "ep26", "--output-id", "ep26", "--max-episodes", "0"], enabled=True)
        self.assertEqual(rc, 0)
        self.assertEqual([p[:2] for p in touched], [("ep26", "ep26")])

if __name__ == "__main__":
    unittest.main()
