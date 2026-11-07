from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QComboBox, QFrame, QHeaderView, QLabel, QTableWidget, QVBoxLayout

from needle_valve_instrument.domain.settings import FlowChannel
from needle_valve_instrument.ui.formatting import CHANNEL_NAMES


class Card(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")


class MetricCard(Card):
    def __init__(self, title, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(0)
        self.title = QLabel(title)
        self.title.setObjectName("metricTitle")
        self.value = QLabel("—")
        self.value.setObjectName("metricValue")
        self.unit = QLabel("")
        self.unit.setObjectName("metricTitle")
        layout.addWidget(self.title)
        layout.addWidget(self.value)
        layout.addWidget(self.unit)

    def show_value(self, value, unit=""):
        self.value.setText(value)
        self.unit.setText(unit)


class ChannelSelector(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        for channel in (FlowChannel.REFERENCE, FlowChannel.PADDLE):
            self.addItem(CHANNEL_NAMES[channel], channel)

    def channel(self):
        return self.currentData()

    def select(self, channel):
        self.setCurrentIndex(self.findData(channel))


def section_title(text):
    label = QLabel(text)
    label.setObjectName("sectionTitle")
    return label


def data_table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().setVisible(False)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setAlternatingRowColors(False)
    table.setWordWrap(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft)
    return table
