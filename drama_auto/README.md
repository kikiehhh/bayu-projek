# Bayu Vlog: serial otomatis di channel Pararel Story

Semua file di sini ada di branch **`drama-yt`** repo `kikiehhh/fb-auto-poster`. Workflow:
`.github/workflows/drama_yt.yml` ("Kos Bu Darmi (Pararel Story drama)"). Salinan workflow juga ada di
`main`, karena GitHub hanya menjalankan jadwal (cron) dari branch default. Kodenya selalu diambil dari `drama-yt`.
Kalau mengubah jadwal/workflow, ubah **kedua** salinan (main dan drama-yt).

## Cara kerja singkat
1. **Cerita berbentuk ARC**: tiap cerita 3-4 episode yang nyambung, lalu TAMAT sebelum cerita baru dimulai
   (episode terakhir arc berakhir dengan layar "TAMAT", bukan "BERSAMBUNG").
2. Tiap episode **4-7 menit**. Dialog sengaja hemat (26-34 baris, sekitar 7 request suara), sisa durasi diisi adegan
   *silent*: reaksi, jalan, gag visual, Hantu Kenari, caption lucu, latar baru (pasar, kampus, gedung tua, dst.).
3. Tiap hari: **2 episode** dan **1 Short/Reel** (dipotong dari momen lucu episode yang sudah tayang, tanpa suara baru).
4. **Dunia + ingatan** di `drama_auto/world/`. Karakter ingat kejadian lalu karena penulis (Gemini) membaca
   `bible.json` setiap kali menulis, dan file itu diperbarui otomatis setelah tiap episode.
5. Stok cerita: `world/arc_bank.json` (banyak arc siap pakai). Kalau stok menipis (kurang dari 3), Gemini
   membuat arc baru dari `bible.json`. Kalau semua habis, arc lama dipakai lagi sebagai "Musim Baru". Jadi bisa jalan bertahun-tahun tanpa diurus.

## Jadwal (WITA)
| Waktu | Job | Isi |
|---|---|---|
| 16:30 | produce | Produksi utama setelah kuota suara Gemini reset 16:00: naskah (sesuai arc), suara, render, QA, thumbnail, potong Short, masuk antrean |
| 22:30 | produce | Produksi lanjutan: lanjutkan naskah/suara/render yang belum selesai supaya episode jam 06:00 sudah ada di antrean. Kalau stok sudah penuh, job langsung selesai |
| 06:00 | publish | Upload episode 1 |
| 18:00 | publish | Upload **Short** (cuplikan lucu/teaser dari episode yang sudah tayang, deskripsi berisi link episode lengkap) |
| 19:00 | publish | Upload episode 2 |
| 06:20–09:20 dan 18:20–22:20 | publish | Catch-up tiap xx:20: hanya terbit kalau slot sudah lewat dan belum terisi (GitHub sering telat/menghilangkan cron) |

Produksi 2 episode butuh sekitar 35-40 menit runner. Stok siap (`ready_buffer_target`) dijaga 3 episode.
Watermark channel "Pararel Story" (kecil, semi-transparan, pojok kanan atas) dibakar ke setiap episode dan Short saat render. Tidak menimpa subtitle (bawah) atau lencana seri "BAYU VLOG" (kiri atas).

## Panel kontrol: `drama_auto/config.json` (boleh diedit pemilik / Loki)
| Kunci | Arti |
|---|---|
| `enabled` | `false` = semua jadwal berhenti (produce dan publish) |
| `upload_enabled` | `false` = tetap produksi, tapi tidak upload |
| `episodes_per_day`, `shorts_per_day` | Batas upload per hari (default 2 dan 1) |
| `publish_slots_wita`, `short_slot_wita` | Jam slot untuk logika catch-up. Jam cron sebenarnya ada di workflow |
| `ready_buffer_target` | Produce berhenti kalau stok episode siap sudah sebanyak ini (default 3) |
| `privacy` | `public` / `unlisted` / `private` |
| `main_cast`, `backup_cast_enabled` | Pemeran utama dan cadangan yang boleh dipakai penulis. Hapus id untuk menonaktifkan |
| `max_cast_per_episode`, `max_new_backup_per_episode`, `target_lines` | Batasan naskah (target_lines = jumlah baris dialog) |
| `sets_enabled` | Latar yang boleh dipakai (lihat daftar di bawah) |
| `premise_queue` | **Ide cerita dari pemilik.** Tulis satu kalimat ide; dipakai sebagai arc berikutnya begitu arc yang berjalan tamat. Kosong = ambil dari bank |
| `notes_for_writer` | Aturan gaya / cerita untuk penulis otomatis |
| `tts_keys`, `tts_keys_disabled`, `tts_max_requests_per_run` | Urutan prioritas kunci Gemini (nama secret, bukan nilainya), kunci yang dimatikan, batas request suara per run |
| `alert_on_failure` | `true` = masalah dilaporkan sebagai GitHub issue |

