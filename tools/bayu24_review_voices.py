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

CANDIDATE={"name":"Pocong Merah","voice":"Rukhbat","voice_style":"Kamu Pocong Merah, hantu laki-laki Indonesia dewasa. Suara berat, agak serak, dingin dan menyeramkan seperti aktor horor, nada menuntut, artikulasi jelas dalam bahasa Indonesia alami. Pertahankan satu warna suara; bukan robot, bukan teriak cempreng. Akhiran boleh menggema pendek, jangan tambahkan kata."}
GROUPS=[("bayu","iqbal","ara_hantu"),("nicol","udin","suzuki"),("tari","hantu_dokter","suster_ngesot","pocong_voice")]
def run(shard,out):
    ep=json.loads((ROOT/'drama_auto/episodes/ep26.json').read_text())
    assert ep["id"]=="ep26" and ep["story_revision"]=="rescue-crossover-v7-pinset-parkir-11siang-review" and ep["owner_review_required"] is True and ep["render_ready"] is False
    assert VI.approved_profile("pocong_voice") is None
    VI.REGISTRY["additional_voices"]["pocong_voice"]=CANDIDATE
    by={}
    for sc in ep["scenes"]:
        for l in sc.get("lines",[]):
            if l["who"] in GROUPS[shard]:by.setdefault(l["who"],[]).append((l["text"],l["dir"]))
    by={k:list(dict.fromkeys(v)) for k,v in by.items()}
    assert set(by)==set(GROUPS[shard])
    assert sum(len(sc.get("lines",[])) for sc in ep["scenes"])==90
    bank=VI.bank_index(ROOT/'drama_assets/v3/audio')
    keys=drama_keys.gemini_key_names()
    assert keys,"no configured Gemini keys"
    keys=tuple(keys[shard::len(GROUPS)]+keys[:shard]+keys[shard+1:])
    keys=tuple(dict.fromkeys(keys))
    out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for cid,items in by.items():
        p=VI.approved_profile(cid);assert p
        actual=[t for t,d in items]
        for t,d in items:
            f=G.line_path(cid,t);exp=VI.identity(cid,p["voice"],p["voice_style"],t,G.delivery_class(d))
            if not VI.matches(f,exp):VI.from_bank(bank,f,exp)
        # This only generates absent takes, always the authorized Gemini model/profile.
        G.gen_lines(cid,p["voice"],p["voice_style"],items,keyvars=keys,max_per_req=4,identity_lock=True)
        for t,d in items:
            f=G.line_path(cid,t);exp=VI.identity(cid,p["voice"],p["voice_style"],t,G.delivery_class(d))
            rec=dict(cid=cid,text=t,voice=p["voice"],file=f.name,identity=exp,candidate=(cid=="pocong_voice"),passed=False)
            if VI.matches(f,exp):
                sm=G._read(f)
                ok,score,reason=G.verify_line(sm,t,actual)
                issues,sec,db=QA.line_audio_problems(t,sm,G.SR_G,score)
                rec.update(asr=round(score,3),duration=round(sec,3),audio_issues=issues)
                if ok and not issues and G.delivery_ok(d,sm):
                    rec["passed"]=True;rec["sha256"]=VI.sha256(f)
                    assert VI.copy_verified(f,out/f.name,exp)
            rows.append(rec)
    report=dict(review_only=True,pocong_profile_status="PROVISIONAL_NEW_OWNER_REVIEW_REQUIRED",pocong_candidate=CANDIDATE,shard=shard,expected=len(rows),passed=sum(r["passed"] for r in rows),lines=rows,episode_sha256=hashlib.sha256((ROOT/'drama_auto/episodes/ep26.json').read_bytes()).hexdigest())
    (out/'receipts.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print("Voice checks",report["passed"],"/",report["expected"],flush=True)
    return 0 if report["passed"]==report["expected"] else 2
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,choices=range(3),required=True);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args()
    raise SystemExit(run(a.shard,a.out))
