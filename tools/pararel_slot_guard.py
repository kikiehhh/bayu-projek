"""One Pararel Story full episode per WITA day; keep release/vision checks unchanged."""
import functools
from datetime import date, datetime, time, timezone, timedelta
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
WITA=timezone(timedelta(hours=8))
ANCHOR=date(2026,12,22)
# Owner moved Nicol7 to 25 Dec and Bayu23 to 26 Dec.
# Keep historical slots, alternate from Nicol on the new anchor.
OWNER_ROTATION_SWITCH=date(2026,12,25)
TEXT="Episode baru Pararel Story pukul 06.00 WITA. Bayu dan Nicol tayang bergantian, satu episode per hari. Jadwal bisa bergeser kalau episode belum siap."

def owner_slot(day):
    anchor=OWNER_ROTATION_SWITCH if day>=OWNER_ROTATION_SWITCH else ANCHOR
    elapsed=(day-anchor).days
    return None if elapsed<0 else ("nicol" if elapsed%2==0 else "bayu")

def lane(series,now,episode):
    if owner_slot(now.date()) != series:
        return "skip"
    clock=now.time()
    if not episode.startswith("short") and time(1,0) <= clock < time(5,45):
        return "full"
    if time(6,0)<=clock<time(10,1):
        return "reconcile"
    return "skip"

def main():
    import drama_auto_publish
    import drama_publish
    now=datetime.now(WITA)
    requested=os.environ.get("EPISODE","").strip()
    if os.environ.get("REPLACE","").strip() or requested.endswith("_fixed"):
        print("Replacement outside standard schedule requires separate operator review.")
        return 0
    what=lane(sys.argv[1],now,requested)
    if what=="skip":
        print("Pararel Story: release outside assigned series and slot.")
        return 0
    os.environ["GATED"]="true"
    if what=="reconcile":
        os.environ["EPISODE"]=requested if requested.startswith("short") and now.time()>=time(6,30) else ""
        # Force the normal short-only path. No new full upload after 06:00.
        if now.time()<time(6,30):
            pub_path=Path("drama_auto/published.json")
            pub=json.loads(pub_path.read_text())
            verified=drama_publish.reconcile_scheduled(pub)
            if len(verified.get("videos",[]))>len(pub.get("videos",[])):
                drama_auto_publish._mark_episode_log(verified)
            return 0
        os.environ["EPISODE"]=requested if requested.startswith("short") else "short"
        return drama_auto_publish.main()
    # Normal scheduler resolves the next eligible episode, using its own QA/order gates.
    os.environ["EPISODE"]=""
    os.environ["AFTER_PRODUCTION"]="true"
    orig=drama_publish.upload
    @functools.wraps(orig)
    def scheduled_upload(token,video,metadata,privacy):
        if not str(metadata.get("episode_id","")).startswith("short"):
            old=str(metadata.get("description",""))
            if TEXT not in old:
                metadata=dict(metadata,description=old[:4600].rstrip()+"\n\n"+TEXT)
        return orig(token,video,metadata,privacy)
    drama_publish.upload=scheduled_upload
    return drama_auto_publish.main()

if __name__=="__main__":
    raise SystemExit(main())
