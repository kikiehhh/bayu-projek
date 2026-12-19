# Kontinuitas visual 2D Bayu dan Nicol

Dua set menggunakan peta yang sama pada setiap penggunaan ulang: `diamond-map.json` untuk komplek dan `hospital-routes.json` untuk rumah sakit. Nama dan peristiwa lama tetap; posisi dan penghubung baru adalah denah kerja, bukan perubahan kanon atau denah nyata.

- Kamera lorong: tracking dari samping, sejajar tokoh, satu bidang 2D. `rail_camera` adalah pilihan per adegan sunyi dengan aktor yang benar-benar berjalan di `rs_lorong`. Kamera normal tidak berubah untuk adegan tanpa pilihan ini.
- Saat tokoh benar-benar berpindah tempat lewat ambang, pakai `board_card` gelap berjudul lokasi. Jangan memotong satu lorong menjadi dua lokasi tak tersambung.
- Jika satu trio bersama, rapatkan tanpa tumpang tindih; posisi, tokoh, dan arah harus konsisten. Reaksi takut tidak kembali senyum saat dialog berhenti. Saat seram, utamakan bunyi dan reaksi, lalu dialog pendek jika ada informasi baru.
- Jaga brankar, kursi roda, tiang infus dan alat lama tetap di sisi jalur yang sama. Jangan pindahkan properti, tokoh, atau pintu antarshot tanpa alasan dalam cerita.
- Peta hanya memberi konteks lokasi dan arah untuk penulis. Renderer hanya berpindah sesuai naskah yang secara eksplisit memilihnya; semua episode dan Shorts tetap melewati QA asli sebelum tayang.

## Arahan terbaru

Lihat [Panduan 2D + POV singkat](hybrid-production.md). 2D tetap utama; POV 3D hanya selingan. Batas teknis `rail_camera` di atas tetap berlaku.

## Cek lorong dan pintu sebelum render final

Acuan koreksi: lorong sekitar menit 03:00 Bayu 21. Berlaku untuk produksi berikutnya; versi yang sudah tayang tetap.

- Untuk rombongan yang berjalan mencari ruangan, gunakan kamera geser samping 2D yang mengikuti langkah mereka. Saat sampai di pintu, tahan kamera agar ambang dan aksi membuka pintu terbaca. Kalau ada empat tokoh, pertahankan keempatnya dan urutannya; berpegangan opsional, bukan syarat. Hindari tubuh atau tangan saling tembus.
- Pintu harus menjadi bagian set: kusen menyatu dengan bukaan dinding, ambang menyentuh lantai, engsel di sisi kusen, dan daun pintu membuka dari engsel menuju ruangan. Saat kamera bergeser, pintu ikut bidang dinding, bukan menempel pada kamera atau berdiri sendiri di tengah jalur. Kalau asetnya belum menyatu, gunakan shot yang jelas menunjukkan dinding dan ambang sebelum pindah ruangan.
- Cek awal, tengah, dan akhir shot dari hasil render: empat tokoh tetap hadir bila adegannya berempat, pintu tetap terkunci ke latar, dan tokoh hanya menyeberang lewat ambang yang terbuka. Perbaiki shot jika pintu melayang, bergeser terhadap dinding, atau tokoh menembusnya.
- Jangan tahan rombongan diam tanpa tujuan. Kalau tidak ada dialog, tetap beri aksi yang terbaca: melangkah, menyorot gagang, membuka pintu, melihat ke dalam, lalu lanjut. Jeda boleh dipertahankan kalau mereka jelas sedang menyimak bunyi atau bereaksi; pangkas jeda kosong, bukan isi dengan basa-basi. Saat cek hasil render, tonton shot lorong tanpa suara: bila penonton tidak bisa tahu mereka sedang ngapain atau menunggu apa, benahi aksi atau potong jedanya. Jangan terapkan perubahan ini ke adegan lain yang sudah bagus.
