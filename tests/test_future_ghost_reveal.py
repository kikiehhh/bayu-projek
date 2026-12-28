"""Future reveal policy and actual isolated 1920x1080 renderer fixtures."""
import os,unittest
from PIL import Image, ImageChops
import drama_ghost_reveal_policy as G
import drama_yt as D

def scene(t0=0.,t1=3.,fx=(),**kw):
    return dict(kind="scene",t0=t0,t1=t1,actors={},fx=list(fx),speaking=[],**kw)

def ghost(t=0.,end=3.,v="sundel_bolong_merah",**p):
    return dict(kind="ghost",t0=t,t1=end,p=dict(variant=v,**p))

class PolicyTests(unittest.TestCase):
    def test_scope_and_continuity(self):
        self.assertFalse(G.enabled("ep25","Bayu Vlog"))
        self.assertFalse(G.enabled("ep25_fixed","Bayu Vlog",21))
        self.assertTrue(G.enabled("ep26","Bayu Vlog"))
        self.assertFalse(G.enabled("ep08","Nicol",1))
        self.assertFalse(G.enabled("ep09","Nicol"))
        self.assertFalse(G.enabled("ep09","Nicol",10))
        self.assertTrue(G.enabled("ep10","Nicol",10))
        a=scene(fx=[ghost()])
        b=scene(3,6,fx=[ghost(3,6)])
        c=scene(6,9,fx=[ghost(6,9,"ara_hantu"),ghost(6,9,"pocong",reveal_mode="gentle")])
        d=scene(9,12,fx=[ghost(9,12,"tuyul")])
        sfx=G.schedule([a,b,c,d],[(0,"ghost_reveal"),(3,"ghost_reveal")],lambda *_:True)
        self.assertEqual([s["fx"][-1].get("variant") for s in (a,d)],["shadow","rgb"])
        self.assertFalse(any(f["kind"]==G.CUE for s in (b,c) for f in s["fx"]))
        self.assertEqual(sfx,[(0,"ghost_reveal"),(9,"ghost_reveal")])
    def test_visible_beam_group_sting_and_no_strobe(self):
        torch=dict(kind="flashlight_on",t0=0,t1=1,p={"device":"torch"})
        a=scene(fx=[ghost(),ghost(v="pocong"),torch],outage_lights={"iqbal":"torch"})
        b=scene(3,6,fx=[ghost(3,6,"tuyul")])
        c=scene(6,9,fx=[ghost(6,9,"hantu_dokter"),dict(torch,t0=6)],outage_lights={"iqbal":"torch"})
        d=scene(9,12,fx=[ghost(9,12,"kuntilanak",silent_reveal=True)])
        e=scene(12,15,fx=[ghost(12,15,"sundel_bolong")],hide_all_torches=True)
        result=G.schedule([a,b,c,d,e],[(0,"ghost_reveal")],lambda s,target,t:t>=s["t0"]+.25)
        self.assertEqual(len([f for f in a["fx"] if f["kind"]==G.CUE]),1)
        self.assertIn((.25,"ghost_reveal"),result)
        self.assertNotIn((9.25,"ghost_reveal"),result)
        self.assertFalse(any(f["kind"]==G.CUE for f in e["fx"]))
        f=next(f for f in c["fx"] if f["kind"]==G.CUE)
        gains=[G.torch_gain(c,f["t0"]+(f["t1"]-f["t0"])*i/100) for i in range(101)]
        self.assertGreaterEqual(min(gains),.819)
        self.assertEqual(gains[0],1.); self.assertEqual(gains[-1],1.)
        self.assertTrue(all(x>=y for x,y in zip(gains[:50],gains[1:51])))
        # Black remains black; camera FX cannot light an unseen ghost.
        black=Image.new("RGB",(192,108))
        self.assertEqual(G.camera_effect(black,c,(f["t0"]+f["t1"])/2).tobytes(),black.tobytes())

class RendererTests(unittest.TestCase):
    def fixture(self,epid,dark=False,hidden=False,x=1350):
        D.EPMETA.clear();D.EPMETA.update(epid=epid,series="Bayu Vlog",logo="BAYU VLOG")
        s=dict(bg="rs_lorong",actors={"iqbal":{"x":500,"y":934,"scale":.84,"expr":"scared"}},
            beats=[("cam","wide"),("wait",.3),("sfx","ghost_reveal"),
                   ("fx","ghost",None,2.,dict(variant="sundel_bolong_merah",x=x,y=700,size=.9,mood="spooky")),
                   ("wait",2.)])
        if dark:s.update(outage_lights={"iqbal":"torch"},arc_blackout=True,hide_all_torches=hidden)
        return D.compile_episode([s])
    def test_actual_future_day_old_unchanged(self):
        old=self.fixture("ep25");self.assertFalse(old["scenes"][0].get("future_ghost_reveals"))
        self.assertFalse(any(f["kind"]==G.CUE for f in old["scenes"][0]["fx"]))
        new=self.fixture("ep26");s=new["scenes"][0];self.assertTrue(s["future_ghost_reveals"])
        f=next(f for f in s["fx"] if f["kind"]==G.CUE)
        t=f["t0"]+.17
        D._worker_init(new)
        changed=D.render_scene(t,dict(s));plain=D.render_scene(t,dict(s,fx=[x for x in s["fx"] if x["kind"]!=G.CUE]))
        self.assertEqual(changed.size,(1920,1080));self.assertIsNotNone(ImageChops.difference(changed,plain).convert("RGB").getbbox())
    def test_actual_actor_fade_and_sting_gate(self):
        D.EPMETA.clear();D.EPMETA.update(epid="ep26",series="Bayu Vlog",logo="BAYU VLOG")
        authored=dict(bg="rs_lorong",actors={"iqbal":{"x":500,"y":934},"kunti":{"x":1350,"y":934}},
                      beats=[("cam","wide"),("wait",2.)])
        ep=D.compile_episode([authored]);s=ep["scenes"][0]
        f=next(f for f in s["fx"] if f["kind"]==G.CUE)
        self.assertEqual(f["actor_intro"],[("kunti",0.)])
        self.assertAlmostEqual(G.actor_gain(s,"kunti",0.),.20)
        self.assertEqual(G.actor_gain(s,"kunti",.25),1.)
        import drama_satpam
        probs,_=drama_satpam.check_sfx(ep)
        self.assertFalse(probs)
        D._worker_init(ep);rendered=D.render_scene(.10,s)
        self.assertEqual(rendered.size,(1920,1080))
    def test_actual_dark_light_vs_hidden(self):
        # Actual beam and ghost alpha, not mocked visibility.
        ep=self.fixture("ep26",dark=True);s=ep["scenes"][0]
        self.assertTrue(any(f["kind"]==G.CUE for f in s["fx"]))
        hidden=self.fixture("ep26",dark=True,hidden=True);h=hidden["scenes"][0]
        self.assertFalse(any(f["kind"]==G.CUE for f in h["fx"]))
        self.assertFalse(any(name=="ghost_reveal" for _,name in hidden["sfx"]))
        D._worker_init(hidden)
        p=D.render_scene(.8,h)
        # No ghost bloom leaks through switched-off torches.
        self.assertLess(max(p.crop((1150,300,1600,880)).convert("L").getextrema()),45)

if __name__=="__main__":unittest.main()
