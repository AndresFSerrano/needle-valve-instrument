from datetime import datetime
from functools import partial
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidgetItem,
    QVBoxLayout,
)

from needle_valve_instrument.domain.settings import has_valve
from needle_valve_instrument.domain.valve import opening_percent, position_from_opening
from needle_valve_instrument.ui.formatting import (
    FLUID_NAMES,
    PURPOSE_NAMES,
    decimal,
    flow_unit_name,
    parse_decimal,
    significant,
    volume_unit_name,
)
from needle_valve_instrument.ui.panels.export_dialog import ExportDialog
from needle_valve_instrument.ui.widgets import Card, WheelToScroll, data_table, section_title

HEADERS = [
    "#",
    "Apertura\n(%)",
    "Volumen\n(mL)",
    "Duración\n(s)",
    "Pulsos\nYF",
    "Pulsos\npal.",
    "YF",
    "Paletas",
    "Dif.\n%",
    "Err. YF\n%",
    "Err. pal.\n%",
    "Fluido",
    "Uso",
]
POSITION_COLUMN = 1
VOLUME_COLUMN = 2
PADDLE_COLUMNS = (5, 7, 8, 10)
REFERENCE_FLOW_COLUMN = 6
PADDLE_FLOW_COLUMN = 7
PURPOSE_COLUMN = 12
EMPTY = "—"
SAVED_RUNS_TEXT = "de la calibración guardada"


def _optional(value, digits=2):
    return EMPTY if value is None else decimal(value, digits)


