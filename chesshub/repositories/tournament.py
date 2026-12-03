from __future__ import annotations

from ..models import Tournament
from .base import BaseRepository


class TournamentRepository(BaseRepository[Tournament]):
    def list_all(self) -> list[Tournament]:
        rows = self._db.query("SELECT * FROM tournament ORDER BY start_date, tournament_id")
        return [Tournament.from_row(r) for r in rows]

    def get(self, entity_id: int) -> Tournament:
        row = self._db.query_one("SELECT * FROM tournament WHERE tournament_id = %s", (entity_id,))
        if row is None:
            raise self._not_found("Turnamen", entity_id)
        return Tournament.from_row(row)

    def add(self, t: Tournament) -> Tournament:
        row = self._db.query_one(
            "INSERT INTO tournament (tournament_name, description, location, start_date, end_date, "
            "max_participants, total_rounds) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING tournament_id",
            (t.name, t.description, t.location, t.start_date, t.end_date, t.max_participants, t.total_rounds))
        return Tournament(t.name, t.start_date, t.end_date, t.location, t.description,
                          t.max_participants, t.total_rounds, t.status, row["tournament_id"])

    def update(self, t: Tournament) -> None:
        n = self._db.execute(
            "UPDATE tournament SET tournament_name=%s, description=%s, location=%s, start_date=%s, "
            "end_date=%s, max_participants=%s, total_rounds=%s WHERE tournament_id=%s",
            (t.name, t.description, t.location, t.start_date, t.end_date, t.max_participants,
             t.total_rounds, t.id))
        if n == 0:
            raise self._not_found("Turnamen", t.id)

    def cancel(self, entity_id: int) -> None:
        n = self._db.execute(
            "UPDATE tournament SET tournament_status='cancelled' "
            "WHERE tournament_id=%s AND tournament_status IN ('upcoming','ongoing')", (entity_id,))
        if n == 0:
            raise self._not_found("Turnamen aktif", entity_id)

    def delete(self, entity_id: int) -> None:
        n = self._db.execute("DELETE FROM tournament WHERE tournament_id = %s", (entity_id,))
        if n == 0:
            raise self._not_found("Turnamen", entity_id)
