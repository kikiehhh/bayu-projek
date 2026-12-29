import ast
import hashlib
import json
import unittest
from pathlib import Path

import drama_crossover_review as CR
import drama_acts as ACT
import drama_master_world as MW
import drama_master_door as MD
from drama_rescue_sequence import validate_episode as validate_rescue

ROOT = Path(__file__).resolve().parents[1]
E = json.loads((ROOT / "drama_auto/episodes/ep26.json").read_text())
MASTER = json.loads((ROOT / E["crossover_master"]["file"]).read_text())
S = E["scenes"]
SH = MASTER["scenes"]
HUMANS = set(CR.HUMANS)
ALL = HUMANS | {"ara_hantu"}

class CrossoverReviewTest(unittest.TestCase):
    def test_held_before_actual_qa(self):
        self.assertFalse(E["render_ready"])
        self.assertTrue(E["owner_review_required"])
        self.assertEqual(E["status"],"held_review")
        with self.assertRaisesRegex(ValueError,"no TTS or render"):
            CR.assert_render_ready(E)
        src=ast.parse((ROOT/"drama_auto_produce.py").read_text())
        for name in ("voices_stage","finish_episode","build_module"):
            fn=next(n for n in src.body if isinstance(n,ast.FunctionDef) and n.name==name)
            first=fn.body[0] if not (isinstance(fn.body[0],ast.Expr) and isinstance(fn.body[0].value,ast.Constant)) else fn.body[1]
            self.assertEqual(ast.unparse(first),"CR.assert_render_ready(ep)")

    def test_published_past_revision_not_affected(self):
        old={"id":"ep25","story_revision":"rescue-crossover-v8-bayu23-owner-long-chase"}
        self.assertIsNone(CR.explicit_group(old,SH[5]))
        CR.assert_render_ready(old)

    def test_every_required_roster_is_preserved_and_fails_closed(self):
        for sc in S:
            if "required_visible_count" in sc:
                g,x=CR.explicit_group(E,sc)
                self.assertEqual(g,sc["cast"])
                self.assertEqual(len(x),len(g))
                self.assertTrue(all(b-a>=280 for a,b in zip(x,x[1:])))
                self.assertTrue(all(150<=v<=1770 for v in x))
                bad=dict(sc,cast=sc["cast"][:-1])
                with self.assertRaisesRegex(ValueError,"do not trim"):
                    CR.explicit_group(E,bad)
        self.assertEqual(set(SH[5]["cast"]),ALL)
        self.assertEqual(set(SH[9]["cast"]),HUMANS|{"tari"})

    def test_exact_shared_source_indices(self):
        self.assertEqual([S[i] for i in E["crossover_master"]["scenes"]],SH)
        self.assertEqual(MASTER["display_episodes"],{"bayu":24,"nicol":9})
        self.assertEqual(len({sc["crossover_beat_id"] for sc in SH}),10)

    def test_rescue_wake_preserved_and_short_points_to_it(self):
        wake=S[E["short"]["scene"]]
        digest=hashlib.sha256(json.dumps(wake,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
        self.assertEqual(digest,"959994fdfe02a98fb643c840c74d5d86e06c52aaad970cbc95e368ace708bc72")
        validate_rescue(E)
        self.assertEqual(S[11]["props_timeline"]["result"],"ara_hantu_holds_doll")
        self.assertTrue(S[9]["ara_without_doll"])
        self.assertFalse(S[12].get("ara_without_doll",False))

    def test_lure_left_hide_then_return_right_walk_distance(self):
        def movement(ss):return [s for sc in ss for s in sc.get("steps",[]) if s.get("do")=="run"]
        self.assertTrue(all(x["direction"]=="left" for x in movement(S[1:4])))
        self.assertEqual(sum(x["distance"] for x in movement(S[1:4])),4800)
        self.assertEqual(S[4]["outage_lights"],{})
        self.assertIn("kaki",S[4]["action"])
        self.assertTrue(all(x["direction"]=="right" for x in movement(S[5:8])))
        self.assertEqual(sum(x["distance"] for x in movement(S[5:8])),4800)
        self.assertNotEqual(S[8]["world"]["location"],"lobby")

    def test_horror_directions_do_not_spawn_unrelated_props(self):
        for sc in S:
            self.assertIsNone(ACT.detect(sc.get('action', '')), sc.get('card'))
        self.assertEqual(ACT.detect('Bayu memancing ikan di kolam'), 'mancing')
        self.assertEqual(ACT.detect('Bayu menyapu lantai dengan sapu'), 'nyapu')

    def test_pinset_ten_second_clock_and_crosscut(self):
        lock,cut,opened=SH[2:5]
        self.assertEqual(lock["props_timeline"]["pinset"],"continuity:nicol8_morgue_pillow")
        self.assertIs(lock["props_timeline"]["no_lockpick_detail"],True)
        self.assertEqual(lock["clock"]["duration_s"],opened["clock"]["end_s"])
        self.assertEqual(cut["clock"]["end_s"],opened["clock"]["start_s"])
        self.assertEqual(cut["external_torch"],{"origin":"right","direction":"left"})
        self.assertEqual(cut["ghost_motion"]["pocong"],"stationary")
        self.assertEqual(cut["ghost_motion"]["doctor"],"right_slow_drag")
        self.assertEqual(len([l for l in cut["lines"] if l["who"]=="pocong_voice"]),2)
        self.assertTrue(opened["door_transition"]["cut_before_ghost_contact"])
        self.assertEqual(opened["door_transition"]["sfx"],"hall_door_open_recorded")

    def test_registered_physical_rear_route_and_actual_plate(self):
        loc=MW.location("hospital","rear_service_exit")
        self.assertEqual(loc["width"],6000)
        self.assertTrue(MW.linked("hospital","morgue_approach","rear_service_exit"))
        self.assertTrue(MW.linked("hospital","rear_service_exit","exterior"))
        self.assertNotEqual(MW.location("hospital","service"),loc)
        MW.validate_episode(E,require_master=True)
        spec=MD.door_spec(SH[2]["world"],"master:exterior")
        self.assertEqual(spec["x"],5100)
        im=MW.view(SH[2]["world"],3400)
        self.assertEqual(im.size,(1920,1080))
        self.assertEqual(im.getpixel((1700+102,500)),(102,116,122)) # leaf color, x5100-offset3400
        self.assertNotEqual(im.getpixel((1600,500)),im.getpixel((1802,500)))
        self.assertEqual(MW.view(SH[3]["world"],1500).size,(1920,1080))

    def test_parking_after_black_transition(self):
        park=SH[5]
        self.assertEqual(park["set"],"rs_parkir")
        self.assertFalse(park["arc_blackout"])
        self.assertEqual(set(park["cast"]),ALL)
        self.assertEqual(park["steps"][0]["direction"],"right")
        self.assertEqual({park["steps"][0]["who"],*park["steps"][0]["with"]},ALL)
        self.assertTrue(all(sc["arc_blackout"] for sc in S[:E["crossover_master"]["scenes"][5]]))

    def test_mother_revealed_by_ara_not_before(self):
        reveal=next(i for i,sc in enumerate(S) if any("Namanya Tari" in l["text"] for l in sc.get("lines",[])))
        self.assertEqual(S[reveal]["card"],"PAMIT ARA")
        line=next(l for l in S[reveal]["lines"] if "Namanya Tari" in l["text"])
        self.assertEqual(line["who"],"ara_hantu")
        self.assertTrue(all("Tari" not in l["text"] for sc in S[:reveal] for l in sc.get("lines",[])))
        self.assertIn("nggak bisa ikut pulang"," ".join(l["text"] for l in S[reveal]["lines"]))

    def test_promise_at_vehicles_and_final_daytime_cafe(self):
        promise,cafe=SH[-2:]
        self.assertEqual(set(promise["cast"]),HUMANS)
        self.assertEqual(promise["appointment"]["time_local"],"11:00")
        self.assertEqual(cafe["time"],"day")
        self.assertIn("BESOK SIANG",cafe["card"])
        self.assertEqual(set(cafe["cast"]),HUMANS|{"tari"})
        self.assertEqual(cafe["story_boundary"],"end_cross_over_before_separate_arcs")
        self.assertEqual(S[-1],cafe)
        self.assertIn("Nicol10",E["next_episode_boundary"]["nicol"])

if __name__=="__main__":
    unittest.main()
