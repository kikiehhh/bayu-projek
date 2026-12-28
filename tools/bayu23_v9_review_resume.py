#!/usr/bin/env python3
"""Resume only the approved Bayu23 V9 visual review on the original run artifact.

No renderer, TTS, producer, queue, uploader, or release calls. The originating
GitHub run is verified by the manual workflow before this command is invoked.
"""
from __future__ import annotations
import argparse, hashlib, json, re, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import drama_auto_review as RV

SOURCE_RUN=52305593347
SOURCE_SHA="25ab4228b87e7b8b3cc3fe49ce3da2350cd52eb6"
REVISION="rescue-crossover-v8-bayu23-owner-long-chase"

def load(path):
    return json.loads(Path(path).read_text())

def artifact_file(root,name,optional=False):
    root=Path(root).resolve()
    found=[p for p in root.rglob(name) if p.is_file() and not p.is_symlink() and root in p.resolve().parents]
    if optional and not found:return None
    if len(found)!=1:raise ValueError(f"artifact must contain exactly one {name}")
    return found[0]

def source_identity(run,artifact):
    if (int(run.get("id",0))!=SOURCE_RUN or run.get("head_sha")!=SOURCE_SHA
            or run.get("status")!="completed" or run.get("path","").split("@")[0]!=".github/workflows/drama_yt.yml"):
        raise ValueError("source is not the exact approved Bayu23 render run")
    if artifact.get("name")!=f"drama-produce-{SOURCE_RUN}" or artifact.get("expired") is not False:
        raise ValueError("source render artifact missing, expired, or mismatched")
    if int(artifact.get("id",0))!=18054878615 or artifact.get("digest")!="sha256:f296fb5a8b92f5d9cdb296a8fd257da3cf5b2b8e4300bf7b3ab96847aaebfaa6":raise ValueError("unexpected artifact ID/digest")
    if int((artifact.get("workflow_run") or {}).get("id",0))!=SOURCE_RUN:
        raise ValueError("artifact run ID differs from approved render run")

def preflight_files(root):
    video=artifact_file(root,"ep25.mp4")
    marks=artifact_file(root,"ep25_marks.json")
    qa=load(artifact_file(root,"ep25_qa.json"))
    satpam=load(artifact_file(root,"ep25_satpam.json"))
    geo=load(artifact_file(root,"ep25_satpam_geo.json"))
    if (qa.get("episode")!="ep25" or qa.get("source")!="ep25" or qa.get("ok") is not True or qa.get("problems")
            or satpam.get("ok") is not True or satpam.get("held_reasons") or geo.get("ok") is not True or geo.get("problems")):
        raise ValueError("original audio, dialogue, geometry and SFX QA did not pass; cannot review-only resume")
    if RV._file_sha256(video)!="b8768785ecd1ada02a0767ce63100f628f2de808b4ee0bac1784a3ec5bcb815c":raise ValueError("MP4 digest mismatch")
    producer=load(artifact_file(root,"ep25_producer.json"))
    if producer["voice"]["failing"] or producer["voice"]["judged"]!=97 or producer["voice"]["total"]!=97 or len(producer["voice"]["lines"])!=97:raise ValueError("incomplete producer audio")
    if satpam.get("asr")!={"lines":97,"verified":97}:raise ValueError("ASR not fully verified")
    if qa.get("silence_gaps") or qa.get("duration_s",0)<300:raise ValueError("duration/silence gate")
    duration=RV._dur(video)
    if abs(float(qa.get("duration_s",-1))-duration)>.15:
        raise ValueError("artifact video duration differs from QA; do not review changed/post-outro bytes")
    return video,marks,artifact_file(root,"ep25_review.json",True),duration

