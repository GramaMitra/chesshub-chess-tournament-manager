from __future__ import annotations

from ..errors import NotFoundError, ValidationError
from ..models import Match, Round
from ..pairing import PairingContext, PlayerEntry
from .base import BaseRepository


class RoundRepository(BaseRepository[Round]):
    """Ronde dibuat dan dihapus lewat repository; statusnya hanya diubah stored procedure."""

    def list_all(self) -> list[Round]:
        rows = self._db.query("SELECT * FROM round ORDER BY tournament_id, round_number")
        return [Round.from_row(r) for r in rows]

    def list_for_tournament(self, tournament_id: int) -> list[Round]:
        rows = self._db.query("SELECT * FROM round WHERE tournament_id=%s ORDER BY round_number",
                              (tournament_id,))
        return [Round.from_row(r) for r in rows]

    def get(self, entity_id: int) -> Round:
        row = self._db.query_one("SELECT * FROM round WHERE round_id=%s", (entity_id,))
        if row is None:
            raise self._not_found("Ronde", entity_id)
        return Round.from_row(row)

    def add(self, r: Round) -> Round:
        row = self._db.query_one(
            "INSERT INTO round (tournament_id, round_number) VALUES (%s, %s) RETURNING round_id, round_status",
            (r.tournament_id, r.round_number))
        return Round(row["round_id"], r.tournament_id, r.round_number, row["round_status"])

    def create_next(self, tournament_id: int) -> Round:
        """Buat ronde berikutnya (nomor = ronde terakhir + 1)."""
        row = self._db.query_one(
            "SELECT COALESCE(MAX(round_number), 0) + 1 AS n FROM round WHERE tournament_id=%s", (tournament_id,))
        return self.add(Round(0, tournament_id, row["n"], "pending"))

    def update(self, r: Round) -> None:
        raise ValidationError("Status ronde dikelola stored procedure, bukan diubah langsung")

    def delete(self, entity_id: int) -> None:
        n = self._db.execute("DELETE FROM round WHERE round_id=%s AND round_status='pending'", (entity_id,))
        if n == 0:
            raise NotFoundError("Ronde pending dengan id tersebut tidak ditemukan (ronde berjalan tidak boleh dihapus)")

    # ---------------------------------------------------------------- data untuk pairing
    def pairing_context(self, tournament_id: int, round_number: int) -> PairingContext:
        players = self._db.query(
            "SELECT s.player_id, COALESCE(p.fide_rating, 0) AS rating, s.poin AS score, "
            "  (SELECT COUNT(*) FROM match m JOIN round r ON r.round_id = m.round_id "
            "    WHERE r.tournament_id = %(t)s AND m.white_player_id = s.player_id) AS whites, "
            "  EXISTS (SELECT 1 FROM bye b JOIN round r ON r.round_id = b.round_id "
            "    WHERE r.tournament_id = %(t)s AND b.player_id = s.player_id) AS had_bye "
            "FROM fn_standings(%(t)s) s JOIN player p ON p.player_id = s.player_id", {"t": tournament_id})
        played = self._db.query(
            "SELECT m.white_player_id AS a, m.black_player_id AS b FROM match m "
            "JOIN round r ON r.round_id = m.round_id WHERE r.tournament_id = %s", (tournament_id,))
        return PairingContext(
            round_number,
            tuple(PlayerEntry(r["player_id"], r["rating"], float(r["score"]), int(r["whites"]), bool(r["had_bye"]))
                  for r in players),
            frozenset(frozenset((r["a"], r["b"])) for r in played))


class MatchRepository:
    """Repository baca-saja: match dibuat lewat pr_save_round_pairings, bukan INSERT langsung."""

    _BASE = (
        "SELECT m.match_id, m.round_id, r.round_number, m.white_player_id, m.black_player_id, "
        "w.username AS white, b.username AS black, m.result, m.match_status, "
        "EXISTS (SELECT 1 FROM move v WHERE v.match_id = m.match_id) AS has_moves "
        "FROM match m JOIN round r ON r.round_id = m.round_id "
        "JOIN player w ON w.player_id = m.white_player_id "
        "JOIN player b ON b.player_id = m.black_player_id ")

    def __init__(self, db=None):
        from ..database import Database
        self._db = db or Database()

    def list_for_round(self, round_id: int) -> list[Match]:
        return [Match.from_row(r) for r in
                self._db.query(self._BASE + "WHERE m.round_id=%s ORDER BY m.match_id", (round_id,))]

    def list_for_tournament(self, tournament_id: int) -> list[Match]:
        return [Match.from_row(r) for r in
                self._db.query(self._BASE + "WHERE r.tournament_id=%s ORDER BY r.round_number, m.match_id",
                               (tournament_id,))]

    def list_with_moves(self) -> list[Match]:
        return [Match.from_row(r) for r in
                self._db.query(self._BASE + "WHERE EXISTS (SELECT 1 FROM move v WHERE v.match_id = m.match_id) "
                                            "ORDER BY m.match_id")]

    def byes_for_round(self, round_id: int) -> list[dict]:
        return self._db.query("SELECT p.username, y.points_awarded FROM bye y "
                              "JOIN player p ON p.player_id = y.player_id WHERE y.round_id=%s", (round_id,))

    def get(self, match_id: int) -> Match:
        row = self._db.query_one(self._BASE + "WHERE m.match_id=%s", (match_id,))
        if row is None:
            raise NotFoundError(f"Match {match_id} tidak ditemukan")
        return Match.from_row(row)
