"""World bible, memory and story arcs for Bayu Vlog.

- drama_auto/world/bible.json   places, relationships, per-character memory, timeline (updated after each episode)
- drama_auto/world/arc_bank.json  bank of ready arcs (3-4 episodes each, they END before the next one starts)
- drama_auto/world/arcs.json    state: current arc, completed arcs, bank usage

When the bank runs low, Gemini writes a brand-new arc from the world bible (generate_arc), so the series can run for years."""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

W = Path(__file__).resolve().parent / "drama_auto" / "world"
LOW_BANK = 3          # when fewer unused arcs than this remain, generate a new one
MEM_KEEP = 8          # remembered items kept per character
TIMELINE_KEEP = 40


def _load(name, default=None):
    p = W / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def _save(name, obj):
    W.mkdir(parents=True, exist_ok=True)
    (W / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def bible():
    return _load("bible.json", {})


def arcs_state():
    return _load("arcs.json", {"current": None, "completed": [], "used_bank": [], "generated": []})


# ----------------------------------------------------------------------------- arc selection
def owner_requests():
    """Story ideas the owner sent with Loki's /cerita (one JSON file each in drama_auto/requests/), oldest first."""
    d = Path(__file__).resolve().parent / "drama_auto" / "requests"
    out = []
    for f in sorted(d.glob("[!_]*.json")) if d.is_dir() else []:  # "_*.json" = Loki self-test files
        try:
            t = (json.loads(f.read_text()).get("text") or "").strip()
        except Exception:  # noqa
            continue
        if t:
            out.append(t[:1500])
    return out


def next_arc_slot(ep_num: int, cfg: dict, log=print, llm_fn=None):
    """Return (arc, index(1-based), total, is_last) for the episode about to be written; starts a new arc if needed.
    The state is NOT saved here; call commit_slot() after the script exists."""
    st = arcs_state()
    cur = st.get("current")
    if cur and len(cur.get("eps_done", [])) < int(cur["eps"]):
        idx = len(cur["eps_done"]) + 1
        return cur, idx, int(cur["eps"]), idx == int(cur["eps"]), st
    if cur:  # finished: archive
        st["completed"].append(dict(id=cur["id"], title=cur["title"], eps=cur["eps_done"],
                                    summary=cur.get("summary") or cur.get("logline", "")))
    bank = _load("arc_bank.json", {"arcs": []})["arcs"]
    gen = {a["id"]: a for a in st.get("generated", [])}
    unused = [a for a in bank + list(gen.values()) if a["id"] not in st["used_bank"]
              and a["id"] not in {c["id"] for c in st["completed"]}]
    # owner-supplied ideas (config premise_queue) are turned into arcs first
    used_prem = st.setdefault("used_premises", [])
    manual = [q for q in cfg.get("premise_queue", []) + owner_requests() if q not in used_prem]
    arc = None
    if manual and llm_fn:
        try:
            arc = generate_arc(llm_fn, premise=manual[0], log=log, cfg=cfg)
            used_prem.append(manual[0])
        except Exception as e:  # noqa
            log(f"  WARN could not plan owner premise ({type(e).__name__}); using the bank")
    if arc is None:
        if len(unused) < LOW_BANK and llm_fn:
            try:
                g = generate_arc(llm_fn, log=log, cfg=cfg)
                st.setdefault("generated", []).append(g)
                unused.append(g)
                log(f"  bank low ({len(unused) - 1} left): generated new arc '{g['title']}'")
            except Exception as e:  # noqa
                log(f"  WARN arc generation failed ({type(e).__name__}); continuing with the bank")
        if not unused:
            # last resort: recycle the oldest completed arc as 'season 2' (never stop the series)
            if not bank:
                raise RuntimeError("No arc available; next production run can retry generation.")
            old = bank[0]
            unused = [dict(old, id=old["id"] + f"r{len(st['completed'])}",
                           title=old["title"] + " (Musim Baru)", logline="Versi baru dari: " + old["logline"])]
        arc = unused[0]
    arc = dict(arc, eps_done=[], start_ep=ep_num)
    st["used_bank"].append(arc["id"])
    st["current"] = arc
    return arc, 1, int(arc["eps"]), int(arc["eps"]) == 1, st


def commit_slot(st, epid: str):
    st["current"].setdefault("eps_done", []).append(epid)
    _save("arcs.json", st)


# ----------------------------------------------------------------------------- arc generation (Gemini)
ARC_SCHEMA = ('{"id": "arcNN", "title": "judul arc singkat", "eps": 3 atau 4, "logline": "1-2 kalimat", '
              '"beats": ["ringkasan tiap episode (satu string per episode, jumlah = eps; episode terakhir TAMAT dan menyelesaikan semua konflik)"], '
              '"sets": ["id latar yang dipakai"], "ghost": true/false, "new_cast": ["id pemeran cadangan baru, boleh kosong"]}')


def generate_arc(llm_fn, premise: str | None = None, log=print, cfg=None) -> dict:
    b = bible()
    st = arcs_state()
    places = "; ".join(f"{p['id']} ({p['name']})" for p in b.get("places", []))
    done = "; ".join(c["title"] for c in st.get("completed", [])[-12:])
    timeline = " | ".join(t["event"] for t in b.get("timeline", [])[-8:])
    rels = "; ".join(f"{k}: {v}" for k, v in list(b.get("relations", {}).items())[:12])
    cfg = cfg or {}
    lead = cfg.get("lead_character", "bayu").capitalize()
    series = cfg.get("series", "Bayu Vlog")
    system = "Kamu penulis serial kartun komedi keluarga Indonesia. Balas HANYA JSON valid."
    user = f"""Rancang SATU arc cerita baru (3-4 episode, TAMAT di episode terakhir) untuk serial {series}.
ATURAN SERIAL: {cfg.get("notes_for_writer", "")}
DUNIA: {b.get('setting', '')}
TEMPAT (id): {places}
HUBUNGAN: {rels}
KEJADIAN TERAKHIR: {timeline}
ARC YANG SUDAH PERNAH ADA (jangan diulang): {done or '-'}
{('IDE DARI PEMILIK: ' + premise) if premise else 'Pilih ide segar yang masuk akal di dunia ini: konflik kecil sehari-hari, uji nyali/tempat baru, tamu baru, lomba, salah paham, kerja sambilan, dsb.'}
Syarat: tokoh utama {lead}; lucu, bersih, ramah keluarga, orisinal; pakai tempat dari daftar (variasikan, jangan hanya di kos); \
tiap episode punya tujuan jelas yang menyambung ke episode berikutnya; episode terakhir menyelesaikan masalah.
Skema: {ARC_SCHEMA}"""
    txt = llm_fn(system, user, log)
    txt = re.sub(r"^```(?:json)?|```$", "", txt.strip(), flags=re.M).strip()
    arc = json.loads(txt[txt.find("{"): txt.rfind("}") + 1])
    n = int(arc.get("eps", len(arc.get("beats", []))))
    if n not in (3, 4) or len(arc.get("beats", [])) != n or not arc.get("title"):
        raise ValueError("bad arc shape")
    valid = {p["id"] for p in b.get("places", [])}
    arc["sets"] = [s for s in arc.get("sets", []) if s in valid] or ["kos_teras"]
    arc["eps"] = n
    arc["id"] = "gen" + datetime.now().strftime("%y%m%d%H%M")
    arc["ghost"] = bool(arc.get("ghost"))
    arc.setdefault("new_cast", [])
    return arc


def continuity_2d_context() -> list[str]:
    """Music, visual and geography notes used only when opted in by the maps."""
    try:
        kampung = _load("diamond-map.json", {})
        hospital = _load("hospital-routes.json", {})
    except (OSError, ValueError):
        return []
    if kampung.get("schema") != "diamond-location-map-v1" or hospital.get("schema") != "hospital-continuity-v1":
        return []
    nodes = {v["id"]: v["name"] for v in kampung.get("nodes", []) if isinstance(v, dict) and "id" in v and "name" in v}
    directions = {"right": "kanan layar", "left": "kiri layar", "toward": "mendekat", "away": "menjauh"}
    links = [f"{nodes[r['a']]} ke {nodes[r['b']]} ({directions.get(r.get('from_a'), 'lanjut di jalur')})"
             for r in kampung.get("routes", []) if isinstance(r, dict) and r.get("a") in nodes and r.get("b") in nodes]
    names = {n["id"]: n["name"] for n in hospital.get("landmarks", []) if isinstance(n, dict) and "id" in n and "name" in n}
    rs_routes = [" → ".join(names[x] for x in r.get("via", []) if x in names)
                 for r in hospital.get("routes", []) if isinstance(r, dict)]
    return [
        "DENAH PRODUKSI 2D: satu lokasi yang sama jangan diganti hanya karena kamera geser. "
        "Ikuti tokoh dari samping di lorong yang lurus. Masuk lokasi baru melalui pintu yang terlihat, "
        "baru potong ke kartu hitam berjudul lokasi dan lanjut ke sisi dalam. 2D tetap utama. "
        "Untuk jalan yang cukup panjang, selipkan satu-dua kalimat pendek dan alami yang menjaga gerak atau hubungan tokoh. "
        "Saat suasana mencekam, kurangi bicara. Dalam catatan penyutradaraan terpisah, rencanakan beberapa cut POV 3D singkat "
        "hanya saat tokoh melihat atau mendengar sesuatu yang penting. Awali dengan teks layar seperti Dari sudut pandang Bayu; "
        "bukan dialog. Jika renderer tidak mendukung, pakai shot reaksi 2D. Jangan tambahkan kunci JSON di luar skema. "
        "Jump scare kecil sesekali, hanya untuk horor, tanpa strobo; tetap sambung arah, posisi, dan bunyi.",
        "DIAMOND: peta ini adaptasi untuk kontinuitas layar, bukan mengganti nama Gang Kenari atau riwayat tokoh. "
        "Keluar lewat gerbang yang sama sebelum mengambil jalan ke pasar atau halte. Jalur: " + "; ".join(links),
        "RUMAH SAKIT: " + " | ".join(rs_routes) + ". Alat tua tetap di posisi yang sama, jangan berpindah tanpa adegan.",
        "AKTING: rapatkan kelompok tiga yang memang bersama tanpa tumpang tindih. Jangan tukar atau hilangkan karakter antarshot. "
        "Saat takut jangan tersenyum hanya karena giliran bicara selesai. Saat hantu muncul, utamakan reaksi dan bunyi, "
        "dialog singkat, dan tanda baca untuk jeda wajar tanpa memenggal nama atau frasa.",
    ]


# ----------------------------------------------------------------------------- prompt context
def world_context(cast_ids, max_events=8) -> str:
    b = bible()
    st = arcs_state()
    out = ["DUNIA: " + b.get("setting", "")]
    out.extend(continuity_2d_context())
    out.append("TEMPAT (id: nama - ciri): " + "; ".join(f"{p['id']}: {p['name']} - {p['desc']}" for p in b.get("places", [])))
    k = b.get("komplek") or {}
    if k:
        lives = ", ".join(f"{h}={w}" for h, w in (k.get("residents") or {}).items() if w)
        out.append("KOMPLEK GANG KENARI (film-set tetap, pilih shooting spot dari peta): " + "; ".join(k.get("connections") or []))
        out.append("TINGGAL DI: " + lives + ". " + " ".join(f"{loc}: {rule}." for loc, rule in (k.get("action_rules") or {}).items()))
    gh = b.get("ghost")
    if gh:
        out.append(f"HANTU: {gh['name']} - {gh['look']}; {gh['personality']}. {gh['rule']}")
    mem = []
    for cid, c in b.get("characters", {}).items():
        if cid in cast_ids or cid in ("bayu", "darmi", "karto", "dewi"):
            m = "; ".join(c.get("memory", [])[-4:])
            bits = []
            if c.get("personality"):
                bits.append(f"SIFAT: {c['personality']}")
            if m:
                bits.append(f"INGAT: {m}")
            bits.append(f"INGIN: {c.get('wants', '-') or '-'}")
            bits.append(f"TAKUT: {c.get('fears', '-') or '-'}")
            mem.append(f"- {cid}: " + ". ".join(bits))
    out.append("INGATAN & KEINGINAN KARAKTER (harus konsisten, jangan lupa kejadian lalu):\n" + "\n".join(mem))
    rels = [f"{k.replace('|', ' & ')}: {v}" for k, v in b.get("relations", {}).items()]
    out.append("HUBUNGAN: " + "; ".join(rels[-14:]))
    out.append("KEJADIAN TERAKHIR DI DUNIA INI: " + " | ".join(f"{t['ep']}: {t['event']}" for t in b.get("timeline", [])[-max_events:]))
    done = st.get("completed", [])[-6:]
    if done:
        out.append("ARC YANG SUDAH TAMAT: " + "; ".join(f"{c['title']} ({c.get('summary', '')[:90]})" for c in done))
    out.append("RUNNING GAG: " + "; ".join(b.get("running_gags", [])))
    ch = b.get("bayu_channel")
    if isinstance(ch, dict):
        out.append(f"CHANNEL BAYU SAAT INI: {ch.get('subs', 7)} subscriber; penonton live terakhir "
                   f"{', '.join(str(v) for v in ch.get('live_viewers', []))} orang. Di episode ini subscriber naik 2-3 saja "
                   "(sebut angkanya dengan huruf), penonton live tetap kecil; Bayu tetap pamer seolah jutaan.")
    return "\n".join(out)


# ----------------------------------------------------------------------------- update after an episode
def update_after_episode(epid: str, ep: dict) -> None:
    """Fold the finished episode's events/memories/relationship changes into the bible."""
    b = bible()
    chars = b.setdefault("characters", {})
    for m in ep.get("memory", []) or []:
        who, txt = m.get("who"), (m.get("remembers") or "").strip()
        if who and txt:
            c = chars.setdefault(who, {"memory": [], "wants": "", "fears": ""})
            if txt not in c["memory"]:
                c["memory"].append(txt[:200])
            c["memory"] = c["memory"][-MEM_KEEP:]
    rel = b.setdefault("relations", {})
    for r in ep.get("relations", []) or []:
        a, c, note = r.get("a"), r.get("b"), (r.get("note") or "").strip()
        if a and c and note:
            rel["|".join(sorted([a, c]))] = note[:200]
    ev = [e for e in (ep.get("events") or [])][:3] or [ep.get("summary", "")[:260]]
    tl = b.setdefault("timeline", [])
    for e in ev:
        if e:
            tl.append({"ep": epid, "event": str(e)[:260]})
    b["timeline"] = tl[-TIMELINE_KEEP:]
    ch = b.get("bayu_channel")
    if isinstance(ch, dict):   # Bayu's tiny channel grows +2/+3 subscribers per episode (story memory)
        if isinstance(ep.get("subs_after"), int):
            ch["subs"] = max(int(ch.get("subs", 7)), ep["subs_after"])
        else:
            step = (ch.get("per_episode") or [2, 3])
            ch["subs"] = int(ch.get("subs", 7)) + int(step[int(re.sub(r"\D", "", epid) or 0) % len(step)])
        ch["last_ep"] = epid
        if isinstance(ep.get("live_viewers"), list):
            ch["live_viewers"] = [int(v) for v in ep["live_viewers"] if isinstance(v, int)][-6:]
    gh = b.get("ghost")
    if gh and gh.get("first_seen") is None and any(st.get("do") == "ghost" for s in ep.get("scenes", []) for st in (s.get("steps") or [])):
        gh["first_seen"] = epid
    _save("bible.json", b)
    st = arcs_state()
    cur = st.get("current")
    if cur and ep.get("arc", {}).get("index") == int(cur["eps"]):
        cur["summary"] = ep.get("summary", "")[:260]
        _save("arcs.json", st)
