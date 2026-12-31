"""Review-only generation of ep26 voices; keep Pocong candidate separate from approved registry.

This entrypoint NEVER modifies production roster, voice contract, episode, main branch,
publication settings or YouTube. The encrypted handoff includes every take's exact
identity and transcript verification. Rejected/missing takes cannot count as passed.
"""
import argparse,hashlib,json,os,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import drama_v3_tts as G
import drama_voice_identity as VI
import drama_keys
import drama_audio_qa as QA
# Local review-only override: no cartoon caricature. Preserve the locked prebuilt role.
G.ACTING = 'Dialog film natural, cowok dewasa muda Jakarta. Nada bicara stabil di register asli Fenrir, resonansi dada, tidak melompat oktaf, bukan teriak atau falsetto. Emosi disampaikan lewat ritme dan penekanan pendek, tetap natural.'

REQUEST = [{"cid":"bayu","text":"Hei! Sini, kejar kita kalau berani!","dir":"Suara asli Bayu, register dada menengah-rendah seperti percakapan biasanya. Panggil dengan tegas dan berani tetapi jangan jerit tinggi, jangan berubah timbre, teks persis."},{"cid":"bayu","text":"Mas, matiin senter! Cepet!","dir":"Suara Bayu muda Jakarta yang biasa, register dada menengah-rendah, mendesak pelan dan cepat, bukan jerit melengking. Teks persis."},{"cid":"bayu","text":"Mereka lewat... tahan dulu, Mas.","dir":"Suara asli Bayu Fenrir menengah-rendah, pelan sangat hati-hati, tetap bersuara natural (bukan desisan), tenang, cemas, tidak mengubah timbre. Ucap teks persis."}]
GROUPS=[("bayu",)]
def run(shard,out):
    by={}
    for row in REQUEST:
        if row["cid"] in GROUPS[shard]:by.setdefault(row["cid"],[]).append((row["text"],row["dir"]))
    keys=drama_keys.gemini_key_names()
    assert keys,"no configured Gemini keys"
    keys=tuple(dict.fromkeys(keys[shard::len(GROUPS)]+keys[:shard]+keys[shard+1:]))
    out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for cid,items in by.items():
        p=VI.approved_profile(cid);assert p
        assert cid in GROUPS[shard]
        actual=[t for t,d in items]
        # A previous owner-approved archive has voiced F0 median ~134 Hz. Avoid
        # the markedly high register of the rejected lines without changing the voice lock.
        import numpy as np
        from scipy.signal import correlate
        def median_pitch(sm):
            x=np.asarray(sm,dtype=float).reshape(-1)
            if np.max(np.abs(x))>2:x=x/32768.
            sr=G.SR_G;n=int(sr*.055);hop=int(sr*.05);vs=[]
            for j in range(0,len(x)-n,hop):
                a=x[j:j+n];a=a-a.mean()
                if np.sqrt(np.mean(a*a))<.008:continue
                c=correlate(a,a,mode='full',method='fft')[n-1:];lo=int(sr/350);hi=int(sr/75);k=lo+int(np.argmax(c[lo:hi]))
                if c[k]/max(1e-9,c[0])>.48:vs.append(sr/k)
            return float(np.median(vs)) if len(vs)>=5 else None
        for t,d in items:
            for attempt in range(3):
                G.gen_lines(cid,p["voice"],p["voice_style"],[(t,d+[' Bayangkan bicara dengan satu teman dekat, nada tenor rendah yang stabil.',' Pertahankan suara laki-laki dewasa muda, frekuensi dasar kira-kira 130 Hz, jangan mengangkat nada.',' Tegas dengan resonansi dada yang santai, tanpa nada tinggi atau napas berlebihan.'][attempt])],keyvars=keys,max_per_req=1,identity_lock=True)
                f=G.line_path(cid,t)
                if not f.is_file():continue
                hz=median_pitch(G._read(f))
                print("Bayu review pitch",round(hz,1) if hz else None,flush=True)
                if hz is not None and 85<=hz<=185:break
                VI.archive_previous(f)
        for t,d in items:
            f=G.line_path(cid,t); exp=VI.identity(cid,p["voice"],p["voice_style"],t,G.delivery_class(d))
            rec=dict(cid=cid,text=t,voice=p["voice"],file=f.name,identity=exp,passed=False)
            if VI.matches(f,exp):
                sm=G._read(f)
                ok,score,reason=G.verify_line(sm,t,actual)
                issues,sec,db=QA.line_audio_problems(t,sm,G.SR_G,score)
                rec.update(asr=round(score,3),duration=round(sec,3),audio_issues=issues,median_f0=median_pitch(sm))
                if ok and not issues and G.delivery_ok(d,sm) and rec["median_f0"] is not None and 85<=rec["median_f0"]<=185:
                    rec["passed"]=True;rec["sha256"]=VI.sha256(f)
                    assert VI.copy_verified(f,out/f.name,exp)
            rows.append(rec)
    report=dict(review_only=True,shard=shard,expected=len(rows),passed=sum(r["passed"] for r in rows),lines=rows)
    (out/'receipts.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print("Delta voice checks",report["passed"],"/",report["expected"],flush=True)
    return 0 if report["passed"]==report["expected"] else 2
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,choices=range(1),required=True);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args()
    raise SystemExit(run(a.shard,a.out))

