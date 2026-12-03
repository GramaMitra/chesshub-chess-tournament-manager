import re, subprocess
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

import os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")) + "/"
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
    if widths:
        t.autofit = False
        for j, w in enumerate(widths): t.columns[j].width = Cm(w)
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = t.cell(i, j); c.text = ""; r = c.paragraphs[0].add_run(v); r.font.size = Pt(10.5)
            if widths: c.width = Cm(widths[j])
            c.paragraphs[0].paragraph_format.line_spacing = 1.0
            if i == 0:
                r.bold = True
                sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:fill"), "E7E1D0"); c._tc.get_or_add_tcPr().append(sh)
    d.add_paragraph().paragraph_format.space_after = Pt(2)


from docx.enum.section import WD_SECTION, WD_ORIENT
from docx.enum.text import WD_COLOR_INDEX
def LANDSCAPE():
    x = d.add_section(WD_SECTION.NEW_PAGE); x.orientation = WD_ORIENT.LANDSCAPE
    x.page_width, x.page_height = Cm(29.7), Cm(21)
    x.left_margin = x.right_margin = Cm(2.5); x.top_margin = x.bottom_margin = Cm(2)
def PORTRAIT():
    x = d.add_section(WD_SECTION.NEW_PAGE); x.orientation = WD_ORIENT.PORTRAIT
    x.page_width, x.page_height = Cm(21), Cm(29.7)
    x.left_margin = x.right_margin = Cm(3); x.top_margin = x.bottom_margin = Cm(2.5)
def WARN(text):
    p = d.add_paragraph(); r = p.add_run(text); r.bold = True; r.font.highlight_color = WD_COLOR_INDEX.YELLOW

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
P("Repositori: https://github.com/GramaMitra/chesshub-chess-tournament-manager", False, "c")
P("Desember 2026", False, "c")
d.add_page_break()

# ---------------- Bab 1
H("BAB 1 PENDAHULUAN")
H("1.1 Latar Belakang", 2)
P("ChessHub adalah aplikasi desktop untuk mengelola turnamen catur sistem Swiss: mendaftarkan pemain dengan kuota, membuat ronde dan pairing, mencatat hasil, menghitung klasemen dan statistik, serta memutar ulang partai langkah demi langkah di papan interaktif. Basis datanya dibahas pada laporan Sistem Basis Data (PostgreSQL, skema kelompok_06). Laporan ini membahas lapisan aplikasi yang dibangun dengan Python dan PySide6, dengan fokus pada penerapan empat pilar pemrograman berorientasi objek dan pola desain.")
H("1.2 Repositori", 2)
P("Seluruh kode sumber, berkas SQL, pengujian, dan dokumentasi tersedia di repositori GitHub: https://github.com/GramaMitra/chesshub-chess-tournament-manager. Isinya: folder chesshub/ (aplikasi), db/ (empat berkas SQL kelompok), tests/ (24 tes pytest), docs/ (diagram dan tangkapan layar), serta README.md berisi cara menjalankan.")
H("1.3 Tujuan", 2)
B(["Menerapkan encapsulation, inheritance, polymorphism, dan abstraction pada kode yang benar-benar dipakai aplikasi, bukan contoh terpisah.",
   "Menerapkan pola desain Repository, Strategy, dan Singleton, dengan alasan pemilihan yang jelas.",
   "Memisahkan tanggung jawab: aturan data di database, aturan tampilan di GUI, dan logika aplikasi di lapisan model, repository, dan service."])
H("1.4 Teknologi", 2)
TABLE([["Komponen", "Teknologi"], ["Bahasa", "Python 3"], ["Database", "PostgreSQL 16 (skema kelompok_06)"],
       ["Driver", "psycopg2"], ["GUI", "PySide6 (Qt for Python)"], ["Papan catur dan PGN", "python-chess"], ["Pengujian", "pytest"]])


