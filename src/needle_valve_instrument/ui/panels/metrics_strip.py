from PySide6.QtWidgets import QHBoxLayout, QWidget

from needle_valve_instrument.domain.settings import FlowChannel
from needle_valve_instrument.ui.formatting import decimal, flow_text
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
        self.position = MetricCard("Posición")
        self.motor = MetricCard("Motor")
        self.encoder = MetricCard("Encoder")
        self.lost = MetricCard("Desfase")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        cards = (
            self.reference,
            self.paddle,
            self.difference,
            self.beam,
            self.threshold,
            self.position,
            self.motor,
            self.encoder,
            self.lost,
        )
        for card in cards:
            layout.addWidget(card)
        controller.updated.connect(self.show_update)

    def show_update(self, update):
        settings = self.controller.settings
        readings = self.controller.live_readings(update)
        calibration = settings.calibration
        self.reference.show_value(*flow_text(readings.reference_hz, calibration.for_channel(FlowChannel.REFERENCE)))
        self.paddle.show_value(*flow_text(readings.paddle_hz, calibration.for_channel(FlowChannel.PADDLE)))
        self.difference.show_value(_optional(readings.difference_percent, 1), "%")
        self.beam.show_value(str(update.sample.beam), f"A{settings.pins.beam_channel}")
        self.threshold.show_value(str(update.sample.threshold), f"A{settings.pins.threshold_channel}")
        self.position.show_value(decimal(self.controller.session.valve_position, 1), f"de {settings.valve.positions}")
        self.motor.show_value(_optional(readings.motor_turns), "vueltas")
        self.encoder.show_value(_optional(readings.encoder_turns), "vueltas")
        self.lost.show_value(_optional(readings.lost_turns), "vueltas")
