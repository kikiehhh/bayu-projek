"""t871u: Bayu Short goes out at 06:30 WITA and is the Short of TODAY's 06:00 episode."""
import json
from datetime import datetime
import drama_auto_publish as P


def _setup(tmp_path, monkeypatch, now_hm):
    meta = tmp_path / "meta"; meta.mkdir()
    for sid, src in (("short_ep14", "ep14"), ("short_ep15", "ep15")):
        short, full = tmp_path / f"{sid}.mp4", tmp_path / f"{src}.mp4"
        short.write_bytes(b"short")
        full.write_bytes(b"full")
        proof = {"voice_identity_policy": P.VI.POLICY, "voice_contract_sha256": P.VI.contract_id(),
                 "voice_takes_sha256": "f"*64, "voice_identity_lines": 1}
        (meta / f"{src}.json").write_text(json.dumps({**P.Score.stamp(full), **proof}))
        (meta / f"{sid}.json").write_text(json.dumps({**P.Score.stamp(short), **proof, "source_episode": src,
                                                     "description": "x {FULL_URL}"}))
    monkeypatch.setattr(P, "media_seconds", lambda _: 60.0)
    monkeypatch.setattr(P, "A", tmp_path)
    monkeypatch.setattr(P, "gh", lambda *a, **k: json.dumps({"assets": [{"name": "short_ep14.mp4"}, {"name": "short_ep15.mp4"}]})
                        if a[:2] == ("release", "view") else "")
    monkeypatch.setattr(P.EN, "is_withdrawn", lambda e: False)
    sent = []
    import drama_publish
    monkeypatch.setattr(drama_publish, "main", lambda argv: sent.append(argv[1]) or 0)

    class FakeDT(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 10, *now_hm, tzinfo=tz)
    monkeypatch.setattr(P, "datetime", FakeDT)
    return sent


CFG = dict(short_slot_wita="06:30", short_window_end_wita="12:00", shorts_per_day=1, short_same_day=True)
PUB = {"videos": [{"episode_id": "ep14", "url": "u14", "published_wita": "2026-12-09 06:00"},
                  {"episode_id": "ep15", "url": "u15", "published_wita": "2026-12-10 06:00"}]}


def test_short_of_todays_episode_at_0630(tmp_path, monkeypatch):
    sent = _setup(tmp_path, monkeypatch, (6, 30))
    P.publish_short(CFG, PUB, "", "schedule", "2026-12-10", tmp_path)
    assert sent and sent[0].endswith("short_ep15.mp4")


def test_no_short_before_0630(tmp_path, monkeypatch):
    sent = _setup(tmp_path, monkeypatch, (6, 0))
    P.publish_short(CFG, PUB, "", "schedule", "2026-12-10", tmp_path)
    assert not sent


def test_no_short_after_window(tmp_path, monkeypatch):
    sent = _setup(tmp_path, monkeypatch, (19, 0))
    P.publish_short(CFG, PUB, "", "schedule", "2026-12-10", tmp_path)
    assert not sent
