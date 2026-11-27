"""Kos Bu Darmi – Ep.1 "Token Listrik Misterius" – opening scene (sample). ORIGINAL script.

Voices: Gemini TTS built-in voices (no cloning), generated once per character by
drama_v3_gen_audio.py and cached in drama_cache/gemini/.
"""

SERIES = "Kos Bu Darmi"
TITLE = "Token Listrik Misterius"
PART = 1
LOGO = "KOS BU DARMI"
VOICE_ENGINE = "gemini"
TITLE_CAST = ["karto", "darmi", "bayu", "dewi"]

VOICES = {
    "darmi": ("Pulcherrima",
              "Kamu ibu kos Jawa berumur lima puluh dua tahun yang galak dan berwibawa. Suaramu penuh, matang, rendah dan "
              "tegas seperti ibu-ibu yang disegani; TIDAK melengking, TIDAK cempreng, TIDAK menjerit. Bicara natural "
              "seperti ibu kos Indonesia asli."),
    "karto": ("Rasalgethi",
              "Kamu bapak-bapak Jawa umur hampir enam puluh, santai, kalem, suka bercanda, suaranya agak serak dan hangat. "
              "Bicara natural seperti bapak-bapak Indonesia asli."),
    "bayu": ("Fenrir",
             "Kamu cowok Indonesia umur dua puluh dua, anak kos dan vlogger yang banyak alasan; bicara cepat, santai, "
             "logat Jakarta, natural seperti anak muda Indonesia asli."),
    "dewi": ("Laomedeia",
             "Kamu cewek Indonesia umur dua puluh tiga, anak kos yang kepo dan suka bergosip; ceria, ekspresif, bicara "
             "cepat, logat Jakarta, natural seperti cewek Indonesia asli."),
}

EPISODE = [
    dict(kind="title", bg="kos_teras", dur=2.3, music="managing-mischief"),

    dict(bg="kos_teras", music="managing-mischief", actors={
        "dewi": dict(x=905, gesture="phone_low", prop="phone", expr="normal"),
        "bayu": dict(x=1265, gesture="phone_low", prop="phone", expr="normal"),
        "karto": dict(x=1655, pose="sit", gesture="cup_low", prop="cup", expr="normal"),
        "darmi": dict(x=-180, gesture="idle", expr="angry"),
    }, beats=[
        ("cam", "wide"),
        ("wait", 0.25),
        ("fx", "meter", None, 1.9, {}),
        ("sfx", "token_beep"),
        ("set", "dewi", dict(look=-1.0, turn=-0.4, expr="worried")),
        ("set", "bayu", dict(look=-1.0, turn=-0.5, expr="worried")),
        ("wait", 0.5),
        ("set", "karto", dict(look=-1.0, turn=-0.4)),
        ("wait", 0.6),
        ("walk", "darmi", 470, 1.7),
        ("set", "darmi", dict(look=1.0, turn=0.45)),
        ("fx", "anger", "darmi", 3.2, {}),
        ("say", "darmi", "BAYU! Token listrik bunyi lagi! Kamu syuting semalaman, ya?!",
         dict(expr="angry", gesture="point_r", cam=("two", "darmi", "dewi"), cam_dur=1.1,
              dir="marah besar, membentak dari jauh dengan suara dada yang penuh.")),
        ("set", "darmi", dict(gesture="akimbo")),
        ("set", "dewi", dict(look=1.0, turn=0.3)),
        ("say", "bayu", "Sumpah, Bu, bukan saya! Lampu saya udah mati dari jam sembilan!",
         dict(expr="worried", gesture="both_out", cam=("med", "bayu"), look=-1.0, turn=-0.5,
              dir="panik, buru-buru membela diri tapi sok yakin.")),
        ("set", "bayu", dict(gesture="phone_low")),
        ("say", "darmi", "Terus siapa? Hantu?!",
         dict(expr="angry", gesture="explain", cam=("med", "darmi"), dir="ketus dan menyindir.")),
        ("set", "darmi", dict(gesture="akimbo")),
        ("say", "dewi", "Ih, Bu... semalem aku denger suara ngung-ngung dari gudang belakang.",
         dict(expr="worried", gesture="think_r", prop=None, cam=("med", "dewi"), look=-1.0, turn=-0.4,
              dir="kepo, agak merinding, setengah berbisik tapi bersemangat.")),
        ("set", "dewi", dict(gesture="phone_low", prop="phone")),
        ("set", "karto", dict(expr="shock")),
        ("sfx", "boing"),
        ("say", "karto", "Waduh... itu paling suara kulkas, Bu. Sabar to... ngopi dulu, ngopi.",
         dict(expr="worried", gesture="cup_explain", cam=("med", "karto"), look=-1.0, turn=-0.45,
              dir="gugup, tertawa kecil canggung, lalu pura-pura santai.")),
        ("fx", "sweat", "karto", 3.0, {}),
        ("set", "karto", dict(gesture="cup_low")),
        ("set", "dewi", dict(look=1.0, turn=0.4)),
        ("set", "bayu", dict(look=1.0, turn=0.4, expr="normal")),
        ("say", "darmi", "Pak... kok Bapak keringetan?",
         dict(expr="smug", gesture="akimbo", cam=("close", "darmi"), look=1.0, turn=0.35,
              dir="pelan, curiga, menahan suara tapi tegas.")),
        ("cam", ("close", "karto")),
        ("set", "karto", dict(expr="worried", gesture="sip")),
        ("sfx", "gulp"),
        ("wait", 1.3),
    ]),
]


def lines_by_character():
    out = {}
    for sc in EPISODE:
        for b in sc.get("beats", []):
            if b[0] == "say":
                out.setdefault(b[1], []).append((b[2], b[3].get("dir", "")))
    return out
