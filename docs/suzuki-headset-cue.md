# Cue headset Suzuki: gate sebelum tayang

- 2D, ukuran headset sama dengan aset kepala pada kedalaman yang sama: lebar target 32 unit rig, bukan ikon kecil. Pertahankan bentuk earcup, LED hijau, dan busur.
- Bahu tetap santai. Siku hanya menekuk sewajarnya saat meraih. Gunakan pose genggam di satu titik busur; setelah lepas, properti menggantung mengikuti tangan, bukan menembus lengan. Periksa sudut depan dan potongan kamera berikutnya.
- Render tepat satu headset: kepala sampai frame sentuh terakhir, tangan dari frame lepas sampai terlihat dipasang lagi. Pertahankan properti dan status kepala pada semua shot, termasuk sudut sebaliknya; jangan reset karena berganti scene.
- Pakai stem funkot asli dari drama_headset_cue.headset_reveal untuk pengalihan perhatian di arc saja. Waktu release_s = frame perpindahan dibagi FPS dari awal cue. Sebelum lepas bocor tipis; kick pertama dan bass menengah langsung masuk saat pindah ke tangan. Beri ruang tanpa dialog pada hentakan pertama. Jangan mengubah volume perangkat penonton.
- QC final sesudah encode: periksa mono, keterbacaan dialog dan caption, tepat frame, dan true peak di bawah -1 dBTP. Sampel referensi 12 detik punya -13.94 LUFS dan -2.70 dBTP. Pakai setting ini pada render adegan, bukan mengubah backsound episode lain atau rilis publik saat ini.

## Patokan Suzuki, disetujui Bos

- Suara pembanding: [Bayu Vlog Eps.11, Angkot Goyang](https://youtu.be/sgSOCWWVYI8), adegan naik angkot dan salah putar lagu (naskah internal ep13, scene 1 dan 4, indeks dari nol). Bandingkan sapaan pertama, tempo naik-turun, dan akhiran 'Cong' atau 'la'; pelankan volume untuk lorong, jangan ganti logat. Ini pembanding yang sudah tayang, bukan take lama untuk semua dialog baru.
- Gunakan profil Suzuki yang terkunci. Jangan pindah voice/model, jangan ganti logat saat mencocokkan emosi. Pakai take lama hanya jika karakter, naskah, profil, dan arah akting benar-benar sama. Untuk logat yang meleset, ulang satu baris saja, lalu dengarkan kata pertama dan terakhir.
- Di shot headset, 1 detik reaksi tanpa dialog sebelum lepas dan 0,65 detik sesudahnya sebelum celetukan. Pakai `check_headset_dialogue` dengan interval ucapan yang sudah dikompilasi (waktu relatif terhadap cue). Bass tetap masuk pada frame pindah ke tangan. Jika 4+ orang bersama sesuai cerita, pertahankan satu wide rapat; jangan memecah adegan hanya untuk framing.
