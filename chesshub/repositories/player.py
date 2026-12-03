from __future__ import annotations

from ..errors import BusinessRuleError
from ..models import Player
from .base import BaseRepository


class PlayerRepository(BaseRepository[Player]):
    def list_all(self) -> list[Player]:
        rows = self._db.query("SELECT * FROM player ORDER BY username")
        return [Player.from_row(r) for r in rows]

    def get(self, entity_id: int) -> Player:
        row = self._db.query_one("SELECT * FROM player WHERE player_id = %s", (entity_id,))
        if row is None:
            raise self._not_found("Pemain", entity_id)
        return Player.from_row(row)

    def add(self, p: Player) -> Player:
        row = self._db.query_one(
            "INSERT INTO player (username, full_name, country, fide_rating, title) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING player_id",
            (p.username, p.full_name, p.country, p.fide_rating, p.title))
        return Player(p.username, p.full_name, p.country, p.fide_rating, p.title, row["player_id"])

    def update(self, p: Player) -> None:
        n = self._db.execute(
            "UPDATE player SET username=%s, full_name=%s, country=%s, fide_rating=%s, title=%s "
            "WHERE player_id=%s",
            (p.username, p.full_name, p.country, p.fide_rating, p.title, p.id))
        if n == 0:
            raise self._not_found("Pemain", p.id)

    def delete(self, entity_id: int) -> None:
        try:
            n = self._db.execute("DELETE FROM player WHERE player_id = %s", (entity_id,))
        except BusinessRuleError as exc:
            raise BusinessRuleError("Pemain tidak dapat dihapus karena sudah punya riwayat match atau bye") from exc
        if n == 0:
            raise self._not_found("Pemain", entity_id)
