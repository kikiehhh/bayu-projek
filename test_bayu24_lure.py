"""Offline timeline/visible-dependency regression for held Bayu24. No TTS/render/upload."""
import unittest
from unittest.mock import patch
import drama_yt as renderer
from drama_soundscape import allowed_cues

START = ("music", "dj_funkot_ugal", 1.15, "loop", 0, "", 8)
STOP = ("music", None, 0, "loop", 0, "", 0)

def fixture():
    beats = [[START, ("wait", 8.)], [("wait", 10.)], [("wait", 10.)],
             [("wait", 10.)], [("wait", 2.), STOP, ("set", "suzuki", {"prop": None}), ("wait", 4.)]]
    return [dict(bg="rs_lorong", source_scene=i,
                 actors={"bayu":{"x":620}, "suzuki":{"x":1010, "prop":"phone"}},
                 beats=b) for i,b in enumerate(beats)]

class Lure(unittest.TestCase):
    def setUp(self):
        self.old = dict(renderer.EPMETA)
    def tearDown(self):
        renderer.EPMETA.clear()
        renderer.EPMETA.update(self.old)
    def compile(self, x, ep="ep26"):
        renderer.EPMETA.update(epid=ep, series="Bayu Vlog")
        return renderer.compile_episode(x)
    def test_long_lure_is_not_cut_by_scene_or_thirty_seconds(self):
        p=self.compile(fixture())
        c=list(allowed_cues(p))
        self.assertEqual(len(c),1)
        self.assertGreater(c[0]["t1"],30)
        self.assertEqual(c[0]["t1"],p["cues"][1]["t0"])
    def test_missing_stop(self):
        x=fixture(); x[4]["beats"].remove(STOP)
        with self.assertRaises(ValueError): self.compile(x)
    def test_replacement(self):
        x=fixture(); x[2]["beats"].insert(0,START)
        with self.assertRaises(ValueError): self.compile(x)
    def test_missing_chase(self):
        x=fixture(); x.pop(2)
        with self.assertRaises(ValueError): self.compile(x)
    def test_wrong_prop(self):
        x=fixture(); x[2]["actors"]["suzuki"]["prop"]="senter"
        with self.assertRaises(ValueError): list(allowed_cues(self.compile(x)))
    def test_phone_put_away_even_briefly(self):
        x=fixture(); x[1]["beats"].extend([("set","suzuki",{"prop":None}),("wait",.1)])
        with self.assertRaises(ValueError): list(allowed_cues(self.compile(x)))
    def test_authored_carry_through_run_and_stop(self):
        x=fixture()
        for i,sc in enumerate(x):
            sc["bait_phone_carry"]=True
            sc["actors"]["suzuki"]["prop"]=None
            if i<4: sc["outage_lights"]={"suzuki":"torch","bayu":"phone"}
        x[1]["beats"]=[("run","suzuki",750,3,False),("run","bayu",350,3,True),
                       ("set","suzuki",{"prop":None}),("wait",7.)]
        p=self.compile(x)
        cue=list(allowed_cues(p))[0]
        s=p["scenes"][1]
        draw=renderer.R.draw_character
        seen=[]
        def capture(fr,cid,ppu,fx,fy,st):
            if cid=="suzuki": seen.append((st.get("prop"),st.get("bait_phone_left"),st.get("running")))
            return draw(fr,cid,ppu,fx,fy,st)
        with patch.object(renderer.R,"draw_character",side_effect=capture):
            for u in (.2,1.1,2.5):
                self.assertEqual(renderer.render_scene(s["t0"]+u,s).size,(1920,1080))
        self.assertEqual(len(seen),3)
        self.assertTrue(all(a in ("senter","senter_left") and b and c for a,b,c in seen))
        a=p["scenes"][4]["actors"]["suzuki"]["prop"]
        self.assertEqual(a.at(cue["t1"]-.01),"phone")
        self.assertIsNone(a.at(cue["t1"]+.01))
        seen.clear()
        with patch.object(renderer.R,"draw_character",side_effect=capture):
            renderer.render_scene(cue["t1"]-.3,p["scenes"][4])
            renderer.render_scene(cue["t1"]+.3,p["scenes"][4])
        self.assertEqual(seen,[(None,True,None),(None,None,None)])
    def test_lights_and_song_stop_together_actual_frames(self):
        import numpy as np
        x=fixture()
        for sc in x:
            sc["bait_phone_carry"]=True
            sc["actors"]["suzuki"]["prop"]=None
            sc["outage_lights"]={"suzuki":"torch","bayu":"phone"}
            sc["arc_blackout"]=True
        x[4]["bait_lights_off_at_stop"]=True
        p=self.compile(x)
        cue=list(allowed_cues(p))[0]
        s=p["scenes"][4]; t=cue["t1"]
        self.assertEqual(s["bait_lights_off_time"],t)
        f1=renderer.render_scene(t-.12,s); f2=renderer.render_scene(t+.12,s)
        # Actual pixel luminance, exclude subtitle and channel logo regions.
        a=np.asarray(f1)[150:900,200:1750,:].mean()
        b=np.asarray(f2)[150:900,200:1750,:].mean()
        self.assertGreater(a,b*1.20)
        self.assertGreater(b,0.)  # approved faint dark ambience remains
    def test_missing_lamp_rejected(self):
        x=fixture()
        for sc in x:sc["bait_phone_carry"]=True
        x[4]["bait_lights_off_at_stop"]=True
        x[4]["outage_lights"]={"bayu":"phone"}
        with self.assertRaises(ValueError):self.compile(x)
    def test_light_stop_marker_without_phone_rejected(self):
        x=fixture();x[4]["bait_lights_off_at_stop"]=True
        with self.assertRaises(ValueError):self.compile(x)
    def test_missing_carry_marker_holds(self):
        x=fixture()
        for i,sc in enumerate(x):
            sc["actors"]["suzuki"]["prop"]=None
            if i!=2: sc["bait_phone_carry"]=True
        with self.assertRaises(ValueError): list(allowed_cues(self.compile(x)))
    def route_fixture(self):
        import json
        import drama_auto_stage as stage
        from pathlib import Path
        root=Path(__file__).parent
        path=root/"drama_auto/episodes/ep26.json"
        if not path.exists():path=root/"ep26-phone.json"
        source=json.loads(path.read_text())
        x=fixture()
        for i in range(1,8):
            sc=source["scenes"][i]
            pos=sc["pos"]
            if i==4:
                beats=[("wait",2.),STOP,("set","suzuki",{"prop":None}),("set","bayu",{"pose":"sit"}),("wait",.6),("set","suzuki",{"pose":"sit"}),("wait",7.2),("set","bayu",{"pose":"stand"}),("wait",.6),("set","suzuki",{"pose":"stand"}),("wait",.6)]
            else:
                stage.CUR_MASTER[0]=sc["world"]
                beats=stage.steps_to_beats(sc["steps"],pos,lambda _:"idle",lambda *_:None,dict(pos))
            compiled=dict(bg=sc["set"],source_scene=i,actors={c:{"x":v,"prop":None} for c,v in pos.items()},
                          beats=beats,world=sc["world"],arc_blackout=True,bait_pair_world=True,
                          outage_lights=sc["outage_lights"])
            if i<=4:compiled["bait_phone_carry"]=True
            if i==4:compiled["bait_lights_off_at_stop"]=True
            if i<5:x[i]=compiled
            else:x.append(compiled)
        x[0]["bait_phone_carry"]=True
        return x

    def test_route_physical_joins_and_camera(self):
        import drama_master_world as mw
        p=self.compile(self.route_fixture())
        last=None
        for i,s in enumerate(p["scenes"][1:],1):
            start={c:mw.camera_offset(s["world"],s,s["t0"],renderer.actor_x)+renderer.actor_x(s,c,s["t0"]) for c in s["actors"]}
            end={c:mw.camera_offset(s["world"],s,s["t1"],renderer.actor_x)+renderer.actor_x(s,c,s["t1"]) for c in s["actors"]}
            if last is not None:self.assertEqual(start,last)
            self.assertEqual(end["bayu"]-start["bayu"],0 if i==4 else -1600 if i<4 else 1600)
            last=end
            for f in (0.,.5,.99):
                t=s["t0"]+(s["t1"]-s["t0"])*f
                cam=renderer.camera(s,t)[0]
                self.assertAlmostEqual(cam[0],sum(renderer.actor_x(s,c,t) for c in s["actors"])/2)
                self.assertEqual(cam[2],.9)
            if i!=4:
                t=s["walks"]["bayu"][0][0]+1.5
                self.assertAlmostEqual(renderer.walking(s,"bayu",t)[1],800.)
        # Real full-HD frames from the actual west master around a scene join.
        a=p["scenes"][1]; b=p["scenes"][2]
        for s,t in ((a,a["walks"]["bayu"][0][0]+.5),(a,a["t1"]-.01),(b,b["t0"]+.01)):
            self.assertEqual(renderer.render_scene(t,s).size,(1920,1080))

    def test_pursuit_joins_and_exit_from_world(self):
        from drama_master_world import camera_offset
        p=self.compile(self.route_fixture())
        for v in renderer._BAIT_GHOSTS:
            for i in (1,2,3):
                a,b=p["scenes"][i:i+2]
                ax=renderer._bayu24_pursuer_x(a,v,a["t1"])+camera_offset(a["world"],a,a["t1"],renderer.actor_x)
                bx=renderer._bayu24_pursuer_x(b,v,b["t0"])+camera_offset(b["world"],b,b["t0"],renderer.actor_x)
                self.assertAlmostEqual(ax,bx)
            s=p["scenes"][4]
            t=s["bait_ghost_pass_end"]
            x=renderer._ep25_project(s,t,renderer._bayu24_pursuer_x(s,v,t),934.)[0]
            self.assertLess(x,-320)
            self.assertIsNone(renderer._bayu24_pursuer_x(p["scenes"][5],v,p["scenes"][5]["t0"]))
        x=self.route_fixture()
        x[4]["beats"]=[("wait",2.),STOP,("set","bayu",{"pose":"sit"}),("set","suzuki",{"pose":"sit"}),("wait",1.),("set","bayu",{"pose":"stand"}),("set","suzuki",{"pose":"stand"}),("wait",.5)]
        with self.assertRaises(ValueError):self.compile(x)

    def test_cabinet_opaque_and_stays_on_exit_actual_pixels(self):
        from PIL import Image,ImageChops
        p=self.compile(self.route_fixture());s=p["scenes"][4]
        t=s["bait_ghost_pass_end"]-.01
        self.assertEqual(renderer._ep25_crouch(s,"bayu",t),1.)
        self.assertEqual(renderer._ep25_crouch(s,"suzuki",t),1.)
        draw=renderer.R.draw_character
        def invisible(fr,cid,*a,**kw):
            return draw(Image.new("RGBA",fr.size),cid,*a,**kw) if cid in ("bayu","suzuki") else draw(fr,cid,*a,**kw)
        actual=renderer.render_scene(t,s)
        with patch.object(renderer.R,"draw_character",side_effect=invisible):
            hidden=renderer.render_scene(t,s)
        # Neither head nor feet protrude when crouched, not even one pixel.
        self.assertIsNone(ImageChops.difference(actual,hidden).getbbox())
        a=p["scenes"][4]; b=p["scenes"][5]
        t=b["t0"]+.01
        # Cabinet exact same screen geometry at the release/start of return.
        f1=Image.new("RGBA",(1920,1080));f2=f1.copy()
        renderer._bayu24_cabinet(f1,a,a["t1"]);renderer._bayu24_cabinet(f2,b,t)
        self.assertLessEqual(abs(f1.getbbox()[0]-f2.getbbox()[0]),6)
        # After walking clear of cabinet, the pair is visibly in the frame.
        t=b["t0"]+2.5
        actual=renderer.render_scene(t,b)
        with patch.object(renderer.R,"draw_character",side_effect=invisible):
            hidden=renderer.render_scene(t,b)
        self.assertIsNotNone(ImageChops.difference(actual,hidden).getbbox())

    def test_route_rejects_missing_or_wrong_walk(self):
        x=self.route_fixture()
        x[1]["beats"]=[b for b in x[1]["beats"] if b[0]!="run"]
        with self.assertRaises(ValueError):self.compile(x)
        x=self.route_fixture();x[2]["world"]["end_offset"]-=100
        with self.assertRaises(ValueError):self.compile(x)
        x=self.route_fixture();x[4]["actors"]["bayu"]["x"]-=260
        with self.assertRaises(ValueError):self.compile(x)

    def doll_fixture(self):
        import json
        from pathlib import Path
        p=Path(__file__).parent/"drama_auto/episodes/ep26.json"
        if not p.exists():p=Path(__file__).parent/"ep26-phone.json"
        source=json.loads(p.read_text())
        self.assertTrue(source["scenes"][10]["rescue_doll_outside"])
        self.assertTrue(source["scenes"][11]["ara_without_doll"])
        sc=source["scenes"][11]
        beats=[]
        for i,line in enumerate(sc["lines"]):
            beats.append(("say",line["who"],line["text"],{"cam":"wide","expr":"worried"}))
            if i==2:beats.extend([("cam","wide"),("fx","rescue_doll_transfer","nicol",3.,{}),("wait",3.)])
        return fixture()+[dict(bg=sc["set"],source_scene=11,arc_blackout=True,
             actors={c:{"x":x,"scale":.70 if c=="ara_hantu" else 1.} for c,x in sc["pos"].items()},
             beats=beats,ara_without_doll=True,rescue_doll_outside=True,rescue_doll_transfer=True,
             outage_lights={"iqbal":"torch"},iqbal_wide_torch=True)]
    def test_exact_doll_at_stool_then_continuous_hand_contact(self):
        import numpy as np
        import math
        from unittest.mock import patch
        with patch.object(renderer,"tts",return_value=np.zeros(renderer.SR,dtype=np.float32)):
            p=self.compile(self.doll_fixture())
        s=p["scenes"][-1];t=next(f["t0"] for f in s["fx"] if f["kind"]=="rescue_doll_transfer")
        draw=renderer._draw_doll_transfer
        seen=[]
        def capture(fr,S,t,cam,anchors,ara_layer=None):
            loc=draw(fr,S,t,cam,anchors,ara_layer)
            seen.append((loc,anchors["nicol"]["hand_l"],anchors["ara_hantu"]["hand_r"]))
            return loc
        with patch.object(renderer,"_draw_doll_transfer",side_effect=capture):
            for u in (.59,.60,1.74,1.75,2.99):
                self.assertEqual(renderer.render_scene(t+u,s).size,(1920,1080))
        self.assertLess(math.dist(seen[0][0],seen[1][0]),8.)
        self.assertLess(math.dist(seen[2][0],seen[3][0]),8.)
        self.assertEqual(seen[1][0],seen[1][1])
        self.assertEqual(seen[3][0],seen[3][2])
        self.assertEqual(seen[4][0],seen[4][2])
    def test_doll_handoff_rejects_missing_early_or_cut(self):
        import numpy as np
        from unittest.mock import patch
        with patch.object(renderer,"tts",return_value=np.zeros(renderer.SR,dtype=np.float32)):
            for mode in ("missing","early","cut"):
                x=self.doll_fixture()
                b=x[-1]["beats"]
                ix=next(i for i,v in enumerate(b) if v[:2]==("fx","rescue_doll_transfer"))
                if mode=="missing":b.pop(ix)
                elif mode=="early":b[:0]=[b.pop(ix)]
                else:b[ix+1]=("wait",.1)
                with self.assertRaises(ValueError):self.compile(x)
    def rescue_route_fixture(self):
        import json
        from pathlib import Path
        path=Path(__file__).parent/"drama_auto/episodes/ep26.json"
        if not path.exists():path=Path(__file__).parent/"ep26-phone.json"
        source=json.loads(path.read_text())
        result=fixture()
        for n in (12,13):
            sc=source["scenes"][n]
            renderer._rescue_return_source_contract(sc,"ep26",n)
            pos=sc["pos"]
            beats=[("wait",1.)]
            if n==12:
                beats += [("run",c,x-3100.,8.,False) for c,x in pos.items()]
                beats += [("wait",8.)]
            result.append(dict(bg=sc["set"],source_scene=n,arc_blackout=True,world=sc["world"],
                actors={c:{"x":x,"scale":.72*(.70 if c=="ara_hantu" else 1.)} for c,x in pos.items()},
                beats=beats,outage_lights=sc["outage_lights"],
                **{k:True for k in ("rescue_return_route","rescue_reunion_route") if sc.get(k)}))
        return result

    def test_rescue_return_real_distance_and_reunion(self):
        import drama_master_world as mw
        from PIL import Image
        p=self.compile(self.rescue_route_fixture());a,b=p["scenes"][-2:]
        def positions(s,t):
            off=mw.camera_offset(s["world"],s,t,renderer.actor_x)
            return {c:off+renderer.actor_x(s,c,t) for c in s["actors"]}
        first=positions(a,a["t0"]);last=positions(a,a["t1"]);join=positions(b,b["t0"])
        self.assertEqual(last,{c:join[c] for c in first})
        self.assertTrue(all(first[c]-last[c]==3100. for c in first))
        self.assertEqual(len(join),6)
        montage=Image.new("RGB",(960,540))
        for k,(s,t) in enumerate(((a,a["t0"]+1.2),(a,a["t0"]+5),(a,a["t1"]-.01),(b,b["t0"]+.01))):
            center,z=renderer.camera(s,t)[0][0],renderer.camera(s,t)[0][2]
            xs=[renderer.actor_x(s,c,t) for c in s["actors"]]
            self.assertEqual(center,(min(xs)+max(xs))/2)
            self.assertTrue(all(0<(x-center)*z+960<1920 for x in xs))
            im=renderer.render_scene(t,s)
            self.assertEqual(im.size,(1920,1080))
            montage.paste(im.resize((480,270)),((k%2)*480,(k//2)*270))
        montage.save("rescue-return-contact.jpg")

    def test_rescue_return_reject_wrong_travel_and_formation(self):
        for error in ("short","reverse","missing","position","wrong_episode"):
            x=self.rescue_route_fixture()
            if error=="short":x[-2]["beats"][1]=("run","nicol",-150.,8.,False)
            elif error=="reverse":x[-2]["beats"][1]=("run","nicol",3600.,8.,False)
            elif error=="missing":x[-2]["beats"].pop(1)
            elif error=="position":x[-1]["actors"]["ara_hantu"]["x"]-=80
            with self.assertRaises(ValueError):self.compile(x,"ep09" if error=="wrong_episode" else "ep26")

    def rear_group_fixture(self):
        import json
        from pathlib import Path
        path=Path(__file__).parent/"drama_auto/episodes/ep26.json"
        if not path.exists():path=Path(__file__).parent/"ep26-phone.json"
        source=json.loads(path.read_text())
        result=fixture()
        for n in (14,15,17):
            sc=source["scenes"][n]
            renderer._rear_group_source_contract(sc,"ep26",n)
            pos=sc["pos"]
            beats=renderer._rear_group_beats(pos) if n==14 else [("wait",1.)]
            result.append(dict(bg=sc["set"],source_scene=n,arc_blackout=True,world=sc["world"],
                actors={c:{"x":x,"scale":.72*(.70 if c=="ara_hantu" else 1.)} for c,x in pos.items()},
                beats=beats,outage_lights=sc["outage_lights"],rear_group_route=True))
        return result

    def test_rear_group_actual_world_pacing(self):
        import drama_master_world as mw
        from PIL import Image
        p=self.compile(self.rear_group_fixture())
        a,b,c=p["scenes"][-3:]
        def positions(s,t):
            return {cid:mw.camera_offset(s["world"],s,t,renderer.actor_x)+renderer.actor_x(s,cid,t) for cid in s["actors"]}
        first=positions(a,a["t0"]); mid=positions(a,a["t0"]+3); end=positions(a,a["t1"])
        self.assertTrue(all(mid[c]-first[c]==1400. for c in first))
        self.assertTrue(all(end[c]-first[c]==2300. for c in first))
        self.assertEqual(end,positions(b,b["t0"]))
        self.assertEqual(end,positions(c,c["t0"]))
        door=next(d for d in mw.location("hospital","rear_service_exit")["doors"] if d["to"]=="exterior")
        self.assertEqual(door["x"],5100)
        self.assertEqual(end["ara_hantu"],5070.)
        self.assertEqual(sum(a["t0"]<=t<a["t1"] and name=="run_steps" for t,name in p["sfx"]),2)
        montage=Image.new("RGB",(960,540))
        for k,(sc,t) in enumerate(((a,a["t0"]+.5),(a,a["t0"]+3.5),(a,a["t1"]-.01),(b,b["t0"]+.01))):
            x,_,z=renderer.camera(sc,t)[0]
            xs=[renderer.actor_x(sc,c,t) for c in sc["actors"]]
            self.assertEqual(x,(min(xs)+max(xs))/2)
            self.assertTrue(all(0<(p-x)*z+960<1920 for p in xs))
            im=renderer.render_scene(t,sc)
            self.assertEqual(im.size,(1920,1080))
            montage.paste(im.resize((480,270)),((k%2)*480,(k//2)*270))
        montage.save("rear-service-movement-contact.jpg")

    def test_rear_pinset_same_prop_only_during_exact_identification(self):
        import json
        from PIL import Image
        from pathlib import Path
        path=Path(__file__).parent/"drama_auto/episodes/ep26.json"
        if not path.exists():path=Path(__file__).parent/"ep26-phone.json"
        source=json.loads(path.read_text())
        self.assertEqual(source["scenes"][15]["lines"][2]["text"],renderer._REAR_PINSET_LINE)
        p=self.compile(self.rear_group_fixture())
        s=p["scenes"][-2]
        t=s["t0"]+.5
        s["subs"]=[(s["t0"],s["t1"],"nicol",renderer._REAR_PINSET_LINE,False)]
        self.assertEqual(renderer._rear_pinset_amount(s,t),1.)
        self.assertEqual(renderer._rear_pinset_amount(s,s["t1"]),0.)
        self.assertEqual(renderer._rear_pinset_amount(dict(s,source_scene=17),t),0.)
        wrong=dict(s,subs=[(s["t0"],s["t1"],"iqbal",renderer._REAR_PINSET_LINE,False)])
        self.assertEqual(renderer._rear_pinset_amount(wrong,t),0.)
        im=Image.new("RGB",(1920,1080))
        self.assertTrue(renderer._draw_rear_pinset(im,s,t,{"nicol":{"hand_l":(960,540)}},.78))
        k=renderer.PPU*.78*renderer.actor_scale(s,"nicol",t)/5.35
        self.assertEqual(im.getpixel((960,round(540-19*k))),(198,207,209))
        with self.assertRaises(ValueError):renderer._draw_rear_pinset(im,s,t,{},.78)
        actual=renderer.render_scene(t,s)
        actual.save("rear-pinset-contact.png")
        self.assertEqual(actual.size,(1920,1080))

    def test_rear_exit_leaf_keeps_fixed_jamb_and_other_world_pixels(self):
        import numpy as np
        from PIL import Image
        import drama_master_world as mw
        plate=mw.hospital_strip("rear_service_exit")
        src=np.asarray(plate).copy()
        self.assertIs(mw.rear_service_exit_leaf(plate,0),plate)
        counts=[]
        for openness in (.1,.4,.7,1.):
            out=mw.rear_service_exit_leaf(plate,openness)
            a=np.asarray(out)
            diff=np.any(src!=a,axis=2)
            ys,xs=np.where(diff)
            self.assertTrue(5104<=xs.min()<=xs.max()<=5300)
            self.assertTrue(298<=ys.min()<=ys.max()<=754)
            self.assertTrue(np.array_equal(np.asarray(plate),src))
            aperture=np.all(a[500,5104:5301]==[26,37,41],axis=1)
            counts.append(int(aperture.sum()))
        self.assertEqual(counts,sorted(set(counts)))
        for invalid in (-.01,1.01,float("nan"),True,"open"):
            with self.assertRaises(ValueError): mw.rear_service_exit_leaf(plate,invalid)
        montage=Image.new("RGB",(960,540))
        for k,v in enumerate((0.,.33,.66,1.)):
            im=mw.rear_service_wide_view(4310,.78,exit_open=v)
            montage.paste(im.resize((480,270)),((k%2)*480,(k//2)*270))
        montage.save("rear-door-leaf-contact.jpg")

    def test_exact_crossover_dialogue_never_silently_drops_voice_only(self):
        import json
        import drama_crossover_review as cr
        from pathlib import Path
        p=Path(__file__).parent/"drama_auto/episodes/ep26.json"
        if not p.exists():p=Path(__file__).parent/"ep26-phone.json"
        ep=json.loads(p.read_text())
        self.assertTrue(cr.is_revision(ep))
        self.assertIs(ep["render_ready"],False)
        self.assertEqual(sum(len(sc["lines"]) for sc in ep["scenes"]),90)
        # Exercise the contract on all exact source scenes, including silence.
        for i,sc in enumerate(ep["scenes"]):
            beats=[("say",l["who"],l["text"],{"dir":l["dir"]}) for l in sc["lines"]]
            cr.assert_staged_dialogue(ep,sc,beats,i)
        sc=ep["scenes"][16]
        expected=[("say",l["who"],l["text"],{"dir":l["dir"]}) for l in sc["lines"]]
        self.assertEqual([l["who"] for l in sc["lines"] if l.get("voice_only")],["pocong_voice","pocong_voice"])
        # Exact currently unsupported out-of-cast path in build_module:
        omitted=[b for b in expected if b[1] in sc["cast"]]
        self.assertEqual(len(omitted),len(expected)-2)
        for broken in (omitted,expected[:-1],expected+[expected[0]],expected[::-1],
                       [("say",expected[0][1],"altered",expected[0][3])]+expected[1:]):
            with self.assertRaisesRegex(ValueError,"staged dialogue mismatch"):
                cr.assert_staged_dialogue(ep,sc,broken,16)
        # Older revisions are outside the opt-in guard.
        cr.assert_staged_dialogue(dict(ep,id="ep25"),sc,omitted,16)
        with self.assertRaisesRegex(ValueError,"review-only"):
            cr.assert_render_ready(ep)

    def test_rear_pocong_lines_stage_with_exact_visible_identity(self):
        import copy, json
        import drama_crossover_review as cr
        from pathlib import Path
        p=Path(__file__).parent/"drama_auto/episodes/ep26.json"
        if not p.exists(): p=Path(__file__).parent/"ep26-phone.json"
        ep=json.loads(p.read_text())
        sc=ep["scenes"][16]
        beats=[]
        for i,line in enumerate(sc["lines"]):
            b=cr.rear_cutaway_voice_beat(ep,sc,16,i,line)
            if line["who"]=="pocong_voice":
                self.assertEqual(b,("say","pocong_voice",line["text"],
                    dict(expr=line["emo"],cam="wide",dir=line["dir"],visible_voice=True)))
            else:
                self.assertIsNone(b)
                b=("say",line["who"],line["text"],{"dir":line["dir"]})
            beats.append(b)
        cr.assert_staged_dialogue(ep,sc,beats,16)
        for change in ({"voice_only":False},{"text":"changed"},{"before":[]},
                       {"after":[{"do":"walk"}]},{"emo":"normal"},{"dir":""}):
            bad=dict(sc["lines"][0],**change)
            with self.assertRaises(ValueError):
                cr.rear_cutaway_voice_beat(ep,sc,16,0,bad)
        bad=copy.deepcopy(sc);bad["required_voice_asset"]="other"
        with self.assertRaises(ValueError):
            cr.rear_cutaway_voice_beat(ep,bad,16,0,bad["lines"][0])
        self.assertIsNone(cr.rear_cutaway_voice_beat(dict(ep,id="ep25"),sc,16,0,sc["lines"][0]))
        with self.assertRaisesRegex(ValueError,"review-only"):
            cr.assert_render_ready(ep)

    def test_rear_cutaway_external_lamp_uses_actual_ghost_layers(self):
        import json, numpy as np
        from pathlib import Path
        from PIL import Image
        path=Path(__file__).parent/"drama_auto/episodes/ep26.json"
        if not path.exists(): path=Path(__file__).parent/"ep26-phone.json"
        source=json.loads(path.read_text())["scenes"][16]
        self.assertTrue(renderer._rear_external_torch_contract(source,"ep26",16))
        sc=dict(bg=source["set"],source_scene=16,arc_blackout=True,world=source["world"],
                external_torch=source["external_torch"],ghost_motion=source["ghost_motion"],
                actors={c:{"x":x,"scale":.72,"y":renderer._REAR_CUTAWAY_Y[c]} for c,x in renderer._REAR_CUTAWAY_POS.items()},
                beats=[("fx","ghost","all",7.,{"variant":"pocong_merah","x":230,"y":650,"size":1.1}),("wait",7.)])
        c=self.compile(fixture()+[sc])["scenes"][-1]
        t=c["t0"]+3
        im=renderer.render_scene(t,c)
        for who,x in renderer._REAR_CUTAWAY_POS.items():
            self.assertEqual(renderer.actor_x(c,who,c["t0"]),x)
            self.assertGreater(renderer.actor_x(c,who,c["t1"]),x+200)
            self.assertTrue(renderer.walking(c,who,t)[0])
        from unittest.mock import patch
        import drama_rescue_art
        calls=[]
        original=drama_rescue_art.costumed_spirit
        def capture(*args,**kwargs):
            calls.append((args[2],args[3],args[6],kwargs["voice_mouth"]))
            return original(*args,**kwargs)
        motion=Image.new("RGB",(1440,270))
        with patch.object(drama_rescue_art,"costumed_spirit",side_effect=capture):
            for i,u in enumerate((.2,3.,7.08)):
                f=renderer.render_scene(c["t0"]+u,c)
                motion.paste(f.resize((480,270)),(i*480,0))
        motion.save("rear-cutaway-motion-contact.jpg")
        self.assertEqual(calls,[(330,934,1.,0)]*3)
        # Verify actual rig hand endpoints on 12 samples of the moving grip.
        import math
        draw=renderer.R.draw_character
        for j in range(12):
            tt=c["t0"]+(c["t1"]-c["t0"])*(j+.5)/12
            found={}
            def hand_capture(fr,cid,ppu,fx,fy,st):
                result=draw(fr,cid,ppu,fx,fy,st)
                if cid in renderer._REAR_CUTAWAY_POS:
                    target=st["rear_drag_contact"]
                    actual=result["hand_l" if target[0]==1 else "hand_r"]
                    found[cid]=(actual,target[1:])
                return result
            with patch.object(renderer.R,"draw_character",side_effect=hand_capture):
                renderer.render_scene(tt,c)
            self.assertEqual(set(found),set(renderer._REAR_CUTAWAY_POS))
            for cid,(actual,target) in found.items():
                self.assertLess(math.dist(actual,target),4.,(j,cid,actual,target))
            self.assertLess(math.dist(found["hantu_dokter"][0],found["suster_ngesot"][0]),16.)
        dark=renderer.render_scene(t,{k:v for k,v in c.items() if k!="external_torch"})
        a,b=np.asarray(im),np.asarray(dark)
        self.assertGreater(a[320:830,450:1650].mean(),b[320:830,450:1650].mean()*2)
        # Beam should not light the region near source above its cone.
        self.assertLessEqual(np.abs(a[100:180,1800:1900].astype(int)-b[100:180,1800:1900].astype(int)).max(),1)
        panel=Image.new("RGB",(960,270))
        panel.paste(dark.resize((480,270)),(0,0));panel.paste(im.resize((480,270)),(480,0))
        panel.save("rear-cutaway-light-contact.jpg")
        for change in ({"external_torch":{"origin":"left","direction":"right"}},
                       {"world":dict(source["world"],offset=0)},{"outage_lights":{"hantu_dokter":"torch"}},
                       {"source_scene":17},{"ghost_motion":dict(source["ghost_motion"],pocong="right")}):
            broken=dict(sc,**change)
            with self.assertRaises(ValueError): self.compile(fixture()+[broken])
        with self.assertRaises(ValueError):renderer._rear_external_torch_contract(source,"ep25",16)

    def test_rear_route_holds_shortcut_or_teleport(self):
        for error in ("missing_actor","short","early_join","wrong_reentry","wrong_episode"):
            x=self.rear_group_fixture()
            if error=="missing_actor":x[-3]["actors"].pop("ara_hantu")
            elif error=="short":
                ix=next(i for i,b in enumerate(x[-3]["beats"]) if b[0]=="run")
                x[-3]["beats"][ix]=("run","bayu",500,3.,False)
            elif error=="early_join":x[-2]["world"]["offset"]-=100
            elif error=="wrong_reentry":x[-1]["actors"]["nicol"]["x"]-=100
            with self.assertRaises(ValueError):self.compile(x,"ep09" if error=="wrong_episode" else "ep26")

    def test_preexisting_episode_still_scene_local(self):
        p=self.compile(fixture(),"ep25")
        self.assertEqual(p["cues"][0]["t1"],p["scenes"][0]["t1"])
if __name__ == "__main__":
    unittest.main()