# ---------------- Bab 2 (analisis kebutuhan)
H("BAB 2 ANALISIS KEBUTUHAN DAN PROSES BISNIS")
H("2.1 Ruang Lingkup", 2)
P("ChessHub dipakai untuk menjalankan satu siklus turnamen catur sistem Swiss di lingkungan kampus atau klub: dari pembukaan turnamen sampai klasemen akhir dan pemutaran ulang partai. Pengelolaan manual dengan spreadsheet rawan salah pada tiga titik: pendaftar melebihi kuota, pairing yang tidak lengkap atau mempertemukan lawan yang sama, serta klasemen yang tidak mengikuti hasil terbaru. Aplikasi ini menyerahkan penegakan aturan kepada database dan memusatkan logika alur kerja di lapisan service.")
H("2.2 Aktor", 2)
TABLE([["Aktor", "Peran", "Kebutuhan utama"],
       ["Panitia (admin)", "Menyelenggarakan turnamen", "Membuat turnamen dengan kuota dan jumlah ronde; mengelola pendaftaran; melihat klasemen akhir"],
       ["Wasit", "Menjalankan ronde", "Membuat ronde, meninjau dan menyimpan pairing, mencatat hasil match"],
       ["Pelatih dan pemain", "Mengevaluasi performa", "Melihat statistik, riwayat turnamen, dan memutar ulang partai"]], widths=[3.4, 3.6, 8.0])
H("2.3 Deskripsi Proses Bisnis", 2)
P("Proses bisnis berjalan berurutan seperti pada Gambar 2.1. Warna kotak menunjukkan pelaku: panitia (kuning), wasit (biru), aplikasi atau database (hijau), dan pengguna hasil (oranye). Langkah 4 sampai 8 berulang untuk setiap ronde sampai ronde terakhir selesai.")
IMG("docs/uml/proses.png", 10.5, "Gambar 2.1 Alur proses bisnis turnamen ChessHub")
H("2.4 Kebutuhan Fungsional", 2)
TABLE([["ID", "Kebutuhan", "Aktor", "Diwujudkan oleh"],
       ["F01", "Mengelola data pemain (tambah, ubah, hapus)", "Panitia", "PlayersPage, PlayerRepository, Player"],
       ["F02", "Mengelola turnamen (tambah, ubah, batalkan, hapus) dengan kuota dan jumlah ronde", "Panitia", "TournamentsPage, TournamentRepository, Tournament"],
       ["F03", "Mendaftarkan pemain; kuota ditolak otomatis bila penuh", "Panitia", "RegistrationService.register, pr_register_player"],
       ["F04", "Mengonfirmasi atau membatalkan pendaftaran", "Panitia", "RegistrationService.confirm / withdraw, pr_set_registration_status"],
       ["F05", "Membuat ronde berikutnya", "Wasit", "RoundService.create_next_round, RoundRepository.create_next"],
       ["F06", "Mengusulkan pairing (Swiss atau acak), meninjau, lalu menyimpan secara atomik", "Wasit", "PairingStrategy, RoundService.propose_pairings / save_pairings, pr_save_round_pairings"],
       ["F07", "Mencatat hasil match; ronde dan turnamen tertutup otomatis", "Wasit", "RoundService.record_result, pr_record_match_result"],
       ["F08", "Menampilkan klasemen dengan peringkat sama untuk poin sama", "Panitia", "StatsService.standings, fn_standings"],
       ["F09", "Menampilkan statistik pemain dan riwayat turnamen", "Pelatih, pemain", "StatsService.player_stats / player_history"],
       ["F10", "Memutar ulang partai langkah demi langkah dan mengimpor PGN", "Semua", "ReplayService, GameReplay, MoveRepository"],
       ["F11", "Menampilkan log SQL dan kode SQL per studi kasus", "Semua", "Database.log, LogPage, SqlCodePage"]], widths=[1.1, 5.9, 2.1, 5.9])