Jangan menaruh token atau kunci apa pun di file ini. Semua kunci tetap di GitHub Secrets.

## Dunia & ingatan: `drama_auto/world/`
| File | Isi |
|---|---|
| `bible.json` | Latar dunia, daftar tempat (id = latar di renderer), Hantu Kenari, ingatan & keinginan tiap karakter, hubungan antar karakter, garis waktu kejadian, running gag. Boleh diedit: tambah tempat, ubah hubungan, tambah ingatan |
| `arc_bank.json` | Bank arc: `title`, `eps` (3 atau 4), `logline`, `beats` (rencana tiap episode), `sets`. Tambah arc baru dengan menyalin bentuknya |
| `arcs.json` | Status: arc yang berjalan (`current`, `eps_done`), arc yang sudah tamat, arc yang sudah dipakai. Ubah `current` ke `null` untuk memaksa arc baru mulai di episode berikutnya |

Latar tersedia: `kos_teras`, `kamar_bayu`, `dapur_kos`, `gudang`, `jemuran` (atap), `gang_kos`, `pos_ronda`, `warung_kopi`,
`warung`, `ruang_tamu`, `jalan`, `pasar`, `kampus`, `kelurahan`, `taman`, `gedung_tua`.
Tempat kota baru (BT-49, siang & malam): `puskesmas`, `rumah_sakit`, `mall`, `stasiun`, `pantai`, `alun_alun`, `kafe`,
`minimarket`, `sawah`, `studio_podcast`, `sekolah_sma`, `pasar_malam`, plus `danau_diamond`, `pemancingan`, `pom_bensin`,
`warkop_pinggir`, `cuci_mobil` dan peta `peta_kota`. Catatan tiap tempat ada di `world/bible.json` (`places`).

Karakter hantu: **Hantu Kenari** (hantu putih lucu, tanpa suara) muncul lewat langkah silent `ghost`.

## Kunci Gemini & kuota suara (otomatis)
- Semua secret bernama `GEMINI_API_KEY`, `GEMINI_API_KEY_2`, `GEMINI_API_KEY_3`, ... `GEMINI_API_KEY_<N>` **otomatis dipakai**
  (step "Collect Gemini keys" di workflow, lalu `drama_keys.py`). Menambah kunci akun lain = cukup tambah secret dengan nama itu,
  tanpa mengedit kode. Kunci dipakai bergiliran: kalau satu kena limit harian (429), pindah ke kunci berikutnya.
- Suara hanya Gemini (suara bawaan per karakter, bukan kloning). Tidak ada suara robot cadangan: kalau kuota habis semua,
  episode **ditunda** dan dilanjutkan di run berikutnya. Baris yang sudah jadi disimpan di `drama_assets/v3/audio/epNN/`.
- QA bisikan: baris yang tidak ditandai "bisik" tapi terdengar berbisik dibuang dan dibuat ulang sendirian. Render hanya jalan
  kalau semua baris ada (`--strict`).

## Musik latar (BT-49): banyak lagu, berganti-ganti
Underscore diambil dari perpustakaan `drama_bgm.py` (lagu CC0 FreePD yang sudah ada + loop orisinal `bgm_*` dari `drama_bgm_synth.py`, tanpa musik berhak cipta). Tiap mood (comedy, tense, sad, romantic, action, chill, night, fishing, mystery, daydream) punya beberapa lagu. Pemilih mencocokkan mood scene (set, waktu, kata kunci, atau `score_mood`) dan **tidak mengulang lagu yang sama** di 6 episode terakhir kanal itu (Pararel dan Komplek Diamond tercatat terpisah di `bgm_state.json`). Scene berturut-turut dengan mood yang sama tetap memakai lagu yang sama supaya mix-nya menyambung. Cue DJ Suzuki (`dj_*`) tidak masuk rotasi underscore. Kalau naskah sudah mengisi `music` (termasuk string kosong = tanpa musik), itu yang dipakai.

