import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import drama_auto_produce as P
import drama_auto_publish as PUB
import drama_audio_qa as QA
import drama_keys as K
import drama_v3_tts as G
import drama_voice_identity as I

def tone(hz=140):
    t=np.arange(24000)/24000
    return .3*np.sin(2*np.pi*hz*t)

def cast(cid):
    return I.REGISTRY["voices"][cid]

def one_line(cid="udin", text="Iya, Bang!", direction="ceria"):
    return {"scenes":[{"lines":[{"who":cid,"text":text,"dir":direction}]}]}

def proof(cid="udin", text="Iya, Bang!", direction="ceria"):
    c=cast(cid)
    return I.identity(cid,c["voice"],c["voice_style"],text,G.delivery_class(direction))

class VoiceLockTests(unittest.TestCase):
    def test_full_canonical_cast_and_wrong_model_or_profile(self):
        roster=json.loads((P.A/"roster.json").read_text())["cast"]
        self.assertEqual({c["id"] for c in roster}, set(I.REGISTRY["voices"]))
        self.assertEqual(I.REGISTRY["voices"]["udin"]["voice"],"Alnilam")
        self.assertIn("galon",I.REGISTRY["voices"]["udin"]["voice_style"])
        for c in roster:
            with self.subTest(cid=c["id"]):
                if c["id"] in I.REGISTRY.get("never_cast", []):
                    with self.assertRaisesRegex(ValueError,"belum punya profil"):
                        I.identity(c["id"],c["voice"],c["voice_style"],"ya","normal")
                    continue
                lock=I.identity(c["id"],c["voice"],c["voice_style"],"ya","normal")
                self.assertEqual(lock["model"],"gemini-2.5-flash-preview-tts")
                with self.assertRaisesRegex(ValueError,"roster berbeda"):
                    I.identity(c["id"],c["voice"],c["voice_style"]+"Ganti gaya","ya","normal")
                with self.assertRaisesRegex(ValueError,"roster berbeda"):
                    I.identity(c["id"],"DifferentVoice",c["voice_style"],"ya","normal")
        with self.assertRaisesRegex(ValueError,"belum punya profil"):
            I.identity("unnamed_guest","Alnilam","", "ya","normal")

    def test_live_production_entry_reuses_only_exact_udins_between_series(self):
        with tempfile.TemporaryDirectory() as root:
            audio=Path(root)/"audio"
            shared=audio/"_shared"/"bayu"
            shared.mkdir(parents=True)
            cache=Path(root)/"nicol-cache"
            name=G.line_path("udin","Iya, Bang!").name
            good=shared/name
            G._write(good,tone())
            I.bind(good,proof())
            past=audio/"ep03"
            past.mkdir()
            old=past/name
            G._write(old,tone(180))  # unsupported legacy take (not a known voice)
            with patch.object(P,"AUDIO",audio),patch.object(G,"CACHE",cache), \
                    patch.object(G,"verify_line",return_value=(True,1,None)), \
                    patch.object(G,"delivery_ok",return_value=True), \
                    patch.object(QA,"line_audio_problems",return_value=([],1,-16)), \
                    patch.object(G,"gen_lines",side_effect=AssertionError("valid shared bank must be reused")), \
                    patch.object(K,"gemini_key_names",return_value=[]):
                missing,_,_=P.voices_stage("ep03",one_line(),{"udin":cast("udin")},{},0)
                self.assertEqual(missing,0)
                self.assertTrue(I.matches(old,proof()))
                self.assertEqual(I.sha256(old),I.sha256(good))
                self.assertTrue(list((past/"rejected").glob("*.wav")))
                m=P.episode_voice_proof(one_line(),{"udin":cast("udin")},G)
                self.assertTrue(I.current_render(m))
                self.assertEqual(m["voice_identity_lines"],1)

    def test_archive_integrity_wrong_delivery_and_wrong_person_not_used(self):
        with tempfile.TemporaryDirectory() as root:
            audio=Path(root)/"audio"
            wav=audio/"ep01"/G.line_path("udin","Iya, Bang!").name
            wav.parent.mkdir(parents=True)
            G._write(wav,tone())
            I.bind(wav,proof(direction="berbisik"))
            idx=I.bank_index(audio)
            self.assertFalse(I.from_bank(idx,Path(root)/wav.name,proof()))
            self.assertFalse(I.matches(wav,proof(cid="bayu",direction="berbisik")))
            self.assertTrue(I.matches(wav,proof(direction="berbisik")))
            with wav.open("ab") as f: f.write(b"tampered")
            self.assertFalse(I.matches(wav,proof(direction="berbisik")))
            self.assertTrue(wav.exists())

    def test_tts_key_rotation_never_changes_model_or_uses_edge_for_udins(self):
        calls=[]
        def provider(prompt,voice,path,keyvar=None,model=None):
            calls.append((keyvar,model,voice,prompt))
            G.LAST_DELAY=None
            G.LAST_HTTP=429 if keyvar=="FIRST" else None
            if G.LAST_HTTP:return False
            G._write(path,tone())
            return True
        with tempfile.TemporaryDirectory() as raw, \
                patch.object(G,"CACHE",Path(raw)), patch.object(G,"tts",provider), \
                patch.object(G,"_COOLDOWNS_LOADED",[True]), patch.object(G,"DEAD_PAIRS",set()), \
                patch.object(G,"DEAD_KEYS",set()),patch.object(G,"DEAD_MODELS",set()), \
                patch.object(G,"asr",return_value="Iya, Bang!"),patch.object(G,"delivery_ok",return_value=True), \
                patch.object(QA,"line_audio_problems",return_value=([],1,-16)), \
                patch.object(G.time,"sleep"),patch.object(K,"mark_exhausted"), \
                patch.dict("os.environ",{"DRAMA_TTS_MODELS":"gemini-not-approved","DRAMA_TTS_EDGE_FALLBACK":"1"}), \
                patch.object(G,"edge_line",side_effect=AssertionError("voice drift through Edge")):
            for series,episode in (("Bayu","ep20"),("Nicol","ep05")):
                with self.subTest(series=series):
                    c=cast("udin")
                    # Start each series from its own working cache but same cast contract.
                    G.CACHE=Path(raw)/episode
                    G.DEAD_PAIRS.clear()
                    G.DEAD_KEYS.clear()
                    result=G.gen_lines("udin",c["voice"],c["voice_style"],[("Iya, Bang!","ceria")],
                                       keyvars=("FIRST","SECOND"),max_per_req=1,identity_lock=True,log=lambda *_:None)
                    self.assertEqual(result[0][1],"generated")
                    self.assertTrue(I.matches(G.line_path("udin","Iya, Bang!"),proof()))
            self.assertEqual([c[:3] for c in calls],[("FIRST",I.MODEL,"Alnilam"),("SECOND",I.MODEL,"Alnilam")]*2)
            self.assertEqual(calls[0][3],calls[2][3])
            self.assertTrue(calls[0][3].startswith(cast("udin")["voice_style"]))
            with patch.object(G,"tts_rotate",return_value=False):
                r=G.gen_lines("udin",cast("udin")["voice"],cast("udin")["voice_style"],[("Jangan!", "serius")],
                              keyvars=("FIRST",),identity_lock=True,log=lambda *_:None)
            self.assertEqual(r,[("Jangan!","failed",None)])
            self.assertFalse(G.line_path("udin","Jangan!").exists())

    def test_production_rejects_unknown_and_old_unstamped_without_deleting_archive(self):
        with tempfile.TemporaryDirectory() as root:
            audio=Path(root)/"audio"
            past=audio/"ep03"
            past.mkdir(parents=True)
            name=G.line_path("udin","Iya, Bang!").name
            old=past/name
            G._write(old,tone())
            cache=Path(root)/"cache"
            with patch.object(P,"AUDIO",audio),patch.object(G,"CACHE",cache),patch.object(K,"gemini_key_names",return_value=[]):
                missing,_,_=P.voices_stage("ep03",one_line(),{"udin":cast("udin")},{},0)
                self.assertEqual(missing,1)
                self.assertTrue(old.is_file())
                self.assertFalse((cache/name).exists())
                with self.assertRaisesRegex(ValueError,"belum punya profil"):
                    P.voices_stage("ep03",one_line("niko"),{}, {},0)
                with self.assertRaisesRegex(ValueError,"identitas terverifikasi"):
                    P.episode_voice_proof(one_line(),{"udin":cast("udin")},G)

    def test_standard_publish_refuses_score_only_and_requires_exact_short_parent(self):
        with tempfile.TemporaryDirectory() as root:
            d=Path(root); meta=d/"meta"; meta.mkdir()
            episode=d/"ep20.mp4"; short=d/"short_ep20.mp4"
            episode.write_bytes(b"fixture full")
            short.write_bytes(b"fixture short")
            full_score=PUB.Score.stamp(episode)
            (meta/"ep20.json").write_text(json.dumps(full_score))
            self.assertEqual(PUB.ready_episode_ids(meta, {episode.name}, set()), [])
            with patch.object(PUB,"A",d),patch.object(PUB,"gh"),patch.object(PUB,"record_publish_hold"):
                with self.assertRaisesRegex(SystemExit,"locked voice proof"):
                    PUB.attempt_upload("ep20",{episode.name},d,publish_main=lambda *_:self.fail("should not publish"))
            proof_fields=dict(voice_identity_policy=I.POLICY,voice_contract_sha256=I.contract_id(),
                              voice_takes_sha256="a"*64,voice_identity_lines=5)
            full_meta={**full_score,**proof_fields}
            (meta/"ep20.json").write_text(json.dumps(full_meta))
            self.assertEqual(PUB.ready_episode_ids(meta,{episode.name},set()),["ep20"])
            smeta={**PUB.Score.stamp(short),**proof_fields,"source_episode":"ep20","description":"Episode {FULL_URL}"}
            self.assertTrue(PUB.short_meta_current("short_ep20",smeta,meta))
            smeta["voice_takes_sha256"]="b"*64
            self.assertFalse(PUB.short_meta_current("short_ep20",smeta,meta))
            (meta/"short_ep20.json").write_text(json.dumps(smeta))
            from types import SimpleNamespace
            with patch.object(PUB,"A",d),patch.object(PUB,"gh",return_value=json.dumps({"assets":[{"name":short.name}]})), \
                    patch.dict("sys.modules",{"drama_publish":SimpleNamespace(main=lambda *_: self.fail("mismatched short published"))}):
                self.assertEqual(PUB.publish_short({},{"videos":[{"episode_id":"ep20","url":"u"}]},
                                                   "short_ep20","workflow_dispatch","2026-12-13",d), 0)

    def test_renderer_consumes_proven_bytes_only(self):
        import drama_yt as R
        with tempfile.TemporaryDirectory() as root,patch.object(G,"CACHE",Path(root)), \
                patch.dict("os.environ",{"DRAMA_VOICE_LOCKED":"1"}):
            p=G.line_path("udin","Iya, Bang!")
            G._write(p,tone())
            self.assertIsNone(R._gemini_line("Iya, Bang!","udin"))
            I.bind(p,proof())
            self.assertIsNotNone(R._gemini_line("Iya, Bang!","udin"))
            with patch.object(R,"VOICE_ENGINE","edge"):
                with self.assertRaisesRegex(ValueError,"requires Gemini"):
                    R.tts("Iya, Bang!","udin")

if __name__=="__main__":
    unittest.main()
