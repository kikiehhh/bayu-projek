"""Read-only Bayu 21 six-line review guard. Never generates, uploads, or publishes."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile


DESCRIPTOR = Path(__file__).with_name("bayu21_extra_manifest.json")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def manifest_from_handoff(path, rule):
    member = rule["source_member"]
    with zipfile.ZipFile(path) as archive:
        matches = [entry for entry in archive.infolist() if entry.filename == member]
        if len(matches) != 1 or matches[0].file_size > 200_000:
            raise ValueError("wrong or ambiguous private handoff")
        raw = archive.read(matches[0])
    if digest(raw) != rule["source_sha256"]:
        raise ValueError("private source hash mismatch")
    queue = json.loads(raw)["voice_queue_additions"]
    voices = {name: details["count"] for name, details in rule["cast"].items()}
    if Counter(item["who"] for item in queue) != Counter(voices | rule["withheld"]):
        raise ValueError("unexpected role or dialogue count")
    lines = [
        {"who": row["who"], "text": row["text"], "dir": row["direction"]}
        for row in queue if row["who"] in voices
    ]
    if any(not row["text"].strip() or not row["dir"].strip() for row in lines):
        raise ValueError("empty dialogue or direction")
    if len({(row["who"], row["text"]) for row in lines}) != 6:
        raise ValueError("duplicate or incomplete dialogue set")
    episode = {"scenes": [{"lines": lines}]}
    if digest(canonical(episode)) != rule["manifest_sha256"]:
        raise ValueError("six-line manifest hash mismatch")
    return episode


def verify_audio(episode, directory, roster, identity, engine, rule, decode=None):
    """Fail closed if any one take, identity proof, ASR record, or decode is missing."""
    if digest(canonical(episode)) != rule["manifest_sha256"]:
        raise ValueError("six-line manifest hash mismatch")
    if (identity.POLICY, identity.MODEL, identity.contract_id()) != (
        rule["voice_policy"], rule["voice_model"], rule["voice_contract_sha256"]
    ):
        raise ValueError("renderer voice contract changed")
    directory = directory.resolve(strict=True)
    receipts = {}
    for sidecar in directory.glob("*.wav.voice.json"):
        if sidecar.is_symlink():
            raise ValueError("refusing symlink in take bundle")
        item = json.loads(sidecar.read_bytes())
        key = (item.get("character"), item.get("text_sha256"))
        if key in receipts:
            raise ValueError("duplicate audio identity receipt")
        receipts[key] = sidecar.with_name(sidecar.name.removesuffix(".voice.json"))
    asr_path = directory / "asr_verified.json"
    if asr_path.is_symlink():
        raise ValueError("refusing symlink in take bundle")
    asr = json.loads(asr_path.read_bytes())
    names = {p.name for p in directory.glob("*.wav")}
    if len(names) != 6 or len(receipts) != 6 or names != {p.name for p in receipts.values()} or set(asr) != names:
        raise ValueError("expected exactly six WAVs, six receipts, and six ASR records")

    def ffmpeg(wav):
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(wav), "-f", "null", "-"],
                       check=True, capture_output=True)

    for index, row in enumerate(episode["scenes"][0]["lines"], 1):
        who, text = row["who"], row["text"]
        profile = roster[who]
        voice = rule["cast"][who]["voice"]
        if profile["voice"] != voice:
            raise ValueError(f"locked voice mismatch at row {index}")
        expected = identity.identity(who, voice, profile["voice_style"], text, engine.delivery_class(row["dir"]))
        wav = receipts.get((who, digest(text.encode("utf-8"))))
        if wav is None or wav.is_symlink() or not wav.is_file() or not identity.matches(wav, expected):
            raise ValueError(f"voice proof missing or wrong at row {index}")
        receipt = asr[wav.name]
        if receipt.get("ok") is not True or receipt.get("cid") != who or receipt.get("sha") != (
            hashlib.sha1(wav.read_bytes()).hexdigest()[:16]
        ):
            raise ValueError(f"ASR proof missing or stale at row {index}")
        (decode or ffmpeg)(wav)
    return 6


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("handoff", type=Path)
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument("--emit-manifest", action="store_true", help="print private dialogue JSON to stdout")
    commands.add_argument("--verify-audio", type=Path, metavar="TAKE_DIR")
    args = parser.parse_args()
    try:
        rule = json.loads(DESCRIPTOR.read_bytes())
        episode = manifest_from_handoff(args.handoff, rule)
        if args.verify_audio:
            import drama_v3_tts as engine
            from tools import drama_voice_identity as identity
            data = json.loads((DESCRIPTOR.parents[1] / "drama_auto" / "roster.json").read_bytes())
            roster = {entry["id"]: entry for entry in data["cast"]}
            total = verify_audio(episode, args.verify_audio, roster, identity, engine, rule)
            print(f"VOICE PROOF: {total}/6; Pocong Merah excluded; episode not cleared for release")
        elif args.emit_manifest:
            sys.stdout.buffer.write(canonical(episode) + b"\n")
        else:
            print("MANIFEST OK: 6 exact inputs; no voice generation; Pocong Merah excluded")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ImportError,
            zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        if isinstance(exc, ValueError) and type(exc) is ValueError:
            print(f"HELD: {exc}", file=sys.stderr)
        else:
            print(f"HELD: {type(exc).__name__}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
