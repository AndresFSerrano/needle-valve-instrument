from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDoubleSpinBox, QFormLayout, QPushButton, QVBoxLayout

from needle_valve_instrument.domain.flow_control import FlowControlParameters
from needle_valve_instrument.ui.widgets import Card, ChannelSelector, section_title


def _spin(minimum, maximum, value, decimals, step):
    spin = QDoubleSpinBox()
    spin.setRange(minimum, maximum)
    spin.setDecimals(decimals)
    spin.setSingleStep(step)
    spin.setValue(value)
    return spin


class ControlPanel(Card):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._control_step)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        layout.addWidget(section_title("Control de caudal"))
        form = QFormLayout()
        self.channel = ChannelSelector()
        self.setpoint = _spin(0, 1000, 5, 2, 0.5)
        self.setpoint.valueChanged.connect(self._setpoint_changed)
        self.gain = _spin(0, 10, 0.2, 3, 0.05)
        self.deadband = _spin(0, 100, 0.2, 2, 0.1)
        self.interval = _spin(0.2, 60, 2, 1, 0.5)
        form.addRow("Sensor", self.channel)
        form.addRow("Caudal (mL/s)", self.setpoint)
        form.addRow("Ganancia", self.gain)
        form.addRow("Banda muerta", self.deadband)
        form.addRow("Intervalo (s)", self.interval)
        layout.addLayout(form)
        self.toggle_button = QPushButton("Iniciar control")
        self.toggle_button.setCheckable(True)
        self.toggle_button.toggled.connect(self._toggled)
        layout.addWidget(self.toggle_button)

    def _toggled(self, active):
        self.toggle_button.setText("Detener control" if active else "Iniciar control")
        if active:
            self.timer.start(int(self.interval.value() * 1000))
            self.controller.set_flow_setpoint(self.setpoint.value())
        else:
            self.timer.stop()
            self.controller.set_flow_setpoint(None)

    def _setpoint_changed(self, value):
        if self.toggle_button.isChecked():
            self.controller.set_flow_setpoint(value)

    def _control_step(self):
        parameters = FlowControlParameters(self.setpoint.value(), self.gain.value(), self.deadband.value())
        self.controller.control_step(parameters, self.channel.channel())
