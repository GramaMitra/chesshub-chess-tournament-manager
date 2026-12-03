"""Strategi pairing (pola Strategy + polymorphism).

PairingStrategy adalah kelas abstrak. SwissPairing dan RandomPairing mengimplementasikan
pair() dengan cara berbeda, tetapi dipakai dengan cara yang sama oleh RoundService.
Menambah strategi baru (mis. round robin) cukup membuat subkelas baru tanpa mengubah service.

Strategi bersifat murni (tanpa akses database): input PairingContext, output PairingResult.
Penyimpanan atomik ke database dikerjakan stored procedure pr_save_round_pairings.
"""
from __future__ import annotations

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Sequence

from .errors import ValidationError
from .models import PairingResult


@dataclass(frozen=True)
class PlayerEntry:
    player_id: int
    rating: int
    score: float = 0.0
    whites_played: int = 0
    had_bye: bool = False


@dataclass(frozen=True)
class PairingContext:
    round_number: int
    players: tuple[PlayerEntry, ...]
    played: frozenset  # frozenset berisi frozenset({a, b}) untuk pasangan yang sudah pernah bertemu


class PairingStrategy(ABC):
    name = "abstract"

    def pair(self, ctx: PairingContext) -> PairingResult:
        """Template method: validasi, pilih bye, pasangkan sisanya, tentukan warna."""
        if len(ctx.players) < 2:
            raise ValidationError("Pairing membutuhkan minimal 2 peserta confirmed")
        order = self._order(ctx)
        bye = self._choose_bye(order) if len(order) % 2 == 1 else None
        rest = [p for p in order if p.player_id != bye]
        pairs = self._solve(rest, ctx.played, allow_rematch=False)
        if pairs is None:
            pairs = self._solve(rest, ctx.played, allow_rematch=True)
        colored = tuple(self._colors(a, b, ctx.round_number) for a, b in pairs)
        return PairingResult(colored, bye)

    @abstractmethod
    def _order(self, ctx: PairingContext) -> list[PlayerEntry]:
        """Urutan pemain yang menentukan siapa dipasangkan dengan siapa."""

    # --- bagian bersama ---------------------------------------------------
    @staticmethod
    def _choose_bye(order: Sequence[PlayerEntry]) -> int:
        """Bye untuk pemain peringkat terbawah yang belum pernah mendapat bye."""
        for p in reversed(order):
            if not p.had_bye:
                return p.player_id
        return order[-1].player_id

    @staticmethod
    def _solve(players: Sequence[PlayerEntry], played, allow_rematch: bool):
        """Backtracking: pemain teratas dipasangkan dengan lawan terdekat yang belum pernah dihadapi."""
        if not players:
            return []
        a = players[0]
        for b in players[1:]:
            if not allow_rematch and frozenset((a.player_id, b.player_id)) in played:
                continue
            rest = [p for p in players if p.player_id not in (a.player_id, b.player_id)]
            sub = PairingStrategy._solve(rest, played, allow_rematch)
            if sub is not None:
                return [(a, b)] + sub
        return None

    @staticmethod
    def _colors(a: PlayerEntry, b: PlayerEntry, round_number: int) -> tuple[int, int]:
        """Seimbangkan warna: pemain yang lebih jarang memegang putih mendapat putih."""
        if a.whites_played < b.whites_played:
            return a.player_id, b.player_id
        if b.whites_played < a.whites_played:
            return b.player_id, a.player_id
        return (a.player_id, b.player_id) if (a.player_id + round_number) % 2 == 0 else (b.player_id, a.player_id)


class SwissPairing(PairingStrategy):
    """Pairing Swiss sederhana: urut poin, lalu rating, lalu id."""
    name = "Swiss (poin lalu rating)"

    def _order(self, ctx: PairingContext) -> list[PlayerEntry]:
        return sorted(ctx.players, key=lambda p: (-p.score, -p.rating, p.player_id))


class RandomPairing(PairingStrategy):
    """Pairing acak berbiji (seed) agar hasilnya dapat direproduksi; untuk turnamen santai."""
    name = "Acak (berbiji)"

    def __init__(self, seed: Optional[int] = None):
        self._rng = random.Random(seed)

    def _order(self, ctx: PairingContext) -> list[PlayerEntry]:
        order = sorted(ctx.players, key=lambda p: p.player_id)
        self._rng.shuffle(order)
        return order


STRATEGIES = {"swiss": SwissPairing, "random": RandomPairing}
