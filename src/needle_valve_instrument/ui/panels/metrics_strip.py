from PySide6.QtWidgets import QHBoxLayout, QWidget

from needle_valve_instrument.domain.settings import FlowChannel, has_encoder, has_home_switch, has_valve
from needle_valve_instrument.ui.formatting import decimal, flow_text, opening_text
from needle_valve_instrument.ui.widgets import MetricCard

EMPTY = "—"


def _optional(value, digits=2):
    return EMPTY if value is None else decimal(value, digits)


class MetricsStrip(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.reference = MetricCard("YF-S401")
        self.paddle = MetricCard("Paletas")
        self.hall = MetricCard("YF-S201")
        self.blower = MetricCard("Soplador")
        self.difference = MetricCard("Diferencia")
        self.position = MetricCard("Apertura")
        self.motor = MetricCard("Motor")
        self.encoder = MetricCard("Encoder")
        self.home_switch = MetricCard("Final de carrera")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.cards = (
            self.reference,
            self.paddle,
            self.hall,
            self.difference,
            self.position,
            self.motor,
            self.encoder,
            self.home_switch,
            self.blower,
        )
        for card in self.cards:
            layout.addWidget(card, 1)
        controller.updated.connect(self.show_update)
        controller.settings_changed.connect(self.show_parts)
        self.show_parts(controller.settings)

    def show_parts(self, settings):
        paddle = settings.pins.paddle_connected
        for card in (self.paddle, self.difference):
            card.setVisible(paddle)
        self.hall.setVisible(settings.pins.hall_connected)
        self.blower.setVisible(settings.blower.connected)
        valve = has_valve(settings)
        self.position.setVisible(valve)
        self.motor.setVisible(valve)
        encoder = has_encoder(settings)
        self.encoder.setVisible(encoder)
        self.home_switch.setVisible(has_home_switch(settings))
        self.home_switch.show_value(EMPTY)

    def show_update(self, update):
        settings = self.controller.settings
        readings = self.controller.live_readings(update)
        calibration = settings.calibration
        units = settings.units
        reference = calibration.for_channel(FlowChannel.REFERENCE)
        paddle = calibration.for_channel(FlowChannel.PADDLE)
        self.reference.show_value(*flow_text(readings.reference_hz, reference, units))
        self.paddle.show_value(*flow_text(readings.paddle_hz, paddle, units))
        self.hall.show_value(*flow_text(readings.hall_hz, None, units))
        self.blower.show_value(_optional(readings.blower_percent, 0), "%")
        self.difference.show_value(_optional(readings.difference_percent, 1), "%")
        self.position.show_value(
            opening_text(self.controller.session.valve_position, settings.valve, update.sample.homing)
        )
        self.motor.show_value(_optional(readings.motor_turns), "vueltas")
        self.encoder.show_value(_optional(readings.encoder_turns), "vueltas")
        self._show_switch(update.sample)

    def _show_switch(self, sample):
        if sample.switch_pressed is None:
            return
        value = "Cerrado" if sample.switch_pressed else "Abierto"
        self.home_switch.show_value(value)
