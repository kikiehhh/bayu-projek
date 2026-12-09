from datetime import datetime
import drama_auto_publish as P

WITA = P.WITA
CFG = {"start_after": {"repo": "kikiehhh/bayu-projek", "episode": "ep21", "lead_hours": 6}}


def test_no_gate():
    assert P.start_after_hold({}) == ""


def test_hold_until_ep21(monkeypatch, tmp_path):
    monkeypatch.setattr(P, "A", tmp_path)
    now = datetime(2026, 12, 14, 13, 0, tzinfo=WITA)
    assert "not uploaded" in P.start_after_hold(CFG, now, lambda: {"videos": [{"episode_id": "ep20", "published_wita": "2026-12-14 06:00"}]})
    assert "hold until" in P.start_after_hold(CFG, now, lambda: {"scheduled": [{"episode_id": "ep21", "published_wita": "2026-12-15 06:00"}]})
    assert P.start_after_hold(CFG, now, lambda: {"videos": [{"episode_id": "ep21", "published_wita": "2026-12-14 06:00"}]}) == ""
    assert "cannot read" in P.start_after_hold(CFG, now, lambda: (_ for _ in ()).throw(OSError()))
