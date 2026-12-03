"""Kelas dasar repository (abstraction + inheritance).

BaseRepository mendefinisikan kontrak CRUD generik. Subkelas hanya menyediakan SQL dan
pemetaan baris -> objek, sehingga kode akses data tidak tersebar ke GUI atau service.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Generic, Optional, TypeVar

from ..database import Database
from ..errors import NotFoundError

T = TypeVar("T")


class BaseRepository(ABC, Generic[T]):
    def __init__(self, db: Optional[Database] = None):
        self._db = db or Database()

    @abstractmethod
    def list_all(self) -> list[T]:
        """Ambil seluruh data."""

    @abstractmethod
    def get(self, entity_id: int) -> T:
        """Ambil satu data; NotFoundError bila tidak ada."""

    @abstractmethod
    def add(self, entity: T) -> T:
        """Simpan data baru dan kembalikan objek dengan id terisi."""

    @abstractmethod
    def update(self, entity: T) -> None:
        """Perbarui data yang sudah ada."""

    @abstractmethod
    def delete(self, entity_id: int) -> None:
        """Hapus data."""

    def _not_found(self, label: str, entity_id: int) -> NotFoundError:
        return NotFoundError(f"{label} dengan id {entity_id} tidak ditemukan")
