"""Konfigurasi koneksi. Dapat diubah lewat variabel lingkungan."""
import os

SCHEMA = os.environ.get("CHESSHUB_SCHEMA", "kelompok_06")


def default_dsn() -> str:
    """DSN libpq; contoh: 'host=localhost port=5432 dbname=chesshub user=postgres password=...'."""
    return os.environ.get("CHESSHUB_DSN", "host=localhost port=5432 dbname=chesshub user=postgres")
