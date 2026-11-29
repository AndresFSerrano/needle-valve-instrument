from functools import partial

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QGridLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
)

from needle_valve_instrument.domain.flow_control import ControlMode
from needle_valve_instrument.domain.valve import opening_percent
from needle_valve_instrument.ui.formatting import opening_text, start_opening_text
from needle_valve_instrument.ui.widgets import Card, section_title

SLIDER_STEPS = 1000
JOG_PERCENT = 1.0


class MotorPanel(Card):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.manual_widgets = []
        self.following_valve = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        layout.addWidget(section_title("Motor y válvula"))
        self.position_value = QLabel("0 %")
        self.position_value.setObjectName("heroValue")
        layout.addWidget(self.position_value)
        self.start_value = QLabel()
        self.start_value.setObjectName("muted")
        self.start_value.setVisible(False)
        layout.addWidget(self.start_value)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, SLIDER_STEPS)
        self.slider.valueChanged.connect(self._slider_changed)
        self.slider.sliderReleased.connect(self._slider_released)
        self.manual_widgets.append(self.slider)
        layout.addWidget(self.slider)
        grid = QGridLayout()
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(6)
        self._build_opening_row(grid, 0)
        self._build_jog_row(grid, 1)
        self._build_zero_row(grid, 2)
        layout.addLayout(grid)
        stop_button = QPushButton("Detener")
        stop_button.clicked.connect(self._stop)
        layout.addWidget(stop_button)
        controller.updated.connect(self.show_update)
        controller.settings_changed.connect(self.show_settings)
        controller.state_changed.connect(self.show_connection)
        controller.mode_changed.connect(self.show_control_mode)
        self.show_settings(controller.settings)
        self.show_control_mode(controller.mode)

    def _label(self, text):
        label = QLabel(text)
        label.setObjectName("muted")
        self.manual_widgets.append(label)
        return label

    def _button(self, text, handler):
        button = QPushButton(text)
        button.clicked.connect(handler)
        self.manual_widgets.append(button)
        return button

    def _build_opening_row(self, grid, row):
        self.opening = QDoubleSpinBox()
        self.opening.setRange(0, 100)
        self.opening.setDecimals(1)
        self.opening.setSuffix(" %")
        self.opening.valueChanged.connect(self._opening_changed)
        self.opening.editingFinished.connect(self._go)
        self.manual_widgets.append(self.opening)
        grid.addWidget(self._label("Apertura"), row, 0)
        grid.addWidget(self.opening, row, 1)
        grid.addWidget(self._button("Ir", self._go), row, 2)

    def _build_jog_row(self, grid, row):
        grid.addWidget(self._label("Mover"), row, 0)
        grid.addWidget(self._button("◀ Cerrar", partial(self._jog, False)), row, 1)
        grid.addWidget(self._button("Abrir ▶", partial(self._jog, True)), row, 2)

    def _build_zero_row(self, grid, row):
        grid.addWidget(self._label("Cero"), row, 0)
        grid.addWidget(self._button("Fijar aquí", self._set_zero), row, 1, 1, 2)

    def _set_zero(self):
        self.controller.zero_position()
        self._sync_setpoint_to_valve()

    def show_settings(self, _settings):
        self._sync_setpoint_to_valve()

    def show_connection(self, _state):
        self._sync_setpoint_to_valve()
        self.following_valve = True

    def show_control_mode(self, mode):
        manual = mode is ControlMode.MANUAL
        for widget in self.manual_widgets:
            widget.setEnabled(manual)
            widget.setVisible(manual)

    def show_update(self, update):
        self._show_position(self.controller.session.valve_position, update.sample.homing)
        self._show_start_opening(self.controller.session.start_opening.position)
        if self.following_valve and not update.sample.valve_moving:
            self.following_valve = False
            self._sync_setpoint_to_valve()

    def _stop(self):
        self.controller.stop_motion()
        self.following_valve = True

    def _sync_setpoint_to_valve(self):
        position = self.controller.session.valve_position
        self._show_position(position)
        self._show_setpoint(opening_percent(position, self.controller.settings.valve))

    def _show_position(self, position, homing=None):
        self.position_value.setText(opening_text(position, self.controller.settings.valve, homing))

    def _show_start_opening(self, position):
        self.start_value.setVisible(position is not None)
        if position is not None:
            self.start_value.setText(start_opening_text(position, self.controller.settings.valve))

    def _show_setpoint(self, percent):
        self.opening.blockSignals(True)
        self.opening.setValue(percent)
        self.opening.blockSignals(False)
        self._move_slider(percent)

    def _move_slider(self, percent):
        self.slider.blockSignals(True)
        self.slider.setValue(round(percent * SLIDER_STEPS / 100))
        self.slider.blockSignals(False)

    def _command_percent(self, percent):
        valve = self.controller.settings.valve
        target = self.controller.set_position(percent * valve.positions / 100)
        self._show_setpoint(opening_percent(target, valve))

    def _go(self):
        self._command_percent(self.opening.value())

    def _opening_changed(self, percent):
        self._move_slider(percent)

    def _slider_changed(self, value):
        percent = value * 100 / SLIDER_STEPS
        if self.slider.isSliderDown():
            self.opening.blockSignals(True)
            self.opening.setValue(percent)
            self.opening.blockSignals(False)
            return
        self._command_percent(percent)

    def _slider_released(self):
        self._command_percent(self.slider.value() * 100 / SLIDER_STEPS)

    def _jog(self, opening, _checked=False):
        current = self.opening.value()
        self._command_percent(current + JOG_PERCENT if opening else current - JOG_PERCENT)
