from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QVBoxLayout

FORMATS = (("CSV", ".csv", "CSV (*.csv)"), ("Excel", ".xlsx", "Excel (*.xlsx)"))
DELIMITERS = (("Punto y coma (;)", ";"), ("Coma (,)", ","), ("Tabulación", "\t"))


class ExportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Exportar corridas")
        self.format = QComboBox()
        for name, suffix, file_filter in FORMATS:
            self.format.addItem(name, (suffix, file_filter))
        self.delimiter = QComboBox()
        for name, delimiter in DELIMITERS:
            self.delimiter.addItem(name, delimiter)
        self.form = QFormLayout()
        self.form.addRow("Formato", self.format)
        self.form.addRow("Separador", self.delimiter)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Exportar")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(self.form)
        layout.addWidget(buttons)
        self.format.currentIndexChanged.connect(self._format_changed)

    @property
    def suffix(self):
        return self.format.currentData()[0]

    @property
    def file_filter(self):
        return self.format.currentData()[1]

    @property
    def is_csv(self):
        return self.suffix == FORMATS[0][1]

    @property
    def chosen_delimiter(self):
        return self.delimiter.currentData()

    def _format_changed(self, _index):
        self.form.setRowVisible(self.delimiter, self.is_csv)
