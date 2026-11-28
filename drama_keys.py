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
