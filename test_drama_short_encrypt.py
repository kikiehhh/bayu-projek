import io
import json
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path
import drama_short_encrypt as enc

class TestPack(unittest.TestCase):
    def test_private_short_only_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            private = root/"fixture-identity"
            subprocess.run(["age-keygen","-o",str(private)],check=True,stderr=subprocess.DEVNULL)
            key = subprocess.check_output(["age-keygen","-y",str(private)],text=True).strip()
            source, out = root/"source.mp4", root/"cipher"
            source.write_bytes(b"this simulated approved fixture isn't a real video")
            proof={"score_policy":"fixture","voice_proof":{"voice_identity_lines":1}}
            enc.encrypt_short("ep24",source,proof,key,out)
            self.assertEqual(set(out.iterdir()), {out/enc.FILENAME})
            self.assertTrue((out/enc.FILENAME).read_bytes().startswith(enc.AGE_HEADER))
            clear=subprocess.check_output(["age","-d","-i",str(private),str(out/enc.FILENAME)])
            with tarfile.open(fileobj=io.BytesIO(clear)) as tar:
                self.assertEqual(tar.getnames(),["manifest.json","short_ep24.mp4"])
                meta=json.load(tar.extractfile("manifest.json"))
                self.assertEqual((meta["episode"],meta["kind"]),("ep24","reserve-short"))
                self.assertEqual(meta["files"]["short_ep24.mp4"]["sha256"],enc.hash_file(source))
                self.assertEqual(tar.extractfile("short_ep24.mp4").read(),source.read_bytes())