class RunsPanel(Card):
    run_selected = Signal(int)

    def __init__(self, controller, calibration_view=False, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.calibration_view = calibration_view
        self.editable = True
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)
        header = QHBoxLayout()
        header.addWidget(section_title("Corridas"))
        self.saved_label = QLabel(SAVED_RUNS_TEXT)
        self.saved_label.setObjectName("muted")
        self.saved_label.setVisible(False)
        header.addWidget(self.saved_label)
        header.addStretch(1)
        discard_button = QPushButton("Descartar")
        discard_button.clicked.connect(self._discard_selected)
        export_button = QPushButton("Exportar")
        export_button.clicked.connect(self._export)
        header.addWidget(discard_button)
        header.addWidget(export_button)
        layout.addLayout(header)
        self.table = data_table(HEADERS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemChanged.connect(self._item_changed)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        self.wheel_guard = WheelToScroll(self.table.verticalScrollBar(), self)
        layout.addWidget(self.table, 1)
        controller.runs_changed.connect(self.refresh)
        controller.settings_changed.connect(self._settings_changed)
        self.refresh()

    def _settings_changed(self, _settings):
        self.refresh()

    def _show_parts(self, settings):
        self.table.setColumnHidden(POSITION_COLUMN, not has_valve(settings))
        for column in PADDLE_COLUMNS:
            self.table.setColumnHidden(column, not settings.pins.paddle_connected)

    def refresh(self):
        self._show_parts(self.controller.settings)
        rows, self.editable = self._rows()
        units = self.controller.settings.units
        valve = self.controller.settings.valve
        self._show_units(units)
        self.saved_label.setVisible(not self.editable)
        self.table.blockSignals(True)
        self.table.setRowCount(len(rows))
        for row, (run, point) in enumerate(rows):
            values = (
                str(run.number),
                "" if run.valve_position is None else decimal(opening_percent(run.valve_position, valve), 1),
                "" if run.volume_ml is None else significant(units.volume_from_ml(run.volume_ml)),
                decimal(run.duration_s, 1),
                str(run.reference_pulses),
                str(run.paddle_pulses),
                self._flow(point.reference, point.reference_flow, units),
                self._flow(point.paddle, point.paddle_flow, units),
                _optional(point.difference_percent),
                _optional(point.reference_error_percent),
                _optional(point.paddle_error_percent),
                FLUID_NAMES[run.fluid],
                PURPOSE_NAMES[run.purpose],
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if not self.editable or column not in (POSITION_COLUMN, VOLUME_COLUMN):
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(row, column, item)
            self.table.removeCellWidget(row, PURPOSE_COLUMN)
            self.table.setCellWidget(row, PURPOSE_COLUMN, self._purpose_box(run))
        self.table.blockSignals(False)

    def _show_units(self, units):
        labels = {
            VOLUME_COLUMN: f"Volumen\n({volume_unit_name(units)})",
            REFERENCE_FLOW_COLUMN: f"YF\n({flow_unit_name(units)})",
            PADDLE_FLOW_COLUMN: f"Paletas\n({flow_unit_name(units)})",
        }
        for column, text in labels.items():
            self.table.horizontalHeaderItem(column).setText(text)

    def _flow(self, rate_hz, flow_ml_s, units):
        if flow_ml_s is None:
            return decimal(rate_hz, 2)
        return significant(units.flow_from_ml_s(flow_ml_s))

    def _purpose_box(self, run):
        box = QComboBox()
        for purpose, name in PURPOSE_NAMES.items():
            box.addItem(name, purpose)
        box.setCurrentIndex(box.findData(run.purpose))
        box.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        box.installEventFilter(self.wheel_guard)
        box.currentIndexChanged.connect(partial(self._purpose_changed, run.number, box))
        return box

    def _purpose_changed(self, number, box, _index):
        change = self.controller.assign_purpose if self.editable else self.controller.change_saved_run_purpose
        QTimer.singleShot(0, partial(change, number, box.currentData()))

    def select_run(self, number):
        for row in range(self.table.rowCount()):
            if self.table.item(row, 0).text() == str(number):
                self.table.blockSignals(True)
                self.table.selectRow(row)
                self.table.blockSignals(False)
                self.table.scrollToItem(self.table.item(row, 0))
                return

    def _selection_changed(self):
        rows = sorted({index.row() for index in self.table.selectedIndexes()})
        if rows:
            self.run_selected.emit(int(self.table.item(rows[0], 0).text()))

    def _rows(self):
        if self.calibration_view:
            return self.controller.calibration_table()
        return list(zip(self.controller.session.runs, self.controller.run_points(), strict=True)), True

    def _item_changed(self, item):
        number = int(self.table.item(item.row(), 0).text())
        value = parse_decimal(item.text())
        if item.column() == VOLUME_COLUMN:
            volume = None if value is None else self.controller.settings.units.volume_to_ml(value)
            self.controller.assign_volume(number, volume)
        elif item.column() == POSITION_COLUMN:
            position = None if value is None else position_from_opening(value, self.controller.settings.valve)
            self.controller.assign_position(number, position)

    def _export(self):
        dialog = ExportDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        default = str(self._default_export_path(dialog.suffix))
        path, _ = QFileDialog.getSaveFileName(self, "Exportar corridas", default, dialog.file_filter)
        if path:
            self.export_to(path, dialog.chosen_delimiter)

    def _default_export_path(self, suffix):
        settings = self.controller.settings
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        fluid = FLUID_NAMES[settings.measurement.fluid].lower()
        return Path(settings.storage.data_directory).resolve() / f"corridas_{fluid}_{stamp}{suffix}"

    def export_to(self, path, delimiter=";"):
        columns = [column for column in range(self.table.columnCount()) if not self.table.isColumnHidden(column)]
        headers = [self.table.horizontalHeaderItem(column).text().replace("\n", " ") for column in columns]
        rows = [[self.table.item(row, column).text() for column in columns] for row in range(self.table.rowCount())]
        self.controller.export_table(path, headers, rows, delimiter)

    def _discard_selected(self):
        discard = self.controller.discard_run if self.editable else self.controller.discard_saved_run
        rows = {index.row() for index in self.table.selectedIndexes()}
        for number in [int(self.table.item(row, 0).text()) for row in rows]:
            discard(number)
