"""Tema tampilan (Qt Style Sheet) dengan skala ukuran yang dapat diubah saat berjalan."""
ACCENT = "#c9972b"
NAVY = "#1b2433"
BG = "#f4f5f7"
FONT = '"Inter", "Segoe UI", "SF Pro Text", "Noto Sans", "DejaVu Sans", sans-serif'
MONO = '"JetBrains Mono", "Cascadia Code", "Consolas", "DejaVu Sans Mono", monospace'

BASE_PX = 14
MIN_SCALE, MAX_SCALE, STEP = 0.8, 1.9, 0.1
PRESENT_SCALE = 1.4


def build_qss(scale: float = 1.0) -> str:
    def px(n: float) -> int:
        return max(9, round(n * scale))

    def sp(n: float) -> int:  # jarak: ikut skala tetapi lebih lembut
        return round(n * (1 + (scale - 1) * 0.6))

    return f"""
* {{ font-family: {FONT}; font-size: {px(BASE_PX)}px; color: #1f2937; }}
QMainWindow, QWidget#page {{ background: {BG}; }}
QWidget#sidebar {{ background: {NAVY}; }}
QWidget#sidebar QLabel {{ background: transparent; }}
QLabel#brand {{ color: #ffffff; font-size: {px(22)}px; font-weight: 700; padding: {sp(20)}px {sp(18)}px 2px {sp(18)}px; }}
QLabel#brandSub {{ color: #8fa0b8; font-size: {px(12)}px; padding: 0 {sp(18)}px {sp(14)}px {sp(18)}px; }}
QListWidget#nav {{ background: transparent; border: none; outline: none; }}
QListWidget#nav::item {{ color: #c7d0de; padding: {sp(11)}px {sp(16)}px; margin: 2px {sp(10)}px; border-radius: 9px; }}
QListWidget#nav::item:hover {{ background: #26334a; }}
QListWidget#nav::item:selected {{ background: {ACCENT}; color: #1b2433; font-weight: 600; }}
QPushButton#zoom {{ background: #26334a; color: #e6ebf3; border: none; border-radius: 8px; padding: {sp(6)}px {sp(10)}px; font-weight: 700; }}
QPushButton#zoom:hover {{ background: #33435f; }}
QPushButton#zoom:checked {{ background: {ACCENT}; color: #1b2433; }}
QLabel#zoomLabel {{ color: #8fa0b8; font-size: {px(12)}px; }}
QLabel#h1 {{ font-size: {px(26)}px; font-weight: 700; color: #111827; }}
QLabel#hint {{ color: #6b7280; font-size: {px(13)}px; }}
QLabel#section {{ font-weight: 700; color: #374151; }}
QFrame#card {{ background: #ffffff; border: 1px solid #e3e6ec; border-radius: 14px; }}
QFrame#card QLabel {{ background: transparent; }}
QLabel#cardTitle {{ color: #6b7280; font-size: {px(11.5)}px; font-weight: 600; }}
QLabel#cardValue {{ font-size: {px(28)}px; font-weight: 700; color: #111827; }}
QTableWidget {{ background: #ffffff; border: 1px solid #e3e6ec; border-radius: 12px; gridline-color: #eef0f4;
    selection-background-color: #fbf1d8; selection-color: #1f2937; alternate-background-color: #f8f9fb; }}
QTableWidget::item {{ padding: 0 {sp(8)}px; }}
QHeaderView::section {{ background: #eef1f6; color: #374151; font-weight: 600; border: none;
    border-bottom: 1px solid #dfe3ea; padding: {sp(9)}px {sp(10)}px; }}
QLineEdit, QComboBox, QSpinBox, QDateEdit {{ background: #ffffff; border: 1px solid #cfd5df;
    border-radius: 9px; padding: {sp(7)}px {sp(10)}px; min-height: {px(20)}px; }}
QPlainTextEdit, QTextEdit {{ background: #ffffff; border: 1px solid #cfd5df; border-radius: 10px; padding: {sp(8)}px; }}
QPlainTextEdit#code {{ background: #1b2433; color: #e8edf5; border: 1px solid #2c3a52; font-family: {MONO}; font-size: {px(13)}px; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDateEdit:focus, QPlainTextEdit:focus {{ border: 1px solid {ACCENT}; }}
QPushButton {{ background: #ffffff; border: 1px solid #cfd5df; border-radius: 9px; padding: {sp(9)}px {sp(16)}px; font-weight: 600; }}
QPushButton:hover {{ background: #f3f4f6; }}
QPushButton:disabled {{ color: #a3aab8; background: #f3f4f6; }}
QPushButton#primary {{ background: {ACCENT}; border: 1px solid {ACCENT}; color: #1b2433; }}
QPushButton#primary:hover {{ background: #b9871f; }}
QPushButton#danger {{ background: #ffffff; border: 1px solid #e0a3a3; color: #b42323; }}
QPushButton#danger:hover {{ background: #fdeeee; }}
QListWidget#moves {{ background: #ffffff; border: 1px solid #e3e6ec; border-radius: 12px; padding: 4px; }}
QListWidget#moves::item {{ padding: {sp(6)}px {sp(9)}px; border-radius: 6px; }}
QListWidget#moves::item:selected {{ background: {ACCENT}; color: #1b2433; }}
QTreeWidget {{ background: #ffffff; border: 1px solid #e3e6ec; border-radius: 12px; padding: 4px; outline: none; }}
QTreeWidget::item {{ padding: {sp(6)}px {sp(4)}px; }}
QTreeWidget::item:selected {{ background: #fbf1d8; color: #1f2937; }}
QSplitter::handle {{ background: transparent; }}
QStatusBar {{ background: #ffffff; border-top: 1px solid #e3e6ec; color: #4b5563; }}
QMessageBox, QDialog, QInputDialog, QFileDialog {{ background: #ffffff; }}
QMessageBox QLabel, QDialog QLabel {{ color: #1f2937; background: transparent; }}
QMessageBox QPushButton, QDialog QPushButton {{ min-width: {sp(80)}px; }}
QToolTip {{ background: #1b2433; color: #ffffff; border: none; padding: 6px; }}
"""


# warna status agar mudah dibaca sekilas: nilai -> (warna teks, latar)
STATUS_COLORS = {
    "confirmed": ("#166534", "#dcfce7"), "completed": ("#166534", "#dcfce7"), "ongoing": ("#1d4ed8", "#dbeafe"),
    "pending": ("#92400e", "#fef3c7"), "upcoming": ("#92400e", "#fef3c7"), "scheduled": ("#92400e", "#fef3c7"),
    "withdrawn": ("#6b7280", "#eceef2"), "cancelled": ("#b42323", "#fee2e2"), "forfeit": ("#b42323", "#fee2e2"),
    "ok": ("#166534", "#dcfce7"), "error": ("#b42323", "#fee2e2"),
}
