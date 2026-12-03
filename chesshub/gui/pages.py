"""Halaman-halaman GUI. Semua halaman mewarisi BasePage (inheritance) dan mengimplementasikan refresh()
(polymorphism): jendela utama cukup memanggil page.refresh() tanpa tahu isi tiap halaman."""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, QTimer, Qt
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from ..errors import ChessHubError, ValidationError
from ..models import TITLES, Player, Tournament
from ..pairing import RandomPairing, SwissPairing
from ..repositories import MatchRepository, PlayerRepository, RoundRepository, TournamentRepository
from ..services import RegistrationService, ReplayService, RoundService, StatsService
from .common import DataTable, StatCard, fmt, guarded, page_header


class BasePage(QWidget):
    title = "Halaman"

    def __init__(self, ctx):
        super().__init__()
        self.setObjectName("page")
        self.ctx = ctx                      # objek AppContext (status bar, daftar turnamen, dsb.)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(24, 20, 24, 16)
        self._layout.setSpacing(12)

    def refresh(self) -> None:  # dioverride
        raise NotImplementedError

    def say(self, text: str) -> None:
        self.ctx.status(text)

    def _row(self, *widgets, stretch_last=False):
        lay = QHBoxLayout()
        lay.setSpacing(8)
        for w in widgets:
            lay.addWidget(w)
        if not stretch_last:
            lay.addStretch(1)
        return lay


class TournamentPickerMixin:
    """Combobox turnamen yang dipakai beberapa halaman."""

    def _make_tournament_combo(self):
        self.t_combo = QComboBox()
        self.t_combo.setMinimumWidth(320)
        self.t_combo.currentIndexChanged.connect(self._on_tournament_changed)
        return self.t_combo

    def _reload_tournaments(self, only_with=None):
        prev = self.t_combo.currentData()
        self.t_combo.blockSignals(True)
        self.t_combo.clear()
        for t in TournamentRepository().list_all():
            self.t_combo.addItem(t.describe(), t.id)
        idx = self.t_combo.findData(prev) if prev is not None else -1
        self.t_combo.setCurrentIndex(idx if idx >= 0 else (0 if self.t_combo.count() else -1))
        self.t_combo.blockSignals(False)

    @property
    def tournament_id(self):
        return self.t_combo.currentData()


