"""Halaman Log SQL dan Kode SQL: memperlihatkan apa yang sebenarnya dikirim ke database."""
from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit,
                               QPushButton, QSplitter, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from ..database import Database, LogEntry
from ..errors import ChessHubError
from ..sqlsource import CASES, EXAMPLES, load_all
from .common import DataTable, StatCard, fmt, page_header
from .pages import BasePage
from .style import MONO

KEYWORDS = ("SELECT FROM WHERE JOIN LEFT RIGHT INNER OUTER ON GROUP BY ORDER HAVING LIMIT INSERT INTO VALUES UPDATE SET DELETE "
            "CREATE OR REPLACE FUNCTION PROCEDURE VIEW TRIGGER RETURNS RETURN QUERY TABLE AS LANGUAGE plpgsql BEGIN END IF "
            "THEN ELSE ELSIF LOOP FOR IN DECLARE RAISE EXCEPTION NOTICE NOT NULL FOUND AND IS CASE WHEN CALL DISTINCT UNION "
            "COALESCE COUNT SUM FILTER EXISTS BETWEEN LIKE FOR UPDATE DO WITH OVER PARTITION RANK").split()


class SqlHighlighter(QSyntaxHighlighter):
    """Pewarnaan sintaks sederhana agar kode mudah dibaca di proyektor."""

    def __init__(self, doc):
        super().__init__(doc)
        def fmt_(color, bold=False, italic=False):
            f = QTextCharFormat(); f.setForeground(QColor(color)); f.setFontWeight(QFont.Bold if bold else QFont.Normal)
            f.setFontItalic(italic); return f
        self.kw = fmt_("#e0b24a", True)
        self.str_ = fmt_("#9fd6a6")
        self.num = fmt_("#8ec1ff")
        self.com = fmt_("#7f8da6", italic=True)
        self.obj = fmt_("#f2a6a6")
        self.kw_re = re.compile(r"\b(" + "|".join(KEYWORDS) + r")\b", re.I)
        self.obj_re = re.compile(r"\b(?:fn|pr|v|trg)_\w+")

    def highlightBlock(self, text):
        for m in self.kw_re.finditer(text): self.setFormat(m.start(), m.end() - m.start(), self.kw)
        for m in self.obj_re.finditer(text): self.setFormat(m.start(), m.end() - m.start(), self.obj)
        for m in re.finditer(r"\b\d+(?:\.\d+)?\b", text): self.setFormat(m.start(), m.end() - m.start(), self.num)
        for m in re.finditer(r"'[^']*'", text): self.setFormat(m.start(), m.end() - m.start(), self.str_)
        i = text.find("--")
        if i >= 0: self.setFormat(i, len(text) - i, self.com)
        # komentar blok /* ... */ (multi-baris)
        self.setCurrentBlockState(0)
        start = 0 if self.previousBlockState() == 1 else text.find("/*")
        while start >= 0:
            end = text.find("*/", start if self.previousBlockState() != 1 or start else 0)
            if end < 0:
                self.setCurrentBlockState(1); self.setFormat(start, len(text) - start, self.com); break
            self.setFormat(start, end - start + 2, self.com)
            start = text.find("/*", end + 2)


def code_editor(read_only=True) -> QPlainTextEdit:
    e = QPlainTextEdit(); e.setObjectName("code"); e.setReadOnly(read_only)
    e.setLineWrapMode(QPlainTextEdit.NoWrap)
    SqlHighlighter(e.document())
    return e


