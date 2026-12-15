# Kontinuitas visual 2D Bayu dan Nicol

Dua set menggunakan peta yang sama pada setiap penggunaan ulang: `diamond-map.json` untuk komplek dan `hospital-routes.json` untuk rumah sakit. Nama dan peristiwa lama tetap; posisi dan penghubung baru adalah denah kerja, bukan perubahan kanon atau denah nyata.

- Kamera lorong: tracking dari samping, sejajar tokoh, satu bidang 2D. `rail_camera` adalah pilihan per adegan sunyi dengan aktor yang benar-benar berjalan di `rs_lorong`. Kamera normal tidak berubah untuk adegan tanpa pilihan ini.
- Saat tokoh benar-benar berpindah tempat lewat ambang, pakai `board_card` gelap berjudul lokasi. Jangan memotong satu lorong menjadi dua lokasi tak tersambung.
- Jika satu trio bersama, rapatkan tanpa tumpang tindih; posisi, tokoh, dan arah harus konsisten. Reaksi takut tidak kembali senyum saat dialog berhenti. Saat seram, utamakan bunyi dan reaksi, lalu dialog pendek jika ada informasi baru.
- Jaga brankar, kursi roda, tiang infus dan alat lama tetap di sisi jalur yang sama. Jangan pindahkan properti, tokoh, atau pintu antarshot tanpa alasan dalam cerita.
- Peta hanya memberi konteks lokasi dan arah untuk penulis. Renderer hanya berpindah sesuai naskah yang secara eksplisit memilihnya; semua episode dan Shorts tetap melewati QA asli sebelum tayang.

## Arahan terbaru

Lihat [Panduan 2D + POV singkat](hybrid-production.md). 2D tetap utama; POV 3D hanya selingan. Batas teknis `rail_camera` di atas tetap berlaku.
