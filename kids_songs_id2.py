"""More original Indonesian kids songs for Kids Family (written for this channel).
Appended to kids_songs.SONGS. Same shape: 3 verses x 4 lines + 4-line chorus."""


def _s(i, title, theme, bpm, root, verses, chorus):
    return {"id": i, "title": title, "theme": theme, "bpm": bpm, "root": root, "verses": verses, "chorus": chorus}


SONGS_ID2 = [
    _s("cuci-tangan", "Cuci Tangan Pakai Sabun", "bubbles", 108, 60, [
        ["Buka keran basahi tangan", "Ambil sabun gosok perlahan", "Busa putih di mana mana", "Jari jari bersih semua"],
        ["Gosok punggung tangan kanan", "Gosok sela jari jarian", "Bilas air sampai bersih", "Keringkan dengan handuk kasih"],
        ["Loki cuci sebelum makan", "Naila cuci habis bermain", "Syssi cuci setiap hari", "Kuman kuman pergi lari"],
    ], ["Cuci cuci cuci tangan", "Pakai sabun yang wangi", "Cuci cuci cuci tangan", "Badan sehat setiap hari"]),
    _s("mandi-busa", "Mandi Busa", "bubbles", 112, 62, [
        ["Air hangat di dalam bak", "Busa sabun bertumpuk tumpuk", "Bebek karet ikut berenang", "Mandi pagi jadi senang"],
        ["Gosok perut gosok kaki", "Gosok telinga kiri kanan", "Keramas rambut pelan pelan", "Mata pejam jangan kena busa"],
        ["Bilas badan sampai bersih", "Pakai handuk yang lembut", "Wangi segar seperti bunga", "Siap main bersama"],
    ], ["Byur byur mandi busa", "Gelembung terbang ke udara", "Byur byur mandi busa", "Bersih dan ceria"]),
    _s("hewan-kebun", "Hewan di Peternakan", "meadow", 104, 60, [
        ["Sapi di kandang bilang moo", "Kambing kecil bilang mbek", "Ayam jago berkokok pagi", "Kukuruyuk bangun lagi"],
        ["Bebek berenang di kolam", "Kwek kwek kwek berbaris rapi", "Kuda berlari di padang", "Ekornya bergoyang goyang"],
        ["Loki beri sapi rumput", "Naila beri kambing daun", "Syssi sapa ayam induk", "Semua senang tak mengantuk"],
    ], ["Hewan hewan di peternakan", "Ayo kita kunjungi", "Moo dan mbek dan kwek kwek kwek", "Bernyanyi setiap hari"]),
    _s("kereta-api", "Kereta Warna Warni", "meadow", 116, 60, [
        ["Kereta panjang di atas rel", "Gerbongnya warna warni", "Lokomotif berbunyi nyaring", "Cus cus cus berangkat pagi"],
        ["Lewat sawah lewat gunung", "Masuk terowongan gelap", "Keluar lagi lihat sungai", "Pemandangan indah sekali"],
        ["Loki jadi masinis", "Naila bunyikan lonceng", "Syssi lambaikan bendera", "Ayo naik semua"],
    ], ["Cus cus cus kereta melaju", "Membawa kita ke kota baru", "Cus cus cus cepat sekali", "Jalan jalan hari ini"]),
    _s("hujan-turun", "Hujan Turun", "garden", 92, 58, [
        ["Rintik rintik dari langit", "Hujan turun dari awan", "Pakai jas hujan warna kuning", "Sepatu bot di kaki kanan"],
        ["Lompat lompat di genangan", "Cipratan air ke mana mana", "Buka payung warna merah", "Kepala kering tidak basah"],
        ["Bunga bunga minum air", "Katak bernyanyi di kolam", "Kalau hujan sudah reda", "Pelangi muncul di langit"],
    ], ["Hujan hujan turun deras", "Kita tetap gembira", "Hujan hujan membawa berkah", "Tanaman tumbuh subur semua"]),
    _s("keluargaku", "Keluargaku", "room", 92, 60, [
        ["Ibu memelukku dengan hangat", "Ayah menggendongku tinggi", "Kakak membacakan cerita", "Adik tertawa riang sekali"],
        ["Nenek membuat kue manis", "Kakek bercerita lucu", "Kami tertawa bersama", "Rumah penuh dengan rindu"],
        ["Kalau aku sedang sedih", "Keluarga selalu ada", "Menggenggam tanganku erat", "Hatiku kembali ceria"],
    ], ["Aku sayang keluargaku", "Keluargaku sayang aku", "Peluk cium setiap hari", "Bahagia selalu"]),
    _s("bentuk-bentuk", "Bentuk Bentuk", "room", 104, 62, [
        ["Lingkaran bulat seperti bola", "Persegi punya empat sisi", "Segitiga punya tiga sudut", "Ayo kita cari lagi"],
        ["Jam dinding bentuknya bulat", "Jendela bentuknya kotak", "Potongan kue segitiga", "Bentuk ada di mana mana"],
        ["Bintang bentuknya berkilau", "Hati bentuk penuh cinta", "Telur bentuknya lonjong", "Lihat lihat sekeliling kita"],
    ], ["Bentuk bentuk di sekitar", "Di langit dan di tanah", "Bulat kotak segitiga", "Belajar jadi mudah"]),
    _s("ke-pantai", "Pergi ke Pantai", "sea", 108, 60, [
        ["Bawa ember bawa sekop", "Topi lebar kacamata hitam", "Ayo kita pergi ke pantai", "Loki Naila Syssi ikut"],
        ["Bangun istana pasir tinggi", "Gali lubang di tepi laut", "Ombak datang menyapa kaki", "Geli geli lari lagi"],
        ["Cari kerang warna merah muda", "Lempar bola tangkap bola", "Matahari mulai turun", "Dadah laut sampai jumpa"],
    ], ["Ke pantai ke pantai", "Bermain sepanjang hari", "Pasir putih laut biru", "Senangnya hati"]),
    _s("pesta-dansa", "Pesta Dansa", "party", 120, 62, [
        ["Nyalakan musik keras keras", "Semua ayo ikut menari", "Goyang goyang putar putar", "Pesta dansa dimulai"],
        ["Tangan ke atas sentuh langit", "Tangan ke bawah sentuh lantai", "Lompat lompat putar badan", "Tepuk tangan hentak kaki"],
        ["Loki melompat lucu", "Naila berputar terus", "Syssi kepakkan sayap", "Semua tertawa riang"],
    ], ["Pesta dansa pesta dansa", "Goyangkan badanmu", "Pesta dansa pesta dansa", "Ikuti iramaku"]),
    _s("ulang-tahun-teman", "Ulang Tahun Temanku", "party", 112, 60, [
        ["Balon terbang di udara", "Topi kertas untuk semua", "Hari ini hari istimewa", "Temanku bertambah usia"],
        ["Kue tart dengan lilin menyala", "Buat permohonan lalu tiup", "Semua bersorak gembira", "Hore hore bersama"],
        ["Kado dibungkus pita cantik", "Main dan tertawa bersama", "Loki Naila Syssi menari", "Musik riang terdengar"],
    ], ["Selamat ulang tahun teman", "Semoga sehat selalu", "Tepuk tangan bersorak hore", "Hari bahagiamu"]),
    _s("kata-ajaib", "Kata Ajaib", "room", 96, 59, [
        ["Kalau mau minta tolong", "Ucapkan kata tolong", "Kalau diberi hadiah", "Ucapkan terima kasih"],
        ["Kalau aku berbuat salah", "Segera bilang maaf ya", "Bertemu teman baru", "Senyum dan sapa dia"],
        ["Kata baik seperti hadiah", "Membuat semua senang", "Pakai setiap hari", "Hati jadi tenang"],
    ], ["Tolong maaf terima kasih", "Kata ajaib untukmu", "Tolong maaf terima kasih", "Ucapkan selalu"]),
    _s("sayur-enak", "Sayur Itu Enak", "garden", 100, 59, [
        ["Wortel oranye renyah manis", "Bagus untuk mata kita", "Brokoli seperti pohon kecil", "Hijau segar rasanya"],
        ["Kacang polong bulat kecil", "Bergulir di atas piring", "Jagung kuning manis sekali", "Kumakan sampai habis"],
        ["Loki suka tomat merah", "Naila suka daun selada", "Syssi suka jagung manis", "Badan kuat semua"],
    ], ["Sayur sayur enak sekali", "Bikin badan tumbuh tinggi", "Sayur sayur enak sekali", "Kumakan setiap hari"]),
    _s("menanam-biji", "Menanam Biji", "garden", 92, 58, [
        ["Gali lubang kecil kecil", "Masukkan biji ke dalam", "Tutup lagi dengan tanah", "Tepuk tepuk perlahan"],
        ["Siram air sedikit saja", "Matahari menghangatkan", "Tunas kecil mulai muncul", "Halo tanaman kecil"],
        ["Daun tumbuh hijau lebar", "Bunga mekar warna warni", "Loki Naila Syssi senang", "Kebun kita indah sekali"],
    ], ["Tumbuh tumbuh tumbuhlah", "Dari biji yang kecil", "Tumbuh tumbuh tumbuhlah", "Tinggi dan hijau"]),
    _s("dokter-baik", "Pergi ke Dokter", "city", 96, 60, [
        ["Hari ini ke dokter baik", "Periksa telinga dan mata", "Dengarkan detak jantungku", "Kata dokter aku sehat"],
        ["Buka mulut bilang aaa", "Berdiri tegak di timbangan", "Rajin periksa badan sehat", "Tumbuh kuat setiap hari"],
        ["Loki dapat stiker bintang", "Naila dapat cap biru", "Syssi bilang terima kasih", "Dokter teman kita"],
    ], ["Terima kasih bu dokter", "Membuat kami sehat", "Terima kasih bu dokter", "Kami jadi kuat"]),
    _s("tidur-nyenyak", "Tidur Nyenyak", "night", 80, 57, [
        ["Langit gelap bulan bersinar", "Burung tidur di sarangnya", "Aku pakai baju tidur", "Waktunya istirahat"],
        ["Ibu bacakan dongeng indah", "Ayah selimuti aku", "Boneka beruang di sampingku", "Malam tenang dan syahdu"],
        ["Loki menguap mengantuk", "Naila peluk bantal", "Syssi bilang selamat malam", "Mimpi indah datang"],
    ], ["Tidur nyenyak sayangku", "Pejamkan matamu", "Mimpi indah sampai pagi", "Tidur nyenyak sayangku"]),
    _s("huruf-abc", "Belajar Huruf", "room", 100, 60, [
        ["A untuk apel merah", "B untuk bola besar", "C untuk cokelat manis", "D untuk domba belajar"],
        ["E untuk ember biru", "F untuk foto kita", "G untuk gajah besar", "H untuk harimau kuning"],
        ["Huruf membentuk kata", "Kata membentuk cerita", "Loki Naila Syssi tahu", "Membaca itu gembira"],
    ], ["Huruf huruf ayo belajar", "Satu satu bergantian", "Baca nyanyi dan bermain", "Belajar menyenangkan"]),
    _s("anggota-tubuh", "Kepala Sampai Kaki", "sunrise", 108, 62, [
        ["Aku punya kepala bulat", "Dua mata untuk melihat", "Hidung untuk mencium bunga", "Mulut untuk tersenyum"],
        ["Aku punya dua tangan", "Untuk peluk dan melambai", "Sepuluh jari kuhitung", "Bergoyang pelan dan cepat"],
        ["Aku punya dua kaki", "Untuk lari dan melompat", "Lutut menekuk saat duduk", "Jari kaki menari"],
    ], ["Sentuh kepala sentuh perut", "Sentuh telinga sentuh hidung", "Gerakkan badan atas bawah", "Ayo kita mulai"]),
    _s("taman-bermain", "Taman Bermain", "rainbow", 112, 60, [
        ["Naik tangga sampai atas", "Meluncur ke bawah wiii", "Ayunan tinggi ke langit", "Senangnya hati ini"],
        ["Putar putar di komidi", "Naik turun jungkat jungkit", "Main pasir buat gunung", "Semua tertawa riang"],
        ["Loki antre giliran", "Naila tunggu hitung tiga", "Syssi berayun bernyanyi", "Bergantian itu indah"],
    ], ["Taman bermain taman bermain", "Lari lompat dan main", "Taman bermain taman bermain", "Senang sepanjang hari"]),
    _s("anak-rajin", "Anak Rajin Membantu", "city", 100, 59, [
        ["Aku bantu siapkan meja", "Sendok garpu piring gelas", "Aku bantu beri makan kucing", "Isi mangkuk sampai penuh"],
        ["Aku bantu siram bunga", "Aku bantu bawa tas", "Aku bantu adik kecil", "Cari mainan yang hilang"],
        ["Loki bantu nenek masak", "Naila bantu ayah menyapu", "Syssi bantu ibu mencuci", "Anak rajin selalu"],
    ], ["Tangan kecil suka membantu", "Ayo bantu bersama", "Tangan kecil suka membantu", "Kerja jadi ringan semua"]),
    _s("gelembung-sabun", "Gelembung Sabun", "bubbles", 108, 62, [
        ["Celup tongkat tiup pelan", "Gelembung terbang ke udara", "Bulat bening berkilauan", "Melayang ke mana mana"],
        ["Besar kecil menari nari", "Warna pelangi di dalamnya", "Tangkap satu di ujung jari", "Bergoyang lalu pecah"],
        ["Loki tiup yang besar", "Naila kejar berlari", "Syssi pecahkan dengan paruh", "Pop pop pop bunyi"],
    ], ["Gelembung gelembung terbang tinggi", "Melayang di langit biru", "Gelembung gelembung pop pop pop", "Tiup lagi yang baru"]),
    _s("anak-anjing", "Anak Anjingku", "meadow", 104, 60, [
        ["Aku punya anak anjing", "Ekornya bergoyang goyang", "Dia jilat pipiku", "Melompat lompat senang"],
        ["Kami jalan jalan ke taman", "Dia cium bunga dan pohon", "Guk guk sapa burung", "Berguling di rumput"],
        ["Loki lempar bola kecil", "Naila elus kepalanya", "Syssi lari ikut tertawa", "Anjing kejar bolanya"],
    ], ["Guk guk anak anjingku", "Kau sahabat terbaikku", "Guk guk anak anjingku", "Main bersama selalu"]),
    _s("band-musik", "Grup Musik Kami", "party", 116, 62, [
        ["Loki pukul drum besar", "Dum dum dum bunyinya", "Naila tiup seruling kecil", "Merdu suaranya"],
        ["Syssi kocok marakas", "Cek cek cek bunyinya", "Petik gitar kecil", "Musik memenuhi udara"],
        ["Ketuk stik bunyikan lonceng", "Tepuk tangan semangat", "Ayo ikut grup musik", "Dunia jadi ceria"],
    ], ["Kami grup musik ceria", "Bermain di mana saja", "Pukul drum dan petik gitar", "Ayo ikut bersama"]),
    _s("cita-cita", "Cita Citaku", "sunrise", 100, 60, [
        ["Kalau besar aku ingin", "Jadi dokter yang baik", "Atau masinis kereta", "Membawa orang ke kota"],
        ["Kalau besar aku ingin", "Jadi pelukis langit biru", "Atau membangun rumah", "Dengan taman yang indah"],
        ["Loki ingin jadi koki", "Naila ingin jadi guru", "Syssi ingin jadi pilot", "Terbang tinggi ke awan"],
    ], ["Cita citaku tinggi", "Aku bisa jadi apa saja", "Rajin belajar setiap hari", "Mimpi jadi nyata"]),
    _s("terima-kasih-hari-ini", "Terima Kasih Hari Ini", "night", 88, 58, [
        ["Terima kasih matahari", "Terima kasih untuk bermain", "Terima kasih untuk makanan", "Terima kasih teman teman"],
        ["Terima kasih hujan turun", "Terima kasih burung bernyanyi", "Terima kasih kasur empuk", "Terima kasih buku cerita"],
        ["Loki Naila dan Syssi", "Bersyukur setiap hari", "Setiap hari adalah hadiah", "Terima kasih semua"],
    ], ["Terima kasih untuk hari ini", "Untuk teman dan bermain", "Terima kasih kami ucapkan", "Hari yang menyenangkan"]),
    _s("empat-musim", "Cuaca Hari Ini", "rainbow", 104, 60, [
        ["Lihat keluar apa yang ada", "Apakah cerah dan terang", "Pakai topi dan kacamata", "Matahari bersinar"],
        ["Apakah mendung abu abu", "Angin bertiup kencang", "Pegang layang layangmu", "Terbang tinggi ke awan"],
        ["Apakah hujan rintik rintik", "Pakai payung dan jas hujan", "Apa pun cuacanya", "Kita tetap senang"],
    ], ["Bagaimana cuaca hari ini", "Cerah mendung atau hujan", "Bagaimana cuaca hari ini", "Kita tetap bermain"]),
    _s("perahu-kecil", "Perahu Kecil", "sea", 96, 59, [
        ["Perahu kecil warna biru", "Bergoyang di laut tenang", "Kita dayung pelan pelan", "Loki Naila Syssi ikut"],
        ["Burung camar terbang tinggi", "Lumba lumba melompat riang", "Kita sapa ombak kecil", "Berlayar di teluk cerah"],
        ["Angin bertiup lembut hangat", "Matahari mulai tenggelam", "Kita dayung pulang ke rumah", "Waktunya tidur malam"],
    ], ["Dayung dayung perahu kecil", "Di atas air kita mengapung", "Dayung dayung bersama sama", "Laut biru menyenangkan"]),
    _s("lawan-kata", "Lawan Kata", "rainbow", 104, 62, [
        ["Atas tinggi bawah rendah", "Cepat laju lambat pelan", "Besar sekali kecil mungil", "Lawan kata ayo sebutkan"],
        ["Panas seperti matahari", "Dingin seperti es batu", "Keras seperti bunyi drum", "Pelan seperti bisikan"],
        ["Loki berdiri tinggi", "Syssi meringkuk kecil", "Naila lompat masuk keluar", "Lawan kata seru sekali"],
    ], ["Lawan kata lawan kata", "Ayo kita pelajari", "Atas bawah masuk keluar", "Besar dan kecil"]),
    _s("bulan-dan-aku", "Bulan dan Aku", "night", 84, 57, [
        ["Bulan melayang seperti perahu", "Di lautan bintang yang gelap", "Sinarnya perak dan lembut", "Menjaga kita semua"],
        ["Burung hantu di atas pohon", "Jangkrik bernyanyi pelan", "Dunia tenang dan sunyi", "Di bawah bulan yang ramah"],
        ["Loki melambai ke bulan", "Naila kirim cium ke bintang", "Syssi bisik selamat malam", "Tenang sekali malam ini"],
    ], ["Bulan bulan bersinar terang", "Jaga kami sepanjang malam", "Bulan bulan di langit tinggi", "Temani kami bermimpi"]),
]
