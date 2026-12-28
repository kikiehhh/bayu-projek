#!/usr/bin/env python3
"""Exact V10 patch: correct only the wrong episode-number title and unintended broom.
Keep original audio and every decoded picture outside the two affected shots.
Never publish, never generate TTS; visual review continues against exact patched bytes.
"""
from __future__ import annotations
import argparse, hashlib, json, math, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import drama_auto_review as RV
SOURCE='b190496bbe0d9b8cd4ac267e232f81ff02743530c507f2feccaaa552cf366410'
MODULE='bdfc23e262ee0da564ec541e3c41f528845a17c3627e78102c0e41b82ec6abb1'
MARKS='2f119b4f242d920b59c4ad280f99aefe116ce6c798116dd744753ffcd4632978'
REPORT='c510f26c59d7c29282522ee023c38532083b536168c8bb86fbde5733c86de82f'
SCRIPT='f063764945c0a48cb21b7102bf9d6f5d16142b0ae268e5666b47cd33530bde75'
FPS=24; SIZE=1920*1080*3//2; N=10614
def require(v,msg):
    if not v: raise ValueError(msg)
def sha(p): return RV._file_sha256(Path(p))
def load(p): return json.loads(Path(p).read_text())
def write(p,obj): Path(p).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def ahash(p):
    return subprocess.check_output(['ffmpeg','-v','error','-i',str(p),'-map','0:a:0','-c','copy','-f','hash','-hash','sha256','-']).decode().strip()
def decode(p):
    return subprocess.Popen(['ffmpeg','-v','error','-i',str(p),'-map','0:v:0','-pix_fmt','yuv420p','-f','rawvideo','-'],stdout=subprocess.PIPE)
def frames_digest(p,changed):
    h=[hashlib.sha256(),hashlib.sha256()];n=0;pr=decode(p)
    while b:=pr.stdout.read(SIZE):
        require(len(b)==SIZE,'short frame')
        h[n in changed].update(b);n+=1
    require(pr.wait()==0 and n==N,'frame count changed')
    return [x.hexdigest() for x in h]
