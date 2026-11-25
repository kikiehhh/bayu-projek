"""Check every song: words pronounceable, syllables per line within the 2-bar budget."""
import sys
import kids_sing
from kids_songs import SONGS
from kids_songs_en import SONGS_EN
import re
bad = 0
for lib, lang in ((SONGS, "id"), (SONGS_EN, "en")):
    ids = set()
    for s in lib:
        assert s["id"] not in ids, s["id"]; ids.add(s["id"])
        assert len(s["verses"]) == 3 and all(len(v) == 4 for v in s["verses"]) and len(s["chorus"]) == 4, s["id"]
        for line in [l for v in s["verses"] for l in v] + s["chorus"]:
            n = 0
            for w in re.sub(r"[^a-zA-Z' ]", " ", line).split():
                try:
                    k = len(kids_sing.syllables(w, lang))
                except KeyError as e:
                    print(lang, s["id"], "MISSING", w); bad += 1; k = 1
                n += k
            if n > 14 or n < 3:
                print(lang, s["id"], f"{n} syllables:", line); bad += 1
    print(lang, len(lib), "songs")
sys.exit(1 if bad else 0)
