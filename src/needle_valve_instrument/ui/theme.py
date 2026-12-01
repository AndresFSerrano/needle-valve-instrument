import pyqtgraph as pg
from PySide6.QtCore import QLocale

BACKGROUND = "#14181d"
SURFACE = "#1d232a"
SURFACE_RAISED = "#27303a"
BORDER = "#36414d"
TEXT = "#e8edf2"
TEXT_MUTED = "#98a4b0"
ACCENT = "#2fb8a6"
ACCENT_DARK = "#1c7f73"
WARNING = "#e6a93c"
DANGER = "#e06666"
PADDLE_COLOR = "#2fb8a6"
REFERENCE_COLOR = "#e6a93c"
OPENING_COLOR = "#9d8df1"
HALL_COLOR = "#5aa9e6"
BLOWER_COLOR = "#e07fb0"

STYLE_SHEET = f"""
QWidget {{ background: {BACKGROUND}; color: {TEXT}; font-size: 13px; }}
QLabel {{ background: transparent; }}
QListWidget#navigation {{ background: {SURFACE}; border: none; padding: 8px; outline: 0; }}
QListWidget#navigation::item {{ padding: 11px 14px; border-radius: 6px; margin-bottom: 2px; color: {TEXT_MUTED}; }}
QListWidget#navigation::item:selected {{ background: {SURFACE_RAISED}; color: {TEXT}; }}
QFrame#card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px; }}
QFrame#header {{ background: {SURFACE}; border-bottom: 1px solid {BORDER}; }}
QLabel#metricValue {{ font-size: 20px; font-weight: 600; }}
QLabel#metricTitle {{ color: {TEXT_MUTED}; font-size: 11px; }}
QLabel#heroValue {{ font-size: 34px; font-weight: 600; }}
QLabel#sectionTitle {{ font-size: 15px; font-weight: 600; }}
QLabel#muted {{ color: {TEXT_MUTED}; }}
QLabel#appTitle {{ font-size: 15px; font-weight: 600; }}
QLabel#issue {{ color: {DANGER}; }}
QLabel#success {{ color: {ACCENT}; }}
QPushButton {{ background: {SURFACE_RAISED}; border: 1px solid {BORDER}; border-radius: 6px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: {TEXT_MUTED}; background: {SURFACE}; }}
QPushButton#primary {{ background: {ACCENT_DARK}; border-color: {ACCENT_DARK}; }}
QPushButton#primary:hover {{ background: {ACCENT}; color: {BACKGROUND}; }}
QPushButton:checked {{ background: {DANGER}; border-color: {DANGER}; color: {BACKGROUND}; }}
QPushButton#segment:checked {{ background: {ACCENT_DARK}; border-color: {ACCENT_DARK}; color: {TEXT}; }}
QLabel#simulatedBadge {{
    background: {WARNING}; color: {BACKGROUND}; border-radius: 6px; padding: 3px 10px; font-weight: 600;
}}
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {{
    background: {SURFACE_RAISED}; border: 1px solid {BORDER}; border-radius: 6px; padding: 5px 8px; min-height: 20px;
}}
QComboBox QAbstractItemView {{ background: {SURFACE_RAISED}; selection-background-color: {ACCENT_DARK}; }}
QTableWidget {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 6px; gridline-color: {BORDER}; }}
QTableWidget::item:selected {{ background: {ACCENT_DARK}; }}
QHeaderView::section {{
    background: {SURFACE_RAISED}; color: {TEXT_MUTED}; border: none; border-bottom: 1px solid {BORDER}; padding: 6px;
}}
QTableCornerButton::section {{ background: {SURFACE_RAISED}; border: none; }}
QGroupBox {{ border: 1px solid {BORDER}; border-radius: 8px; margin-top: 12px; padding: 12px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 4px; }}
QGroupBox QLabel {{ font-weight: 400; }}
QCheckBox {{ font-weight: 400; spacing: 8px; }}
QCheckBox::indicator {{
    width: 14px; height: 14px; border: 1px solid {TEXT_MUTED}; border-radius: 4px; background: {SURFACE_RAISED};
}}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QCheckBox::indicator:disabled {{ background: {ACCENT_DARK}; border-color: {ACCENT_DARK}; }}
QSlider::groove:horizontal {{ height: 6px; background: {BORDER}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {ACCENT}; width: 18px; margin: -7px 0; border-radius: 9px; }}
QScrollArea {{ border: none; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{
    background: {SURFACE}; color: {TEXT_MUTED}; border: 1px solid {BORDER}; border-radius: 6px;
    padding: 7px 22px; margin-right: 4px;
}}
QTabBar::tab:selected {{ background: {ACCENT_DARK}; border-color: {ACCENT_DARK}; color: {TEXT}; }}
QTabBar::tab:hover {{ border-color: {ACCENT}; }}
"""


def apply_theme(application):
    QLocale.setDefault(QLocale(QLocale.Language.Spanish, QLocale.Country.Colombia))
    pg.setConfigOptions(antialias=True, background=SURFACE, foreground=TEXT_MUTED)
    application.setStyleSheet(STYLE_SHEET)
