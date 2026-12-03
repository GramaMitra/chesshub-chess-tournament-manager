import re, subprocess
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = "/home/claude/work/chesshub_app/"
def src(path, start, end=None):
    lines = open(ROOT + path, encoding="utf-8").read().split("\n")
    return "\n".join(lines[start - 1:end]).rstrip()

d = Document()
sec = d.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
for a in ("left_margin", "right_margin"): setattr(sec, a, Cm(3))
sec.top_margin = sec.bottom_margin = Cm(2.5)
st = d.styles["Normal"]; st.font.name = "Times New Roman"; st.font.size = Pt(12)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
st.paragraph_format.line_spacing = 1.5; st.paragraph_format.space_after = Pt(6)
for n, sz in (("Heading 1", 14), ("Heading 2", 12), ("Heading 3", 12)):
    h = d.styles[n]; h.font.name = "Times New Roman"; h.font.size = Pt(sz); h.font.bold = True
    h.font.color.rgb = RGBColor(0, 0, 0); h.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    h.paragraph_format.keep_with_next = True

def P(text, bold=False, align=None, italic=False, size=None):
    p = d.add_paragraph(); r = p.add_run(text); r.bold = bold; r.italic = italic
    if size: r.font.size = Pt(size)
    if align == "c": p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    else: p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    return p
def H(t, l=1): return d.add_heading(t, l)
def B(items):
    for t in items:
        p = d.add_paragraph(style="List Bullet"); p.add_run(t); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
def code(text, caption=None):
    t = d.add_table(rows=1, cols=1); t.style = "Table Grid"
    c = t.rows[0].cells[0]
    sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:fill"), "F4F4F4"); c._tc.get_or_add_tcPr().append(sh)
    c.paragraphs[0].text = ""
    first = True
    for line in text.split("\n"):
        p = c.paragraphs[0] if first else c.add_paragraph(); first = False
        p.paragraph_format.line_spacing = 1.0; p.paragraph_format.space_after = Pt(0)
        r = p.add_run(line if line else " "); r.font.name = "Courier New"; r.font.size = Pt(8.5)
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "Courier New")
    if caption:
        P(caption, italic=True, align="c", size=10)
    else:
        d.add_paragraph().paragraph_format.space_after = Pt(2)
def IMG(path, w, caption):
    d.add_picture(ROOT + path, width=Cm(w)); d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    P(caption, italic=True, align="c", size=10)
def TABLE(rows, widths=None):
    t = d.add_table(rows=len(rows), cols=len(rows[0])); t.style = "Table Grid"
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = t.cell(i, j); c.text = ""; r = c.paragraphs[0].add_run(v); r.font.size = Pt(10.5)
            c.paragraphs[0].paragraph_format.line_spacing = 1.0
            if i == 0:
                r.bold = True
                sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:fill"), "E7E1D0"); c._tc.get_or_add_tcPr().append(sh)
    d.add_paragraph().paragraph_format.space_after = Pt(2)

# ---------------- cover
for _ in range(3): P("")
P("LAPORAN PROYEK AKHIR", True, "c", size=16)
P("PEMROGRAMAN BERORIENTASI OBJEK", True, "c", size=14)
P("")
P("ChessHub: Chess Tournament Management System\nwith Interactive Game Replay", True, "c", size=16)
P("")
P("Kelompok 6", True, "c")
TABLE([["NIM", "Nama"], ["01082250038", "Browo Prawironegoro"],
       ["01082250013", "Grama Quamatra Rahardian Baskara Mitra"], ["01082250009", "Mark Benjamin Aldric Elisa Laloh"]])
P("Repositori: [LINK GITHUB DI SINI]", False, "c")
P("Desember 2026", False, "c")
d.add_page_break()

# ---------------- Bab 1
H("BAB 1 PENDAHULUAN")
H("1.1 Latar Belakang", 2)
P("ChessHub adalah aplikasi desktop untuk mengelola turnamen catur sistem Swiss: mendaftarkan pemain dengan kuota, membuat ronde dan pairing, mencatat hasil, menghitung klasemen dan statistik, serta memutar ulang partai langkah demi langkah di papan interaktif. Basis datanya dibahas pada laporan Sistem Basis Data (PostgreSQL, skema kelompok_06). Laporan ini membahas lapisan aplikasi yang dibangun dengan Python dan PySide6, dengan fokus pada penerapan empat pilar pemrograman berorientasi objek dan pola desain.")
H("1.2 Repositori", 2)
P("Seluruh kode sumber, berkas SQL, pengujian, dan dokumentasi tersedia di repositori GitHub: [LINK GITHUB DI SINI]. Isinya: folder chesshub/ (aplikasi), db/ (empat berkas SQL kelompok), tests/ (24 tes pytest), docs/ (diagram dan tangkapan layar), serta README.md berisi cara menjalankan.")
H("1.3 Tujuan", 2)
B(["Menerapkan encapsulation, inheritance, polymorphism, dan abstraction pada kode yang benar-benar dipakai aplikasi, bukan contoh terpisah.",
   "Menerapkan pola desain Repository, Strategy, dan Singleton, dengan alasan pemilihan yang jelas.",
   "Memisahkan tanggung jawab: aturan data di database, aturan tampilan di GUI, dan logika aplikasi di lapisan model, repository, dan service."])
