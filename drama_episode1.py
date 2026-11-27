"""Gang Kenari – "Paket Misterius" Part 1. ORIGINAL script (family-friendly).

Beat reference (see drama_yt.compile_episode):
  ("say", cid, text, opts)   opts: expr, gesture, cam, prop, look, off (offscreen), whisper
  ("wait", sec)
  ("set", cid, attrs)
  ("walk", cid, x_to, dur)  blocking walk
  ("cam", spec)             cut to camera spec
  ("sfx", name)
  ("fx", kind, target, dur, params)
  ("prop", id, attrs)       world prop on/off
"""

SERIES = "Gang Kenari"
TITLE = "Paket Misterius"
PART = 1

EPISODE = [
    dict(kind="title", bg="jalan", dur=3.6, music="busybody"),

    dict(bg="kamar", music="busybody", actors={
        "bayu": dict(x=760, gesture="phone_r", prop="phone_rec", expr="happy"),
    }, beats=[
        ("cam", ("med", "bayu")),
        ("say", "bayu", "Halo guys! Balik lagi sama Bayu Vlog!", dict(expr="happy", gesture="phone_wave")),
        ("say", "bayu", "Hari ini kita bakal bongkar rahasia paling seru se-Gang Kenari!", dict(expr="happy", gesture="phone_r", cam="wide")),
        ("say", "bayu", "Jangan lupa like, share, dan subscribe, ya!", dict(expr="happy", gesture="phone_wave", cam=("med", "bayu"))),
        ("fx", "shake", None, 0.5, {}),
        ("sfx", "boing"),
        ("set", "bayu", dict(expr="shock", gesture="shock")),
        ("fx", "punch", None, 0.4, {}),
        ("say", "ningsih", "BAYUUU! Galonnya belum diangkat!", dict(off=True)),
        ("wait", 0.3),
        ("cam", ("close", "bayu")),
        ("set", "bayu", dict(expr="worried", gesture="phone_low", look=0.0, turn=0.0)),
        ("say", "bayu", "Itu... produser eksekutif saya.", dict(expr="worried", whisper=True, look=0.0)),
        ("sfx", "crickets"),
        ("fx", "text", "bayu", 1.5, {"text": "krik... krik...", "pos": "br"}),
        ("wait", 1.5),
    ]),

    dict(bg="ruang_tamu", music="silly-boy", actors={
        "harjo": dict(x=640, pose="sit", gesture="cup_low", prop="cup", expr="normal"),
        "bayu": dict(x=2120, gesture="phone_low", prop="phone", expr="normal"),
    }, beats=[
        ("cam", "wide"),
        ("walk", "bayu", 1330, 2.6),
        ("cam", ("two", "harjo", "bayu")),
        ("say", "harjo", "Yu, umur udah dua puluh dua, kerjaannya ngomong sama HP terus.", dict(expr="normal", gesture="cup_explain", cam=("med", "harjo"))),
        ("set", "harjo", dict(gesture="cup_low")),
        ("say", "bayu", "Ini kerja, Pak! Namanya konten kreator!", dict(expr="happy", gesture="fist_up", cam=("med", "bayu"))),
        ("say", "bayu", "Penonton saya udah... tujuh orang.", dict(expr="smug", gesture="both_out")),
        ("cam", ("med", "harjo")),
        ("set", "harjo", dict(gesture="sip")),
        ("wait", 1.0),
        ("set", "harjo", dict(gesture="cup_low")),
        ("say", "harjo", "Tujuh? Satu RT aja masih lebih banyak.", dict(expr="smug")),
        ("cam", ("med", "bayu")),
        ("set", "bayu", dict(expr="sad", gesture="idle")),
        ("sfx", "sad_trombone"),
        ("wait", 1.9),
    ]),

    dict(bg="warung", music="busybody", actors={
        "ningsih": dict(x=1080, gesture="idle", expr="normal"),
        "dewi": dict(x=1460, gesture="clasp", expr="normal"),
        "ujang": dict(x=-220, gesture="hold_box", box=True, expr="normal"),
    }, beats=[
        ("cam", ("two", "ningsih", "dewi")),
        ("say", "dewi", "Bu Ningsih, katanya Pak Harjo mau beli motor baru, ya?", dict(expr="smug", gesture="think_r")),
        ("say", "ningsih", "Motor dari mana? Beli gorengan aja masih ngutang sama saya!", dict(expr="angry", gesture="akimbo", cam=("med", "ningsih"))),
        ("set", "dewi", dict(expr="happy", gesture="clasp")),
        ("cam", ("med", "dewi")),
        ("sfx", "giggle"),
        ("wait", 0.8),
        ("cam", "wide"),
        ("sfx", "ding"),
        ("walk", "ujang", 620, 2.4),
        ("say", "ujang", "Pakeeet! Paket atas nama Pak Harjo!", dict(expr="happy", gap=0.12)),
        ("say", "ningsih", "Paket? Bapak mana pernah belanja online, Kang.", dict(expr="worried", gesture="shrug", cam=("two", "ujang", "ningsih"))),
        ("say", "ujang", "Bu, ini COD. Totalnya empat juta tujuh ratus ribu.", dict(expr="normal", gesture="box_offer", cam=("med", "ujang"))),
        ("cam", ("close", "ningsih")),
        ("sfx", "sting"),
        ("fx", "punch", None, 0.45, {}),
        ("fx", "speed", None, 1.4, {}),
        ("fx", "shake", None, 0.5, {}),
        ("say", "ningsih", "EMPAT JUTA?!", dict(expr="shock", gesture="shock")),
        ("wait", 0.3),
        ("cam", ("med", "dewi")),
        ("say", "dewi", "Wah... bakal rame nih.", dict(expr="smug", gesture="think_r")),
        ("sfx", "pop"),
        ("wait", 0.4),
    ]),

    dict(bg="ruang_tamu", music="managing-mischief", actors={
        "harjo": dict(x=640, pose="sit", gesture="cup_low", prop="cup", expr="normal"),
        "bayu": dict(x=1450, gesture="phone_low", prop="phone", expr="normal"),
        "ningsih": dict(x=2140, gesture="hold_box", box=True, expr="angry"),
    }, props={"box": dict(kind="box", x=1190, y=1012, visible=False)}, beats=[
        ("cam", "wide"),
        ("walk", "ningsih", 1010, 2.0),
        ("fx", "shake", None, 0.4, {}),
        ("say", "ningsih", "PAAAK! Ini apa?!", dict(expr="angry", cam=("two", "harjo", "ningsih"))),
        ("set", "harjo", dict(gesture="sip")),
        ("wait", 0.25),
        ("cam", ("med", "harjo")),
        ("sfx", "spit"),
        ("fx", "spit", "harjo", 0.9, {}),
        ("fx", "punch", None, 0.35, {}),
        ("set", "harjo", dict(expr="shock", gesture="cup_shrug")),
        ("wait", 0.7),
        ("say", "harjo", "Loh! Itu... itu bukan punya Bapak!", dict(expr="worried", gesture="cup_shrug")),
        ("set", "ningsih", dict(box=False, gesture="akimbo")),
        ("prop", "box", dict(visible=True)),
        ("sfx", "thump"),
        ("say", "bayu", "Tapi di labelnya tulisannya Pak Harjo, loh.", dict(expr="normal", gesture="point_l", cam=("med", "bayu"), look="box")),
        ("set", "bayu", dict(gesture="phone_low")),
        ("fx", "anger", "harjo", 1.6, {}),
        ("say", "harjo", "Diam kamu, konten kosong!", dict(expr="angry", gesture="cup_explain", cam=("med", "harjo"))),
        ("wait", 0.3),
        ("cam", ("pt", 1190, 880, 2.5), 1.0),
        ("sfx", "rattle"),
        ("fx", "rattle", "box", 1.3, {}),
        ("wait", 1.4),
        ("set", "harjo", dict(expr="shock", look="box")),
        ("set", "ningsih", dict(expr="shock", look="box", gesture="clasp")),
        ("set", "bayu", dict(expr="shock", look="box")),
        ("cam", "wide"),
        ("fx", "exclaim", "all", 0.8, {}),
        ("sfx", "pop"),
        ("wait", 0.8),
        ("say", "bayu", "Pak... kok kardusnya... gerak?", dict(expr="worried", whisper=True, look="box", cam=("med", "bayu"))),
        ("say", "ningsih", "Paaak... isinya apa?!", dict(expr="worried", gesture="clasp", look="box", cam=("med", "ningsih"))),
        ("fx", "sweat", "harjo", 3.0, {}),
        ("say", "harjo", "Bapak... juga nggak tahu...", dict(expr="worried", look="box", cam=("med", "harjo"))),
        ("cam", ("pt", 1190, 880, 2.5)),
        ("sfx", "rattle"),
        ("fx", "rattle", "box", 0.9, {}),
        ("wait", 0.9),
        ("sfx", "thump"),
        ("fx", "hop", "box", 0.6, {}),
        ("cam", "wide"),
        ("sfx", "sting"),
        ("fx", "punch", None, 0.4, {}),
        ("set", "harjo", dict(expr="shock", gesture="cup_shrug")),
        ("set", "ningsih", dict(expr="shock", gesture="shock")),
        ("set", "bayu", dict(expr="shock", gesture="shock")),
        ("wait", 0.7),
        ("fx", "bersambung", None, 2.8, {}),
        ("wait", 2.8),
    ]),

    dict(kind="end", bg="warung", dur=None, music="busybody",
         narration="Kira-kira, isi paketnya apa, ya? Tulis tebakan kalian di kolom komentar, terus subscribe biar nggak ketinggalan part dua!"),
]
