#!/usr/bin/env python3
"""LLM episode writer for "Bayu Vlog" (Kos Bu Darmi universe).

Builds a prompt from drama_auto/config.json (series notes, premise queue), roster.json (cast bios,
catchphrases), the set list and episodes_log.json (continuity), asks an LLM for a JSON episode and
validates it. Keys: GEMINI_API_KEY(_2/_3) -> GROQ_API_KEY -> OPENROUTER_API_KEY. Keys are never printed."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

import drama_rig as R

ROOT = Path(__file__).resolve().parent
A = ROOT / "drama_auto"
EMOS = ["normal", "happy", "shock", "angry", "sad", "smug", "worried", "talk"]
GESTURES = sorted(g for g in R.GESTURES if g not in ("hold_box", "box_offer"))
SFX = ["boing", "sting", "sad_trombone", "ding", "giggle", "gulp", "thump", "crickets", "pop", "creak", "token_beep"]
SETS_DESC = {
    "kos_teras": "teras depan Kos Darmi (pintu-pintu kamar, meteran token listrik, bangku panjang)",
    "gudang": "gudang belakang kos (freezer es lilin Pak Karto, rak barang bekas, bohlam) - cocok malam",
    "dapur_kos": "dapur bersama kos (kompor, rice cooker, kulkas bersama 'JANGAN DIAMBIL!', jadwal piket)",
    "kamar_bayu": "kamar kos Bayu = studio vlog (ring light, laptop, poster 'TARGET 1 JUTA SUBSCRIBER')",
    "gang_kos": "gang depan Kos Darmi; di seberangnya Kos Gondo milik Pak Gondo ('WIFI GRATIS*')",
    "pos_ronda": "pos ronda RT 05 (kentongan, papan catur, bangku) - cocok malam",
    "jemuran": "atap kos tempat jemuran baju, tandon air, pemandangan atap kota",
    "warung_kopi": "warung kopi gerobak pinggir jalan sore/malam (kopi, gorengan, es teh, bangku panjang)",
}


def load(name):
    return json.loads((A / name).read_text(encoding="utf-8"))


def _post(url, body, headers, timeout=120):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def llm(system: str, user: str, log=print, rounds: int = 4) -> str:
    """Try every model/key; on overload (503/429/timeouts) wait and retry a few rounds."""
    last = None
    for r in range(rounds):
        try:
            return _llm_once(system, user, log)
        except RuntimeError as e:
            last = e
            log(f"  LLM round {r + 1} failed; retrying in {60 * (r + 1)}s")
            time.sleep(60 * (r + 1))
    raise last


def _llm_once(system: str, user: str, log=print) -> str:
    errs = []
    keys = [(kv, os.environ.get(kv, "").strip()) for kv in ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3")]
    keys = [(kv, k) for kv, k in keys if k]
    for model in ("gemini-3.8-flash", "gemini-3.5-flash", "gemini-flash-latest", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"):
        for kv, key in keys:
            try:
                d = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                          {"systemInstruction": {"parts": [{"text": system}]},
                           "contents": [{"role": "user", "parts": [{"text": user}]}],
                           "generationConfig": {"temperature": 0.95, "responseMimeType": "application/json",
                                                "maxOutputTokens": 12000}},
                          {"x-goog-api-key": key}, timeout=240)
                txt = "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])
                log(f"  LLM: {model} via {kv}")
                return txt
            except urllib.error.HTTPError as e:
                errs.append(f"{model}/{kv}: HTTP {e.code}")
                log(f"  LLM {model}/{kv}: HTTP {e.code}")
                if e.code in (429, 403, 401):
                    continue      # try the next key
                break             # 404/503/5xx: model-wide problem -> next model
            except Exception as e:  # noqa
                errs.append(f"{model}/{kv}: {type(e).__name__}")
                log(f"  LLM {model}/{kv}: {type(e).__name__}")
                break
    for kv, url, model in (("GROQ_API_KEY", "https://api.groq.com/openai/v1/chat/completions", "llama-3.3-70b-versatile"),
                           ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1/chat/completions", "google/gemini-2.5-flash")):
        key = os.environ.get(kv, "").strip()
        if not key:
            continue
        try:
            d = _post(url, {"model": model, "temperature": 0.95, "response_format": {"type": "json_object"},
                            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
                      {"Authorization": f"Bearer {key}"})
            log(f"  LLM: {model} via {kv}")
            return d["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            errs.append(f"{model}/{kv}: HTTP {e.code}")
        except Exception as e:  # noqa
            errs.append(f"{model}/{kv}: {type(e).__name__}")
    raise RuntimeError("all LLMs failed: " + "; ".join(errs))


def extract_json(txt: str) -> dict:
    txt = txt.strip()
    txt = re.sub(r"^```(?:json)?|```$", "", txt, flags=re.M).strip()
    i, j = txt.find("{"), txt.rfind("}")
    return json.loads(txt[i:j + 1])


def build_prompt(ep_num: int, premise: str | None):
    cfg, roster, log_ = load("config.json"), load("roster.json")["cast"], load("episodes_log.json")
    allowed = set(cfg["main_cast"]) | set(cfg.get("backup_cast_enabled", []))
    cast_txt = "\n".join(
        f"- id={c['id']} | {c['name']} ({c['age']} th) | {c['role']} | {c['bio']} | ciri ucapan: " + " / ".join(c["catchphrases"])
        for c in roster if c["id"] in allowed)
    sets = [s for s in cfg.get("sets_enabled", SETS_DESC) if s in SETS_DESC]
    sets_txt = "\n".join(f"- {s}: {SETS_DESC[s]}" for s in sets)
    eps = log_["episodes"][-4:]
    hist = "\n".join(f"Eps.{int(e['id'][2:])} \"{e['title']}\": {e['summary']} CLIFFHANGER: {e.get('cliffhanger', '-')}" for e in eps)
    facts = sorted({f for e in log_["episodes"] for f in e.get("facts", [])})
    used_backup = sorted({c for e in log_["episodes"] for c in e.get("cast", []) if c in cfg.get("backup_cast_enabled", [])})
    lo, hi = cfg.get("target_lines", [34, 44])
    system = (
        "Kamu penulis naskah serial kartun komedi YouTube berbahasa Indonesia. Tulis naskah ORISINAL, lucu, natural, "
        "dengan dialog sehari-hari yang hidup (bukan bahasa baku/terjemahan). Jangan menjiplak karya/channel lain. "
        "Balas HANYA dengan JSON valid sesuai skema.")
    user = f"""SERIAL: {cfg['series']} (channel {cfg.get('channel_name', '')}). Episode ke-{ep_num}.