## Produser (BT-49): suara & aktivitas dinilai sebelum boleh tayang
Setelah suara selesai dan sebelum render, `drama_producer.py` menilai **setiap baris suara**:
- Gemini audio memberi nilai kealamian 1-10 (lulus >= 6) dan menandai suara robot, datar, atau emosi yang salah.
- Prosodi dihitung: variasi nada (semitone), rentang nada, variasi volume, ritme.
- Whisper ASR mengecek suara terpotong atau tidak jelas.
- Placeholder/Edge dikenali.

Baris yang gagal dipindah ke `rejected/` (tidak pernah dihapus), lalu dibuat ulang satu per satu dengan arahan akting yang lebih kuat. Maksimal 2 putaran dan `producer_tts_budget` request TTS per episode, supaya kuota run 16:30/22:30 tidak habis.

Aktivitas di naskah (mancing, makan, ngopi, nyetir, main HP, main game, nyapu, masak) dicek ke timeline rig. Yang belum ada dipasang otomatis (`acts`). Setelah render, frame di jendela aktivitas dicek Gemini vision.

Hanya verdict **ACCEPT** yang boleh masuk antrean upload. Kalau masih gagal, episode **HOLD** dan muncul issue alert. Kalau penilai Gemini tidak tersedia, episode **ditunda**, tidak di-upload buta. Laporannya ada di `drama_out/<id>_producer.json` dan `.txt`. Config: `producer_enabled`, `producer_judge`, `producer_vision`, `producer_tts_budget`, `tts_lines_per_request`.

## File lain
| File | Isi |
|---|---|
| `roster.json` | Profil semua pemeran plus suara Gemini tetap per karakter. Jangan ganti suara karakter yang sudah tampil |
| `episodes_log.json` | Log kontinuitas (ringkasan, cliffhanger, fakta, arc) |
| `episodes/epNN.json` | Naskah hasil Gemini. Boleh diedit sebelum suaranya dibuat (selama status masih `script`) |
| `meta/epNN.json`, `meta/short_epNN.json` | Judul/deskripsi/tag episode dan Short |
| `published.json` | Daftar video yang sudah di-upload. Dipakai juga untuk mencegah upload ganda |
| `requests/*.json` | Pemicu manual. Commit `{"task": "publish", "episode": "ep04"}` atau `{"task": "produce", "mode": "full/plan/selftest"}` |

## Kalau ada masalah
- Masalah dilaporkan otomatis sebagai **GitHub issue** berlabel `drama-yt-alert` (produksi gagal, upload gagal, naskah gagal,
  produksi macet 2 run berturut-turut, slot upload kosong). Satu topik = satu issue (komentar baru maksimal sekali per 20 jam).
- Kuota suara habis bukan error: otomatis ditunda. Kalau sering terjadi, tambah kunci `GEMINI_API_KEY_N`.
- Thumbnail kustom butuh channel terverifikasi (youtube.com/verify); sebelum itu upload tetap jalan dan thumbnail dicoba ulang otomatis.

## Biaya & batas
- Repo ini private, jadi menit GitHub Actions terbatas (paket Free 2000 menit/bulan). Satu episode sekitar 15-18 menit runner.
  Kalau menit hampir habis, kurangi `episodes_per_day` atau `ready_buffer_target`, atau pindahkan repo ke publik/paket berbayar.
- Hanya memakai `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_HORROR_REFRESH_TOKEN` (token Pararel Story) dengan channel guard
  `UCsYXONkxl1DxkmvkLUdhmnA`. Tidak pernah memakai token Rosa atau Kids. Video yang sudah tayang tidak pernah diubah.

## Mematikan / menyalakan
- Berhenti total: `"enabled": false` di `config.json`, commit ke `drama-yt`.
- Hanya stop upload: `"upload_enabled": false`.
- Jadwal dimatikan permanen: hapus/comment baris `schedule` di `.github/workflows/drama_yt.yml` di branch `main`.

## Pengaman anti-konten-massal (3 Des 2026)
`drama_publish.py` memanggil `yt_guard.py` sebelum upload: judul/deskripsi/tag dibanding 30 upload terakhir, batas harian (maks 2 episode + 2 Short, total 3), sidik jari video+audio (duplikat diblokir), jeda acak 0-150 dtk untuk run terjadwal, dan label konten AI (`containsSyntheticMedia=true`). Gagal-terbuka: error infrastruktur tidak menghentikan upload.
