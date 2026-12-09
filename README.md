# bayu-projek — Bayu Vlog / Kos Bu Darmi (Pararel Story)

Produksi otomatis serial **Bayu Vlog (Kos Bu Darmi)** untuk channel YouTube **Pararel Story**
(`UCsYXONkxl1DxkmvkLUdhmnA`). Dipindah dari `kikiehhh/fb-auto-poster` branch `drama-yt` (9 Des 2026, t859u),
riwayat git ikut. Semua jalan sendiri di GitHub Actions — tidak butuh box Grok / Loki.

## Workflow

| File | Isi |
|---|---|
| `drama_yt.yml` | **1 · Plan** → **2 · Naskah & Suara** → **3 · Render & Fisika + QA produser** → **4 · Publikasi**, plus *Salin ke Drive review* (tidak memblokir) dan *Lanjut otomatis* (rantai). |
| `satpam.yml` | Tiap 10 menit: run macet > 340 menit dibatalkan & diulang, run gagal dicoba lagi (maks 3x/3 jam), rantai mati dihidupkan lagi. Tidak pernah memicu upload. |

Jadwal tayang Pararel Story (t871u, mulai 10 Des 2026), satu episode baru per serial per hari:

| WITA | UTC | Isi | Repo |
|---|---|---|---|
| 06:00 | 22:00 (hari sebelumnya) | episode Bayu baru | bayu-projek |
| 06:30 | 22:30 (hari sebelumnya) | Short dari episode Bayu pagi itu (momen hook terbaik, vertikal, link ke episode penuh) | bayu-projek |
| 19:00 | 11:00 | episode Nicol baru | nicolas-projek |
| 19:30 | 11:30 | Short dari episode Nicol itu | nicolas-projek |

Slot 18:00 dihapus. Di repo ini: unggah privat + `publishAt` 01:00 WITA, cek slot 06:00, Short 06:30, catch-up 06:50
& 08:20 (jendela Short sampai 12:00). Produksi 16:30 & 22:30 WITA (+ rantai terus-menerus). Episode yang selesai lebih dulu **ditahan** di release `drama-queue`
dan baru tayang di slotnya (YouTube `publishAt`, maks 5 jam sebelum slot). Produksi jalan terus sampai
`max_backlog` (default 4) episode jadi menunggu.

Anti dobel posting: upload hanya dari job Publikasi (grup concurrency `bayu-publish`), `published.json`
+ cek channel/judul di YouTube (`yt_guard.py`), rantai & satpam hanya memicu produksi. Episode yang ditarik
(`ep10`, `ep11`) tidak dihitung: nomor publik = internal dikurangi yang ditarik (`drama_auto_number.py`),
jadi internal `ep15` = **Eps. 13**.

## Tahap & percepatan (t859u)

- **Bank suara**: sebelum TTS, baris dicari di bank (`drama_assets/v3/voice_bank_manifest.json`, dibangun ulang
  tiap run). Baris pendek (≤5 kata: sapaan, teriakan, jawaban) cocok longgar per tokoh (tanda baca, huruf
  dipanjangkan, `nggak/gak`), penulis naskah diberi daftar frasa bank per tokoh. Bank bersama dari
  `drama-shared` masuk ke `audio/_shared/`. Suara tidak pernah dihapus (ditolak = pindah ke `rejected/`).
- **Render sekali jalan**: satu job render seluruh episode; pra-cek audio (`drama_yt.py --audio-only`)
  menemukan & mengisi jeda sunyi > 2,5 dtk **sebelum** 20 menit render frame (dulu ketahuan di akhir).
- **QA dilonggarkan**: ≤ 2 baris suara agak robot = peringatan (`producer_max_fail_lines`), jeda sunyi 3–6 dtk
  = peringatan (`qa_silence_hold_s`).
- **TTS pindah otomatis**: urutan model `gemini-2.5-flash-preview-tts` → `gemini-3.1-flash-tts-preview` →
  `gemini-2.5-pro-preview-tts` (env `DRAMA_TTS_MODELS`), tiap model memutar semua kunci; 429 = pasangan
  model+kunci di-cooldown sampai reset 16:00 WITA dan **disimpan** di `drama_auto/key_cooldown.json` supaya
  run berikutnya langsung melewatinya; 404 = model dilewati; 5xx = diulang. Kalau semua habis: **Edge TTS**
  gratis untuk baris ≤ 6 kata, ditandai di `drama_assets/v3/fallback_lines.json`. Tes: `pytest test_tts_fallback.py`.
- **Progres per tokoh** di log: `Bayu suara 3/12 OK (generated)`.

## Pembagian kunci Gemini (t867u)

| Repo | Kunci utama | Cadangan |
|---|---|---|
| bayu-projek | `GEMINI_API_KEY_2`, `_3`, `_6` (+ `_4`, `_5` bila ditambah) | semua kunci lain yang ada |
| nicolas-projek | `GEMINI_API_KEY_7`, `_8` (+ `_10`, `_11`) | semua kunci lain |
| rahasiadunia | `GEMINI_API_KEY`, `_9` (+ `_12`, `_1`) | semua kunci lain |

Atur di `drama_auto/config.json` → `tts_keys`.

## Cast bersama

Roster, sifat, tampilan, tempat (`bible.json`, `komplek.json`) dan gambar tokoh kanonik ada di
**kikiehhh/drama-shared** (`cast/`). Tiap run menyalinnya dulu (`tools/sync_shared.sh`). Ubah tokoh di
drama-shared; tokoh baru yang ditambahkan di sini ikut terkumpul ke drama-shared oleh workflow sinkronnya.

## Secrets

Sudah disalin dari fb-auto-poster: `GEMINI_API_KEY`, `_2`, `_3`, `_6`, `_7`, `_8`, `_9`, `GROQ_API_KEY`,
`OPENROUTER_API_KEY`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_HORROR_REFRESH_TOKEN`.
Belum ada (tambahkan di Settings → Secrets → Actions): `LOKI_GDRIVE_CLIENT_ID`, `LOKI_GDRIVE_CLIENT_SECRET`,
`LOKI_GDRIVE_REFRESH_TOKEN` (salinan Drive review riplexyz45), opsional `CHAIN_PAT` (fine-grained PAT,
Actions: read & write di nicolas-projek/rahasiadunia, untuk memicu proyek berikutnya), opsional
`GEMINI_API_KEY_4`, `_5`, `_10`, `_11`, `_12`.

## Arc berikutnya

Setelah arc hantu gedung tua (`arc_udin`, ep15–ep16) selesai, arc rumah sakit Iqbal (5 episode) dimasukkan
sebagai `premise_queue[0]` / `drama_auto/world/arcs.json` → `current` oleh penulis naskah. Sistem memakai
arc itu lebih dulu daripada bank arc.
