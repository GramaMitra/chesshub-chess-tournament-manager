"""Lapisan service: logika aplikasi yang memakai repository dan memanggil stored procedure.

Aturan bisnis utama tidak ditulis ulang di sini; service hanya menyusun data, memanggil
strategi pairing, dan meneruskan keputusan ke stored procedure agar tetap atomik.
"""
from __future__ import annotations

from typing import Optional

from .database import Database
from .errors import ValidationError
from .models import RESULTS, Match, PairingResult, Round
from .pairing import PairingStrategy, SwissPairing
from .replay import GameReplay, parse_pgn
from .repositories import MatchRepository, MoveRepository, RoundRepository


class RegistrationService:
    def __init__(self, db: Optional[Database] = None):
        self._db = db or Database()

    def register(self, player_id: int, tournament_id: int) -> str:
        return self._notice(self._db.call("pr_register_player", player_id, tournament_id))

    def confirm(self, player_id: int, tournament_id: int) -> str:
        return self._notice(self._db.call("pr_set_registration_status", player_id, tournament_id, "confirmed"))

    def withdraw(self, player_id: int, tournament_id: int) -> str:
        return self._notice(self._db.call("pr_set_registration_status", player_id, tournament_id, "withdrawn"))

    def overview(self, tournament_id: int) -> list[dict]:
        return self._db.query("SELECT * FROM fn_registration_overview(%s)", (tournament_id,))

    @staticmethod
    def _notice(notices: list[str]) -> str:
        return notices[-1] if notices else "Berhasil"


class RoundService:
    """Alur satu ronde: buat ronde, hitung pairing dengan strategi, simpan atomik, catat hasil."""

    def __init__(self, strategy: Optional[PairingStrategy] = None, db: Optional[Database] = None):
        self._db = db or Database()
        self._strategy = strategy or SwissPairing()
        self._rounds = RoundRepository(self._db)
        self._matches = MatchRepository(self._db)

    @property
    def strategy(self) -> PairingStrategy:
        return self._strategy

    @strategy.setter
    def strategy(self, value: PairingStrategy) -> None:
        self._strategy = value

    def create_next_round(self, tournament_id: int) -> Round:
        return self._rounds.create_next(tournament_id)

    def propose_pairings(self, round_id: int) -> PairingResult:
        """Hitung usulan pasangan (belum disimpan)."""
        rnd = self._rounds.get(round_id)
        ctx = self._rounds.pairing_context(rnd.tournament_id, rnd.round_number)
        return self._strategy.pair(ctx)

    def save_pairings(self, round_id: int, result: PairingResult) -> str:
        """Simpan usulan lewat pr_save_round_pairings (atomik: semua berhasil atau semua batal)."""
        import json
        notices = self._db.call("pr_save_round_pairings", round_id, json.dumps(result.to_json()),
                                result.bye_player_id)
        return notices[-1] if notices else "Pairing tersimpan"

    def generate_and_save(self, round_id: int) -> PairingResult:
        result = self.propose_pairings(round_id)
        self.save_pairings(round_id, result)
        return result

    def record_result(self, match_id: int, result: str, pgn: Optional[str] = None) -> str:
        if result not in RESULTS:
            raise ValidationError("Hasil harus 1-0, 0-1, atau 1/2-1/2")
        notices = self._db.call("pr_record_match_result", match_id, result, pgn)
        return " | ".join(notices) if notices else "Hasil tercatat"

    def matches(self, round_id: int) -> list[Match]:
        return self._matches.list_for_round(round_id)

    def summary(self, round_id: int) -> list[dict]:
        return self._db.query("SELECT * FROM fn_round_summary(%s)", (round_id,))


class StatsService:
    def __init__(self, db: Optional[Database] = None):
        self._db = db or Database()

    def standings(self, tournament_id: int) -> list[dict]:
        return self._db.query("SELECT * FROM fn_standings(%s)", (tournament_id,))

    def player_stats(self, player_id: int) -> dict:
        return self._db.query("SELECT * FROM fn_player_stats(%s)", (player_id,))[0]

    def player_history(self, player_id: int) -> list[dict]:
        return self._db.query("SELECT * FROM fn_player_history(%s)", (player_id,))


class ReplayService:
    def __init__(self, db: Optional[Database] = None):
        self._db = db or Database()
        self._moves = MoveRepository(self._db)

    def load(self, match_id: int) -> GameReplay:
        return GameReplay(self._moves.list_for_match(match_id))

    def import_pgn(self, match_id: int, pgn_text: str) -> int:
        moves = parse_pgn(pgn_text)
        self._moves.replace_game(match_id, moves, pgn_text.strip())
        return len(moves)
