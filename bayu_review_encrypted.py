"""Package a QA-passed Bayu pair for its owner without any public plaintext."""
from __future__ import annotations

import argparse
from contextlib import suppress
from hashlib import file_digest
from io import BytesIO
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tarfile
from tempfile import TemporaryDirectory

from bayu_review_drive import production_context, produce_review_pair, voice_review_proof

AGE_HEADER = b"age-encryption.org/v1\n"
RECIPIENT = re.compile(r"age1[023456789acdefghjklmnpqrstuvwxyz]{58}\Z")
CIPHERTEXT = "bayu-review.tar.age"


def check_recipient(value):
    if not isinstance(value, str) or not RECIPIENT.fullmatch(value):
        raise RuntimeError("Input must be one native age public recipient, not an identity or a key file")
    # Have age validate its checksum and refuse invalid recipient values before production.
    subprocess.run(["age", "--encrypt", "--recipient", value], input=b"",
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)


def check_output_directory(out):
    if out.is_symlink() or (out.exists() and (not out.is_dir() or any(out.iterdir()))):
        raise RuntimeError("Encrypted artifact destination must be a new or empty directory")
    out.mkdir(mode=0o700, parents=False, exist_ok=True)


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def secure_package(epid, full, short, recipient, out, voice_proof):
    check_output_directory(out)
    paths = {f"{epid}.mp4": Path(full), f"short_{epid}.mp4": Path(short)}
    manifest = {"episode": epid, "score_policy": "lorong-nada-gesek-horror-only-v3",
                "voice_proof": voice_review_proof(voice_proof, voice_proof), "files": {}}
    for name, path in paths.items():
        if not stat.S_ISREG(path.lstat().st_mode) or path.stat().st_size == 0:
            raise RuntimeError("Package requires two fresh, regular, non-empty media files")
        manifest["files"][name] = {"sha256": digest(path), "size": path.stat().st_size}
    buf = json.dumps(manifest, sort_keys=True, indent=2).encode("utf-8") + b"\n"
    # Stream plaintext tar directly to age stdin; no plaintext archive is written.
    # Only after a successful age process is ciphertext promoted to the sole artifact path.
    with TemporaryDirectory(prefix="bayu-age-", dir=out.parent) as scratch:
        encrypted = Path(scratch) / CIPHERTEXT
        args = ["age", "--encrypt", "--recipient", recipient, "--output", str(encrypted)]
        with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL) as process:
            try:
                with tarfile.open(fileobj=process.stdin, mode="w|") as package:
                    info = tarfile.TarInfo("manifest.json")
                    info.size, info.mode = len(buf), 0o600
                    package.addfile(info, BytesIO(buf))
                    for name, path in paths.items():
                        info = tarfile.TarInfo(name)
                        info.size, info.mode = path.stat().st_size, 0o600
                        with path.open("rb") as source:
                            package.addfile(info, source)
                process.stdin.close()
                if process.wait() != 0:
                    raise RuntimeError("Authenticated age encryption failed")
            finally:
                if process.poll() is None:
                    process.kill()
                    with suppress(BrokenPipeError):
                        process.stdin.close()
                    process.wait()
        with encrypted.open("rb") as f:
            if f.read(len(AGE_HEADER)) != AGE_HEADER:
                raise RuntimeError("age output has no encrypted envelope")
        encrypted.replace(out / CIPHERTEXT)
    if set(p.name for p in out.iterdir()) != {CIPHERTEXT}:
        raise RuntimeError("Unexpected files in artifact directory")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--recipient", required=True)
    ap.add_argument("--artifact-dir", required=True, type=Path)
    args = ap.parse_args()
    os.umask(0o077)
    check_recipient(args.recipient)
    check_output_directory(args.artifact_dir)
    cfg, script = production_context(args.episode, os.environ)
    full, short, _, _ = produce_review_pair(args.episode, cfg, script)
    from tools import drama_score_policy as score

    meta_dir = script.parents[1] / "meta"
    proof = voice_review_proof(score.read_meta(meta_dir / f"{args.episode}.json"),
                               score.read_meta(meta_dir / f"short_{args.episode}.json"))
    secure_package(args.episode, full, short, args.recipient, args.artifact_dir, proof)


if __name__ == "__main__":
    main()

