#!/usr/bin/env python3
"""Generate (once) the Gemini voice lines of an episode: only missing lines, batched per character
(<= 7 lines per request), Whisper-verified. Keys come from the env and are never printed.
Usage: python drama_v3_gen_audio.py drama_episode_kos1_full [KEYVAR ...]"""
import importlib
import sys

import drama_v3_tts as G

ep = importlib.import_module(sys.argv[1])
keys = tuple(sys.argv[2:]) or ("GEMINI_API_KEY_2", "GEMINI_API_KEY_3")
order = sorted(ep.lines_by_character().items(), key=lambda kv: -len(kv[1]))
for cid, items in order:
    voice, persona = ep.VOICES[cid]
    res = G.gen_lines(cid, voice, persona, items, keyvars=keys)
    for t, st, sc in res:
        if st != "cached":
            print(f"{cid:6s} {st:9s} {sc} | {t}", flush=True)
print("requests made:", {k: G.REQUESTS.count(k) for k in set(G.REQUESTS)})
missing = [(c, t) for c, it in ep.lines_by_character().items() for t, _ in it if not G.line_path(c, t).exists()]
print("missing:", len(missing))
for c, t in missing:
    print("  ", c, t)
