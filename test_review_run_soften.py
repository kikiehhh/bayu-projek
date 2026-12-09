import drama_auto_review as RV

def test_staged_run_mismatch_is_warn():
    sc = {"steps": [{"do": "run", "who": ["bayu", "udin"], "dir": "left"}], "lines": []}
    out = RV.soften_staged_false_positives(sc, [{"severity": "block", "kind": "action_mismatch",
        "detail": "Staged steps require run(bayu, udin toward screen-left), but Bayu is standing still"}])
    assert out[0]["severity"] == "warn" and out[0]["downgraded"] == "run"

def test_unstaged_run_mismatch_still_blocks():
    out = RV.soften_staged_false_positives({"steps": [], "lines": []}, [{"severity": "block",
        "kind": "action_mismatch", "detail": "caption says they run but nobody runs"}])
    assert out[0]["severity"] == "block"

def test_vanish_never_softened():
    sc = {"steps": [{"do": "run"}]}
    out = RV.soften_staged_false_positives(sc, [{"severity": "block", "kind": "vanish", "detail": "udin vanishes while running"}])
    assert out[0]["severity"] == "block"

def test_caption_title_card_is_warn():
    sc = {"steps": [{"do": "caption", "text": "BAYU DAN UDIN LARI DI DALAM GEDUNG TUA"}]}
    out = RV.soften_staged_false_positives(sc, [{"severity": "block", "kind": "action_mismatch",
        "detail": "The caption states BAYU DAN UDIN LARI DI DALAM GEDUNG TUA, but frames show an empty room"}])
    assert out[0]["severity"] == "warn"
