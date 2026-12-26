#!/usr/bin/env python3
"""Resume only the approved Bayu23 V8 visual review on the original run artifact.

No renderer, TTS, producer, queue, uploader, or release calls. The originating
GitHub run is verified by the manual workflow before this command is invoked.
"""
from __future__ import annotations
import argparse, hashlib, json, re, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import drama_auto_review as RV

SOURCE_RUN=51961550664
SOURCE_SHA="e0a3160daab2726eda889fe8a23527d7f0fcbe14"
SOURCE_VIDEO_SHA="526aab8757ab36fa1c4e43ad4f13098165519284059151ee8997bc9be5149f7e"
SOURCE_ARTIFACT=17917649829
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
    if int(artifact.get("id",0))!=SOURCE_ARTIFACT or int((artifact.get("workflow_run") or {}).get("id",0))!=SOURCE_RUN:
        raise ValueError("artifact run ID differs from approved render run")

def preflight_files(root):
    video=artifact_file(root,"ep25.mp4")
    if RV._file_sha256(video)!=SOURCE_VIDEO_SHA:raise ValueError("source video bytes differ")
    marks=artifact_file(root,"ep25_marks.json")
    qa=load(artifact_file(root,"ep25_qa.json"))
    satpam=load(artifact_file(root,"ep25_satpam.json"))
    geo=load(artifact_file(root,"ep25_satpam_geo.json"))
    if (qa.get("episode")!="ep25" or qa.get("source")!="ep25" or qa.get("ok") is not True or qa.get("problems")
            or satpam.get("ok") is not True or satpam.get("held_reasons") or geo.get("ok") is not True or geo.get("problems")):
        raise ValueError("original audio, dialogue, geometry and SFX QA did not pass; cannot review-only resume")
    duration=RV._dur(video)
    if abs(float(qa.get("duration_s",-1))-duration)>.15:
        raise ValueError("artifact video duration differs from QA; do not review changed/post-outro bytes")
    return video,marks,artifact_file(root,"ep25_review.json",True),duration

