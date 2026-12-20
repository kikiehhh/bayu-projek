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

## Tes ritme dan staging sebelum render penuh

- Ekspor 10–15 detik dari adegan paling rawan terlebih dulu dan tonton dengan lalu tanpa suara. Tanpa suara, posisi, arah langkah dan reaksi harus tetap kebaca. Dengan suara, efek harus tepat pada aksi; musik turun sebelum bunyi penting atau kelakar.
- Untuk perpindahan, pakai tracking samping 2D yang mengikuti langkah, dengan latar dan properti tetap menyatu; jangan ganti dengan zoom atau latar yang meluncur sendiri. Tahan kamera saat petunjuk masuk sorot senter, pintu bergerak, atau ekspresi menjadi inti shot. Kalau ada perubahan emosi, tunjukkan pemicunya, lalu reaksi yang sesuai; pangkas diam tanpa tujuan. Pertahankan aturan teknis rail_camera dan kesinambungan arah di atas.
- Shorts: pilih momen paling lucu yang bisa dipahami tanpa konteks episode. Pertahankan pemicu, punchline, dan reaksi (patokan: suster berdengung). Utamakan momen karakter, bukan sekadar adegan ramai; jangan bocorkan punchline di judul. Kalau potongannya kehilangan kelakar, pilih potongan lain.

### Shot pertama untuk uji produksi

**Bayu 22 / ep24 — pintu servis dan stiker bintang.** 0–4 dtk: Bayu dan Suzuki mendekat, tracking samping memperlihatkan jarak dan dinding yang tersambung. 4–8 dtk: kamera berhenti, Suzuki menyorot kusen; stiker dan panah kebaca sebelum dialog menjelaskannya. 8–12 dtk: Bayu mengikuti petunjuk dengan mata atau tubuh, bukan diam menunggu giliran bicara. Tes tanpa suara: jelas siapa membawa senter dan benda apa yang ditemukan. Jangan tambah tokoh, petunjuk, atau arah baru.

## Denah bersama, petak latar kecil

Satu denah resmi untuk dua seri: `hospital-routes.json`. Jangan ganti lantai, arah, lokasi pintu atau urutan rute cerita. Buat latar per petak yang menyambung, bukan satu gambar satu lantai; batas petak tidak boleh terlihat ketika kamera bergerak.

Tes pertama 10–15 detik: satu lorong pendek, satu belokan, satu pintu servis. Tandai titik masuk, titik belok dan ambang pada denah; pakai patokan visual yang sama (ubin, kusen, dan satu properti tetap) di kedua seri. Saat melintas, kamera 2D menyamping atau mengikuti belokan dengan menyisakan patokan yang sama di layar. Saat membuka pintu, tahan kamera. Jika rute dilalui lagi dari arah terbalik, balik arah kamera/posisi masuk, bukan memindahkan pintu atau properti. Lanjut petak sebelah hanya setelah tes gerak dan sambungan lolos; jangan mengubah video tayang.

## Koreksi Bos — latar bergeser, kamera diam

Untuk tes petak kecil, instruksi ini menggantikan semua keterangan tracking/pan sebelumnya dalam panduan ini. Kamera 2D tetap dari samping (tanpa pan, zoom, putar, atau POV). Yang bergeser horizontal adalah latar memanjang beserta lantai dan benda yang menempel ke dunia. Tokoh tetap melangkah; samakan laju pijakan dengan lantai agar tidak meluncur. Hentikan geseran saat mereka berhenti, mencapai pintu, melihat petunjuk, atau bereaksi. Saat rute dibalik, pertahankan lokasi set/pintu/properti.

Untuk dialog lorong, pendekkan hanya jeda kosong antarucapan. Jangan ubah, buang, atau rekam ulang kalimat; pertahankan napas, jeda reaksi dan jeda yang dibutuhkan oleh bunyi cerita. Panduan ini untuk episode berikutnya dan tes shot, bukan mengganti video tayang atau membatalkan render Nicol 6.

[Bank set rumah sakit](hospital-background-bank.json) mencatat ID aset yang sudah ada dan potongan rute resmi. Mode uji saja: belum mengganti renderer aktif; baru sambungkan setelah pratinjau gerak, jejak kaki, pintu, dan sambungan latar lolos.
