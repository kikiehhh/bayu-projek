"""Actual FFmpeg cache regression; no external service, no production files."""
import json, os, tempfile, unittest
from pathlib import Path
from drama_scene_cache import render_visual, frame_groups, digest, dependency_fingerprint, scene_key, file_hash

class CacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.p=Path(self.tmp.name)
        self.repo=self.p/"repo"; self.repo.mkdir()
        (self.repo/"drama_dummy.py").write_text("# original")
        self.cache=self.p/"cache"; self.calls=[]
        self.ep={"scenes":[{"kind":"scene","t0":0.,"t1":.29,"value":1},
                           {"kind":"scene","t0":.29,"t1":.66,"value":2},
                           {"kind":"scene","t0":.66,"t1":1.,"value":3}],
                 "meta":{"logo":"test"}}
    def tearDown(self): self.tmp.cleanup()
    def render(self,i):
        self.calls.append(i)
        return bytes((i*11%256,30,80))*64*48
    def go(self):
        self.calls.clear()
        return render_visual(self.ep,self.p/"final.mp4",0,24,64,48,24,self.render,None,self.repo,self.cache,{"cast":"test"},lambda *_:None)
    def test_real_ffmpeg_hit_miss_corruption_and_renderer_change(self):
        groups=list(frame_groups(self.ep["scenes"],0,24,24))
        self.assertEqual(groups,[(0,0,7),(1,7,16),(2,16,24)])
        self.assertEqual(self.go(),{"hits":0,"misses":3,"frames":24})
        self.assertEqual(self.calls,list(range(24)))
        self.assertEqual(self.go()["hits"],3); self.assertEqual(self.calls,[])
        # Only edited scene changes; adjacent wipe timing didn't move.
        self.ep["scenes"][1]["value"]=99
        self.assertEqual(self.go(),{"hits":2,"misses":1,"frames":24})
        self.assertEqual(self.calls,list(range(7,16)))
        # Alter the exact first-scene clip and ensure decode + checksum refuses it.
        deps=dependency_fingerprint(self.repo,{"cast":"test"})
        key=scene_key(self.ep,0,0,7,64,48,24,deps)
        (self.cache/(key+".mp4")).write_bytes(b"truncated")
        self.assertEqual(self.go(),{"hits":2,"misses":1,"frames":24})
        self.assertEqual(self.calls,list(range(7)))
        # Renderer code changes force all misses, no unsafe cross-version reuse.
        (self.repo/"drama_dummy.py").write_text("# changed")
        self.assertEqual(self.go()["misses"],3)
    def test_timing_invalidates_adjacent_wipe(self):
        deps="test"
        a=scene_key(self.ep,0,0,7,64,48,24,deps)
        self.ep["scenes"][1]["t0"]+=.001
        self.assertNotEqual(a,scene_key(self.ep,0,0,7,64,48,24,deps))

if __name__=="__main__": unittest.main()
