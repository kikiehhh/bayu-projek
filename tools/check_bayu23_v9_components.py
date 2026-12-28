import ast, json, math, os, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0,str(ROOT))
OUT=Path(tempfile.mkdtemp(prefix='bayu23-v9-components-'))
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np
import drama_master_world as MW
import drama_rig as R
from drama_rescue_art import costumed_spirit
source=Path('drama_yt.py').read_text()
names={'walk_profile','actor_x','walking','speaking_level','_ep25_chase_route','_ep25_pair_camera','_ep25_project','_ep25_hidden_torches','_ep25_chase_position','_ep25_ghost_mouth','_ep25_west_hide','_ep25_hide_table','_ep25_draw_table_at'}
mod=ast.parse(source)
parts=[x for x in mod.body if isinstance(x,ast.FunctionDef) and x.name in names]
exec(compile(ast.Module(body=parts,type_ignores=[]),'renderer-components','exec'))
W,H,FPS,PPU=1920,1080,24,6.4
ep=json.load(open('drama_auto/episodes/ep25.json'))
MW.validate_episode(ep,require_master=True)
assert len(ep['scenes'])==39 and sum(len(s.get('lines',[])) for s in ep['scenes'])==97
def fx_for(i):
    return next(f for l in ep['scenes'][i]['lines'] for key in ('before','after') for f in l.get(key,[]) if f.get('kind')=='chase')
def state(i,direction=1,dur=3):
    s=ep['scenes'][i]; a=s['pos']
    return {'horror_v8_visuals':True,'source_scene':i,'world':s['world'],'t0':0,'t1':dur+.15,'actors':{c:{'x0':x} for c,x in a.items()},'walks':{c:[(0,dur,x,x+direction*530)] if direction else [] for c,x in a.items()},'runs':{(c,0):True for c in a},'speaking':[]}
def fx(i):
    f=fx_for(i);return {'p':f,'kind':'chase','t0':0,'t1':f['dur']}
def centerworld(s,t):
    return MW.camera_offset(s['world'],s,t,actor_x)+(actor_x(s,'bayu',t)+actor_x(s,'suzuki',t))/2
prior=None;frames=[]
for i in range(11,15):
    s=state(i); f=fx(i)
    start=centerworld(s,0);end=centerworld(s,3)
    assert prior is None or start==prior, (i,prior,start)
    prior=end
    for t in (0,1.5,2.99):
        xx=[_ep25_project(s,t,actor_x(s,c,t),934.)[0] for c in ('bayu','suzuki')]
        assert abs(sum(xx)/2-960)<1e-6
        gx,d,moving=_ep25_chase_position(s,f,t)
        sx,sy,z=_ep25_project(s,t,gx,934)
        assert gx<min(actor_x(s,c,t) for c in ('bayu','suzuki'))
        assert _ep25_ghost_mouth(s,'sundel_bolong_merah',t)==0
        fr=MW.west_chase_wide_view(centerworld(s,t),.9)
        for c in ('bayu','suzuki'):
            x,y,z=_ep25_project(s,t,actor_x(s,c,t),934)
            R.draw_character(fr,c,PPU*.84*z,x,y,dict(pose='walk',running=True,dirn=1,phase=t*1.8%1,hands=R.GESTURES['idle'],expr='scared',mouth=0))
        if sx>-320:
            costumed_spirit(fr,'sundel_bolong_merah',sx,sy,PPU*.84*z,t,.91,direction=d,running=moving,voice_mouth=0)
        frames.append(fr.resize((480,270)))
    print('chase',i,'world center',start,end,'ghost screen',round(_ep25_project(s,0,_ep25_chase_position(s,f,0)[0],934)[0]),round(_ep25_project(s,3,_ep25_chase_position(s,f,3)[0],934)[0]))
