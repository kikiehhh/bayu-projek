#!/usr/bin/env python3
"""AI vision reviewer gate for Bayu Vlog (t790u).

Runs AFTER satpam and BEFORE every YouTube / queue upload (produce + GitHub Actions publish).
Samples a contact sheet of frames per scene, asks Gemini (cached, quota-aware) to flag:
  weird/unclear staging, vanishing/teleport/clipping, dialogue vs on-screen action,
  and basic physics (gravity, momentum/lean on brake or drift, no floating, floor/seat
  contact, stairs taken step by step).

Fixable issues are applied via satpam auto_fix / added fx and can trigger one re-render.
Unfixable block issues hold the episode and alert Loki (drama-yt-alert).
If the reviewer API is down, new episodes are DEFERRED (retry later) — never uploaded blind.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import urllib.error
from pathlib import Path

import drama_keys
import drama_satpam as SP
from drama_auto_writer import _post, extract_json

ROOT = Path(__file__).resolve().parent
A = ROOT / "drama_auto"
CACHE = Path(os.environ.get("DRAMA_REVIEW_CACHE") or (ROOT / "drama_cache" / "review"))
PROMPT_VERSION = "t790u-v6-exact-action-windows"
# Cheaper/faster first; fall back if a model 404s. Text writer uses the same key pool.
MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-flash-latest",
    "gemini-3.5-flash",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
)
SEVERE = {"block", "fail", "error"}

SYSTEM = (
    "You are a strict picture-and-physics reviewer for a 2D cartoon comedy (Bayu Vlog / Pararel Story). "
    "Look at the contact sheet (several frames from ONE scene, left-to-right, top-to-bottom, each labeled with time). "
    "Flag only real problems that a viewer would notice. Stylized cartoon is OK (squash, big heads, 3/4 faces). "
    "The ghost may float; living characters must not. "
    "Many driving scenes are a REAR-SEAT INTERIOR POV: the large windshield showing the road is NOT an exterior shot of the van. "
    "A tilted cabin, skewed/curving dashed road lines, or leaning bodies in ANY frame means a spoken drift/brake/turn IS shown; later frames may be level again after the action ends. "
    "Do not treat song titles, radio boasts, or figurative talk (e.g. 'Funkot paling ugal-ugalan') as a required driving action, especially in a parked/boarding scene. "
    "Return JSON only, no markdown, shape: "
    '{"ok": true, "issues": [{"severity": "block"|"warn", "kind": "unclear"|"vanish"|"teleport"|"clipping"|"action_mismatch"|"physics"|"lean"|"floating"|"stairs"|"other", "t": 0.0, "detail": "...", "fix": "none"|"auto_fix"|"add_fx:angkot_drift"|"add_fx:shake"}]}'
    "Use severity=block when the action is unreadable, a character pops in/out or teleports, "
    "dialogue names a literal on-screen action that is not shown in any frame, a living character floats, or a brake/drift/turn has no lean and no camera tilt in any frame. "
    "For a literal interaction with an object, verify where it comes from or where it was already visible, and that the actor actually reaches and touches the relevant part at the action beat. "
    "For a piano, show the instrument in the location, the hands touching the keys, and the resulting reaction; a piano sound, caption, or hovering hands alone do not establish contact. "
    "Unestablished, missing, or unreachable props that are needed for the action are blocking action_mismatch issues. "
    "For running, use the actor's displacement across sampled frames, with the camera movement accounted for; speed lines alone are not evidence. If the brief gives a travel direction, flag a visible reversal without an on-screen turn. "
    "Use warn for minor awkwardness. If the scene is clear, ok=true and issues=[]."
)


class ReviewHold(RuntimeError):
    """Vision reviewer found blocking issues; episode must not be queued or uploaded."""

    def __init__(self, epid, reasons, report=None):
        super().__init__(f"review hold {epid}: {reasons[:4]}")
        self.reasons = list(reasons)
        self.report = report or {}


class ReviewDeferred(RuntimeError):
    """Reviewer API unavailable. Do not upload a new episode blindly; retry later."""

    def __init__(self, epid, detail=""):
        super().__init__(f"review deferred {epid}: {detail}")
        self.epid = epid
        self.detail = detail
        self.reasons = [f"vision reviewer unavailable: {detail}"]


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def _dur(mp4: Path) -> float:
    r = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
              "-of", "default=nw=1:nk=1", str(mp4)])
    try:
        return float((r.stdout or "0").strip() or 0)
    except ValueError:
        return 0.0


def scene_windows(ep: dict, marks: dict | None, duration: float):
    """(si, t0, t1, scene) for acted scenes, using spoken-line marks when available."""
    scenes = ep.get("scenes") or []
    lines = list((marks or {}).get("lines") or [])
    li = 0
    last_end = 0.0
    out = []
    for si, sc in enumerate(scenes):
        kind = sc.get("kind") or "scene"
        if kind in ("title", "end"):
            continue
        n = len(sc.get("lines") or [])
        if n and li < len(lines):
            t0 = float(lines[li]["t0"])
            t1 = float(lines[li + n - 1]["t1"])
            li += n
        else:
            t0 = last_end
            t1 = float(lines[li]["t0"]) if li < len(lines) else min(duration, t0 + 4.0)
            if t1 <= t0:
                t1 = min(duration, t0 + 3.0)
        t0 = max(0.0, t0)
        t1 = max(t0 + 0.2, min(duration or t1, t1))
        last_end = t1
        out.append((si, t0, t1, sc, t1))  # last item is the dialogue/core end before stretch
    # Stretch each window to the next scene (or the end) so post-dialogue staging
    # (boarding, walks, fx) is included, not only the spoken-line span.
    for i, (si, t0, t1, sc, core) in enumerate(out):
        end = out[i + 1][1] if i + 1 < len(out) else (duration or t1)
        t1 = max(t1, end)
        out[i] = (si, t0, t1, sc, core)
    return out


def sample_times(t0, t1, n=4, core_end=None):
    """Prefer the spoken-line / action core; keep 1-2 frames in a long post-dialogue tail."""
    n = max(2, int(n))
    span = max(0.15, t1 - t0)
    a = t0 + min(0.25, span * 0.08)
    b = t1 - min(0.2, span * 0.08)
    if b <= a:
        return [round((t0 + t1) / 2, 3)]
    if core_end is None:
        core = a + 0.7 * (b - a)
    else:
        core = float(core_end) + 0.35  # slight pad after the last line
    core = min(b, max(a + 0.2, core))
    tail = b - core
    if tail < 0.45 or n <= 2:
        return [round(a + (b - a) * i / (n - 1), 3) for i in range(n)]
    n_tail = 2 if tail >= 2.0 and n >= 4 else 1
    n_head = n - n_tail
    head = [round(a + (core - a) * i / max(1, n_head - 1), 3) for i in range(n_head)]
    if n_tail == 1:
        return head + [round(b, 3)]
    return head + [round(core + (b - core) * (j + 1) / n_tail, 3) for j in range(n_tail)]


def pick_times(t0, t1, n=4, core_end=None, spoken=None):
    """Speaker-aware sampling: the camera cuts to whoever talks, so a sheet of evenly spaced
    frames can show only one speaker and look like the others 'vanished'. Take the middle of
    the first line of EVERY speaker in the window, then fill with the usual core/tail spread."""
    spoken = [l for l in (spoken or []) if t0 - 0.05 <= float(l.get("t0", -1)) < t1]
    if not spoken:
        return sample_times(t0, t1, n, core_end=core_end)
    first = {}
    for l in spoken:
        first.setdefault(l.get("cid"), l)
    n = min(6, max(int(n), len(first) + 1))
    picks = [round((float(l["t0"]) + float(l["t1"])) / 2, 3) for l in first.values()][:n]
    for t in sample_times(t0, t1, n, core_end=core_end):
        if len(picks) >= n:
            break
        if all(abs(t - q) > 1.2 for q in picks):
            picks.append(t)
    return sorted(picks)


def _grab(mp4: Path, t: float, dest: Path):
    r = _run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t):.3f}", "-i", str(mp4),
              "-frames:v", "1", "-y", str(dest)])
    if r.returncode != 0 or not dest.exists():
        r = _run(["ffmpeg", "-v", "error", "-i", str(mp4), "-ss", f"{max(0, t):.3f}",
                  "-frames:v", "1", "-y", str(dest)])
    return dest.exists()


def contact_sheet(mp4: Path, times, out: Path, label=True, width=960) -> Path | None:
    from PIL import Image, ImageDraw, ImageFont
    with tempfile.TemporaryDirectory() as raw:
        imgs = []
        for i, t in enumerate(times):
            p = Path(raw) / f"{i}.png"
            if _grab(mp4, t, p):
                imgs.append((t, Image.open(p).convert("RGB")))
        if not imgs or (width>=1536 and len(imgs)!=len(times)):
            return None
        cols = 3 if len(imgs) > 4 else (2 if len(imgs) > 2 else len(imgs))
        rows = (len(imgs) + cols - 1) // cols
        cw = max(320, int(width / cols))
        ch = int(cw * imgs[0][1].height / max(1, imgs[0][1].width))
        sheet = Image.new("RGB", (cw * cols, ch * rows), (16, 14, 18))
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
        except Exception:
            font = ImageFont.load_default()
        d = ImageDraw.Draw(sheet)
        for i, (t, im) in enumerate(imgs):
            x, y = (i % cols) * cw, (i // cols) * ch
            sheet.paste(im.resize((cw, ch), Image.LANCZOS), (x, y))
            if label:
                tag = f"{t:.1f}s"
                d.rectangle([x + 8, y + 8, x + 12 + d.textlength(tag, font=font), y + 34], fill=(20, 16, 18))
                d.text((x + 10, y + 10), tag, fill=(255, 220, 80), font=font)
        out.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(out, "JPEG", quality=72)
    return out if out.exists() else None


def _step_label(step):
    action = step.get("do") or "?"
    if action == "run":
        runners = [str(step.get("who") or "?")] + [str(x) for x in (step.get("with") or [])]
        return f"run({', '.join(runners)} toward screen-{step.get('direction') or '?'})"
    return action + (":" + str(step["kind"]) if step.get("kind") else "")


def _scene_brief(si, t0, t1, sc, names):
    lines = []
    for l in sc.get("lines") or []:
        who = names.get(l.get("who"), l.get("who"))
        lines.append(f"- {who}: \"{l.get('text', '')}\"")
    steps = []
    for src in (sc.get("intro") or []) + (sc.get("steps") or []):
        if isinstance(src, dict):
            steps.append(_step_label(src))
    for l in sc.get("lines") or []:
        for src in list(l.get("before") or []) + list(l.get("after") or []):
            if isinstance(src, dict):
                steps.append(_step_label(src))
    return (
        f"Scene {si} set={sc.get('set')} time={sc.get('time')} kind={sc.get('kind') or 'scene'} "
        f"t={t0:.1f}-{t1:.1f}s card={sc.get('card') or '(none)'} "
        f"cast={sc.get('cast')} drive={sc.get('drive') or []} sit={sc.get('sit') or []} "
        f"run_continuation={bool(sc.get('run_continuation'))}\n"
        f"Action/prop direction: {sc.get('action') or '(none listed)'}\n"
        f"Dialogue:\n{chr(10).join(lines) or '(no dialogue, silent staging)'}\n"
        f"Staged steps/fx: {', '.join(steps) or '(none listed)'}"
    )


def _cache_key(*parts) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(str(p).encode("utf-8", "replace"))
        h.update(b"\0")
    return h.hexdigest()[:32]


def _video_token(mp4: Path) -> str:
    st = mp4.stat()
    return f"{mp4.resolve()}:{st.st_size}:{int(st.st_mtime)}"


def _file_sha256(path: Path) -> str:
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    return h.hexdigest()


def _ep25_v8_cache_dir():
    # Save-state already persists state/ across runner lifetimes. No sheets or
    # MP4 bytes go into Git; only tiny content-addressed review verdict JSON.
    return ROOT/"state"/"bayu23_review_v8"


def _exact_review_key(video_sha,si,times,brief,sheet):
    return _cache_key(PROMPT_VERSION,"sha256:"+video_sha,si,times,brief,_file_sha256(sheet))


def _review_cache_read(path):
    try:
        obj=json.loads(path.read_text())
        if isinstance(obj,dict) and isinstance(obj.get("issues"),list) and all(isinstance(it,dict) for it in obj["issues"]):
            return obj
    except (OSError,ValueError,TypeError):
        pass
    return None


def _review_cache_write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n")
    temp.replace(path)


def _vision_once(jpeg: Path, prompt: str, log=print) -> str:
    data = jpeg.read_bytes()
    b64 = __import__("base64").b64encode(data).decode("ascii")
    errs = []
    keys = drama_keys.gemini_keys()
    if not keys:
        raise RuntimeError("no GEMINI_API_KEY* in the environment")
    body_parts = [
        {"text": prompt},
        {"inline_data": {"mime_type": "image/jpeg", "data": b64}},
    ]
    for model in MODELS:
        for kv, key in keys:
            try:
                d = _post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    {
                        "systemInstruction": {"parts": [{"text": SYSTEM}]},
                        "contents": [{"role": "user", "parts": body_parts}],
                        "generationConfig": {
                            "temperature": 0.15,
                            "responseMimeType": "application/json",
                            "maxOutputTokens": 2500,
                        },
                    },
                    {"x-goog-api-key": key},
                    timeout=180,
                )
                txt = "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])
                log(f"  review LLM: {model} via {kv}")
                return txt
            except urllib.error.HTTPError as e:
                errs.append(f"{model}/{kv}: HTTP {e.code}")
                log(f"  review {model}/{kv}: HTTP {e.code}")
                if e.code == 404:
                    break
                if e.code in (401, 403):
                    continue
                if e.code in (429, 500, 503, 504):
                    continue
                continue
            except Exception as e:  # noqa
                errs.append(f"{model}/{kv}: {type(e).__name__}")
                log(f"  review {model}/{kv}: {type(e).__name__}")
                continue
    raise RuntimeError("all vision LLMs failed: " + "; ".join(errs[:8]))


def review_scene_sheet(jpeg: Path, brief: str, cache_key: str, log=print, use_cache=True, cache_dir=None) -> dict:
    destination=Path(cache_dir) if cache_dir is not None else CACHE
    destination.mkdir(parents=True, exist_ok=True)
    cp = destination / f"{cache_key}.json"
    if use_cache and cp.exists():
        if cache_dir is not None:
            old=_review_cache_read(cp)
            if old is not None:return old
        else:
            try:return json.loads(cp.read_text())
            except Exception:pass
    prompt = (
        "Review this contact sheet of one cartoon scene.\n\n"
        f"{brief}\n\n"
        "Check: Is it clear what is happening and what each visible character is doing? "
        "Does anyone vanish, teleport, or clip through a solid object? "
        "Check dialogue for every speaker, including supporting cast: replies should follow the preceding line or action, "
        "and what characters say about location, companions, and prior events should agree with the supplied context. "
        "Report a definite contradiction with both exact lines or facts. Treat intentional jokes, cutaways, and missing context as non-blocking. "
        "If dialogue names a literal action the character is doing now (ngedrift/drift, ngebut, ngerem/brake, belok, lari, jatuh, "
        "naik/turun tangga, buka pintu, makan, tidur, telepon), is that action visible in at least one frame? "
        "Song titles, radio boasts, and figurative talk are not required actions. "
        "Rear-seat interior: the windshield is the road seen from inside, not an exterior van shot. "
        "If any frame shows a tilted cabin, curving/skewed road lines, or a lean, a spoken drift/brake IS shown. "
        "Physics: living people stand/sit on the floor or a seat (no hover); stairs must be climbed step by step, not teleported. "
        "The cute ghost may float. Ignore compression artifacts and burned-in logos/subtitles. "
        "If Staged steps/fx already lists angkot_drift, look for cabin tilt / a curving road — do not demand an exterior skid shot."
    )
    txt = _vision_once(jpeg, prompt, log=log)
    try:
        data = extract_json(txt)
    except Exception:
        data = {"ok": False, "issues": [{"severity": "warn", "kind": "other",
                                         "detail": "reviewer returned unreadable JSON", "fix": "none"}]}
    if not isinstance(data, dict):
        data = {"ok": False, "issues": []}
    data.setdefault("ok", not data.get("issues"))
    data.setdefault("issues", [])
    try:
        if cache_dir is not None:_review_cache_write(cp,data)
        else:cp.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    except Exception:
        pass
    return data


def staged_kinds(sc: dict) -> set[str]:
    """All do/kind/sfx tokens already authored on the scene (steps + line before/after)."""
    kinds: set[str] = set()
    blobs = list(sc.get("steps") or [])
    for l in sc.get("lines") or []:
        blobs += list(l.get("before") or []) + list(l.get("after") or [])
    for src in blobs:
        if not isinstance(src, dict):
            continue
        for k in (src.get("do"), src.get("kind"), src.get("sfx")):
            if k:
                kinds.add(str(k).lower())
    return kinds


def soften_staged_false_positives(sc: dict, issues: list) -> list:
    """Downgrade block→warn when the named action is already staged in the script.

    The vision model sometimes misreads a rear-POV windshield as an exterior
    'straight road' shot, or treats a song title as a driving command. Satpam
    already required the matching fx; do not hold the upload on that false miss.
    Vanish / teleport / clipping / floating / unclear stay as the model said.
    """
    staged = staged_kinds(sc)
    parked = (not (sc.get("drive") or [])) or ("board" in staged)
    out = []
    for raw in issues or []:
        if not isinstance(raw, dict):
            continue
        it = dict(raw)
        kind = str(it.get("kind") or "")
        detail = str(it.get("detail") or "").lower()
        sev = str(it.get("severity") or "warn")
        if sev in SEVERE and kind in {"action_mismatch", "lean", "physics"}:
            hit = None
            mentions_drift = ("drift" in detail) or ("ngedrift" in detail)
            if mentions_drift or kind == "lean":
                if staged & {"angkot_drift"}:
                    hit = "angkot_drift"
                elif kind == "lean" and not mentions_drift and staged & {"brake", "shake", "turn"}:
                    hit = "lean-fx"
            elif any(w in detail for w in ("ngebut", "speed", "ugal", "reckless", "fast driv", "intense movement")):
                if staged & {"angkot_speed", "angkot_ride", "angkot_drift"}:
                    hit = "speed-fx"
                elif parked or "ugal" in detail or "funkot" in detail:
                    hit = "figurative"
            elif any(w in detail for w in ("ngerem", "brake", "rem ")):
                if staged & {"brake", "shake"}:
                    hit = "brake"
            elif any(w in detail for w in ("belok", "turn")):
                if staged & {"turn", "angkot_drift"}:
                    hit = "turn"
            if not hit and (kind == "action_mismatch" or kind == "physics") and any(
                    w in detail for w in ("run", "lari", "chase", "kejar", "stride", "standing", "moving across", "flee")):
                # issue #39: sparse review frames read chase scenes as "standing, not running" and held ep15 for days.
                # Run verdicts are warn-only and never block publish; real travel between sets is enforced before
                # render by drama_run_gate (t874u), which checks the actual staged beats.
                hit = "run-warn-only"
            if not hit and kind == "action_mismatch" and "caption" in detail and "caption" in staged:
                # an on-screen caption/title card is narration, not a staged action
                hit = "caption-text"
            if hit:
                it["severity"] = "warn"
                it["downgraded"] = hit
                it["detail"] = (it.get("detail") or "") + f" [downgraded: staged {hit} already in script]"
        out.append(it)
    return out


def apply_review_fixes(ep: dict, report: dict, names=None) -> list[str]:
    """Mutate `ep` for fixable issues. Returns a list of applied fix descriptions."""
    names = names or {}
    applied = []
    issues = []
    for sc in report.get("scenes") or []:
        for it in sc.get("issues") or []:
            it = dict(it)
            it["_si"] = sc.get("si")
            issues.append(it)
    # Always re-run satpam auto_fix if any action/physics flag is present
    kinds = {str(it.get("kind") or "") for it in issues}
    fixes_needed = [it for it in issues if (it.get("fix") or "") not in ("", "none")]
    if kinds & {"action_mismatch", "lean", "physics"} or fixes_needed:
        before = json.dumps(ep, default=str)
        applied += SP.auto_fix(ep, names, {})
        after = json.dumps(ep, default=str)
        if after == before and not applied:
            # targeted fx from the model
            scenes = ep.get("scenes") or []
            for it in fixes_needed:
                fix = str(it.get("fix") or "")
                si = it.get("_si")
                if not (isinstance(si, int) and 0 <= si < len(scenes)):
                    continue
                sc = scenes[si]
                if fix.startswith("add_fx:"):
                    kind = fix.split(":", 1)[1].strip() or "shake"
                    step = dict(do="fx", kind=kind, dur=2.2, wait=False)
                    if kind == "angkot_drift":
                        step.update(sfx="skid", mode="drift")
                    lines = sc.get("lines") or []
                    if lines:
                        lines[0].setdefault("before", []).insert(0, step)
                    else:
                        sc.setdefault("steps", []).insert(0, step)
                    applied.append(f"scene {si}: added fx:{kind}")
    return applied


def _ep25_long_exact_windows(ep,marks,windows,duration):
    """Strict actual scene/speech/action marks for all authored long-route shots."""
    rows=marks["scenes"];by_id={row["si"]:row for row in rows}
    if len(by_id)!=len(rows) or set(by_id)!={w[0] for w in windows}:raise ValueError("incomplete exact long-route scene timeline")
    spoken=marks["lines"];line_ix=0;previous=0.;exact=[];samples={}
    for si,_,_,sc,_ in windows:
        row=by_id[si];a,b=float(row["t0"]),float(row["t1"]);end=min(b,duration)
        if not 0<=previous<=a<b<=duration+.2:raise ValueError("invalid exact long-route scene bounds")
        previous=b
        lines=sc.get("lines") or [];speech=spoken[line_ix:line_ix+len(lines)]
        if len(speech)!=len(lines):raise ValueError("incomplete long-route dialogue")
        for actual,authored in zip(speech,lines):
            if actual.get("cid")!=authored.get("who") or actual.get("text")!=authored.get("text"):
                raise ValueError("long-route dialogue text/speaker mismatch")
            if not a-.05<=float(actual["t0"])<float(actual["t1"])<=b+.05:raise ValueError("long-route dialogue outside scene")
        line_ix+=len(lines)
        steps=list(sc.get("steps") or [])+list(sc.get("intro") or [])
        for l in lines:steps+=list(l.get("before") or [])+list(l.get("after") or [])
        required=set()
        for st in steps:
            if st.get("do") in ("walk","walk_pair","run"):required.add("walk")
            elif st.get("do") in ("ghost","sit","stand"):required.add(st["do"])
            elif st.get("do")=="fx" and st.get("kind") in ("chase","flicker","inspection_door"):required.add(st["kind"])
        events=row["review_actions"]
        observed={e["kind"] for e in events if len(e["times"])>=2}
        if not required<=observed:raise ValueError(f"scene {si} missing actual action phases: {required-observed}")
        actual_times=[float(t) for e in events for t in e["times"]]
        if not all(a<t<end for t in actual_times):raise ValueError(f"scene {si} action phase outside actual scene")
        for l,authored in zip(speech,lines):
            if authored.get("voice_only"):
                start,finish=float(l["t0"]),float(l["t1"])
                if not any(start-.05<=float(t)<=finish+.05 for e in events if e["kind"]=="chase" for t in e["times"]):
                    raise ValueError(f"scene {si} spoken apparition lacks visible phase during speech")
                actual_times.append((start+finish)/2)
        if speech:actual_times.append((float(speech[-1]["t0"])+float(speech[-1]["t1"]))/2)
        actual_times.append(a+(end-a)*.94)
        samples[si]=sorted(set(round(t,3) for t in actual_times if a<t<end))
        exact.append((si,a,end,sc,float(speech[-1]["t1"]) if speech else None))
    if line_ix!=len(spoken) or len(samples)!=len(windows):raise ValueError("incomplete long-route scene or dialogue coverage")
    return exact,samples


def review_episode(epid: str, mp4: Path, ep: dict, marks: dict | None = None,
                   cfg: dict | None = None, names: dict | None = None,
                   log=print) -> dict:
    """Review an on-disk episode video. Never prints secrets.

    Return dict: status=ok|block|deferred, ok bool, scenes, issues, calls, cached.
    """
    cfg = cfg or {}
    names = names or {}
    mp4 = Path(mp4)
    report = dict(episode=epid, video=str(mp4), prompt=PROMPT_VERSION,
                  status="ok", ok=True, scenes=[], issues=[], calls=0, cached=0)
    if not cfg.get("review_enabled", True):
        report["status"] = "skipped"
        report["detail"] = "review_enabled=false"
        return report
    if not mp4.exists():
        raise ReviewDeferred(epid, f"missing video {mp4}")
    duration = _dur(mp4)
    report["duration_s"] = round(duration, 2)
    windows = scene_windows(ep, marks, duration)
    action_samples = {}
    precise_sidehall=any(sc.get("side_hall") for sc in ep.get("scenes") or [])
    precise_ep25 = epid == "ep25"
    precise_ep25_long = precise_ep25 and ep.get("story_revision")=="rescue-crossover-v8-bayu23-owner-long-chase"
    if precise_sidehall:
        try:
            rows=marks["scenes"]
            by_id={row["si"]:row for row in rows}
            if len(rows)!=len(by_id) or set(by_id)!={row[0] for row in windows}:
                raise ValueError("incomplete exact scene timeline")
            exact=[]; previous=0.
            for si,_,_,sc,_ in windows:
                row=by_id[si];a,b=float(row["t0"]),float(row["t1"])
                if not 0<=previous<=a<b<=duration+.2:raise ValueError("invalid exact scene bounds")
                previous=b
                exact.append((si,a,min(b,duration),sc,None))
                if not sc.get("side_hall"):continue
                events=row["review_actions"]
                authored=list(sc.get("steps") or [])+list(sc.get("intro") or [])
                for l in sc.get("lines") or []:authored+=list(l.get("before") or [])+list(l.get("after") or [])
                required={x.get("kind") for x in authored if x.get("kind") in {"inspection_door","key_pickup","key_store","key_check","side_knock"}}
                if any(x.get("key_chase") is True for x in authored):required.add("key_chase")
                if any(x.get("honde_cameo") is True for x in authored):
                    required.update(("honde_window","honde_startle","wall_bump"))
                if any(x.get("reveal_tuyul") is True for x in authored):
                    required.add("tuyul_service_reveal")
                elif any(x.get("do") in ("walk","walk_pair","run") for x in authored):required.add("walk")
                observed={x["kind"] for x in events if len(x["times"])>=2}
                if not required<=observed:raise ValueError(f"missing required action windows: {required-observed}")
                times=[float(t) for x in events for t in x["times"]]
                if not all(a<t<min(b,duration) for t in times):raise ValueError("action outside compiled scene")
                action_samples[si]=times
            windows=exact
        except (ValueError,TypeError,KeyError) as exc:
            report.update(status="deferred",ok=False,detail=f"exact side corridor review requires real compiled action marks: {exc}")
            return report
    elif precise_ep25_long:
        try:
            windows,action_samples=_ep25_long_exact_windows(ep,marks,windows,duration)
        except (ValueError,TypeError,KeyError,IndexError) as exc:
            report.update(status="deferred",ok=False,detail=f"exact Bayu23 long-route review requires full compiled action evidence: {exc}")
            return report
    elif precise_ep25:
        # ep25 has title/transition gaps outside compiled acted scenes.
        # Use actual scene bounds and add phases of the final paired walk in sc4.
        # Preserve normal samples and all blocking judgments; missing evidence defers.
        try:
            rows = marks["scenes"]
            bounds = {row["si"]: row for row in rows}
            if len(bounds) != len(rows) or set(bounds) != {row[0] for row in windows}:
                raise ValueError("incomplete exact ep25 timeline")
            exact = []
            previous = 0.0
            line_index = 0
            spoken = marks["lines"]
            for si, _, _, sc, _ in windows:
                row = bounds[si]
                a, b = float(row["t0"]), float(row["t1"])
                if not 0 <= previous <= a < b <= duration + .2:
                    raise ValueError("invalid exact ep25 scene bounds")
                previous = b
                n = len(sc.get("lines") or [])
                speech = spoken[line_index:line_index+n]
                if len(speech) != n or any(not a-.05 <= float(l["t0"]) < float(l["t1"]) <= b+.05 for l in speech):
                    raise ValueError("ep25 dialogue outside scene")
                line_index += n
                exact.append((si, a, min(b, duration), sc, float(speech[-1]["t1"]) if speech else None))
                # Speaker-first selection can miss the last dialogue and scene tail.
                end = min(b, duration)
                action_samples[si] = [round(a + (end-a)*.94, 3)]
                if speech:
                    action_samples[si].append(round((float(speech[-1]["t0"])+float(speech[-1]["t1"]))/2, 3))
                paired_scenes = {4,5} if ep.get("story_revision","").startswith(("rescue-crossover-v7c","rescue-crossover-v7d")) else {4}
                if si in paired_scenes:
                    after = sc["lines"][-1].get("after") or []
                    if len(after) != 1 or after[0].get("do") != "walk_pair":
                        raise ValueError("ep25 final paired walk not found")
                    walk = after[0]
                    left, right = sc.get("world") or {}, ep["scenes"][si+1].get("world") or {}
                    if left.get("location") != "west" or right.get("location") != "west":
                        raise ValueError("ep25 final walk must stay on the west master")
                    for c in ("bayu", "suzuki"):
                        before = float(left["offset"]) + float(sc["pos"][c])
                        after_world = float(right["offset"]) + float(ep["scenes"][si+1]["pos"][c])
                        travel = float(walk["distance"]) + float(left.get("end_offset", left["offset"])) - float(left["offset"])
                        if walk.get("direction") != "right" or abs(after_world-before-travel) > 2:
                            raise ValueError("ep25 final paired walk does not match authored rightward world route")
                    span = float(after[0]["dur"])
                    start = b - span
                    if not a < float(speech[-1]["t1"]) <= start < b or start-float(speech[-1]["t1"]) > 1:
                        raise ValueError("ep25 walk is not bounded by dialogue and scene end")
                    action_samples[si].extend(round(start + span*f, 3) for f in (.10,.30,.50,.70,.90))
                if any(st.get("rescue_group") for st in sc.get("steps", [])):
                    # Sample the three guards, Pocong's disappearance, and both guards remaining.
                    action_samples[si].extend(round(a+(end-a)*f,3) for f in (.13,.29,.48,.68,.85))
            required_walks={4,5} if ep.get("story_revision","").startswith(("rescue-crossover-v7c","rescue-crossover-v7d")) else {4}
            if line_index != len(spoken) or not required_walks<=action_samples.keys():
                raise ValueError("missing ep25 dialogue or walk samples")
            windows = exact
        except (ValueError, TypeError, KeyError, IndexError, ZeroDivisionError) as exc:
            report.update(status="deferred", ok=False, detail=f"exact ep25 action review requires valid scene marks: {exc}")
            return report
    elif epid == "ep23_fixed":
        # Exact compiled scene boundaries prevent the adjacent dialogue card
        # from bleeding into this episode's silent corridor tracking shot.
        try:
            rows = marks["scenes"]
            bounds = {row["si"]: row for row in rows}
            if len(bounds) != len(rows) or set(bounds) != {row[0] for row in windows}:
                raise ValueError("incomplete scene timeline")
            exact = []
            previous = 0.0
            for si, _, _, sc, _ in windows:
                row = bounds[si]
                t0, t1 = float(row["t0"]), float(row["t1"])
                if not (0 <= previous <= t0 < t1 <= duration + .2):
                    raise ValueError("invalid scene bounds")
                previous = t1
                exact.append((si, t0, min(t1, duration), sc, None))
                action_samples[si] = [float(t) for t in row["inspection"] if t0 < float(t) < min(t1, duration)]
            if len(action_samples.get(7, [])) != 1:
                raise ValueError("missing door action marker")
            door = bounds[7]
            phases, = door["inspection_phases"]
            if len(phases) != 3 or not (float(door["t0"]) < phases[0] < phases[1] < phases[2] < action_samples[7][0]):
                raise ValueError("missing ordered door action phases")
            action_samples[7].extend(phases)
            windows = exact
        except (ValueError, TypeError, KeyError):
            report["status"] = "deferred"
            report["detail"] = "exact replacement requires valid compiled timeline and visible door sample"
            return report
    n_frames = int(cfg.get("review_frames_per_scene") or 4)
    max_scenes = int(cfg.get("review_max_scenes_per_run") or 16)
    vtok = _file_sha256(mp4) if precise_ep25_long else _video_token(mp4)
    review_cache=_ep25_v8_cache_dir() if precise_ep25_long else CACHE
    if precise_ep25_long:report["video_sha256"]=vtok
    work = CACHE / epid
    work.mkdir(parents=True, exist_ok=True)

    try:
        for n, row in enumerate(windows):
            si, t0, t1, sc = row[0], row[1], row[2], row[3]
            core = row[4] if len(row) > 4 else t1
            if n >= max_scenes and not precise_ep25_long:
                break
            times = pick_times(t0, t1, n_frames, core_end=core, spoken=(marks or {}).get("lines"))
            if epid == "ep23_fixed" and si == 6:
                # Keep the original checks, adding staggered frames so a walk cycle is not aliased.
                times += [round(t0 + (t1 - t0) * f, 3) for f in (.23, .38, .58, .77)]
            times = sorted(set(times + action_samples.get(si, [])))
            sheet = work / f"scene_{si:02d}.jpg"
            if not contact_sheet(mp4, times, sheet, width=1536 if (precise_sidehall or precise_ep25) else 960):
                if precise_sidehall or precise_ep25:
                    report.update(status="deferred",ok=False,detail=f"could not sample exact action frames for scene {si}")
                    return report
                report["issues"].append(dict(si=si, severity="warn", kind="other",
                                             detail=f"could not sample frames {t0:.1f}-{t1:.1f}s"))
                continue
            brief = _scene_brief(si, t0, t1, sc, names)
            if si > 0:
                previous = ep["scenes"][si - 1]
                last_lines = " | ".join(f"{line.get('who')}: {line.get('text')}"
                                        for line in (previous.get("lines") or [])[-3:])
                brief += (f"\nPrevious scene: {previous.get('set')}, {previous.get('card') or ''}; "
                          f"cast={previous.get('cast')}. Last dialogue: {last_lines or '(silent)'}")
            key = _exact_review_key(vtok,si,times,brief,sheet) if precise_ep25_long else _cache_key(PROMPT_VERSION, vtok, si, times, brief, sheet.stat().st_size)
            cp=review_cache/f"{key}.json"
            cached = _review_cache_read(cp) is not None if precise_ep25_long else cp.exists()
            # Long route uses the same maximum NEW calls per run. Cached prior
            # scenes are read back and the next batch proceeds; never pass partial.
            if precise_ep25_long and not cached and report["calls"]>=max_scenes:
                break
            data = review_scene_sheet(sheet, brief, key, log=log,cache_dir=review_cache) if precise_ep25_long else review_scene_sheet(sheet, brief, key, log=log)
            if cached:
                report["cached"] += 1
            else:
                report["calls"] += 1
            issues = []
            for it in data.get("issues") or []:
                if not isinstance(it, dict):
                    continue
                it = dict(it)
                it["si"] = si
                it.setdefault("severity", "warn")
                issues.append(it)
            # Exact action samples are present; never downgrade a real mismatch merely
            # because the source staged the action, particularly doors and props.
            if not (precise_sidehall or precise_ep25):
                issues = soften_staged_false_positives(sc, issues)
            for it in issues:
                report["issues"].append(it)
            blocked = [it for it in issues if str(it.get("severity")) in SEVERE]
            report["scenes"].append(dict(si=si, t0=round(t0, 2), t1=round(t1, 2),
                                         set=sc.get("set"), ok=not blocked, issues=issues,
                                         sheet=str(sheet), **({"sample_times":times,"sheet_sha256":_file_sha256(sheet),"cache_key":key} if precise_ep25_long else {})))
    except RuntimeError as e:
        report["status"] = "deferred"
        report["ok"] = False
        report["detail"] = str(e)[:300]
        return report

    blocked = [it for it in report["issues"] if str(it.get("severity")) in SEVERE]
    if precise_ep25_long:
        covered={s["si"] for s in report["scenes"]}
        expected={w[0] for w in windows}
        report.update(covered_scenes=len(covered),authored_scenes=len(expected))
        if covered!=expected and not blocked:
            report.update(ok=False,status="deferred",detail=f"Long-route visual review {len(covered)}/{len(expected)} scenes; resume remaining batch from cache")
            return report
    report["ok"] = not blocked
    report["status"] = "block" if blocked else "ok"
    return report


def gate_after_satpam(epid, mp4, ep, marks_path, cfg, names=None, log=print,
                      allow_fix=True) -> dict:
    """Produce-time gate. May mutate `ep` when applying auto-fixes (caller re-renders).

    Raises ReviewHold / ReviewDeferred. Returns the report when ok (or warn-only).
    """
    marks = {}
    p = Path(marks_path) if marks_path else None
    if p and p.exists():
        try:
            marks = json.loads(p.read_text())
        except Exception:
            marks = {}
    report = review_episode(epid, mp4, ep, marks, cfg, names or {}, log=log)
    outp = Path(mp4).with_name(Path(mp4).stem + "_review.json")
    try:
        outp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    except Exception:
        pass
    if report.get("status") == "deferred":
        raise ReviewDeferred(epid, report.get("detail") or "vision API failed")
    if report.get("status") == "block":
        reasons = [f"sc{it.get('si')} {it.get('kind')}: {it.get('detail', '')}"[:180]
                   for it in report["issues"] if str(it.get("severity")) in SEVERE]
        if allow_fix:
            applied = apply_review_fixes(ep, report, names or {})
            report["fixes"] = applied
            if applied:
                report["needs_rerender"] = True
                try:
                    outp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
                except Exception:
                    pass
                return report
        raise ReviewHold(epid, reasons, report)
    return report


def gate_upload(epid, mp4, cfg, ep=None, marks=None, names=None, log=print) -> str:
    """Publish-time gate. Returns 'ok', 'block', or 'defer'. Never uploads on block/defer."""
    cfg = cfg or {}
    if not cfg.get("review_enabled", True):
        return "ok"
    if ep is None:
        base = epid[len("short_"):] if str(epid).startswith("short_") else epid
        for cand in (A / "episodes" / f"{base}.json", A / "episodes" / f"{epid}.json"):
            if cand.exists():
                ep = json.loads(cand.read_text())
                break
    if not ep:
        log(f"  review: no script for {epid} -> defer (won't upload blind)")
        return "defer"
    report = review_episode(epid, mp4, ep, marks, cfg, names or {}, log=log)
    outp = Path(mp4).with_name(Path(mp4).stem + "_review.json")
    try:
        outp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    except Exception:
        pass
    if report.get("status") == "deferred":
        return "defer"
    if report.get("status") == "block":
        return "block"
    return "ok"


def _alert(topic, body, cfg):
    if not (cfg or {}).get("alert_on_failure", True):
        return
    try:
        import drama_auto_alert
        drama_auto_alert.alert(topic, body)
    except Exception as e:  # noqa
        print("review alert failed:", type(e).__name__)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Vision-review a Bayu Vlog episode mp4 (no upload).")
    ap.add_argument("--video", required=True)
    ap.add_argument("--episode", default="")
    ap.add_argument("--script", default="")
    ap.add_argument("--marks", default="")
    ap.add_argument("--json-out", default="")
    a = ap.parse_args()
    cfg = json.loads((A / "config.json").read_text()) if (A / "config.json").exists() else {}
    ep, marks, names = {"scenes": []}, {}, {}
    script = Path(a.script) if a.script else (A / "episodes" / f"{a.episode}.json" if a.episode else None)
    if script and script.exists():
        ep = json.loads(script.read_text())
    if a.marks and Path(a.marks).exists():
        marks = json.loads(Path(a.marks).read_text())
    try:
        roster = json.loads((A / "roster.json").read_text())
        names = {c["id"]: c["name"] for c in roster.get("cast") or []}
    except Exception:
        names = {}
    rep = review_episode(a.episode or Path(a.video).stem, a.video, ep, marks, cfg, names)
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: rep[k] for k in ("episode", "status", "ok", "calls", "cached", "duration_s")
                      if k in rep}, ensure_ascii=False))
    if rep.get("issues"):
        for it in rep["issues"]:
            print(f"  [{it.get('severity')}] sc{it.get('si')} {it.get('kind')}: {it.get('detail', '')}")
    raise SystemExit(0 if rep.get("status") in ("ok", "skipped") else (2 if rep.get("status") == "block" else 3))

