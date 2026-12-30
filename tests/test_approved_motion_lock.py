import unittest
from drama_motion_lock import apply_approved_run, future_episode, REFERENCE_HZ, OFFSETS, reference_world_speed
class MotionTests(unittest.TestCase):
 def test_reference_at_exact_speed(self):
  for name in ("bayu","suzuki","nicol","iqbal","udin","ara_hantu","new_human"):
   for direction in (-1,1):
    s={"running":True,"pose":"walk","dirn":direction,"hands":((1,2),(3,4)),"arm_free":(False,True)}
    self.assertTrue(apply_approved_run(s,name,{"lower":"pants"},2.,2*reference_world_speed({"lower":"pants"}),{"series":"Kisah Nicol","epid":"ep09"}))
    self.assertTrue(s["articulated_run"] and s["access_sprint"])
    self.assertAlmostEqual(s["phase"],2*REFERENCE_HZ+OFFSETS.get(name,((sum(map(ord,name))%4)*.12)))
    self.assertEqual(s["dirn"],direction);self.assertEqual(s["hands"],((1,2),(3,4)));self.assertEqual(s["arm_free"],(False,True))
 def test_special_motion_exempt(self):
  for cid,cast in (("suster_ngesot",{"ngesot":True}),("pocong_merah",{"pocong_wrap":True}),("tuyul_putih",{}),("special",{"special_motion":True})):
   s={"running":True,"pose":"walk","phase":.3};old=dict(s)
   self.assertFalse(apply_approved_run(s,cid,cast,2,612,{"series":"Bayu Vlog","epid":"ep26"}));self.assertEqual(s,old)
 def test_no_old_or_unknown_episode_changes(self):
  for metadata in ({"series":"Bayu Vlog","epid":"ep25"},{"series":"Kisah Nicol","epid":"ep08"},{"series":"Unknown","epid":"ep99"},{}):
   self.assertFalse(future_episode(metadata))
   s={"running":True,"pose":"walk","phase":.8}
   self.assertFalse(apply_approved_run(s,"bayu",{"lower":"pants"},1,306,metadata));self.assertEqual(s["phase"],.8)
 def test_distance_not_wall_time(self):
  s={"running":True,"pose":"walk","phase":0}
  apply_approved_run(s,"bayu",{"lower":"pants"},6.,reference_world_speed({"lower":"pants"}),{"series":"Bayu Vlog","epid":"ep26"})
  self.assertAlmostEqual(s["phase"],1.35)
 def test_calibrate_sole_at_actual_scale(self):
  for ppu in (5.35,6.4):
   for h in (.8,.99,1.03,1.2):
    cast={"lower":"pants","height":h};speed=reference_world_speed(cast,ppu)
    self.assertAlmostEqual(speed*(.38/1.35),8.4*ppu*h)
    s={"running":True,"pose":"walk","phase":0}
    self.assertTrue(apply_approved_run(s,"bayu",cast,3.,speed*3,{"series":"Bayu Vlog","epid":"ep26"},ppu))
    self.assertAlmostEqual(s["phase"],3*REFERENCE_HZ)
 def test_walk_or_stand_preserved(self):
  for s in ({"running":False,"pose":"walk","phase":.7},{"running":False,"pose":"stand"}):
   old=dict(s)
   self.assertFalse(apply_approved_run(s,"iqbal",{"lower":"pants"},4,123,{"series":"Bayu Vlog","epid":"ep30"}));self.assertEqual(s,old)
if __name__=="__main__":unittest.main()
