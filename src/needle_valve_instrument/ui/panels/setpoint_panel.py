from PySide6.QtWidgets import QDoubleSpinBox, QFormLayout, QWidget

from needle_valve_instrument.domain.flow_control import ControlMode
from needle_valve_instrument.domain.settings import FlowChannel
from needle_valve_instrument.ui.formatting import flow_unit_name
from needle_valve_instrument.ui.widgets import ChannelSelector


class SetpointPanel(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        form = QFormLayout(self)
        form.setContentsMargins(0, 4, 0, 0)
        self.channel = ChannelSelector()
        self.channel.select(controller.flow_channel)
        self.setpoint = QDoubleSpinBox()
        self.setpoint.setRange(0, 1e6)
        self.setpoint.setDecimals(4)
        self.setpoint.setSingleStep(0.5)
        form.addRow("Sensor", self.channel)
        form.addRow("Caudal deseado", self.setpoint)
        self.form = form
        self.channel.currentIndexChanged.connect(self._target_changed)
        self.setpoint.valueChanged.connect(self._target_changed)
        controller.mode_changed.connect(self.show_mode)
        controller.settings_changed.connect(self.show_parts)
        self.show_mode(controller.mode)
        self.show_parts(controller.settings)

    def show_parts(self, settings):
        units = settings.units
        self.setpoint.blockSignals(True)
        self.setpoint.setSuffix(f" {flow_unit_name(units)}")
        self.setpoint.setValue(units.flow_from_ml_s(self.controller.flow_setpoint))
        self.setpoint.blockSignals(False)
        paddle = settings.pins.paddle_connected
        self.form.setRowVisible(self.channel, paddle)
        if not paddle:
            self.channel.select(FlowChannel.REFERENCE)

    def show_mode(self, mode):
        self.setVisible(mode is ControlMode.AUTOMATIC)

    def _target_changed(self, _value):
        setpoint = self.controller.settings.units.flow_to_ml_s(self.setpoint.value())
        self.controller.set_flow_target(setpoint, self.channel.channel())