H("1.4 Teknologi", 2)
TABLE([["Komponen", "Teknologi"], ["Bahasa", "Python 3"], ["Database", "PostgreSQL 16 (skema kelompok_06)"],
       ["Driver", "psycopg2"], ["GUI", "PySide6 (Qt for Python)"], ["Papan catur dan PGN", "python-chess"], ["Pengujian", "pytest"]])

# ---------------- Bab 2
H("BAB 2 ARSITEKTUR")
P("Aplikasi dibagi menjadi empat lapisan. Panah ketergantungan hanya mengarah ke bawah, sehingga GUI tidak pernah menulis SQL dan database tidak tahu apa pun tentang GUI.")
TABLE([["Lapisan", "Modul", "Tanggung jawab"],
       ["Presentasi", "chesshub/gui/", "Jendela, halaman, tabel, dan dialog; menangkap kesalahan dan menampilkannya sebagai pesan"],
       ["Service", "chesshub/services.py", "Alur kerja: pendaftaran, ronde dan pairing, statistik, replay"],
       ["Domain", "models.py, pairing.py, replay.py", "Entitas bervalidasi, algoritma pairing, pemutar partai (tanpa akses database)"],
       ["Akses data", "database.py, repositories/", "Koneksi, kueri, pemanggilan stored procedure, penerjemahan kesalahan"]])
P("Pembagian ini sejalan dengan sisi database. Aturan integritas (kuota, status ronde, legalitas match) dijaga trigger di PostgreSQL, sedangkan aplikasi menerjemahkan pesan RAISE EXCEPTION dari trigger menjadi BusinessRuleError yang ramah pengguna. Dengan demikian aturan hanya ditulis satu kali, di tempat yang tidak bisa dilewati.")
IMG("docs/uml_class.png", 15.5, "Gambar 2.1 Diagram kelas ChessHub")

# ---------------- Bab 3
H("BAB 3 EMPAT PILAR OOP")
H("3.1 Encapsulation", 2)
P("Data pada objek disembunyikan di balik atribut berawalan garis bawah dan hanya dapat diubah melalui property yang memvalidasi nilainya. Objek Player dan Tournament tidak pernah berada dalam keadaan tidak valid: pelanggaran memunculkan ValidationError sebelum data menyentuh database. Koneksi database juga privat (_conn) dan hanya diakses lewat metode query, execute, call, dan transaction.")
code(src("chesshub/models.py", 87, 102), "Kode 3.1 Setter fide_rating pada Player (models.py)")
P("Pada kelas Database, status transaksi (_in_tx) dan daftar notice juga tertutup. Pemanggil tidak perlu tahu kapan commit atau rollback terjadi: blok transaction() menanganinya, sehingga penyimpanan satu partai beserta seluruh langkahnya bersifat atomik (MoveRepository.replace_game).")
H("3.2 Inheritance", 2)
P("Pewarisan dipakai di tiga tempat, masing-masing menghilangkan duplikasi nyata:")
B(["Entity adalah induk Player dan Tournament; id, __repr__, dan kontrak describe() ditulis sekali.",
   "BaseRepository adalah induk semua repository; satu konstruktor menyuntikkan Database.",
   "ChessHubError adalah induk ValidationError, NotFoundError, BusinessRuleError, dan DatabaseUnavailableError, sehingga GUI cukup menangkap satu tipe di satu tempat (fungsi guarded) tetapi tetap bisa membedakan jenis kesalahan bila perlu.",
   "BasePage (QWidget) adalah induk seluruh halaman GUI; konstruktor, tata letak, dan fungsi say() dipakai bersama."])
