import time, sys, os
from drama_v3_tts import tts
ST = ("Kamu ibu kos Jawa berumur lima puluh dua tahun yang galak dan berwibawa. Suaramu penuh, matang, "
      "rendah dan tegas seperti ibu-ibu yang disegani; nadanya marah dan menyindir tapi terkendali, "
      "TIDAK melengking, TIDAK cempreng, TIDAK menjerit; ngomel sambil menahan marah dengan suara dada yang rendah dan berat. Bicara natural seperti ibu kos Indonesia asli yang lagi ngomel. "
      "Ucapkan persis kalimat ini saja:")
LINE = "Bayu! Token listrik bunyi lagi! Kamu nyalain lampu syuting semalaman, ya?! Bulan ini bayar listrik dobel!"
key = os.environ.get("KEYVAR", "GEMINI_API_KEY_3")
for v in sys.argv[1:]:
    out = f"d3{os.environ.get('TAG','')}_{v}.wav"
    if os.path.exists(out): continue
    ok = tts(f"{ST}\n{LINE}", v, out, keyvar=key)
    if not ok: break
    time.sleep(8)