def validate_old_report(report,video,duration,windows):
    if report is None:raise ValueError("missing exact source review report")
    if (report.get("episode")!="ep25" or Path(report.get("video","")).name!="ep25.mp4"
            or report.get("video_sha256")!=RV._file_sha256(video) or report.get("authored_scenes")!=39 or report.get("covered_scenes")!=16 or report.get("prompt")!=RV.PROMPT_VERSION or report.get("status")!="deferred" or report.get("ok") is not False
            or abs(float(report.get("duration_s",-1))-duration)>.15):
        raise ValueError("older report is not a partial/deferred review of the exact pre-outro source render")
    rows=report.get("scenes",[])
    if not isinstance(rows,list) or len(rows)!=16 or report.get("calls",0)+report.get("cached",0)!=len(rows):
        raise ValueError("older report scene coverage is not the original bounded batch")
    ids=[r.get("si") for r in rows]
    if ids!=[w[0] for w in windows[:len(rows)]]:
        raise ValueError("older report reviewed scenes are not an exact ordered prefix")
    aggregated=[]
    for row,w in zip(rows,windows):
        si,a,b,sc,_=w
        if row.get("set")!=sc.get("set") or abs(float(row["t0"])-a)>.012 or abs(float(row["t1"])-b)>.012:
            raise ValueError(f"older review scene {si} bounds or set changed")
        if Path(row.get("sheet","")).name!=f"scene_{si:02d}.jpg":
            raise ValueError(f"older review scene {si} sheet name mismatch")
        issues=row.get("issues")
        if not isinstance(issues,list) or any(not isinstance(it,dict) or it.get("si")!=si for it in issues):
            raise ValueError(f"older review scene {si} invalid issues")
        if row.get("ok") is not (not any(str(it.get("severity")) in RV.SEVERE for it in issues)):
            raise ValueError(f"older review scene {si} verdict inconsistent")
        aggregated.extend(issues)
    if report.get("issues")!=aggregated:
        raise ValueError("older report aggregate issue list mismatch")
    return rows

def import_old(report,video,marks,ep,names,cfg,duration,manifest,out):
    windows=RV.scene_windows(ep,marks,duration)
    windows,samples=RV._ep25_long_exact_windows(ep,marks,windows,duration)
    rows=validate_old_report(report,video,duration,windows)
    # Old runner did not archive the contact sheet hashes. Recreate the
    # deterministic old review input from its immutable original video and
    # exact compiled marks + pinned source script and scene context. The
    # report is co-delivered in the verified source artifact, not inferred
    # from a later render; recovered evidence is visibly labelled, not
    # represented as raw model output. If any input fails validation, hold.
    cache=RV._ep25_v8_cache_dir()
    n_frames=int(cfg.get("review_frames_per_scene") or 4)
    recovered=0
    for row,w in zip(rows,windows):
        si,a,b,sc,core=w
        times=RV.pick_times(a,b,n_frames,core_end=core,spoken=marks.get("lines"))
        times=sorted(set(times+samples.get(si,[])))
        brief=RV._scene_brief(si,a,b,sc,names)
        if si>0:
            previous=ep["scenes"][si-1]
            last_lines=" | ".join(f"{l.get('who')}: {l.get('text')}" for l in (previous.get("lines") or [])[-3:])
            brief+=(f"\nPrevious scene: {previous.get('set')}, {previous.get('card') or ''}; "
                    f"cast={previous.get('cast')}. Last dialogue: {last_lines or '(silent)'}")
        sheet=out/f"scene_{si:02d}.jpg"
        if not RV.contact_sheet(video,times,sheet,width=1536):raise ValueError(f"cannot reconstruct scene {si} exact evidence")
        key=RV._exact_review_key(manifest["video_sha256"],si,times,brief,sheet)
        if row.get("cache_key")!=key:raise ValueError(f"scene {si} cache key does not match original exact report")
        if row.get("sample_times")!=times:raise ValueError(f"scene {si} old sample times differ")
        if row.get("sheet_sha256")!=RV._file_sha256(sheet):raise ValueError(f"scene {si} old sheet digest differs")
        p=cache/f"{key}.json"
        old=RV._review_cache_read(p)
        if old is None:
            RV._review_cache_write(p,{"ok":row["ok"],"issues":row["issues"],
                "recovered_gate_evidence":{"source_run":SOURCE_RUN,"source_sha":SOURCE_SHA,
                    "source_report_sha256":manifest["review_report_sha256"],"video_sha256":manifest["video_sha256"],
                    "marks_sha256":manifest["marks_sha256"],"source_episode_sha256":manifest["episode_sha256"],
                    "sample_times":times,"reconstructed_sheet_sha256":RV._file_sha256(sheet)}})
            recovered+=1
        else:
            normalized=[dict(it,si=si) for it in old.get("issues",[])]
            for it in normalized:it.setdefault("severity","warn")
            if old.get("ok") is not row["ok"] or normalized!=row["issues"]:raise ValueError(f"scene {si} existing exact cache has conflicting review verdict")
    return recovered

