from PySide6.QtCore import QCoreApplication, QEvent, QObject, Qt
from PySide6.QtGui import QValidator
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QComboBox,
    QFrame,
    QHeaderView,
    QLabel,
    QSpinBox,
    QTableWidget,
    QVBoxLayout,
)

from needle_valve_instrument.domain.settings import FlowChannel
from needle_valve_instrument.ui.formatting import CHANNEL_NAMES


class WheelToScroll(QObject):
    def __init__(self, scroll_bar, parent=None):
        super().__init__(parent)
        self.scroll_bar = scroll_bar

    def eventFilter(self, watched, event):
        if event.type() != QEvent.Type.Wheel or watched.hasFocus():
            return False
        QCoreApplication.sendEvent(self.scroll_bar, event)
        return True


def scroll_wheel_past_inputs(container, scroll_bar):
    guard = WheelToScroll(scroll_bar, container)
    for widget in (*container.findChildren(QAbstractSpinBox), *container.findChildren(QComboBox)):
        widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        widget.installEventFilter(guard)
    return guard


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


ANALOG_PREFIX = "A"


class PinSpinBox(QSpinBox):
    def __init__(self, maximum, analog_base, parent=None):
        super().__init__(parent)
        self.analog_base = analog_base
        self.setRange(0, maximum)

    def set_analog_base(self, analog_base):
        self.analog_base = analog_base
        self.setValue(self.value())
        self.lineEdit().setText(self.textFromValue(self.value()))

    def textFromValue(self, value):
        if value >= self.analog_base:
            return f"{ANALOG_PREFIX}{value - self.analog_base}"
        return str(value)

    def valueFromText(self, text):
        text = text.strip().upper()
        if text.startswith(ANALOG_PREFIX):
            return self.analog_base + int(text[1:] or 0)
        return int(text or 0)

    def validate(self, text, position):
        cleaned = text.strip().upper()
        digits = cleaned[1:] if cleaned.startswith(ANALOG_PREFIX) else cleaned
        if not digits:
            return QValidator.State.Intermediate, text, position
        if not digits.isdigit():
            return QValidator.State.Invalid, text, position
        if self.minimum() <= self.valueFromText(cleaned) <= self.maximum():
            return QValidator.State.Acceptable, text, position
        return QValidator.State.Intermediate, text, position