code(src("chesshub/models.py", 21, 36), "Kode 3.2 Kelas dasar Entity (models.py)")
H("3.3 Polymorphism", 2)
P("Polimorfisme muncul pada dua titik utama. Pertama, RoundService menerima objek PairingStrategy apa pun dan memanggil pair() tanpa tahu apakah itu SwissPairing atau RandomPairing; pengguna memilihnya dari combobox di halaman Ronde. Kedua, MainWindow memanggil refresh() pada setiap halaman tanpa tahu isi halaman itu; setiap subkelas BasePage mengimplementasikannya sendiri. Metode describe() pada Player dan Tournament juga berperilaku berbeda per tipe tetapi dipakai seragam untuk mengisi combobox.")
code(src("chesshub/pairing.py", 91, 109), "Kode 3.3 Dua subkelas yang mengoverride _order() (pairing.py)")
code(src("chesshub/services.py", 59, 63), "Kode 3.4 RoundService memakai strategi tanpa tahu jenisnya (services.py)")
H("3.4 Abstraction", 2)
P("Kelas abstrak (ABC) mendefinisikan kontrak tanpa implementasi: Entity.describe(), PairingStrategy._order(), dan seluruh metode CRUD pada BaseRepository. Kelas abstrak tidak dapat diinstansiasi, dan ini diuji (test_abstract_cannot_instantiate). Abstraksi juga tampak pada level lapisan: GUI hanya mengenal metode service seperti save_pairings() dan tidak mengetahui bahwa di baliknya ada stored procedure pr_save_round_pairings dengan penguncian baris.")
code(src("chesshub/repositories/base.py", 17, 39), "Kode 3.5 Kontrak BaseRepository (repositories/base.py)")
P("Pairing memakai template method: PairingStrategy.pair() menetapkan urutan langkah yang tetap (validasi, urutkan, pilih bye, pasangkan tanpa pertemuan ulang, tentukan warna), sedangkan subkelas hanya mengisi langkah yang berbeda, yaitu urutan pemain.")
code(src("chesshub/pairing.py", 37, 54), "Kode 3.6 Template method pair() (pairing.py)")

# ---------------- Bab 4
H("BAB 4 POLA DESAIN")
TABLE([["Pola", "Kelas", "Masalah yang diselesaikan"],
       ["Repository", "BaseRepository dan turunannya", "Semua SQL terkumpul di satu lapisan; service dan GUI bekerja dengan objek, bukan baris mentah"],
       ["Strategy", "PairingStrategy, SwissPairing, RandomPairing", "Algoritma pairing dapat diganti saat berjalan; strategi baru (round robin) cukup subkelas baru"],
       ["Singleton", "Database", "Satu koneksi bersama untuk seluruh aplikasi, tanpa variabel global yang dilempar-lempar"]])
H("4.1 Strategy", 2)
P("Pola ini dipilih karena aturan pairing memang berbeda antarturnamen. Strategi bersifat murni: menerima PairingContext (peserta, skor, riwayat pertemuan) dan mengembalikan PairingResult, tanpa menyentuh database. Karena itu strategi dapat diuji tanpa database (tests/test_pairing.py), sementara penyimpanan atomik diserahkan ke stored procedure. Alur di GUI adalah usulkan, tinjau, lalu simpan, sehingga pengguna dapat membatalkan usulan yang tidak diinginkan.")
H("4.2 Repository", 2)
P("Contoh manfaatnya: ketika ditambahkan kolom atau tabel, hanya repository yang berubah. Repository juga menerjemahkan baris database menjadi objek domain lewat from_row(), sehingga validasi domain tetap berlaku untuk data yang dibaca.")
H("4.3 Singleton", 2)
P("Database mengimplementasikan Singleton lewat __new__. Metode reset() dan configure() disediakan agar pengujian dan pergantian database tidak terkunci pada instance lama. Konfigurasi koneksi dibaca dari variabel lingkungan CHESSHUB_DSN.")
code(src("chesshub/database.py", 19, 35), "Kode 4.1 Singleton Database (database.py)")
H("4.4 Pola pendukung", 2)
P("Service layer (RegistrationService, RoundService, StatsService, ReplayService) menjadi fasad bagi GUI. Dependency injection dipakai pada konstruktor (parameter db dan strategy) sehingga mudah diganti saat pengujian.")

# ---------------- Bab 5
H("BAB 5 ANTARMUKA PENGGUNA")
P("GUI dibangun dengan PySide6: sidebar navigasi di kiri dan sembilan halaman di kanan, dengan gaya yang seragam melalui satu stylesheet. Setiap aksi yang gagal ditangkap di satu tempat dan ditampilkan sebagai kotak pesan yang menjelaskan alasan penolakan dari database.")
for i, (n, t) in enumerate([(0, "Halaman Turnamen (CRUD)"), (1, "Halaman Pemain (CRUD)"), (2, "Halaman Pendaftaran dengan kartu kuota"),
                           (3, "Halaman Ronde dan Pairing"), (4, "Halaman Klasemen"), (5, "Halaman Statistik Pemain"), (6, "Halaman Replay Partai"), (7, "Halaman Kode SQL dengan konsol SELECT dan CALL"), (8, "Halaman Log SQL")], 1):
    IMG(f"docs/img/gui_{n}.png", 14.5, f"Gambar 5.{i} {t}")

