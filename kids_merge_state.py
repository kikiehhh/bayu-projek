#!/usr/bin/env python3
"""Merge local kids_posted.json with origin/<ref> so parallel language jobs can commit safely."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def is_cursor(key: str) -> bool:
    return key == "long_cursor" or key == "short_cursor" or key.endswith("_cursor")


def main() -> int:
    ref = sys.argv[1] if len(sys.argv) > 1 else "main"
    path = Path("kids_posted.json")
    local = json.loads(path.read_text()) if path.is_file() else {}
    subprocess.check_call(["git", "fetch", "-q", "origin", ref])
    try:
        remote = json.loads(subprocess.check_output(["git", "show", f"origin/{ref}:kids_posted.json"], text=True))
    except subprocess.CalledProcessError:
        remote = {}

    out = dict(remote)
    for key in set(remote) | set(local):
        if is_cursor(key):
            out[key] = max(int(remote.get(key) or 0), int(local.get(key) or 0))
    days = dict(remote.get("days") or {})
    for day, slots in (local.get("days") or {}).items():
        merged = dict(days.get(day) or {})
        for slot, rec in (slots or {}).items():
            prev = merged.get(slot) or {}
            if rec and rec.get("id") and not prev.get("id"):
                merged[slot] = rec
            elif rec and rec.get("id") and not prev:
                merged[slot] = rec
            elif slot not in merged:
                merged[slot] = rec
            elif rec and rec.get("id") and prev.get("id") == rec.get("id"):
                merged[slot] = rec
            # if both have different ids, keep the already-published remote record
        days[day] = merged
    out["days"] = days
    # User deleted the old test videos; never restore this list.
    out.pop("pending_delete", None)
    for key, val in local.items():
        if key in {"days", "pending_delete"} or is_cursor(key):
            continue
        if key not in out:
            out[key] = val
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print("merged kids_posted.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
