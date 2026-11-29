import time
from collections import deque
from itertools import islice

import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QSplitter, QVBoxLayout, QWidget

from needle_valve_instrument.domain.settings import flow_channels, has_valve
from needle_valve_instrument.domain.valve import opening_percent
from needle_valve_instrument.ui.formatting import flow_unit_name
from needle_valve_instrument.ui.theme import (
    ACCENT,
    DANGER,
    OPENING_COLOR,
    PADDLE_COLOR,
    REFERENCE_COLOR,
    WARNING,
)

SAMPLES_PER_S = 100
HISTORY = 3600 * SAMPLES_PER_S
LIVE_WINDOW_S = 60
LIVE_POINTS = int(LIVE_WINDOW_S * SAMPLES_PER_S * 1.2)
REDRAW_MS = 200
TIME_LABEL = "Hora"
TAKE_LABELS = {True: "Inicio de la toma", False: "Fin de la toma"}
TAKE_COLORS = {True: ACCENT, False: DANGER}
PAUSE_TEXTS = {False: "Detener gráfica", True: "Seguir midiendo"}
OPENING_TEXTS = {False: "Ver apertura", True: "Ocultar apertura"}
FLOW_SHARE = 3
OPENING_SHARE = 2
NO_OPENING = float("nan")


def _newest(series, points):
    if points >= len(series):
        return list(series)
    newest = list(islice(reversed(series), points))
    newest.reverse()
    return newest


def _clock_plot(title):
    plot = pg.PlotWidget(title=title, axisItems={"bottom": pg.DateAxisItem()})
    plot.showGrid(x=True, y=True, alpha=0.2)
    plot.setDownsampling(auto=True, mode="peak")
    plot.setClipToView(True)
    plot.getViewBox().setAutoVisible(y=True)
    return plot


def _live_curve(plot, color, **options):
    return plot.plot(pen=pg.mkPen(color, width=2), connect="finite", antialias=False, **options)


