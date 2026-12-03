from __future__ import annotations

from ..models import Move
from ..database import Database


class MoveRepository:
    """Langkah partai. Penyimpanan satu partai penuh berjalan dalam satu transaksi."""

    def __init__(self, db=None):
        self._db = db or Database()

    def list_for_match(self, match_id: int) -> list[Move]:
        rows = self._db.query("SELECT ply_number, notation, fen_after FROM move WHERE match_id=%s "
                              "ORDER BY ply_number", (match_id,))
        return [Move(r["ply_number"], r["notation"], r["fen_after"]) for r in rows]

    def pgn_of(self, match_id: int):
        row = self._db.query_one("SELECT pgn_text FROM match WHERE match_id=%s", (match_id,))
        return row["pgn_text"] if row else None

    def replace_game(self, match_id: int, moves: list[Move], pgn_text: str) -> None:
        """Ganti seluruh langkah partai dan teks PGN secara atomik (ACID)."""
        with self._db.transaction():
            self._db.execute("DELETE FROM move WHERE match_id=%s", (match_id,))
            for mv in moves:
                self._db.execute("INSERT INTO move (match_id, ply_number, notation, fen_after) VALUES (%s,%s,%s,%s)",
                                 (match_id, mv.ply_number, mv.notation, mv.fen_after))
            self._db.execute("UPDATE match SET pgn_text=%s WHERE match_id=%s", (pgn_text, match_id))