ATURAN SERIAL: {cfg.get('notes_for_writer', '')}

PEMERAN (pakai id persis):
{cast_txt}

LATAR yang tersedia (pakai id persis):
{sets_txt}

EPISODE SEBELUMNYA (kontinuitas, WAJIB nyambung; buka episode ini dengan menindaklanjuti cliffhanger terakhir):
{hist}
FAKTA DUNIA CERITA: {'; '.join(facts)}
Pemeran cadangan yang sudah pernah muncul: {', '.join(used_backup) or '-'}

PREMIS EPISODE INI: {premise or 'Bebas, tapi berpusat pada Bayu dan kehidupan kos; lanjutkan cliffhanger terakhir.'}

KETENTUAN:
- Tokoh utama Bayu: dia muncul di setiap scene dan punya dialog terbanyak.
- 2 sampai 4 scene, total {lo}-{hi} baris dialog, durasi sekitar 2,5-3,5 menit.
- Maksimal {cfg.get('max_cast_per_episode', 5)} karakter per episode, maksimal 4 di satu scene; maksimal {cfg.get('max_new_backup_per_episode', 2)} pemeran cadangan yang BELUM pernah muncul.
- Setiap baris maksimal 110 karakter, satu kalimat/ucapan pendek yang enak diucapkan. Tulis angka dengan huruf. Tanpa emoji, tanpa tanda kurung.
- Lucu: salah paham, sindiran, running gag, catchphrase, punchline di akhir scene. Bersih, ramah keluarga, tanpa SARA/politik/kekerasan/kata kasar.
- Akhiri episode dengan cliffhanger kecil atau punchline + pertanyaan untuk penonton.
- emo salah satu dari: {', '.join(EMOS)}. gesture salah satu dari: {', '.join(GESTURES)}.
- sfx (opsional) salah satu dari: {', '.join(SFX)}.
- "dir" = arahan suara singkat (emosi, tempo, volume) dalam bahasa Indonesia.
- "enter": true pada baris pertama tokoh yang masuk ke scene di tengah adegan; "exit": true jika tokoh pergi setelah baris itu.
- time: "day" atau "night". card (opsional) = teks transisi pendek seperti "SORE HARINYA..." sebelum scene.

SKEMA JSON:
{{"title": "judul pendek episode (maks 40 huruf, KAPITAL)",
 "yt_title": "judul YouTube menarik, maks 70 huruf, tanpa nomor episode",
 "thumb_text": "teks thumbnail maks 22 huruf, KAPITAL, bikin penasaran",
 "description": "deskripsi YouTube 2-4 kalimat, bahasa santai",
 "tags": ["8-12 tag"],
 "end_question": "pertanyaan untuk penonton (maks 40 huruf, KAPITAL)",
 "summary": "ringkasan cerita 2-3 kalimat untuk log kontinuitas",
 "cliffhanger": "cliffhanger/akhir episode 1 kalimat",
 "facts": ["fakta baru penting untuk episode berikutnya"],
 "scenes": [{{"set": "id latar", "time": "day", "card": "", "cast": ["bayu", "..."],
   "lines": [{{"who": "bayu", "text": "...", "emo": "happy", "gesture": "phone_r", "dir": "...", "sfx": "", "enter": false, "exit": false}}]}}]}}
