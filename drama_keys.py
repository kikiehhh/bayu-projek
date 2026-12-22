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


def key_priority():
    """Canonical workflow priority; unset/unknown preserves primary-first behavior."""
    value = os.environ.get("DRAMA_GEMINI_PRIORITY", "").strip().lower()
    if value in {"urgent", "background"}:
        return value
    alias = os.environ.get("DRAMA_KEY_LANE", "").strip().lower()
    return {"urgent": "urgent", "secondary": "background"}.get(alias, "urgent")


def _preferred(names=()):
    return tuple(dict.fromkeys(
        k.strip() for k in (names or os.environ.get("DRAMA_KEY_POOL", "").split(","))
        if isinstance(k, str) and _PAT.fullmatch(k.strip())
    ))


def gemini_key_names(preferred=(), disabled=()) -> list[str]:
    """Use only runner-present keys, distinct by value, with priority-aware fallback."""
    primary = _preferred(preferred)
    disabled = {k.strip() for k in disabled if isinstance(k, str)}
    # Reserve accounts remain untouched by routine jobs, even through overflow.
    if os.getenv("DRAMA_GEMINI_USE_RESERVE","").strip().lower()!="true":
        disabled.update(_preferred(os.getenv("DRAMA_GEMINI_RESERVED_KEYS","GEMINI_API_KEY_13,GEMINI_API_KEY_14").split(",")))

    disabled_values = {os.environ.get(k, "").strip() for k in disabled} - {""}
    found = {k: v.strip() for k, v in os.environ.items()
             if _PAT.fullmatch(k) and k not in disabled and v.strip() and v.strip() not in disabled_values}
    primary_values = {found[k] for k in primary if k in found}
    other = [k for k in sorted(found, key=_order) if k not in primary and found[k] not in primary_values]
    batches = (other, primary) if key_priority() == "background" else (primary, other)
    out, seen = [], set()
    for batch in batches:
        for k in batch:
            if k in found and found[k] not in seen:
                out.append(k)
                seen.add(found[k])
    return out


def gemini_keys(preferred=(), disabled=()) -> list[tuple[str, str]]:
    return [(k, os.environ[k].strip()) for k in gemini_key_names(preferred, disabled)]


def rotate_key_names(names, offset):
    """Vary a rejected take's starting key without crossing the job's priority tiers."""
    def rotate(pool):
        pool = tuple(pool)
        n = offset % len(pool) if pool else 0
        return pool[n:] + pool[:n]
    primary = _preferred()
    if not primary:
        return rotate(names)
    preferred_keys = [k for k in names if k in primary]
    other = [k for k in names if k not in primary]
    batches = (other, preferred_keys) if key_priority() == "background" else (preferred_keys, other)
    return rotate(batches[0]) + rotate(batches[1])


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
    pairs = {tuple(k.split("|", 1)) for k, until in _load().items()
             if isinstance(until, (int, float)) and until > now and "|" in k}
    # Recent runs may have used a different alias for the same credential.
    # Resolve matching runner values in memory only; persisted state stays names-only.
    values = {k: v.strip() for k, v in os.environ.items() if _PAT.fullmatch(k) and v.strip()}
    aliases = set()
    for model, name in pairs:
        value = values.get(name)
        if value:
            aliases.update((model, alias) for alias, other in values.items() if value == other)
    return pairs | aliases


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

