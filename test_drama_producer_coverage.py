from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np

import drama_producer as P


def verdict(i, **kw):
    return {"id":i,"naturalness":8,"emotion_match":True,"robotic":False,"clipped":False, **kw}


class PartialAudioJudgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.clips = []
        self.ep = {"scenes":[{"lines":[]}]}
        for k in range(3):
            take = self.root/f"line{k}.wav"
            take.write_bytes(b"fixture audio"+bytes([k]))
            self.clips.append((f"s0l{k}", "same", f"Line {k}", "normal", "", take))
            self.ep["scenes"][0]["lines"].append({"who":"same","text":f"Line {k}","emo":"normal"})
        self.audio = (np.zeros(320, dtype=np.float32),16000)

    def assess(self, providers):
        req = []
        def send(parts, *_a, **_kw):
            req.append([p["text"].split(" |")[0] for p in parts if p.get("text","").startswith("id=")])
            answer=providers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return {"clips":answer}
        with patch.object(P,"_gemini_json",side_effect=send), patch.object(P,"_read_wav",return_value=self.audio), \
             patch.object(P.time,"sleep"), patch.object(P,"CACHE",self.root/"cached"):
            out=P.judge_clips(self.clips,{"same":"Cast"},log=lambda *_:None)
        return out,req

    def test_partial_schema_retry_targets_only_missing_and_bad_clips(self):
        out,req=self.assess([[verdict("s0l0"),verdict("s0l1",robotic="false")],
                            [verdict("s0l1"),verdict("s0l2")]])
        self.assertEqual(req,[["id=s0l0","id=s0l1","id=s0l2"],["id=s0l1","id=s0l2"]])
        self.assertTrue(all(P.valid_judgment(x) for x in out.values()))
        self.assertEqual(len(list((self.root/"cached").glob("*.json"))),3)

    def test_outage_uses_existing_key_rotation_once_per_audio_batch(self):
        out,req=self.assess([RuntimeError("model pool throttled")])
        self.assertEqual(len(req),1)
        self.assertTrue(all(x=={"error":"judge_unavailable"} for x in out.values()))

    def test_only_complete_valid_coverage_can_pass(self):
        g=SimpleNamespace(line_path=lambda _cid,t:self.clips[int(t[-1])][-1])
        for rows,expected in [
            ({"s0l0":verdict("s0l0"),"s0l1":{"error":"judge_missing"},"s0l2":{"error":"judge_unavailable"}},False),
            ({"s0l0":verdict("s0l0"),"s0l1":verdict("s0l1",naturalness="8"),"s0l2":verdict("s0l2")},False),
            ({c[0]:verdict(c[0]) for c in self.clips},True),
        ]:
            log=[]
            with patch.object(P,"_read_wav",return_value=self.audio), patch.object(P,"judge_clips",return_value=rows):
                results=P.review_voices(self.ep,self.root,g,{},log=log.append)
            self.assertEqual(results["judge_available"],expected)
            self.assertEqual(results["judge_expected"],3)
            self.assertEqual(results["failing"],[])  # normal heuristic does not excuse missing coverage
            self.assertTrue(log[0].startswith(f"  producer voice coverage: valid={results['judged']} expected=3"))
            self.assertNotIn("fixture",log[0])

    def test_partial_coverage_defers_instead_of_regenerating_uncertain_takes(self):
        status={"failing":["s0l0"],"judged":1,"total":3,"judge_available":False}
        with patch.object(P,"review_actions",return_value={"missing":[]}), \
             patch.object(P,"review_voices",return_value=status), patch.object(P,"fix_voices") as fix:
            result=P.pre_render("ep19",self.ep,self.root,None,{}, {},{},log=lambda *_:None)
        fix.assert_not_called()
        self.assertIn("tidak tersedia",result["hold_reasons"][0])


if __name__=="__main__":
    unittest.main()
