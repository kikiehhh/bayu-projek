# Master V4 (23 Des 2026) — arahan aktif Bos

- Semua berlari ke kanan dari kejaran Pocong, lalu masuk dua pintu cabang: Bayu–Suzuki pintu kiri, Nicol–Iqbal pintu kanan. Kedua lorong paralel bergerak ke kanan menuju satu gudang jenazah.
- Bayu branch (legacy ID west) 11000px, tall wardrobe lockers 2620/3350/5530, Honde window 5980–6430, tray 6585, corner 6900, ward 9150, morgue 10590. Nico branch (legacy ID east) tetap 5600px. Nama ID historis bukan arah lari di layar.
- Bayu22 V11: 10 detik musik Honde dengan vokal Mandarin demo yang disetujui, hanya second chase, Bayu belum kenal Honde sampai Suzuki mengenalkan. Pintu loker tinggi, IK free hand 6.1px max, 126 preflight frames pass zero Gemini. Render run 51196261669.
- B23/24/N9 script continuity patched rightward approach and left return after rescue; 41/98/98 visual preflight passed. Nicol6 existing shared split must still be visually adapted to actual new branch entrances before release; don't publish old split. Do not modify published Bayu21 without specific request.
- Active reference Box V4 diagram 15 and strip 16, JSON v4 and guide. Prior V3 orientation below is historical, not current.

---

# Denah Master Pararel Story — v1, 22 Desember 2026 (WITA)

Gunakan denah yang sama untuk setiap episode dan sudut pandang. Jangan membuat ulang lokasi atau memindah pintu secara acak. Lokasi baru didaftarkan dengan ID tetap.

## Rumah sakit Harapan Kota
- **Lobi**: tempat empat tokoh mulai terpisah; pintu darurat mengarah ke parkir belakang.
- **Lorong kiri / west**: Bayu dan Mas Suzuki menyusur sayap laundry setelah berpisah. Latar horizontal 5600 px; kamera 1920×1080. Tangga darurat dekat lobi, pintu kuning, pintu servis, bangsal anak, gudang jenazah.
- **Lorong kanan / east**: Nicol dan Iqbal menyusur sayap servis setelah berpisah. Latar horizontal 5600 px; tangga darurat, bangsal Mawar, pintu servis, gudang jenazah.
- Kedua lorong memiliki ujung yang terhubung ke **gudang kamar mayat yang sama**, tidak dua ruangan terpisah. Lemari/stiker bintang biru, satu sepatu kiri Udin terlempar di lantai, Udin pingsan di loker. Saat dibuka Udin terlihat di dalam, disadarkan, kemudian memakai sepatu kiri dengan tindakan visual. Sesudah itu dua sepatu lengkap; tidak hilang lagi.
- Dalam gedung tetap 90% gelap setelah lampu mati. Cahaya senter/HP hanya di area yang disorot; baru terang ketika sudah keluar.
- Kamera samping, ukuran karakter tetap, pengambilan gambar tidak acak. Pegang gagang pintu dan gerakan daun pintu perlu terlihat dan serempak. Adegan yang belum lulus pemeriksaan tetap ditahan.

## Komplek Gang Kenari
Gunakan peta asli `komplek_map`: jalan angkot → gang dan tangga → deret rumah; bangunan bertingkat memiliki tangga nyata. Warung, pos ronda, WC umum, rumah, sekolah, musala, bengkel, sungai, pemakaman dan rumah angker adalah lokasi tetap. Tidak ubah nama/pemilik/posisi tanpa keputusan cerita. Aset kota lain telah terdaftar; hubungan fisik antar lokasi baru tidak boleh dikarang oleh renderer.

## Berkas gambar
01 denah hubungan RS; 02 lorong kiri; 03 lorong kanan; 04 Gang Kenari; 05 ruangan RS. Preview sengaja terang agar detail pintu terlihat; bukan pencahayaan episode. Master-Lokasi-v1.json adalah struktur lokasi, pintu, dan koneksi yang sama di GitHub; saat ini perpindahan harus diarahkan naskah. Modul baru diuji tanpa Gemini; render video lengkap masih memerlukan QA dan tidak otomatis dianggap siap tayang.