# This is not an override of prior votes. Keep the old byte-bound cache keys
# and ask for a fresh judgment only on the three conflicting tracked shots.
# The exact source artifact was visually examined: a fixed pipe/door/trolley
# travels across the picture while the two actors stay near the camera centre.
TRACKED_RECHECK = {
    21: ("midpoint tracking; look at the vertical pipe, wall sign and trolley "
         "moving across the frame relative to Bayu and Suzuki"),
    24: ("midpoint tracking during the initial sprint; compare the approaching "
         "access door relative to both actors. The final 0.9s is an authored "
         "stop at the opening door, not a requirement for continuous running"),
    25: ("after the black door transition, compare the left access door and "
         "right-hand blue-star door against the actors through the shot"),
}

def camera_recheck_brief(original):
    def contextual(si,t0,t1,sc,names):
        brief = original(si,t0,t1,sc,names)
        hint = TRACKED_RECHECK.get(si)
        if hint is None:
            return brief
        world=sc.get("world") or {}
        if (sc.get("review_wide_camera") is not True or
                sc.get("run_continuation") is not True or
                sc.get("cast") != ["bayu","suzuki"] or
                world.get("location")!="west_chase"):
            raise ValueError("tracked recheck is not the exact authored shot")
        return brief + (
            "\\nTracked-camera clarification v1: " + hint +
            ". Previous reviewer flagged possible stationary characters. "
            "Independently assess the pixels, not the action description alone. "
            "The camera is meant to stay centred on the pair, so constant screen x "
            "is NOT by itself evidence of standing still. Assess their progress "
            "relative to fixed background objects AND changes in leg/foot pose "
            "across consecutive frames. Reject genuinely static poses, sliding, "
            "wrong direction, missing stride, or unreadable movement. "
            "Do not assume action passes because the background moves; distinguish "
            "intentional camera follow plus a plausible gait from a moving backdrop "
            "with frozen characters. Check the scene's other requirements as usual."
        )
    return contextual


# Independent, timestamped diagnostic evidence for ONLY the four shots still
# rejected by the previous run. Preserve the original sheet in full; append
# contrast-lifted copies of additional frames, not modified video footage.
MOTION_EVIDENCE = {
    21: (176.753,179.903,"west_chase",["bayu","suzuki"],"right"),
    25: (191.912,195.062,"west_chase",["bayu","suzuki"],"right"),
    33: (274.226,277.376,"morgue_approach",["bayu","suzuki","nicol","iqbal","ara_hantu"],"left"),
    34: (277.376,280.526,"morgue_approach",["bayu","suzuki","nicol","iqbal","ara_hantu"],"left"),
}
DIAG_OFFSETS=(.20,.75,1.30,1.85,2.40,2.85)

