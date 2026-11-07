from functools import partial

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
)

from needle_valve_instrument.domain.settings import ActuatorKind
from needle_valve_instrument.domain.valve import opening_percent, turns_at, turns_per_minute
from needle_valve_instrument.ui.formatting import decimal
from needle_valve_instrument.ui.widgets import Card, section_title

STEP_JOGS = ((-100, "−100"), (-10, "−10"), (-1, "−1"), (1, "+1"), (10, "+10"), (100, "+100"))
TURN_JOGS = ((-1.0, "−1 vuelta"), (-0.25, "−¼"), (0.25, "+¼"), (1.0, "+1 vuelta"))
DRIVER_NAMES = {
    ActuatorKind.MANUAL: "A mano",
    ActuatorKind.STEP_DIR: "Motor · STEP/DIR",
    ActuatorKind.FOUR_PHASE: "Motor · 4 fases",
}


class MotorPanel(Card):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        layout.addWidget(section_title("Motor y válvula"))
        self.position_value = QLabel("0,0")
        self.position_value.setObjectName("heroValue")
        self.position_detail = QLabel("")
        self.position_detail.setObjectName("muted")
        self.mode_label = QLabel("")
        self.mode_label.setObjectName("muted")
        layout.addWidget(self.position_value)
        layout.addWidget(self.position_detail)
        layout.addWidget(self.mode_label)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.valueChanged.connect(self._slider_moved)
        layout.addWidget(self.slider)
        layout.addLayout(self._build_position_row())
        layout.addLayout(self._build_sweep_row())
        layout.addWidget(self._section_label("Pasos"))
        layout.addLayout(self._build_jog_grid(STEP_JOGS, controller.jog_steps, 3))
        layout.addWidget(self._section_label("Vueltas"))
        layout.addLayout(self._build_jog_grid(TURN_JOGS, controller.jog_turns, 4))
        layout.addLayout(self._build_action_row())
        layout.addLayout(self._build_speed_row())
        controller.updated.connect(self.show_update)
        controller.settings_changed.connect(self.show_settings)
        controller.state_changed.connect(self.show_mode)
        controller.sweep_changed.connect(self.show_sweep)
        self.show_settings(controller.settings)

    def _section_label(self, text):
        label = QLabel(text)
        label.setObjectName("muted")
        return label

    def _build_position_row(self):
        row = QHBoxLayout()
        self.position_input = QDoubleSpinBox()
        self.position_input.setDecimals(1)
        self.position_input.valueChanged.connect(self._input_changed)
        row.addWidget(self._button("−", self._previous))
        row.addWidget(self.position_input, 1)
        row.addWidget(self._button("+", self._next))
        return row

    def _build_sweep_row(self):
        row = QHBoxLayout()
        self.dwell = QDoubleSpinBox()
        self.dwell.setRange(0.5, 600)
        self.dwell.setDecimals(1)
        self.dwell.setSuffix(" s")
        self.dwell.valueChanged.connect(self._dwell_changed)
        self.sweep_button = QPushButton("Iniciar barrido")
        self.sweep_button.setCheckable(True)
        self.sweep_button.clicked.connect(self.controller.toggle_sweep)
        row.addWidget(self.sweep_button, 1)
        row.addWidget(self.dwell)
        return row

    def _build_jog_grid(self, jogs, handler, columns):
        grid = QGridLayout()
        grid.setSpacing(4)
        for index, (amount, text) in enumerate(jogs):
            button = self._button(text, partial(self._jog, handler, amount))
            grid.addWidget(button, index // columns, index % columns)
        return grid

    def _build_action_row(self):
        row = QHBoxLayout()
        row.addWidget(self._button("Fijar cero", self._zero))
        row.addWidget(self._button("Detener", self.controller.stop_motion))
        return row

    def _build_speed_row(self):
        row = QHBoxLayout()
        self.interval = QSpinBox()
        self.interval.setRange(50, 100000)
        self.interval.setSuffix(" µs")
        self.speed_label = QLabel("")
        self.speed_label.setObjectName("muted")
        row.addWidget(self.interval, 1)
        row.addWidget(self._button("Aplicar", self._apply_speed))
        row.addWidget(self.speed_label)
        return row

    def _button(self, text, handler):
        button = QPushButton(text)
        button.clicked.connect(handler)
        return button

    def _jog(self, handler, amount, _checked=False):
        handler(amount)

    def show_settings(self, settings):
        valve = settings.valve
        for widget in (self.slider, self.position_input, self.dwell, self.interval):
            widget.blockSignals(True)
        self.slider.setRange(0, valve.positions)
        self.position_input.setRange(0, valve.positions)
        self.dwell.setValue(valve.sweep_dwell_s)
        self.interval.setValue(valve.motor.step_interval_us)
        for widget in (self.slider, self.position_input, self.dwell, self.interval):
            widget.blockSignals(False)
        self.speed_label.setText(f"{decimal(turns_per_minute(valve), 1)} rpm")
        self.show_mode()
        self._show_position(self.controller.session.valve_position)

    def show_mode(self, _state=None):
        self.mode_label.setText(DRIVER_NAMES[self.controller.settings.valve.actuator])

    def show_update(self, _update):
        self._show_position(self.controller.session.valve_position)

    def show_sweep(self, active):
        self.sweep_button.setChecked(active)
        self.sweep_button.setText("Detener barrido" if active else "Iniciar barrido")

    def _show_position(self, position):
        valve = self.controller.settings.valve
        self.position_value.setText(decimal(position, 1))
        turns = decimal(turns_at(position, valve), 2)
        self.position_detail.setText(f"{decimal(opening_percent(position, valve), 0)} % · {turns} vueltas")
        if not self.position_input.hasFocus():
            self.position_input.blockSignals(True)
            self.position_input.setValue(position)
            self.position_input.blockSignals(False)
        self.slider.blockSignals(True)
        self.slider.setValue(round(position))
        self.slider.blockSignals(False)

    def _command(self, position):
        self._show_position(self.controller.set_position(position))

    def _slider_moved(self, value):
        self._command(float(value))

    def _input_changed(self, value):
        self._command(value)

    def _previous(self):
        self._command(self.controller.session.valve_position - 1)

    def _next(self):
        self._command(self.controller.session.valve_position + 1)

    def _zero(self):
        self.controller.zero_position()
        self._show_position(0.0)

    def _dwell_changed(self, value):
        self.controller.set_sweep_dwell(value)

    def _apply_speed(self):
        self.controller.set_step_interval(self.interval.value())
