#!/usr/bin/env python3
"""Generate (once) the Gemini voice lines of an episode: one request per character.
Usage: python drama_v3_gen_audio.py drama_episode_kos1 [KEYVAR]"""
import importlib
import sys
import time

import drama_v3_tts as G

ep = importlib.import_module(sys.argv[1])
key = sys.argv[2] if len(sys.argv) > 2 else "GEMINI_API_KEY_2"
for cid, items in ep.lines_by_character().items():
    voice, persona = ep.VOICES[cid]
    texts = [t for t, _ in items]
    dirs = [d for _, d in items]
    st = G.gen_character(cid, voice, persona, dirs, texts, keyvar=key)
    print(cid, voice, len(texts), "lines:", st, flush=True)
    if st == "failed":
        break
    if st == "generated":
        time.sleep(7)
missing = [(c, t) for c, it in ep.lines_by_character().items() for t, _ in it if not G.line_path(c, t).exists()]
print("missing:", missing)