# ====================================================================== PEMAIN
class PlayersPage(BasePage):
    title = "Pemain"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.repo = PlayerRepository()
        self._layout.addWidget(page_header("Pemain", "Kelola data pemain: tambah, ubah, dan hapus."))
        body = QHBoxLayout()
        self.table = DataTable([("username", "Username"), ("full_name", "Nama lengkap"), ("country", "Negara"),
                                ("fide_rating", "Rating", "r"), ("title", "Gelar", "c")])
        self.table.itemSelectionChanged.connect(self._load_form)
        body.addWidget(self.table, 3)

        form_box = QWidget()
        form = QFormLayout(form_box)
        form.setLabelAlignment(Qt.AlignLeft)
        self.f_user, self.f_name, self.f_country, self.f_rating = QLineEdit(), QLineEdit(), QLineEdit(), QLineEdit()
        self.f_rating.setPlaceholderText("kosong bila tanpa rating")
        self.f_title = QComboBox()
        self.f_title.addItem("(tanpa gelar)", None)
        for t in TITLES:
            self.f_title.addItem(t, t)
        for label, w in (("Username", self.f_user), ("Nama lengkap", self.f_name), ("Negara", self.f_country),
                         ("Rating FIDE", self.f_rating), ("Gelar", self.f_title)):
            form.addRow(label, w)
        self.b_add = QPushButton("Tambah pemain")
        self.b_add.setObjectName("primary")
        self.b_save = QPushButton("Simpan perubahan")
        self.b_del = QPushButton("Hapus")
        self.b_del.setObjectName("danger")
        self.b_clear = QPushButton("Bersihkan form")
        self.b_add.clicked.connect(self._add)
        self.b_save.clicked.connect(self._save)
        self.b_del.clicked.connect(self._delete)
        self.b_clear.clicked.connect(self._clear)
        for b in (self.b_add, self.b_save, self.b_del, self.b_clear):
            form.addRow(b)
        form_box.setMaximumWidth(340)
        body.addWidget(form_box, 1)
        self._layout.addLayout(body, 1)

    def refresh(self):
        self.table.load(self.repo.list_all() and [vars_of(p) for p in self.repo.list_all()], keep_selection=True)
        self._players = {p.id: p for p in self.repo.list_all()}

    def _form_player(self, player_id=None) -> Player:
        return Player(self.f_user.text(), self.f_name.text(), self.f_country.text(),
                      self.f_rating.text() or None, self.f_title.currentData(), player_id)

    def _load_form(self):
        row = self.table.selected()
        if not row:
            return
        self.f_user.setText(row["username"]); self.f_name.setText(row["full_name"])
        self.f_country.setText(row["country"] or ""); self.f_rating.setText(str(row["fide_rating"] or ""))
        i = self.f_title.findData(row["title"]); self.f_title.setCurrentIndex(max(i, 0))

    def _clear(self):
        for w in (self.f_user, self.f_name, self.f_country, self.f_rating):
            w.clear()
        self.f_title.setCurrentIndex(0)
        self.table.clearSelection()

    def _add(self):
        def act():
            p = self.repo.add(self._form_player())
            return f"Pemain {p.username} ditambahkan"
        guarded(self, act, self.ctx.refresh_all, self.say)

    def _save(self):
        row = self.table.selected()
        if not row:
            QMessageBox.information(self, "Pilih pemain", "Pilih pemain pada tabel lebih dulu.")
            return

        def act():
            p = self._form_player(row["player_id"])
            self.repo.update(p)
            return f"Data {p.username} diperbarui"
        guarded(self, act, self.ctx.refresh_all, self.say)

    def _delete(self):
        row = self.table.selected()
        if not row:
            return
        if QMessageBox.question(self, "Hapus pemain", f"Hapus pemain {row['username']}?") != QMessageBox.Yes:
            return
        guarded(self, lambda: (self.repo.delete(row["player_id"]), f"Pemain {row['username']} dihapus")[1],
                self.ctx.refresh_all, self.say)


def vars_of(p: Player) -> dict:
    return {"player_id": p.id, "username": p.username, "full_name": p.full_name, "country": p.country,
            "fide_rating": p.fide_rating, "title": p.title}


