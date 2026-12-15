# Panduan produksi Bayu dan Nicol: 2D + POV singkat

Ini arahan episode berikutnya. Tidak mengganti master yang sudah tayang atau mengulang episode yang sedang antre.

- **2D tetap utama.** Lorong memakai kamera rel dari samping seperti tes yang disukai Bos: gerak mendatar, lokasi tetap, tokoh berjalan alami dan tetap rapat jika memang satu kelompok. Jaga arah jalan, posisi pintu, alat tua, dan formasi antarsudut.
- **Isi perjalanan, bukan sekadar berjalan.** Saat aman, satu atau dua kalimat pendek khas tokoh: sapa, komentar kecil, atau saling meyakinkan. Jangan berhenti jalan hanya untuk bicara. Saat mulai takut, biarkan langkah, napas, dan bunyi alat mengambil alih. Tanda baca mengikuti jeda alami, jangan memenggal nama atau frasa.
- **POV 3D sebagai selingan.** Pilih beberapa momen yang punya alasan jelas, misalnya Bayu mengintip belokan atau Iqbal mencari asal bunyi. Tulisan layar “Dari sudut pandang Bayu” mengikuti tokoh yang benar, tidak disuarakan. Kembali ke 2D dari posisi dan arah yang sama. Jika POV belum tersedia dalam renderer, gunakan close-up reaksi 2D; jangan membuat skema naskah yang belum didukung.
- **Jump scare kecil dan jarang, khusus horor.** Contohnya roda brankar berderit atau sosok melintas sesaat. Tidak perlu strobo atau lonjakan suara tajam. Setelahnya, wajah tokoh tetap tegang sampai ada alasan untuk lega.
- **Ganti ruang di ambang.** Aktor melewati pintu dulu; baru potong hitam dengan judul lokasi. Kartu lokasi bukan kartu POV.
- **QA sebelum rilis.** Pastikan suara terkunci, nama dilafalkan utuh, cast tidak tertukar atau loncat posisi, POV sinkron dengan denah dan suara, 2D tetap dominan. Status naskah, render, lulus QA, dan tayang harus dilaporkan terpisah.

## Contoh beat uji, bukan perubahan alur
2D: Bayu dan Iqbal menyusuri lorong dari samping. Iqbal: “Bay, jangan jauh-jauh.” Bayu: “Aku juga nggak pengin jauh-jauh.” Langkah berhenti saat roda brankar berdecit. Teks: “Dari sudut pandang Bayu.” POV 3D: lampu senter menyingkap belokan, sosok lewat sepersekian detik. Kembali ke 2D: dua-duanya mundur setapak, tanpa dialog. Tidak menambah kejadian ini pada episode yang sudah antre.

## Penerapan teknis
`rail_camera` saat ini mendukung lintasan 2D sunyi. Obrolan dilakukan di bagian berjalan yang kompatibel atau di shot sambung; jangan memasukkan dialog ke segmen rel yang mensyaratkan hening. POV 3D memerlukan aset atau komposit per shot dan uji preview; perubahan aturan penulis tidak mengaktifkan renderer POV otomatis.

## Tampilan dan ayunan yang disetujui Bos (15 Des, 19.18 WITA)
- Pakai tampilan karakter 2D asli setiap serial: identitas, rambut, pakaian, bentuk wajah, ekspresi, dan aset kostum tetap. Lorong/kamera POV boleh 3D; karakter jangan diganti model 3D.
- Di shot jalan dengan kamera lorong menyamping, lengan di **kanan layar** dibuat lebih lurus dengan ayunan kecil dari bahu. Lengan di **kiri layar** tetap gerak semula. Jangan tertukar dengan kiri/kanan anatomi. Untuk pose pegang alat, gestur, lari dan tampak belakang, pertahankan animasi tersendiri.
- Tilikan QA: lihat satu langkah penuh, saat mulai jalan dan saat berhenti. Pastikan tidak menyenggol teman, bahu tidak meloncat, dan sisi yang benar terlihat sebelum persetujuan penuh.
- Gaya lengan ini otomatis untuk jalan biasa di pilot `rail_camera` (Bayu Eps. 20 dan Nicol Eps. 6); adegan yang tidak memilih kamera itu tidak berubah. POV 3D belum otomatis di mesin rilis.