H("2.5 Kebutuhan Non-Fungsional", 2)
TABLE([["Aspek", "Kebutuhan", "Cara dipenuhi"],
       ["Integritas data", "Aturan bisnis tidak boleh bisa dilewati dari sisi aplikasi", "Constraint, trigger, dan stored procedure PostgreSQL; aplikasi menerjemahkan RAISE EXCEPTION menjadi BusinessRuleError"],
       ["Keandalan", "Pairing dan langkah partai tersimpan utuh atau tidak sama sekali", "pr_save_round_pairings dan Database.transaction() (MoveRepository.replace_game)"],
       ["Kemudahan diuji", "Logika inti dapat diuji tanpa database", "Domain murni (models, pairing, replay) dan dependency injection pada service"],
       ["Kemudahan pemeliharaan", "Aturan atau strategi baru tidak mengubah kode lama", "Arsitektur empat lapisan; strategi pairing baru cukup subkelas baru"],
       ["Kemudahan penggunaan", "Kesalahan dijelaskan dengan bahasa yang jelas; tampilan terbaca di proyektor", "Satu titik penangkapan kesalahan di GUI; tombol A+ / A- dan Mode Presentasi (F11)"],
       ["Keterlacakan", "Setiap perintah ke database dapat ditunjukkan", "Halaman Log SQL dan Kode SQL"],
       ["Reprodusibilitas", "Hasil pairing acak dapat diulang", "RandomPairing memakai seed"],
       ["Portabilitas", "Mudah dipasang di komputer lain", "Python 3, PySide6, PostgreSQL 16; koneksi lewat variabel CHESSHUB_DSN"]], widths=[3.0, 5.2, 6.8])
H("2.6 Aturan Bisnis", 2)
P("Aturan berikut diringkas dari laporan Sistem Basis Data (Tabel 2.9 pada laporan tersebut). Kolom kanan menunjukkan tempat aturan ditegakkan.")
TABLE([["No", "Aturan bisnis", "Ditegakkan oleh"],
       ["1", "Pemain putih dan hitam dalam satu match harus berbeda", "Database: CHECK ck_match_players"],
       ["2", "Pemain match atau bye harus berstatus confirmed; maksimal satu match atau bye per ronde", "Database: trigger trg_match_rules, trg_bye_rules"],
       ["3", "Peserta aktif (pending dan confirmed) tidak boleh melebihi kuota", "Database: trigger trg_registration_capacity"],
       ["4", "Nomor ronde unik dan tidak melebihi total ronde", "Database: trigger trg_round_rules dan UNIQUE"],
       ["5", "Pendaftaran hanya untuk turnamen upcoming; pemain dengan match belum selesai tidak boleh mundur", "Database: pr_register_player, pr_set_registration_status"],
       ["6", "Pairing harus lengkap, ronde sebelumnya harus selesai, bye wajib bila peserta ganjil", "Database: pr_save_round_pairings (transaksi atomik)"],
       ["7", "Ronde dan turnamen ditutup otomatis saat match terakhir selesai", "Database: pr_record_match_result"],
       ["8", "Klasemen dan statistik diturunkan dari hasil, tidak disimpan", "Database: v_player_results, fn_standings, fn_player_stats"],
       ["9", "Pairing Swiss: urut poin lalu rating, hindari pertemuan ulang, bye untuk peringkat terbawah yang belum pernah bye", "Aplikasi: SwissPairing dan PairingStrategy (pairing.py)"],
       ["10", "Data pemain dan turnamen valid (rating 0 sampai 3500, tanggal selesai tidak sebelum tanggal mulai, kuota positif)", "Aplikasi: setter Player dan Tournament; database: CHECK"]], widths=[0.9, 8.1, 6.0])

# ---------------- Bab 3 (arsitektur)
H("BAB 3 ARSITEKTUR DAN DIAGRAM KELAS")
P("Aplikasi dibagi menjadi empat lapisan. Panah ketergantungan hanya mengarah ke bawah, sehingga GUI tidak pernah menulis SQL dan database tidak tahu apa pun tentang GUI.")
TABLE([["Lapisan", "Modul", "Tanggung jawab"],
       ["Presentasi", "chesshub/gui/", "Jendela, halaman, tabel, dan dialog; menangkap kesalahan dan menampilkannya sebagai pesan"],
       ["Service", "chesshub/services.py", "Alur kerja: pendaftaran, ronde dan pairing, statistik, replay"],
       ["Domain", "models.py, pairing.py, replay.py", "Entitas bervalidasi, algoritma pairing, pemutar partai (tanpa akses database)"],
       ["Akses data", "database.py, repositories/", "Koneksi, kueri, pemanggilan stored procedure, penerjemahan kesalahan"]])