# ====================================================================== TURNAMEN
class TournamentsPage(BasePage):
    title = "Turnamen"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.repo = TournamentRepository()
        self._layout.addWidget(page_header("Turnamen", "Buat dan kelola turnamen sistem Swiss."))
        body = QHBoxLayout()
        self.table = DataTable([("name", "Turnamen"), ("status", "Status", "c", "status"), ("start_date", "Mulai"),
                                ("end_date", "Selesai"), ("max_participants", "Kuota", "r"),
                                ("total_rounds", "Ronde", "r"), ("location", "Lokasi")])
        self.table.itemSelectionChanged.connect(self._load_form)
        body.addWidget(self.table, 3)

        form_box = QWidget()
        form = QFormLayout(form_box)
        self.f_name, self.f_loc, self.f_desc = QLineEdit(), QLineEdit(), QLineEdit()
        self.f_start, self.f_end = QDateEdit(QDate.currentDate()), QDateEdit(QDate.currentDate().addDays(1))
        for d in (self.f_start, self.f_end):
            d.setCalendarPopup(True)
            d.setDisplayFormat("yyyy-MM-dd")
        self.f_max, self.f_rounds = QSpinBox(), QSpinBox()
        self.f_max.setRange(0, 512); self.f_max.setSpecialValueText("tanpa batas")
        self.f_rounds.setRange(0, 30); self.f_rounds.setSpecialValueText("belum ditentukan")
        for label, w in (("Nama", self.f_name), ("Lokasi", self.f_loc), ("Deskripsi", self.f_desc),
                         ("Mulai", self.f_start), ("Selesai", self.f_end), ("Kuota peserta", self.f_max),
                         ("Jumlah ronde", self.f_rounds)):
            form.addRow(label, w)
        self.b_add = QPushButton("Buat turnamen"); self.b_add.setObjectName("primary")
        self.b_save = QPushButton("Simpan perubahan")
        self.b_cancel = QPushButton("Batalkan turnamen")
        self.b_del = QPushButton("Hapus"); self.b_del.setObjectName("danger")
        self.b_add.clicked.connect(self._add); self.b_save.clicked.connect(self._save)
        self.b_cancel.clicked.connect(self._cancel); self.b_del.clicked.connect(self._delete)
        for b in (self.b_add, self.b_save, self.b_cancel, self.b_del):
            form.addRow(b)
        form_box.setMaximumWidth(360)
        body.addWidget(form_box, 1)
        self._layout.addLayout(body, 1)

    def refresh(self):
        items = self.repo.list_all()
        self.table.load([{"id": t.id, "name": t.name, "status": t.status, "start_date": t.start_date,
                          "end_date": t.end_date, "max_participants": t.max_participants,
                          "total_rounds": t.total_rounds, "location": t.location,
                          "description": t.description} for t in items], keep_selection=True)

    def _load_form(self):
        r = self.table.selected()
        if not r:
            return
        self.f_name.setText(r["name"]); self.f_loc.setText(r["location"] or ""); self.f_desc.setText(r["description"] or "")
        self.f_start.setDate(QDate(r["start_date"].year, r["start_date"].month, r["start_date"].day))
        self.f_end.setDate(QDate(r["end_date"].year, r["end_date"].month, r["end_date"].day))
        self.f_max.setValue(r["max_participants"] or 0); self.f_rounds.setValue(r["total_rounds"] or 0)

    def _form(self, tid=None) -> Tournament:
        s, e = self.f_start.date(), self.f_end.date()
        return Tournament(self.f_name.text(), date(s.year(), s.month(), s.day()), date(e.year(), e.month(), e.day()),
                          self.f_loc.text(), self.f_desc.text(), self.f_max.value() or None,
                          self.f_rounds.value() or None, tournament_id=tid)

    def _add(self):
        guarded(self, lambda: f"Turnamen {self.repo.add(self._form()).name} dibuat", self.ctx.refresh_all, self.say)

    def _save(self):
        r = self.table.selected()
        if r:
            guarded(self, lambda: (self.repo.update(self._form(r["id"])), "Turnamen diperbarui")[1],
                    self.ctx.refresh_all, self.say)

    def _cancel(self):
        r = self.table.selected()
        if r and QMessageBox.question(self, "Batalkan", f"Batalkan turnamen {r['name']}?") == QMessageBox.Yes:
            guarded(self, lambda: (self.repo.cancel(r["id"]), "Turnamen dibatalkan")[1], self.ctx.refresh_all, self.say)

    def _delete(self):
        r = self.table.selected()
        if r and QMessageBox.question(self, "Hapus", f"Hapus turnamen {r['name']} beserta ronde dan match-nya?") == QMessageBox.Yes:
            guarded(self, lambda: (self.repo.delete(r["id"]), "Turnamen dihapus")[1], self.ctx.refresh_all, self.say)


