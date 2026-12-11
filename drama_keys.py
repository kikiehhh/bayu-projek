"""Gemini key discovery for the drama automation.

Every env var named GEMINI_API_KEY, GEMINI_API_KEY_2, GEMINI_API_KEY_3 ... GEMINI_API_KEY_<N> (any N) is
picked up automatically, so keys from extra accounts only need to be added as GitHub secrets with that name.
The workflow step "Collect Gemini keys" copies every GEMINI_API_KEY* secret into the job env; this module
only reads os.environ. Key VALUES are never printed (only the variable names)."""
from __future__ import annotations

import os
import re

_PAT = re.compile(r"^GEMINI_API_KEY(?:_(\d+))?$")


def _order(name: str):
    m = _PAT.match(name)
    n = int(m.group(1)) if m and m.group(1) else 0
    return (n == 0, n)          # numbered keys first (2,3,4...), the original unnumbered key last


def gemini_key_names(preferred=(), disabled=()) -> list[str]:
    """Names of all usable Gemini key env vars. `preferred` (e.g. config tts_keys) go first in that order,
    then every other GEMINI_API_KEY* found in the environment. `disabled` names are skipped."""
    found = [k for k, v in os.environ.items() if _PAT.match(k) and v.strip()]
    found.sort(key=_order)
    out = []
    for k in list(preferred) + found:
        if k in found and k not in out and k not in disabled:
            out.append(k)
    return out


def gemini_keys(preferred=(), disabled=()) -> list[tuple[str, str]]:
    return [(k, os.environ[k].strip()) for k in gemini_key_names(preferred, disabled)]


# ---------------------------------------------------------------- t867u: persisted quota cooldowns
# Only explicit daily limits last until the configured reset (16:00 WITA =
# 08:00 UTC). It is written to drama_auto/key_cooldown.json (committed with the run state) so the next run
# skips it instead of burning requests. Only env var NAMES are stored, never key values.
import json as _json
import time as _time
from pathlib import Path as _Path

COOLDOWN = _Path(os.environ.get("DRAMA_KEY_COOLDOWN") or (_Path(__file__).resolve().parent / "drama_auto" / "key_cooldown.json"))
RESET_UTC_HOUR = 8


def next_reset(now=None):
    now = _time.time() if now is None else now
    day = int(now // 86400) * 86400
    r = day + RESET_UTC_HOUR * 3600
    return r if r > now else r + 86400


def _load():
    try:
        return _json.loads(COOLDOWN.read_text())
    except Exception:  # noqa
        return {}


def cooled_pairs(now=None):
    now = _time.time() if now is None else now
    return {tuple(k.split("|", 1)) for k, until in _load().items() if until > now and "|" in k}


def quota_delay(body, retry_after=None):
    """None means daily. Unknown 429s get a temporary cooldown."""
    low = body.lower()
    if re.search(r"per[ _-]*day|daily|\brpd\b", low):
        return None
    delays = re.findall(r'(?:retry in |retrydelay"\s*:\s*")([0-9]+(?:\.[0-9]+)?)s', low)
    if str(retry_after).isdigit():
        delays.append(retry_after)
    return max(1, int(max(map(float, delays))) + 1) if delays else 60


def mark_exhausted(model, keyvar, now=None, delay=None):
    d = {k: v for k, v in _load().items() if v > (_time.time() if now is None else now)}
    d[f"{model}|{keyvar}"] = next_reset(now) if delay is None else (_time.time() if now is None else now) + delay
    try:
        COOLDOWN.parent.mkdir(parents=True, exist_ok=True)
        COOLDOWN.write_text(_json.dumps(d, indent=1, sort_keys=True))
    except OSError:
        pass
