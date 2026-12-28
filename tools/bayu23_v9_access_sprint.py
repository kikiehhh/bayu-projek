#!/usr/bin/env python3
"""Exact Bayu23 V9 access sprint repair. Render only 76 remaining source frames.
Preserve original decoded picture outside those windows and original AAC,
transfer positive review evidence only where exact reviewer inputs match.
Never publish, never regenerate TTS, never queue.
"""
from __future__ import annotations
import argparse, hashlib, json, math, os, subprocess, sys, tempfile
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools import bayu23_v9_review_resume as S
import drama_auto_review as RV

CHANGED={25}
SOURCE='899405e71eae66eba3980af299962146a3d46643cd80e6f40d5bc2022a86a517'
MARKS='c1481ce45e358fc891be0b461490292eecf892b1c3c91967e6e65ff5449c4bdc'
EXPECTED_INPUTS={
 'episodes/ep25.json':'923d4d62b880602e7f72e600d3a7f135ddde589282bb8e3f78ac353b1fc4b3a6',
 'config.json':'8bd4490608f98c78ec356131d3f8e870d39680225cd4571c77edb33db8dc0fbb',
 'roster.json':'595c17a6109a51c363b05a1439a156c5a560734743ed4a74c396000bafce0fbc'}
VOICE_RECEIPT='a0fcfcf2a3bd2e814f56f2e687aeb7c33364d37d60d2e03187a996c1cfb1b111'
FPS=24; SIZE=1920*1080*3//2
def sha(p):return RV._file_sha256(Path(p))
def require(ok,message):
 if not ok:raise ValueError(message)
def audio_hash(p):
 return subprocess.check_output(['ffmpeg','-v','error','-i',str(p),'-map','0:a:0','-c','copy','-f','hash','-hash','sha256','-']).decode().strip()
def decoded(p):
 return subprocess.Popen(['ffmpeg','-v','error','-i',str(p),'-map','0:v:0','-pix_fmt','yuv420p','-f','rawvideo','-'],stdout=subprocess.PIPE)
def digest_frames(p,changed):
 h=[hashlib.sha256(),hashlib.sha256()];i=0;proc=decoded(p)
 while b:=proc.stdout.read(SIZE):
  require(len(b)==SIZE,'truncated raw frame')
  h[i in changed].update(b);i+=1
 require(proc.wait()==0 and i==10098,'decoded count mismatch')
 return [v.hexdigest() for v in h]
def exact_compile(out):
 os.chdir(ROOT);os.environ['DRAMA_AMBIENT_EPID']='ep25';os.environ['DRAMA_VOICE_LOCKED']='1';os.environ['DRAMA_TTS_CACHE']=str(ROOT/'drama_assets/v3/audio/ep25')
 for f,h in EXPECTED_INPUTS.items():require(sha(ROOT/'drama_auto'/f)==h,f'input drift {f}')
 import drama_auto_produce as P
 import drama_satpam as SP
 import drama_v3_tts as G
 import drama_run_gate as RG
 ep=P.jload(P.EPS/'ep25.json'); cfg=P.jload(P.A/'config.json')
 roster={c['id']:c for c in P.jload(P.A/'roster.json')['cast']}
 names={c:r['name'] for c,r in roster.items()}
 require(not cfg['enabled'] and not cfg['upload_enabled'] and ep['owner_review_required'],'must be review only')
 proof=P.episode_voice_proof(ep,roster,G)
 require(proof['voice_identity_lines']==97 and proof['voice_takes_sha256']==VOICE_RECEIPT,'exact 97 voice takes required')
 SP.auto_fix(ep,names,{})
 require(not RG.autofix(ep),'unexpected run stage edits')
 ep['_safe_staging']=False
 build=ROOT/'drama_auto_build';build.mkdir(exist_ok=True);(build/'__init__.py').touch()
 module=build/'auto_ep25.py'
 P.build_module(ep,25,roster,module,cfg=cfg,epid='ep25',commit_bgm=False)
 require(not RG.check_module(module,ep),'run gate failed')
 subprocess.run([sys.executable,'drama_yt.py','--episode','drama_auto_build.auto_ep25','--strict','--frames','176.95,177.50,178.05,178.60,179.15,179.60,192.11,192.66,193.21,193.76,194.31,194.76,277.58,278.13,278.68,279.23,279.78,280.23,280.85','--frame-dir',str(out),'--marks',str(out/'ep25_marks.json'),'--satpam',str(out/'ep25_satpam_geo.json')],check=True)
 require(sha(out/'ep25_marks.json')==MARKS,'compiled marks changed')
 geo=S.load(out/'ep25_satpam_geo.json')
 require(geo['ok'] is True and not geo['problems'] and geo['stats']['frames']==1665,'geometry gate failed')
 import drama_yt as D
 import drama_auto_build.auto_ep25 as M
 D.VOICE_ENGINE=M.VOICE_ENGINE
 D.EPMETA.update(title=M.TITLE,part=M.PART,series=M.SERIES,logo=M.LOGO,cont=M.CONT,next=M.NEXT,cast=M.TITLE_CAST,end=M.END,epid='ep25')
 compiled=D.compile_episode(M.EPISODE)
 require(not D.MISSING_LINES and len(compiled['speech'])==97,'missing locked voice')
 indices=sorted({i for s in compiled['scenes'] if s.get('source_scene') in CHANGED for i in range(math.ceil(s['t0']*FPS),math.ceil(s['t1']*FPS)) if s['t0']<=i/FPS<s['t1']})
 require(len(indices)==76,'unexpected patched frame count')
 return P,D,compiled,module,indices,ep,cfg,roster,names,proof
