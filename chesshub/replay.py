"""Replay partai: ubah PGN menjadi daftar langkah + FEN, dan navigasi posisi papan."""
from __future__ import annotations

import io
from typing import Optional, Sequence

import chess
import chess.pgn
import chess.svg

from .errors import ValidationError
from .models import Move


def parse_pgn(pgn_text: str) -> list[Move]:
    """Baca PGN (dengan atau tanpa header) lalu hasilkan daftar Move (SAN + FEN sesudah langkah)."""
    game = chess.pgn.read_game(io.StringIO(pgn_text or ""))
    if game is None:
        raise ValidationError("Teks PGN kosong atau tidak dapat dibaca")
    board = game.board()
    moves: list[Move] = []
    for ply, mv in enumerate(game.mainline_moves(), 1):
        san = board.san(mv)
        board.push(mv)
        moves.append(Move(ply, san, board.fen()))
    if not moves:
        raise ValidationError("PGN tidak berisi langkah")
    errors = getattr(game, "errors", [])
    if errors:
        raise ValidationError(f"PGN memuat langkah tidak sah: {errors[0]}")
    return moves


class GameReplay:
    """Posisi ke-0 adalah posisi awal; posisi ke-n adalah papan sesudah langkah ke-n."""

    def __init__(self, moves: Sequence[Move]):
        self._moves = list(moves)
        self._index = 0

    def __len__(self) -> int:
        return len(self._moves)

    @property
    def index(self) -> int:
        return self._index

    @property
    def moves(self) -> list[Move]:
        return list(self._moves)

    def goto(self, index: int) -> None:
        self._index = max(0, min(index, len(self._moves)))

    def first(self) -> None: self.goto(0)
    def last(self) -> None: self.goto(len(self._moves))
    def next(self) -> None: self.goto(self._index + 1)
    def prev(self) -> None: self.goto(self._index - 1)

    @property
    def at_end(self) -> bool:
        return self._index >= len(self._moves)

    def fen(self) -> str:
        return chess.STARTING_FEN if self._index == 0 else self._moves[self._index - 1].fen_after

    def last_move(self) -> Optional[chess.Move]:
        if self._index == 0:
            return None
        prev_fen = chess.STARTING_FEN if self._index == 1 else self._moves[self._index - 2].fen_after
        board = chess.Board(prev_fen)
        try:
            return board.parse_san(self._moves[self._index - 1].notation)
        except ValueError:
            return None

    def svg(self, size: int = 420) -> str:
        board = chess.Board(self.fen())
        return chess.svg.board(board, lastmove=self.last_move(), size=size,
                               colors={"square light": "#f0d9b5", "square dark": "#b58863",
                                       "square light lastmove": "#cdd26a", "square dark lastmove": "#aaa23a"})

    def title(self) -> str:
        if self._index == 0:
            return "Posisi awal"
        mv = self._moves[self._index - 1]
        number = (mv.ply_number + 1) // 2
        dots = "." if mv.ply_number % 2 == 1 else "..."
        return f"{number}{dots} {mv.notation}"