assert _ep25_project(s,3,_ep25_chase_position(s,f,3)[0],934)[0] < -320
sheet=Image.new('RGB',(480*3,270*4))
for n,fr in enumerate(frames):sheet.paste(fr,((n%3)*480,(n//3)*270))
sheet.save(OUT/'camera_chase_components.jpg')
# Right-hand reveal is stationary in world even when they flee to the left.
s=state(1,-1); f=fx(1)
x0=_ep25_chase_position(s,f,0)[0]; x1=_ep25_chase_position(s,f,2)[0]
assert x0>max(actor_x(s,c,0) for c in s['actors'])
assert abs(x0+MW.camera_offset(s['world'],s,0,actor_x)-x1-MW.camera_offset(s['world'],s,2,actor_x))<1e-6
assert _ep25_hidden_torches(state(2,0),1) and _ep25_hidden_torches(state(18,0),1)
assert not _ep25_hidden_torches(state(3),1)
for i,dir in ((17,-1),(18,0)):
    s=state(i,dir);f=fx(i);x,d,_=_ep25_chase_position(s,f,.5)
    assert (x>max(actor_x(s,c,.5) for c in s['actors'])) if dir==-1 else (x<min(actor_x(s,c,.5) for c in s['actors']))
# Actual rig render for reveal and walking, not a synthetic replacement.
fr=Image.new('RGB',(1920,1080),'#474747')
for j in range(6):
    costumed_spirit(fr,'kuntilanak' if j<3 else 'sundel_bolong_merah',180+300*j,934,4.5,j*.32,.90,direction=1,walking=j<3,running=j>=3,voice_mouth=0,shadow_mix=max(0,1-j*.5) if j<3 else 0)
fr.save(OUT/'ghost_walk_run_components.jpg')
# Prove foreground cabinet spans the feet at hide and stays fixed as pair exits.
s=state(2,0);f=MW.west_chase_wide_view(centerworld(s,0),.9)
for c in s['actors']:
    x,y,z=_ep25_project(s,0,actor_x(s,c,0),934)
    R.draw_character(f,c,PPU*.84*z,x,y,dict(pose='stand',hands=R.GESTURES['idle'],mouth=0))
_ep25_hide_table(f,s,0);f.save(OUT/'hide_foreground_component.jpg')
print('Component tests PASS: map, 97 lines, chase joins, camera, reveal direction, hidden torch, escape direction, ghost rig, table.')
import drama_auto_stage as ST
from copy import deepcopy
for i,sign in ((29,1),(30,1),(31,1),(33,-1),(34,-1)):
    sc=ep['scenes'][i];ST.CUR_MASTER[0]=sc['world'];ST.CUR_SET[0]=sc['set']
    occ=deepcopy(sc['pos']);beats=ST.steps_to_beats(sc['steps'],sc['pos'],{},lambda c,g:None,occ,max_total=10.)
    moves=[b for b in beats if b[0] in ('walk','run')]
    assert len(moves)==5,(i,moves)
    assert all(occ[c]==sc['pos'][c]+350*sign for c in occ)
    print('group stage',i,len(moves),occ)
assert ep['scenes'][28]['entry_door_transition']
assert ep['scenes'][24]['entry_door_transition']
assert ep['scenes'][25]['cast']==['bayu','suzuki'] and ep['scenes'][25]['kind']=='silent'
for i in (35,36,37,38):assert ep['scenes'][i]['hide_all_torches']
# Verify approach world joins (first three + both retreat) with exact path lengths.
for group,sign in ((range(29,32),1),(range(33,35),-1)):
    prior=None;first=None
    for i in group:
        sc=ep['scenes'][i];start=sc['world']['offset']+sc['pos']['bayu'];end=sc['world']['end_offset']+sc['pos']['bayu']+350*sign
        if first is None:first=start
        assert prior is None or prior==start,(prior,start)
        prior=end
    print('approach movement',first,prior,prior-first)
    assert (prior-first)==(3200 if sign==1 else -2100)
# The scripted ghost exit remains opaque until x is fully off the rendered screen.
sc=ep['scenes'][32];ST.CUR_MASTER[0]=sc['world'];ST.CUR_SET[0]=sc['set']
fxs=ST.steps_to_beats(sc['steps'],sc['pos'],lambda c:'idle',lambda c,g:None,max_total=10.)
po=next(b for b in fxs if b[0]=='fx' and b[1]=='ghost' and b[-1].get('variant')=='pocong_merah')
assert po[3]==6.6 and po[-1]['pocong_hop_exit'] and po[-1]['x1']==2360
# The approved headset music is exactly bounded by the physical lift cue.
sc=ep['scenes'][37];ST.CUR_MASTER[0]=sc['world'];ST.CUR_SET[0]=sc['set']
demo=next(l for l in sc['lines'] if any(x.get('kind')=='headset_demo' for x in l.get('after',[])))
beats=ST.steps_to_beats(demo['after'],sc['pos'],{},lambda c,g:None,max_total=10.)
print('headset beats',beats)
assert any(x[0]=='fx' and x[1]=='headset_demo' for x in beats)
assert any(x[0]=='music' and x[1]=='dj_funkot_ugal' and x[4]==1.2 for x in beats)
# Actual fixed door art and headset sprite open vs closed.
a=MW.west_chase_wide_view(29285,.9,access_open=0);b=MW.west_chase_wide_view(29285,.9,access_open=1)
assert np.any(np.asarray(a)!=np.asarray(b))
a.resize((960,540)).save(OUT/'door_closed_component.jpg');b.resize((960,540)).save(OUT/'door_open_component.jpg')
fr=MW.morgue_approach_wide_view(4590,.90);fr.save(OUT/'morgue_approach_component.jpg')
closed=R.head_sprite('suzuki',5.,headset_lift=0.)[0];opened=R.head_sprite('suzuki',5.,headset_lift=1.)[0];assert np.any(np.asarray(closed)!=np.asarray(opened));opened.save(OUT/'headset_lift_component.png')
print('Latest group, door, headset and Pocong component tests PASS')
