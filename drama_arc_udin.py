#!/usr/bin/env python3
"""Hand-written arc 'Udin & Angkot Goyang' (owner request BT-40, 5 episodes x ~5 min = ~25 min story).
Run once to (re)write drama_auto/episodes/ep12..ep16.json (status 'script') and make it the current arc.
Never overwrites an episode that already has voices (status != 'script') unless --force."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
A = ROOT / "drama_auto"
ARC = dict(id="arc_udin", title="Udin & Angkot Goyang", eps=5,
           logline=("Udin, anak Pak Karto yang gemuk, polos dan gampang ketiduran, jadi anak kos baru. Bayu yang suka pamer "
                    "menyogoknya tiga Chocolatos untuk ikut live uji nyali di gedung tua. Mereka diantar Angkot Goyang Mas Suzuki "
                    "yang musiknya mentok, lalu dikejar hantu perempuan seram... yang ternyata mau menunggu Bayu membetulkan live."),
           beats=["Kenalan dengan Udin; Bayu pamer channel tujuh subscriber; Udin ketiduran; Udin mau ikut asal dapat tiga Chocolatos.",
                  "Naik Angkot Goyang Mas Suzuki: salah lagu berkali-kali, lalu musik mentok dan semua teriak-teriak; tiba di gedung tua.",
                  "Bayu dan Udin berdua masuk gedung tua; Udin ketiduran; hantu perempuan seram muncul; kejar-kejaran dimulai.",
                  "Di tengah kejaran HP Bayu mati: 'tunggu dulu, livenya mati'; hantu menunggu; Angkot Goyang lewat di jendela; penonton tembus empat; Udin menarik Bayu kabur.",
                  "Terpojok, ternyata hantu hanya minta jangan berisik dan malah jadi penonton; Mas Suzuki menjemput; Udin dapat tiga Chocolatos. TAMAT."],
           sets=["kos_teras", "gang_kos", "kamar_bayu", "jalan", "angkot_dalam", "gedung_tua"], ghost=False,
           new_cast=["udin", "suzuki", "kunti"])

TAGS = ["bayu vlog", "kartun lucu", "animasi indonesia", "komedi indonesia", "udin", "angkot goyang", "uji nyali", "kos bu darmi"]


MADURA = ["logat Madura: kata pertama pelan memanjang, sisanya cepat nyerocos",
          "logat Madura: cepat di awal, kata terakhir pelan memanjang dan menekan",
          "logat Madura: tempo naik-turun, satu kata dipanjangkan lalu tiba-tiba cepat"]


def L(who, text, emo="talk", gesture="explain", dir="", **kw):
    d = dict(who=who, text=text, emo=emo, gesture=gesture, dir=dir, sfx=kw.pop("sfx", ""), enter=kw.pop("enter", False),
             exit=kw.pop("exit", False))
    d.update(kw)
    return d


def S(set_, cast, lines, time="day", card="", **kw):
    d = dict(set=set_, time=time, card=card, cast=cast, lines=lines)
    d.update(kw)
    return d


def SIL(set_, cast, steps, time="day", card="", mood="fun", **kw):
    d = dict(kind="silent", set=set_, time=time, mood=mood, card=card, cast=cast, steps=steps, lines=[])
    d.update(kw)
    return d


def fx(kind, dur=2.0, wait=True, **kw):
    d = dict(do="fx", kind=kind, dur=dur, wait=wait)
    d.update(kw)
    return d


def music(track, label="", gain=1.0, mode="loop", dur=0.0, wait=False, offset=0.0):
    return dict(do="music", track=track, label=label, gain=gain, mode=mode, dur=dur, wait=wait, offset=offset)


def react(who, emo, dur=1.4, gesture=None, sfx=None):
    d = dict(do="react", who=who, emo=emo, dur=dur)
    if gesture:
        d["gesture"] = gesture
    if sfx:
        d["sfx"] = sfx
    return d


def walk(who, to, dur=2.0, sfx=None):
    d = dict(do="walk", who=who, to=to, dur=dur)
    if sfx:
        d["sfx"] = sfx
    return d


def cap(text, dur=2.4, sfx=None):
    d = dict(do="caption", text=text, dur=dur)
    if sfx:
        d["sfx"] = sfx
    return d


SHOUT = "BERTERIAK keras karena musik angkot sangat kencang"
ZZZ = lambda who, d=2.2: fx("zzz", d, who=who, sfx="snore")  # noqa: E731
HUD = lambda v, subs=None, d=3.0, wait=False: fx("live_hud", d, wait=wait, viewers=v, **({"subs": subs} if subs is not None else {}))  # noqa: E731

# ======================================================================= EP 12
EP12 = dict(
    title="ANAK KOS BARU BERNAMA UDIN",
    yt_title="Anak Kos Baru Ini Selalu Ketiduran Tiap Diajak Ngomong Serius",
    thumb_text="UDIN KETIDURAN LAGI!",
    description=("Taruhan jadi ibu kos selesai seri, dan Kos Darmi kedatangan penghuni baru: Udin, anak Pak Karto dari kampung. "
                 "Badannya bulat, rambutnya mohawk, dan dia selalu ketiduran tiap diajak ngomong serius. Bayu langsung punya ide konten..."),
    tags=TAGS + ["anak kos baru"],
    end_question="KAMU BAKAL IKUT UJI NYALI DEMI COKELAT?",
    recap="TARUHAN JADI IBU KOS BERAKHIR SERI",
    summary=("Taruhan Bayu jadi ibu kos berakhir seri. Udin, anak Pak Karto dari kampung, jadi anak kos baru; dia polos dan selalu "
             "ketiduran saat diajak bicara serius. Bayu mengajaknya ikut live uji nyali di gedung tua dan Udin setuju asal dapat tiga Chocolatos."),
    cliffhanger="Besok malam Bayu dan Udin akan naik angkot ke gedung tua.",
    facts=["Udin anak Pak Karto, anak kos baru di kamar empat.", "Udin selalu ketiduran kalau diajak bicara serius.",
           "Bayu menjanjikan Udin tiga Chocolatos kalau ikut uji nyali.", "Channel Bayu naik dari tujuh ke sembilan subscriber."],
    memory=[dict(who="udin", remembers="Dijanjikan tiga Chocolatos oleh Bayu kalau ikut uji nyali di gedung tua."),
            dict(who="bayu", remembers="Punya partner konten baru, Udin, yang selalu ketiduran."),
            dict(who="karto", remembers="Menitipkan Udin dan berpesan jangan ikut-ikutan orang aneh.")],
    relations=[dict(a="bayu", b="udin", note="Partner konten baru; Udin mau ikut asal dibayar cokelat.")],
    events=["Udin, anak Pak Karto, menjadi anak kos baru di Kos Darmi.", "Bayu dan Udin sepakat live uji nyali di gedung tua."],
    short=dict(scene=7, from_line=0, to_line=4, hook="UDIN KETIDURAN PAS DIAJAK SERIUS!"),
    subs_after=9, live_viewers=[2],
    scenes=[
        S("kos_teras", ["bayu", "darmi"], [
            L("bayu", "Halo guys, balik lagi sama Bayu! Hari ini live ditonton dua orang. Rekor baru!", "happy", "phone_r",
              "ceria dan bangga sekali, seperti sedang konser", before=[HUD(2, 7, 8.0)]),
            L("darmi", "Bayu! Taruhan jadi ibu kos sudah selesai. Hasilnya seri. Kembalikan kuncinya!", "angry", "point_r",
              "galak, logat Jawa", enter=True),
            L("bayu", "Siap, Bu. Tapi Bu Darmi harus akui, dua hari itu kosan jadi viral.", "smug", "akimbo", "pamer, sedikit sombong"),
            L("darmi", "Viral apanya. Tagihan dobel, anak kos hampir pindah semua!", "angry", "cross", "ngomel cepat"),
            L("bayu", "Itu namanya konten, Bu. Tujuh subscriber saya puas semua.", "happy", "phone_wave", "bangga"),
            L("darmi", "Sudah, sudah. Sebentar lagi ada anak kos baru datang. Anaknya Pak Karto.", "normal", "explain", "lebih tenang"),
            L("bayu", "Anak Pak Karto? Wah, calon penonton setia nomor delapan!", "happy", "fist_up", "girang"),
            L("darmi", "Jangan diracuni konten! Awas kamu, Bayu.", "angry", "point_r", "mengancam sambil pergi", exit=True),
        ], card="PAGI DI KOS DARMI..."),
        SIL("gang_kos", ["karto", "udin"], [
            cap("ANAK KOS BARU DATANG...", sfx="whoosh"),
            walk("karto", "left", 2.6),
            walk("udin", "right", 3.0, sfx="thump"),
            react("udin", "happy", 1.6, "wave_r"),
            react("karto", "smug", 1.4, "akimbo"),
        ], card="DI GANG KENARI..."),
        S("kos_teras", ["karto", "udin", "bayu"], [
            L("karto", "Mas Bayu, kenalkan. Ini Udin, anak saya, baru datang dari kampung.", "happy", "explain", "kalem, logat Jawa",
              enter=True),
            L("udin", "Halo, Bang. Saya Udin. Kamar saya yang mana ya?", "normal", "wave_r", "polos, lambat, suara berat", enter=True),
            L("bayu", "Halo, Udin! Kenalin, aku Bayu, kreator konten. Subscriber tujuh!", "smug", "phone_wave", "pamer"),
            L("udin", "Tujuh ribu, Bang?", "shock", "shock", "kagum polos"),
            L("bayu", "Tujuh. Orang. Tapi setia semua, Din!", "happy", "fist_up", "bangga, tidak malu"),
            L("karto", "Din, Bapak titip pesan. Jangan ikut-ikutan orang aneh, ya.", "normal", "point_r", "menasihati, melirik Bayu"),
            L("bayu", "Pak, saya ini bukan orang aneh. Saya panutan anak muda!", "smug", "akimbo", "tersinggung tapi pede"),
            L("karto", "Nggih, panutan yang utangnya dua bulan. Bapak ke gudang dulu.", "smug", "shrug", "menyindir santai", exit=True),
        ], card="SIANG HARINYA..."),
        SIL("kos_teras", ["udin", "bayu"], [
            cap("UDIN LANGSUNG PINDAHAN...", sfx="pop"),
            react("udin", "happy", 1.8, "eat_pop", sfx="gulp"),
            cap("...DAN LANGSUNG NGEMIL ES LILIN BAPAKNYA"),
            react("bayu", "shock", 1.4),
            react("udin", "smug", 1.4, "eat_pop"),
        ], card="SEJAM KEMUDIAN..."),
        S("dapur_kos", ["darmi", "udin", "bayu"], [
            L("darmi", "Udin, ini kuitansi uang kos bulan ini. Kamar empat.", "normal", "explain", "tegas, logat Jawa", enter=True),
            L("udin", "Lho, Bu. Udin kan anak Bapak. Masa bayar?", "shock", "shock", "kaget polos, suara berat"),
            L("darmi", "Anak ya anak, kamar ya kamar. Diskon keluarga sepuluh persen.", "smug", "akimbo", "perhitungan"),
            L("bayu", "Bu, saya juga keluarga, kan? Keluarga besar Kos Darmi?", "smug", "both_out", "merayu sok akrab"),
            L("darmi", "Kamu itu keluarga yang nunggak dua bulan. Diskonnya minus!", "angry", "point_r", "galak"),
            L("udin", "Bu, bayarnya pakai es lilin boleh?", "happy", "eat_pop", "polos, penuh harap"),
            L("darmi", "Es lilin itu punya Bapakmu, Udin!", "angry", "facepalm_r", "frustrasi, logat Jawa", exit=True),
        ], card="DI DAPUR KOS..."),
        SIL("kos_teras", ["udin", "bayu"], [
            cap("UDIN MASUK KAMAR EMPAT...", sfx="creak"),
            react("udin", "worried", 1.6, "shrug", sfx="thump"),
            cap("PINTUNYA KESEMPITAN", 2.2, sfx="boing"),
            react("bayu", "happy", 1.4, "phone_r", sfx="giggle"),
            react("udin", "smug", 1.4, "fist_up", sfx="pop"),
        ], card="SORE HARINYA..."),
        S("kamar_bayu", ["bayu", "udin"], [
            L("bayu", "Din, duduk. Aku mau jelasin hal serius soal masa depan konten kita.", "talk", "explain", "sok serius",
              enter=True),
            L("udin", "Konten kita, Bang? Udin ikut masuk YouTube?", "happy", "both_out", "polos, senang"),
            L("bayu", "Jadi begini. Algoritma itu suka konten yang bikin penasaran, bikin tegang, dan bikin orang komentar.", "talk", "explain",
              "panjang dan serius seperti dosen", after=[ZZZ("udin", 2.4)]),
            L("bayu", "Terus durasi tonton harus tinggi, jadi kita butuh pembuka yang kuat... Din? Udin!", "angry", "point_r",
              "awalnya serius lalu kaget kesal", sfx="boing"),
            L("udin", "Hah? Udin nggak tidur, Bang. Udin cuma merem sambil mikir.", "worried", "scratch_r", "baru bangun, suara berat malas"),
            L("bayu", "Mikir apa? Kamu sampai ngorok!", "shock", "shock", "heboh"),
            L("udin", "Mikir makan malam, Bang.", "happy", "both_out", "polos sekali"),
        ], card="DI KAMAR BAYU..."),
        SIL("kamar_bayu", ["bayu", "udin"], [
            cap("BAYU MENCARI IDE...", sfx="ding"),
            react("bayu", "normal", 1.6, "think_r"),
            react("udin", "normal", 1.2, "eat_pop", sfx="gulp"),
            react("bayu", "happy", 1.6, "fist_up", sfx="ding"),
            cap("IDE GILA DATANG!"),
        ], time="night", card="MALAM HARINYA..."),
        S("kamar_bayu", ["bayu", "udin"], [
            L("bayu", "Din! Aku dapat ide. Live uji nyali di gedung tua ujung jalan!", "happy", "fist_up", "semangat sekali"),
            L("udin", "Gedung tua? Katanya ada hantu ceweknya, Bang.", "worried", "clasp", "takut, suara berat"),
            L("bayu", "Justru itu! Hantu asli, penonton asli, aku jadi artis asli!", "smug", "both_out", "pamer"),
            L("udin", "Nggak mau, Bang. Bapak bilang jangan ikut orang aneh.", "worried", "cross", "menolak polos"),
            L("bayu", "Aku kasih Chocolatos. Tiga biji.", "smug", "point_r", "pelan merayu, penuh percaya diri"),
            L("udin", "Tiga biji?", "shock", "shock", "terkejut senang, lambat"),
            L("udin", "Deal, Bang.", "happy", "fist_up", "mantap, suara berat"),
        ], time="night"),
        S("kamar_bayu", ["bayu", "udin"], [
            L("bayu", "Mantap! Besok malam kita berangkat. Naik angkot paling kencang se-Gang Kenari!", "happy", "explain", "bangga"),
            L("udin", "Cokelatnya dikasih sekarang, Bang?", "normal", "box_offer" if False else "both_out", "penuh harap"),
            L("bayu", "Nanti, kalau kontennya sukses. Eh, lihat! Subscriber nambah dua. Sembilan!", "shock", "phone_r",
              "kaget lalu girang berlebihan", after=[fx("heart_count", 2.0, text="+2 SUBSCRIBER!")]),
            L("bayu", "Sembilan, Din! Bentar lagi aku jadi artis nasional!", "happy", "fist_up", "pamer sombong"),
            L("udin", "Udin ngantuk, Bang.", "sad", "idle", "lambat, mengantuk", after=[ZZZ("udin", 2.0)]),
        ], time="night"),
    ])

# ======================================================================= EP 13
EP13 = dict(
    title="ANGKOT GOYANG MAS SUZUKI",
    yt_title="Naik Angkot Sopir Wibu, Lagunya Salah Terus Sampai Semua Teriak",
    thumb_text="SALAH LAGU LAGI!",
    description=("Bayu dan Udin berangkat uji nyali naik Angkot Goyang milik Mas Suzuki, sopir berambut wibu dengan headset gaming dan "
                 "dua salon raksasa. Lagunya salah terus, volumenya mentok, dan semua harus teriak-teriak cuma buat bilang tujuan!"),
    tags=TAGS + ["mas suzuki", "angkot reggae"],
    end_question="LAGU APA YANG COCOK BUAT ANGKOT GOYANG?",
    recap="UDIN MAU IKUT UJI NYALI DEMI TIGA COKELAT",
    summary=("Bayu dan Udin naik Angkot Goyang Mas Suzuki ke gedung tua. Suzuki salah putar lagu berkali-kali, lalu memutar lagu "
             "terompet dengan volume mentok sehingga semua harus berteriak; Udin malah ketiduran. Mereka tiba di gedung tua dan mendengar tawa aneh."),
    cliffhanger="Dari dalam gedung tua terdengar tawa perempuan: hihihi...",
    facts=["Mas Suzuki sopir Angkot Goyang: rambut wibu, headset gaming, dua salon besar, selalu salah putar lagu.",
           "Udin bisa ketiduran walau musik angkot mentok.", "Channel Bayu naik ke dua belas subscriber."],
    memory=[dict(who="suzuki", remembers="Mengantar Bayu dan Udin ke gedung tua dan berjanji lewat lagi nanti."),
            dict(who="bayu", remembers="Live dari angkot ditonton delapan orang, lalu sepuluh di depan gedung tua.")],
    relations=[dict(a="bayu", b="suzuki", note="Sopir langganan baru; sering salah dengar karena musik terlalu kencang.")],
    events=["Bayu dan Udin naik Angkot Goyang Mas Suzuki ke gedung tua."],
    short=dict(scene=3, from_line=4, to_line=9, hook="NGOMONG TUJUAN AJA HARUS TERIAK!"),
    subs_after=12, live_viewers=[8, 10],
    scenes=[
        S("gang_kos", ["bayu", "udin"], [
            L("bayu", "Guys, malam ini kita berangkat uji nyali! Partner baru saya, Udin!", "happy", "phone_r", "semangat pamer",
              before=[HUD(3, 9, 6.0)]),
            L("udin", "Halo, penonton. Udin cuma ikut karena cokelat.", "normal", "wave_r", "polos, lambat, suara berat"),
            L("bayu", "Jangan dibilang, Din! Bilang demi persahabatan.", "worried", "facepalm_r", "panik kecil"),
            L("udin", "Demi persahabatan... dan cokelat tiga.", "smug", "fist_up", "polos"),
            L("bayu", "Nah, itu angkotnya datang. Angkot paling terkenal se-Gang Kenari!", "shock", "point_r", "kagum",
              after=[fx("angkot_pass", 4.0, x0=2700, x1=1000, y=1040, ease="out", sfx="horn"),
                     music("dj_funkot_ugal", "", 0.9, "pass", 5.0)]),
        ], time="night", card="MALAM BERIKUTNYA..."),
        S("gang_kos", ["bayu", "udin", "suzuki"], [
            L("suzuki", "Naik, naik, Cong! Angkot Goyang la siap berangkat! Mau ke mana, Cong?", "happy", "wave_r", "energik, keras", enter=True),
            L("bayu", "Gedung tua ujung jalan, Mas. Kami mau live uji nyali.", "smug", "phone_r", "sok keren"),
            L("suzuki", "Gedung tua? Berani juga bâ'na. Tenang, engkok Suzuki, sopir sekaligus DJ jalanan!", "smug", "akimbo", "bangga"),
            L("udin", "Bang... sopirnya pakai headset game.", "worried", "scratch_r", "berbisik ragu ke Bayu, lambat",
              ),
            L("suzuki", "Biar konsentrasi, Cong. Pegangan ya, engkok nyetirnya agak ngebut, la!", "happy", "fist_up", "santai tapi heboh"),
        ], time="night"),
        SIL("gang_kos", ["udin", "bayu"], [
            fx("angkot_pass", 11.0, wait=False, x0=1560, x1=1560, y=1040, sfx="engine"),   # parked, engine running
            cap("UDIN NAIK ANGKOT..."),
            react("udin", "worried", 1.6, "shrug", sfx="thump"),
            cap("ANGKOTNYA MIRING SEBELAH", 2.4, sfx="boing"),
            react("bayu", "shock", 1.4, "facepalm_r"),
            react("udin", "happy", 1.4, "wave_r", sfx="pop"),
        ], time="night", card="SEMENIT KEMUDIAN..."),
        SIL("jalan", [], [
            cap("ANGKOT GOYANG MELAJU..."),
            fx("angkot_pass", 3.2, x0=-800, x1=2800, y=1040, sfx="horn"),
            cap("...UGAL-UGALAN", sfx="brake"),
            fx("angkot_pass", 2.6, x0=2800, x1=-800, y=1040),
        ], time="night", card="DI JALAN RAYA..."),
        S("angkot_dalam", ["bayu", "udin", "suzuki"], [
            L("suzuki", "Biar ta' tegang, kita nyalain salon dulu! Volume mentok, Cong!", "happy", "fist_up", "heboh",
              before=[fx("angkot_ride", 100.0, wait=False)],
              after=[music("dj_kazoo_kocak", "KAZOO KOCAK (Koplo Oleng Mix)", 1.0), fx("shake", 1.0, wait=False),
                     cap("TUT-TUT-PREEET!", 2.4)]),
            L("suzuki", "Ma'! Salah lagu! Ini lagu kawinan tetangga, Cong!", "shock", "shock", "panik, keras", sfx="record_scratch",
              before=[music(None, gain=0.0)]),
            L("bayu", "Mas, nggak usah musik juga nggak apa-apa...", "worried", "explain", "sopan, agak takut",
              after=[music("dj_cicit_bebek", "DJ CICIT BEBEK KARET (Squeak Remix)", 1.0), cap("CICIT! CICIT!", 2.4)]),
            L("suzuki", "Aduh, salah lagi! Ini lagu senam ibu-ibu kompleks, la!", "worried", "facepalm_r", "malu tapi heboh",
              sfx="record_scratch", before=[music(None, gain=0.0)],
              after=[music("dj_drop_dulu", "DROP DULU BARU MIKIR (EDM Ugal-Ugalan)", 1.0, "loop", 2.2, True, 4.3),
                     fx("shake", 1.6, wait=False)]),
            L("suzuki", "Yang ini drop-nya cuma dua detik. Mahal, Cong, mahal!", "smug", "point_r", "bangga ngawur"),
            L("suzuki", "Oke, final! Funkot paling ugal-ugalan se-Gang Kenari, Cong!", "happy", "fist_up", "semangat",
              after=[music("dj_funkot_ugal", "DJ FUNKOT UGAL-UGALAN (180 BPM Angkot Mix)", 1.0),
                     fx("shake", 1.2, wait=False), cap("VOLUME: MENTOK!", 2.2)]),
            L("bayu", "MAS! TUJUANNYA GEDUNG TUA YA!", "worried", "point_r", SHOUT, cam="wide"),
            L("suzuki", "HAH? GEDUNG APA, CONG?", "shock", "scratch_r", SHOUT),
            L("bayu", "GEDUNG TUAAA!", "angry", "both_out", SHOUT),
            L("suzuki", "OH, GEDUNG SATE? JAUH ITU, CONG!", "happy", "explain", SHOUT),
            L("bayu", "TUA! BUKAN SATE! T U A!", "angry", "fist_up", SHOUT),
            L("udin", "BANG! PERUT UDIN GOYANG SENDIRI!", "worried", "clasp", SHOUT + ", suara berat"),
            L("suzuki", "JANGAN MUNTAH DI SALON, CONG! SALONNYA LEBIH MAHAL DARI ANGKOTNYA!", "shock", "point_l", SHOUT),
            L("bayu", "GUYS! KITA LIVE DARI ANGKOT! PENONTONNYA NAIK JADI DELAPAN!", "happy", "phone_r", SHOUT + ", bangga",
              before=[HUD(8, 10, 6.0)]),
            L("suzuki", "PENUMPANG DELAPAN? BAYAR SEMUA YA, CONG!", "smug", "akimbo", SHOUT),
            L("bayu", "PENONTON, MAS! BUKAN PENUMPANG!", "angry", "facepalm_r", SHOUT),
            L("suzuki", "BÂ'NA YOUTUBER? SUBSCRIBE CHANNEL ENGKOK JUGA, CONG!", "happy", "point_r", SHOUT),
            L("bayu", "CHANNEL MAS APA NAMANYA?", "smug", "akimbo", SHOUT + ", meremehkan"),
            L("suzuki", "DJ SUZUKI OFFICIAL! SUBSCRIBERNYA TIGA RIBU, LA!", "smug", "fist_up", SHOUT + ", bangga"),
            L("bayu", "TIGA RIBU?!", "shock", "shock", SHOUT + ", syok, harga dirinya jatuh", sfx="sad_trombone"),
            L("udin", "BANG, MAS SUZUKI LEBIH ARTIS DARI ABANG.", "normal", "point_l", SHOUT + ", polos"),
            L("bayu", "ITU PASTI BELI SUBSCRIBER! AKU MAH ORGANIK!", "angry", "cross", SHOUT + ", gengsi"),
            L("suzuki", "ORGANIK? KAYAK SAYUR, CONG?", "normal", "scratch_r", SHOUT + ", bingung"),
            L("bayu", "BUKAN SAYUR, MAS! ASLI!", "angry", "facepalm_r", SHOUT + ", kesal"),
            L("udin", "BANG, UDIN JUGA ORGANIK. UDIN MAKAN SAYUR.", "happy", "fist_up", SHOUT + ", polos bangga", after=[ZZZ("udin", 2.4)]),
            L("bayu", "UDIN? KOK BISA TIDUR SEKENCANG INI?!", "shock", "shock", SHOUT + ", tidak percaya"),
            L("suzuki", "PEGANGAN, CONG! ENGKOK MAU NGEDRIFT!", "happy", "fist_up", SHOUT,
              after=[fx("shake", 1.6, sfx="brake"), music(None, gain=0.0)]),
        ], time="night", sit=["bayu", "udin"], drive=["suzuki"], pos=dict(bayu=380, udin=960, suzuki=1600), music="",
           card="DI DALAM ANGKOT GOYANG..."),
        SIL("jalan", ["bayu", "udin"], [
            cap("SAMPAI JUGA...", sfx="brake"),
            walk("bayu", "left", 1.8),
            walk("udin", "right", 2.0, sfx="thump"),
            react("bayu", "worried", 1.4, "facepalm_r"),
            react("udin", "worried", 1.4, "clasp", sfx="gulp"),
            cap("...DENGAN KEPALA PUSING"),
            fx("angkot_pass", 3.6, x0=900, x1=2900, y=1040, ease="in", sfx="horn"),
            music("dj_funkot_ugal", "", 1.0, "pass", 5.0),
        ], time="night", card="DEPAN GEDUNG TUA..."),
        S("jalan", ["bayu", "udin"], [
            L("udin", "Bang, Mas Suzuki nggak nungguin kita?", "worried", "point_r", "takut ditinggal, suara berat"),
            L("bayu", "Katanya mau narik penumpang dulu, nanti lewat lagi. Tenang.", "smug", "shrug", "sok santai"),
            L("bayu", "Guys, kita sudah di depan gedung tua! Penonton sepuluh! Ini sudah kayak konser!", "happy", "phone_r",
              "pamer heboh", before=[HUD(10, 12, 5.0)], after=[fx("heart_count", 1.8, text="+3 SUBSCRIBER!")]),
            L("udin", "Bang, cokelatnya satu dulu aja. Buat keberanian.", "sad", "both_out", "memelas, lambat"),
            L("bayu", "Nanti, tiga sekaligus, kalau kita keluar hidup-hidup. Eh, maksudnya kalau kontennya sukses.", "worried", "explain",
              "sok tenang lalu salah ngomong"),
            L("udin", "Keluar hidup-hidup, Bang?!", "shock", "shock", "kaget, suara berat", sfx="creak",
              after=[dict(do="react", who="bayu", emo="shock", dur=1.2, sfx="scream_f"),
                     cap("HIHIHIHI...", 2.4)]),
        ], time="night", mood="spooky"),
    ])

# ======================================================================= EP 14
EP14 = dict(
    title="ADA YANG IKUT NONTON",
    yt_title="Live Uji Nyali Berdua di Gedung Tua, Tapi Kok Penontonnya Nambah Satu??",
    thumb_text="SIAPA ITU??",
    description=("Bayu dan Udin masuk gedung tua berdua saja. Bayu sibuk pamer sejarah gedung ke sepuluh penontonnya, Udin malah "
                 "ketiduran sambil berdiri. Tapi kenapa jumlah penontonnya tiba-tiba nambah satu? Dan siapa yang tertawa di lantai tiga...?"),
    tags=TAGS + ["gedung tua", "uji nyali"],
    end_question="KALAU DIKEJAR HANTU, KAMU LARI KE MANA?",
    recap="BAYU DAN UDIN SAMPAI DI GEDUNG TUA",
    summary=("Bayu dan Udin berdua menjelajah gedung tua sambil live. Udin ketiduran saat Bayu menjelaskan sejarah gedung. Hantu "
             "perempuan seram muncul di belakang mereka dan mengajak 'main kejar-kejaran'; Bayu dan Udin lari terbirit-birit."),
    cliffhanger="Hantu itu terus mengejar, dan baterai HP Bayu mulai berkedip merah.",
    facts=["Hantu Gedung Tua adalah hantu perempuan berbaju putih, rambut panjang, mata merah.",
           "Hantu itu tidak suka orang berisik di gedungnya.", "Channel Bayu naik ke empat belas subscriber."],
    memory=[dict(who="udin", remembers="Ketiduran di gedung tua dan bangun dengan hantu di belakangnya."),
            dict(who="kunti", remembers="Dua manusia berisik masuk ke gedungnya sambil live.")],
    relations=[dict(a="bayu", b="kunti", note="Dikejar hantu gedung tua.")],
    events=["Hantu perempuan Gedung Tua muncul dan mengejar Bayu dan Udin."],
    short=dict(scene=2, from_line=0, to_line=5, hook="KOMENTAR ANEH MASUK KE LIVE BAYU??"),
    subs_after=14, live_viewers=[10],
    scenes=[
        S("gedung_tua", ["bayu", "udin"], [
            L("bayu", "Halo guys, kita resmi masuk gedung tua! Sepuluh penonton, masih setia!", "happy", "phone_r",
              "bisik keras tapi tetap pamer", before=[HUD(10, 12, 9.0)], sfx="creak", enter=True),
            L("udin", "Bang, gelap banget. Udin nggak suka gelap.", "worried", "clasp", "takut, suara berat pelan", enter=True),
            L("bayu", "Tenang, Din. Ada aku. Aku sudah sering uji nyali. Sekali.", "smug", "akimbo", "sok berani"),
            L("bayu", "Nah, guys, sejarahnya begini. Gedung ini dulu bioskop paling megah di kota.", "talk", "explain",
              "serius seperti pemandu wisata"),
            L("bayu", "Lalu suatu malam, pemutaran film terakhir berhenti di tengah jalan, dan penontonnya tidak pernah pulang...",
              "talk", "explain", "pelan, dramatis, panjang", after=[ZZZ("udin", 2.6)]),
            L("bayu", "Din? Kamu tidur? Kita lagi di gedung angker!", "shock", "point_r", "tidak percaya, berbisik keras"),
            L("udin", "Udin dengerin kok, Bang. Penontonnya nggak pulang karena macet.", "normal", "scratch_r", "baru bangun, polos"),
            L("bayu", "Bukan macet, Din! Mereka hilang!", "angry", "facepalm_r", "frustrasi"),
        ], time="night", mood="spooky", card="DI DALAM GEDUNG TUA..."),
        SIL("gedung_tua", ["bayu", "udin"], [
            cap("BAYU PAMER KEBERANIAN...", sfx="creak"),
            walk("bayu", "right", 1.8),
            react("bayu", "smug", 1.6, "akimbo", sfx="thump"),
            cap("MENGETUK PIANO TUA", 2.2, sfx="ding"),
            react("udin", "shock", 1.4, "shock", sfx="sting"),
        ], time="night", mood="spooky", card="DEKAT PIANO TUA..."),
        S("gedung_tua", ["bayu", "udin"], [
            L("bayu", "Guys, lihat. Aku ketuk piano hantu, nggak ada apa-apa. Aku memang pemberani!", "smug", "phone_r",
              "sombong, pamer", before=[HUD(10, 12, 8.0)]),
            L("udin", "Bang, sinyalnya tinggal satu garis.", "worried", "point_r", "pelan, takut"),
            L("bayu", "Angkat kepalamu, Din. Mohawk kamu itu antena alami!", "happy", "explain", "yakin ngawur"),
            L("udin", "Begini, Bang?", "normal", "fist_up", "polos, berjinjit, suara berat",
              after=[react("udin", "smug", 1.4, "fist_up", sfx="ding"), cap("SINYAL: PENUH!", 2.2)]),
            L("bayu", "Tuh kan! Partner konten paling berguna se-Indonesia!", "happy", "both_out", "girang"),
            L("bayu", "Ada komentar masuk. Dari akun tanpa nama: di belakangmu. Hahaha, penonton suka bercanda!", "happy", "phone_r",
              "membaca komentar, tertawa sombong"),
            L("udin", "Bang... akun tanpa nama itu fotonya cewek rambut panjang.", "worried", "point_l", "pelan, merinding"),
            L("bayu", "Wah, penonton cewek! Hai, Kak! Jangan lupa subscribe!", "smug", "wave_r", "genit sok artis", sfx="heartbeat"),
        ], time="night", mood="spooky"),
        SIL("gedung_tua", ["bayu", "udin", "kunti"], [
            cap("ADA YANG IKUT NONTON...", sfx="heartbeat"),
            walk("kunti", "off_left", 0.6),
            walk("kunti", "left", 3.6, sfx="creak"),
            react("kunti", "smug", 1.6, "both_out", sfx="scream_f"),
            react("udin", "shock", 1.4, "shock"),
            react("bayu", "normal", 1.2, "phone_r"),
        ], time="night", mood="spooky", card="SEMENTARA ITU, DI BELAKANG MEREKA...",
            pos=dict(kunti=380, bayu=1000, udin=1560)),
        S("gedung_tua", ["kunti", "bayu", "udin"], [
            L("kunti", "Hihihihi... siapa yang berisik di rumahku...?", "smug", "both_out", "lirih, serak, menyeramkan, menggema"),
            L("udin", "Bang... yang di belakang Abang... itu efek, kan?", "worried", "point_l", "gemetar, suara berat pelan"),
            L("bayu", "Efek apa? Aku nggak pakai efek. Ini konten murni!", "smug", "phone_r", "pamer, belum sadar"),
            L("bayu", "Eh, Kak! Kakak yang komentar tadi? Boleh minta wawancara eksklusif?", "happy", "phone_r",
              "sok ramah, belum sadar itu hantu"),
            L("kunti", "Hihihihi...", "smug", "both_out", "tawa panjang lirih menyeramkan"),
            L("udin", "Berarti itu... asli, Bang.", "shock", "shock", "sangat takut, lambat",
              after=[react("bayu", "shock", 1.4, "shock", sfx="sting")]),
            L("kunti", "Kalian mau... main kejar-kejaran...?", "angry", "both_out", "lirih menyeramkan, makin dekat",
              after=[walk("kunti", "center", 0.9, sfx="scream_f")]),
            L("bayu", "LARIII!", "shock", "shock", "berteriak panik sekeras-kerasnya",
              after=[music("chase_ngeri", "", 0.85), fx("chase", 1.4, sfx="run_steps")]),
        ], time="night", mood="spooky", pos=dict(kunti=380, bayu=1000, udin=1560), music=""),
        SIL("gedung_tua", ["bayu", "udin", "kunti"], [
            cap("KEJAR-KEJARAN DIMULAI!", sfx="run_steps"),
            fx("chase", 14.0, wait=False, text="KABUUUR!"),
            fx("shake", 1.0, wait=False),
            walk("udin", "off_right", 1.2),
            walk("bayu", "off_right", 1.4),
            walk("kunti", "off_right", 2.0, sfx="scream_f"),
            dict(do="wait", dur=0.6),
            walk("bayu", "off_left", 2.0, sfx="run_steps"),
            walk("udin", "off_left", 2.4),
            walk("kunti", "off_left", 2.4, sfx="scream_f"),
            cap("MUTER-MUTER DI LORONG YANG SAMA", 2.4),
        ], time="night", mood="spooky", card="", long=True, music=""),
        SIL("gedung_tua", ["bayu", "udin"], [
            cap("NAIK TANGGA...", sfx="run_steps"),
            walk("bayu", "center", 1.6),
            walk("udin", "left", 1.8, sfx="thump"),
            react("udin", "worried", 1.4, "clasp", sfx="heartbeat"),
            react("bayu", "worried", 1.4, "phone_r"),
            cap("BATERAI HP: 1%", 2.4, sfx="token_beep"),
        ], time="night", mood="spooky", card="DI LANTAI DUA..."),
        S("gedung_tua", ["bayu", "udin"], [
            L("udin", "Bang, kita sembunyi di sini aja. Udin capek lari.", "sad", "clasp", "ngos-ngosan, suara berat", before=[music(None, gain=0.0)]),
            L("bayu", "Din, hantunya beneran! Tadi aku ngajak wawancara hantu!", "shock", "facepalm_r", "baru sadar, ngos-ngosan"),
            L("udin", "Udin dari tadi juga bilang, Bang.", "normal", "shrug", "datar, polos"),
            L("bayu", "Kenapa nggak bilang lebih keras?", "angry", "point_r", "berbisik kesal"),
            L("udin", "Abang bilang jangan berisik waktu live.", "normal", "clasp", "polos, berbisik, suara berat"),
            L("bayu", "Itu waktu live! Ini darurat!", "angry", "facepalm_r", "berbisik keras"),
            L("udin", "Bang... live-nya masih nyala.", "worried", "point_r", "berbisik pelan"),
            L("bayu", "Guys... kalian dengar itu? Ini bukan settingan.", "worried", "phone_r", "berbisik dramatis ke kamera"),
            L("bayu", "Guys, lihat! Penontonnya masih sepuluh! Mereka setia sampai mati!", "happy", "phone_r", "pamer walau ngos-ngosan",
              before=[HUD(10, 14, 6.0)]),
            L("udin", "Jangan ngomong mati, Bang!", "shock", "point_r", "panik"),
            L("bayu", "Eh, subscriber juga nambah dua. Empat belas! Hantunya bawa hoki!", "smug", "phone_wave", "bangga ngawur",
              after=[fx("heart_count", 1.8, text="+2 SUBSCRIBER!")]),
            L("udin", "Bang... HP Abang kedip-kedip merah.", "worried", "point_l", "takut, pelan"),
            L("bayu", "Tenang, masih satu persen. Satu persen itu banyak kalau dipakai dengan bijak.", "smug", "explain", "sok bijak",
              sfx="scream_f", after=[react("udin", "shock", 1.2, "shock", sfx="sting"), cap("DIA DATANG LAGI!", 2.2)]),
        ], time="night", mood="spooky", music=""),
    ])

# ======================================================================= EP 15
EP15 = dict(
    title="TUNGGU DULU, LIVENYA MATI!",
    yt_title="Lagi Genting-Gentingnya, Bayu Malah Minta Waktu Benerin Live",
    thumb_text="TUNGGU, LIVENYA MATI!",
    description=("Lagi genting-gentingnya, HP Bayu mati dan live-nya putus. Bayu malah berhenti dan minta waktu. Yang lebih aneh: permintaannya dituruti! "
                 "Lalu Angkot Goyang Mas Suzuki lewat di jendela dengan musik mentok, dan penonton Bayu tembus... empat."),
    tags=TAGS + ["live mati", "uji nyali"],
    end_question="HANTU INI SEBENARNYA BAIK ATAU JAHAT?",
    recap="BAYU DAN UDIN LARI DI DALAM GEDUNG TUA",
    summary=("Saat dikejar, HP Bayu mati dan live terputus. Bayu berhenti dan minta hantu menunggu, dan hantu itu benar-benar menunggu. "
             "Angkot Goyang Mas Suzuki lewat di jendela dengan musik kencang. Live tersambung lagi dengan empat penonton dan Bayu merasa jadi miliarder; "
             "Udin menarik Bayu kabur lagi."),
    cliffhanger="Bayu dan Udin terpojok di ujung lorong buntu; hantu itu berbisik: ketemu...",
    facts=["Hantu Gedung Tua mau menunggu Bayu membetulkan live.", "Angkot Goyang Mas Suzuki lewat di depan jendela gedung tua.",
           "Penonton live Bayu jatuh ke nol lalu naik jadi empat.", "Channel Bayu naik ke tujuh belas subscriber."],
    memory=[dict(who="bayu", remembers="Minta hantu menunggu karena live-nya mati, dan hantunya mau."),
            dict(who="udin", remembers="Menarik Bayu kabur waktu Bayu malah sibuk dengan HP."),
            dict(who="kunti", remembers="Menunggu manusia berisik itu membetulkan HP; suka lagu dari angkot yang lewat.")],
    relations=[dict(a="udin", b="bayu", note="Udin ternyata lebih sigap menyelamatkan Bayu.")],
    events=["Live Bayu mati di tengah kejaran hantu; hantu menunggu.", "Angkot Goyang lewat di jendela gedung tua."],
    short=dict(scene=6, from_line=3, to_line=8, hook="PENONTON SETIA BAYU TERNYATA...??"),
    subs_after=17, live_viewers=[0, 4],
    scenes=[
        SIL("gedung_tua", ["bayu", "udin"], [
            fx("ghost_shadow", 4.6, wait=False, x0=1750, x1=150, y=990, sfx="ghost_reveal"),
            react("bayu", "scared", 1.4, "shock", sfx="heartbeat"),
            react("udin", "scared", 1.4, "clasp"),
            cap("SIAPA ITU??", 2.4),
            react("bayu", "scared", 1.2, "phone_r"),
        ], time="night", mood="spooky", card="SEBELUMNYA, DI GEDUNG TUA...", music=""),
        SIL("gedung_tua", ["bayu", "udin", "kunti"], [
            cap("KEJAR-KEJARAN BELUM SELESAI!", sfx="scream_f"),
            music("chase_ngeri", "", 0.85),
            fx("chase", 12.0, wait=False, text="LARIII!"),
            walk("bayu", "off_left", 1.2),
            walk("udin", "off_left", 1.5, sfx="run_steps"),
            walk("kunti", "off_left", 1.9, sfx="scream_f"),
            dict(do="wait", dur=0.5),
            walk("udin", "right", 2.2, sfx="run_steps"),
            walk("bayu", "center", 1.8),
            walk("kunti", "left", 2.4, sfx="scream_f"),
        ], time="night", mood="spooky", card="LANJUTAN KEJAR-KEJARAN...", long=True, music="",
            pos=dict(kunti=380, bayu=960, udin=1540)),
        S("gedung_tua", ["kunti", "bayu", "udin"], [
            L("bayu", "GUYS, INI BUKAN SETTINGAN! KAMI BENERAN DIKEJAR!", "shock", "phone_r", "berteriak sambil berlari, panik",
              before=[fx("chase", 20.0, wait=False), music("chase_ngeri", "", 0.6)]),
            L("udin", "BANG, UDIN NGGAK BISA LARI KENCANG! PERUT UDIN BERAT!", "worried", "clasp", "berteriak ngos-ngosan, suara berat"),
            L("bayu", "BAYANGIN DI DEPAN ADA COKELAT, DIN!", "happy", "point_r", "berteriak menyemangati"),
            L("udin", "COKELAAAT!", "happy", "fist_up", "berteriak semangat, suara berat menggema",
              after=[fx("shake", 1.0), cap("UDIN MAKIN NGEBUT!", 2.2, sfx="run_steps")]),
            L("bayu", "GUYS, KALAU AKU NGGAK SELAMAT, CHANNEL INI WARISAN BUAT UDIN!", "worried", "phone_r", "berteriak dramatis"),
            L("udin", "UDIN NGGAK MAU WARISAN, BANG! UDIN MAU COKELAT!", "angry", "cross", "berteriak, suara berat"),
            L("kunti", "Jangan lari... hihihi...", "angry", "both_out", "lirih menyeramkan, mendekat", sfx="scream_f"),
        ], time="night", mood="spooky", pos=dict(kunti=380, bayu=960, udin=1540), music="", card=""),
        S("gedung_tua", ["kunti", "bayu", "udin"], [
            L("bayu", "Eh, eh, eh! Tunggu dulu! Livenya mati nih!", "shock", "phone_r", "panik, berhenti mendadak",
              sfx="phone_off", before=[music(None, gain=0.0)], after=[fx("phone_dead", 2.2, text="LIVE TERPUTUS")]),
            L("kunti", "Kenapa berhenti...? Lanjutin...", "normal", "both_out", "lirih menyeramkan, bingung"),
            L("bayu", "Tunggu, Mbak. Livenya mati nih. Aku hidupin dulu, ya. Sebentar aja.", "worried", "phone_r",
              "sopan sekali, cepat, ke hantu"),
            L("kunti", "Ya sudah... cepat ya... jangan lama-lama.", "smug", "cross", "lirih, sabar tapi seram"),
            L("bayu", "Mbak, di sini ada wifi? Password-nya apa?", "normal", "phone_r", "santai, seperti di warung kopi"),
            L("kunti", "Gedung tua... satu dua tiga...", "normal", "clasp", "lirih menyeramkan, pelan"),
            L("udin", "Hantunya punya wifi, Bang?!", "shock", "shock", "kaget polos, suara berat"),
            L("bayu", "Salah, Mbak! Password-nya salah!", "angry", "phone_r", "frustrasi cepat"),
            L("kunti", "Huruf G-nya... besar...", "smug", "point_r", "lirih, sabar, menyeramkan"),
            L("udin", "Bang, ayo cepat! Ngapain benerin HP di depan hantu?!", "shock", "point_r", "panik, suara berat"),
            L("bayu", "Din, tanpa live, kejadian ini nggak pernah terjadi! Itu aturan konten!", "angry", "phone_r", "ngotot serius",
              after=[ZZZ("udin", 1.6)]),
            L("udin", "Aduh, Udin malah ngantuk dengar aturan.", "sad", "scratch_r", "lambat, baru bangun"),
        ], time="night", mood="spooky", pos=dict(kunti=380, bayu=960, udin=1540), music=""),
        S("gedung_tua", ["kunti", "bayu", "udin"], [
            L("kunti", "Itu... suara apa?", "shock", "point_r", "lirih, menoleh ke jendela", cam="wide",
              before=[fx("angkot_window", 9.0, wait=False, sfx="horn"),
                      music("dj_funkot_ugal", "DJ FUNKOT UGAL-UGALAN (180 BPM Angkot Mix)", 1.0, "pass", 9.0)]),
            L("udin", "ITU ANGKOT MAS SUZUKI, BANG! ANGKOTNYA JOGET!", "happy", "point_l", SHOUT + ", senang", cam="wide"),
            L("bayu", "MAS SUZUKI! TOLONG! EH, JANGAN BERHENTI, LIVE-KU BELUM NYALA!", "worried", "phone_r", SHOUT),
            L("kunti", "Lagunya... enak juga...", "happy", "clasp", "lirih, tersipu, kepala bergoyang pelan",
              after=[react("kunti", "happy", 1.6, "both_out")]),
            L("bayu", "Mbak, fokus! Kita ini lagi kejar-kejaran!", "angry", "explain", "protes, cepat"),
            L("kunti", "Maaf... DJ-nya ganteng...", "smug", "clasp", "lirih, malu-malu"),
            L("bayu", "Nyambung! Nyambung! Anjir, coy, penonton tembus empat! Bakalan jadi miliarder nih!", "happy", "fist_up",
              "teriak girang berlebihan di tengah ketegangan", sfx="phone_on", beat="joy",
              before=[music(None, gain=0.0)],
              after=[HUD(4, 17, 3.0, True), fx("heart_count", 1.8, text="TEMBUS 4 PENONTON!")]),
            L("udin", "Empat, Bang? Tadi sepuluh.", "worried", "scratch_r", "polos, menghitung jari"),
            L("bayu", "Itu namanya penonton premium, Din! Dan subscriber tujuh belas!", "smug", "akimbo", "sombong"),
            L("kunti", "Sudah...? Lanjut ya... hihihihi...", "angry", "both_out", "lirih menyeramkan, siap mengejar",
              sfx="scream_f"),
            L("udin", "Cepat, Bang! Ayo!", "shock", "point_r", "teriak, menarik tangan Bayu, suara berat",
              after=[music("chase_ngeri", "", 0.85), walk("udin", "off_right", 1.0), walk("bayu", "off_right", 1.2),
                     walk("kunti", "off_right", 1.8, sfx="scream_f")]),
        ], time="night", mood="spooky", pos=dict(kunti=380, bayu=960, udin=1540), music=""),
        SIL("gedung_tua", ["bayu", "udin"], [
            cap("UDIN MENYERET BAYU...", sfx="run_steps"),
            fx("chase", 9.0, wait=False),
            walk("udin", "left", 1.6),
            walk("bayu", "right", 1.6, sfx="thump"),
            react("bayu", "worried", 1.2, "phone_r"),
            cap("BAYU MASIH SEMPAT SELFIE", 2.4, sfx="pop"),
        ], time="night", mood="spooky", card="DI LORONG BELAKANG...", music="", pos=dict(udin=1000, bayu=1500)),
        S("gedung_tua", ["bayu", "udin"], [
            L("bayu", "Din, kamu kuat juga ya narik aku. Kamu atlet?", "shock", "explain", "ngos-ngosan, kagum", before=[music(None, gain=0.0)]),
            L("udin", "Udin biasa narik gerobak es lilin Bapak, Bang.", "smug", "fist_up", "bangga polos, suara berat"),
            L("bayu", "Guys, partnerku ini pahlawan! Kasih like buat Udin!", "happy", "phone_r", "pamer", before=[HUD(4, 17, 5.0)]),
            L("bayu", "Empat penonton ini paling setia, Din. Satu dari Bandung, satu dari Medan...", "smug", "phone_r", "bangga"),
            L("udin", "Dua lagi dari mana, Bang?", "normal", "scratch_r", "polos, penasaran"),
            L("bayu", "Ibuku... dan aku sendiri, pakai akun kedua.", "worried", "facepalm_r", "pelan, malu"),
            L("udin", "Abang nonton diri sendiri?", "shock", "point_r", "polos kaget"),
            L("bayu", "Itu strategi, Din! Strategi!", "angry", "cross", "ngeles gengsi"),
            L("udin", "Bang, Udin lapar. Lari bikin lapar.", "sad", "clasp", "lemas, suara berat"),
            L("bayu", "Tahan, Din. Tiga Chocolatos menunggumu di kos!", "happy", "explain", "menyemangati sok bijak"),
            L("udin", "Empat, Bang. Bonus lari.", "smug", "fist_up", "menawar polos"),
            L("bayu", "Tiga! Itu kontrak!", "angry", "point_r", "tegas pelit"),
            L("udin", "Bang, ini jalan buntu.", "worried", "point_l", "pelan, takut"),
            L("bayu", "Buntu? Tadi pintunya di sini, Din!", "shock", "shock", "panik", sfx="creak"),
            L("kunti", "Ketemu...", "smug", "both_out", "lirih, sangat dekat dan menyeramkan", enter=True, sfx="scream_f",
              after=[react("bayu", "shock", 1.2), react("udin", "shock", 1.2, sfx="sting")]),
        ], time="night", mood="spooky", cast_extra=None),
    ])
# the last scene of ep15 has 3 characters (kunti enters)
EP15["scenes"][-1]["cast"] = ["bayu", "udin", "kunti"]
EP15["scenes"][-1].pop("cast_extra", None)

# ======================================================================= EP 16
EP16 = dict(
    title="SATU PERMINTAAN DARI LANTAI TIGA",
    yt_title="Terpojok di Lorong Buntu, Ternyata Cuma Ada Satu Permintaan...",
    thumb_text="MINTA APA??",
    description=("Terpojok di lorong buntu, Bayu dan Udin akhirnya tahu apa permintaan dari lantai tiga. Mas Suzuki datang menjemput dengan "
                 "Angkot Goyang, dan Udin akhirnya menagih tiga Chocolatos-nya. Episode penutup arc Udin dan Angkot Goyang!"),
    tags=TAGS + ["tamat", "chocolatos"],
    end_question="SIAPA PENONTON FAVORITMU DI BAYU VLOG?",
    recap="BAYU DAN UDIN TERPOJOK DI LORONG BUNTU",
    summary=("Hantu gedung tua ternyata hanya ingin gedungnya tidak berisik, dan dia penasaran dengan live Bayu. Ia malah jadi penonton "
             "dan subscriber. Mas Suzuki menjemput Bayu dan Udin; di kos Udin akhirnya mendapat tiga Chocolatos lalu ketiduran. TAMAT."),
    cliffhanger="",
    facts=["Hantu Gedung Tua ternyata jadi penonton dan subscriber Bayu Vlog.", "Udin mendapat tiga Chocolatos.",
           "Channel Bayu naik ke sembilan belas subscriber."],
    memory=[dict(who="bayu", remembers="Hantu gedung tua jadi subscriber ke sembilan belas."),
            dict(who="udin", remembers="Akhirnya dapat tiga Chocolatos dari Bayu."),
            dict(who="suzuki", remembers="Menjemput Bayu dan Udin dari gedung tua; jadi sopir langganan."),
            dict(who="kunti", remembers="Menonton live Bayu dan memberi satu syarat: jangan berisik.")],
    relations=[dict(a="bayu", b="kunti", note="Hantu gedung tua sekarang penonton setia live Bayu."),
               dict(a="bayu", b="udin", note="Partner konten resmi.")],
    events=["Hantu Gedung Tua menjadi penonton setia Bayu Vlog.", "Udin resmi jadi partner konten Bayu."],
    short=dict(scene=7, from_line=0, to_line=5, hook="EH, SALAH LAGU LAGI, CONG?!"),
    subs_after=19, live_viewers=[4, 12],
    scenes=[
        SIL("gedung_tua", ["bayu", "udin"], [
            fx("ghost_shadow", 5.0, wait=False, x0=150, x1=900, y=990, scale=1.35, sfx="ghost_reveal"),
            react("udin", "scared", 1.6, "clasp", sfx="heartbeat"),
            react("bayu", "scared", 1.4, "shock"),
            cap("??", 2.2),
        ], time="night", mood="spooky", card="DI LORONG BUNTU...", music=""),
        S("gedung_tua", ["kunti", "bayu", "udin"], [
            L("bayu", "Mbak Hantu, tolong. Kami masih muda. Subscriberku baru tujuh belas!", "worried", "clasp", "memohon, cepat",
              before=[HUD(4, 17, 6.0)]),
            L("kunti", "Aku cuma mau satu hal...", "normal", "both_out", "lirih menyeramkan, pelan"),
            L("udin", "Cokelat, Mbak? Udin belum dapat juga.", "worried", "scratch_r", "polos, suara berat"),
            L("kunti", "Jangan... berisik... di rumahku. Tiap malam ada orang teriak-teriak bikin konten.", "angry", "point_r",
              "lirih tapi kesal, menyeramkan"),
            L("bayu", "Oh... cuma itu? Siap, Mbak! Kami pelan-pelan!", "shock", "shock", "lega, berbisik keras"),
            L("kunti", "Dan... yang tadi itu... live? Aku boleh nonton?", "happy", "clasp", "lirih, malu-malu"),
            L("bayu", "Boleh banget, Mbak! Penonton ke lima!", "happy", "phone_wave", "girang pamer",
              after=[HUD(5, 17, 2.6, True), fx("heart_count", 1.8, text="+1 PENONTON GAIB!")]),
            L("kunti", "Hihihi... aku pencet subscribe ya...", "happy", "point_r", "lirih, senang",
              after=[fx("heart_count", 1.8, text="SUBSCRIBER KE-18!")]),
        ], time="night", mood="spooky", pos=dict(kunti=380, bayu=960, udin=1540), music="", card=""),
        SIL("gedung_tua", ["kunti"], [
            cap("HANTUNYA SIBUK SENDIRI...", sfx="pop"),
            react("kunti", "happy", 2.0, "phone_r", sfx="giggle"),
            cap("NONTON SIARAN ULANG BAYU VLOG", 2.6),
            react("kunti", "smug", 1.6, "phone_r", sfx="ding"),
        ], time="night", mood="spooky", card="SEMENTARA ITU, DI LANTAI TIGA..."),
        S("gedung_tua", ["bayu", "udin"], [
            L("udin", "Bang, hantunya ke mana? Tadi di situ.", "worried", "point_l", "bingung, pelan"),
            L("bayu", "Pulang ke lantai tiga, katanya mau nonton siaran ulang.", "smug", "phone_r", "santai bangga"),
            L("udin", "Bang, sekarang kita pulang? Udin lapar dan ngantuk.", "sad", "clasp", "lambat, suara berat"),
            L("bayu", "Pulang naik apa? Angkot sudah nggak ada jam segini.", "worried", "scratch_r", "bingung",
              after=[fx("angkot_window", 6.0, wait=False, sfx="horn"),
                     music("dj_funkot_ugal", "DJ FUNKOT UGAL-UGALAN (180 BPM Angkot Mix)", 1.0, "pass", 6.0),
                     cap("TIN TIIIN!", 2.4)]),
            L("udin", "ITU MAS SUZUKI, BANG! DIA BALIK LAGI!", "happy", "point_l", SHOUT + ", senang"),
            L("bayu", "Din, ingat. Jangan berisik di sini. Itu janji sama Mbak Hantu.", "worried", "explain", "berbisik tegas"),
            L("udin", "Iya, Bang. Udin jalan pelan-pelan... sambil jinjit.", "normal", "clasp", "berbisik, suara berat"),
        ], time="night", mood="spooky", music=""),
        SIL("jalan", ["bayu", "udin", "suzuki"], [
            cap("KABUR DARI GEDUNG TUA..."),
            fx("angkot_pass", 3.6, x0=2700, x1=980, y=1040, ease="out", sfx="brake"),
            walk("udin", "center", 1.8, sfx="thump"),
            walk("suzuki", "right", 1.6),
            walk("bayu", "left", 1.6),
            react("suzuki", "happy", 1.4, "wave_r", sfx="horn"),
        ], time="night", card="DI DEPAN GEDUNG TUA..."),
        S("jalan", ["bayu", "udin", "suzuki"], [
            L("suzuki", "Cong! Engkok lewat tadi, kayaknya di dalam ada yang joget lagu engkok!", "happy", "point_r", "heboh"),
            L("bayu", "Itu penonton baru saya, Mas. Penonton gaib.", "smug", "akimbo", "bangga, sok misterius"),
            L("suzuki", "Ma'! Berarti lagu engkok laku sampai alam lain! Naik, naik!", "happy", "fist_up", "senang heboh"),
            L("udin", "Mas, kali ini lagunya pelan aja ya. Perut Udin masih goyang.", "sad", "clasp", "memohon, suara berat"),
            L("suzuki", "Siap, Cong! Volume... setengah mentok, la!", "smug", "fist_up", "bangga"),
            L("bayu", "Mas, tadi kenapa lewat gedung tua terus? Muter-muter?", "normal", "point_r", "curiga"),
            L("suzuki", "Engkok nyari penumpang, Cong. Plus nyari sinyal buat download lagu baru!", "happy", "explain", "santai heboh"),
        ], time="night"),
        SIL("jalan", [], [
            cap("PULANG KE GANG KENARI..."),
            fx("angkot_pass", 3.4, x0=-800, x1=2800, y=1040, sfx="horn"),
            music("dj_koplo_mabuk", "", 0.9, "pass", 3.6),
            cap("VOLUME SETENGAH MENTOK", 2.4),
        ], time="night", card="DI JALAN PULANG..."),
        S("angkot_dalam", ["bayu", "udin", "suzuki"], [
            L("bayu", "Guys, kita pulang dengan selamat! Total penonton dua belas! Rekor dunia!", "happy", "phone_r",
              "pamer, tetap teriak sedikit", before=[fx("angkot_ride", 60.0, wait=False),
                                                   music("dj_kazoo_kocak", "KAZOO KOCAK (Setengah Mentok)", 0.6),
                                                   HUD(12, 19, 9.0)]),
            L("suzuki", "Rekor dunia? Engkok dapat ongkos rekor dunia juga, Cong?", "smug", "point_l", "menagih"),
            L("bayu", "Bayarnya pakai shoutout, Mas. Subscriberku sembilan belas!", "smug", "phone_wave", "sombong",
              after=[fx("heart_count", 1.8, text="19 SUBSCRIBER!")]),
            L("suzuki", "Sembilan belas? Grup WA angkot engkok aja dua ratus orang, Cong!", "shock", "explain", "heran"),
            L("bayu", "Mas, kita kolab! Bayu Vlog feat DJ Suzuki!", "happy", "fist_up", "semangat"),
            L("suzuki", "Deal! Tapi lagu pembukanya engkok yang pilih, la!", "happy", "fist_up", "girang",
              after=[music(None, gain=0.0), music("dj_drop_dulu", "DROP DULU BARU MIKIR (EDM Ugal-Ugalan)", 1.0, "loop", 2.2, True, 4.3)]),
            L("udin", "Eh, salah lagu, Mas.", "normal", "point_r", "datar, polos, suara berat", before=[music(None, gain=0.0)]),
        ], time="night", sit=["bayu", "udin"], drive=["suzuki"], pos=dict(bayu=380, udin=960, suzuki=1600), music="",
           card="DI ANGKOT GOYANG, PERJALANAN PULANG..."),
        S("kos_teras", ["bayu", "udin", "darmi"], [
            L("darmi", "Jam segini baru pulang! Udin, kamu diajak Bayu ke mana?!", "angry", "point_r", "galak, logat Jawa", enter=True),
            L("udin", "Uji nyali, Bu. Hantunya baik. Dia subscribe.", "normal", "explain", "polos, lambat"),
            L("darmi", "Hantu subscribe?! Bayu, kamu ini...", "shock", "shock", "kaget"),
            L("bayu", "Ini konten, Bu, konten! Sembilan belas subscriber, salah satunya gaib!", "smug", "phone_r", "pamer"),
            L("udin", "Bang, janji Abang. Cokelat tiga biji.", "sad", "both_out", "menagih, memelas"),
            L("bayu", "Nih, tiga Chocolatos. Partner konten resmi!", "happy", "box_offer" if False else "both_out", "bangga, memberi",
              after=[react("udin", "happy", 1.6, "eat_pop", sfx="gulp")]),
            L("udin", "Makasih, Bang. Udin makan satu dulu...", "happy", "eat_pop", "senang, lambat, makin mengantuk",
              after=[ZZZ("udin", 2.6)]),
            L("darmi", "Lho, anak itu ketiduran sambil ngunyah!", "shock", "point_l", "heran, setengah tertawa",
              after=[cap("TAMAT", 2.4, sfx="ding")]),
        ], time="night", card="KEMBALI DI KOS DARMI..."),
    ])

EPISODES = [EP12, EP13, EP14, EP15, EP16]


def main(force=False):
    EPS = A / "episodes"
    for i, ep in enumerate(EPISODES):
        num = 12 + i
        path = EPS / f"ep{num:02d}.json"
        if path.exists() and not force:
            st = json.loads(path.read_text(encoding="utf-8")).get("status")
            if st not in (None, "script"):
                print(f"skip {path.name} (status {st})")
                continue
        ep = json.loads(json.dumps(ep))
        ep.update(id=f"ep{num:02d}", status="script", final=(i == len(EPISODES) - 1),
                  arc=dict(id=ARC["id"], title=ARC["title"], index=i + 1, total=ARC["eps"]), written_wita="2026-12-02 23:30",
                  author="owner arc (BT-40)")
        import drama_satpam as SP
        SP.fix_expressions(ep)
        k_ = 0
        for sc_ in ep["scenes"]:   # Suzuki: Madura rhythm - stretched slow words, then a sudden fast burst
            for l_ in sc_.get("lines") or []:
                if l_["who"] == "suzuki" and "memanjang" not in l_.get("dir", ""):
                    l_["dir"] = (l_.get("dir", "") + ", " + MADURA[k_ % len(MADURA)]).strip(", ")[:160]
                    k_ += 1   # fear/panic/chase lines: scared face + breathless shouting delivery
        path.write_text(json.dumps(ep, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote", path.name, len(ep["scenes"]), "scenes", sum(len(s["lines"]) for s in ep["scenes"]), "lines")
    # arc state: close the bet arc (resolved in ep12's recap/opening) and make this the current arc
    ap = A / "world" / "arcs.json"
    st = json.loads(ap.read_text(encoding="utf-8"))
    cur = st.get("current")
    if cur and cur.get("id") != ARC["id"]:
        st["completed"].append(dict(id=cur["id"], title=cur["title"], eps=cur.get("eps_done", []),
                                    summary="Taruhan Bayu jadi ibu kos berakhir seri; kunci dikembalikan ke Bu Darmi di awal Eps.12."))
    st["current"] = dict(ARC, eps_done=[f"ep{12 + i:02d}" for i in range(len(EPISODES))], start_ep=12)
    if ARC["id"] not in st["used_bank"]:
        st["used_bank"].append(ARC["id"])
    ap.write_text(json.dumps(st, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("arcs.json: current =", ARC["id"])


if __name__ == "__main__":
    main("--force" in sys.argv)