# ====================================================================== PENDAFTARAN
class RegistrationPage(BasePage, TournamentPickerMixin):
    title = "Pendaftaran"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.svc = RegistrationService()
        self._layout.addWidget(page_header("Pendaftaran peserta", "Daftarkan pemain, konfirmasi, atau batalkan. Kuota dijaga oleh database."))
        self._layout.addLayout(self._row(QLabel("Turnamen:"), self._make_tournament_combo()))
        cards = QHBoxLayout()
        self.c_active, self.c_quota, self.c_left = StatCard("Peserta aktif"), StatCard("Kuota"), StatCard("Sisa kuota")
        for c in (self.c_active, self.c_quota, self.c_left):
            cards.addWidget(c)
        self._layout.addLayout(cards)
        self.table = DataTable([("urutan", "No", "r"), ("username", "Username"), ("full_name", "Nama"),
                                ("fide_rating", "Rating", "r"), ("registration_status", "Status", "c", "status"),
                                ("registered_at", "Waktu daftar"), ("match_selesai", "Match selesai", "r")])
        self._layout.addWidget(self.table, 1)
        self.p_combo = QComboBox(); self.p_combo.setMinimumWidth(260)
        b_reg = QPushButton("Daftarkan pemain"); b_reg.setObjectName("primary")
        b_conf = QPushButton("Konfirmasi terpilih")
        b_wd = QPushButton("Batalkan pendaftaran terpilih"); b_wd.setObjectName("danger")
        b_reg.clicked.connect(self._register); b_conf.clicked.connect(self._confirm); b_wd.clicked.connect(self._withdraw)
        self._layout.addLayout(self._row(QLabel("Pemain:"), self.p_combo, b_reg, b_conf, b_wd))

    def _on_tournament_changed(self, *_):
        self._load()

    def refresh(self):
        self._reload_tournaments()
        prev = self.p_combo.currentData()
        self.p_combo.clear()
        for p in PlayerRepository().list_all():
            self.p_combo.addItem(p.describe(), p.id)
        i = self.p_combo.findData(prev); self.p_combo.setCurrentIndex(max(i, 0))
        self._load()

    def _load(self):
        tid = self.tournament_id
        if tid is None:
            self.table.load([]); return
        rows = self.svc.overview(tid)
        self.table.load(rows, keep_selection=True)
        if rows:
            r = rows[0]
            self.c_active.set_value(fmt(r["peserta_aktif"]))
            self.c_quota.set_value(fmt(r["kuota"]) if r["kuota"] is not None else "tanpa batas")
            self.c_left.set_value(fmt(r["sisa_kuota"]))
        else:
            t = TournamentRepository().get(tid)
            self.c_active.set_value("0"); self.c_quota.set_value(fmt(t.max_participants)); self.c_left.set_value(fmt(t.max_participants))

    def _uid(self, name):
        r = self.table.selected()
        if not r:
            QMessageBox.information(self, "Pilih peserta", "Pilih peserta pada tabel lebih dulu."); return None
        return next((p.id for p in PlayerRepository().list_all() if p.username == r["username"]), None)

    def _register(self):
        pid = self.p_combo.currentData()
        guarded(self, lambda: self.svc.register(pid, self.tournament_id), self.ctx.refresh_all, self.say)

    def _confirm(self):
        pid = self._uid("confirm")
        if pid:
            guarded(self, lambda: self.svc.confirm(pid, self.tournament_id), self.ctx.refresh_all, self.say)

    def _withdraw(self):
        pid = self._uid("withdraw")
        if pid:
            guarded(self, lambda: self.svc.withdraw(pid, self.tournament_id), self.ctx.refresh_all, self.say)


