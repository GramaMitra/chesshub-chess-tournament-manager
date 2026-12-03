"""Lapisan akses database.

Database memakai pola Singleton: seluruh aplikasi berbagi satu objek dan satu koneksi.
Koneksi bersifat privat (encapsulation); pemanggil hanya memakai metode publik:
query(), execute(), call(), dan transaction().
"""
from __future__ import annotations

from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
import time
from typing import Any, Iterator, Optional, Sequence

import psycopg2
import psycopg2.extras

from .config import SCHEMA, default_dsn
from .errors import BusinessRuleError, DatabaseUnavailableError, NotFoundError


@dataclass(frozen=True)
class LogEntry:
    """Satu catatan eksekusi SQL (untuk halaman Log SQL)."""
    at: datetime
    kind: str          # SELECT / CALL / DML
    target: str        # nama objek (fn_..., pr_...) atau tabel
    sql: str           # SQL persis seperti yang dikirim ke database
    ms: float
    ok: bool
    rows: int
    message: str       # NOTICE atau pesan error


def _classify(sql: str) -> tuple[str, str]:
    import re
    text = " ".join(sql.split())
    head = text.split(" ", 1)[0].upper() if text else ""
    m = re.search(r"\b(?:CALL|FROM|INTO|UPDATE|DELETE FROM)\s+(?:\w+\.)?(\w+)", text, re.I)
    target = m.group(1) if m else "-"
    kind = "CALL" if head == "CALL" else "SELECT" if head in ("SELECT", "WITH") else "DML"
    if kind == "SELECT":
        fm = re.search(r"\b(fn_\w+|v_\w+)", text)
        target = fm.group(1) if fm else target
    return kind, target


class Database:
    _instance: Optional["Database"] = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, dsn: Optional[str] = None, schema: str = SCHEMA):
        if self._initialized and dsn is None:
            return
        self._dsn = dsn or default_dsn()
        self._schema = schema
        self._conn = None
        self._notices: list[str] = []
        self._in_tx = False
        self._log: deque = deque(maxlen=2000)
        self._listeners: list = []
        self._initialized = True

    # ------------------------------------------------------------------ siklus hidup
    @classmethod
    def reset(cls) -> None:
        """Tutup koneksi dan lupakan instance (dipakai pengujian dan ganti database)."""
        if cls._instance is not None:
            cls._instance.close()
        cls._instance = None

    @classmethod
    def configure(cls, dsn: str, schema: str = SCHEMA) -> "Database":
        cls.reset()
        inst = cls(dsn, schema)
        return inst

    def _connect(self):
        if self._conn is not None and not self._conn.closed:
            return self._conn
        try:
            self._conn = psycopg2.connect(self._dsn, options=f"-c search_path={self._schema},public")
        except psycopg2.OperationalError as exc:
            raise DatabaseUnavailableError(f"Tidak dapat terhubung ke database: {exc}".strip()) from exc
        self._conn.autocommit = False
        return self._conn

    def close(self) -> None:
        if self._conn is not None and not self._conn.closed:
            self._conn.close()
        self._conn = None

    def is_available(self) -> bool:
        try:
            self.query("SELECT 1")
            return True
        except ChessHubErrorTypes:
            return False

    # ------------------------------------------------------------------ eksekusi
    @property
    def notices(self) -> list[str]:
        """Pesan RAISE NOTICE dari panggilan terakhir (dibersihkan setiap eksekusi baru)."""
        return list(self._notices)

    def _cursor(self):
        conn = self._connect()
        del conn.notices[:]
        return conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    def _collect_notices(self) -> None:
        raw = self._conn.notices if self._conn else []
        self._notices = [n.replace("NOTICE:", "").strip() for n in raw]

    def _translate(self, exc: psycopg2.Error) -> Exception:
        msg = (exc.diag.message_primary if getattr(exc, "diag", None) and exc.diag.message_primary else str(exc)).strip()
        if isinstance(exc, (psycopg2.errors.RaiseException, psycopg2.errors.CheckViolation,
                            psycopg2.errors.UniqueViolation, psycopg2.errors.ForeignKeyViolation,
                            psycopg2.errors.NotNullViolation)):
            return BusinessRuleError(msg)
        if isinstance(exc, psycopg2.OperationalError):
            return DatabaseUnavailableError(msg)
        return BusinessRuleError(msg)

    # ------------------------------------------------------------------ log
    @property
    def log(self) -> list[LogEntry]:
        return list(self._log)

    def clear_log(self) -> None:
        self._log.clear()
        self._notify(None)

    def add_listener(self, fn) -> None:
        self._listeners.append(fn)

    def _notify(self, entry) -> None:
        for fn in list(self._listeners):
            try:
                fn(entry)
            except Exception:  # listener tidak boleh mengganggu eksekusi SQL
                pass

    def _record(self, cur, sql: str, t0: float, ok: bool, rows: int, message: str) -> None:
        sent = cur.query.decode("utf-8", "replace") if getattr(cur, "query", None) else sql
        kind, target = _classify(sent)
        entry = LogEntry(datetime.now(), kind, target, sent.strip(), (time.perf_counter() - t0) * 1000, ok, rows, message)
        self._log.append(entry)
        self._notify(entry)

    def _finish_ok(self) -> None:
        if not self._in_tx:
            self._conn.commit()
        self._collect_notices()

    def _finish_error(self) -> None:
        if not self._in_tx:
            self._conn.rollback()

    def query(self, sql: str, params: Sequence[Any] | None = None) -> list[dict]:
        """SELECT: kembalikan semua baris sebagai list of dict."""
        cur = self._cursor()
        t0 = time.perf_counter()
        try:
            cur.execute(sql, params)
            rows = [dict(r) for r in cur.fetchall()] if cur.description else []
            self._finish_ok()
            self._record(cur, sql, t0, True, len(rows), " | ".join(self._notices))
            return rows
        except psycopg2.Error as exc:
            self._finish_error()
            err = self._translate(exc)
            self._record(cur, sql, t0, False, 0, str(err))
            raise err from exc
        finally:
            cur.close()

    def query_one(self, sql: str, params: Sequence[Any] | None = None) -> Optional[dict]:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def execute(self, sql: str, params: Sequence[Any] | None = None) -> int:
        """INSERT/UPDATE/DELETE/CALL: commit otomatis; kembalikan jumlah baris terpengaruh."""
        cur = self._cursor()
        t0 = time.perf_counter()
        try:
            cur.execute(sql, params)
            n = cur.rowcount
            self._finish_ok()
            self._record(cur, sql, t0, True, max(n, 0), " | ".join(self._notices))
            return n
        except psycopg2.Error as exc:
            self._finish_error()
            err = self._translate(exc)
            self._record(cur, sql, t0, False, 0, str(err))
            raise err from exc
        finally:
            cur.close()

    def call(self, procedure: str, *args: Any) -> list[str]:
        """CALL stored procedure dan kembalikan pesan NOTICE-nya."""
        placeholders = ", ".join(["%s"] * len(args))
        self.execute(f"CALL {procedure}({placeholders})", args)
        return self.notices

    @contextmanager
    def transaction(self) -> Iterator["Database"]:
        """Beberapa perintah dalam satu transaksi: commit bila semua sukses, rollback bila ada yang gagal."""
        conn = self._connect()
        self._in_tx = True
        try:
            yield self
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._in_tx = False


ChessHubErrorTypes = (DatabaseUnavailableError, BusinessRuleError, NotFoundError)
