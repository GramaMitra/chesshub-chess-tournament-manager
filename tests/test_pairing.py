import pytest

from chesshub.errors import ValidationError
from chesshub.pairing import PairingContext, PairingStrategy, PlayerEntry, RandomPairing, SwissPairing


def ctx(n, played=(), rnd=1, scores=None):
    scores = scores or {}
    players = tuple(PlayerEntry(i, 2000 - i * 10, scores.get(i, 0.0)) for i in range(1, n + 1))
    return PairingContext(rnd, players, frozenset(frozenset(p) for p in played))


def ids(res):
    return sorted(x for pair in res.pairs for x in pair)


def test_abstract_cannot_instantiate():
    with pytest.raises(TypeError):
        PairingStrategy()


def test_swiss_even():
    r = SwissPairing().pair(ctx(6))
    assert len(r.pairs) == 3 and r.bye_player_id is None and ids(r) == [1, 2, 3, 4, 5, 6]


def test_swiss_odd_gives_bye_to_lowest():
    r = SwissPairing().pair(ctx(5))
    assert r.bye_player_id == 5 and ids(r) == [1, 2, 3, 4]


def test_no_rematch_when_avoidable():
    r = SwissPairing().pair(ctx(4, played=[(1, 2), (3, 4)], rnd=2))
    got = {frozenset(p) for p in r.pairs}
    assert not got & {frozenset((1, 2)), frozenset((3, 4))}


def test_score_groups_paired_together():
    r = SwissPairing().pair(ctx(4, rnd=2, scores={1: 1, 3: 1}))
    assert frozenset((1, 3)) in {frozenset(p) for p in r.pairs}


def test_bye_not_repeated():
    players = tuple(PlayerEntry(i, 2000 - i, 0.0, had_bye=(i == 3)) for i in (1, 2, 3))
    r = SwissPairing().pair(PairingContext(2, players, frozenset()))
    assert r.bye_player_id == 2


def test_random_is_reproducible_and_polymorphic():
    a = RandomPairing(seed=1).pair(ctx(8)).pairs
    b = RandomPairing(seed=1).pair(ctx(8)).pairs
    assert a == b
    for s in (SwissPairing(), RandomPairing(3)):
        assert len(s.pair(ctx(6)).pairs) == 3


def test_too_few_players():
    with pytest.raises(ValidationError):
        SwissPairing().pair(ctx(1))


def test_json_shape():
    r = SwissPairing().pair(ctx(3))
    assert isinstance(r.to_json(), list)