H("5.1 Transparansi SQL: Log dan Kode SQL", 2)
P("Dua halaman terakhir dibuat agar apa yang terjadi di database dapat diperlihatkan. Kelas Database merekam setiap eksekusi sebagai objek LogEntry (waktu, jenis, objek, SQL persis yang dikirim, durasi, hasil, dan pesan NOTICE atau error) dan memberi tahu pendengar yang terdaftar. Halaman Log SQL hanya berlangganan ke log tersebut, sehingga lapisan akses data tidak mengenal GUI. Halaman Kode SQL menampilkan function, procedure, trigger, dan view per studi kasus beserta komentar header pembuatnya, dibaca dari berkas db/*.sql, dan menyediakan konsol yang hanya menerima satu perintah SELECT atau CALL. Dengan begitu, tombol Simpan pairing di aplikasi dapat langsung dihubungkan dengan pemanggilan pr_save_round_pairings di log.")
P("Tampilan dapat diperbesar lewat tombol A+ dan A-, pintasan Ctrl+ dan Ctrl-, atau Mode Presentasi (F11) yang membesarkan seluruh antarmuka untuk proyektor. Stylesheet dibangun oleh fungsi build_qss(scale) sehingga semua ukuran huruf dan jarak mengikuti satu faktor skala.")

# ---------------- Bab 6
H("BAB 6 PENGUJIAN")
P("Pengujian memakai pytest dan terdiri dari uji unit murni (tanpa database) dan uji integrasi (dilewati otomatis bila database tidak tersedia).")
TABLE([["Berkas", "Yang diuji"],
       ["test_models.py", "Validasi Player dan Tournament, termasuk setter setelah objek dibuat"],
       ["test_pairing.py", "Pairing genap dan ganjil, bye untuk peringkat terbawah dan tidak berulang, tanpa pertemuan ulang, kelompok skor, strategi acak yang dapat direproduksi, kelas abstrak tidak dapat diinstansiasi"],
       ["test_replay.py", "Parsing PGN, navigasi langkah, FEN, keluaran SVG"],
       ["test_integration.py", "CRUD pemain ke database, penolakan username ganda, urutan klasemen"]])
out = subprocess.run("cd /home/claude/work/chesshub_app && CHESSHUB_DSN='host=/home/claude/pg port=5499 dbname=chesshub user=postgres' python -m pytest -q tests 2>&1 | tail -3", shell=True, capture_output=True, text=True).stdout.strip()
code(out, "Kode 6.1 Hasil pytest")
P("Selain uji otomatis, alur lengkap diuji lewat GUI tanpa layar (offscreen): mencatat hasil sampai ronde otomatis tertutup, membuat ronde berikutnya, mengusulkan dan menyimpan pairing, serta menambah pemain dan turnamen, termasuk masukan salah (rating bukan angka) yang ditolak dengan pesan yang jelas.")

# ---------------- Bab 7
H("BAB 7 PEMBAGIAN TUGAS")
P("Catatan: pembagian di bawah ini masih rancangan dan harus disesuaikan dengan kontribusi sebenarnya sebelum dikumpulkan.", italic=True)
TABLE([["Anggota", "Kontribusi"],
       ["Browo Prawironegoro", "Halaman Pendaftaran, RegistrationService, uji pendaftaran"],
       ["Grama Quamatra Rahardian Baskara Mitra", "Strategi pairing, RoundService, halaman Ronde dan Replay, arsitektur dasar"],
       ["Mark Benjamin Aldric Elisa Laloh", "Halaman Klasemen dan Statistik, StatsService, uji statistik"]])

# ---------------- Bab 8
H("BAB 8 KESIMPULAN")
P("ChessHub menunjukkan empat pilar OOP dalam aplikasi yang berfungsi penuh: encapsulation lewat property bervalidasi dan koneksi privat, inheritance lewat Entity, BaseRepository, hierarki error, dan BasePage, polymorphism lewat strategi pairing dan refresh() halaman, serta abstraction lewat kelas abstrak dan lapisan service. Pola Repository, Strategy, dan Singleton dipilih karena masalah nyata di aplikasi ini, bukan sekadar memenuhi daftar. Pengembangan lanjutan yang wajar: strategi round robin, ekspor klasemen, dan impor PGN banyak partai sekaligus.")
d.save("/home/claude/work/chesshub_app/docs/Laporan_OOP_Kelompok-06.docx")
print("saved")