def patch_movie(src,out,D,compiled,indices,proof):
 dest=out/'ep25_gait_body.mp4'; changed=set(indices)
 with tempfile.TemporaryDirectory() as td:
  patch=Path(td)/'frames.yuv'
  enc=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pixel_format','rgb24','-video_size','1920x1080','-framerate','24','-i','-','-pix_fmt','yuv420p','-f','rawvideo',str(patch)],stdin=subprocess.PIPE)
  with ProcessPoolExecutor(max_workers=4,initializer=D._worker_init,initargs=(compiled,)) as ex:
   for n,frame in enumerate(ex.map(D.render_frame,indices,chunksize=6)):
    enc.stdin.write(frame)
    if n%60==0:print('repaired frame',n,flush=True)
  enc.stdin.close();require(enc.wait()==0 and patch.stat().st_size==len(indices)*SIZE,'patch frame render failed')
  dec=decoded(src)
  mux=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pixel_format','yuv420p','-video_size','1920x1080','-framerate','24','-i','-','-i',str(src),'-map','0:v:0','-map','1:a:0','-c:v','libx264','-preset','veryfast','-qp','0','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',str(dest)],stdin=subprocess.PIPE)
  h=[hashlib.sha256(),hashlib.sha256()];i=0
  with patch.open('rb') as pf:
   while b:=dec.stdout.read(SIZE):
    require(len(b)==SIZE,'source frame truncated')
    if i in changed:b=pf.read(SIZE);require(len(b)==SIZE,'replacement frame truncated')
    h[i in changed].update(b);mux.stdin.write(b);i+=1
   require(not pf.read(1),'unused replacement frame')
  mux.stdin.close();require(dec.wait()==0 and mux.wait()==0 and i==10098,'lossless assembly failed')
 expected=[v.hexdigest() for v in h]
 require(digest_frames(dest,changed)==expected,'decoded frame verification failed')
 require(audio_hash(src)==audio_hash(dest),'AAC audio bytes changed')
 report=dict(original_sha256=SOURCE,output_sha256=sha(dest),frames=i,changed_frames=indices,unchanged_frame_count=i-len(indices),unchanged_decoded_yuv_sha256=expected[0],changed_decoded_yuv_sha256=expected[1],source_audio_hash=audio_hash(src),voice_receipt=proof,marks_sha256=MARKS)
 RV._review_cache_write(out/'patch-report.json',report)
 print('PATCH VERIFIED:',i-len(indices),'unchanged decoded frames, 76 repaired frames, exact original audio',flush=True)
 return dest,report
