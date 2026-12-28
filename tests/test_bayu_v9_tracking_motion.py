"""Zero-Gemini motion regressions on actual V9/V10 authored stages and camera helpers.

Full pixel preflight remains the required separate gate in production; these
checks prove the prior false rejection and actual group-coordinate bug locally.
"""
import ast
from copy import deepcopy
import json
import math
from pathlib import Path
import sys
import types
import unittest

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
import drama_auto_stage as ST
import drama_master_world as MW
import drama_rig as R
import drama_run_gate as RG
import drama_zones as Z

EP=json.loads((ROOT/"drama_auto/episodes/ep25.json").read_text())
GROUP=("bayu","suzuki","nicol","iqbal","ara_hantu")
WIDTH=MW.location("hospital","morgue_approach")["width"]

def extracted(path, names, namespace):
    tree=ast.parse((ROOT/path).read_text())
    f=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
    if {n.name for n in f}!=set(names):raise AssertionError(f"missing real renderer helpers: {names}")
    exec(compile(ast.Module(body=f,type_ignores=[]),str(path),"exec"),namespace)
    return types.SimpleNamespace(**namespace)

YN={"R":R,"W":1920,"H":1080,"PPU":6.4}
Y=extracted("drama_yt.py", {"walk_profile","actor_x","actor_y","walking","_ep25_chase_route",
             "_ep25_pair_camera","_ep25_project","camera","body_half_width"},YN)
SN={"OVERLAP_MAX":.15,"OVERLAP_MIN_DUR":.5}
SP=extracted("drama_satpam.py",{"check_compiled","Y_speaker"},SN)

def authored_actor_stage(i):
    source=EP["scenes"][i]
    raw=source["pos"]
    pos=RG.ep25_tracking_group_positions(source,WIDTH) if source.get("hospital_follow_group") else dict(zip(raw,Z.pack_xs(source["set"],list(raw.values()))))
    ST.CUR_MASTER[0]=source["world"]
    ST.CUR_SET[0]=source["set"]
    occ=deepcopy(pos)
    beats=ST.steps_to_beats(source.get("steps") or [],pos,lambda c:"idle",lambda c,g:None,occ,max_total=12.)
    return {"kind":"scene","source_scene":i,"idx":i,"bg":source["set"],"world":source["world"],
            "hospital_follow_group":bool(source.get("hospital_follow_group")),
            "horror_v8_visuals":True,
            "actors":{c:{"x":x,"x0":x,"y":934.} for c,x in pos.items()},
            "beats":beats}

def motion_trace(i):
    scene=authored_actor_stage(i)
    duration=max((float(b[3]) for b in scene["beats"] if b[0] in ("run","walk")),default=3.)
    scene.update(t0=0.,t1=duration+.15,walks={c:[] for c in scene["actors"]},runs={},speaking=[])
    for b in scene["beats"]:
        if b[0] not in ("run","walk"):continue
        _,c,x,dur,*_=b
        scene["walks"][c].append((0.,float(dur),scene["actors"][c]["x0"],float(x)))
        if b[0]=="run":scene["runs"][c,0.]=True
    return scene

def positions(sc,t):
    off=MW.camera_offset(sc["world"],sc,t,Y.actor_x)
    return {c:off+Y.actor_x(sc,c,t) for c in sc["actors"]}