P("Pembagian ini sejalan dengan sisi database. Aturan integritas (kuota, status ronde, legalitas match) dijaga trigger di PostgreSQL, sedangkan aplikasi menerjemahkan pesan RAISE EXCEPTION dari trigger menjadi BusinessRuleError yang ramah pengguna. Dengan demikian aturan hanya ditulis satu kali, di tempat yang tidak bisa dilewati.")
P("Diagram kelas dipecah menjadi enam gambar agar terbaca. Panah berkepala segitiga kosong menunjukkan pewarisan, garis putus-putus menunjukkan ketergantungan, dan belah ketupat kosong menunjukkan agregasi.")
IMG("docs/uml/entity.png", 8.5, "Gambar 3.1 Diagram kelas entitas dan model domain")
IMG("docs/uml/pairing.png", 12, "Gambar 3.2 Diagram kelas strategi pairing dan pemutar partai")
IMG("docs/uml/repo.png", 15.5, "Gambar 3.3 Diagram kelas akses data (Database dan repository)")
IMG("docs/uml/errors.png", 11, "Gambar 3.4 Hierarki kesalahan aplikasi")
LANDSCAPE()
IMG("docs/uml/service.png", 22, "Gambar 3.5 Diagram kelas lapisan service")
IMG("docs/uml/gui.png", 22, "Gambar 3.6 Diagram kelas antarmuka pengguna")
PORTRAIT()
H("3.1 Daftar Kelas Utama", 2)
TABLE([["Kelas", "Lapisan", "Jenis", "Tanggung jawab"],
       ["Entity", "Domain", "Abstrak", "Induk entitas: id dan kontrak describe()"],
       ["Player, Tournament", "Domain", "Konkret", "Entitas bervalidasi (property dan setter)"],
       ["Round, Match, Move, PairingResult", "Domain", "Dataclass", "Objek nilai tak berubah (immutable)"],
       ["PairingStrategy", "Domain", "Abstrak", "Template method pair(); subkelas mengisi _order()"],
       ["SwissPairing, RandomPairing", "Domain", "Konkret", "Dua strategi pairing yang dapat ditukar"],
       ["GameReplay", "Domain", "Konkret", "Pemutar partai: navigasi langkah, FEN, SVG papan"],
       ["Database", "Akses data", "Singleton", "Koneksi tunggal, transaksi, pemanggilan procedure, log SQL"],
       ["BaseRepository dan tiga turunannya", "Akses data", "Abstrak dan konkret", "CRUD pemain, turnamen, ronde"],
       ["MatchRepository, MoveRepository", "Akses data", "Konkret", "Baca match; simpan langkah partai secara atomik"],
       ["RegistrationService, RoundService, StatsService, ReplayService", "Service", "Konkret", "Alur kerja untuk GUI (fasad)"],
       ["ChessHubError dan empat turunannya", "Lintas lapisan", "Pengecualian", "Kesalahan terstruktur untuk GUI"],
       ["MainWindow, BasePage, sembilan halaman", "Presentasi", "Abstrak dan konkret", "Navigasi dan tampilan"]], widths=[4.8, 2.3, 2.7, 5.2])

