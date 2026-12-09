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


def test_exempt_early_release_still_holds(tmp_path, monkeypatch):
    import json as _j
    import drama_auto_publish as P
    monkeypatch.setattr(P, "A", tmp_path)
    (tmp_path / "published.json").write_text(_j.dumps({"videos": [{"episode_id": "ep01"}, {"episode_id": "short_ep01"}]}))
    cfg = {"start_after": {"repo": "x/y", "episode": "ep21", "exempt": ["ep01"]}}
    assert "hold" in P.start_after_hold(cfg, fetch=lambda: {"videos": []})
    (tmp_path / "published.json").write_text(_j.dumps({"videos": [{"episode_id": "ep02"}]}))
    assert P.start_after_hold(cfg, fetch=lambda: {"videos": []}) == ""