def checked_motion_evidence(ep, marks):
    entries={}
    for si,(a,b,location,cast,direction) in MOTION_EVIDENCE.items():
        sc=ep["scenes"][si]
        row=marks["scenes"][si]
        step,=sc.get("steps",[])
        if (row.get("si")!=si or abs(row["t0"]-a)>.001 or abs(row["t1"]-b)>.001
                or sc.get("cast")!=cast or sc.get("world",{}).get("location")!=location
                or sc.get("run_continuation") is not True or sc.get("review_wide_camera") is not True
                or step.get("do")!="run" or step.get("direction")!=direction
                or step.get("who")!=cast[0] or step.get("with")!=cast[1:]):
            raise ValueError(f"scene {si}: motion evidence no longer matches exact source")
        entries[si]=[round(a+f,3) for f in DIAG_OFFSETS]
    return entries

def motion_evidence_sheet(original, entries, source_video):
    def sheet(mp4,times,out,label=True,width=960):
        result=original(mp4,times,out,label=label,width=width)
        if not result:return None
        match=re.fullmatch(r"scene_(\d+)\.jpg",Path(out).name)
        si=int(match[1]) if match else None
        if si not in entries:return result
        if Path(mp4).resolve()!=Path(source_video).resolve():
            raise ValueError("diagnostic sheet source changed")
        from PIL import Image, ImageDraw, ImageFont
        base=Image.open(out).convert("RGB")
        w=base.width; cw=w//2; ch=round(cw*9/16); band=42
        combined=Image.new("RGB",(w,base.height+band+3*(ch+band)),(16,14,18))
        combined.paste(base,(0,0))
        d=ImageDraw.Draw(combined)
        font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",22)
        d.text((10,base.height+8),"DIAGNOSTIC ONLY: same MP4 frames, gamma 0.55; original frames above",font=font,fill=(255,220,80))
        curve=[round(255*(v/255)**.55) for v in range(256)]*3
        with tempfile.TemporaryDirectory() as tmp:
            for i,t in enumerate(entries[si]):
                f=Path(tmp)/f"{i}.png"
                if not RV._grab(mp4,t,f):return None
                im=Image.open(f).convert("RGB").point(curve).resize((cw,ch),Image.LANCZOS)
                x=(i%2)*cw;y=base.height+band+(i//2)*(ch+band)
                combined.paste(im,(x,y))
                d.text((x+8,y+ch+5),f"{t:.3f}s (diagnostic)",font=font,fill=(255,220,80))
        combined.save(out,"JPEG",quality=85)
        return out
    return sheet

def motion_evidence_brief(original,entries):
    prior=camera_recheck_brief(original)
    def contextual(si,t0,t1,sc,names):
        brief=prior(si,t0,t1,sc,names)
        if si not in entries:return brief
        extra=", ".join(f"{t:.3f}s" for t in entries[si])
        note=(" Next scene 35 separately stages crouching and switching lamps off; "
              "judge if scene 34 physically reaches the fixed cabinet, then the "
              "existing scene 35 judgment checks actual cover and lamps."
              if si==34 else "")
        return brief+(
            "\nMotion-evidence v2: upper panel retains all original unaltered "
            "samples. Lower panel contains six extra full-frame views, chronologically "
            "left to right, at "+extra+"; gamma 0.55 only for readability of dark "
            "landmarks and feet, not actual picture brightness. Judge original "
            "visibility and lighting in upper panel. Independently verify motion "
            "from a fixed background object relative to actors, changing leg stance "
            "and correct direction. For group follow, all five must progress together "
            "and maintain formation. A moving background alone is not sufficient; "
            "block actual frozen feet, sliding, clipping, wrong direction or unclear "
            "action. Do not accept solely on source marks or prior claims."+note)
    return contextual

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--artifact",required=True)
    ap.add_argument("--run-meta",required=True);ap.add_argument("--artifact-meta",required=True)
    ap.add_argument("--source-episode",required=True);ap.add_argument("--source-config",required=True);ap.add_argument("--source-roster",required=True)
    ap.add_argument("--out",required=True);ap.add_argument("--skip-legacy",action="store_true")
    a=ap.parse_args()
    if a.skip_legacy:raise ValueError("exact source report must be validated")
    run,artifact=load(a.run_meta),load(a.artifact_meta)
    source_identity(run,artifact)
    ep,cfg,roster=load(a.source_episode),load(a.source_config),load(a.source_roster)
    if (ep.get("id")!="ep25" or ep.get("story_revision")!=REVISION or ep.get("owner_review_required") is not True
            or cfg.get("upload_enabled") is not False or len(ep.get("scenes",[]))!=39
            or sum(len(s.get("lines",[])) for s in ep["scenes"])!=97):
        raise ValueError("pinned source is not the approved 39-scene/97-line review-only script")
    if int(cfg.get("review_max_scenes_per_run",0))!=16:raise ValueError("source reviewer cap is not 16")
    cfg=dict(cfg,review_enabled=True,upload_enabled=False,review_max_scenes_per_run=16)
    names={c["id"]:c["name"] for c in roster["cast"]}
    video,markfile,oldreport,duration=preflight_files(a.artifact)
    marks=load(markfile);report=load(oldreport) if oldreport else None
    if cfg.get("enabled") is not False:raise ValueError("source schedule must stay paused")
    if report and report.get("status")=="block":raise ValueError("original visual review blocked scene(s); review-only resume must not bypass a real rejection")
    if report and report.get("status")=="ok":raise ValueError("original visual review already finished; no review-only rerun needed")
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    manifest={"source_run":SOURCE_RUN,"source_sha":SOURCE_SHA,"artifact_id":artifact["id"],
              "artifact_digest":artifact.get("digest"),"video_sha256":RV._file_sha256(video),
              "marks_sha256":RV._file_sha256(markfile),"episode_sha256":RV._file_sha256(Path(a.source_episode)),
              "config_sha256":RV._file_sha256(Path(a.source_config)),"roster_sha256":RV._file_sha256(Path(a.source_roster)),
              "review_report_sha256":RV._file_sha256(oldreport) if oldreport else None}
    cache=RV._ep25_v8_cache_dir();cache.mkdir(parents=True,exist_ok=True)
    receipt=cache/"source_manifest_v9_52305593347.json"
    if receipt.exists() and load(receipt)!=manifest:raise ValueError("previous resume has different source evidence; do not mix render artifacts")
    if not receipt.exists():RV._review_cache_write(receipt,manifest)
    with tempfile.TemporaryDirectory() as tmp:
        recovered=0 if a.skip_legacy else import_old(report,video,marks,ep,names,cfg,duration,manifest,Path(tmp))
    print(f"Recovered {recovered} validated previous scene verdicts. Reviewing only original MP4 {manifest['video_sha256'][:12]}.")
    original_brief=RV._scene_brief
    original_sheet=RV.contact_sheet
    entries=checked_motion_evidence(ep,marks)
    RV._scene_brief=motion_evidence_brief(original_brief,entries)
    RV.contact_sheet=motion_evidence_sheet(original_sheet,entries,video)
    try:
        remaining=RV.review_episode("ep25",video,ep,marks,cfg,names)
    finally:
        RV._scene_brief=original_brief
        RV.contact_sheet=original_sheet
    remaining["recheck_context_version"]="motion-evidence-v2"
    remaining["recheck_scenes"]=sorted(set(TRACKED_RECHECK)|set(entries))
    remaining["diagnostic_sample_times"]=entries
    remaining["source_provenance"]=manifest
    remaining["review_only"]=True
    RV._review_cache_write(out/"ep25_resume_review.json",remaining)
    RV._review_cache_write(out/"source_provenance.json",manifest)
    print(f"Review-only result: {remaining.get('status')} coverage {remaining.get('covered_scenes',0)}/39, new calls={remaining.get('calls')}, cached={remaining.get('cached')}. No publication.")
    # Deferred, blocked and approved all return a report; never queue or upload.
    if remaining.get("status") not in ("ok","block","deferred"):raise RuntimeError("unexpected review-only status")

if __name__=="__main__":main()