# ---------------- Bab 3
H("BAB 4 EMPAT PILAR OOP")
H("4.1 Encapsulation", 2)
P("Data pada objek disembunyikan di balik atribut berawalan garis bawah dan hanya dapat diubah melalui property yang memvalidasi nilainya. Objek Player dan Tournament tidak pernah berada dalam keadaan tidak valid: pelanggaran memunculkan ValidationError sebelum data menyentuh database. Koneksi database juga privat (_conn) dan hanya diakses lewat metode query, execute, call, dan transaction.")
code(src("chesshub/models.py", 87, 102), "Kode 4.1 Setter fide_rating pada Player (models.py)")
P("Pada kelas Database, status transaksi (_in_tx) dan daftar notice juga tertutup. Pemanggil tidak perlu tahu kapan commit atau rollback terjadi: blok transaction() menanganinya, sehingga penyimpanan satu partai beserta seluruh langkahnya bersifat atomik (MoveRepository.replace_game).")
H("4.2 Inheritance", 2)
P("Pewarisan dipakai di empat tempat, masing-masing menghilangkan duplikasi nyata:")
B(["Entity adalah induk Player dan Tournament; id, __repr__, dan kontrak describe() ditulis sekali.",
   "BaseRepository adalah induk PlayerRepository, TournamentRepository, dan RoundRepository; satu konstruktor menyuntikkan Database. MatchRepository dan MoveRepository sengaja berdiri sendiri karena bersifat baca-saja atau bertransaksi khusus, sehingga tidak perlu memenuhi kontrak CRUD penuh.",
   "ChessHubError adalah induk ValidationError, NotFoundError, BusinessRuleError, dan DatabaseUnavailableError, sehingga GUI cukup menangkap satu tipe di satu tempat (fungsi guarded) tetapi tetap bisa membedakan jenis kesalahan bila perlu.",
   "BasePage (QWidget) adalah induk seluruh halaman GUI; konstruktor, tata letak, dan fungsi say() dipakai bersama."])
code(src("chesshub/models.py", 21, 36), "Kode 4.2 Kelas dasar Entity (models.py)")
H("4.3 Polymorphism", 2)
P("Polimorfisme muncul pada dua titik utama. Pertama, RoundService menerima objek PairingStrategy apa pun dan memanggil pair() tanpa tahu apakah itu SwissPairing atau RandomPairing; pengguna memilihnya dari combobox di halaman Ronde. Kedua, MainWindow memanggil refresh() pada setiap halaman tanpa tahu isi halaman itu; setiap subkelas BasePage mengimplementasikannya sendiri. Metode describe() pada Player dan Tournament juga berperilaku berbeda per tipe tetapi dipakai seragam untuk mengisi combobox.")
code(src("chesshub/pairing.py", 91, 109), "Kode 4.3 Dua subkelas yang mengoverride _order() (pairing.py)")
code(src("chesshub/services.py", 59, 63), "Kode 4.4 RoundService memakai strategi tanpa tahu jenisnya (services.py)")
H("4.4 Abstraction", 2)
P("Kelas abstrak (ABC) mendefinisikan kontrak tanpa implementasi: Entity.describe(), PairingStrategy._order(), dan seluruh metode CRUD pada BaseRepository. Kelas abstrak tidak dapat diinstansiasi, dan ini diuji (test_abstract_cannot_instantiate). Abstraksi juga tampak pada level lapisan: GUI hanya mengenal metode service seperti save_pairings() dan tidak mengetahui bahwa di baliknya ada stored procedure pr_save_round_pairings dengan penguncian baris.")
code(src("chesshub/repositories/base.py", 17, 39), "Kode 4.5 Kontrak BaseRepository (repositories/base.py)")
P("Pairing memakai template method: PairingStrategy.pair() menetapkan urutan langkah yang tetap (validasi, urutkan, pilih bye, pasangkan tanpa pertemuan ulang, tentukan warna), sedangkan subkelas hanya mengisi langkah yang berbeda, yaitu urutan pemain.")
code(src("chesshub/pairing.py", 37, 54), "Kode 4.6 Template method pair() (pairing.py)")

# ---------------- Bab 4
H("BAB 5 POLA DESAIN")
TABLE([["Pola", "Kelas", "Masalah yang diselesaikan"],
       ["Repository", "BaseRepository dan turunannya", "Semua SQL terkumpul di satu lapisan; service dan GUI bekerja dengan objek, bukan baris mentah"],
       ["Strategy", "PairingStrategy, SwissPairing, RandomPairing", "Algoritma pairing dapat diganti saat berjalan; strategi baru (round robin) cukup subkelas baru"],
       ["Singleton", "Database", "Satu koneksi bersama untuk seluruh aplikasi, tanpa variabel global yang dilempar-lempar"]])
