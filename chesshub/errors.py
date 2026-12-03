"""Hierarki exception aplikasi (inheritance): semua error turunan ChessHubError."""


class ChessHubError(Exception):
    """Kelas dasar semua error aplikasi."""


class ValidationError(ChessHubError):
    """Data masukan tidak valid (dicek di sisi aplikasi sebelum menyentuh database)."""


class NotFoundError(ChessHubError):
    """Data yang diminta tidak ada."""


class BusinessRuleError(ChessHubError):
    """Aturan bisnis ditolak oleh database (trigger, CHECK, atau stored procedure)."""


class DatabaseUnavailableError(ChessHubError):
    """Database tidak dapat dihubungi."""
