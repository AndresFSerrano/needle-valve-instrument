from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDoubleSpinBox, QLabel, QPushButton, QVBoxLayout, QWidget

from needle_valve_instrument.domain.flow_control import ControlMode
from needle_valve_instrument.domain.settings import ControlMethod, FlowChannel
from needle_valve_instrument.domain.step_tuning import TuningPhase
from needle_valve_instrument.ui.formatting import decimal, flow_unit_name
from needle_valve_instrument.ui.widgets import ChannelSelector

TUNING_TEXT = "Sintonizando…"
TUNING_FAILED_TEXT = "No se pudo sintonizar"
TUNING_RESULT_MS = 10000


def _muted(text):
    label = QLabel(text)
    label.setObjectName("muted")
    return label


def gains_text(control):
    return f"Kp {decimal(control.kp)} · Ti {decimal(control.ti_s or 0, 1)} s · Td {decimal(control.td_s, 1)} s"


class SetpointPanel(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 6, 0, 0)
        layout.setSpacing(6)
        self.channel = ChannelSelector()
        self.channel.select(controller.flow_channel)
        self.channel_label = _muted("Sensor")
        self.setpoint = QDoubleSpinBox()
        self.setpoint.setRange(0, 1e6)
        self.setpoint.setDecimals(2)
        self.setpoint.setSingleStep(0.5)
        self.setpoint.lineEdit().returnPressed.connect(self._apply)
        self.apply_button = QPushButton("Aplicar")
        self.apply_button.setObjectName("primary")
        self.apply_button.clicked.connect(self._apply)
        self.tune_button = QPushButton("Sintonizar")
        self.tune_button.clicked.connect(self._tune)
        self.tuning_label = _muted("")
        self.tuning_label.setWordWrap(True)
        self.result_timer = QTimer(self)
        self.result_timer.setSingleShot(True)
        self.result_timer.timeout.connect(self._clear_tuning_text)
        for widget in (
            self.channel_label,
            self.channel,
            _muted("Caudal deseado"),
            self.setpoint,
            self.apply_button,
            self.tune_button,
            self.tuning_label,
        ):
            layout.addWidget(widget)
        controller.mode_changed.connect(self.show_mode)
        controller.settings_changed.connect(self.show_parts)
        controller.tuning_changed.connect(self.show_tuning)
        self.show_mode(controller.mode)
        self.show_parts(controller.settings)

    def show_parts(self, settings):
        units = settings.units
        self.setpoint.setSuffix(f" {flow_unit_name(units)}")
        if self.controller.flow_setpoint is not None:
            self.setpoint.setValue(units.flow_from_ml_s(self.controller.flow_setpoint))
        paddle = settings.pins.paddle_connected
        self.channel.setVisible(paddle)
        self.channel_label.setVisible(paddle)
        if not paddle:
            self.channel.select(FlowChannel.REFERENCE)
        pid = settings.control.method is ControlMethod.PID
        self.tune_button.setVisible(pid)
        self.tuning_label.setVisible(pid)

    def show_mode(self, mode):
        self.setVisible(mode is ControlMode.AUTOMATIC)

    def show_tuning(self, phase):
        self.tune_button.setEnabled(phase not in (TuningPhase.SETTLING, TuningPhase.STEPPING))
        if phase in (TuningPhase.SETTLING, TuningPhase.STEPPING):
            self.result_timer.stop()
            self.tuning_label.setText(TUNING_TEXT)
        elif phase is TuningPhase.DONE:
            self._show_result(gains_text(self.controller.settings.control))
        elif phase is TuningPhase.FAILED:
            self._show_result(TUNING_FAILED_TEXT)
        else:
            self._clear_tuning_text()

    def _show_result(self, text):
        self.tuning_label.setText(text)
        self.result_timer.start(TUNING_RESULT_MS)

    def _clear_tuning_text(self):
        self.tuning_label.setText("")

    def _apply(self):
        setpoint = self.controller.settings.units.flow_to_ml_s(self.setpoint.value())
        self.controller.set_flow_target(setpoint, self.channel.channel())

    def _tune(self):
        self.controller.start_tuning(self.channel.channel())