"""
    return system, user


def validate(ep: dict) -> list[str]:
    cfg, roster = load("config.json"), {c["id"] for c in load("roster.json")["cast"]}
    allowed = (set(cfg["main_cast"]) | set(cfg.get("backup_cast_enabled", []))) & roster & set(R.CAST)
    sets = set(cfg.get("sets_enabled", SETS_DESC)) & set(SETS_DESC)
    errs = []
    for k in ("title", "yt_title", "thumb_text", "description", "summary", "scenes"):
        if not ep.get(k):
            errs.append(f"missing {k}")
    scenes = ep.get("scenes") or []
    if not 2 <= len(scenes) <= 4:
        errs.append(f"need 2-4 scenes, got {len(scenes)}")
    cast, n, nb = set(), 0, {}
    lo, hi = cfg.get("target_lines", [34, 44])
    for si, sc in enumerate(scenes):
        if sc.get("set") not in sets:
            errs.append(f"scene {si}: unknown set {sc.get('set')}")
        lines = sc.get("lines") or []
        if not lines:
            errs.append(f"scene {si}: no lines")
        who = {l.get("who") for l in lines}
        if len(who | set(sc.get("cast", []))) > 4:
            errs.append(f"scene {si}: more than 4 characters")
        if "bayu" not in who:
            errs.append(f"scene {si}: Bayu must appear")
        for li, l in enumerate(lines):
            w = l.get("who")
            if w not in allowed:
                errs.append(f"scene {si} line {li}: unknown character {w}")
            t = (l.get("text") or "").strip()
            if not t or len(t) > 130:
                errs.append(f"scene {si} line {li}: text empty or too long ({len(t)})")
            if re.search(r"[()\[\]*_#]|\d", t):
                errs.append(f"scene {si} line {li}: digits/brackets not allowed: {t[:40]}")
            cast.add(w)
            nb[w] = nb.get(w, 0) + 1
            n += 1
    if not lo - 4 <= n <= hi + 6:
        errs.append(f"need {lo}-{hi} lines, got {n}")
    if len(cast) > cfg.get("max_cast_per_episode", 5) + 1:
        errs.append(f"too many characters: {sorted(cast)}")
    if nb and max(nb, key=nb.get) != "bayu":
        errs.append("Bayu must have the most lines")
    return errs


def sanitize(ep: dict) -> dict:
    for sc in ep["scenes"]:
        sc["time"] = "night" if sc.get("time") == "night" else "day"
        for l in sc["lines"]:
            l["text"] = re.sub(r"\s+", " ", l["text"]).strip()
            if l.get("emo") not in EMOS:
                l["emo"] = "talk"
            if l.get("gesture") not in GESTURES:
                l["gesture"] = {"angry": "point_r", "shock": "shock", "sad": "clasp", "worried": "scratch_r",
                                "happy": "both_out", "smug": "akimbo"}.get(l["emo"], "explain")
            if l["gesture"].startswith("cup_") and l.get("who") != "karto":
                l["gesture"] = {"cup_explain": "explain", "cup_shrug": "shrug", "cup_low": "idle"}[l["gesture"]]
            if l["gesture"] == "sip" and l.get("who") not in ("karto", "darmi"):
                l["gesture"] = "think_r"
            if l.get("sfx") not in SFX:
                l["sfx"] = ""
            l["dir"] = (l.get("dir") or "").strip()[:160]
        sc["cast"] = list(dict.fromkeys([l["who"] for l in sc["lines"]] + [c for c in sc.get("cast", []) if c in R.CAST]))[:4]
    ep["title"] = ep["title"].upper()[:44]
    ep["thumb_text"] = ep["thumb_text"].upper()[:26]
    ep["end_question"] = (ep.get("end_question") or "MENURUT KAMU GIMANA?").upper()[:44]
    return ep


def write_episode(ep_num: int, premise: str | None, log=print, attempts=4) -> dict:
    system, user = build_prompt(ep_num, premise)
    fb = ""
    for a in range(attempts):
        txt = llm(system, user + fb, log)
        try:
            ep = extract_json(txt)
        except Exception as e:  # noqa
            fb = f"\n\nPERCOBAAN SEBELUMNYA BUKAN JSON VALID ({type(e).__name__}). Balas JSON saja."
            continue
        errs = validate(ep)
        if not errs:
            return sanitize(ep)
        log(f"  attempt {a + 1}: {len(errs)} problems: {errs[:5]}")
        fb = "\n\nPERBAIKI MASALAH INI dari percobaan sebelumnya: " + "; ".join(errs[:12])
        time.sleep(3)
    raise RuntimeError("could not get a valid script")


if __name__ == "__main__":
    import sys
    ep = write_episode(int(sys.argv[1]) if len(sys.argv) > 1 else 3, None)
    print(json.dumps(ep, indent=2, ensure_ascii=False))
