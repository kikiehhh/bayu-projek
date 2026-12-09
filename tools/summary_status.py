#!/usr/bin/env python3
"""Print status=<s> and episode=<id> (GITHUB_OUTPUT lines) from drama_out/produce_summary.json."""
import json
import sys

try:
    rows = json.load(open(sys.argv[1]))
except Exception:  # noqa
    rows = []
last = rows[-1] if rows else {}
print(f"status={last.get('status', 'none')}")
print(f"episode={last.get('episode', '')}")