# ====================================================================== LOG SQL
class LogPage(BasePage):
    title = "Log SQL"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.db = Database()
        self._entries: list[LogEntry] = []
        self._layout.addWidget(page_header("Log SQL", "Setiap perintah yang dikirim aplikasi ke PostgreSQL, lengkap dengan waktu, durasi, dan hasilnya."))
        cards = QHBoxLayout()
        self.c_total, self.c_call, self.c_err = StatCard("Total perintah"), StatCard("Pemanggilan prosedur (CALL)"), StatCard("Ditolak database")
        for c in (self.c_total, self.c_call, self.c_err): cards.addWidget(c)
        self._layout.addLayout(cards)
        self.only_calls = QCheckBox("Hanya CALL dan function (sembunyikan kueri daftar)")
        self.only_calls.setChecked(True)
        self.only_calls.toggled.connect(self._render)
        b_clear = QPushButton("Bersihkan log"); b_clear.clicked.connect(self._clear)
        b_copy = QPushButton("Salin SQL terpilih"); b_copy.clicked.connect(self._copy)
        self._layout.addLayout(self._row(self.only_calls, b_clear, b_copy))
        split = QSplitter(Qt.Vertical)
        self.table = DataTable([("time", "Waktu"), ("kind", "Jenis", "c"), ("target", "Objek"), ("ms", "Durasi (ms)", "r"),
                                ("status", "Hasil", "c", "status"), ("message", "Pesan")])
        self.table.itemSelectionChanged.connect(self._show_detail)
        split.addWidget(self.table)
        self.detail = code_editor()
        self.detail.setPlaceholderText("Pilih satu baris untuk melihat SQL lengkapnya.")
        split.addWidget(self.detail)
        split.setSizes([420, 200])
        self._layout.addWidget(split, 1)
        self.db.add_listener(self._on_entry)
        self._dirty = True

    def _on_entry(self, _entry):
        self._dirty = True
        if self.isVisible():
            self._render()

    def refresh(self):
        self._render()

    def _visible(self, e: LogEntry) -> bool:
        return not self.only_calls.isChecked() or e.kind == "CALL" or (e.kind == "SELECT" and e.target.startswith(("fn_", "v_")))

    def _render(self, *_):
        all_ = self.db.log
        self._entries = [e for e in reversed(all_) if self._visible(e)]
        rows = [{"time": e.at.strftime("%H:%M:%S"), "kind": e.kind, "target": e.target, "ms": round(e.ms, 1),
                 "status": "ok" if e.ok else "error", "message": e.message or (f"{e.rows} baris" if e.kind == "SELECT" else "")}
                for e in self._entries]
        self.table.load(rows)
        self.c_total.set_value(str(len(all_)))
        self.c_call.set_value(str(sum(1 for e in all_ if e.kind == "CALL")))
        self.c_err.set_value(str(sum(1 for e in all_ if not e.ok)))
        self._dirty = False
        if rows: self.table.selectRow(0)
        else: self.detail.clear()

    def _show_detail(self):
        r = self.table.currentRow()
        if 0 <= r < len(self._entries):
            e = self._entries[r]
            head = f"-- {e.at:%Y-%m-%d %H:%M:%S}  |  {e.kind}  |  {e.ms:.1f} ms  |  {'berhasil' if e.ok else 'DITOLAK'}\n"
            if e.message: head += f"-- {e.message}\n"
            self.detail.setPlainText(head + e.sql + ("" if e.sql.rstrip().endswith(";") else ";"))

    def _clear(self):
        self.db.clear_log(); self._render()

    def _copy(self):
        r = self.table.currentRow()
        if 0 <= r < len(self._entries):
            QApplication.clipboard().setText(self._entries[r].sql)
            self.say("SQL disalin ke clipboard")


