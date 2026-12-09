import time
from collections import deque
from itertools import islice

import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QDoubleSpinBox, QHBoxLayout, QLabel, QPushButton, QSplitter, QVBoxLayout, QWidget

from needle_valve_instrument.domain.settings import ChartSettings, FlowChannel, has_blower_knob, has_valve
from needle_valve_instrument.domain.valve import opening_percent
from needle_valve_instrument.ui.formatting import flow_unit_name
from needle_valve_instrument.ui.theme import (
    ACCENT,
    BLOWER_COLOR,
    DANGER,
    HALL_COLOR,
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
RATE_LABEL = "pulsos/s"
TAKE_LABELS = {True: "Inicio de la toma", False: "Fin de la toma"}
TAKE_COLORS = {True: ACCENT, False: DANGER}
PAUSE_TEXTS = {False: "Detener gráfica", True: "Seguir midiendo"}
OPENING_TEXTS = {False: "Ver apertura", True: "Ocultar apertura"}
OPENING_TITLES = {False: "Apertura de la válvula", True: "Apertura y soplador"}
AXIS_TEXTS = {False: "Eje Y automático", True: "Eje Y fijo"}
AXIS_LIMIT = 1e6
FLOW_SHARE = 3
OPENING_SHARE = 2
NO_VALUE = float("nan")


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
    plot.getAxis("left").enableAutoSIPrefix(False)
    return plot


def _live_curve(color, name=None):
    curve = pg.PlotDataItem(pen=pg.mkPen(color, width=2), connect="finite", antialias=False, name=name)
    curve.setDownsampling(auto=True, method="peak")
    curve.setClipToView(True)
    return curve


class LiveCharts(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.times = deque(maxlen=HISTORY)
        self.reference = deque(maxlen=HISTORY)
        self.paddle = deque(maxlen=HISTORY)
        self.hall = deque(maxlen=HISTORY)
        self.blower = deque(maxlen=HISTORY)
        self.opening = deque(maxlen=HISTORY)
        self.requested = deque(maxlen=HISTORY)
        self.plotted_state = None
        self.reference_in_flow = False
        self.paddle_in_flow = False
        self.flow_factor = 1.0
        self.setpoint_ml_s = None
        self.clock_offset = None
        self.last_t_ms = None
        self.take_marks = []
        self.curve_on_rate_axis = {}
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
        chart = controller.settings.chart
        self.axis_button = QPushButton(AXIS_TEXTS[chart.y_fixed])
        self.axis_button.setCheckable(True)
        self.axis_button.setChecked(chart.y_fixed)
        self.axis_button.clicked.connect(self._axis_changed)
        self.y_min = self._axis_spin(chart.y_min)
        self.y_max = self._axis_spin(chart.y_max)
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.addWidget(self.axis_button)
        toolbar.addWidget(QLabel("mín"))
        toolbar.addWidget(self.y_min)
        toolbar.addWidget(QLabel("máx"))
        toolbar.addWidget(self.y_max)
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
        self._apply_axis(chart)

    def _axis_spin(self, value):
        spin = QDoubleSpinBox()
        spin.setRange(0, AXIS_LIMIT)
        spin.setDecimals(2)
        spin.setValue(value)
        spin.editingFinished.connect(self._axis_changed)
        return spin

    def _axis_changed(self):
        fixed = self.axis_button.isChecked()
        self.axis_button.setText(AXIS_TEXTS[fixed])
        low, high = self.y_min.value(), self.y_max.value()
        if high <= low:
            high = low + 1
            self.y_max.setValue(high)
        chart = ChartSettings(fixed, low, high)
        self.controller.set_chart(chart)
        self._apply_axis(chart)

    def _apply_axis(self, chart):
        self.y_min.setEnabled(chart.y_fixed)
        self.y_max.setEnabled(chart.y_fixed)
        view = self.flow_plot.getPlotItem().getViewBox()
        if chart.y_fixed:
            view.disableAutoRange(axis=pg.ViewBox.YAxis)
            view.setYRange(chart.y_min, chart.y_max, padding=0)
        else:
            view.enableAutoRange(axis=pg.ViewBox.YAxis)

    def _build_flow_plot(self):
        self.flow_plot = _clock_plot("Caudal")
        self.flow_plot.setLabel("bottom", TIME_LABEL)
        item = self.flow_plot.getPlotItem()
        item.getViewBox().setLimits(yMin=0)
        self.legend = self.flow_plot.addLegend(offset=(10, 10))
        self.rate_view = pg.ViewBox()
        self.rate_view.setLimits(yMin=0)
        item.scene().addItem(self.rate_view)
        rate_axis = item.getAxis("right")
        rate_axis.linkToView(self.rate_view)
        rate_axis.enableAutoSIPrefix(False)
        rate_axis.setLabel(RATE_LABEL)
        self.rate_view.setXLink(item)
        item.getViewBox().sigResized.connect(self._fit_rate_view)
        self.reference_curve = _live_curve(REFERENCE_COLOR, "YF-S401")
        self.paddle_curve = _live_curve(PADDLE_COLOR, "Paletas")
        self.hall_curve = _live_curve(HALL_COLOR, "YF-S201")
        self._place(self.reference_curve, False)
        self._place(self.paddle_curve, False)
        self._place(self.hall_curve, False)
        self.setpoint_line = pg.InfiniteLine(angle=0, pen=pg.mkPen(WARNING, width=1.5, style=Qt.PenStyle.DashLine))
        self.setpoint_line.setVisible(False)
        self.flow_plot.addItem(self.setpoint_line)
        return self.flow_plot

    def _build_opening_plot(self):
        self.opening_plot = _clock_plot(OPENING_TITLES[False])
        self.opening_plot.setLabel("left", "%")
        self.opening_plot.setLabel("bottom", TIME_LABEL)
        self.opening_plot.setYRange(0, 100)
        self.opening_plot.addLegend(offset=(10, 10))
        self.opening_curve = _live_curve(OPENING_COLOR, "Real")
        self.requested_curve = _live_curve(WARNING, "Pedida")
        self.blower_curve = _live_curve(BLOWER_COLOR, "Soplador")
        self.opening_plot.addItem(self.blower_curve)
        self.opening_plot.addItem(self.requested_curve)
        self.opening_plot.addItem(self.opening_curve)
        return self.opening_plot

    def _fit_rate_view(self):
        main = self.flow_plot.getPlotItem().getViewBox()
        self.rate_view.setGeometry(main.sceneBoundingRect())
        self.rate_view.linkedViewChanged(main, self.rate_view.XAxis)

    def _place(self, curve, on_rate_axis):
        current = self.curve_on_rate_axis.get(curve)
        if current == on_rate_axis:
            return
        item = self.flow_plot.getPlotItem()
        if current is True:
            self.rate_view.removeItem(curve)
            self.legend.removeItem(curve)
        elif current is False:
            item.removeItem(curve)
        if on_rate_axis:
            self.rate_view.addItem(curve)
            self.legend.addItem(curve, curve.name())
        else:
            item.addItem(curve)
        self.curve_on_rate_axis[curve] = on_rate_axis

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
        self.reference.append(self._value(readings.reference_ml_s, readings.reference_hz, self.reference_in_flow))
        self.paddle.append(self._value(readings.paddle_ml_s, readings.paddle_hz, self.paddle_in_flow))
        self.hall.append(self._value(readings.hall_ml_s, readings.hall_hz, True))
        blower = readings.blower_percent
        self.blower.append(NO_VALUE if blower is None else blower)
        self.opening.append(self._opening(update.sample.valve_position))
        self.requested.append(self._opening(self.controller.session.requested_position))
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

    def _value(self, flow, rate, in_flow):
        return flow * self.flow_factor if in_flow and flow is not None else rate

    def _opening(self, position):
        if position is None:
            return NO_VALUE
        return opening_percent(position, self.controller.settings.valve)

    def _show_opening_plot(self):
        settings = self.controller.settings
        valve = has_valve(settings)
        blower = has_blower_knob(settings)
        shown = (valve or blower) and self.showing_opening
        self.opening_button.setVisible(valve or blower)
        self.opening_plot.setTitle(OPENING_TITLES[blower])
        self.opening_plot.setVisible(shown)
        self.flow_plot.getAxis("bottom").showLabel(not shown)
        total = sum(self.splitter.sizes())
        if shown and total > 0:
            share = FLOW_SHARE + OPENING_SHARE
            self.splitter.setSizes([total * FLOW_SHARE // share, total * OPENING_SHARE // share])

    def _show_units(self, settings):
        calibration = settings.calibration
        paddle = settings.pins.paddle_connected
        self.reference_in_flow = calibration.for_channel(FlowChannel.REFERENCE) is not None
        self.paddle_in_flow = calibration.for_channel(FlowChannel.PADDLE) is not None
        shown = {self.reference_in_flow, self.paddle_in_flow} if paddle else {self.reference_in_flow}
        if settings.pins.hall_connected:
            shown.add(True)
        mixed = len(shown) > 1
        self._place(self.reference_curve, mixed and not self.reference_in_flow)
        self._place(self.paddle_curve, mixed and not self.paddle_in_flow)
        self._place(self.hall_curve, False)
        self.flow_plot.getPlotItem().showAxis("right", mixed)
        self.flow_plot.setLabel("left", flow_unit_name(settings.units) if True in shown else RATE_LABEL)

    def _settings_changed(self, _settings=None):
        self._show_opening_plot()
        settings = self.controller.settings
        state = (settings.calibration, settings.pins, settings.blower, settings.units, settings.valve)
        if state == self.plotted_state:
            return
        self.plotted_state = state
        for series in (self.times, self.reference, self.paddle, self.hall, self.blower, self.opening, self.requested):
            series.clear()
        self.flow_factor = settings.units.flow_from_ml_s(1.0)
        self._show_units(settings)
        self.show_setpoint(self.setpoint_ml_s)
        paddle = settings.pins.paddle_connected
        hall = settings.pins.hall_connected
        self.paddle_curve.setVisible(paddle)
        self.hall_curve.setVisible(hall)
        self.legend.setVisible(paddle or hall)
        self.blower_curve.setVisible(has_blower_knob(settings))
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
        self.hall_curve.setData(times, _newest(self.hall, points))
        self.blower_curve.setData(times, _newest(self.blower, points))
        self.opening_curve.setData(times, _newest(self.opening, points))
        self.requested_curve.setData(times, _newest(self.requested, points))

    def _drop_old_marks(self, oldest):
        for line in list(self.take_marks):
            if oldest is None or line.value() < oldest:
                self.flow_plot.removeItem(line)
                self.take_marks.remove(line)