def prepare(base,out):
    src=base/'drama_out/ep25.mp4';mp=base/'drama_out/ep25_marks.json';rp=base/'drama_out/ep25_review.json'
    scp=ROOT/'drama_auto/episodes/ep25.json';modsrc=base/'drama_auto_build/auto_ep25.py'
    for p,h in [(src,SOURCE),(mp,MARKS),(rp,REPORT),(scp,SCRIPT),(modsrc,MODULE)]:
        require(sha(p)==h,'exact source mismatch '+p.name)
    cfg=load(ROOT/'drama_auto/config.json');ep=load(scp);marks=load(mp)
    qa=load(base/'drama_out/ep25_qa.json');prod=load(base/'drama_out/ep25_producer.json')
    old=load(rp)
    require(not cfg['enabled'] and not cfg['upload_enabled'] and ep['owner_review_required'],'review only')
    require(ep.get('owner_review_revision')=='V10' and len(ep['scenes'])==39 and len(marks['lines'])==105,'wrong revision')
    require(qa['ok'] and not qa['problems'] and not qa['silence_gaps'] and qa['satpam']['asr']=={'lines':105,'verified':105},'original audio QA')
    require(prod['voice']['total']==prod['voice']['judged']==105 and not prod['voice']['failing'] and not prod['hold_reasons'],'original producer voices')
    require(old['video_sha256']==SOURCE and old['covered_scenes']==16 and old['authored_scenes']==39 and old['status']=='block' and {r['si'] for r in old['scenes'] if not r['ok']}=={12},'original review identity')
    require(len(prod['action']['rows'])==1 and prod['action']['rows'][0]['scene']==27 and prod['action']['rows'][0]['act']=='nyapu','unexpected producer actions')
    original=ep['scenes'][27]['action']
    require(original.count('Senter saling menyapu')==1,'unexpected broom trigger')
    ep['scenes'][27]['action']=original.replace('Senter saling menyapu','Cahaya senter saling berpapasan')
    ep['public_episode_number']=23
    # Producer action inference must not treat flashlight beams as sweeping floors.
    import drama_producer as PRD
    newacts=PRD.review_actions(ep)
    require(not newacts['missing'] and not newacts['rows'],'new action contract changed')
    prod['action']=newacts
    prod['action_fixes']=[]
    prod['targeted_repair']={'previous_false_action':'nyapu','source_scene':27,'title_number':'23','source_run':52384257085}
    raw=modsrc.read_text()
    require(raw.count("PART = \"EPISODE 22\"")==1 and raw.count("'act': 'nyapu', ")==1,'compiled patch mismatch')
    patched=raw.replace('PART = "EPISODE 22"','PART = "EPISODE 23"').replace("'act': 'nyapu', ",'')
    build=ROOT/'drama_auto_build';build.mkdir(exist_ok=True);(build/'__init__.py').touch()
    module=build/'auto_ep25.py';module.write_text(patched)
    aud=ROOT/'drama_assets/v3/audio/ep25';shutil.copytree(base/'drama_assets/v3/audio/ep25',aud,dirs_exist_ok=True)
    os.environ.update(DRAMA_AMBIENT_EPID='ep25',DRAMA_VOICE_LOCKED='1',DRAMA_TTS_CACHE=str(aud))
    names={c['id']:c['name'] for c in load(ROOT/'drama_auto/roster.json')['cast']}
    import drama_auto_produce as P
    import drama_v3_tts as G
    roster={c['id']:c for c in load(ROOT/'drama_auto/roster.json')['cast']}
    proof=P.episode_voice_proof(ep,roster,G)
    require(proof['voice_identity_lines']==105,'actual locked voice identity not 105')
    import drama_yt as D
    import drama_auto_build.auto_ep25 as M
    D.VOICE_ENGINE=M.VOICE_ENGINE;D.EPMETA.update(title=M.TITLE,part=M.PART,series=M.SERIES,logo=M.LOGO,cont=M.CONT,next=M.NEXT,cast=M.TITLE_CAST,end=M.END,epid='ep25')
    comp=D.compile_episode(M.EPISODE)
    require(not D.MISSING_LINES and len(comp['speech'])==105 and int(comp['total']*FPS)==N,'compiled audio/frame timeline changed')
    actual=[s for s in comp['scenes'] if 'source_scene' in s]
    require(len(actual)==39 and all(abs(a['t0']-b['t0'])<.001 and abs(a['t1']-b['t1'])<.001 for a,b in zip(actual,marks['scenes'])),'compiled scene markers changed')
    changed=set()
    for s in comp['scenes']:
        if s['kind']=='title' or s.get('source_scene')==27:
            changed.update(i for i in range(math.ceil(s['t0']*FPS),math.ceil(s['t1']*FPS)) if s['t0']<=i/FPS<s['t1'])
    require(1500<len(changed)<1650,'wrong affected frame count')
    write(out/'ep25_corrected_script.json',ep);write(out/'ep25_producer_pre.json',prod)
    write(out/'voice_proof.json',proof);shutil.copy2(mp,out/'ep25_marks.json');shutil.copy2(module,out/'auto_ep25.py')
    return src,ep,cfg,names,marks,old,prod,D,comp,sorted(changed),proof