# ====================================================================== KODE SQL
class SqlCodePage(BasePage):
    title = "Kode SQL"

    def __init__(self, ctx):
        super().__init__(ctx)
        self._objs = []
        self._layout.addWidget(page_header("Kode SQL", "Function, procedure, trigger, dan view per studi kasus, lengkap dengan komentar header. Contoh pemanggilan bisa dijalankan di konsol."))
        split = QSplitter(Qt.Horizontal)
        self.tree = QTreeWidget(); self.tree.setHeaderHidden(True); self.tree.setMinimumWidth(400)
        self.tree.itemSelectionChanged.connect(self._pick)
        split.addWidget(self.tree)
        right = QWidget(); rl = QVBoxLayout(right); rl.setContentsMargins(0, 0, 0, 0); rl.setSpacing(8)
        self.meta = QLabel(""); self.meta.setObjectName("hint")
        rl.addWidget(self.meta)
        self.code = code_editor(); rl.addWidget(self.code, 3)
        lab = QLabel("Konsol SQL (hanya SELECT dan CALL)"); lab.setObjectName("section"); rl.addWidget(lab)
        self.console = code_editor(read_only=False); self.console.setMaximumHeight(110)
        rl.addWidget(self.console)
        b_run = QPushButton("Jalankan"); b_run.setObjectName("primary"); b_run.clicked.connect(self._run)
        b_copy = QPushButton("Salin kode"); b_copy.clicked.connect(lambda: QApplication.clipboard().setText(self.code.toPlainText()))
        self.out_msg = QLabel(""); self.out_msg.setObjectName("hint")
        rl.addLayout(self._row(b_run, b_copy, self.out_msg))
        self.result = DataTable([("-", "Hasil muncul di sini")]); rl.addWidget(self.result, 2)
        split.addWidget(right); split.setSizes([420, 880])
        self._layout.addWidget(split, 1)

    def refresh(self):
        if self._objs: return
        try:
            self._objs = load_all()
        except ChessHubError as exc:
            self.say(str(exc)); return
        self.tree.clear()
        for case, (title, who, names) in CASES.items():
            top = QTreeWidgetItem([title])
            f = top.font(0); f.setBold(True); top.setFont(0, f)
            self.tree.addTopLevelItem(top)
            for o in [o for o in self._objs if o.case == case]:
                it = QTreeWidgetItem([f"{o.name}   ({o.kind.lower()})"]); it.setData(0, Qt.UserRole, o.name); top.addChild(it)
            top.setExpanded(True)
        first = self.tree.topLevelItem(0).child(0)
        self.tree.setCurrentItem(first)

    def _pick(self):
        it = self.tree.currentItem()
        name = it.data(0, Qt.UserRole) if it else None
        o = next((x for x in self._objs if x.name == name), None)
        if not o: return
        who = CASES[o.case][1]
        self.meta.setText(f"{o.kind.title()} · studi kasus {o.case} · pembuat {who} · sumber {o.source} · {len(o.code.splitlines())} baris")
        self.code.setPlainText(o.code)
        self.console.setPlainText(EXAMPLES.get(o.name, ""))

    def _run(self):
        sql = self.console.toPlainText().strip()
        body = re.sub(r"--[^\n]*", "", sql).strip().rstrip(";").strip()
        if not body:
            self.out_msg.setText("Tidak ada perintah untuk dijalankan (baris berawalan -- adalah komentar)."); return
        if ";" in body or not re.match(r"(?i)^(select|with|call)\b", body):
            QMessageBox.information(self, "Konsol terbatas", "Konsol hanya menjalankan satu perintah SELECT atau CALL.")
            return
        db = Database()
        try:
            if re.match(r"(?i)^call\b", body):
                db.execute(body); rows = []
                self.out_msg.setText("Berhasil. " + (" | ".join(db.notices) or "Prosedur selesai."))
                self.ctx.refresh_all()
            else:
                rows = db.query(body)
                self.out_msg.setText(f"{len(rows)} baris")
        except ChessHubError as exc:
            self.out_msg.setText("DITOLAK database: " + str(exc)); self.result.setColumnCount(0); self.result.setRowCount(0); return
        cols = list(rows[0].keys()) if rows else []
        self.result._columns = [(c, c) for c in cols] or [("-", "(tanpa baris)")]
        self.result.setColumnCount(len(self.result._columns))
        self.result.setHorizontalHeaderLabels([c[1] for c in self.result._columns])
        self.result.load(rows)
