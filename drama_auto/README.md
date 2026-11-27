# Bayu Vlog: serial otomatis di channel Pararel Story

Semua file di sini ada di branch **`drama-yt`** repo `kikiehhh/fb-auto-poster`. Workflow:
`.github/workflows/drama_yt.yml` ("Kos Bu Darmi (Pararel Story drama)"). Salinan file workflow ini
juga ada di `main`, karena GitHub hanya menjalankan jadwal (cron) dari branch default. Kodenya
selalu diambil dari `drama-yt`.

## Jadwal (WITA)
| Waktu | Job | Isi |
|---|---|---|
| 16:30 | produce | Naskah episode baru (LLM), suara Gemini (kuota reset 16:00), render, QA, thumbnail, lalu masuk antrean |
| 11:00 | publish | Upload 1 episode dari antrean ke Pararel Story |
| 19:00 | publish | Upload 1 episode dari antrean ke Pararel Story |

GitHub sering telat menjalankan cron sekitar 10-60 menit. Satu hari maksimal `episodes_per_day`
upload. Video yang sudah selesai render disimpan sebagai aset di release internal **`drama-queue`**
(pre-release). Metadatanya ada di `drama_auto/meta/epNN.json`.

## Panel kontrol: `drama_auto/config.json` (boleh diedit pemilik / Loki)
| Kunci | Arti |
|---|---|
| `enabled` | `false` = semua jadwal berhenti (produce dan publish) |
| `upload_enabled` | `false` = tetap produksi, tapi tidak upload |
| `episodes_per_day` | Batas upload per hari (default 2) |
| `publish_slots_wita` | Hanya informasi. Jam yang sebenarnya ada di cron workflow (lihat tabel di atas) |
| `ready_buffer_target` | Opsional, default 3. Produce berhenti kalau stok episode siap sudah sebanyak ini |
| `privacy` | `public` / `unlisted` / `private` |
| `playlist` | Nama playlist (dibuat otomatis kalau belum ada) |
| `main_cast` | Pemeran utama. Bayu = tokoh utama |
| `backup_cast_enabled` | Pemeran cadangan yang boleh dipakai penulis. Hapus id untuk menonaktifkan |
| `max_cast_per_episode`, `max_new_backup_per_episode`, `target_lines` | Batasan naskah |
| `sets_enabled` | Latar yang boleh dipakai |
| `premise_queue` | Daftar ide episode, dipakai berurutan. Yang sudah dipakai dicatat di `state.json`, jadi tinggal tambah baris baru |
| `notes_for_writer` | Aturan gaya / cerita untuk penulis otomatis |
| `tts_keys`, `tts_max_requests_per_run` | Nama secret kunci Gemini (bukan nilainya) dan batas request suara per run |

Jangan menaruh token atau kunci apa pun di file ini. Semua kunci tetap di GitHub Secrets.

## File lain
| File | Isi |
|---|---|
| `roster.json` | Profil semua pemeran plus suara Gemini tetap per karakter. Jangan ganti suara karakter yang sudah tampil |
| `episodes_log.json` | Log kontinuitas (ringkasan, cliffhanger, fakta). Penulis membaca episode terakhir supaya cerita nyambung |
| `episodes/epNN.json` | Naskah hasil LLM. Boleh diedit sebelum suaranya dibuat (selama status masih `script`) |
| `published.json` | Daftar video yang sudah di-upload. Dipakai juga untuk mencegah upload ganda |
| `requests/*.json` | Pemicu manual. Commit file berisi `{"task": "publish", "episode": "ep03"}`, atau `{"task": "produce", "mode": "full/plan/selftest"}` |

## Cara kerja suara (hemat kuota)
- Tiap karakter punya satu suara bawaan Gemini yang tetap (bukan kloning).
- Satu request suara berisi maksimal 7 baris, lalu dipotong per kalimat dan dicek dengan Whisper.
- Baris yang sudah jadi disimpan di `drama_assets/v3/audio/epNN/` dan di-commit, jadi kalau kuota
  habis, run berikutnya lanjut dari situ.
- Render hanya jalan kalau semua baris sudah ada (`--strict`). Tidak pernah ada suara robot atau
  placeholder.

## Keamanan upload
- Hanya memakai `YT_CLIENT_ID`, `YT_CLIENT_SECRET` dan `YT_HORROR_REFRESH_TOKEN` (token Pararel Story).
- Channel guard: upload dibatalkan kalau token bukan channel `UCsYXONkxl1DxkmvkLUdhmnA`
  (@pararelstory). Tidak pernah memakai token Rosa atau Kids.
- Anti dobel: dicek lewat `published.json` dan judul video yang sudah ada di channel.
- Thumbnail kustom butuh channel yang sudah terverifikasi (youtube.com/verify). Selama belum
  terverifikasi, upload tetap jalan dan thumbnail dicoba lagi otomatis tiap run publish.

## Mematikan / menyalakan
- Berhenti total: set `"enabled": false` di `config.json`, lalu commit ke `drama-yt`.
- Hanya stop upload: set `"upload_enabled": false`.
- Jadwal dimatikan permanen: hapus/comment baris `schedule` di `.github/workflows/drama_yt.yml` di branch `main`.