# ====================================================================== RONDE & PAIRING
class RoundsPage(BasePage, TournamentPickerMixin):
    title = "Ronde & Pairing"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.svc = RoundService()
        self.rounds = RoundRepository()
        self._proposal = None
        self._layout.addWidget(page_header("Ronde dan pairing", "Buat ronde, usulkan pairing Swiss, simpan secara atomik, lalu catat hasil."))
        self.s_combo = QComboBox()
        self.s_combo.addItem(SwissPairing.name, "swiss"); self.s_combo.addItem(RandomPairing.name, "random")
        self.b_new = QPushButton("Buat ronde berikutnya")
        self.b_new.clicked.connect(self._new_round)
        self._layout.addLayout(self._row(QLabel("Turnamen:"), self._make_tournament_combo(), self.b_new))
        split = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(QLabel("Ronde"))
        self.rtable = DataTable([("round_number", "Ronde", "r"), ("round_status", "Status", "c", "status")])
        self.rtable.setMaximumWidth(260)
        self.rtable.itemSelectionChanged.connect(self._load_matches)
        left.addWidget(self.rtable, 1)
        split.addLayout(left)
        right = QVBoxLayout()
        self.proposal_label = QLabel("Pairing:")
        right.addWidget(self.proposal_label)
        self.mtable = DataTable([("match_id", "Match", "r"), ("white", "Putih"), ("black", "Hitam"),
                                 ("status", "Status", "c", "status"), ("result", "Hasil", "c")])
        right.addWidget(self.mtable, 1)
        self.bye_label = QLabel(""); self.bye_label.setObjectName("hint")
        right.addWidget(self.bye_label)
        split.addLayout(right, 1)
        self._layout.addLayout(split, 1)
        self.b_prop = QPushButton("Usulkan pairing"); self.b_save = QPushButton("Simpan pairing"); self.b_save.setObjectName("primary")
        self.b_save.setEnabled(False)
        self.b_prop.clicked.connect(self._propose); self.b_save.clicked.connect(self._save)
        self.b_w, self.b_d, self.b_b = QPushButton("Putih menang (1-0)"), QPushButton("Seri (1/2-1/2)"), QPushButton("Hitam menang (0-1)")
        for b, res in ((self.b_w, "1-0"), (self.b_d, "1/2-1/2"), (self.b_b, "0-1")):
            b.clicked.connect(lambda _=False, r=res: self._result(r))
        self._layout.addLayout(self._row(QLabel("Strategi:"), self.s_combo, self.b_prop, self.b_save))
        self._layout.addLayout(self._row(QLabel("Catat hasil match terpilih:"), self.b_w, self.b_d, self.b_b))

    def _on_tournament_changed(self, *_):
        self._proposal = None; self.b_save.setEnabled(False)
        self._load_rounds()

    def refresh(self):
        self._reload_tournaments()
        self._load_rounds()

    def _strategy(self):
        return SwissPairing() if self.s_combo.currentData() == "swiss" else RandomPairing(seed=6)

    def _load_rounds(self):
        tid = self.tournament_id
        rows = [{"round_id": r.round_id, "round_number": r.round_number, "round_status": r.round_status}
                for r in self.rounds.list_for_tournament(tid)] if tid else []
        self.rtable.load(rows)
        if rows:
            pending = next((i for i, r in enumerate(rows) if r["round_status"] == "pending"), None)
            self.rtable.selectRow(pending if pending is not None else len(rows) - 1)
            self._load_matches()  # selectRow tidak memicu sinyal bila baris sama
        else:
            self.mtable.load([]); self.bye_label.setText("")

    def _current_round(self):
        r = self.rtable.selected()
        return r

    def _load_matches(self):
        r = self._current_round()
        self._proposal = None; self.b_save.setEnabled(False)
        if not r:
            return
        self.proposal_label.setText(f"Match ronde {r['round_number']}")
        self.mtable.load([{"match_id": m.match_id, "white": m.white, "black": m.black, "status": m.status, "result": m.result}
                          for m in self.svc.matches(r["round_id"])], keep_selection=True)
        byes = MatchRepository().byes_for_round(r["round_id"])
        self.bye_label.setText("Bye: " + ", ".join(f"{b['username']} (+{fmt(b['points_awarded'])})" for b in byes) if byes else "")

    def _new_round(self):
        guarded(self, lambda: f"Ronde {self.svc.create_next_round(self.tournament_id).round_number} dibuat",
                self.ctx.refresh_all, self.say)

    def _propose(self):
        r = self._current_round()
        if not r:
            QMessageBox.information(self, "Pilih ronde", "Buat atau pilih ronde pending lebih dulu."); return
        self.svc.strategy = self._strategy()

        def act():
            self._proposal = self.svc.propose_pairings(r["round_id"])
            names = {p.id: p.username for p in PlayerRepository().list_all()}
            rows = [{"match_id": "usulan", "white": names[w], "black": names[b], "status": "-", "result": "-"}
                    for w, b in self._proposal.pairs]
            self.mtable.load(rows)
            self.proposal_label.setText(f"USULAN pairing ronde {r['round_number']} (belum disimpan)")
            self.bye_label.setText("Bye: " + names[self._proposal.bye_player_id] if self._proposal.bye_player_id else "Tanpa bye")
            self.b_save.setEnabled(True)
            return f"Usulan pairing dibuat ({self.svc.strategy.name})"
        guarded(self, act, None, self.say)

    def _save(self):
        r = self._current_round()
        if not (r and self._proposal):
            return

        def act():
            msg = self.svc.save_pairings(r["round_id"], self._proposal)
            self._proposal = None
            return msg
        guarded(self, act, self.ctx.refresh_all, self.say)

    def _result(self, result):
        m = self.mtable.selected()
        if not m or m["match_id"] == "usulan":
            QMessageBox.information(self, "Pilih match", "Pilih match yang sudah tersimpan."); return
        guarded(self, lambda: self.svc.record_result(m["match_id"], result), self.ctx.refresh_all, self.say)


