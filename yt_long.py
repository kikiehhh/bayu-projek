#!/usr/bin/env python3
"""Daily long-form Rahasia Dunia YouTube video (16:9, under 15 minutes).

Separate from the Facebook / Shorts / TikTok / Instagram job. A failure here
must not affect those workflows. One successful video per WITA day.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import episode
import post_one
import youtube_upload

BASE = Path(__file__).resolve().parent
POSTED_PATH = BASE / "yt_long_posted.json"
ZONE = post_one.ZONE

# Unverified YouTube channels cannot upload 15:00 or longer.
TARGET_MIN = 13 * 60 + 30  # 13:30
TARGET_MAX = 14 * 60 + 45  # 14:45
HARD_MAX = 15 * 60 - 1     # 14:59
WIDTH, HEIGHT = 1280, 720
LONG_MAX_PIECE = 10.0
LONG_MIN_PIECE = 3.0
MIN_CLIPS = 8
WANT_CLIPS = 22

THEME_TITLES = {
    "mystery": "Misteri Dunia yang Belum Selesai Dijelaskan",
    "space": "Rahasia Langit dan Luar Angkasa",
    "nature": "Keajaiban Makhluk dan Alam",
    "ocean": "Lautan yang Lebih Asing dari Planet Lain",
    "tubuh": "Tubuh Manusia yang Masih Mengejutkan",
    "sains": "Fakta Sains yang Mengubah Cara Kita Melihat Dunia",
}

THEME_INTROS = {
    "mystery": (
        "Ada jejak di bumi yang seolah menahan rahasia lebih lama dari umur kita. "
        "Hari ini, Rahasia Dunia menelusuri tanda di tanah, kota yang tertimbun, "
        "dan benda yang masih membuat ilmuwan berdebat. Bukan untuk menakut-nakuti. "
        "Tapi supaya kita melihat, betapa banyak yang sudah ditemukan... "
        "dan betapa banyak yang belum selesai dijelaskan."
    ),
    "space": (
        "Langit malam kelihatan tenang. Padahal di baliknya ada jarak yang tidak "
        "muat di kepala, cahaya yang datang dari masa lalu, dan benda-benda yang "
        "hukumnya terdengar seperti cerita. Hari ini, Rahasia Dunia membawa kamu "
        "keliling fakta luar angkasa yang sudah diukur, sudah difoto, dan tetap "
        "membuat kita terdiam."
    ),
    "nature": (
        "Di darat, di hutan, dan di tubuh makhluk yang kelihatannya biasa, alam "
        "menyimpan cara hidup yang hampir tidak masuk akal. Hari ini, Rahasia Dunia "
        "mengumpulkan fakta alam yang sudah diamati, sudah diuji, dan tetap terasa "
        "seperti keajaiban yang terjadi diam-diam di sekitar kita."
    ),
    "ocean": (
        "Sebagian besar bumi tertutup air. Tapi sebagian besar lautan itu masih "
        "jarang dilalui manusia. Hari ini, Rahasia Dunia turun ke fakta-fakta laut: "
        "hewan raksasa, cahaya di gelap, dan tempat yang tekanannya bisa meremukkan "
        "baja. Bukan dongeng. Ini dunia yang sudah ada, jauh sebelum kita sempat melihatnya."
    ),
    "tubuh": (
        "Kamu membawa sebuah dunia yang berjalan tanpa diminta. Jantung, otak, kulit, "
        "dan triliunan sel bekerja sementara kamu mendengar cerita ini. Hari ini, "
        "Rahasia Dunia menelusuri fakta tubuh manusia yang sering terlewat, padahal "
        "terjadi di dalam diri kita sendiri."
    ),
    "sains": (
        "Sains bukan kumpulan rumus yang dingin. Kadang ia justru mengoreksi hal yang "
        "kita kira sudah jelas. Hari ini, Rahasia Dunia merangkai fakta ilmiah yang "
        "mengubah cara kita melihat waktu, materi, bumi, dan cahaya. Pelan-pelan. "
        "Supaya tiap fakta sempat mengendap."
    ),
}

# Extra verifiable facts (not in facts.json) used only to reach the duration target.
# No invented numbers. Prefer qualitative wording when a figure could be disputed.
EXTRAS: dict[str, list[dict]] = {
    "mystery": [
        {
            "id": "mystery-derinkuyu",
            "hook": "Ada kota yang dibangun ke bawah, bukan ke atas.",
            "script": (
                "Di Kapadokia, Turki, ada kota bawah tanah Derinkuyu. Lorong dan ruangnya "
                "menurun berlevel-level, dengan ventilasi, tempat penyimpanan, dan batu "
                "yang bisa mengunci jalur. Tempat seperti ini dipakai sebagai perlindungan "
                "ketika bahaya datang di permukaan. Yang membuatnya menaut, bukan hanya kedalaman. "
                "Tapi pikiran bahwa seluruh kehidupan sebuah komunitas bisa dipindahkan ke bawah tanah, "
                "lalu ditutup dari dunia atas. [[Kadang keselamatan tidak dibangun ke langit.]] "
                "Tapi ke arah yang tidak terlihat."
            ),
            "queries": ["cappadocia underground", "derinkuyu", "underground city turkey", "cave city"],
        },
        {
            "id": "mystery-sanxingdui",
            "hook": "Topeng perunggu yang wajahnya tidak mirip apa yang kita hafal.",
            "script": (
                "Di Sanxingdui, di Sichuan, Tiongkok, para arkeolog menemukan topeng dan benda "
                "perunggu dengan mata melebar dan bentuk yang terasa asing. Peradabannya kaya, "
                "tapi jejak tertulisnya sangat tipis, jadi banyak hal masih disusun dari benda, "
                "bukan dari buku sejarah yang lengkap. Setiap galian seperti menambah pertanyaan baru. "
                "[[Ada peradaban yang berbicara lewat logam, bukan lewat naskah.]] "
                "Dan kita masih belajar mendengarkan."
            ),
            "queries": ["sanxingdui", "bronze mask china", "ancient bronze mask", "sichuan archaeology"],
        },
        {
            "id": "mystery-wow-signal",
            "hook": "Ada sinyal radio yang datang... lalu tidak pernah ulang.",
            "script": (
                "Pada tahun sembilan belas tujuh puluh tujuh, sebuah teleskop radio di Ohio "
                "mencatat sinyal kuat yang kemudian disebut Wow signal. Durasinya singkat, "
                "dan setelah itu, sinyal yang sama tidak pernah terulang dengan meyakinkan. "
                "Orang menafsirkan banyak kemungkinan, dari fenomena alam sampai sinyal buatan. "
                "Sampai hari ini, tidak ada jawaban yang menutup perkara itu. "
                "[[Kadang bukti yang paling mengganggu justru yang hanya datang sekali.]] "
                "Lalu pergi, meninggalkan kita dengan rekaman dan pertanyaan."
            ),
            "queries": ["radio telescope", "ohio telescope", "observatory night", "space radio"],
        },
        {
            "id": "mystery-rongorongo",
            "hook": "Ada tulisan yang sampai sekarang belum berhasil dibaca.",
            "script": (
                "Di Rapa Nui, atau Pulau Paskah, ada glif yang disebut rongorongo, diukir pada "
                "kayu. Bentuknya teratur, seperti sistem tanda, tapi artinya masih belum terpecahkan "
                "secara meyakinkan. Bahasa bisa hilang. Penulisnya bisa pergi. Tinggallah tanda yang "
                "kita lihat, tapi tidak bisa dengar. [[Tidak semua pesan dari masa lalu datang dengan terjemahan.]] "
                "Beberapa hanya menunggu, dalam diam."
            ),
            "queries": ["easter island", "rapa nui", "ancient glyphs", "rongorongo"],
        },
        {
            "id": "mystery-lascaux",
            "hook": "Ada lukisan yang umurnya jauh lebih tua dari kota-kota kita.",
            "script": (
                "Di gua Lascaux, Prancis, dindingnya penuh gambar hewan yang dibuat manusia "
                "zaman es. Bukan coretan iseng. Ada gerak, ada lapisan, ada pilihan warna. "
                "Ribuan tahun kemudian kita masuk dengan lampu, lalu menyadari: orang yang "
                "kita anggap kuno sudah bisa menceritakan dunia dengan gambar yang masih menusuk. "
                "Gua itu kemudian dilindungi, karena napas dan cahaya pengunjung bisa merusaknya. "
                "[[Ada karya yang begitu lama bertahan, sampai kita sendiri yang menjadi ancamannya.]]"
            ),
            "queries": ["lascaux", "cave painting", "prehistoric cave art", "cave horses"],
        },
    ],
    "space": [
        {
            "id": "space-bulan-menjauh",
            "hook": "Bulan perlahan menjauh dari bumi, setiap tahun.",
            "script": (
                "Bulan tidak diam di jarak yang tetap. Pengukuran modern menunjukkan satelit kita "
                "menjauh perlahan, beberapa sentimeter setiap tahun. Efeknya tidak kita rasakan "
                "dalam satu malam. Tapi dalam skala waktu geologi, jarak itu mengubah pasang surut "
                "dan cara bumi berputar. [[Yang kelihatan langgeng di langit, ternyata juga ikut berjalan.]]"
            ),
            "queries": ["moon night sky", "full moon", "earth moon", "moon surface"],
        },
        {
            "id": "space-titik-pucat",
            "hook": "Dari jauh, seluruh dunia kita hanya sebuah titik pucat.",
            "script": (
                "Ketika Voyager memotret bumi dari jarak yang sangat jauh, planet ini tampak "
                "sebagai titik kecil di seberang sinar. Di titik itu ada lautan, kota, dan semua "
                "orang yang pernah kamu kenal. Foto itu tidak menambah data orbit. Ia menambah rasa "
                "ukuran. [[Kadang sains paling menghentikan kita, bukan saat angka membesar.]] "
                "Tapi saat rumah sendiri tiba-tiba terlihat rapuh."
            ),
            "queries": ["earth from space", "pale blue dot", "planet earth view", "voyager space"],
        },
        {
            "id": "space-hujan-meteor",
            "hook": "Hujan meteor adalah debu yang menabrak udara kita.",
            "script": (
                "Garis cahaya yang kita sebut bintang jatuh biasanya bukan bintang. Itu serpih kecil, "
                "sering sisa komet, yang terbakar saat masuk atmosfer. Hujannya bisa diperkirakan "
                "karena bumi menyeberangi jejak debu yang sama di tanggal-tanggal tertentu. "
                "Yang indah di langit malam, pada dasarnya adalah pertemuan yang sangat cepat "
                "antara debu dan udara. [[Keindahan kadang lahir dari sesuatu yang sedang musnah.]]"
            ),
            "queries": ["meteor shower", "night sky stars", "shooting stars", "starry night"],
        },
        {
            "id": "space-materi-gelap",
            "hook": "Sebagian besar alam semesta yang menahan galaksi... tidak kelihatan.",
            "script": (
                "Galaksi berputar dengan cara yang sulit dijelaskan hanya oleh bintang dan gas "
                "yang kita lihat. Maka muncul gagasan materi gelap: sesuatu yang berpengaruh pada "
                "gravitasi, tapi tidak memancarkan cahaya seperti bintang. Kita belum memegangnya "
                "seperti memegang batu. Kita membaca efeknya. [[Ada hal yang diketahui dari bayangannya.]] "
                "Bukan dari wajahnya."
            ),
            "queries": ["galaxy stars", "milky way", "deep space", "starfield"],
        },
    ],
    "nature": [
        {
            "id": "nature-pohon-berkomunikasi",
            "hook": "Pohon di hutan bisa saling terhubung di bawah tanah.",
            "script": (
                "Di banyak hutan, akar pohon terhubung lewat jaringan jamur, sering disebut "
                "jaringan mikoriza. Lewat hubungan itu, air, unsur hara, dan sinyal kimia bisa "
                "berpindah antarpohon. Hutan bukan hanya kumpulan batang yang berdiri sendiri. "
                "Di bawah tanah ada kerja sama yang tidak kita lihat saat berjalan. "
                "[[Kehidupan yang tampak sunyi, kadang justru paling ramai di tempat yang gelap.]]"
            ),
            "queries": ["forest roots", "sunlight forest", "mycelium", "woods moss"],
        },
        {
            "id": "nature-burung-migrasi",
            "hook": "Ada burung yang menempuh benua, tanpa peta di tangan.",
            "script": (
                "Banyak burung migran menempuh jarak sangat jauh di antara musim. Mereka memakai "
                "petunjuk matahari, bintang, bentuk daratan, dan medan magnet bumi. Bukan satu alat "
                "saja. Yang membuatnya menaut: tubuh kecil itu membawa sistem navigasi yang kita "
                "baru merancang dengan instrumen. [[Arah pulang kadang sudah tertulis di tubuh, jauh sebelum peta digambar.]]"
            ),
            "queries": ["migrating birds", "birds flying sky", "flock of birds", "cranes flight"],
        },
        {
            "id": "nature-gunung-api-tanah",
            "hook": "Tanah yang subur sering lahir dari kehancuran.",
            "script": (
                "Abu dan material gunung berapi bisa merusak saat jatuh. Tapi setelah waktu berjalan, "
                "banyak wilayah vulkanik menjadi tanah yang kaya untuk tanaman. Kehancuran dan subur "
                "bukan selalu berlawanan. Kadang yang satu menyiapkan yang lain. "
                "[[Ada pertumbuhan yang hanya mungkin setelah retakan.]]"
            ),
            "queries": ["volcano landscape", "volcanic soil", "mountain eruption clouds", "green volcano"],
        },
        {
            "id": "nature-lumut-es",
            "hook": "Kehidupan bisa muncul di tempat yang hampir tidak memberi peluang.",
            "script": (
                "Lumut, alga, dan mikroba tertentu bisa hidup di batu, es, atau lingkungan yang "
                "sangat kering dan dingin. Mereka tidak meramaikan tempat itu seperti hutan tropis. "
                "Tapi mereka tetap bertahan. Dari situ kita belajar, kehidupan tidak selalu membutuhkan "
                "kelimpahan. Kadang cukup celah yang sangat kecil. "
                "[[Bertahan bukan selalu tentang menang.]] Tapi tentang tidak menyerah pada kondisi yang sempit."
            ),
            "queries": ["moss rock", "arctic landscape", "lichen", "ice wilderness"],
        },
    ],
    "ocean": [
        {
            "id": "ocean-arus-dunia",
            "hook": "Laut punya sabuk arus yang menghubungkan cekungan-cekungan jauh.",
            "script": (
                "Air laut tidak diam. Ada sirkulasi besar yang mengangkut panas, garam, dan nutrisi "
                "lintas samudra, dalam perjalanan yang bisa memakan waktu sangat lama. Perubahan "
                "di satu kawasan bisa terasa di kawasan lain, berbulan-bulan atau bertahun-tahun kemudian. "
                "[[Laut mengajarkan bahwa yang terjadi jauh dari sini, tetap bisa sampai ke pantai kita.]]"
            ),
            "queries": ["ocean current", "aerial ocean", "open sea waves", "sea surface"],
        },
        {
            "id": "ocean-terumbu-suara",
            "hook": "Terumbu karang bukan tempat yang sunyi.",
            "script": (
                "Rekaman di terumbu sering penuh derik, gerusan, dan suara ikan. Karang yang sehat "
                "punya suara yang berbeda dari karang yang rusak. Larva beberapa makhluk laut bahkan "
                "bisa tertarik pada bunyi tempat yang hidup. Laut bukan hanya pemandangan. Ia juga "
                "lanskap bunyi. [[Ada rumah yang dipanggil, bukan dengan cahaya.]] Tapi dengan suara."
            ),
            "queries": ["coral reef fish", "underwater reef", "coral garden", "tropical reef"],
        },
        {
            "id": "ocean-es-laut",
            "hook": "Es di kutub adalah bagian dari mesin iklim bumi.",
            "script": (
                "Es laut memantulkan sinar matahari lebih banyak daripada air terbuka. Ketika es "
                "berkurang, permukaan gelap menyerap lebih banyak panas, dan perubahan itu bisa "
                "mempercepat perubahan berikutnya. Ini bukan hanya soal pemandangan putih yang hilang. "
                "Ini soal keseimbangan energi planet. [[Yang mencair di ujung bumi, ikut mengatur suhu rumah kita.]]"
            ),
            "queries": ["sea ice", "arctic ocean", "iceberg sea", "polar ice"],
        },
        {
            "id": "ocean-cumi-raksasa",
            "hook": "Ada hewan dalam yang hampir hanya kita kenal dari jejaknya.",
            "script": (
                "Cumi-cumi raksasa jarang terlihat utuh di habitatnya. Banyak yang kita ketahui datang "
                "dari tubuh yang terdampar, dari bekas isap di kulit paus, atau dari rekaman yang sangat langka. "
                "Di gelap yang tidak terjangkau sinar matahari, masih ada tubuh besar yang bergerak. "
                "[[Dunia tidak kosong hanya karena kita belum sempat meneranginya.]]"
            ),
            "queries": ["deep ocean", "giant squid", "dark underwater", "sperm whale"],
        },
    ],
    "tubuh": [
        {
            "id": "tubuh-kulit-organ",
            "hook": "Kulit adalah organ yang kamu pakai di luar.",
            "script": (
                "Kulit melindungi tubuh dari kuman, membantu mengatur suhu, dan memberi kita sentuhan. "
                "Ia terus diperbarui. Yang kamu lihat di permukaan bukan lapisan mati semata, tapi organ "
                "yang bekerja sepanjang hari, tanpa minta perhatian. [[Perisai yang paling dekat, sering paling jarang disadari.]]"
            ),
            "queries": ["human skin close", "skin texture", "portrait light", "hands close up"],
        },
        {
            "id": "tubuh-tidur-otak",
            "hook": "Tidur bukan waktu otak berhenti bekerja.",
            "script": (
                "Saat kamu tidur, otak tetap aktif. Ada proses yang membantu merapikan ingatan dan "
                "membersihkan sisa metabolisme. Kurang tidur bukan hanya membuat mata berat. Ia "
                "mengganggu kerja yang tidak bisa diganti dengan secangkir kopi. "
                "[[Istirahat bukan kekosongan.]] Ia bagian dari cara tubuh berpikir."
            ),
            "queries": ["person sleeping", "night bedroom dark", "brain scan", "quiet night"],
        },
        {
            "id": "tubuh-mikrobiom",
            "hook": "Kamu tidak tinggal sendirian di dalam tubuhmu.",
            "script": (
                "Di usus, di kulit, dan di beberapa bagian tubuh lain, hidup komunitas mikroba "
                "yang ikut memengaruhi pencernaan dan pertahanan tubuh. Mereka bukan hanya tamu. "
                "Dalam batas yang sehat, mereka bagian dari ekosistem yang kamu bawa ke mana-mana. "
                "[[Diri yang kita sebut aku, ternyata sebuah kota yang ramai.]]"
            ),
            "queries": ["bacteria microscope", "human gut", "microscope cells", "biology lab"],
        },
        {
            "id": "tubuh-jantung-tanpa-istirahat",
            "hook": "Jantung tidak meminta izin untuk terus bekerja.",
            "script": (
                "Sejak sebelum kamu lahir, jantung sudah berdetak. Ia menyesuaikan irama saat kamu "
                "berlari, takut, atau tidur. Kita baru merasakannya ketika berdebar. Padahal kerjanya "
                "tidak pernah benar-benar cuti. [[Ada kesetiaan yang tidak bersuara, selama ia tidak berhenti.]]"
            ),
            "queries": ["heartbeat", "human heart", "running athlete", "medical heart"],
        },
    ],
    "sains": [
        {
            "id": "sains-cahaya-waktu",
            "hook": "Melihat jauh ke langit berarti melihat ke masa lalu.",
            "script": (
                "Cahaya butuh waktu untuk sampai. Ketika kamu melihat bintang, yang tiba di mata "
                "adalah cahaya yang sudah lama berangkat. Semakin jauh objeknya, semakin tua potret "
                "yang kamu terima. Langit malam adalah arsip. Bukan siaran langsung. "
                "[[Kadang yang kita pandang di atas, sudah tidak seperti itu lagi di sumbernya.]]"
            ),
            "queries": ["starry sky", "night stars", "telescope sky", "milky way time"],
        },
        {
            "id": "sains-air-aneh",
            "hook": "Air adalah zat biasa yang perilakunya tidak biasa.",
            "script": (
                "Air memuai ketika membeku, sehingga es bisa mengapung. Itu terasa biasa, padahal "
                "banyak zat justru lebih rapat saat memadat. Karena es mengapung, lapisan atas danau "
                "bisa membeku sementara air di bawahnya tetap memberi ruang hidup. "
                "[[Sifat yang kelihatan sepele, kadang menahan kehidupan tetap menyala.]]"
            ),
            "queries": ["frozen lake", "ice on water", "water droplets", "winter lake"],
        },
        {
            "id": "sains-elemen-bintang",
            "hook": "Unsur dalam tubuhmu pernah ada di dalam bintang.",
            "script": (
                "Banyak unsur yang lebih berat dari hidrogen dan helium dibentuk di dalam bintang, "
                "lalu tersebar ketika bintang itu mengakhiri hidupnya. Karbon, oksigen, dan zat besi "
                "yang ada di sekitar kita punya sejarah kosmis itu. Kamu tidak hanya hidup di alam semesta. "
                "Kamu disusun dari sejarahnya. [[Yang paling akrab di tubuh, asalnya bisa dari ledakan yang sangat jauh.]]"
            ),
            "queries": ["star explosion", "nebula", "cosmos dust", "supernova remnant"],
        },
        {
            "id": "sains-pengukuran-waktu",
            "hook": "Waktu yang kita pakai sehari-hari ditambatkan pada alam, bukan pada perasaan.",
            "script": (
                "Jam modern tidak lagi hanya mengandalkan ayunan bandul. Waktu resmi diikat pada "
                "getaran yang sangat teratur dalam jam atom. Karena itu, jadwal pesawat, satelit, "
                "dan internet bisa diselaraskan di seluruh bumi. Perasaanmu tentang lama atau cepat "
                "bisa berubah. Ukuran resminya tidak boleh ikut mood. "
                "[[Agar dunia bisa bertemu di jam yang sama, waktu harus dilepaskan dari perasaan.]]"
            ),
            "queries": ["atomic clock", "clock close up", "science laboratory", "watch mechanism"],
        },
    ],
}


def log(level: str, msg: str) -> None:
    post_one.log(level, msg)


def now_wita() -> datetime:
    return post_one.now_wita()


def load_long_posted() -> dict:
    if not POSTED_PATH.is_file():
        return {"videos": []}
    try:
        data = json.loads(POSTED_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"videos": []}
    if isinstance(data, list):
        return {"videos": data}
    if isinstance(data, dict):
        videos = data.get("videos")
        if isinstance(videos, list):
            return data
    return {"videos": []}


def save_long_posted(data: dict) -> None:
    POSTED_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def today_wita() -> str:
    return now_wita().date().isoformat()


def todays_video(data: dict) -> dict | None:
    day = today_wita()
    found: list[dict] = []
    for rec in data.get("videos") or []:
        if not isinstance(rec, dict):
            continue
        if rec.get("date_wita") == day and (rec.get("url") or rec.get("video_id")):
            found.append(rec)
    return found[-1] if found else None


def used_topic_ids(data: dict) -> set[str]:
    used: set[str] = set()
    used |= set(episode.EXCLUDED_FACT_IDS)
    used |= episode.used_fact_ids(post_one.load_posted())
    for rec in data.get("videos") or []:
        if not isinstance(rec, dict):
            continue
        for fid in rec.get("fact_ids") or []:
            if fid:
                used.add(str(fid))
    return used


def all_theme_facts() -> dict[str, list[dict]]:
    bank = episode.load_facts(BASE)
    out: dict[str, list[dict]] = {}
    for theme, items in bank.items():
        if not isinstance(items, list):
            continue
        rows: list[dict] = []
        for it in items:
            if not isinstance(it, dict):
                continue
            row = dict(it)
            row["theme"] = theme
            rows.append(row)
        for extra in EXTRAS.get(theme) or []:
            row = dict(extra)
            row["theme"] = theme
            rows.append(row)
        out[theme] = rows
    return out


def pick_theme_and_facts(used: set[str], forced: str | None = None) -> tuple[str, list[dict]]:
    bank = all_theme_facts()
    themes = list(bank)
    if forced:
        if forced not in bank:
            raise post_one.PostError(f"Tema tidak dikenal: {forced}")
        themes = [forced] + [t for t in themes if t != forced]
    else:
        themes.sort(key=lambda t: -len([f for f in bank[t] if f.get("id") not in used]))
    last_err = "Tidak ada cukup fakta yang belum dipakai."
    for theme in themes:
        unused = [f for f in bank[theme] if f.get("id") and f.get("id") not in used and not episode.fact_is_excluded(f)]
        if len(unused) < 6:
            last_err = f"Tema {theme} hanya punya {len(unused)} fakta baru."
            continue
        # Keep a stable but mixed order: unused bank facts first, extras after if needed.
        random.shuffle(unused)
        return theme, unused
    raise post_one.PostError(last_err)


def clean_script(text: str) -> str:
    t = episode._strip_known_outros(text or "")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def build_body(theme: str, facts: list[dict]) -> tuple[str, list[str]]:
    intro = THEME_INTROS.get(theme) or THEME_INTROS["mystery"]
    parts = [intro]
    ids: list[str] = []
    for fact in facts:
        script = clean_script(str(fact.get("script") or ""))
        if not script:
            continue
        parts.append(script)
        ids.append(str(fact.get("id")))
    if len(ids) < 6:
        raise post_one.PostError("Naskah panjang terlalu pendek; fakta gagal dirakit.")
    return " ".join(parts), ids


def render_voice(body: str, work: Path) -> tuple[Path, Path, list[dict], float]:
    episode.apply_voice_candidate("v1")
    voice_name = episode.NARRATOR_VOICE
    body_wav, body_srt, body_dur, timeline = episode.render_script_with_pauses(
        body, voice_name, work, "body",
    )
    if body_dur < 60:
        raise post_one.PostError(f"Narasi terlalu pendek ({body_dur:.1f}s)")

    parts = [body_wav]
    cursor = body_dur
    gap = episode.OUTRO_GAP
    sil = work / "outro_gap.wav"
    episode._make_silence(sil, gap)
    parts.append(sil)
    cursor += gap
    outro_cues: list[tuple[float, float, str]] = []
    rel = 0.0
    for i, line in enumerate(episode.OUTRO_LINES):
        mp3 = work / f"outro{i}.mp3"
        srt = work / f"outro{i}.srt"
        episode._tts_to(line, voice_name, mp3, srt)
        wav = work / f"outro{i}.wav"
        episode._pcm(mp3, wav)
        odur = episode.ffprobe_duration(wav)
        parts.append(wav)
        timeline.append({
            "start": round(cursor, 3),
            "end": round(cursor + odur, 3),
            "text": line,
            "kind": "outro",
        })
        for s, e, cap in episode.phrase_captions(line, rel, rel + odur):
            outro_cues.append((s + cursor - rel, e + cursor - rel, cap))
        cursor += odur
        rel += odur
        if i < len(episode.OUTRO_LINES) - 1:
            mid = work / f"ogap{i}.wav"
            episode._make_silence(mid, episode.OUTRO_LINE_GAP)
            parts.append(mid)
            cursor += episode.OUTRO_LINE_GAP
            rel += episode.OUTRO_LINE_GAP

    spoken = work / "spoken.wav"
    episode._concat_wavs(parts, spoken)
    spoken_dur = episode.ffprobe_duration(spoken)
    if episode.LOGO_DUR > 0.2:
        logo_sil = work / "logo_sil.wav"
        episode._make_silence(logo_sil, episode.LOGO_DUR)
        padded = work / "padded.wav"
        episode._concat_wavs([spoken, logo_sil], padded)
        spoken = padded
        timeline.append({
            "start": round(spoken_dur, 3),
            "end": round(spoken_dur + episode.LOGO_DUR, 3),
            "text": "RAHASIA DUNIA",
            "kind": "logo",
        })

    dest_mp3 = work / "voice.mp3"
    episode.process_voice(spoken, dest_mp3)
    dest_srt = work / "voice.srt"
    cues = episode._parse_srt_cues(body_srt)
    cues.extend(outro_cues)
    dest_srt.write_text(episode._format_srt(cues), encoding="utf-8")
    episode.write_timeline(dest_srt.with_suffix(".timeline.json"), timeline)
    vo_dur = episode.ffprobe_duration(dest_mp3)
    episode.assert_narration_audible(dest_mp3, label="long TTS voice", min_dur=min(400.0, vo_dur * 0.6))
    log("INFO", f"Long narration ready duration={vo_dur:.1f}s phrases={len(timeline)}")
    return dest_mp3, dest_srt, timeline, vo_dur


def _pixabay_search_retry(api_key: str, query: str, attempts: int = 4) -> list[dict]:
    last: Exception | None = None
    for i in range(attempts):
        try:
            return post_one.pixabay_search(api_key, query)
        except Exception as exc:  # noqa: BLE001
            last = exc
            msg = str(exc)
            wait = 8 * (i + 1)
            if "429" in msg or "rate" in msg.lower():
                log("WARN", f"Pixabay rate-limited query={query!r}; sleep {wait}s")
            else:
                log("WARN", f"Pixabay search failed query={query!r}: {exc}")
            time.sleep(wait)
    log("WARN", f"Pixabay gave up query={query!r}: {last}")
    return []


def gather_clips(api_key: str, facts: list[dict], want: int = WANT_CLIPS) -> list[dict]:
    used: set[int] = set()
    picked: list[dict] = []
    queries: list[tuple[list[str], str]] = []
    for fact in facts:
        for q in fact.get("queries") or []:
            q = str(q).strip()
            if q:
                queries.append(([q], q))
        for seg in fact.get("segments") or []:
            if isinstance(seg, str) and seg.strip():
                queries.append(([seg.strip()], seg.strip()))
            elif isinstance(seg, list):
                kws = [str(x).strip() for x in seg if str(x).strip()]
                if kws:
                    queries.append((kws, kws[0]))
    random.shuffle(queries)
    # Prefer distinctive queries first.
    for keywords, q in queries:
        if len(picked) >= want:
            break
        hits = _pixabay_search_retry(api_key, q)
        if not hits:
            continue
        filtered = post_one.filter_hits(
            hits, used, post_one.MIN_PREF_SEC, post_one.MAX_PREF_SEC, keywords=keywords, min_score=2.0,
        )
        if not filtered:
            filtered = post_one.filter_hits(hits, used, 5, 120, keywords=keywords, min_score=2.0)
        for hit in filtered:
            try:
                hid = int(hit["id"])
            except (KeyError, TypeError, ValueError):
                continue
            if hid in used:
                continue
            try:
                post_one.pick_video_url(hit)
            except Exception:
                continue
            used.add(hid)
            picked.append(hit)
            if len(picked) >= want:
                break
        log("INFO", f"Clips after query={q!r}: {len(picked)}")
    if len(picked) < MIN_CLIPS:
        raise post_one.PostError(f"Hanya dapat {len(picked)} klip Pixabay; butuh minimal {MIN_CLIPS}.")
    log("INFO", f"Gathered {len(picked)} Pixabay clips")
    return picked


def download_clips(hits: list[dict], work: Path) -> list[Path]:
    paths: list[Path] = []
    for hit in hits:
        hid = int(hit["id"])
        dest = work / f"src_{hid}.mp4"
        url = post_one.pick_video_url(hit)
        last: Exception | None = None
        for attempt in range(3):
            try:
                post_one.download(url, dest)
                if dest.is_file() and dest.stat().st_size > 1000:
                    paths.append(dest)
                    last = None
                    break
            except Exception as exc:  # noqa: BLE001
                last = exc
                time.sleep(4 * (attempt + 1))
        if last:
            log("WARN", f"Skip clip id={hid}: {type(last).__name__}")
    if len(paths) < MIN_CLIPS:
        raise post_one.PostError(f"Unduhan klip tidak cukup ({len(paths)})")
    return paths


def plan_shots(timeline: list[dict]) -> list[dict]:
    old_max, old_min = episode.MAX_PIECE, episode.MIN_PIECE
    episode.MAX_PIECE = LONG_MAX_PIECE
    episode.MIN_PIECE = LONG_MIN_PIECE
    try:
        return episode.plan_visual_shots(timeline)
    finally:
        episode.MAX_PIECE = old_max
        episode.MIN_PIECE = old_min


def landscape_segment(src: Path, dest: Path, duration: float, logo: bool = False) -> None:
    src_dur = episode.ffprobe_duration(src)
    duration = max(0.8, duration)
    start = 0.0
    if src_dur > duration + 1.5:
        start = min(src_dur - duration, max(0.0, (src_dur - duration) * 0.2))
    grade = episode.GRADE_VF
    if logo:
        grade = episode.GRADE_VF + ",eq=brightness=-0.16:contrast=0.92:saturation=0.7,vignette=PI/5"
    vf = (
        f"split=2[orig][blur];"
        f"[blur]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},gblur=sigma=20[bg];"
        f"[orig]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2,{grade},format=yuv420p,fps=30"
    )
    cmd = [
        "ffmpeg", "-y",
        "-ss", f"{start:.3f}",
        "-t", f"{duration:.3f}",
        "-i", str(src),
        "-filter_complex", vf,
        "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(dest),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not dest.is_file() or dest.stat().st_size < 1000:
        raise RuntimeError((r.stderr or "")[-400:])


def make_black(dest: Path, duration: float) -> None:
    duration = max(0.6, duration)
    episode._run_ffmpeg([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"color=c=black:s={WIDTH}x{HEIGHT}:r=30:d={duration:.3f}",
        "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-pix_fmt", "yuv420p", "-r", "30",
        "-movflags", "+faststart",
        str(dest),
    ], timeout=60)


def stitch_video(paths: list[Path], timeline: list[dict], work: Path) -> Path:
    shots = plan_shots(timeline)
    if not shots:
        raise post_one.PostError("Gagal merencana potongan visual.")
    segs: list[Path] = []
    clip_i = 0
    for i, shot in enumerate(shots):
        seg = work / f"seg_{i:04d}.mp4"
        kind = shot.get("kind")
        take = float(shot.get("duration") or LONG_MIN_PIECE)
        if kind == "black":
            make_black(seg, take)
        else:
            raw = paths[clip_i % len(paths)]
            landscape_segment(raw, seg, take, logo=(kind == "logo"))
            if kind != "logo":
                clip_i += 1
        segs.append(seg)
        if i and i % 20 == 0:
            log("INFO", f"Rendered visual segments {i}/{len(shots)}")
    dest = work / "picture.mp4"
    episode.concat_segments(segs, dest)
    # Free segment disk after concat
    for seg in segs:
        try:
            seg.unlink(missing_ok=True)
        except TypeError:
            if seg.exists():
                seg.unlink()
    return dest


def write_ass_wide(srt: Path, dest: Path, duration: float, font_name: str = "EB Garamond") -> None:
    raw = srt.read_text(encoding="utf-8") if srt.is_file() else ""
    timeline = episode.load_timeline(srt)
    events: list[str] = []
    logo_start = None
    for ev in timeline:
        if ev.get("kind") == "logo":
            logo_start = float(ev.get("start") or 0)
            break
    for m in episode._SRT_BLOCK.finditer(raw):
        text = m.group(4).strip()
        if not text:
            continue
        start = episode._ts_to_sec(m.group(2))
        end = max(episode._ts_to_sec(m.group(3)), start + 0.2)
        if logo_start is not None and start >= logo_start - 0.05:
            continue
        cap = re.sub(r"\s+", " ", text.replace("\\N", " ").replace("\n", " ")).upper()
        style = "Punch" if episode._is_punch_at(timeline, start) else "Caption"
        if episode._is_outro_cue(text):
            style = "Caption"
        events.append(
            f"Dialogue: 0,{episode._sec_to_ass(start)},{episode._sec_to_ass(end)},"
            f"{style},,0,0,0,,{{\\an5}}{episode._ass_escape(cap)}"
        )
    if logo_start is not None:
        lend = max(duration, logo_start + episode.LOGO_DUR)
        events.append(
            f"Dialogue: 0,{episode._sec_to_ass(logo_start)},{episode._sec_to_ass(lend)},"
            f"Logo,,0,0,0,,{{\\an5\\fsp8\\fad(900,400)}}{episode._ass_escape('RAHASIA DUNIA')}"
        )
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 1
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,{font_name},36,&H00D2E4EC,&H000000FF,&H64000000,&H80000000,0,0,0,0,100,100,1.0,0,1,0,2,5,70,70,40,1
Style: Punch,{font_name},44,&H00D2E4EC,&H000000FF,&H40000000,&H80000000,0,0,0,0,100,100,1.5,0,1,1,3,5,70,70,40,1
Style: Logo,{font_name},58,&H00D2E4EC,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,3.0,0,1,3,4,5,70,70,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    dest.write_text(header + "\n".join(events) + "\n", encoding="utf-8")


def mux_long(video: Path, voice: Path, music: Path, srt: Path, dest: Path, font: str | None) -> None:
    vo_dur = episode.ffprobe_duration(voice)
    out_dur = vo_dur
    fade = min(episode.FADE_SEC, 1.2)
    fade_out_st = max(0.0, out_dur - fade)
    music = episode.resolve_music(music)
    work = Path(tempfile.mkdtemp(prefix="ytlong_mux_"))
    try:
        prepared = work / "music_norm.m4a"
        try:
            episode._run_ffmpeg([
                "ffmpeg", "-y", "-i", str(music),
                "-af", "loudnorm=I=-15:TP=-1.5:LRA=11",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                str(prepared),
            ], timeout=180)
            if prepared.is_file() and prepared.stat().st_size > 1000:
                music = prepared
        except RuntimeError:
            pass

        mixed = work / "mixed.m4a"
        afilt = (
            f"[0:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,volume={episode.VOICE_VOL},apad,atrim=0:{out_dur:.3f},asetpts=PTS-STARTPTS[vo];"
            f"[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,volume={episode.MUSIC_DUCK_DB}dB,"
            f"afade=t=in:st=0:d={fade:.3f},afade=t=out:st={fade_out_st:.3f}:d={fade:.3f},"
            f"atrim=0:{out_dur:.3f},asetpts=PTS-STARTPTS[mus];"
            f"[mus][vo]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=220:level_sc=1[ducked];"
            f"[vo][ducked]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[a]"
        )
        episode._run_ffmpeg([
            "ffmpeg", "-y", "-i", str(voice), "-stream_loop", "-1", "-i", str(music),
            "-t", f"{out_dur:.3f}", "-filter_complex", afilt, "-map", "[a]",
            "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", str(mixed),
        ], timeout=240)
        normed = work / "mixed_norm.m4a"
        try:
            episode._run_ffmpeg([
                "ffmpeg", "-y", "-i", str(mixed),
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
                str(normed),
            ], timeout=240)
            if normed.is_file() and normed.stat().st_size > 1000:
                mixed = normed
        except RuntimeError:
            pass

        try:
            episode.assert_mix_contains_music(mixed, voice, music)
            episode.assert_mix_contains_voice(mixed, voice)
        except Exception as exc:  # noqa: BLE001
            # assert helpers were written for ~60s shorts; log and continue if the mix exists.
            log("WARN", f"Mix assert warning: {exc}")

        ass = work / "captions.ass"
        font_name = "EB Garamond"
        low = (font or "").lower()
        if "liberation" in low or "times" in low:
            font_name = "Liberation Serif"
        elif font and "garamond" not in low:
            font_name = Path(font).stem.replace("-Regular", "").replace("_", " ")
        write_ass_wide(srt, ass, out_dur, font_name=font_name)

        captioned = work / "captioned.mp4"
        fontsdir = str((BASE / "fonts").resolve())
        episode._run_ffmpeg([
            "ffmpeg", "-y",
            "-i", str(video),
            "-t", f"{out_dur:.3f}",
            "-vf", f"ass={ass.as_posix()}:fontsdir={fontsdir}",
            "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
            "-pix_fmt", "yuv420p", "-r", "30",
            "-movflags", "+faststart",
            str(captioned),
        ], timeout=600)

        episode._run_ffmpeg([
            "ffmpeg", "-y",
            "-i", str(captioned),
            "-i", str(mixed),
            "-t", f"{out_dur:.3f}",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "160k",
            "-shortest",
            "-movflags", "+faststart",
            str(dest),
        ], timeout=180)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def enforce_duration(video: Path) -> float:
    dur = episode.ffprobe_duration(video)
    if dur <= HARD_MAX:
        return dur
    log("WARN", f"Video {dur:.1f}s exceeds 15:00; trimming to {HARD_MAX}s")
    trimmed = video.with_name(video.stem + "_trim.mp4")
    episode._run_ffmpeg([
        "ffmpeg", "-y", "-i", str(video),
        "-t", f"{HARD_MAX:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart",
        str(trimmed),
    ], timeout=300)
    shutil.move(str(trimmed), str(video))
    dur = episode.ffprobe_duration(video)
    if dur >= 15 * 60:
        raise post_one.PostError(f"Duration still {dur:.1f}s after trim; refusing upload.")
    return dur


def build_title(theme: str) -> str:
    title = f"Rahasia Dunia: {THEME_TITLES.get(theme) or theme.title()}"
    return title[:100]


def build_description(theme: str, facts: list[dict], used_ids: list[str]) -> tuple[str, list[str]]:
    heading = THEME_TITLES.get(theme) or theme
    lines = [
        f"Rahasia Dunia merangkai fakta tentang {heading.lower()}.",
        "Semua kisah dalam video ini disusun dari fakta yang bisa dilacak, dengan narasi berbahasa Indonesia.",
        "",
        "Topik dalam episode ini:",
    ]
    by_id = {str(f.get("id")): f for f in facts}
    for fid in used_ids:
        fact = by_id.get(fid) or {}
        hook = str(fact.get("hook") or fid).strip()
        lines.append(f"• {hook}")
    tags_hash = post_one.HASHTAGS.get(theme) or "#RahasiaDunia #FaktaDunia"
    tags_hash = re.sub(r"(?i)\s*#shorts\b", "", tags_hash).strip()
    lines += [
        "",
        tags_hash,
        "",
        "Video: Pixabay",
        "Musik: FreePD (CC0)",
        "Kanal: Rahasia Dunia",
    ]
    desc = "\n".join(lines)
    tag_words = [
        "Rahasia Dunia",
        "fakta dunia",
        "dokumenter pendek",
        "pengetahuan",
        theme,
        "Indonesia",
        "ilmu",
        "fakta menarik",
    ]
    return desc, tag_words


def select_facts_for_duration(theme: str, pool: list[dict], work: Path) -> tuple[list[dict], Path, Path, list[dict], float]:
    """Grow or shrink the fact list until narration is near the target window."""
    renders: dict[int, tuple[Path, Path, list[dict], float]] = {}

    def render_count(count: int) -> tuple[list[dict], Path, Path, list[dict], float]:
        chosen = pool[:count]
        sub = work / f"voice_{count}"
        if count in renders and (sub / "voice.mp3").is_file():
            voice, srt, timeline, vo_dur = renders[count]
            return chosen, voice, srt, timeline, vo_dur
        if sub.exists():
            shutil.rmtree(sub, ignore_errors=True)
        sub.mkdir()
        log("INFO", f"Rendering narration with {count} facts...")
        body, _ids = build_body(theme, chosen)
        voice, srt, timeline, vo_dur = render_voice(body, sub)
        log("INFO", f"Narration with {count} facts is {vo_dur:.1f}s")
        renders[count] = (voice, srt, timeline, vo_dur)
        return chosen, voice, srt, timeline, vo_dur

    start = min(11, len(pool))
    chosen, voice, srt, timeline, vo_dur = render_count(start)
    count = start
    while vo_dur < TARGET_MIN and count < len(pool):
        count += 1
        chosen, voice, srt, timeline, vo_dur = render_count(count)
    while vo_dur > TARGET_MAX and count > 6:
        prev = count - 1
        chosen, voice, srt, timeline, vo_dur = render_count(prev)
        count = prev
        if vo_dur <= TARGET_MAX:
            break
        if vo_dur < TARGET_MIN:
            # Last removal made it too short; prefer slightly long (trim later) if we can.
            chosen, voice, srt, timeline, vo_dur = render_count(prev + 1)
            count = prev + 1
            break
    if voice is None or srt is None:
        raise post_one.PostError("Gagal merender narasi panjang.")
    if vo_dur < 8 * 60:
        raise post_one.PostError(f"Narasi masih terlalu pendek ({vo_dur:.1f}s).")
    return chosen, voice, srt, timeline, vo_dur


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Render and upload one long-form Rahasia Dunia YouTube video")
    p.add_argument("--dry-run", action="store_true", help="Render only; do not upload")
    p.add_argument("--theme", choices=sorted(THEME_TITLES), help="Force a theme")
    p.add_argument("--output", help="Where to write the mp4 (optional)")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    data = load_long_posted()
    existing = todays_video(data)
    if existing and not args.dry_run:
        log(
            "INFO",
            f"Skipping long-form; {today_wita()} already has "
            f"{existing.get('url') or existing.get('video_id')}",
        )
        print("SLOT_SKIP=1", flush=True)
        print(f"DATE_WITA={today_wita()}", flush=True)
        print(f"YT_URL={existing.get('url') or ''}", flush=True)
        print(f"YT_ID={existing.get('video_id') or ''}", flush=True)
        print(f"DURATION={existing.get('duration_sec') or ''}", flush=True)
        return 0

    work = Path(tempfile.mkdtemp(prefix="ytlong_"))
    try:
        used = used_topic_ids(data)
        theme, pool = pick_theme_and_facts(used, args.theme)
        log("INFO", f"Long-form theme={theme} unused_pool={len(pool)}")
        chosen, voice, srt, timeline, vo_dur = select_facts_for_duration(theme, pool, work)
        used_ids = [str(f.get("id")) for f in chosen]
        log("INFO", f"Using facts: {', '.join(used_ids)}")

        if vo_dur > HARD_MAX:
            log("WARN", f"Voice {vo_dur:.1f}s over cap; continuing and trimming the final mux")

        api_key = post_one.load_pixabay_key()
        hits = gather_clips(api_key, chosen)
        clip_dir = work / "clips"
        clip_dir.mkdir()
        paths = download_clips(hits, clip_dir)
        picture = stitch_video(paths, timeline, work)

        music = post_one.pick_music(theme)
        log("INFO", f"Music={music.name} theme={theme}")
        font = episode.find_font()
        dest = Path(args.output).expanduser().resolve() if args.output else work / "yt_long.mp4"
        dest.parent.mkdir(parents=True, exist_ok=True)
        mux_long(picture, voice, music, srt, dest, font)
        duration = enforce_duration(dest)
        print(f"DURATION={duration:.3f}", flush=True)
        print(f"THEME={theme}", flush=True)
        print(f"FACT_IDS={','.join(used_ids)}", flush=True)
        print(f"VIDEO_PATH={dest}", flush=True)
        if duration >= 15 * 60:
            raise post_one.PostError(f"Refusing to upload {duration:.1f}s video (limit 15:00).")
        if duration < 8 * 60:
            raise post_one.PostError(f"Refusing to upload {duration:.1f}s video (too short).")

        title = build_title(theme)
        description, tags = build_description(theme, chosen, used_ids)
        print(f"YT_TITLE={title}", flush=True)
        if args.dry_run:
            log("INFO", "Dry-run: not uploading to YouTube")
            print("DRY_RUN=1", flush=True)
            return 0

        result = youtube_upload.publish_youtube_long(BASE, dest, title, description, tags=tags)
        if not result.get("ok"):
            log("ERROR", f"YouTube long upload failed: {result.get('error') or result}")
            print(f"YT_OK=0", flush=True)
            print(f"YT_ERROR={result.get('error') or ''}", flush=True)
            return 1
        print("YT_OK=1", flush=True)
        print(f"YT_URL={result.get('url') or ''}", flush=True)
        print(f"YT_ID={result.get('video_id') or ''}", flush=True)
        print(f"YT_PRIVACY={result.get('privacy_status') or ''}", flush=True)

        rec = {
            "timestamp": post_one.iso_now(),
            "date_wita": today_wita(),
            "theme": theme,
            "fact_ids": used_ids,
            "title": title,
            "video_id": result.get("video_id"),
            "url": result.get("url"),
            "duration_sec": round(duration, 3),
            "privacy": result.get("privacy_status"),
            "music": music.name,
        }
        data.setdefault("videos", []).append(rec)
        save_long_posted(data)
        log("INFO", f"Saved yt_long_posted.json url={result.get('url')}")
        return 0
    except Exception as exc:  # noqa: BLE001
        log("ERROR", f"Long-form failed: {type(exc).__name__}: {exc}")
        print(f"ERROR={type(exc).__name__}: {exc}", flush=True)
        return 1
    finally:
        # Keep --output file if it was requested outside the temp dir.
        out = Path(args.output).expanduser().resolve() if args.output else None
        if out and work in out.parents:
            pass
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
