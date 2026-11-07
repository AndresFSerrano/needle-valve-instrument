from collections import deque

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter, QVBoxLayout, QWidget

from needle_valve_instrument.domain.settings import FlowChannel
from needle_valve_instrument.ui.theme import BEAM_COLOR, PADDLE_COLOR, REFERENCE_COLOR, THRESHOLD_COLOR, WARNING

HISTORY = 600


class LiveCharts(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.times = deque(maxlen=HISTORY)
        self.reference = deque(maxlen=HISTORY)
        self.paddle = deque(maxlen=HISTORY)
        self.beam = deque(maxlen=HISTORY)
        self.threshold = deque(maxlen=HISTORY)
        self.plotted_calibration = None
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(self._build_flow_plot())
        splitter.addWidget(self._build_signal_plot())
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(splitter)
        controller.updated.connect(self.show_update)
        controller.settings_changed.connect(self._settings_changed)
        controller.setpoint_changed.connect(self.show_setpoint)
        self._settings_changed()

    def _build_flow_plot(self):
        self.flow_plot = pg.PlotWidget(title="Caudal")
        self.flow_plot.showGrid(x=True, y=True, alpha=0.2)
        self.flow_plot.addLegend(offset=(10, 10))
        self.reference_curve = self.flow_plot.plot(pen=pg.mkPen(REFERENCE_COLOR, width=2), name="YF-S401")
        self.paddle_curve = self.flow_plot.plot(pen=pg.mkPen(PADDLE_COLOR, width=2), name="Paletas")
        self.setpoint_line = pg.InfiniteLine(angle=0, pen=pg.mkPen(WARNING, width=1.5, style=Qt.PenStyle.DashLine))
        self.setpoint_line.setVisible(False)
        self.flow_plot.addItem(self.setpoint_line)
        return self.flow_plot

    def _build_signal_plot(self):
        self.signal_plot = pg.PlotWidget(title="Receptor y umbral")
        self.signal_plot.showGrid(x=True, y=True, alpha=0.2)
        self.signal_plot.setLabel("bottom", "Tiempo", "s")
        self.signal_plot.setYRange(0, 1023)
        self.beam_curve = self.signal_plot.plot(pen=pg.mkPen(BEAM_COLOR, width=2))
        self.threshold_curve = self.signal_plot.plot(pen=pg.mkPen(THRESHOLD_COLOR, width=2))
        return self.signal_plot

    def show_setpoint(self, value):
        self.setpoint_line.setVisible(value is not None)
        if value is not None:
            self.setpoint_line.setValue(value)

    def show_update(self, update):
        readings = self.controller.live_readings(update)
        both_calibrated = readings.reference_ml_s is not None and readings.paddle_ml_s is not None
        self.times.append(update.sample.t_ms / 1000)
        self.reference.append(readings.reference_ml_s if both_calibrated else readings.reference_hz)
        self.paddle.append(readings.paddle_ml_s if both_calibrated else readings.paddle_hz)
        self.beam.append(update.sample.beam)
        self.threshold.append(update.sample.threshold)
        self._redraw()

    def _settings_changed(self, _settings=None):
        calibration = self.controller.settings.calibration
        if calibration == self.plotted_calibration:
            return
        self.plotted_calibration = calibration
        for series in (self.times, self.reference, self.paddle, self.beam, self.threshold):
            series.clear()
        calibrated = all(calibration.for_channel(channel) for channel in FlowChannel)
        self.flow_plot.setLabel("left", "mL/s" if calibrated else "pulsos/s")
        self._redraw()

    def _redraw(self):
        times = list(self.times)
        self.reference_curve.setData(times, list(self.reference))
        self.paddle_curve.setData(times, list(self.paddle))
        self.beam_curve.setData(times, list(self.beam))
        self.threshold_curve.setData(times, list(self.threshold))
