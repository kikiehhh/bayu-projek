# FB Auto-Poster (Rahasia dunia)

Setiap jadwal, aplikasi ini merakit **satu video asli 9:16 (~55–60 detik)** lalu mengunggahnya ke Facebook Reels dan Story halaman **Rahasia dunia**.

Isi setiap episode:

- **4–8 klip Pixabay** yang cocok dengan narasi, digabung jadi satu video vertikal
- **Narasi bahasa Indonesia** yang dalam, pelan, dan dramatis, dengan suara pria (Microsoft Edge TTS `id-ID-ArdiNeural`, rate `-13%`, pitch `-10Hz`, plus pemrosesan audio ringan). Ini gaya misteri, bukan kloning suara orang sungguhan. Naskah dibuka dengan hook seperti *Tahukah kamu...*
- **Teks di layar** (judul *Rahasia dunia* + caption yang sinkron dengan narasi), dan **dua outro** di akhir setiap video, diucapkan dengan suara yang sama: *Jika kamu tidak mengikuti Rahasia Dunia, mungkin kamu tidak akan menemui konten seperti ini lagi.* Lalu: *Jika kamu sudah mengikuti Rahasia Dunia, selamat, kamu akan berkembang setiap hari.*
- **Musik latar** yang dilemahkan saat suara narasi berbicara
- **Keterangan Facebook** memakai hook fakta tersebut

Tema dipilih acak: luar angkasa, misteri, alam, dan laut. Klip Pixabay dipilih dari kata kunci khusus tiap fakta (yang paling spesifik dulu), supaya gambar sesuai narasi; fakta tanpa cukup footage yang cocok dilewati. Bank fakta ada di `facts.json` (puluhan fakta akurat per tema, naskah sekitar 45–50 detik). Jika narasi gagal dibuat atau tidak terdengar di hasil mix (misalnya hanya musik), proses **dibatalkan** dan tidak ada unggahan ke Facebook. Fakta dan klip yang sudah dipakai tercatat di `posted.json` agar tidak diulang.

Jadwal di GitHub Actions (gratis, tanpa Grok):

- pukul **07.00 WITA** (23:00 UTC)
- pukul **20.00 WITA** (12:00 UTC)

---

## Yang perlu diisi di repositori (sudah disetel)

Di Settings → Secrets and variables → Actions:

- `FB_PAGE_TOKEN` (secret) — token halaman yang tidak kedaluwarsa
- `PIXABAY_API_KEY` (secret) — kunci API Pixabay
- `PAGE_ID` (variable) — `1541912895665344`

Jangan pernah menaruh token atau kunci di `config.json`, di README, atau di commit.

---

## Menjalankan manual

Di tab **Actions** → **Post to Facebook** → **Run workflow**:

- Biarkan **dry_run** tercentang untuk tes (unduh + narasi + ffmpeg + musik, **tidak** unggah ke Facebook).
- Hilangkan centang dry_run hanya jika Anda memang ingin mengunggah Reel + Story sekarang.

---

## Menjalankan di komputer sendiri

Perlu Python 3.10+, ffmpeg, dan font DejaVu Sans (di Ubuntu: `fonts-dejavu-core`). Isi `config.json` (salin dari contoh di bawah) atau set env `FB_PAGE_TOKEN`, `PIXABAY_API_KEY`, dan `PAGE_ID`.

```json
{
  "page_id": "1541912895665344",
  "page_token": "",
  "pixabay_api_key": ""
}
```

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python post_one.py --dry-run                 # tes, tidak unggah
.venv/bin/python post_one.py --dry-run --output test_upgrade.mp4
.venv/bin/python post_one.py                           # unggah satu Reel + Story
```

Di server Grok, perintah rutin tetap `python3 /workspace/fbreels/post_one.py` (skrip akan memakai `.venv` jika perlu).

Video/fakta yang sudah diunggah tercatat di `posted.json` agar tidak diulang. Workflow akan meng-commit file ini kembali ke repo setelah jalan sukses.

Musik di folder `music/` berlisensi CC0 1.0 (katalog FreePD). Rincian: `music/LICENSES.txt`.

---

## Agar jadwal tidak dimatikan GitHub

GitHub menonaktifkan workflow terjadwal jika repositori tidak ada aktivitas selama 60 hari. Setiap jalan sukses meng-commit `posted.json` (jika ada id baru) dan `.github/last-run.txt`. Commit itu cukup agar jadwal tetap hidup.