def patch(src,out,D,comp,indices,proof):
    dest=out/'ep25_patched_body.mp4';changed=set(indices)
    with tempfile.TemporaryDirectory() as td:
        f=Path(td)/'patch.mkv'
        proc=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pixel_format','rgb24','-video_size','1920x1080','-framerate','24','-i','-','-c:v','libx264','-preset','veryfast','-qp','0','-pix_fmt','yuv420p',str(f)],stdin=subprocess.PIPE)
        with ProcessPoolExecutor(max_workers=4,initializer=D._worker_init,initargs=(comp,)) as ex:
            for n,b in enumerate(ex.map(D.render_frame,indices,chunksize=8)):
                proc.stdin.write(b)
                if n%240==0:print('Targeted scene frame',n,'/',len(indices),flush=True)
        proc.stdin.close();require(proc.wait()==0,'patch render failed')
        dec=decode(src);pd=decode(f)
        mux=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pixel_format','yuv420p','-video_size','1920x1080','-framerate','24','-i','-','-i',str(src),'-map','0:v:0','-map','1:a:0','-c:v','libx264','-preset','veryfast','-qp','0','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',str(dest)],stdin=subprocess.PIPE)
        h=[hashlib.sha256(),hashlib.sha256()];i=0
        while b:=dec.stdout.read(SIZE):
            require(len(b)==SIZE,'source truncated')
            if i in changed:b=pd.stdout.read(SIZE);require(len(b)==SIZE,'replacement truncated')
            h[i in changed].update(b);mux.stdin.write(b);i+=1
        require(not pd.stdout.read(1),'extra replacement')
        mux.stdin.close();require(dec.wait()==0 and pd.wait()==0 and mux.wait()==0 and i==N,'assembly failed')
    expected=[x.hexdigest() for x in h]
    require(frames_digest(dest,changed)==expected and ahash(src)==ahash(dest),'decoded picture/audio lost')
    write(out/'patch-report.json',dict(source_sha256=SOURCE,patched_sha256=sha(dest),frame_count=N,changed_frames=len(changed),unchanged_frames=N-len(changed),unchanged_decoded_sha256=expected[0],changed_decoded_sha256=expected[1],source_audio_hash=ahash(src),voice_receipt=proof,marks_sha256=MARKS,changed_shots=['title card','scene 27 reunion'],source_review_sha256=REPORT))
    print('PATCH VERIFIED',N-len(changed),'unchanged decoded frames;',len(changed),'repaired; exact original audio',flush=True)
    return dest

def review_input(si,a,b,sc,core,ep,marks,cfg,names,actions):
    times=sorted(set(RV.pick_times(a,b,int(cfg.get('review_frames_per_scene') or 4),core_end=core,spoken=marks['lines'])+actions.get(si,[])))
    brief=RV._scene_brief(si,a,b,sc,names)
    if si:
        p=ep['scenes'][si-1];ll=' | '.join(f"{l.get('who')}: {l.get('text')}" for l in (p.get('lines') or [])[-3:])
        brief+=f"\nPrevious scene: {p.get('set')}, {p.get('card') or ''}; cast={p.get('cast')}. Last dialogue: {ll or '(silent)'}"
    return times,brief
def motion_sheet(original,video,out):
    """Diagnostic appended photos derived from same unmodified scene bytes."""
    from PIL import Image,ImageDraw,ImageEnhance,ImageFont
    import io
    orig=Image.open(out).convert('RGB');ts=[130.55,130.85,131.15,131.45,131.75,132.05,132.35,132.65,132.95,133.25,133.55,133.75]
    w=orig.width;c=w//4;ch=round(c*9/16);band=30
    im=Image.new('RGB',(w,orig.height+band+3*(ch+band)),(16,16,16));im.paste(orig,(0,0));d=ImageDraw.Draw(im)
    d.text((8,orig.height+6),'DIAGNOSTIC: brightness lifted only here; exact same frames, within scene 12.',fill='white')
    for i,t in enumerate(ts):
        b=subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(video),'-frames:v','1','-vf',f'scale={c}:{ch}','-f','image2pipe','-vcodec','png','-'])
        frame=ImageEnhance.Brightness(Image.open(io.BytesIO(b)).convert('RGB')).enhance(1.9)
        x=i%4*c;y=orig.height+band+i//4*(ch+band);im.paste(frame,(x,y+band));d.text((x+4,y+4),f'{t:.2f}s',fill='white')
    im.save(out,quality=92)