def transfer_and_review(src,dest,ep,cfg,names,marks,prior,out):
 require(prior['status']=='block' and prior['video_sha256']==SOURCE and prior['covered_scenes']==39 and prior['authored_scenes']==39 and prior['prompt']==RV.PROMPT_VERSION,'prior review not exact')
 by={r['si']:r for r in prior['scenes']}
 require(len(by)==39 and set(by)==set(range(39)) and {i for i,r in by.items() if not r['ok']}==CHANGED,'prior review changed')
 original_sheet=RV.contact_sheet;original_brief=RV._scene_brief
 entries=S.checked_motion_evidence(ep,marks)
 RV._scene_brief=S.motion_evidence_brief(original_brief,entries)
 old_sheet=S.motion_evidence_sheet(original_sheet,entries,src)
 new_sheet=S.motion_evidence_sheet(original_sheet,entries,dest)
 duration=RV._dur(src);require(abs(RV._dur(dest)-duration)<.05,'duration drift')
 windows,actions=RV._ep25_long_exact_windows(ep,marks,RV.scene_windows(ep,marks,duration),duration)
 cache=RV._ep25_v8_cache_dir()
 reused=[];new_sha=sha(dest)
 try:
  with tempfile.TemporaryDirectory() as d:
   for si,a,b,sc,core in windows:
    if si in CHANGED:continue
    row=by[si]
    times=sorted(set(RV.pick_times(a,b,int(cfg.get('review_frames_per_scene') or 4),core_end=core,spoken=marks['lines'])+actions.get(si,[])))
    brief=RV._scene_brief(si,a,b,sc,names)
    if si:
     p=ep['scenes'][si-1]
     ll=' | '.join(f"{l.get('who')}: {l.get('text')}" for l in (p.get('lines') or [])[-3:])
     brief+=f"\nPrevious scene: {p.get('set')}, {p.get('card') or ''}; cast={p.get('cast')}. Last dialogue: {ll or '(silent)'}"
    f=Path(d)/'old'/f'scene_{si:02d}.jpg';g=Path(d)/'new'/f'scene_{si:02d}.jpg'
    f.parent.mkdir(exist_ok=True);g.parent.mkdir(exist_ok=True)
    require(times==row['sample_times'] and old_sheet(src,times,f,width=1536) and new_sheet(dest,times,g,width=1536),f'scene {si} missing sampled evidence')
    # Never transfer if actual bytes or reviewer prompt key differ. It then requires a new judgment.
    key=RV._exact_review_key(SOURCE,si,times,brief,f)
    if sha(f)!=row['sheet_sha256'] or key!=row['cache_key'] or sha(g)!=sha(f):continue
    old=RV._review_cache_read(cache/f'{key}.json')
    if old is None or old.get('ok') is not True:continue
    issues=[dict(i,si=si) for i in old['issues']]
    for i in issues:i.setdefault('severity','warn')
    require(issues==row['issues'] and not any(i['severity'] in RV.SEVERE for i in issues),'positive evidence mismatch')
    nk=RV._exact_review_key(new_sha,si,times,brief,g)
    RV._review_cache_write(cache/f'{nk}.json',{'ok':True,'issues':old['issues'],'identical_scene_evidence':{'source_video':SOURCE,'source_cache_key':key,'sheet_sha256':sha(g),'source_review_run':52335222458}})
    reused.append(si)
  print('Reused exact positive scene inputs',len(reused),flush=True)
  RV.contact_sheet=new_sheet
  result=RV.review_episode('ep25',dest,ep,marks,cfg,names)
 finally:RV._scene_brief=original_brief;RV.contact_sheet=original_sheet
 result['reused_exact_scenes']=reused
 RV._review_cache_write(out/'ep25_gait_review.json',result)
 # Preserve completed exact new verdicts even if API capacity defers. A
 # later review-only run can validate these same keys without rendering.
 import shutil
 saved=out/'verified-review-cache';saved.mkdir(exist_ok=True)
 for row in result.get('scenes',[]):
  k=row.get('cache_key','')
  require(len(k)==32 and all(c in '0123456789abcdef' for c in k),'invalid cache key')
  f=cache/f'{k}.json'
  if RV._review_cache_read(f) is not None:shutil.copy2(f,saved/f.name)
 print('REVIEW',result.get('status'),result.get('covered_scenes'),result.get('calls'),flush=True)
 return result
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--artifact',required=True,type=Path);ap.add_argument('--prior',required=True,type=Path);ap.add_argument('--out',required=True,type=Path);ap.add_argument('--run-meta',required=True,type=Path);ap.add_argument('--artifact-meta',required=True,type=Path);a=ap.parse_args()
 out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
 S.source_identity(S.load(a.run_meta),S.load(a.artifact_meta))
 src,marks_path,_,_=S.preflight_files(a.artifact);src=src.resolve()
 require(sha(marks_path)==MARKS,'source marks changed')
 prior=S.load(a.prior)
 src=(a.prior.parent/'ep25_gait_body.mp4').resolve()
 require(sha(src)==SOURCE,'prior repaired body digest mismatch')
 prev=S.load(a.prior.parent/'patch-report.json')
 require(prev['output_sha256']==SOURCE and prev['unchanged_frame_count']==9872 and prev['marks_sha256']==MARKS and prev['source_audio_hash']==audio_hash(src),'prior patch receipt mismatch')
 import shutil
 cache=RV._ep25_v8_cache_dir();cache.mkdir(parents=True,exist_ok=True)
 for row in prior['scenes']:
  if row['si'] in CHANGED:continue
  key=row['cache_key']
  require(len(key)==32 and all(c in '0123456789abcdef' for c in key),'invalid prior cache key')
  shutil.copy2(a.prior.parent/'verified-review-cache'/f'{key}.json',cache/f'{key}.json')
 P,D,compiled,module,indices,ep,cfg,roster,names,proof=exact_compile(out)
 # Source script's original authored rows are needed for identical reviewer briefs.
 ep=S.load(ROOT/'drama_auto/episodes/ep25.json');marks=S.load(marks_path)
 dest,patch=patch_movie(src,out,D,compiled,indices,proof)
 result=transfer_and_review(src,dest,ep,cfg,names,marks,prior,out)
 if not (result.get('ok') is True and result.get('status')=='ok' and result.get('covered_scenes')==39 and not any(i['severity'] in RV.SEVERE for i in result.get('issues',[]))):return
 import drama_producer as PRD
 prod=S.load(S.artifact_file(a.artifact,'ep25_producer.json'))
 # Explicitly verify these calls, rather than accepting post_render's exception fallback.
 PRD.act_windows(module);PRD.review_footing_module(module)
 import drama_expr as EX
 EX.check_module(module,prod.get('_ep'))
 prod=PRD.post_render(prod,dest,module,names,vision=True)
 PRD.save(prod,out/'ep25_producer.json')
 require(prod['verdict']=='ACCEPT' and not prod['hold_reasons'],'producer blocked')
 import human_outro
 final=out/'ep25_final_review.mp4'
 human_outro.append_outro(dest,final,base=ROOT)
 dur=P.ffprobe_dur(final);lufs=P.loudness(final)
 require(300<=dur<=600+human_outro.reserved_seconds(ROOT)+1 and -20<=lufs<=-11,'final duration/loudness gate')
 import drama_audio_qa as QA
 gaps=QA.silence_scan(final,min_gap=QA.SILENCE_MAX_GAP)
 require(not any(g.get('duration') is None or g['duration']>float(cfg.get('qa_silence_hold_s',6.)) for g in gaps),'final silence gate')
 RV._review_cache_write(out/'final-review.json',dict(ok=True,final_sha256=sha(final),body_sha256=sha(dest),producer='ACCEPT',visual=39,voices=97,duration_s=dur,loudness_lufs=lufs,review_only=True))
 print('FINAL REVIEW READY (not published)',dur,lufs,flush=True)
if __name__=='__main__':main()