# ====================================================================== KLASEMEN
class StandingsPage(BasePage, TournamentPickerMixin):
    title = "Klasemen"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.stats = StatsService()
        self._layout.addWidget(page_header("Klasemen turnamen", "Dihitung dari hasil match dan bye, tidak disimpan sebagai angka."))
        self._layout.addLayout(self._row(QLabel("Turnamen:"), self._make_tournament_combo()))
        cards = QHBoxLayout()
        self.c_leader, self.c_games, self.c_pts = StatCard("Pemimpin klasemen"), StatCard("Peserta"), StatCard("Poin tertinggi")
        for c in (self.c_leader, self.c_games, self.c_pts):
            cards.addWidget(c)
        self._layout.addLayout(cards)
        self.table = DataTable([("peringkat", "Peringkat", "c"), ("username", "Pemain"), ("main", "Main", "r"),
                                ("menang", "M", "r"), ("seri", "S", "r"), ("kalah", "K", "r"),
                                ("poin_match", "Poin match", "r"), ("poin_bye", "Poin bye", "r"), ("poin", "Total", "r")])
        self._layout.addWidget(self.table, 1)

    def _on_tournament_changed(self, *_):
        self._load()

    def refresh(self):
        self._reload_tournaments(); self._load()

    def _load(self):
        tid = self.tournament_id
        rows = self.stats.standings(tid) if tid else []
        self.table.load(rows)
        self.c_games.set_value(str(len(rows)))
        if rows:
            top = [r["username"] for r in rows if r["peringkat"] == 1]
            self.c_leader.set_value(" & ".join(top) if rows[0]["poin"] else "-")
            self.c_pts.set_value(fmt(rows[0]["poin"]))
        else:
            self.c_leader.set_value("-"); self.c_pts.set_value("-")


