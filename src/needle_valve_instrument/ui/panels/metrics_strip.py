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
        self.difference = MetricCard("Diferencia")
        self.beam = MetricCard("Receptor")
        self.threshold = MetricCard("Umbral")
        self.position = MetricCard("Apertura")
        self.motor = MetricCard("Motor")
        self.encoder = MetricCard("Encoder")
        self.lost = MetricCard("Desfase")
        self.home_switch = MetricCard("Final de carrera")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.cards = (
            self.reference,
            self.paddle,
            self.difference,
            self.beam,
            self.threshold,
            self.position,
            self.motor,
            self.encoder,
            self.lost,
            self.home_switch,
        )
        for card in self.cards:
            layout.addWidget(card, 1)
        layout.addStretch(0)
        controller.updated.connect(self.show_update)
        controller.settings_changed.connect(self.show_parts)
        self.show_parts(controller.settings)

    def show_parts(self, settings):
        paddle = settings.pins.paddle_connected
        for card in (self.paddle, self.difference, self.beam, self.threshold):
            card.setVisible(paddle)
        valve = has_valve(settings)
        self.position.setVisible(valve)
        self.motor.setVisible(valve)
        encoder = has_encoder(settings)
        self.encoder.setVisible(encoder)
        self.lost.setVisible(encoder)
        self.home_switch.setVisible(has_home_switch(settings))
        self.home_switch.show_value(EMPTY)
        hidden = sum(1 for card in self.cards if card.isHidden())
        self.layout().setStretch(len(self.cards), hidden)

    def show_update(self, update):
        settings = self.controller.settings
        readings = self.controller.live_readings(update)
        calibration = settings.calibration
        units = settings.units
        reference = calibration.for_channel(FlowChannel.REFERENCE)
        paddle = calibration.for_channel(FlowChannel.PADDLE)
        self.reference.show_value(*flow_text(readings.reference_hz, reference, units))
        self.paddle.show_value(*flow_text(readings.paddle_hz, paddle, units))
        self.difference.show_value(_optional(readings.difference_percent, 1), "%")
        self.beam.show_value(str(update.sample.beam), f"A{settings.pins.beam_channel}")
        self.threshold.show_value(str(update.sample.threshold), f"A{settings.pins.threshold_channel}")
        self.position.show_value(
            opening_text(self.controller.session.valve_position, settings.valve, update.sample.homing)
        )
        self.motor.show_value(_optional(readings.motor_turns), "vueltas")
        self.encoder.show_value(_optional(readings.encoder_turns), "vueltas")
        self.lost.show_value(_optional(readings.lost_turns), "vueltas")
        self._show_switch(update.sample)

    def _show_switch(self, sample):
        if sample.switch_pressed is None:
            return
        value = "Cerrado" if sample.switch_pressed else "Abierto"
        self.home_switch.show_value(value)
