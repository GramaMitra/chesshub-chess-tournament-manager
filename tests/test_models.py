from datetime import date

import pytest

from chesshub.errors import ValidationError
from chesshub.models import Player, Tournament


def test_player_valid():
    p = Player("andi_k", "Andi Kurniawan", "ID", 2210, "FM")
    assert p.username == "andi_k" and p.fide_rating == 2210


@pytest.mark.parametrize("kw", [dict(username="", full_name="X"),
                                dict(username="ok", full_name=""), dict(username="ok", full_name="X", fide_rating=99999),
                                dict(username="ok", full_name="X", title="ZZ")])
def test_player_invalid(kw):
    with pytest.raises(ValidationError):
        Player(**kw)


def test_setter_validates_after_creation():
    p = Player("ok", "Nama")
    with pytest.raises(ValidationError):
        p.fide_rating = -5
    assert p.fide_rating is None


def test_tournament_dates_and_quota():
    t = Tournament("Open", date(2026, 12, 1), date(2026, 12, 2), max_participants=8)
    assert t.max_participants == 8
    with pytest.raises(ValidationError):
        Tournament("Open", date(2026, 12, 3), date(2026, 12, 2))
    with pytest.raises(ValidationError):
        t.max_participants = 0
