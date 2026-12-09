"""t874u: running must travel between sets (exit one set, enter the next), never run in place."""
import drama_run_gate as RG


def _sc(bg, actors, beats):
    return dict(bg=bg, actors={c: dict(x=x) for c, x in actors.items()}, beats=beats)


def test_run_in_place_rejected():
    mod = [_sc("gedung_tua", {"bayu": 900, "udin": 1300}, [("run", "bayu", 500, 1.6, False), ("run", "udin", 900, 1.6, False)]),
           _sc("gedung_tua", {"bayu": 900, "udin": 1300}, [("say", "bayu", "capek")])]
    assert any("di tempat" in i for i in RG.check_scenes(mod))


def test_exit_to_same_set_rejected():
    mod = [_sc("gedung_tua", {"bayu": 900}, [("run", "bayu", -260, 1.6, False)]),
           _sc("gedung_tua", {"bayu": 900}, [])]
    assert any("set yang sama" in i for i in RG.check_scenes(mod))


def test_staged_transition_passes():
    mod = [_sc("gedung_tua", {"bayu": 900, "udin": 1300}, [("cam", "wide"), ("run", "bayu", 500, 1.6, False),
                                                           ("run", "udin", 900, 1.6, False), ("wait", 1.6)]),
           _sc("gedung_tangga", {"bayu": 960, "udin": 1540}, [("say", "bayu", "lanjut!")])]
    assert RG.stage_transitions(mod) and RG.check_scenes(mod) == []
    assert all(b[2] < -150 for b in mod[0]["beats"] if b[0] == "run")
    assert mod[1]["actors"]["bayu"]["x"] > 2070 and mod[1]["beats"][1][0] == "run"


def test_script_run_dropped_rejected():
    ep = {"scenes": [{"set": "kos", "steps": [{"do": "run", "who": "bayu"}]}]}
    mod = [_sc("kos", {"bayu": 900}, [("say", "bayu", "lari!")])]
    assert any("dibuang" in i for i in RG.check_scenes(mod, ep))


def test_autofix_marks_next_scene_entry():
    ep = {"scenes": [{"set": "a", "steps": [{"do": "run", "who": "bayu", "distance": 400}]}, {"set": "b"}]}
    RG.autofix(ep)
    assert ep["scenes"][0]["steps"][0]["distance"] >= 2400 and ep["scenes"][1]["run_continuation"]
