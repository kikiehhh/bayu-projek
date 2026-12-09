import drama_auto_review as R


def test_run_mismatch_is_warn_only_even_unstaged():
    out = R.soften_staged_false_positives({"lines": []}, [
        {"severity": "block", "kind": "action_mismatch", "detail": "Characters are standing, not running as the script says"}])
    assert out[0]["severity"] == "warn" and out[0]["downgraded"] == "run-warn-only"


def test_other_blocks_stay():
    out = R.soften_staged_false_positives({"lines": []}, [
        {"severity": "block", "kind": "vanish", "detail": "Udin disappears while running"},
        {"severity": "block", "kind": "action_mismatch", "detail": "the phone prop is missing"}])
    assert [o["severity"] for o in out] == ["block", "block"]
