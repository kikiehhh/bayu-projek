import time, sys, os
from drama_v3_tts import tts
ST = {
 "darmi": "Kamu ibu kos Jawa umur lima puluhan yang galak dan judes. Suaramu rendah, berat, tebal, tegas dan berwibawa; nadanya marah dan menyindir tapi TIDAK melengking dan TIDAK menjerit. Bicara natural seperti ibu-ibu Indonesia asli yang lagi ngomel. Ucapkan persis kalimat ini saja:",
 "karto": "Kamu bapak-bapak Jawa umur hampir enam puluh, santai, kalem, suka bercanda, suaranya agak serak dan hangat. Bicara pelan, santai, natural seperti bapak-bapak Indonesia asli. Ucapkan persis kalimat ini saja:",
 "bayu": "Kamu cowok Indonesia umur dua puluh dua, anak kos dan vlogger yang banyak alasan; panik tapi sok yakin, bicara cepat, santai, logat Jakarta, natural seperti anak muda Indonesia asli. Ucapkan persis kalimat ini saja:",
 "dewi": "Kamu cewek Indonesia umur dua puluh tiga, anak kos yang kepo dan suka bergosip; ceria, ekspresif, bicara cepat, logat Jakarta, natural seperti cewek Indonesia asli. Ucapkan persis kalimat ini saja:",
}
L = {
 "darmi": "Bayu! Token listrik bunyi lagi! Kamu nyalain lampu syuting semalaman, ya?! Bulan ini bayar listrik dobel!",
 "karto": "Sabar to, Bu... marah-marah terus, nanti darah tingginya kumat. Perkututku aja kalem, lho.",
 "bayu": "Sumpah, Bu, bukan saya! Lampu saya udah mati dari jam sembilan. Paling juga... kulkasnya Mbak Dewi!",
 "dewi": "Ih, kok aku sih? Eh, tapi semalem aku denger suara aneh dari gudang belakang... ngung, ngung, gitu.",
}
for spec in sys.argv[1:]:
    cid, voice = spec.split(":")
    out = f"f_{cid}_{voice}.wav"
    if os.path.exists(out): continue
    tts(f"{ST[cid]}\n{L[cid]}", voice, out, keyvar="GEMINI_API_KEY_2")
    time.sleep(6)
