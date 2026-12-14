import unittest
import drama_auto_review as review

class SceneWindowTests(unittest.TestCase):
    def setUp(self):
        self.ep={"scenes":[{"set":"room","lines":[{}]},{"set":"alley","kind":"silent"},{"set":"terminal","kind":"silent"},{"set":"terminal","lines":[{}]}]}
        self.marks={"lines":[{"t0":1,"t1":9},{"t0":41,"t1":50}],
            "source_scene_windows":[{"si":0,"bg":"room","t0":0,"t1":10},{"si":1,"bg":"alley","t0":12,"t1":24},
                                    {"si":2,"bg":"terminal","t0":26,"t1":39},{"si":3,"bg":"terminal","t0":40,"t1":55}]}
    def test_silent_scenes_and_title_gaps_are_not_borrowed(self):
        out=review.scene_windows(self.ep,self.marks,55)
        self.assertEqual([(i,t0,t1) for i,t0,t1,*_ in out],[(0,0,10),(1,12,24),(2,26,39),(3,40,55)])
        for _,start,end,_,core in out:
            self.assertTrue(all(start<=t<end for t in review.pick_times(start,end,4,core_end=core,spoken=self.marks["lines"])))
    def test_mismatched_and_incomplete_maps_fail_closed(self):
        self.marks["source_scene_windows"][1]["bg"]="room"
        with self.assertRaises(ValueError):
            review.scene_windows(self.ep,self.marks,55)
        self.marks["source_scene_windows"].pop()
        with self.assertRaises(ValueError):
            review.scene_windows(self.ep,self.marks,55)
    def test_legacy_marks_still_accepted(self):
        self.marks.pop("source_scene_windows")
        self.assertEqual(len(review.scene_windows(self.ep,self.marks,55)),4)
if __name__=="__main__":
    unittest.main()