H("5.1 Strategy", 2)
P("Pola ini dipilih karena aturan pairing memang berbeda antarturnamen. Strategi bersifat murni: menerima PairingContext (peserta, skor, riwayat pertemuan) dan mengembalikan PairingResult, tanpa menyentuh database. Karena itu strategi dapat diuji tanpa database (tests/test_pairing.py), sementara penyimpanan atomik diserahkan ke stored procedure. Alur di GUI adalah usulkan, tinjau, lalu simpan, sehingga pengguna dapat membatalkan usulan yang tidak diinginkan.")
H("5.2 Repository", 2)
P("Contoh manfaatnya: ketika ditambahkan kolom atau tabel, hanya repository yang berubah. Repository juga menerjemahkan baris database menjadi objek domain lewat from_row(), sehingga validasi domain tetap berlaku untuk data yang dibaca.")
H("5.3 Singleton", 2)
P("Database mengimplementasikan Singleton lewat __new__. Metode reset() dan configure() disediakan agar pengujian dan pergantian database tidak terkunci pada instance lama. Konfigurasi koneksi dibaca dari variabel lingkungan CHESSHUB_DSN.")
code(src("chesshub/database.py", 19, 35), "Kode 5.1 Singleton Database (database.py)")
H("5.4 Pola pendukung", 2)
P("Service layer (RegistrationService, RoundService, StatsService, ReplayService) menjadi fasad bagi GUI. Dependency injection dipakai pada konstruktor (parameter db dan strategy) sehingga mudah diganti saat pengujian.")

# ---------------- Bab 5
H("BAB 6 ANTARMUKA PENGGUNA")
P("GUI dibangun dengan PySide6: sidebar navigasi di kiri dan sembilan halaman di kanan, dengan gaya yang seragam melalui satu stylesheet. Setiap aksi yang gagal ditangkap di satu tempat dan ditampilkan sebagai kotak pesan yang menjelaskan alasan penolakan dari database.")
for i, (n, t) in enumerate([(0, "Halaman Turnamen (CRUD)"), (1, "Halaman Pemain (CRUD)"), (2, "Halaman Pendaftaran dengan kartu kuota"),
                           (3, "Halaman Ronde dan Pairing"), (4, "Halaman Klasemen"), (5, "Halaman Statistik Pemain"), (6, "Halaman Replay Partai"), (7, "Halaman Kode SQL dengan konsol SELECT dan CALL"), (8, "Halaman Log SQL")], 1):
    IMG(f"docs/img/gui_{n}.png", 14.5, f"Gambar 6.{i} {t}")

H("6.1 Transparansi SQL: Log dan Kode SQL", 2)
P("Dua halaman terakhir dibuat agar apa yang terjadi di database dapat diperlihatkan. Kelas Database merekam setiap eksekusi sebagai objek LogEntry (waktu, jenis, objek, SQL persis yang dikirim, durasi, hasil, dan pesan NOTICE atau error) dan memberi tahu pendengar yang terdaftar. Halaman Log SQL hanya berlangganan ke log tersebut, sehingga lapisan akses data tidak mengenal GUI. Halaman Kode SQL menampilkan function, procedure, trigger, dan view per studi kasus beserta komentar header pembuatnya, dibaca dari berkas db/*.sql, dan menyediakan konsol yang hanya menerima satu perintah SELECT atau CALL. Dengan begitu, tombol Simpan pairing di aplikasi dapat langsung dihubungkan dengan pemanggilan pr_save_round_pairings di log.")
P("Tampilan dapat diperbesar lewat tombol A+ dan A-, pintasan Ctrl+ dan Ctrl-, atau Mode Presentasi (F11) yang membesarkan seluruh antarmuka untuk proyektor. Stylesheet dibangun oleh fungsi build_qss(scale) sehingga semua ukuran huruf dan jarak mengikuti satu faktor skala.")

