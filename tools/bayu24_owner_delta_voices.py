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

REQUEST = [{'cid': 'bayu', 'text': 'Oke, gue sama Mas Suzuki pancing hantunya dulu.', 'dir': 'Bisik pelan cemas dan jelas, seperti rencana bersembunyi. Bahasa Indonesia natural, teks persis.'}, {'cid': 'nicol', 'text': 'Kalau udah aman, gue sama Iqbal masuk ambil Udin.', 'dir': 'Bisik pelan cemas dan jelas, seperti rencana bersembunyi. Bahasa Indonesia natural, teks persis.'}, {'cid': 'iqbal', 'text': 'Siap, Bang. Bonekanya Ara juga jangan lupa.', 'dir': 'Bisik pelan cemas dan jelas, seperti rencana bersembunyi. Bahasa Indonesia natural, teks persis.'}, {'cid': 'suzuki', 'text': 'Iya, Cong. Biar mereka lihat kita. Jangan sampai kita kepisah!', 'dir': 'panik ketakutan, napas terengah-engah, suara gemetar, Natural, logat Madura sesuai profil; ritme hidup, tidak dibuat-buat.'}, {'cid': 'kunti', 'text': 'Manaaa merekaaa...', 'dir': 'Suara kuntilanak perempuan hantu, serak berat, rendah dan hambar seperti zombie, tahan vokal panjang. Pelan merayap, jelas, tidak menjerit atau nada manusia normal. Ucap teks persis, jangan tambah kata.'}, {'cid': 'sundel_voice', 'text': 'Gini amat kerja jadi hantu.', 'dir': 'Suara Sundel Bolong yang sama, serak berat seperti sebelumnya, mengeluh capek dan kesal, komedi datar tapi masih horor. Kalimat persis, tanpa tawa tambahan.'}, {'cid': 'udin', 'text': 'Iya, Dek. Kita cari tempat aman dulu, ya.', 'dir': 'Natural bahasa Indonesia, tergesa tapi jelas. Ucap teks persis.'}, {'cid': 'nicol', 'text': 'Pintunya kekunci! Bal, coba bantu gue!', 'dir': 'Natural bahasa Indonesia, tergesa tapi jelas. Ucap teks persis.'}, {'cid': 'iqbal', 'text': 'Nggak bisa, Bang. Kekunci dari dalem!', 'dir': 'Natural bahasa Indonesia, tergesa tapi jelas. Ucap teks persis.'}]
GROUPS=[("bayu","nicol","iqbal"),("suzuki","udin"),("kunti","sundel_voice")]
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
        G.gen_lines(cid,p["voice"],p["voice_style"],items,keyvars=keys,max_per_req=2,identity_lock=True)
        for t,d in items:
            f=G.line_path(cid,t); exp=VI.identity(cid,p["voice"],p["voice_style"],t,G.delivery_class(d))
            rec=dict(cid=cid,text=t,voice=p["voice"],file=f.name,identity=exp,passed=False)
            if VI.matches(f,exp):
                sm=G._read(f)
                ok,score,reason=G.verify_line(sm,t,actual)
                issues,sec,db=QA.line_audio_problems(t,sm,G.SR_G,score)
                rec.update(asr=round(score,3),duration=round(sec,3),audio_issues=issues)
                if ok and not issues and G.delivery_ok(d,sm):
                    rec["passed"]=True;rec["sha256"]=VI.sha256(f)
                    assert VI.copy_verified(f,out/f.name,exp)
            rows.append(rec)
    report=dict(review_only=True,shard=shard,expected=len(rows),passed=sum(r["passed"] for r in rows),lines=rows)
    (out/'receipts.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print("Delta voice checks",report["passed"],"/",report["expected"],flush=True)
    return 0 if report["passed"]==report["expected"] else 2
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,choices=range(3),required=True);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args()
    raise SystemExit(run(a.shard,a.out))