def validate_old_report(report,video,duration,windows):
    if report is None:raise ValueError("source review report missing")
    if (report.get("episode")!="ep25" or Path(report.get("video","")).name!="ep25.mp4"
            or report.get("video_sha256")!=SOURCE_VIDEO_SHA or report.get("prompt")!=RV.PROMPT_VERSION or report.get("status")!="block" or report.get("ok") is not False
            or abs(float(report.get("duration_s",-1))-duration)>.15):
        raise ValueError("older report is not a partial/deferred review of the exact pre-outro source render")
    rows=report.get("scenes",[])
    if not isinstance(rows,list) or len(rows)>16 or report.get("calls",0)+report.get("cached",0)!=len(rows):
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
    if {r["si"] for r in rows if not r["ok"]}!={13,14} or any(i.get("kind")!="action_mismatch" for i in aggregated):
        raise ValueError("unexpected original blocked evidence; do not resume")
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
        if not row["ok"]:continue  # retain original rejection; re-review with changed evidence brief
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
        if "sample_times" in row and row["sample_times"]!=times:raise ValueError(f"scene {si} old sample times differ")
        if row.get("sheet_sha256") and row["sheet_sha256"]!=RV._file_sha256(sheet):raise ValueError(f"scene {si} old sheet digest differs")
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
            if normalized!=row["issues"]:raise ValueError(f"scene {si} existing exact cache has conflicting review verdict")
    return recovered

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--artifact",required=True)
    ap.add_argument("--run-meta",required=True);ap.add_argument("--artifact-meta",required=True)
    ap.add_argument("--source-episode",required=True);ap.add_argument("--source-config",required=True);ap.add_argument("--source-roster",required=True)
    ap.add_argument("--out",required=True);ap.add_argument("--skip-legacy",action="store_true")
    a=ap.parse_args()
    run,artifact=load(a.run_meta),load(a.artifact_meta)
    source_identity(run,artifact)
    ep,cfg,roster=load(a.source_episode),load(a.source_config),load(a.source_roster)
    if (ep.get("id")!="ep25" or ep.get("story_revision")!=REVISION or ep.get("owner_review_required") is not True
            or cfg.get("upload_enabled") is not False or len(ep.get("scenes",[]))!=33
            or sum(len(s.get("lines",[])) for s in ep["scenes"])!=88):
        raise ValueError("pinned source is not the approved 33-scene/88-line review-only script")
    if int(cfg.get("review_max_scenes_per_run",0))!=16:raise ValueError("source reviewer cap is not 16")
    cfg=dict(cfg,review_enabled=True,upload_enabled=False,review_max_scenes_per_run=16)
    names={c["id"]:c["name"] for c in roster["cast"]}
    video,markfile,oldreport,duration=preflight_files(a.artifact)
    marks=load(markfile);report=load(oldreport) if oldreport else None
    windows,_=RV._ep25_long_exact_windows(ep,marks,RV.scene_windows(ep,marks,duration),duration)
    validate_old_report(report,video,duration,windows)  # exact two known action rechecks only
    if report and report.get("status")=="ok":raise ValueError("original visual review already finished; no review-only rerun needed")
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    manifest={"source_run":SOURCE_RUN,"source_sha":SOURCE_SHA,"artifact_id":artifact["id"],
              "artifact_digest":artifact.get("digest"),"video_sha256":RV._file_sha256(video),
              "marks_sha256":RV._file_sha256(markfile),"episode_sha256":RV._file_sha256(Path(a.source_episode)),
              "config_sha256":RV._file_sha256(Path(a.source_config)),"roster_sha256":RV._file_sha256(Path(a.source_roster)),
              "review_report_sha256":RV._file_sha256(oldreport) if oldreport else None}
    cache=RV._ep25_v8_cache_dir();cache.mkdir(parents=True,exist_ok=True)
    receipt=cache/"source_manifest.json"
    if receipt.exists() and load(receipt)!=manifest:raise ValueError("previous resume has different source evidence; do not mix render artifacts")
    if not receipt.exists():RV._review_cache_write(receipt,manifest)
    with tempfile.TemporaryDirectory() as tmp:
        recovered=0 if a.skip_legacy else import_old(report,video,marks,ep,names,cfg,duration,manifest,Path(tmp))
    print(f"Recovered {recovered} validated previous scene verdicts. Reviewing only original MP4 {manifest['video_sha256'][:12]}.")
    # New cache key only for the two disputed shots; the original rejection remains archived.
    # Ask the reviewer to inspect actual movement relative to fixed scenery, not screen centre.
    original_brief=RV._scene_brief
    def moving_camera_brief(si,t0,t1,sc,names):
        brief=original_brief(si,t0,t1,sc,names)
        if si in (13,14):
            brief+="\nMotion recheck: compare ordered frames relative to fixed wall doors, wall signs and floor tiles, not only screen position. Assess the feet and changing stride poses as well as world displacement. Camera tracking may keep runners near the same screen area. Do not infer success from staging; if movement or running gait is not visible, report a blocking action mismatch. Check every other criterion unchanged."
        return brief
    RV._scene_brief=moving_camera_brief
    try:
        remaining=RV.review_episode("ep25",video,ep,marks,cfg,names)
    finally:
        RV._scene_brief=original_brief
    remaining["source_provenance"]=manifest
    remaining["review_only"]=True
    RV._review_cache_write(out/"ep25_resume_review.json",remaining)
    RV._review_cache_write(out/"source_provenance.json",manifest)
    print(f"Review-only result: {remaining.get('status')} coverage {remaining.get('covered_scenes',0)}/33, new calls={remaining.get('calls')}, cached={remaining.get('cached')}. No publication.")
    # Deferred, blocked and approved all return a report; never queue or upload.
    if remaining.get("status") not in ("ok","block","deferred"):raise RuntimeError("unexpected review-only status")

if __name__=="__main__":main()
