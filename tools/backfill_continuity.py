#!/usr/bin/env python3
"""Backfill episodes_log.json + world continuity (bible timeline/memory/relations) for episodes that were
produced/published outside the normal producer path (e.g. ep15 fixed by hand on 2026-12-09).
Idempotent: an episode already in the log / timeline is left alone. Usage: python tools/backfill_continuity.py ep14 ep15"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
A = ROOT / "drama_auto"


def main(ids):
    import drama_auto_publish as PUB
    import drama_world as Wd
    elog = json.loads((A / "episodes_log.json").read_text())
    have = {r["id"] for r in elog["episodes"]}
    tl = {t.get("ep") for t in (Wd.bible().get("timeline") or [])}
    done = []
    for epid in ids:
        ep = json.loads((A / "episodes" / f"{epid}.json").read_text())
        if epid not in have:
            by = list(dict.fromkeys(l["who"] for s in ep["scenes"] for l in s.get("lines", [])))
            elog["episodes"].append(dict(id=epid, title=ep.get("yt_title") or ep.get("title"), status="ready", cast=by,
                                         sets=[s["set"] for s in ep["scenes"]], summary=ep.get("summary", ""),
                                         cliffhanger=ep.get("cliffhanger", ""), facts=(ep.get("facts") or [])[:6],
                                         arc=ep.get("arc")))
            done.append(f"log+{epid}")
        if epid not in tl:
            Wd.update_after_episode(epid, ep)
            done.append(f"continuity+{epid}")
    elog["episodes"].sort(key=lambda r: r["id"])
    (A / "episodes_log.json").write_text(json.dumps(elog, indent=2, ensure_ascii=False) + "\n")
    pub = json.loads((A / "published.json").read_text())
    PUB._mark_episode_log(pub)      # status/url/public number from published.json
    print(done or "nothing to backfill")


if __name__ == "__main__":
    main(sys.argv[1:])
