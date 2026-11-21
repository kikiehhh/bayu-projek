# Setup TikTok untuk Rahasia Dunia

Dokumen ini merangkum status, teks formulir review yang siap disalin, dan langkah yang hanya bisa dilakukan pemilik akun. Jangan commit token, Client Secret, atau URL callback yang berisi `code=`.

## Status saat dokumen ini ditulis (21 Nov 2026, WITA)

- Aplikasi produksi ('tiktik') masih Draft, jadi login produksi ditolak (`unauthorized_client` / `client_key`). Sekarang yang dipakai adalah **Sandbox**: `TIKTOK_CLIENT_KEY` / `TIKTOK_CLIENT_SECRET` di GitHub sudah diisi nilai sandbox (21 Nov 2026). Nilai produksi disimpan terpisah sebagai `TIKTOK_PROD_CLIENT_KEY` / `TIKTOK_PROD_CLIENT_SECRET`. Tidak ada nilai yang dicetak di sini.
- `TIKTOK_REFRESH_TOKEN` **belum** ada. Login OAuth belum selesai, jadi unggahan otomatis masih mustahil.
- Status audit Content Posting API di portal tidak bisa dicek tanpa login ke [TikTok for Developers](https://developers.tiktok.com/apps). Dari sisi repo: belum ada token, dan kode lama masih mencoba `PUBLIC_TO_EVERYONE` (itu akan ditolak sebelum audit). Artinya aplikasi hampir pasti masih **unaudited**.
- Situs publik untuk OAuth dan verifikasi URL sudah hidup:
  - Situs: https://kikiehhh.github.io/
  - Login (sandbox, buka URL ini): https://kikiehhh.github.io/tiktok/?v=20261121s
  - Callback: https://kikiehhh.github.io/callback/
  - Privasi: https://kikiehhh.github.io/privacy.html
  - Ketentuan: https://kikiehhh.github.io/terms.html
- Kode unggahan sekarang ada di `tiktok_upload.py`, **dimatikan secara default**. Baru jalan jika `TIKTOK_ENABLED=1` dan refresh token sudah diisi. Default privasi: `SELF_ONLY`. Unggahan publik ditahan sampai `TIKTOK_AUDITED=1`.
- Mode unaudited **bisa dipakai sekarang** (setelah login OAuth): hanya post private (`SELF_ONLY`), akun TikTok harus dalam mode Private saat posting, maksimal 5 pengguna per 24 jam. Untuk menayangkan ke publik nanti, pemilik akun harus mengubah akun jadi publik lalu mengubah privasi tiap video ke "Everyone", atau menunggu audit lolos.
- Audit untuk post publik berisiko ditolak. Pedoman TikTok menolak "utility tool to help upload contents to the account(s) you or your team manages" dan aplikasi untuk private/personal use. Situs kita sendiri saat ini juga menyebut alat ini privat. Jangan ubah teks situs agar seolah-olah ini produk publik jika faktanya bukan.

Dokumen resmi:

- [Content Sharing Guidelines](https://developers.tiktok.com/doc/content-sharing-guidelines)
- [Direct Post](https://developers.tiktok.com/docs/en/content-posting-api-reference-direct-post)
- [App Review Guidelines](https://developers.tiktok.com/docs/en/app-review-guidelines)

## Alur login (setelah langkah di bawah selesai)

1. Pastikan akun TikTok **Rahasia Dunia** sedang **Private**.
2. Buka https://kikiehhh.github.io/tiktok/?v=20261121s dan login dengan akun target sandbox, izinkan cakupan `user.info.basic`, `video.upload`, dan `video.publish`.
3. Setelah diarahkan ke `https://kikiehhh.github.io/callback/`, salin **seluruh URL** di address bar (ada `code=` dan `state=rd1`) dan kirim ke Bao. Jangan bagikan URL itu di tempat publik; kodenya sekali pakai.
4. Bao menukar kode itu lewat `python tiktok_oauth.py exchange 'URL_CALLBACK'` setelah Client Key/Secret tersedia di `secrets/tiktok_client.json` (gitignore) atau env, lalu memasang `TIKTOK_REFRESH_TOKEN` sebagai GitHub secret tanpa menampilkan nilainya.
5. Unggahan tetap mati sampai variabel repositori `TIKTOK_ENABLED=1` disetel dengan sadar. Jangan nyalakan flag itu sebelum refresh token aman dan akun masih Private.

## Teks formulir review (siap tempel, bahasa Inggris)

Pakai ini hanya jika memutuskan mengajukan audit untuk post publik. Teks ini jujur tentang merek Rahasia Dunia; tidak menjamin lolos.

**App name:** Rahasia Dunia

**Website URL:** https://kikiehhh.github.io/

**Privacy Policy URL:** https://kikiehhh.github.io/privacy.html

**Terms of Service URL:** https://kikiehhh.github.io/terms.html

**Redirect URI:** https://kikiehhh.github.io/callback/

**App description (visible to users):**

Rahasia Dunia publishes original short educational videos in Indonesian about the natural world, science, history, and space. The app lets the Rahasia Dunia creator sign in with TikTok, preview a finished vertical video, choose audience and interaction settings, disclose commercial content if needed, and publish that video to their TikTok account through the Content Posting API.

**How we use user.info.basic:**

We call the basic user and creator-info endpoints so the publish screen can show the creator's nickname and the privacy options allowed for that account. We do not use this data for advertising or share it with third parties.

**How we use video.publish (Direct Post):**

After the creator previews the video, selects a privacy level from the options returned by creator_info/query (no default value), optionally enables comments, Duet, or Stitch, completes commercial-content disclosure if they turn that toggle on, and explicitly confirms "By posting, you agree to TikTok's Music Usage Confirmation," we initialize a Direct Post and upload the video file. Until the app is audited, posts are SELF_ONLY to a private account.

**How we use video.upload:**

Requested as a fallback so a video can be sent to the creator's TikTok inbox for manual finishing if Direct Post is unavailable. The creator still reviews the content in the TikTok app before publishing.

**Intended audience / intended use:**

The app publishes original Rahasia Dunia videos created by us (original scripts and narration, licensed stock footage). It does not scrape or copy arbitrary third-party posts onto TikTok.

**Note to the submitter:** TikTok may still reject this because the current site describes a private publishing tool. If you submit, do not invent a fake multi-user product. A demo video of the real end-to-end login + preview + consent + publish flow is required (up to 50 MB). That recording should be made after OAuth works, not from a mock.

## X (rencana berikutnya) dan Instagram

**X (video post):** API X sekarang pay-per-use (tier Basic/Pro lama sudah tidak dijual). Tarif resmi yang tercatat sekitar 10 Nov 2026: membuat post **USD 0,015**; post yang berisi URL **USD 0,20**; metadata media **USD 0,005**. Halaman harga resmi tidak merinci biaya upload media; di forum developer ada laporan bahwa inisialisasi upload juga dihitung sebagai PostCreate, jadi satu post video bisa sekitar **USD 0,03**. Dua video per hari tanpa tautan di caption kira-kira beberapa sen per hari; kalau caption berisi tautan (misalnya ke YouTube), biayanya melonjak. Cek ulang di [harga API X](https://docs.x.com/x-api/getting-started/pricing) sebelum bayar. Yang dibutuhkan nanti: akun developer di developer.x.com, aplikasi dengan `tweet.write`, OAuth ke akun X Rahasia Dunia, lalu unggah chunked video dan `POST /2/tweets`.

**Instagram Reels:** Pengunggahnya sudah ada di `ig_upload.py`, dimatikan secara default (`IG_ENABLED` belum aktif), dan tidak akan memposting sampai flag itu dinyalakan. Token halaman Rahasia dunia masih valid (tipe PAGE, akses data sampai sekitar 17 Feb 2027 WITA), tetapi **belum ada Instagram professional account yang terhubung ke halaman**, dan token saat ini **tidak** punya izin `instagram_basic` / `instagram_content_publish`. Izin yang sudah ada: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `business_management`, `publish_video`. Langkah pemilik akun: buat atau ubah akun IG menjadi Professional (Creator/Business), tautkan ke halaman Rahasia dunia, tambahkan izin Instagram di aplikasi Meta "Ize", pastikan Redirect URI `https://kikiehhh.github.io/callback/` terdaftar di Facebook Login, lalu buka URL dari `python ig_oauth.py url` dan kirim seluruh URL callback ke Bao. Untuk akun sendiri, Standard Access biasanya cukup tanpa App Review. Alur unggah: container `media_type=REELS` (URL publik atau rupload resumable), polling `status_code` sampai `FINISHED`, lalu `media_publish`. Batas sekitar 50 post per 24 jam. Lihat [Content Publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing).
