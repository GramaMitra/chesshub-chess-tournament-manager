"""Uji integrasi terhadap database sungguhan; dilewati bila DB tidak tersedia."""
import pytest

from chesshub.database import Database
from chesshub.errors import ChessHubError
from chesshub.models import Player
from chesshub.repositories import PlayerRepository
from chesshub.services import StatsService

try:
    Database().query("SELECT 1")
    DB_OK = True
except Exception:
    DB_OK = False

pytestmark = pytest.mark.skipif(not DB_OK, reason="database ChessHub tidak tersedia")


def test_player_crud_roundtrip():
    repo = PlayerRepository()
    p = repo.add(Player("pytest_user", "Uji Pytest", "ID", 1500))
    try:
        assert repo.get(p.id).username == "pytest_user"
        p.fide_rating = 1600
        repo.update(p)
        assert repo.get(p.id).fide_rating == 1600
    finally:
        repo.delete(p.id)


def test_duplicate_username_rejected():
    repo = PlayerRepository()
    p = repo.add(Player("pytest_dup", "Dup", "ID"))
    try:
        with pytest.raises(ChessHubError):
            repo.add(Player("pytest_dup", "Dup 2", "ID"))
    finally:
        repo.delete(p.id)


def test_standings_ranked():
    from chesshub.repositories import TournamentRepository
    t = next(t for t in TournamentRepository().list_all() if t.status == "completed")
    rows = StatsService().standings(t.id)
    pts = [r["poin"] for r in rows]
    assert pts == sorted(pts, reverse=True) and rows[0]["peringkat"] == 1


def test_log_records_calls_and_errors():
    db = Database()
    db.clear_log()
    db.query("SELECT * FROM fn_standings(%s)", (1,))
    with pytest.raises(ChessHubError):
        db.call("pr_register_player", 1, 1)  # turnamen 1 sudah selesai
    kinds = [(e.kind, e.target, e.ok) for e in db.log]
    assert ("SELECT", "fn_standings", True) in kinds
    assert ("CALL", "pr_register_player", False) in kinds
