"""Zero-Gemini visual preflight of the actual production renderer.
Run before voice generation. Synthetic silence is only used to time local visual
checks and never becomes publishable audio. A failed check ends before TTS.
"""
from __future__ import annotations
import argparse, json, math, pathlib, runpy, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def run(ep,roster,cfg,out):
    import drama_auto_produce as P, drama_yt as Y, drama_rig as R, drama_run_gate as G
    from drama_side_hall import handle,door_world, TRAY_WORLD_X,TRAY_Y,PICK_CONTACT
    out=pathlib.Path(out);out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        path=pathlib.Path(tmp)/"module.py"
        P.build_module(ep,int(ep["id"][2:]),roster,path,cfg=cfg,commit_bgm=False)
        built=runpy.run_path(str(path))["EPISODE"]
    problems=G.check_scenes(built,ep)
    if problems:raise RuntimeError("visual preflight: "+"; ".join(problems))
    old=(Y.tts,Y.draw_logo,Y.draw_subs,R.draw_character)
    ep25_long=ep.get("id")=="ep25" and ep.get("story_revision")=="rescue-crossover-v8-bayu23-owner-long-chase"
    oldmeta=dict(Y.EPMETA)
    seen={};contact=[];frames=[];covered=set()
    def capture(*a,**kw):
        anchors=old[3](*a,**kw)
        seen[a[1]]=anchors
        return anchors
    try:
        if ep25_long:Y.EPMETA["epid"]=ep["id"]
        Y.tts=lambda *a,**kw: np.zeros(Y.SR*2,dtype=np.float32)
        Y.draw_logo=lambda fr:None;Y.draw_subs=lambda fr,S,t:None
        R.draw_character=capture
        compiled=Y.compile_episode(built)
        preceding=None
        master_previous=None
        from drama_master_world import is_strip,camera_offset
        for S in compiled["scenes"]:
            if S["kind"]!="scene":continue
            t0,t1=S["t0"],S["t1"]; idx=S.get("source_scene",S["idx"])
            if S.get("side_hall"):
                starts={c:Y.actor_x(S,c,t0)+Y.side_hall_offset(S,t0) for c in S["actors"]}
                if preceding and any(abs(starts[c]-preceding[c])>2 for c in starts):
                    raise RuntimeError(f"scene {idx} side hall world-position discontinuity {starts} != {preceding}")
                preceding={c:Y.actor_x(S,c,t1-.001)+Y.side_hall_offset(S,t1-.001) for c in S["actors"]}
            else:preceding=None
            world=S.get("world")
            if is_strip(world):
                key=(world["map"],world["location"])
                start={c:Y.actor_x(S,c,t0)+camera_offset(world,S,t0,Y.actor_x) for c in S["actors"]}
                finish={c:Y.actor_x(S,c,t1-.001)+camera_offset(world,S,t1-.001,Y.actor_x) for c in S["actors"]}
                if master_previous and master_previous[0]==key and start:
                    for c in set(start)&set(master_previous[1]):
                        if abs(start[c]-master_previous[1][c])>2:
                            raise RuntimeError(f"scene {idx}: master world continuity {c} jumped from {master_previous[1][c]:.1f} to {start[c]:.1f}")
                if start:master_previous=(key,finish)
                elif master_previous and master_previous[0]!=key:master_previous=None
            else:master_previous=None
            times=[t0+.1,min(t1-.2,t0+1.),max(t0+.1,t1-.7)]
            if ep25_long:
                # Sample every physical shot and each ghost/flashlight phase,
                # not just the smaller vision reviewer batch.
                for a,b,c,_env in S.get("speaking",[]):
                    if c in ("kunti","sundel_voice"):times.extend((a+.1,(a+b)/2,b-.1))
                for c,A in S["actors"].items():
                    for when,pose in A["pose"].keys:
                        if pose in ("sit","stand") and t0<=when<t1:
                            times.extend((when+.08,when+.32,when+.65))
            for fx in S["fx"]:
                if ep25_long and fx["kind"] in ("chase","flicker"):
                    times.extend(fx["t0"]+(fx["t1"]-fx["t0"])*q for q in (.05,.15,.25,.32,.45,.70,.95))
                if fx["kind"]=="angkot_window" and fx.get("p",{}).get("label")=="honde-west-glass":
                    times.extend(fx["t0"]+(fx["t1"]-fx["t0"])*q for q in (.03,.2,.35,.47,.61,.78))
                if fx["kind"]=="ghost" and fx.get("p",{}).get("honde_cameo"):
                    times.extend(fx["t0"]+float(fx["p"].get("honde_lead",0.))+u for u in (1.13,1.44,1.8,4.7,4.91,5.18,5.8,6.5))
                if fx["kind"] in ("inspection_door","key_pickup","ghost","key_check","key_store","side_knock","rescue_locker","rescue_wake","rescue_shoe_wear"):
                    times.extend(fx["t0"]+(fx["t1"]-fx["t0"])*u for u in (.29,.4,.65,.82))
                    if fx["kind"]=="key_pickup":times.extend([fx["t0"]+.15,fx["t0"]+PICK_CONTACT,fx["t0"]+PICK_CONTACT+1.0])
                    if fx["kind"]=="inspection_door":
                        times.extend([fx["t0"]+.05,fx["t0"]+(fx["t1"]-fx["t0"])*.50,fx["t0"]+(fx["t1"]-fx["t0"])*.94])
                        if fx.get("p",{}).get("reveal_tuyul"):
                            times.extend(fx["t0"]+(fx["t1"]-fx["t0"])*q for q in (.25,.36,.44,.55,.73,.90,.97))
            for c in S["walks"]:
                for a,b,_,_ in S["walks"][c]:times.extend([a+.1,(a+b)/2,b-.1])
            for t in sorted(set(round(v,3) for v in times if t0<=v<t1)):
                seen.clear();frame=Y.render_scene(t,S)
                if frame is None:continue # intentional bersambung
                if frame.size!=(Y.W,Y.H):raise RuntimeError(f"scene {idx}: bad frame size")
                if S.get("side_hall"):
                    for fx in S["fx"]:
                        if fx["kind"]=="inspection_door" and fx["t0"]<=t<fx["t1"]:
                            u=(t-fx["t0"])/(fx["t1"]-fx["t0"])
                            if .27<=u<=.84:
                                x=door_world(fx["p"].get("label"))
                                target=handle(x,u,Y.side_hall_offset(S,t))
                                dist=math.dist(seen["suzuki"]["hand_l"],target)
                                if dist>40:raise RuntimeError(f"scene {idx}: free hand misses knob {dist:.1f}px")
                                contact.append(round(dist,1))
                        if fx["kind"]=="key_pickup" and fx["t0"]+PICK_CONTACT-.04<=t<=fx["t0"]+PICK_CONTACT+.04:
                            dist=math.dist(seen["suzuki"]["hand_l"],(TRAY_WORLD_X-Y.side_hall_offset(S,t),TRAY_Y))
                            if dist>42:raise RuntimeError(f"scene {idx}: key pickup misses tray {dist:.1f}px")
                            contact.append(round(dist,1))
                from drama_master_door import bound,geometry
                for fx in S["fx"]:
                    if fx["kind"]=="inspection_door" and bound(fx) and fx["t0"]<=t<fx["t1"]:
                        u=(t-fx["t0"])/(fx["t1"]-fx["t0"])
                        if .20<=u<=.82:
                            target=geometry(S,fx,t,Y.actor_x)[3]
                            hand="hand_l" if ep25_long and (S.get("world") or {}).get("location")=="west_chase" and fx["target"]=="iqbal" else "hand_r"
                            dist=math.dist(seen[fx["target"]][hand],target)
                            if dist>40:raise RuntimeError(f"scene {idx}: master door free hand misses knob {dist:.1f}px")
                            contact.append(round(dist,1))
                frames.append((idx,t-t0,frame.resize((320,180))))
                covered.add(idx)
        if not frames:raise RuntimeError("no preview frames")
        if ep25_long and covered!=set(range(len(ep["scenes"]))):
            raise RuntimeError(f"Bayu23 visual coverage missing scenes: {sorted(set(range(len(ep['scenes'])))-covered)}")
        montage=Image.new("RGB",(1280,200*((len(frames)+3)//4)))
        draw=ImageDraw.Draw(montage)
        for i,(idx,t,f) in enumerate(frames):
            x=(i%4)*320;y=(i//4)*200;montage.paste(f,(x,y));draw.text((x+4,y+180),f"scene {idx}: {t:.2f}s",fill="white")
        montage.save(out/"visual_preflight.jpg",quality=90)
        result={"status":"pass","sampled_frames":len(frames),"max_contact_error_px":max(contact,default=0),"gemini_requests":0,"scope":"silent visual only; full audio/continuity review still required"}
        if ep25_long:result.update(authored_scenes=len(ep["scenes"]),covered_scenes=len(covered))
        (out/"visual_preflight.json").write_text(json.dumps(result,indent=2))
        print(json.dumps(result))
        return result
    finally:
        Y.tts,Y.draw_logo,Y.draw_subs,R.draw_character=old
        Y.EPMETA.clear();Y.EPMETA.update(oldmeta)

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--episode",required=True);ap.add_argument("--out",required=True);args=ap.parse_args()
    ep=json.loads(pathlib.Path(args.episode).read_text())
    roster={c["id"]:c for c in json.loads((ROOT/"drama_auto/roster.json").read_text())["cast"]}
    cfg=json.loads((ROOT/"drama_auto/config.json").read_text())
    run(ep,roster,cfg,args.out)