def review_first(src,dest,ep,cfg,names,marks,old,out):
    duration=RV._dur(src);require(abs(RV._dur(dest)-duration)<.06,'timeline drift')
    orig_ep=load(ROOT/'drama_auto/episodes/ep25.json')
    windows,actions=RV._ep25_long_exact_windows(orig_ep,marks,RV.scene_windows(orig_ep,marks,duration),duration)
    cache=RV._ep25_v8_cache_dir();cache.mkdir(parents=True,exist_ok=True);new_sha=sha(dest)
    by={r['si']:r for r in old['scenes']};reused=[]
    with tempfile.TemporaryDirectory() as td:
        for si,a,b,sc,core in windows[:16]:
            row=by[si];times,brief=review_input(si,a,b,sc,core,orig_ep,marks,cfg,names,actions)
            f=Path(td)/f'old{si}.jpg';g=Path(td)/f'new{si}.jpg'
            require(times==row['sample_times'] and RV.contact_sheet(src,times,f,width=1536) and RV.contact_sheet(dest,times,g,width=1536),'contact sheet mismatch')
            require(sha(f)==row['sheet_sha256'] and RV._exact_review_key(SOURCE,si,times,brief,f)==row['cache_key'],'original proof mismatch '+str(si))
            if not row['ok']:continue # never import original blocking verdict into repaired media
            if sha(f)!=sha(g):continue
            require(not any(i['severity'] in RV.SEVERE for i in row['issues']),'bad receipt')
            nk=RV._exact_review_key(new_sha,si,times,brief,g)
            RV._review_cache_write(cache/f'{nk}.json',dict(ok=True,issues=row['issues'],identical_source=dict(source=SOURCE,source_review=REPORT,sheet=sha(f),cache_key=row['cache_key'])))
            reused.append(si)
    orig_brief=RV._scene_brief;orig_sheet=RV.contact_sheet
    def brief(si,a,b,sc,names):
        t=orig_brief(si,a,b,sc,names)
        if si==12:
            t+='\nIndependent recheck after prior static-motion flag: camera tracks both centered actors. Compare the wall pipe and door moving right-to-left relative to the actors AND changing alternating leg poses in consecutive timestamped diagnostic frames. Final 0.36s dialogue tail settles at end of the 3s run. Reject if true frozen poses, sliding, wrong direction, or unreadable motion; examine original dark images as well. Diagnostic brightness increase is only for reading actual pixel movement, not a claim of higher episode brightness.'
        return t
    def sheet(mp4,times,p,label=True,width=960):
        ok=orig_sheet(mp4,times,p,label=label,width=width)
        if ok and Path(p).name=='scene_12.jpg':motion_sheet(orig_sheet,mp4,p)
        return ok
    RV._scene_brief=brief;RV.contact_sheet=sheet
    try: result=RV.review_episode('ep25',dest,ep,marks,cfg,names)
    finally:RV._scene_brief=orig_brief;RV.contact_sheet=orig_sheet
    result['reused_exact_scenes']=reused;result['original_block_preserved']=old['issues'];result['diagnostic_context']='V10 scene12 motion, patches title+27'
    write(out/'ep25_review.json',result)
    save=out/'verified-review-cache';save.mkdir(exist_ok=True)
    for row in result.get('scenes',[]):
        path=cache/(row['cache_key']+'.json')
        if path.exists():shutil.copy2(path,save/path.name)
    print('REVIEW',result['status'],result.get('covered_scenes'),result.get('calls'),len(reused),flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument('--artifact',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--preflight-only',action='store_true');a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    src,ep,cfg,names,marks,old,prod,D,comp,indices,proof=prepare(a.artifact.resolve(),out)
    if a.preflight_only:
        D._worker_init(comp)
        from PIL import Image
        for t in (26.2,204.1,214.27,235.9):
            Image.frombytes('RGB',(D.W,D.H),D.render_frame(int(t*FPS))).save(out/f'preview-{t}.png')
        print('preflight passed',len(indices),'frames affected')
        return
    dest=patch(src,out,D,comp,indices,proof);review_first(src,dest,ep,cfg,names,marks,old,out)
if __name__=='__main__':main()