Repo: kikiehhh/bayu-projek & kikiehhh/nicolas-projek. Jadwal tayang tetap satu video per hari jam 06.00 WITA bergantian. Jangan ubah izin publikasi, API cadangan, atau video lama hanya karena denah diperbarui.

## Perluasan v2 — stok untuk arc masa depan
- Sayap cadangan RS (ID `stock`, set `rs_lorong_cadangan`) tersambung dari arah IGD di lobi. Strip 9.200 px. Pintu tetap di x=90 (lobi), 920 (IGD), 1840 (suster), 2760 (pasien), 3680 (operasi), 4600 (farmasi), 5520 (lab), 6440 (radiologi), 7360 (staf), 8280 (gudang medis). Gudang medis bukan gudang kamar mayat Udin. Ruang baru siap sebagai latar, namun aksi khusus (mis. pintu, alat medis) tetap harus dirancang dan diuji per naskah.
- Jalan Angkot Kenari (ID `jalan_master`, set `kenari_jalan_master`) 8.000 px: Warung Bu Ningsih, Pos Ronda, pintu masuk gang, WC Umum. Teras rumah (ID `teras_master`, set `kenari_teras_master`) 12.000 px: urutan Bayu, Udin, Suzuki, Darmi, Pak RT, Bu Yati tidak berubah. Tangga dari gang di tengah. Kendaraan muncul dari layer dinamis, bukan gambar ulang acak.
- Prop alami RS selalu berada di koordinat dunia tetap: brankar/kursi roda/kursi tunggu, pipa menetes, genangan, bercak lembap. Tidak menutupi pintu atau lantai karakter. Efek air hanya visual bila tidak ada bunyi di naskah.
- Gambar 06–08: denah cabang baru, lorong panjang dan 9 ruangan. Gambar 09–10: dua strip kampung. Gambar 11–13: tiga strip RS dengan properti tetap. Gambar baru memperjelas aset lama tanpa memindahkan struktur utama.
- Gunakan Master-Lokasi-v2.json sebagai versi data lengkap, bukan menggabungkan denah v1 secara acak. Lokasi terdaftar dan render sampel diuji tanpa Gemini. Integrasi masing-masing episode dan publikasi harus lolos QA; belum menyatakan seluruh video baru selesai.

## Koreksi terakhir Bos — 22 Desember, 21.52 WITA
Bayu/Suzuki lari ke cabang kiri dan Nicol/Iqbal ke cabang kanan saat berpisah; narasi sesudahnya mengikuti cabang yang benar sampai gudang kamar mayat. Ara dan Tuyul sama-sama setinggi kira-kira pinggang/bagian atas celana orang dewasa ketika berdiri pada garis lantai yang sama, bukan sekadar kecil karena perspektif kamera. Tuyul berlari dengan kaki menapak, menoleh/mengejek sejenak sambil mengangkat kunci; beri bunyi pendek "cit-cit-cit" seperti mencicit ketika kejadiannya terlihat, bukan suara acak. Klimaks kejaran harus jelas sampai kunci kembali ke Suzuki; jangan menambah dialog atau memakai kuota Gemini jika efek sederhana sudah cukup. Ini patokan koreksi, bukan klaim hasil render penuh.

## Koreksi Bayu 22 terakhir, setelah review sampel
Dua kejaran, bukan satu: (1) Tuyul kecil mencicit sambil membawa kunci, Bayu dan Suzuki mengejar cukup jauh; Suzuki kecapekan; Tuyul benar-benar lolos masih bersama kuncinya. (2) Keduanya menyusuri lorong dan mencari dengan senter; Tuyul terlihat kembali, dikejar sekali lagi, baru menjatuhkan kunci secara terlihat. Suzuki mengambil, memperlihatkan, memasukkan kunci ke celana. Setelah itu keduanya lanjut ke arah gudang kamar mayat lewat cabang kiri. Jangan render versi satu kejaran yang sudah superseded. Gunakan suara mencicit lokal dan pakai ulang dialog sebelumnya; tiga tambahan dialog yang diperlukan untuk kelelahan/pencarian/reappearance boleh menggunakan Gemini biasa setelah visual lolos; dua API cadangan jangan dipakai otomatis.

