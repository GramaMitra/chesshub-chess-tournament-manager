"""Model domain.

- Entity adalah kelas abstrak (abstraction) dengan id dan metode describe().
- Player dan Tournament menyimpan atribut privat dan memvalidasi lewat property (encapsulation).
- Player dan Tournament mewarisi Entity (inheritance) dan mengimplementasikan describe() sendiri (polymorphism).
- Objek hasil baca (Round, Match, Move, baris klasemen, dst.) berupa dataclass tak-berubah.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from typing import Optional

from .errors import ValidationError

TITLES = ("GM", "IM", "FM", "CM", "NM", "LM", "WGM", "WIM", "WFM", "WCM", "WNM", "BOT")
RESULTS = ("1-0", "0-1", "1/2-1/2")


class Entity(ABC):
    """Kelas dasar entitas yang punya identitas database."""

    def __init__(self, entity_id: Optional[int] = None):
        self._id = entity_id

    @property
    def id(self) -> Optional[int]:
        return self._id

    @abstractmethod
    def describe(self) -> str:
        """Teks ringkas untuk ditampilkan di daftar/combobox."""

    def __repr__(self) -> str:
        return f"<{type(self).__name__} #{self._id}: {self.describe()}>"


class Player(Entity):
    def __init__(self, username: str, full_name: str, country: Optional[str] = None,
                 fide_rating: Optional[int] = None, title: Optional[str] = None,
                 player_id: Optional[int] = None):
        super().__init__(player_id)
        self.username = username
        self.full_name = full_name
        self.country = country
        self.fide_rating = fide_rating
        self.title = title

    @property
    def username(self) -> str:
        return self._username

    @username.setter
    def username(self, value: str) -> None:
        value = (value or "").strip()
        if not value:
            raise ValidationError("Username wajib diisi")
        if len(value) > 50:
            raise ValidationError("Username maksimal 50 karakter")
        self._username = value

    @property
    def full_name(self) -> str:
        return self._full_name

    @full_name.setter
    def full_name(self, value: str) -> None:
        value = (value or "").strip()
        if not value:
            raise ValidationError("Nama lengkap wajib diisi")
        if len(value) > 100:
            raise ValidationError("Nama lengkap maksimal 100 karakter")
        self._full_name = value

    @property
    def country(self) -> Optional[str]:
        return self._country

    @country.setter
    def country(self, value: Optional[str]) -> None:
        value = (value or "").strip() or None
        if value and len(value) > 50:
            raise ValidationError("Negara maksimal 50 karakter")
        self._country = value

    @property
    def fide_rating(self) -> Optional[int]:
        return self._fide_rating

    @fide_rating.setter
    def fide_rating(self, value: Optional[int]) -> None:
        if value in (None, ""):
            self._fide_rating = None
            return
        try:
            value = int(value)
        except (TypeError, ValueError):
            raise ValidationError("Rating harus berupa angka") from None
        if value < 0 or value > 3500:
            raise ValidationError("Rating harus antara 0 dan 3500")
        self._fide_rating = value

    @property
    def title(self) -> Optional[str]:
        return self._title

    @title.setter
    def title(self, value: Optional[str]) -> None:
        value = (value or "").strip().upper() or None
        if value and value not in TITLES:
            raise ValidationError(f"Gelar harus salah satu dari: {', '.join(TITLES)}")
        self._title = value

    def describe(self) -> str:
        extra = ", ".join(str(x) for x in (self._title, self._fide_rating) if x)
        return f"{self._username} ({extra})" if extra else self._username

    @classmethod
    def from_row(cls, r: dict) -> "Player":
        return cls(r["username"], r["full_name"], r.get("country"), r.get("fide_rating"),
                   r.get("title"), r["player_id"])


class Tournament(Entity):
    STATUSES = ("upcoming", "ongoing", "completed", "cancelled")

    def __init__(self, name: str, start_date: date, end_date: date, location: Optional[str] = None,
                 description: Optional[str] = None, max_participants: Optional[int] = None,
                 total_rounds: Optional[int] = None, status: str = "upcoming",
                 tournament_id: Optional[int] = None):
        super().__init__(tournament_id)
        self.name = name
        self.location = (location or "").strip() or None
        self.description = (description or "").strip() or None
        self.set_dates(start_date, end_date)
        self.max_participants = max_participants
        self.total_rounds = total_rounds
        if status not in self.STATUSES:
            raise ValidationError("Status turnamen tidak valid")
        self._status = status

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        value = (value or "").strip()
        if not value:
            raise ValidationError("Nama turnamen wajib diisi")
        if len(value) > 100:
            raise ValidationError("Nama turnamen maksimal 100 karakter")
        self._name = value

    def set_dates(self, start: date, end: date) -> None:
        if start is None or end is None:
            raise ValidationError("Tanggal mulai dan selesai wajib diisi")
        if end < start:
            raise ValidationError("Tanggal selesai tidak boleh sebelum tanggal mulai")
        self._start, self._end = start, end

    @property
    def start_date(self) -> date:
        return self._start

    @property
    def end_date(self) -> date:
        return self._end

    @staticmethod
    def _positive(value, label):
        if value in (None, ""):
            return None
        try:
            value = int(value)
        except (TypeError, ValueError):
            raise ValidationError(f"{label} harus berupa angka") from None
        if value <= 0:
            raise ValidationError(f"{label} harus lebih dari 0")
        return value

    @property
    def max_participants(self) -> Optional[int]:
        return self._max_participants

    @max_participants.setter
    def max_participants(self, value) -> None:
        self._max_participants = self._positive(value, "Kuota peserta")

    @property
    def total_rounds(self) -> Optional[int]:
        return self._total_rounds

    @total_rounds.setter
    def total_rounds(self, value) -> None:
        self._total_rounds = self._positive(value, "Jumlah ronde")

    @property
    def status(self) -> str:
        return self._status

    @property
    def accepts_registration(self) -> bool:
        return self._status == "upcoming"

    def describe(self) -> str:
        return f"{self._name} [{self._status}]"

    @classmethod
    def from_row(cls, r: dict) -> "Tournament":
        return cls(r["tournament_name"], r["start_date"], r["end_date"], r.get("location"),
                   r.get("description"), r.get("max_participants"), r.get("total_rounds"),
                   r["tournament_status"], r["tournament_id"])


@dataclass(frozen=True)
class Round:
    round_id: int
    tournament_id: int
    round_number: int
    round_status: str

    @classmethod
    def from_row(cls, r: dict) -> "Round":
        return cls(r["round_id"], r["tournament_id"], r["round_number"], r["round_status"])


@dataclass(frozen=True)
class Match:
    match_id: int
    round_id: int
    round_number: int
    white_id: int
    black_id: int
    white: str
    black: str
    result: Optional[str]
    status: str
    has_moves: bool = False

    @property
    def label(self) -> str:
        return f"#{self.match_id}  {self.white} vs {self.black}"

    @classmethod
    def from_row(cls, r: dict) -> "Match":
        return cls(r["match_id"], r["round_id"], r["round_number"], r["white_player_id"],
                   r["black_player_id"], r["white"], r["black"], r["result"], r["match_status"],
                   bool(r.get("has_moves")))


@dataclass(frozen=True)
class Move:
    ply_number: int
    notation: str
    fen_after: str


@dataclass(frozen=True)
class PairingResult:
    """Keluaran strategi pairing: pasangan (putih, hitam) dan pemain bye bila ada."""
    pairs: tuple[tuple[int, int], ...]
    bye_player_id: Optional[int] = None

    def to_json(self) -> list[dict]:
        return [{"white": w, "black": b} for w, b in self.pairs]
