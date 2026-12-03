"""Widget bersama: tabel data, kartu angka, dan pembungkus penanganan error."""
from __future__ import annotations

from decimal import Decimal
from typing import Callable, Optional, Sequence

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QLabel, QMessageBox,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..errors import ChessHubError
from .style import STATUS_COLORS


def fmt(value) -> str:
    if value is None:
        return "-"
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float):
        return f"{value:g}" if value == int(value) or abs(value) >= 100 else f"{value:.2f}".rstrip("0").rstrip(".")
    return str(value)


class DataTable(QTableWidget):
    """Tabel baca-saja dari list of dict dengan kolom (kunci, judul, rata)."""

    def __init__(self, columns: Sequence[tuple], parent=None):
        super().__init__(0, len(columns), parent)
        self._columns = list(columns)
        self.setHorizontalHeaderLabels([c[1] for c in columns])
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setAlternatingRowColors(True)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(38)
        self.setShowGrid(False)
        self.horizontalHeader().setStretchLastSection(True)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self._rows: list = []

    def load(self, rows: Sequence, keep_selection: bool = False) -> None:
        current = self.currentRow()
        self._rows = list(rows)
        self.setRowCount(len(self._rows))
        for r, row in enumerate(self._rows):
            for c, col in enumerate(self._columns):
                key, _title = col[0], col[1]
                align = col[2] if len(col) > 2 else "l"
                value = row.get(key) if isinstance(row, dict) else getattr(row, key, None)
                item = QTableWidgetItem(fmt(value))
                item.setTextAlignment((Qt.AlignRight if align == "r" else Qt.AlignCenter if align == "c"
                                       else Qt.AlignLeft) | Qt.AlignVCenter)
                tone = STATUS_COLORS.get(str(value).lower()) if len(col) > 3 and col[3] == "status" else None
                if tone:
                    item.setForeground(QBrush(QColor(tone[0])))
                    item.setBackground(QBrush(QColor(tone[1])))
                    f = QFont(item.font()); f.setBold(True); item.setFont(f)
                    item.setTextAlignment(Qt.AlignCenter)
                self.setItem(r, c, item)
        if keep_selection and 0 <= current < len(self._rows):
            self.selectRow(current)

    def apply_scale(self, scale: float) -> None:
        self.verticalHeader().setDefaultSectionSize(round(38 * (1 + (scale - 1) * 0.9)))
        for r in range(self.rowCount()):
            self.setRowHeight(r, self.verticalHeader().defaultSectionSize())

    def selected(self):
        r = self.currentRow()
        return self._rows[r] if 0 <= r < len(self._rows) else None


class StatCard(QFrame):
    def __init__(self, title: str, value: str = "-"):
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(2)
        self._title = QLabel(title.upper())
        self._title.setObjectName("cardTitle")
        self._value = QLabel(value)
        self._value.setObjectName("cardValue")
        lay.addWidget(self._title)
        lay.addWidget(self._value)

    def set_value(self, text: str) -> None:
        self._value.setText(text)


def page_header(title: str, hint: str = "") -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 6)
    lay.setSpacing(2)
    t = QLabel(title)
    t.setObjectName("h1")
    lay.addWidget(t)
    if hint:
        h = QLabel(hint)
        h.setObjectName("hint")
        h.setWordWrap(True)
        lay.addWidget(h)
    return w


def guarded(parent: QWidget, action: Callable, on_ok: Optional[Callable] = None, status=None):
    """Jalankan action; error aplikasi/database ditampilkan sebagai pesan, bukan crash."""
    try:
        result = action()
    except ChessHubError as exc:
        QMessageBox.warning(parent, "Tidak dapat diproses", str(exc))
        return None
    if status is not None and isinstance(result, str):
        status(result)
    if on_ok:
        on_ok()
    return result