## Koreksi Honde terakhir (menggantikan usulan Honde pada kejaran pertama)
Kejaran pertama tetap gagal: Tuyul kabur bersama kunci, Suzuki kelelahan, Bayu/Suzuki mencari. Honde baru melintas di kejaran kedua, hanya kelihatan dari balik kaca jendela dengan musik Cina full bass asli buatan produksi sebelumnya. Bass datang dari luar, Tuyul kaget dan kejedot dinding yang terlihat; kunci mental dan mendarat, Tuyul kabur tanpa kunci, Suzuki mengambilnya. Bayu dan Suzuki tidak bertemu Honde langsung. Ini pemicu klimaks kedua dan alasan kunci kembali, bukan adegan lepas. Setelah itu lanjut ke posisi awal Bayu23 secara konsisten. V7 sudah terlanjur berjalan dan boleh disimpan sebagai review saja; rilis publik hanya revisi terbaru yang lulus QA.

## Arahan malam terakhir — revisi loker (menggantikan pintu ruangan)
Bayu dan Suzuki tetap berada di lorong. Buka loker biasa #1 kosong; buka loker #2 dengan tangan nyata terlihat pada gagang, senter menampakkan Tuyul membawa kunci setelah daun loker terbuka. Kejaran pertama gagal; Suzuki lelah; Tuyul kabur masih membawa kunci. Cek loker #3 saat pencarian (kosong), temukan kembali Tuyul. Kejaran terakhir: Honde lewat di luar jendela tetap dengan musik Cina bass orisinal, Tuyul kaget dan kejedot dinding; kunci mental lalu jatuh terlihat. Tuyul kabur tanpa kunci; Bayu/Suzuki melihat Honde hanya dari kaca, mengambil kunci. Tetap ada brankar/kursi roda/pipa/tetes/genangan/bercak di posisi alami, tidak menutup loker/jalur lari. Dialog harus menyebut loker, bukan keluar/masuk ruangan, dan semua aksi terkait terlihat. Ini bukan loker Udin yang tetap di gudang kamar mayat. 
PENGIRIMAN: Bos ingin besok review. Simpan semua master full secara privat di Box, tetapi jangan kirim video lama/versi belum lolos. Perbaiki penyebab, test visual tanpa Gemini, baru render ulang; lindungi dua API cadangan. Kirim hanya versi paling baru yang sudah lolos seluruh pemeriksaan. Tahan semua publikasi sampai Bos review dan berikan persetujuan baru.

## Master lokasi v3 — lorong kiri kini disamakan dengan V9
Gunakan Master-Lokasi-v3.json dan gambar 14 sebagai pengganti **khusus lorong kiri** gambar lama. Loker #1 x2660, #2 x1950, #3 x4130, jendela Honde x4580–5030, baki kunci x5185, sudut dinding x5500. Pintu gudang kamar mayat x90, bangsal x730, tangga darurat menuju lobi x4350 tetap di tempat; bukan loker dan tidak dibuka untuk pencarian. Tidak ada pintu servis/kuning palsu lagi di jalur ini. Lantai jalur berjalan tetap bebas. Bayu22 dan episode lanjut mengambil plate yang sama; lorong kanan, sayap stok dan Gang Kenari tidak berubah. Tes gabungan V9 127 frame serta Bayu23/24 41+98, Nicol9 98 frame lulus tanpa Gemini. Pemeriksaan render lengkap/audio masih wajib sebelum dikirim untuk review, bukan otomatis publik.
