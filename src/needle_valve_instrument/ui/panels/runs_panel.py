from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QHeaderView, QPushButton, QTableWidgetItem, QVBoxLayout

from needle_valve_instrument.ui.formatting import decimal, parse_decimal
from needle_valve_instrument.ui.widgets import Card, data_table, section_title

HEADERS = [
    "#",
    "Posición",
    "Volumen (mL)",
    "Duración (s)",
    "Pulsos YF",
    "Pulsos pal.",
    "YF",
    "Paletas",
    "Dif. %",
    "Err. YF %",
    "Err. pal. %",
]
POSITION_COLUMN = 1
VOLUME_COLUMN = 2
EMPTY = "—"


def _optional(value, digits=2):
    return EMPTY if value is None else decimal(value, digits)


class RunsPanel(Card):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)
        header = QHBoxLayout()
        header.addWidget(section_title("Corridas"))
        header.addStretch(1)
        reset_button = QPushButton("Contadores a cero")
        reset_button.clicked.connect(controller.reset_counters)
        discard_button = QPushButton("Descartar")
        discard_button.clicked.connect(self._discard_selected)
        header.addWidget(reset_button)
        header.addWidget(discard_button)
        layout.addLayout(header)
        self.table = data_table(HEADERS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemChanged.connect(self._item_changed)
        layout.addWidget(self.table, 1)
        controller.runs_changed.connect(self.refresh)
        controller.settings_changed.connect(self._settings_changed)
        self.refresh()

    def _settings_changed(self, _settings):
        self.refresh()

    def refresh(self):
        runs = self.controller.session.runs
        points = self.controller.sensor_comparison().points
        self.table.blockSignals(True)
        self.table.setRowCount(len(runs))
        for row, (run, point) in enumerate(zip(runs, points, strict=True)):
            values = (
                str(run.number),
                "" if run.valve_position is None else decimal(run.valve_position, 1),
                "" if run.volume_ml is None else decimal(run.volume_ml, 1),
                decimal(run.duration_s, 1),
                str(run.reference_pulses),
                str(run.paddle_pulses),
                decimal(point.reference, 2),
                decimal(point.paddle, 2),
                _optional(point.difference_percent),
                _optional(point.reference_error_percent),
                _optional(point.paddle_error_percent),
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column not in (POSITION_COLUMN, VOLUME_COLUMN):
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(row, column, item)
        self.table.blockSignals(False)

    def _item_changed(self, item):
        number = int(self.table.item(item.row(), 0).text())
        value = parse_decimal(item.text())
        if item.column() == VOLUME_COLUMN:
            self.controller.assign_volume(number, value)
        elif item.column() == POSITION_COLUMN:
            self.controller.assign_position(number, value)

    def _discard_selected(self):
        rows = {index.row() for index in self.table.selectedIndexes()}
        for number in [int(self.table.item(row, 0).text()) for row in rows]:
            self.controller.discard_run(number)
