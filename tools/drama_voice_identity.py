"""Immutable Bayu / Nicol voice identity and byte-bound recording provenance."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path

POLICY = "bayu-nicol-voice-lock-v1"
CONTRACT = Path(__file__).with_name("drama_voice_contract.json")
REGISTRY = json.loads(CONTRACT.read_text(encoding="utf-8"))
MODEL = REGISTRY["tts_model"]


def _canonical(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def sha256(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def contract_id():
    return hashlib.sha256(_canonical([MODEL, REGISTRY["voices"]])).hexdigest()


def approved_profile(cid):
    if cid in REGISTRY.get("never_cast", []):
        return None
    return REGISTRY["voices"].get(cid) or REGISTRY.get("additional_voices", {}).get(cid)


def check(cid, voice, persona):
    locked = approved_profile(cid)
    if not locked or cid in REGISTRY.get("never_cast", []):
        raise ValueError(f"kunci suara: peran '{cid}' belum punya profil yang disetujui")
    if (voice, persona) != (locked["voice"], locked["voice_style"]):
        raise ValueError(f"kunci suara: roster berbeda dari profil yang disetujui untuk '{cid}'")
    return locked


def synthesis_persona(cid, voice, persona):
    """Keep the locked timbre; apply a separately approved delivery change only to its actor."""
    check(cid, voice, persona)
    return REGISTRY.get("delivery_styles", {}).get(cid, persona)


def exact_line_style(cid, text):
    return REGISTRY.get("exact_line_delivery_styles", {}).get(cid, {}).get(text)


def identity(cid, voice, persona, text, delivery):
    effective_persona = synthesis_persona(cid, voice, persona)
    style = exact_line_style(cid, text)
    if style:
        effective_persona += "\n" + style
    if delivery not in ("normal", "whisper"):
        raise ValueError("invalid delivery")
    values = dict(policy=POLICY, provider="gemini", model=MODEL, character=cid,
                  voice=voice, style_sha256=hashlib.sha256(effective_persona.encode()).hexdigest(),
                  text_sha256=hashlib.sha256(text.encode()).hexdigest(), delivery=delivery)
    return values


def current_render(meta):
    """Check production stamp; this is not permission to approve an old WAV."""
    import re
    return (isinstance(meta, dict) and meta.get("voice_identity_policy") == POLICY
            and meta.get("voice_contract_sha256") == contract_id()
            and bool(re.fullmatch("[0-9a-f]{64}", str(meta.get("voice_takes_sha256", ""))))
            and type(meta.get("voice_identity_lines")) is int and meta["voice_identity_lines"] > 0)


RENDER_FIELDS = ("voice_identity_policy", "voice_contract_sha256", "voice_takes_sha256", "voice_identity_lines")


def same_render_voice(short_meta, full_meta):
    return (current_render(short_meta) and current_render(full_meta)
            and all(short_meta[field] == full_meta[field] for field in RENDER_FIELDS))


def proof_path(wav):
    p = Path(wav)
    return p.with_name(p.name + ".voice.json")


def atomic_bytes(path, data):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{p.name}.", dir=p.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, p)
    finally:
        if os.path.lexists(tmp):
            os.unlink(tmp)


def bind(wav, expected):
    """Called only after pinned synthesis passes existing delivery / transcript QA."""
    p = Path(wav)
    atomic_bytes(proof_path(p), _canonical({**expected, "wav_sha256":sha256(p)})+b"\n")


def matches(wav, expected):
    p = Path(wav)
    try:
        rec = json.loads(proof_path(p).read_text(encoding="utf-8"))
        return isinstance(rec, dict) and all(rec.get(k) == v for k,v in expected.items()) and rec.get("wav_sha256") == sha256(p)
    except (OSError, ValueError, TypeError):
        return False


def archive_previous(wav):
    """Keep earlier assets and any receipt; only remove the working alias."""
    wav = Path(wav)
    if not wav.is_file():
        return
    target = wav.parent / "rejected" / f"{wav.stem}.{time.time_ns()}.identity{wav.suffix}"
    target.parent.mkdir(parents=True, exist_ok=True)
    os.replace(wav, target)
    p = proof_path(wav)
    if p.is_file():
        os.replace(p, proof_path(target))


def copy_verified(source, dest, expected):
    source, dest = Path(source), Path(dest)
    if not matches(source, expected):
        return False
    if source.resolve() == dest.resolve():
        return True
    # Verify the copied bytes against their original receipt, not a freshly
    # invented hash. A crash between replacements yields no accepted identity.
    payload = source.read_bytes()
    receipt = proof_path(source).read_bytes()
    if json.loads(receipt)["wav_sha256"] != hashlib.sha256(payload).hexdigest():
        return False
    if dest.is_file():
        archive_previous(dest)
    atomic_bytes(dest, payload)
    atomic_bytes(proof_path(dest), receipt)
    return matches(dest, expected)


def bank_index(root):
    root = Path(root).resolve()
    by_name = {}
    for receipt in root.rglob("line_*.wav.voice.json"):
        p = receipt.with_name(receipt.name.removesuffix(".voice.json"))
        if "rejected" in p.relative_to(root).parts or not p.resolve().is_relative_to(root):
            continue
        by_name.setdefault(p.name, []).append(p)
    return by_name


def from_bank(index, dest, expected, exclude=None):
    for p in index.get(Path(dest).name, ()):
        if exclude is not None and p.parent.resolve() == Path(exclude).resolve():
            continue
        if copy_verified(p, dest, expected):
            return True
    return False