# ---------------- Bab 6
H("BAB 7 PENGUJIAN")
P("Pengujian memakai pytest dan terdiri dari uji unit murni (tanpa database) dan uji integrasi (dilewati otomatis bila database tidak tersedia).")
TABLE([["Berkas", "Yang diuji"],
       ["test_models.py", "Validasi Player dan Tournament, termasuk setter setelah objek dibuat"],
       ["test_pairing.py", "Pairing genap dan ganjil, bye untuk peringkat terbawah dan tidak berulang, tanpa pertemuan ulang, kelompok skor, strategi acak yang dapat direproduksi, kelas abstrak tidak dapat diinstansiasi"],
       ["test_replay.py", "Parsing PGN, navigasi langkah, FEN, keluaran SVG"],
       ["test_sqlsource.py", "Pembaca blok SQL (function, view) dan kelengkapan tiga studi kasus untuk halaman Kode SQL"],
       ["test_integration.py", "CRUD pemain ke database, penolakan username ganda, urutan klasemen"]])
out = "\n".join(open(ROOT + "docs/pytest_output.txt", encoding="utf-8").read().strip().split("\n")[-3:])
code(out, "Kode 7.1 Hasil pytest")
P("Selain uji otomatis, alur lengkap diuji lewat GUI tanpa layar (offscreen): mencatat hasil sampai ronde otomatis tertutup, membuat ronde berikutnya, mengusulkan dan menyimpan pairing, serta menambah pemain dan turnamen, termasuk masukan salah (rating bukan angka) yang ditolak dengan pesan yang jelas.")


H("7.1 Method Kritis dan Pengujiannya", 2)
P("Method disebut kritis bila kesalahannya merusak data atau aturan inti turnamen. Tabel berikut memetakan method tersebut ke uji yang memeriksanya.")
TABLE([["Method kritis", "Mengapa kritis", "Uji (berkas::fungsi)"],
       ["Player (konstruktor dan setter fide_rating)", "Data tidak valid tidak boleh menyentuh database", "test_models::test_player_valid, test_player_invalid (4 kasus), test_setter_validates_after_creation"],
       ["Tournament.set_dates, setter max_participants", "Tanggal terbalik atau kuota nol merusak jadwal", "test_models::test_tournament_dates_and_quota"],
       ["PairingStrategy.pair (template method)", "Menentukan lengkapnya pasangan satu ronde", "test_pairing::test_swiss_even, test_swiss_odd_gives_bye_to_lowest, test_too_few_players"],
       ["PairingStrategy._choose_bye", "Bye harus adil dan tidak berulang", "test_pairing::test_swiss_odd_gives_bye_to_lowest, test_bye_not_repeated"],
       ["PairingStrategy._solve", "Menghindari pertemuan ulang bila bisa", "test_pairing::test_no_rematch_when_avoidable"],
       ["SwissPairing._order", "Pemain dengan poin sama harus bertemu", "test_pairing::test_score_groups_paired_together"],
       ["RandomPairing (seed)", "Hasil harus dapat direproduksi", "test_pairing::test_random_is_reproducible_and_polymorphic"],
       ["PairingStrategy (kelas abstrak)", "Tidak boleh diinstansiasi", "test_pairing::test_abstract_cannot_instantiate"],
       ["PairingResult.to_json", "Format yang dikirim ke pr_save_round_pairings", "test_pairing::test_json_shape"],
       ["parse_pgn", "Dasar seluruh pemutaran partai", "test_replay::test_parse_pgn"],
       ["GameReplay (goto, first, last, next, prev, fen, svg)", "Navigasi tidak boleh keluar batas", "test_replay::test_navigation_and_fen"],
       ["sqlsource._blocks, CASES", "Halaman Kode SQL membaca berkas db/*.sql", "test_sqlsource::test_blocks_parse_function_and_view, test_cases_cover_three_members"],
       ["PlayerRepository (add, get, update, delete)", "Jalur tulis ke database", "test_integration::test_player_crud_roundtrip (butuh DB)"],
       ["PlayerRepository.add (username ganda)", "Pelanggaran UNIQUE harus menjadi ChessHubError", "test_integration::test_duplicate_username_rejected (butuh DB)"],
       ["StatsService.standings", "Urutan klasemen harus benar", "test_integration::test_standings_ranked (butuh DB)"],
       ["Database.query, Database.call, Database.log", "Pencatatan SELECT, CALL, dan kesalahan", "test_integration::test_log_records_calls_and_errors (butuh DB)"]], widths=[4.4, 4.0, 6.6])