class LiveCharts(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.times = deque(maxlen=HISTORY)
        self.reference = deque(maxlen=HISTORY)
        self.paddle = deque(maxlen=HISTORY)
        self.opening = deque(maxlen=HISTORY)
        self.plotted_state = None
        self.in_flow_units = False
        self.flow_factor = 1.0
        self.setpoint_ml_s = None
        self.clock_offset = None
        self.last_t_ms = None
        self.take_marks = []
        self.paused = False
        self.showing_opening = False
        self.dirty = False
        self.redraw_timer = QTimer(self)
        self.redraw_timer.setInterval(REDRAW_MS)
        self.redraw_timer.timeout.connect(self._redraw_if_dirty)
        self.redraw_timer.start()
        self.opening_button = QPushButton(OPENING_TEXTS[False])
        self.opening_button.clicked.connect(self.toggle_opening)
        self.pause_button = QPushButton(PAUSE_TEXTS[False])
        self.pause_button.setCheckable(True)
        self.pause_button.clicked.connect(self.set_paused)
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.addStretch(1)
        toolbar.addWidget(self.opening_button)
        toolbar.addWidget(self.pause_button)
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(self._build_flow_plot())
        self.splitter.addWidget(self._build_opening_plot())
        self.splitter.setStretchFactor(0, FLOW_SHARE)
        self.splitter.setStretchFactor(1, OPENING_SHARE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addLayout(toolbar)
        layout.addWidget(self.splitter, 1)
        self.opening_plot.setXLink(self.flow_plot)
        controller.updated.connect(self.show_update)
        controller.settings_changed.connect(self._settings_changed)
        controller.setpoint_changed.connect(self.show_setpoint)
        controller.recording_changed.connect(self.mark_take)
        self._settings_changed()

    def _build_flow_plot(self):
        self.flow_plot = _clock_plot("Caudal")
        self.flow_plot.setLabel("bottom", TIME_LABEL)
        self.legend = self.flow_plot.addLegend(offset=(10, 10))
        self.reference_curve = _live_curve(self.flow_plot, REFERENCE_COLOR, name="YF-S401")
        self.paddle_curve = _live_curve(self.flow_plot, PADDLE_COLOR, name="Paletas")
        self.setpoint_line = pg.InfiniteLine(angle=0, pen=pg.mkPen(WARNING, width=1.5, style=Qt.PenStyle.DashLine))
        self.setpoint_line.setVisible(False)
        self.flow_plot.addItem(self.setpoint_line)
        return self.flow_plot

    def _build_opening_plot(self):
        self.opening_plot = _clock_plot("Apertura de la válvula")
        self.opening_plot.setLabel("left", "%")
        self.opening_plot.setLabel("bottom", TIME_LABEL)
        self.opening_plot.setYRange(0, 100)
        self.opening_curve = _live_curve(self.opening_plot, OPENING_COLOR)
        return self.opening_plot

    def show_setpoint(self, value):
        self.setpoint_ml_s = value
        self.setpoint_line.setVisible(value is not None)
        if value is not None:
            self.setpoint_line.setValue(value * self.flow_factor)

    def set_paused(self, paused):
        self.paused = paused
        self.pause_button.setChecked(paused)
        self.pause_button.setText(PAUSE_TEXTS[paused])
        self._redraw()
        if paused and self.times:
            self.flow_plot.setXRange(self.times[0], self.times[-1], padding=0.02)

    def toggle_opening(self):
        self.showing_opening = not self.showing_opening
        self.opening_button.setText(OPENING_TEXTS[self.showing_opening])
        self._show_opening_plot()

    def show_update(self, update):
        readings = self.controller.live_readings(update)
        self.times.append(self._clock_time(update.sample.t_ms))
        self.reference.append(self._value(readings.reference_ml_s, readings.reference_hz))
        self.paddle.append(self._value(readings.paddle_ml_s, readings.paddle_hz))
        self.opening.append(self._opening(update.sample.valve_position))
        self.dirty = True

    def _redraw_if_dirty(self):
        if self.dirty:
            self._redraw()

    def _clock_time(self, t_ms):
        if self.clock_offset is None or t_ms < self.last_t_ms:
            self.clock_offset = time.time() - t_ms / 1000
        self.last_t_ms = t_ms
        return self.clock_offset + t_ms / 1000

    def mark_take(self, recording):
        moment = self.times[-1] if self.times else time.time()
        pen = pg.mkPen(TAKE_COLORS[recording], width=1.5, style=Qt.PenStyle.DashLine)
        label_options = {"position": 0.92, "color": TAKE_COLORS[recording], "movable": False}
        line = pg.InfiniteLine(pos=moment, angle=90, pen=pen, label=TAKE_LABELS[recording], labelOpts=label_options)
        self.flow_plot.addItem(line)
        self.take_marks.append(line)

    def _value(self, flow, rate):
        return flow * self.flow_factor if self.in_flow_units and flow is not None else rate

    def _opening(self, position):
        if position is None:
            return NO_OPENING
        return opening_percent(position, self.controller.settings.valve)

    def _show_opening_plot(self):
        valve = has_valve(self.controller.settings)
        shown = valve and self.showing_opening
        self.opening_button.setVisible(valve)
        self.opening_plot.setVisible(shown)
        self.flow_plot.getAxis("bottom").showLabel(not shown)
        total = sum(self.splitter.sizes())
        if shown and total > 0:
            share = FLOW_SHARE + OPENING_SHARE
            self.splitter.setSizes([total * FLOW_SHARE // share, total * OPENING_SHARE // share])

    def _settings_changed(self, _settings=None):
        self._show_opening_plot()
        settings = self.controller.settings
        channels = flow_channels(settings)
        state = (settings.calibration, channels, settings.units, settings.valve)
        if state == self.plotted_state:
            return
        self.plotted_state = state
        for series in (self.times, self.reference, self.paddle, self.opening):
            series.clear()
        self.in_flow_units = all(settings.calibration.for_channel(channel) for channel in channels)
        self.flow_factor = settings.units.flow_from_ml_s(1.0)
        self.flow_plot.setLabel("left", flow_unit_name(settings.units) if self.in_flow_units else "pulsos/s")
        self.show_setpoint(self.setpoint_ml_s)
        paddle = settings.pins.paddle_connected
        self.paddle_curve.setVisible(paddle)
        self.legend.setVisible(paddle)
        self._redraw()

    def _redraw(self):
        self.dirty = False
        self._drop_old_marks(self.times[0] if self.times else None)
        points = len(self.times) if self.paused else LIVE_POINTS
        times = _newest(self.times, points)
        if times and not self.paused:
            self.flow_plot.setXRange(times[-1] - LIVE_WINDOW_S, times[-1], padding=0)
        self.reference_curve.setData(times, _newest(self.reference, points))
        self.paddle_curve.setData(times, _newest(self.paddle, points))
        self.opening_curve.setData(times, _newest(self.opening, points))

    def _drop_old_marks(self, oldest):
        for line in list(self.take_marks):
            if oldest is None or line.value() < oldest:
                self.flow_plot.removeItem(line)
                self.take_marks.remove(line)