# ====================================================================== STATISTIK
class StatsPage(BasePage):
    title = "Statistik"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.stats = StatsService()
        self._layout.addWidget(page_header("Statistik pemain", "Rekor, warna bidak, dan performa dibanding rating (rumus harapan Elo)."))
        self.p_combo = QComboBox(); self.p_combo.setMinimumWidth(300)
        self.p_combo.currentIndexChanged.connect(self._load)
        self._layout.addLayout(self._row(QLabel("Pemain:"), self.p_combo))
        grid = QGridLayout()
        self.cards = {k: StatCard(t) for k, t in (("main", "Partai"), ("rekor", "Menang / Seri / Kalah"),
                                                  ("persen", "Persen menang"), ("putih", "Menang sebagai putih"),
                                                  ("hitam", "Menang sebagai hitam"), ("harapan", "Poin harapan"),
                                                  ("aktual", "Poin aktual"), ("selisih", "Selisih performa"))}
        for i, c in enumerate(self.cards.values()):
            grid.addWidget(c, i // 4, i % 4)
        self._layout.addLayout(grid)
        self._layout.addWidget(QLabel("Riwayat turnamen"))
        self.table = DataTable([("tournament_name", "Turnamen"), ("tournament_status", "Status", "c", "status"),
                                ("peringkat", "Peringkat", "r"), ("peserta", "Peserta", "r"),
                                ("main", "Main", "r"), ("poin", "Poin", "r")])
        self._layout.addWidget(self.table, 1)

    def refresh(self):
        prev = self.p_combo.currentData()
        self.p_combo.blockSignals(True); self.p_combo.clear()
        for p in PlayerRepository().list_all():
            self.p_combo.addItem(p.describe(), p.id)
        i = self.p_combo.findData(prev); self.p_combo.setCurrentIndex(max(i, 0))
        self.p_combo.blockSignals(False)
        self._load()

    def _load(self, *_):
        pid = self.p_combo.currentData()
        if pid is None:
            return
        s = self.stats.player_stats(pid)
        self.cards["main"].set_value(fmt(s["main"]))
        self.cards["rekor"].set_value(f"{s['menang']} / {s['seri']} / {s['kalah']}")
        self.cards["persen"].set_value(f"{fmt(s['menang_persen'])}%" if s["menang_persen"] is not None else "-")
        self.cards["putih"].set_value(f"{s['menang_putih']} dari {s['main_putih']}")
        self.cards["hitam"].set_value(f"{s['menang_hitam']} dari {s['main_hitam']}")
        self.cards["harapan"].set_value(fmt(s["poin_harapan"])); self.cards["aktual"].set_value(fmt(s["poin_aktual"]))
        sel = s["selisih_performa"]
        self.cards["selisih"].set_value(("+" if sel > 0 else "") + fmt(sel))
        self.table.load(self.stats.player_history(pid))


# ====================================================================== REPLAY
class ImportPgnDialog(QDialog):
    def __init__(self, parent, matches):
        super().__init__(parent)
        self.setWindowTitle("Impor PGN ke match")
        self.resize(560, 420)
        lay = QVBoxLayout(self)
        self.combo = QComboBox()
        for m in matches:
            self.combo.addItem(m.label, m.match_id)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Tempel PGN atau movetext, contoh: 1. e4 e5 2. Nf3 Nc6 ... 1-0")
        lay.addWidget(QLabel("Match tujuan:")); lay.addWidget(self.combo)
        lay.addWidget(QLabel("Teks PGN:")); lay.addWidget(self.text, 1)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept); box.rejected.connect(self.reject)
        lay.addWidget(box)


