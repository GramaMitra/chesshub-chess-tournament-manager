# ChessHub - Chess Tournament Management System with Interactive Game Replay

Proyek akhir Sistem Basis Data dan Pemrograman Berorientasi Objek, Kelompok 6.
Python 3, PostgreSQL 16, PySide6.

## Anggota
| NIM | Nama | Studi kasus (SBD) |
|---|---|---|
| 01082250038 | Browo Prawironegoro | A - Pendaftaran peserta dan kuota |
| 01082250013 | Grama Quamatra Rahardian Baskara Mitra | B - Pairing dan hasil ronde |
| 01082250009 | Mark Benjamin Aldric Elisa Laloh | C - Klasemen dan statistik |

## Menjalankan
1. Buat database dan muat skema (urutan penting):
   ```
   createdb chesshub
   psql -d chesshub -f db/kelompok_06_database.sql
   psql -d chesshub -f db/kelompok_06_01082250038.sql
   psql -d chesshub -f db/kelompok_06_01082250013.sql
   psql -d chesshub -f db/kelompok_06_01082250009.sql
   ```
2. Pasang dependensi: `pip install -r requirements.txt`
3. Atur koneksi (opsional): `export CHESSHUB_DSN="host=localhost port=5432 dbname=chesshub user=postgres password=..."`
4. Jalankan aplikasi: `python -m chesshub`
5. Uji: `python -m pytest -q tests` (uji integrasi dilewati bila database tidak tersedia)

## Fitur tampilan
- **Log SQL**: setiap perintah ke database (waktu, durasi, hasil, SQL lengkap), cocok untuk menunjukkan pemanggilan `pr_...` saat demo.
- **Kode SQL**: function, procedure, trigger, dan view per studi kasus (dibaca dari `db/*.sql`, atau dari database bila berkas tidak ada) dengan konsol SELECT/CALL.
- **Ukuran huruf**: tombol A- dan A+ di sidebar, Ctrl+ / Ctrl-, Ctrl+0 untuk reset, dan **Mode Presentasi** (F11) yang membesarkan seluruh tampilan untuk proyektor.

## Struktur
- `chesshub/models.py` - entitas dan validasi (encapsulation, inheritance)
- `chesshub/pairing.py` - strategi pairing (Strategy, polymorphism, abstraction)
- `chesshub/database.py` - koneksi tunggal (Singleton)
- `chesshub/repositories/` - akses data (Repository)
- `chesshub/services.py` - logika aplikasi, memanggil stored procedure dan function
- `chesshub/sqlsource.py` - pembaca kode SQL per studi kasus untuk halaman Kode SQL
- `chesshub/replay.py` - pemutar ulang partai (python-chess)
- `chesshub/gui/` - antarmuka PySide6
- `docs/` - diagram UML dan laporan


## Repositori

Tautan GitHub: https://github.com/GramaMitra/chesshub-chess-tournament-manager 
