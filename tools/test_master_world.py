import sys, json, pathlib, numpy as np
from PIL import Image, ImageDraw
root=pathlib.Path(sys.argv[1])
sys.path[:0]=[str(root),sys.argv[2]]
import drama_master_world as M, drama_yt as Y
assert M.linked('hospital','west','morgue_store')
assert M.linked('hospital','east','morgue_store')
assert M.MAPS['hospital']['loop']==['lobby','west','morgue_store','east','lobby']
assert M.linked('kenari','gang','tangga')
w={'map':'hospital','location':sys.argv[3],'offset':100,'end_offset':800,'follow':'bayu'}
sc={'set':'rs_lorong','arc_blackout':True,'cast':['bayu'],'world':w}
M.validate_scene(sc)
for bad in [dict(w,offset=4000),dict(w,location='random'),dict(w,follow='other')]:
    try:M.validate_scene(dict(sc,world=bad))
    except ValueError:pass
    else:raise AssertionError(bad)
M.validate_episode({'scenes':[sc,{'set':'loker_rs','arc_blackout':True,'world':{'map':'hospital','location':'morgue_store'}}]},True)
try:M.validate_episode({'scenes':[sc,{'set':'rs_parkir','world':{'map':'hospital','location':'exterior'}}]},True)
except ValueError:pass
else:raise AssertionError('unlinked jump accepted')
Y.tts=lambda *a,**kw: np.zeros(Y.SR*2,dtype=np.float32)
Y.draw_logo=lambda *a:None;Y.draw_subs=lambda *a:None
# Real renderer, actual running/walking actor and world selection.
Y.EPMETA={'series':'Bayu Vlog','logo':'BAYU VLOG','voice_engine':'preview'}
mod={'bg':'rs_lorong','grade':'night','arc_blackout':True,'outage_lights':{'bayu':'phone'},'world':w,'actors':{'bayu':{'x':550.,'y':934,'scale':.84,'expr':'worried','gesture':'phone_low','prop':'phone'}},'beats':[('cam','wide'),('walk','bayu',900.,2.,False),('wait',2.),('wait',.5)]}
compiled=Y.compile_episode([mod])
S=compiled['scenes'][0]
assert S['world']==w
assert M.camera_offset(w,S,S['t1']-.01,Y.actor_x)>790
frames=[Y.render_scene(t,S) for t in (.1,1.,2.1)]
assert all(f.size==(1920,1080) for f in frames)
for j,f in enumerate(frames):f.resize((960,540)).save(root/f'{w["location"]}-{j}.png')
print('PASS',root.name,'map loop, bounds, wrong map rejection, real camera/renderer, 3 frames; zero Gemini')