class MotionGateTests(unittest.TestCase):
    def test_exact_owner_revision_canon(self):
        self.assertEqual(len(EP["scenes"]),39)
        self.assertEqual(sum(len(s.get("lines",[])) for s in EP["scenes"]),105 if EP.get("owner_review_revision")=="V10" else 97)
        MW.validate_episode(EP,require_master=True)

    def test_scene25_terminal_run_is_real(self):
        sc=EP["scenes"][25]
        actual=authored_actor_stage(25)
        nxt=authored_actor_stage(26)
        v10=EP.get("owner_review_revision")=="V10"
        if v10:self.assertEqual(actual["world"]["end_offset"],28440)
        else:self.assertNotIn("end_offset",actual["world"])
        self.assertTrue(RG._ep25_world_run(sc,actual,nxt))
        trace=motion_trace(25);duration=5. if v10 else 3.
        self.assertEqual(positions(trace,duration),{"bayu":29570.,"suzuki":30060.})
        dist=1530. if v10 else 530.
        self.assertEqual({c:positions(trace,duration)[c]-positions(trace,0.)[c] for c in trace["actors"]},
                         {"bayu":dist,"suzuki":dist})
        broken=deepcopy(actual)
        broken["beats"]=[tuple(list(b[:2])+[broken["actors"][b[1]]["x"]]+list(b[3:])) if b[0]=="run" else b for b in broken["beats"]]
        self.assertFalse(RG._ep25_world_run(sc,broken,nxt))
        self.assertFalse(RG._ep25_world_run(sc,actual,authored_actor_stage(24)))

    def test_guard_reveal_has_real_continuous_effects(self):
        if EP.get("owner_review_revision")!="V10":self.skipTest("V10-specific guard staging")
        s=EP["scenes"][32]; ST.CUR_MASTER[0]=s["world"];ST.CUR_SET[0]=s["set"]
        b=ST.steps_to_beats(s["lines"][0]["before"],s["pos"],lambda c:"idle",lambda c,g:None,max_total=10.)
        fx=[x for x in b if x[0]=="fx" and x[1]=="ghost"]
        self.assertEqual(len(fx),3)
        self.assertEqual({x[-1]["variant"] for x in fx},{"kuntilanak","pocong_merah","sundel_bolong_merah"})
        self.assertTrue(all(x[-1]["v10_rescue_pursuit"] for x in fx))
        self.assertTrue(any(x[0]=="fx" and x[1]=="flicker" and x[2]=="iqbal" for x in b))
        self.assertTrue(any(x==("sfx","ghost_reveal") for x in b))
        self.assertFalse(any(x[0]=="wait" and x[1]>=6. for x in b))
        self.assertTrue(next(x[-1] for x in fx if x[-1]["variant"]=="pocong_merah")["pocong_hop_exit"])

    def test_group_retreat_actual_stage_and_join(self):
        raw=EP["scenes"][33]["pos"]
        # Reproduce the former real stage bug: static packing squashes 380px gaps.
        self.assertEqual(Z.pack_xs("rs_lorong",list(raw.values())),[520.,850.,1180.,1510.,1840.])
        self.assertEqual(RG.ep25_tracking_group_positions(EP["scenes"][33],WIDTH),
                         {c:float(raw[c]) for c in GROUP})
        for i in (33,34):
            sc=EP["scenes"][i]
            actual=authored_actor_stage(i)
            nxt=authored_actor_stage(i+1)
            self.assertTrue(RG._ep25_group_world_run(sc,actual,nxt),i)
            broken=deepcopy(actual)
            broken["actors"]["ara_hantu"]["x"]-=1
            self.assertFalse(RG._ep25_group_world_run(sc,broken,nxt),i)
            broken=deepcopy(actual)
            broken["world"]["end_offset"]+=1
            self.assertFalse(RG._ep25_group_world_run(sc,broken,nxt),i)
            broken=deepcopy(actual)
            broken["beats"]=[b for b in broken["beats"] if not (b[0]=="run" and b[1]=="ara_hantu")]
            self.assertFalse(RG._ep25_group_world_run(sc,broken,nxt),i)
            broken=deepcopy(nxt)
            broken["actors"]["nicol"]["x"]+=1
            self.assertFalse(RG._ep25_group_world_run(sc,actual,broken),i)

    def test_group_projection_and_actual_qa_geometry(self):
        scenes=[]
        for i in (29,30,31,33,34):
            trace=motion_trace(i)
            scenes.append(trace)
            starts=positions(trace,0.)
            duration=trace["t1"]-.15
            ends=positions(trace,duration)
            displacement=-1050. if i in (33,34) else (1066. if i==29 else 1067.)
            for c in GROUP:
                self.assertAlmostEqual(ends[c]-starts[c],displacement,places=5)
                for t in (.05,.2*duration,.4*duration,.6*duration,.8*duration,duration-.05):
                    x=Y.actor_x(trace,c,t)
                    projected,_,z=Y._ep25_project(trace,t,x,934.)
                    half=z*Y.body_half_width(c,trace)
                    self.assertLessEqual(half,projected)
                    self.assertLessEqual(projected+half,Y.W)
                    walking,d,_,_,_=Y.walking(trace,c,t)
                    self.assertTrue(walking)
                    self.assertAlmostEqual(d,abs(positions(trace,t)[c]-starts[c]),places=5)
            if i in (29,30,33,34):
                self.assertEqual(ends,positions(motion_trace(i+1),0.))
        problems,stats=SP.check_compiled({"scenes":scenes},Y)
        self.assertFalse(problems,problems)
        self.assertGreater(stats["frames"],0)
        self.assertEqual(stats["overlap_events"],0)
        self.assertEqual(stats["halfcut_frames"],0)

if __name__=="__main__":unittest.main()
