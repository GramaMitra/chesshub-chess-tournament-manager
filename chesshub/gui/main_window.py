"""Jendela utama: sidebar navigasi + halaman bertumpuk."""
from __future__ import annotations

import sys

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QPushButton, QLabel, QListWidget, QMainWindow, QMessageBox,
                               QStackedWidget, QVBoxLayout, QWidget)

from ..database import Database
from ..errors import ChessHubError
from .common import DataTable
from .pages import (PlayersPage, RegistrationPage, ReplayPage, RoundsPage, StandingsPage, StatsPage,
                    TournamentsPage)
from .pages_sql import LogPage, SqlCodePage
from .style import MAX_SCALE, MIN_SCALE, PRESENT_SCALE, STEP, build_qss


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ChessHub - Manajemen Turnamen Catur")
        self.resize(1280, 780)
        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)

        side = QWidget(); side.setObjectName("sidebar"); side.setFixedWidth(220); self.side = side
        sl = QVBoxLayout(side); sl.setContentsMargins(0, 0, 0, 12); sl.setSpacing(0)
        brand = QLabel("ChessHub"); brand.setObjectName("brand")
        sub = QLabel("Tournament Manager"); sub.setObjectName("brandSub")
        sl.addWidget(brand); sl.addWidget(sub)
        self.nav = QListWidget(); self.nav.setObjectName("nav")
        sl.addWidget(self.nav, 1)
        zoom = QHBoxLayout(); zoom.setContentsMargins(14, 6, 14, 4); zoom.setSpacing(6)
        self.b_minus, self.b_plus = QPushButton("A\u2212"), QPushButton("A+")
        self.b_present = QPushButton("Presentasi"); self.b_present.setCheckable(True)
        for b in (self.b_minus, self.b_plus, self.b_present): b.setObjectName("zoom")
        self.zoom_label = QLabel("100%"); self.zoom_label.setObjectName("zoomLabel")
        zoom.addWidget(self.b_minus); zoom.addWidget(self.b_plus); zoom.addWidget(self.b_present)
        sl.addLayout(zoom)
        zl = QHBoxLayout(); zl.setContentsMargins(18, 0, 14, 0); zl.addWidget(self.zoom_label); sl.addLayout(zl)
        self.b_minus.clicked.connect(lambda: self.set_scale(self.scale - STEP))
        self.b_plus.clicked.connect(lambda: self.set_scale(self.scale + STEP))
        self.b_present.clicked.connect(self._toggle_present)
        root.addWidget(side)

        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        self.pages = [TournamentsPage(self), PlayersPage(self), RegistrationPage(self), RoundsPage(self),
                      StandingsPage(self), StatsPage(self), ReplayPage(self), SqlCodePage(self), LogPage(self)]
        for p in self.pages:
            self.nav.addItem(p.title)
            self.stack.addWidget(p)
        self.nav.currentRowChanged.connect(self._switch)
        self._settings = QSettings("ChessHub", "Kelompok6")
        self.scale = 1.0
        self._normal_scale = 1.0
        try:
            self._normal_scale = float(self._settings.value("scale", 1.0))
        except (TypeError, ValueError):
            pass
        for keys, fn in ((QKeySequence.ZoomIn, lambda: self.set_scale(self.scale + STEP)), ("Ctrl+=", lambda: self.set_scale(self.scale + STEP)),
                         (QKeySequence.ZoomOut, lambda: self.set_scale(self.scale - STEP)), ("Ctrl+0", lambda: self.set_scale(1.0)),
                         ("F11", self._toggle_present)):
            QShortcut(QKeySequence(keys), self, activated=fn)
        self.set_scale(self._normal_scale, save=False)
        self.statusBar().showMessage("Siap. Ctrl+ / Ctrl- mengubah ukuran huruf, F11 mode presentasi.")
        self.nav.setCurrentRow(0)

    # --- ukuran tampilan ---
    def set_scale(self, value: float, save: bool = True) -> None:
        self.scale = round(max(MIN_SCALE, min(MAX_SCALE, value)), 2)
        QApplication.instance().setStyleSheet(build_qss(self.scale))
        self.zoom_label.setText(f"Ukuran huruf {round(self.scale * 100)}%")
        self.side.setFixedWidth(round(220 * (1 + (self.scale - 1) * 0.8)))
        for t in self.findChildren(DataTable):
            t.apply_scale(self.scale)
        for p in self.pages:
            if hasattr(p, "apply_scale"):
                p.apply_scale(self.scale)
        if save and not self.b_present.isChecked():
            self._normal_scale = self.scale
            self._settings.setValue("scale", self.scale)

    def _toggle_present(self) -> None:
        on = not self.b_present.isChecked() if self.sender() is not self.b_present else self.b_present.isChecked()
        self.b_present.setChecked(on)
        if on:
            self.showMaximized()
            self.set_scale(PRESENT_SCALE, save=False)
        else:
            self.set_scale(self._normal_scale, save=False)

    # --- dipakai halaman (AppContext) ---
    def status(self, text: str) -> None:
        self.statusBar().showMessage(text, 8000)

    def refresh_all(self) -> None:
        for p in self.pages:
            try:
                p.refresh()
            except ChessHubError as exc:
                self.status(str(exc))

    def _switch(self, row: int) -> None:
        self.stack.setCurrentIndex(row)
        self.pages[row].refresh()


def run(argv=None) -> int:
    app = QApplication(argv or sys.argv)
    app.setStyle("Fusion")  # tampilan sama di Windows mode gelap maupun terang
    from PySide6.QtGui import QColor, QPalette
    pal = QPalette()
    for role, col in ((QPalette.Window, "#f4f5f8"), (QPalette.WindowText, "#1f2937"), (QPalette.Base, "#ffffff"),
                      (QPalette.AlternateBase, "#f8f9fb"), (QPalette.Text, "#1f2937"), (QPalette.Button, "#ffffff"),
                      (QPalette.ButtonText, "#1f2937"), (QPalette.ToolTipBase, "#1b2433"), (QPalette.ToolTipText, "#ffffff")):
        pal.setColor(role, QColor(col))
    app.setPalette(pal)
    app.setStyleSheet(build_qss(1.0))
    try:
        Database().query("SELECT 1")
    except ChessHubError as exc:
        QMessageBox.critical(None, "Database tidak tersedia",
                             f"{exc}\n\nAtur variabel CHESSHUB_DSN, contoh:\n"
                             "host=localhost port=5432 dbname=chesshub user=postgres password=...")
        return 1
    win = MainWindow()
    win.show()
    return app.exec()
