import drama_phrase_check as PC


def _ep(i, lines):
    return {"id": i, "arc": {"id": "a"}, "scenes": [{"set": "kos", "cast": [w for w, _ in lines],
                                                     "lines": [{"who": w, "text": t} for w, t in lines]}]}


def test_repeat_and_stale_block_new_script_only():
    old = [_ep("ep01", [("nicol", "Sangarnya pensiun. Muka gue belum.")])]
    assert PC.gate(_ep("ep02", [("nicol", "Gue santai aja, bro.")]), old) == []
    probs = PC.gate(_ep("ep02", [("nicol", "Sangarnya pensiun. Muka gue belum.")]), old)
    assert probs and any("stale" in p or "repeat" in p for p in probs)


def test_never_cast_niko():
    assert any("never" in p for p in PC.gate(_ep("ep03", [("niko", "Halo bro.")]), []))
