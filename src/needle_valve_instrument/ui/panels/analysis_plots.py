import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from needle_valve_instrument.domain.flow_rate import flow_ml_s
from needle_valve_instrument.domain.settings import FlowChannel
from needle_valve_instrument.ui.formatting import decimal
from needle_valve_instrument.ui.theme import PADDLE_COLOR, REFERENCE_COLOR, TEXT_MUTED
from needle_valve_instrument.ui.widgets import Card

CHANNEL_COLORS = {FlowChannel.REFERENCE: REFERENCE_COLOR, FlowChannel.PADDLE: PADDLE_COLOR}
EMPTY = "—"


def _plot(title, bottom, left):
    plot = pg.PlotWidget(title=title)
    plot.showGrid(x=True, y=True, alpha=0.2)
    plot.setLabel("bottom", bottom)
    plot.setLabel("left", left)
    return plot


def _scatter(plot, color):
    return plot.plot(pen=None, symbol="o", symbolSize=7, symbolBrush=color, symbolPen=None)


def _panel(plot, footer):
    card = Card()
    layout = QVBoxLayout(card)
    layout.setContentsMargins(6, 6, 6, 6)
    layout.setSpacing(4)
    layout.addWidget(plot, 1)
    layout.addLayout(footer)
    return card


def _muted_label():
    label = QLabel("")
    label.setObjectName("muted")
    label.setWordWrap(True)
    return label


class CalibrationPlot(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.plot = _plot("Calibración", "Volumen (mL)", "Pulsos")
        self.points = {channel: _scatter(self.plot, color) for channel, color in CHANNEL_COLORS.items()}
        self.lines = {
            channel: self.plot.plot(pen=pg.mkPen(color, width=1.5)) for channel, color in CHANNEL_COLORS.items()
        }
        self.fit_label = _muted_label()
        self.save_button = QPushButton("Guardar")
        self.save_button.clicked.connect(self._save)
        footer = QHBoxLayout()
        footer.addWidget(self.fit_label, 1)
        footer.addWidget(self.save_button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(_panel(self.plot, footer))
        controller.runs_changed.connect(self.refresh)
        controller.settings_changed.connect(self._settings_changed)
        self.refresh()

    def _settings_changed(self, _settings):
        self.refresh()

    def refresh(self):
        self.fit_label.setText(" · ".join(self._channel_text(channel) for channel in CHANNEL_COLORS))
        for channel in CHANNEL_COLORS:
            self._show_channel(channel)

    def _channel_text(self, channel):
        name = "YF" if channel is FlowChannel.REFERENCE else "Pal."
        fit = self.controller.calibration_fit(channel)
        if fit is None:
            saved = self.controller.settings.calibration.for_channel(channel)
            return f"{name} {EMPTY}" if saved is None else f"{name} {decimal(saved.pulses_per_ml, 2)}"
        return f"{name} {decimal(fit.pulses_per_ml, 2)} ± {decimal(fit.uncertainty, 2)}"

    def _show_channel(self, channel):
        points = self.controller.calibration_points(channel)
        fit = self.controller.calibration_fit(channel)
        self.points[channel].setData([volume for volume, _ in points], [pulses for _, pulses in points])
        if fit is None:
            self.lines[channel].setData([], [])
            return
        maximum = max(volume for volume, _ in points)
        self.lines[channel].setData([0, maximum], [0, fit.pulses_per_ml * maximum])

    def _save(self):
        for channel in CHANNEL_COLORS:
            self.controller.save_calibration(channel)


class ComparisonPlot(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.plot = _plot("Paletas frente al YF-S401", "YF-S401", "Paletas")
        self.identity = self.plot.plot(pen=pg.mkPen(TEXT_MUTED, width=1.5, style=Qt.PenStyle.DashLine))
        self.points = _scatter(self.plot, PADDLE_COLOR)
        self.summary = _muted_label()
        footer = QHBoxLayout()
        footer.addWidget(self.summary, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(_panel(self.plot, footer))
        controller.runs_changed.connect(self.refresh)
        controller.settings_changed.connect(self._settings_changed)
        self.refresh()

    def _settings_changed(self, _settings):
        self.refresh()

    def refresh(self):
        comparison = self.controller.sensor_comparison()
        references = [point.reference for point in comparison.points]
        paddles = [point.paddle for point in comparison.points]
        self.points.setData(references, paddles)
        limit = max([*references, *paddles], default=0.0)
        slope = 1.0 if comparison.in_flow_units else (comparison.slope or 0.0)
        self.identity.setData([0, limit], [0, slope * limit])
        self.summary.setText(self._summary_text(comparison))

    def _summary_text(self, comparison):
        slope = EMPTY if comparison.slope is None else decimal(comparison.slope, 3)
        correlation = EMPTY if comparison.correlation is None else decimal(comparison.correlation, 4)
        difference = comparison.mean_difference_percent
        spread = "" if difference is None else f" · dif. {decimal(difference, 1)} %"
        return f"Pendiente {slope} · r {correlation}{spread}"


class ValveCurvePlot(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.plot = _plot("Curva de la válvula", "Posición", "Caudal")
        self.curves = {channel: self._curve(color) for channel, color in CHANNEL_COLORS.items()}
        self.error_bars = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(_panel(self.plot, QHBoxLayout()))
        controller.runs_changed.connect(self.refresh)
        controller.settings_changed.connect(self._settings_changed)
        self.refresh()

    def _curve(self, color):
        return self.plot.plot(pen=pg.mkPen(color, width=2), symbol="o", symbolSize=6, symbolBrush=color, symbolPen=None)

    def _settings_changed(self, _settings):
        self.refresh()

    def refresh(self):
        calibration = self.controller.settings.calibration
        calibrated = all(calibration.for_channel(channel) for channel in CHANNEL_COLORS)
        self.plot.setLabel("left", "Caudal (mL/s)" if calibrated else "Caudal (pulsos/s)")
        for channel in CHANNEL_COLORS:
            self._show_channel(channel, calibration.for_channel(channel) if calibrated else None)

    def _show_channel(self, channel, calibration):
        points = self.controller.valve_curve(channel)
        scale = 1 / calibration.pulses_per_ml if calibration is not None else 1.0
        positions = [point.position for point in points]
        flows = [self._flow(point.mean_rate_hz, calibration) for point in points]
        self.curves[channel].setData(positions, flows)
        self._show_error_bars(channel, positions, flows, [2 * point.deviation_hz * scale for point in points])

    def _show_error_bars(self, channel, positions, flows, heights):
        previous = self.error_bars.pop(channel, None)
        if previous is not None:
            self.plot.removeItem(previous)
        if not positions:
            return
        bars = pg.ErrorBarItem(
            x=np.array(positions),
            y=np.array(flows),
            height=np.array(heights),
            beam=0.15,
            pen=pg.mkPen(CHANNEL_COLORS[channel]),
        )
        self.plot.addItem(bars)
        self.error_bars[channel] = bars

    def _flow(self, rate_hz, calibration):
        flow = flow_ml_s(rate_hz, calibration)
        return rate_hz if flow is None else flow
