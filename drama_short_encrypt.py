"""Render against standard pair QA; hand off exactly one verified Short in AGE."""
import argparse
from hashlib import file_digest
from io import BytesIO
import json
import os
from pathlib import Path
import stat
import subprocess
import tarfile
from tempfile import TemporaryDirectory

from bayu_review_drive import production_context, produce_review_pair, voice_review_proof
from bayu_review_encrypted import AGE_HEADER, check_output_directory, check_recipient
from tools import drama_score_policy as score

FILENAME = "reserve-short.tar.age"

def hash_file(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()

def encrypt_short(episode, short, proof, recipient, output):
    check_recipient(recipient)
    check_output_directory(output)
    st = short.lstat()
    if not stat.S_ISREG(st.st_mode) or not st.st_size:
        raise RuntimeError("No fresh, regular Short to encrypt.")
    name = f"short_{episode}.mp4"
    meta = {"kind": "reserve-short", "episode": episode, "score_policy": proof["score_policy"],
            "voice_proof": proof["voice_proof"],
            "files": {name: {"size": st.st_size, "sha256": hash_file(short)}}}
    manifest = json.dumps(meta, sort_keys=True).encode() + b"\n"
    with TemporaryDirectory(prefix="reserve-short-age-", dir=output.parent) as scratch:
        ciphertext = Path(scratch) / FILENAME
        command = ["age", "--encrypt", "--recipient", recipient, "--output", str(ciphertext)]
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL) as pipe:
            try:
                with tarfile.open(fileobj=pipe.stdin, mode="w|") as tar:
                    entry = tarfile.TarInfo("manifest.json")
                    entry.mode, entry.size = 0o600, len(manifest)
                    tar.addfile(entry, BytesIO(manifest))
                    entry = tarfile.TarInfo(name)
                    entry.mode, entry.size = 0o600, st.st_size
                    with short.open("rb") as stream:
                        tar.addfile(entry, stream)
                pipe.stdin.close()
                if pipe.wait():
                    raise RuntimeError("Authenticated AGE encryption failed.")
            finally:
                if pipe.poll() is None:
                    pipe.kill()
                    pipe.wait()
        with ciphertext.open("rb") as encrypted:
            if encrypted.read(len(AGE_HEADER)) != AGE_HEADER:
                raise RuntimeError("Invalid ciphertext header.")
        ciphertext.replace(output / FILENAME)
    if {p.name for p in output.iterdir()} != {FILENAME}:
        raise RuntimeError("Unexpected file in encrypted Short destination.")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--source-sha256", required=True)
    ap.add_argument("--recipient", required=True)
    ap.add_argument("--artifact-dir", required=True, type=Path)
    args = ap.parse_args()
    os.umask(0o077)
    check_recipient(args.recipient)
    check_output_directory(args.artifact_dir)
    cfg, script = production_context(args.episode, os.environ)
    if hash_file(script) != args.source_sha256:
        raise RuntimeError("Source changed between admission and isolated render.")
    full, short, _, _ = produce_review_pair(args.episode, cfg, script)
    meta = script.parents[1] / "meta"
    full_meta = score.read_meta(meta / f"{args.episode}.json")
    short_meta = score.read_meta(meta / f"short_{args.episode}.json")
    if not score.current(full_meta, full) or not score.current(short_meta, short):
        raise RuntimeError("Full master or Short lacks current score proof.")
    proof = {"score_policy": full_meta["score_policy"],
             "voice_proof": voice_review_proof(full_meta, short_meta)}
    encrypt_short(args.episode, Path(short), proof, args.recipient, args.artifact_dir)

if __name__ == "__main__":
    main()