class ReplayPage(BasePage):
    title = "Replay Partai"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.svc = ReplayService()
        self.matches = MatchRepository()
        self.replay = None
        self._timer = QTimer(self); self._timer.setInterval(900); self._timer.timeout.connect(self._tick)
        self._layout.addWidget(page_header("Replay partai", "Putar ulang partai langkah demi langkah dari data langkah dan FEN di database."))
        self.m_combo = QComboBox(); self.m_combo.setMinimumWidth(420)
        self.m_combo.currentIndexChanged.connect(self._load)
        b_imp = QPushButton("Impor PGN..."); b_imp.clicked.connect(self._import)
        self._layout.addLayout(self._row(QLabel("Partai:"), self.m_combo, b_imp))
        body = QHBoxLayout()
        left = QVBoxLayout()
        self.board = QSvgWidget(); self.board.setFixedSize(460, 460)
        left.addWidget(self.board, 0, Qt.AlignHCenter)
        self.caption = QLabel("Posisi awal"); self.caption.setObjectName("h1"); self.caption.setAlignment(Qt.AlignCenter)
        left.addWidget(self.caption)
        self.fen = QLabel(""); self.fen.setObjectName("hint"); self.fen.setAlignment(Qt.AlignCenter); self.fen.setWordWrap(True)
        left.addWidget(self.fen)
        ctrl = QHBoxLayout()
        self.b_first, self.b_prev, self.b_play, self.b_next, self.b_last = (QPushButton(t) for t in ("|<", "<", "Putar", ">", ">|"))
        self.b_play.setObjectName("primary")
        for b, fn in ((self.b_first, lambda: self._go("first")), (self.b_prev, lambda: self._go("prev")),
                      (self.b_next, lambda: self._go("next")), (self.b_last, lambda: self._go("last"))):
            b.clicked.connect(fn)
        self.b_play.clicked.connect(self._toggle_play)
        for b in (self.b_first, self.b_prev, self.b_play, self.b_next, self.b_last):
            ctrl.addWidget(b)
        left.addLayout(ctrl)
        body.addLayout(left)
        self.moves_list = QListWidget(); self.moves_list.setObjectName("moves")
        self.moves_list.setMaximumWidth(260)
        self.moves_list.currentRowChanged.connect(self._on_row)
        body.addWidget(self.moves_list)
        self._layout.addLayout(body, 1)

    def apply_scale(self, scale: float) -> None:
        size = round(460 * min(scale, 1.25))
        self.board.setFixedSize(size, size)
        self.moves_list.setMaximumWidth(round(260 * min(scale, 1.4)))
        if self.replay:
            self._show()

    def refresh(self):
        prev = self.m_combo.currentData()
        self.m_combo.blockSignals(True); self.m_combo.clear()
        for m in self.matches.list_with_moves():
            self.m_combo.addItem(f"{m.label}   ({m.result or '-'})", m.match_id)
        i = self.m_combo.findData(prev); self.m_combo.setCurrentIndex(max(i, 0) if self.m_combo.count() else -1)
        self.m_combo.blockSignals(False)
        self._load()

    def _load(self, *_):
        self._timer.stop(); self.b_play.setText("Putar")
        mid = self.m_combo.currentData()
        self.moves_list.blockSignals(True); self.moves_list.clear()
        if mid is None:
            self.replay = None; self.moves_list.blockSignals(False); self.caption.setText("Belum ada partai terekam"); return
        self.replay = self.svc.load(mid)
        self.moves_list.addItem(QListWidgetItem("Posisi awal"))
        for m in self.replay.moves:
            n = (m.ply_number + 1) // 2
            self.moves_list.addItem(QListWidgetItem(f"{n}{'.' if m.ply_number % 2 else '...'} {m.notation}"))
        self.moves_list.blockSignals(False)
        self._show()

    def _show(self):
        if not self.replay:
            return
        self.board.load(self.replay.svg(self.board.width()).encode("utf-8"))
        self.caption.setText(self.replay.title())
        self.fen.setText(self.replay.fen())
        self.moves_list.blockSignals(True); self.moves_list.setCurrentRow(self.replay.index); self.moves_list.blockSignals(False)

    def _go(self, how):
        if self.replay:
            getattr(self.replay, how)(); self._show()

    def _on_row(self, row):
        if self.replay and row >= 0:
            self.replay.goto(row); self._show()

    def _toggle_play(self):
        if not self.replay:
            return
        if self._timer.isActive():
            self._timer.stop(); self.b_play.setText("Putar")
        else:
            if self.replay.at_end:
                self.replay.first(); self._show()
            self._timer.start(); self.b_play.setText("Jeda")

    def _tick(self):
        self.replay.next(); self._show()
        if self.replay.at_end:
            self._timer.stop(); self.b_play.setText("Putar")

    def _import(self):
        completed = [m for m in MatchRepository().list_for_tournament(t.id) for t in TournamentRepository().list_all()] if False else None
        all_matches = []
        for t in TournamentRepository().list_all():
            all_matches += MatchRepository().list_for_tournament(t.id)
        if not all_matches:
            QMessageBox.information(self, "Tidak ada match", "Belum ada match untuk diisi partainya."); return
        dlg = ImportPgnDialog(self, all_matches)
        if dlg.exec() == QDialog.Accepted:
            mid = dlg.combo.currentData()
            guarded(self, lambda: f"{self.svc.import_pgn(mid, dlg.text.toPlainText())} langkah diimpor ke match {mid}",
                    self.ctx.refresh_all, self.say)
