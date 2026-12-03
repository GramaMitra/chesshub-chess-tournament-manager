from chesshub.replay import GameReplay, parse_pgn

PGN = "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 1-0"


def test_parse_pgn():
    moves = parse_pgn(PGN)
    assert [m.notation for m in moves][:3] == ["e4", "e5", "Nf3"] and len(moves) == 6


def test_navigation_and_fen():
    r = GameReplay(parse_pgn(PGN))
    assert r.index == 0 and r.fen().startswith("rnbqkbnr/pppppppp")
    r.next(); assert r.index == 1
    r.last(); assert r.at_end
    r.next(); assert r.index == 6
    r.first(); assert r.index == 0
    r.prev(); assert r.index == 0
    assert "<svg" in r.svg(200)
