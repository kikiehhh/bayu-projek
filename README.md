# FB Auto-Poster (Rahasia dunia)

Setiap hari aplikasi ini mengambil satu video dari Pixabay, merapikannya ke format 9:16, menambah musik latar, lalu mengunggahnya ke Facebook Reels dan Story halaman **Rahasia dunia**.

Tema dipilih acak: luar angkasa, misteri, alam, dan laut.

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

- Biarkan **dry_run** tercentang untuk tes (unduh + ffmpeg + musik, **tidak** unggah ke Facebook).
- Hilangkan centang dry_run hanya jika Anda memang ingin mengunggah Reel + Story sekarang.

---

## Menjalankan di komputer sendiri

Perlu Python 3.10+ dan ffmpeg. Isi `config.json` (salin dari contoh di bawah) atau set env `FB_PAGE_TOKEN`, `PIXABAY_API_KEY`, dan `PAGE_ID`.

```json
{
  "page_id": "1541912895665344",
  "page_token": "",
  "pixabay_api_key": ""
}
```

```bash
python post_one.py --dry-run     # tes, tidak unggah
python post_one.py               # unggah satu Reel + Story
```

Video yang sudah diunggah tercatat di `posted.json` agar tidak diulang. Workflow akan meng-commit file ini kembali ke repo setelah jalan sukses.

Musik di folder `music/` berlisensi CC0 1.0 (katalog FreePD). Rincian: `music/LICENSES.txt`.

---

## Agar jadwal tidak dimatikan GitHub

GitHub menonaktifkan workflow terjadwal jika repositori tidak ada aktivitas selama 60 hari. Setiap jalan sukses meng-commit `posted.json` (jika ada id baru) dan `.github/last-run.txt`. Commit itu cukup agar jadwal tetap hidup.