P("Uji unit murni (20 dari 24) berjalan tanpa database dan selesai dalam sekitar satu detik. Empat uji integrasi memerlukan PostgreSQL dengan skema kelompok_06 dan dilewati otomatis bila database tidak tersedia. Pada lingkungan dengan database, seluruh 24 uji dijalankan dengan perintah python -m pytest -v tests.")

# ---------------- Bab 7
H("BAB 8 LOG KONTRIBUSI ANGGOTA")
H("8.1 Pembagian Peran pada Basis Data", 2)
P("Bagian ini mengikuti pembagian tugas pada laporan Sistem Basis Data (Bab 3 laporan tersebut) dan nama pembuat pada komentar header setiap berkas SQL.")
TABLE([["Anggota", "Peran di basis data", "Studi kasus dan berkas"],
       ["Browo Prawironegoro", "ERD dan TRD, skrip DDL, constraint, dan trigger aturan bisnis", "A: pendaftaran dan kuota (db/kelompok_06_01082250038.sql)"],
       ["Grama Quamatra Rahardian Baskara Mitra", "Data sampel dan kamus data", "B: pairing dan hasil ronde (db/kelompok_06_01082250013.sql)"],
       ["Mark Benjamin Aldric Elisa Laloh", "Aturan bisnis, pengujian skema, laporan Bagian I", "C: klasemen dan statistik (db/kelompok_06_01082250009.sql)"]], widths=[4.2, 5.2, 5.6])
H("8.2 Kontribusi pada Aplikasi", 2)
WARN("DRAFT: konfirmasi kontribusi di bawah dengan seluruh anggota, sesuaikan, lalu hapus baris ini sebelum dikumpulkan.")
TABLE([["Anggota", "Modul aplikasi", "Pengujian", "Dokumentasi"],
       ["Browo Prawironegoro", "Halaman Pendaftaran, RegistrationService", "[isi]", "[isi]"],
       ["Grama Quamatra Rahardian Baskara Mitra", "Strategi pairing, RoundService, halaman Ronde dan Replay, arsitektur dasar", "test_pairing, test_replay", "[isi]"],
       ["Mark Benjamin Aldric Elisa Laloh", "Halaman Klasemen dan Statistik, StatsService", "test_integration (klasemen)", "[isi]"]], widths=[3.8,5.4,2.9,2.9])
H("8.3 Bukti Kontribusi", 2)
P("Seluruh kode, berkas SQL, pengujian, dan dokumentasi berada di repositori GitHub yang dicantumkan pada sampul. Riwayat commit repositori menjadi bukti kontribusi sesuai kolom modul di atas.")

# ---------------- Bab 8
H("BAB 9 KESIMPULAN")
P("ChessHub menunjukkan empat pilar OOP dalam aplikasi yang berfungsi penuh: encapsulation lewat property bervalidasi dan koneksi privat, inheritance lewat Entity, BaseRepository, hierarki error, dan BasePage, polymorphism lewat strategi pairing dan refresh() halaman, serta abstraction lewat kelas abstrak dan lapisan service. Pola Repository, Strategy, dan Singleton dipilih karena masalah nyata di aplikasi ini, bukan sekadar memenuhi daftar. Pengembangan lanjutan yang wajar: strategi round robin, ekspor klasemen, dan impor PGN banyak partai sekaligus.")
d.save(ROOT + "docs/Laporan_OOP_Kelompok-06.docx")
print("saved")
