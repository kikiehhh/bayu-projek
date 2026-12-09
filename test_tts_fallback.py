"""t859u/t867u: TTS limit -> automatic switch to the next key / model / Edge (simulated 429s, no network)."""
import json
import os

import numpy as np
import pytest

import drama_keys
import drama_v3_tts as G


@pytest.fixture(autouse=True)
def clean(tmp_path, monkeypatch):
    for k in list(os.environ):
        if k.startswith("GEMINI_API_KEY"):
            monkeypatch.delenv(k)
    for k in ("GEMINI_API_KEY_2", "GEMINI_API_KEY_3", "GEMINI_API_KEY_6"):
        monkeypatch.setenv(k, "x")
    monkeypatch.delenv("DRAMA_TTS_MODEL", raising=False)
    monkeypatch.delenv("DRAMA_TTS_MODELS", raising=False)
    monkeypatch.setattr(drama_keys, "COOLDOWN", tmp_path / "cool.json")
    monkeypatch.setattr(G, "EDGE_FLAG", tmp_path / "fallback.json")
    monkeypatch.setattr(G, "CACHE", tmp_path / "cache")
    for s in (G.DEAD_KEYS, G.DEAD_PAIRS, G.DEAD_MODELS):
        s.clear()
    G._COOLDOWNS_LOADED.clear()
    G.EDGE_USED.clear()
    yield


def fake_tts(script):
    """script: dict (model, keyvar) -> http code (200 = audio)."""
    calls = []

    def tts(prompt, voice, out_wav, model=None, keyvar=None):
        calls.append((model, keyvar))
        code = script.get((model, keyvar), script.get(model, 429))
        G.LAST_HTTP = None if code == 200 else code
        if code == 200:
            G._write(out_wav, np.zeros(2400, np.float32) + 0.1)
            return True
        return False
    return tts, calls


def test_single_model_by_default():
    assert G.tts_models() == ["gemini-2.5-flash-preview-tts"]


def test_rotates_keys_then_models(monkeypatch):
    monkeypatch.setenv("DRAMA_TTS_MODELS", "gemini-2.5-flash-preview-tts,model-b")
    m0, m1 = G.tts_models()[:2]
    tts, calls = fake_tts({(m1, "GEMINI_API_KEY_3"): 200})
    monkeypatch.setattr(G, "tts", tts)
    G.CACHE.mkdir(parents=True, exist_ok=True)
    ok = G.tts_rotate("p", "Puck", str(G.CACHE / "a.wav"), ["GEMINI_API_KEY_2", "GEMINI_API_KEY_3", "GEMINI_API_KEY_6"],
                      log=lambda *a: None, _sleep=lambda s: None)
    assert ok
    assert calls[:3] == [(m0, "GEMINI_API_KEY_2"), (m0, "GEMINI_API_KEY_3"), (m0, "GEMINI_API_KEY_6")]
    assert calls[-1] == (m1, "GEMINI_API_KEY_3")
    cool = json.loads(drama_keys.COOLDOWN.read_text())
    assert f"{m0}|GEMINI_API_KEY_2" in cool and all("x" not in k.split("|")[1] for k in cool)


def test_cooldown_persists_to_next_run(monkeypatch):
    m0 = G.tts_models()[0]
    drama_keys.mark_exhausted(m0, "GEMINI_API_KEY_2")
    tts, calls = fake_tts({(m0, "GEMINI_API_KEY_3"): 200})
    monkeypatch.setattr(G, "tts", tts)
    G.CACHE.mkdir(parents=True, exist_ok=True)
    assert G.tts_rotate("p", "Puck", str(G.CACHE / "a.wav"), ["GEMINI_API_KEY_2", "GEMINI_API_KEY_3"],
                        log=lambda *a: None, _sleep=lambda s: None)
    assert (m0, "GEMINI_API_KEY_2") not in calls      # skipped: cooled down by the earlier run


def test_unknown_model_skipped_for_all_keys(monkeypatch):
    monkeypatch.setenv("DRAMA_TTS_MODELS", "gemini-2.5-flash-preview-tts,model-b")
    m0, m1 = G.tts_models()[:2]
    tts, calls = fake_tts({m0: 404, (m1, "GEMINI_API_KEY_2"): 200})
    monkeypatch.setattr(G, "tts", tts)
    G.CACHE.mkdir(parents=True, exist_ok=True)
    assert G.tts_rotate("p", "Puck", str(G.CACHE / "a.wav"), ["GEMINI_API_KEY_2", "GEMINI_API_KEY_3"],
                        log=lambda *a: None, _sleep=lambda s: None)
    assert calls == [(m0, "GEMINI_API_KEY_2"), (m1, "GEMINI_API_KEY_2")]


def test_transient_5xx_retried(monkeypatch):
    m0 = G.tts_models()[0]
    seq = iter([503, 200])

    def tts(prompt, voice, out_wav, model=None, keyvar=None):
        code = next(seq)
        G.LAST_HTTP = None if code == 200 else code
        if code == 200:
            G._write(out_wav, np.zeros(2400, np.float32) + 0.1)
        return code == 200
    monkeypatch.setattr(G, "tts", tts)
    G.CACHE.mkdir(parents=True, exist_ok=True)
    assert G.tts_rotate("p", "Puck", str(G.CACHE / "a.wav"), ["GEMINI_API_KEY_2"], log=lambda *a: None, _sleep=lambda s: None)


def test_all_gemini_429_falls_back_to_edge_flagged(monkeypatch):
    tts, calls = fake_tts({})          # every pair -> 429
    monkeypatch.setattr(G, "tts", tts)
    made = []

    def edge_synth(text, ev, pitch, rate, mp3):
        import subprocess
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=220:d=1", str(mp3)], check=True)
        made.append((text, ev, pitch, rate))
        return True
    monkeypatch.setattr(G, "_edge_synth", edge_synth)
    items = [("Iya, Bang!", "kaget"), ("Kalimat yang sangat panjang sekali ini harus tetap menunggu kuota Gemini besok pagi", "")]
    out = G.gen_lines("udin", "Puck", "persona", items, keyvars=("GEMINI_API_KEY_2", "GEMINI_API_KEY_3"), max_per_req=1,
                      log=lambda *a: None, _no_retry=True)
    st = {t: s for t, s, _ in out}
    assert st["Iya, Bang!"] == "edge_fallback"
    assert st[items[1][0]] == "failed"
    assert G.line_path("udin", "Iya, Bang!").exists()
    flag = json.loads(G.EDGE_FLAG.read_text())
    assert flag["lines"][0]["cid"] == "udin"
    assert G.DEAD_KEYS == {"GEMINI_API_KEY_2", "GEMINI_API_KEY_3"}
    assert made[0][1] in (G.EDGE_MALE, G.EDGE_FEMALE)


def test_key_pool_order(monkeypatch):
    names = drama_keys.gemini_key_names(["GEMINI_API_KEY_6", "GEMINI_API_KEY_4"])
    assert names[0] == "GEMINI_API_KEY_6" and "GEMINI_API_KEY_4" not in names   # unset keys are ignored
    assert set(names) == {"GEMINI_API_KEY_2", "GEMINI_API_KEY_3", "GEMINI_API_KEY_6"}   # overflow = the rest
