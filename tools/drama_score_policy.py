"""Revision proof for Bayu/Nicol assets using the non-legacy background mix."""
import hashlib
import hmac
import json
import re
from pathlib import Path

SCORE_POLICY = "original-underscore-no-legacy-v1"


def read_meta(path):
    try:
        data = json.loads(Path(path).read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def digest(media):
    with Path(media).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def stamp(media):
    return {"score_policy": SCORE_POLICY, "score_media_sha256": digest(media)}


def current(meta, media=None):
    expected = meta.get("score_media_sha256", "")
    if (meta.get("score_policy") != SCORE_POLICY or not isinstance(expected, str)
            or not re.fullmatch(r"[0-9a-f]{64}", expected)):
        return False
    if media is None:
        return True
    try:
        return hmac.compare_digest(expected, digest(media))
    except OSError:
        return False
