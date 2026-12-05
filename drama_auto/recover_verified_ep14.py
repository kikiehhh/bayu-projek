"""Restore the exact, previously approved Eps. 12 takes from Actions run #216."""
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE_COMMIT = "7a826a41209a60454222d9256d4a9d0b4e5d7b40"
VERSION = "bt49-v1"
APPROVED = json.loads(r'''[
  {
    "wav": "line_1c07bf1b043d40a8.wav",
    "sha256": "dddfb953fb5d400d5ec9a152c124507c8f8b00229b567143843b4308eeaeb88a",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_12c1d4425f143504.wav",
    "sha256": "d637f904d7b00903d335d339580915fdb96b8888f9a5e3b6b040631984b50857",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_50ee9837e1e929e6.wav",
    "sha256": "9038114c172c69eecebbd1a67693ce86505375bf2399e781f8245a5276efff2c",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_6b90306bd17e114d.wav",
    "sha256": "79f451bf254df8f9cc263605db44c9b1b83141897dfb9a5b5836006342f98d97",
    "verdict": {
      "naturalness": 7,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_76e2f10a662b79f0.wav",
    "sha256": "782717152a13e490cb5958921f6175a9c7f358b3234af0bb7a88d9a2616055ac",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_6ba299405a081365.wav",
    "sha256": "b1057827d32166bee9384107c46719481d045009772132ea45ae44546ead1fed",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_5fb81e958c9ecf06.wav",
    "sha256": "d7eb9dd1b8e8c22f462a73cbcc7a44ccdf15bd56cfa88be4fb4da02acc7dc7f6",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_5603a996141acd54.wav",
    "sha256": "97eedcf13fbafe437586146a7ebabe93f9853dc2b31710887dc165461389888a",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_6a838e554ffa3164.wav",
    "sha256": "90acb453867758d9ed682e093cb85eab164ef1b08166232adeeaf12f654a69a4",
    "verdict": {
      "naturalness": 6,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_7d6aff7c5b57b7d9.wav",
    "sha256": "d0a1e8b5c770a90245e237696087996aa52d16d70cb2234fd4701f6fd2349c27",
    "verdict": {
      "naturalness": 6,
      "robotic": false,
      "emotion_match": false,
      "clipped": false
    }
  },
  {
    "wav": "line_210967d1836845d6.wav",
    "sha256": "aa6e2fc6a5adfd7637f70b2828e1c55c6e1e6f83f12e42b34ba1233b304e9ae6",
    "verdict": {
      "naturalness": 6,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_c48854094f60596a.wav",
    "sha256": "0748e7da2484364ce21be6352ff5dd1d50b437635663679222b429b777a3bfd5",
    "verdict": {
      "naturalness": 7,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_8bc5ff7a5bf8c2b2.wav",
    "sha256": "004ec65a62749245d7c47097e5fdeba43dc2868bc2f574cc5cc795edf3c59a7f",
    "verdict": {
      "naturalness": 7,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_701d13a6cd35d028.wav",
    "sha256": "034737552ded8c6bcbb434eb24aec8a8f004684787a2db1ce64ef27bc84677bd",
    "verdict": {
      "naturalness": 7,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_0087ecc5730b673f.wav",
    "sha256": "a931c5116ad4993d231a962ef95fab523fd5e311876f46bb32483d7b89942bf5",
    "verdict": {
      "naturalness": 6,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_d1ec32fb80bdd494.wav",
    "sha256": "f9604440bd3abac1fc3e0d035f66fc569c84639bc3b70edc8cce3e00485947af",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_fd21d231a4d80118.wav",
    "sha256": "d42f6d83b3fa9d7159c30056bc0f584e6f75988aae389ed799e126a628484bd3",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_4a5205930b96679f.wav",
    "sha256": "a4ae3f76f2d6d8dd50e33defa445c48bb748cbfe2a1acfbf5fbf574fb1a4c432",
    "verdict": {
      "naturalness": 7,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_23ea631cb80b5f61.wav",
    "sha256": "7fb7a93299743728574a9afdfd5c3469ab2fbf90546eca3a748481880401ebeb",
    "verdict": {
      "naturalness": 7,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_2667cc4e41d9fe55.wav",
    "sha256": "f02b992c39598ddf92dbc4f261c63891c1213b279df5a5580b2142e52fe729c3",
    "verdict": {
      "naturalness": 6,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_33c56e68a8641238.wav",
    "sha256": "9211635cc5c4caa8a3873fa064517b5562b51bfd57f91ef7d43c193ebc7e6920",
    "verdict": {
      "naturalness": 7,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_ee772b4817fabd39.wav",
    "sha256": "4c43ed1e4f21de336bb3afcec0bcbdbfe1cbfec085563b08ba57446b031f9bd0",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_77da052955c889b9.wav",
    "sha256": "44c88746bdd8cef7aaf2e1728f29ce67729468d16fdcd78d6fed299c925349d3",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_6995653077cc18ec.wav",
    "sha256": "f1a2cfe2a012465974d7bac60c3ac2a012e55456c2934b133b2fd3b42b2d3a59",
    "verdict": {
      "naturalness": 7,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_6183537209ab117f.wav",
    "sha256": "eaa039fc8f9513333a3784c488ed653daea6b5f908400a64cdcafd8a7096a293",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_34b4c128e4ded76f.wav",
    "sha256": "525d341f2b111182ace353cc8b7fba91b1e60490dafdbf12063a30c71ea364a1",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_4377ea6f3d79a3fa.wav",
    "sha256": "b58adc8c5ef23d8879aca3c85f9ce326060678ebe5eb3d22b09bf976fbc4dace",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_f0188d8f56078fd3.wav",
    "sha256": "c086a7171b5285e9c4c0f960bb8b87c4b2dac15802c1a00e7fb8e080d7c7278c",
    "verdict": {
      "naturalness": 7,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_6f5d786ae2ba40d6.wav",
    "sha256": "2655880edd5e878c09693870b3a7c36055dbfe6488b2de377448fa684e25b5e3",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_5597f3238e25a7dc.wav",
    "sha256": "3fb32a5ddc957ba9adde4505cbc2f22bdde27b66c5ba2db8ce69cea17120545a",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_2b20639db492e109.wav",
    "sha256": "7b900cde38250bfdd433cb77ef22eaf07d9bfd2dc70468239ecd1a1bcdf2666b",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_a485cd4292e5fab8.wav",
    "sha256": "387e45aa2c893889b1a17c31aa931e6ee243b78488144002b7affcbf9f0ccdf9",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_d15d225e7a09c6f0.wav",
    "sha256": "214c5b8ca0751e77853aaec73c6d5c3edf6397b3afa779016f7443756a14cfb0",
    "verdict": {
      "naturalness": 7,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_b8036b42eee6ab17.wav",
    "sha256": "c99c3e5c81c34aaff7219490cbccc397a7f025aedf6203fda958ff623a8cfbaa",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_50cc1bf2fc442100.wav",
    "sha256": "2f420850638d93b4817c4103890f243753cff5adb8c1a6c053f5a54dbf2d1d06",
    "verdict": {
      "naturalness": 7,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  },
  {
    "wav": "line_8369e1b172b16550.wav",
    "sha256": "22361f5739063d2a456e74de11f6f4d465f7574f7ec96c2903a7dc5fdbce9dc5",
    "verdict": {
      "naturalness": 8,
      "robotic": false,
      "emotion_match": true,
      "clipped": false
    }
  }
]''')
DIALOGUE_SHA256 = "171d3844073b4b84407c743a9a8ee4521bf28e6ed4f97e27229f871822197dbf"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def main():
    episode = json.loads((ROOT / "drama_auto/episodes/ep14.json").read_text())
    dialogue = [line for scene in episode["scenes"] for line in scene["lines"]]
    signature = [[line[k] for k in ("who", "text", "emo", "dir")] for line in dialogue]
    if sha256(json.dumps(signature, ensure_ascii=False).encode()) != DIALOGUE_SHA256:
        raise SystemExit("Eps. 12 dialogue changed since the prior audio review")

    audio = ROOT / "drama_assets/v3/audio/ep14"
    cache = ROOT / "drama_cache/producer"
    cache.mkdir(parents=True, exist_ok=True)
    validated = []
    for row, line in zip(APPROVED, dialogue, strict=True):
        relpath = (audio / row["wav"]).relative_to(ROOT).as_posix()
        data = subprocess.check_output(["git", "show", f"{STATE_COMMIT}:{relpath}"], cwd=ROOT)
        if sha256(data) != row["sha256"]:
            raise SystemExit(f"Approved audio differs from the backup: {row['wav']}")
        key = hashlib.sha1(data).hexdigest()[:16]
        verdict_path = cache / f"judge_{VERSION}_{key}_{line['emo']}.json"
        validated.append((audio / row["wav"], data, verdict_path, row["verdict"]))

    for path, data, verdict_path, verdict in validated:
        path.write_bytes(data)
        verdict_path.write_text(json.dumps(verdict, ensure_ascii=False))
    print(f"Restored {len(validated)} audio clips and their original producer verdicts from run #216")


if __name__ == "__main__":
    main()
