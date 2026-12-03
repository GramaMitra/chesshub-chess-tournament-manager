"""Membaca kode objek PL/pgSQL (lengkap dengan komentar header) dari berkas db/*.sql.

Bila berkas tidak ditemukan, kode diambil dari database lewat pg_get_functiondef
(tanpa komentar header, karena komentar tidak disimpan PostgreSQL).
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .database import Database

# Pengelompokan objek ke studi kasus (sesuai laporan SBD)
CASES = {
    "A": ("Kasus A - Pendaftaran dan kuota", "Browo Prawironegoro",
          ["pr_register_player", "pr_set_registration_status", "fn_registration_overview", "fn_check_registration_capacity"]),
    "B": ("Kasus B - Pairing dan hasil ronde", "Grama Quamatra Rahardian Baskara Mitra",
          ["pr_save_round_pairings", "pr_record_match_result", "fn_round_summary", "fn_check_match_rules",
           "fn_check_bye_rules", "fn_check_round_rules"]),
    "C": ("Kasus C - Klasemen dan statistik", "Mark Benjamin Aldric Elisa Laloh",
          ["fn_standings", "fn_player_stats", "fn_player_history", "v_player_results"]),
}

# Contoh pemanggilan untuk konsol SQL
EXAMPLES = {
    "fn_registration_overview": "SELECT * FROM fn_registration_overview(2);",
    "pr_register_player": "CALL pr_register_player(1, 1);  -- turnamen 1 sudah selesai: ditolak",
    "pr_set_registration_status": "-- CALL pr_set_registration_status(<player>, <turnamen>, 'confirmed');",
    "fn_round_summary": "SELECT * FROM fn_round_summary(1);",
    "pr_record_match_result": "-- CALL pr_record_match_result(<match_id>, '1-0', NULL);",
    "pr_save_round_pairings": "-- CALL pr_save_round_pairings(<round_id>, '[{\"white\":1,\"black\":2}]'::jsonb, NULL);",
    "fn_standings": "SELECT * FROM fn_standings(1);",
    "fn_player_stats": "SELECT * FROM fn_player_stats(1);",
    "fn_player_history": "SELECT * FROM fn_player_history(1);",
    "v_player_results": "SELECT * FROM v_player_results LIMIT 20;",
}


@dataclass(frozen=True)
class SqlObject:
    name: str
    kind: str      # FUNCTION / PROCEDURE / VIEW / TRIGGER FUNCTION
    case: str      # A / B / C
    code: str
    source: str    # nama berkas atau "database"


def _sql_dir() -> Optional[Path]:
    env = os.environ.get("CHESSHUB_SQL_DIR")
    for p in ([Path(env)] if env else []) + [Path(__file__).resolve().parent.parent / "db"]:
        if p.is_dir() and list(p.glob("*.sql")):
            return p
    return None


_HEADER = re.compile(r"/\*\s*(\w+)\b(?:(?!\*/).)*\*/\s*(CREATE\s+(?:OR\s+REPLACE\s+)?(?:FUNCTION|PROCEDURE|VIEW)\b)",
                     re.S | re.I)


def _blocks(text: str) -> dict[str, str]:
    out = {}
    for m in _HEADER.finditer(text):
        start = m.start()
        rest = text[m.start(2):]
        if re.match(r"CREATE\s+(?:OR\s+REPLACE\s+)?VIEW", rest, re.I):
            end = rest.find(";")
            body = rest[: end + 1]
        else:
            e = re.search(r"\$\$\s*(?:LANGUAGE\s+\w+\s*)?;", rest[rest.find("$$") + 2:])
            end = rest.find("$$") + 2 + e.end() if e else len(rest)
            body = rest[:end]
        out[m.group(1)] = text[start:m.start(2)] + body
    return out


def load_all(db: Optional[Database] = None) -> list[SqlObject]:
    db = db or Database()
    found: dict[str, tuple[str, str]] = {}
    d = _sql_dir()
    if d:
        for f in sorted(d.glob("*.sql")):
            for name, code in _blocks(f.read_text(encoding="utf-8")).items():
                found[name] = (code, f.name)
    objs: list[SqlObject] = []
    for case, (_t, _who, names) in CASES.items():
        for n in names:
            if n in found:
                code, src = found[n]
            else:
                rows = db.query("SELECT pg_get_functiondef(p.oid) AS d FROM pg_proc p JOIN pg_namespace s ON s.oid=p.pronamespace "
                                "WHERE s.nspname=current_schema() AND p.proname=%s", (n,)) if not n.startswith("v_") else \
                       db.query("SELECT 'CREATE VIEW ' || %s || E' AS\\n' || pg_get_viewdef(%s::regclass) AS d", (n, n))
                code, src = (rows[0]["d"] if rows else "-- (tidak ditemukan)"), "database"
            kind = ("VIEW" if n.startswith("v_") else "PROCEDURE" if n.startswith("pr_")
                    else "TRIGGER FUNCTION" if n.startswith("fn_check_") else "FUNCTION")
            objs.append(SqlObject(n, kind, case, code.strip(), src))
    return objs
