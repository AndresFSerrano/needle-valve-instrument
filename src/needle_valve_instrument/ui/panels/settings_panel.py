from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from needle_valve_instrument.domain.exceptions import InvalidSettingsError
from needle_valve_instrument.domain.settings import (
    BOARD_PROFILES,
    SIMULATOR_PORT,
    ActuatorKind,
    BlowerSettings,
    BoardSettings,
    ControlMethod,
    EncoderKind,
    EncoderSettings,
    FlowChannel,
    FrontPanelSettings,
    MeasurementSettings,
    MotorSettings,
    PinSettings,
    StorageSettings,
    ValveSettings,
    board_profile,
)
from needle_valve_instrument.domain.units import UnitSettings
from needle_valve_instrument.ui.formatting import TIME_UNIT_NAMES, VOLUME_UNIT_NAMES
from needle_valve_instrument.ui.widgets import ChannelSelector, PinSpinBox, scroll_wheel_past_inputs

ACTUATOR_NAMES = {
    ActuatorKind.FOUR_PHASE: "Motor de paso · 4 fases",
    ActuatorKind.STEP_DIR: "Motor de paso · STEP/DIR",
}
ACTUATOR_TIPS = {
    ActuatorKind.STEP_DIR: "A4988, DRV8825",
    ActuatorKind.FOUR_PHASE: "ULN2003, 28BYJ-48",
}
CONTROL_METHOD_NAMES = {
    ControlMethod.SEARCH: "Búsqueda",
    ControlMethod.PID: "PID",
}
ENCODER_NAMES = {
    EncoderKind.SINGLE_CHANNEL: "Un canal",
    EncoderKind.QUADRATURE: "Cuadratura A/B",
}
ENCODER_PIN_LABELS = {
    EncoderKind.SINGLE_CHANNEL: ("Pin", ""),
    EncoderKind.QUADRATURE: ("Pin A", "Pin B"),
}
PIN_LABELS = {
    ActuatorKind.STEP_DIR: ("STEP", "DIR", "ENABLE", ""),
    ActuatorKind.FOUR_PHASE: ("IN1", "IN2", "IN3", "IN4"),
}
COMBO_CONTENT_LENGTH = 16
SAVED_TEXT = "Guardado"
PANEL_WIDTH = 410


def _int_spin(minimum, maximum):
    spin = QSpinBox()
    spin.setRange(minimum, maximum)
    return spin


def _float_spin(minimum, maximum, decimals, suffix):
    spin = QDoubleSpinBox()
    spin.setRange(minimum, maximum)
    spin.setDecimals(decimals)
    spin.setSuffix(suffix)
    return spin


def _compact_combo():
    combo = QComboBox()
    combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(COMBO_CONTENT_LENGTH)
    return combo


class SettingsPanel(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.setFixedWidth(PANEL_WIDTH)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)
        layout.addWidget(self._build_board_group())
        layout.addWidget(self._build_parts_group())
        layout.addWidget(self._build_sensor_group())
        self.front_group = self._build_front_group()
        layout.addWidget(self.front_group)
        self.valve_group = self._build_valve_group()
        layout.addWidget(self.valve_group)
        self.encoder_group = self._build_encoder_group()
        layout.addWidget(self.encoder_group)
        layout.addWidget(self._build_measurement_group())
        self.control_group = self._build_control_group()
        layout.addWidget(self.control_group)
        layout.addWidget(self._build_units_group())
        layout.addWidget(self._build_storage_group())
        layout.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        scroll_wheel_past_inputs(content, scroll.verticalScrollBar())
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 10)
        root.setSpacing(8)
        root.addWidget(scroll, 1)
        root.addLayout(self._build_actions())
        controller.settings_changed.connect(self.show_settings)
        self.show_settings(controller.settings)

    def _build_board_group(self):
        group = QGroupBox("Placa")
        form = QFormLayout(group)
        self.board = _compact_combo()
        for profile in BOARD_PROFILES:
            self.board.addItem(profile.name, profile.fqbn)
        self.port = _compact_combo()
        self.port.setEditable(True)
        refresh_button = QPushButton("Buscar")
        refresh_button.clicked.connect(self.refresh_ports)
        port_row = QHBoxLayout()
        port_row.addWidget(self.port, 1)
        port_row.addWidget(refresh_button)
        self.baud = _int_spin(1200, 2000000)
        form.addRow("Modelo", self.board)
        form.addRow("Puerto", port_row)
        form.addRow("Velocidad", self.baud)
        return group

    def _build_parts_group(self):
        group = QGroupBox("Partes conectadas")
        column = QVBoxLayout(group)
        reference = QCheckBox("YF-S401")
        reference.setChecked(True)
        reference.setEnabled(False)
        self.paddle_connected = QCheckBox("Sensor de paletas")
        self.hall_connected = QCheckBox("YF-S201")
        self.valve_connected = QCheckBox("Motor y válvula")
        self.encoder_connected = QCheckBox("Encoder")
        self.valve_knob_connected = QCheckBox("Potenciómetro de la válvula")
        self.blower_connected = QCheckBox("Soplador")
        self.blower_knob_connected = QCheckBox("Potenciómetro del soplador")
        self.display_connected = QCheckBox("Pantalla 16x2 I2C")
        checks = (
            self.paddle_connected,
            self.hall_connected,
            self.valve_connected,
            self.encoder_connected,
            self.valve_knob_connected,
            self.blower_connected,
            self.blower_knob_connected,
            self.display_connected,
        )
        for check in (reference, *checks):
            column.addWidget(check)
        for check in checks:
            check.toggled.connect(self._parts_changed)
        return group

    def _build_sensor_group(self):
        group = QGroupBox("Sensores")
        form = QFormLayout(group)
        self.sensor_form = form
        self.paddle_pin = _int_spin(0, 53)
        self.reference_pin = _int_spin(0, 53)
        self.beam_channel = _int_spin(0, 15)
        self.beam_channel.setPrefix("A")
        self.threshold_channel = _int_spin(0, 15)
        self.threshold_channel.setPrefix("A")
        form.addRow("Pin de las paletas", self.paddle_pin)
        form.addRow("Pin del YF-S401", self.reference_pin)
        self.hall_pin = PinSpinBox(69, 14)
        form.addRow("Pin del YF-S201", self.hall_pin)
        form.addRow("Receptor infrarrojo", self.beam_channel)
        form.addRow("Trimmer", self.threshold_channel)
        return group

    def _build_front_group(self):
        group = QGroupBox("Potenciómetros")
        form = QFormLayout(group)
        self.front_form = form
        self.blower_pin = _int_spin(0, 53)
        self.knob_channel = _int_spin(0, 15)
        self.knob_channel.setPrefix("A")
        self.valve_knob_channel = _int_spin(0, 15)
        self.valve_knob_channel.setPrefix("A")
        form.addRow("Pin PWM del soplador", self.blower_pin)
        form.addRow("Potenciómetro", self.knob_channel)
        self.knob_inverted = QCheckBox("Invertir potenciómetro")
        form.addRow("", self.knob_inverted)
        form.addRow("Potenciómetro de la válvula", self.valve_knob_channel)
        self.valve_knob_inverted = QCheckBox("Invertir potenciómetro de la válvula")
        form.addRow("", self.valve_knob_inverted)
        return group

    def _build_valve_group(self):
        group = QGroupBox("Motor y válvula")
        form = QFormLayout(group)
        self.actuator = _compact_combo()
        for kind, name in ACTUATOR_NAMES.items():
            self.actuator.addItem(name, kind)
            index = self.actuator.count() - 1
            self.actuator.setItemData(index, ACTUATOR_TIPS.get(kind, ""), Qt.ItemDataRole.ToolTipRole)
        self.actuator.currentIndexChanged.connect(self._actuator_changed)
        self.turns = QDoubleSpinBox()
        self.turns.setRange(0.1, 50)
        self.turns.setSingleStep(0.5)
        self.positions = _int_spin(2, 1000)
        self.steps_per_revolution = _int_spin(1, 100000)
        self.microsteps = _int_spin(1, 256)
        self.inverted = QCheckBox("Invertir giro")
        self.find_zero = QCheckBox("Buscar el cero al conectar")
        self.step_interval = _int_spin(50, 100000)
        self.step_interval.setSuffix(" µs")
        form.addRow("Accionamiento", self.actuator)
        form.addRow("Vueltas de recorrido", self.turns)
        form.addRow("Posiciones", self.positions)
        form.addRow("Pasos por vuelta", self.steps_per_revolution)
        form.addRow("Micropasos", self.microsteps)
        form.addRow("Tiempo entre pasos", self.step_interval)
        form.addRow("", self.inverted)
        form.addRow("", self.find_zero)
        self.motor_pins = [_int_spin(0, 53) for _ in range(4)]
        self.motor_pin_labels = [QLabel() for _ in range(4)]
        for label, spin in zip(self.motor_pin_labels, self.motor_pins, strict=True):
            form.addRow(label, spin)
        self.valve_form = form
        return group

    def _build_encoder_group(self):
        group = QGroupBox("Encoder")
        form = QFormLayout(group)
        self.encoder_kind = _compact_combo()
        for kind, name in ENCODER_NAMES.items():
            self.encoder_kind.addItem(name, kind)
        self.encoder_kind.currentIndexChanged.connect(self._encoder_changed)
        self.encoder_a = _int_spin(0, 53)
        self.encoder_b = _int_spin(0, 53)
        self.encoder_a_label = QLabel()
        self.encoder_b_label = QLabel()
        self.encoder_counts = _int_spin(1, 1000000)
        self.encoder_inverted = QCheckBox("Invertir sentido")
        form.addRow("Tipo", self.encoder_kind)
        form.addRow(self.encoder_a_label, self.encoder_a)
        form.addRow(self.encoder_b_label, self.encoder_b)
        form.addRow("Cuentas por vuelta", self.encoder_counts)
        form.addRow("", self.encoder_inverted)
        self.encoder_form = form
        return group

    def _build_measurement_group(self):
        group = QGroupBox("Medición")
        form = QFormLayout(group)
        self.run_channel = ChannelSelector()
        self.run_quiet = _int_spin(200, 60000)
        self.run_quiet.setSuffix(" ms")
        self.min_pulses = _int_spin(1, 100000)
        self.rate_window = _int_spin(200, 60000)
        self.rate_window.setSuffix(" ms")
        self.volume_resolution = QDoubleSpinBox()
        self.volume_resolution.setRange(0.01, 100)
        self.volume_resolution.setSuffix(" mL")
        self.measurement_form = form
        form.addRow("Sensor de la corrida", self.run_channel)
        form.addRow("Silencio de cierre", self.run_quiet)
        form.addRow("Pulsos mínimos", self.min_pulses)
        form.addRow("Ventana del caudal", self.rate_window)
        form.addRow("Lectura de la probeta", self.volume_resolution)
        return group

    def _build_control_group(self):
        group = QGroupBox("Control")
        form = QFormLayout(group)
        self.control_method = _compact_combo()
        for method, name in CONTROL_METHOD_NAMES.items():
            self.control_method.addItem(name, method)
        self.control_method.currentIndexChanged.connect(self._control_method_changed)
        self.kp = _float_spin(0, 1000, 3, " %/(mL/s)")
        self.ti = _float_spin(0, 3600, 2, " s")
        self.td = _float_spin(0, 3600, 2, " s")
        self.control_period = _float_spin(0.1, 60, 1, " s")
        form.addRow("Método", self.control_method)
        form.addRow("Kp", self.kp)
        form.addRow("Ti", self.ti)
        form.addRow("Td", self.td)
        form.addRow("Tiempo entre correcciones", self.control_period)
        self.control_form = form
        return group

    def _build_units_group(self):
        group = QGroupBox("Unidades")
        form = QFormLayout(group)
        self.volume_unit = _compact_combo()
        for unit, name in VOLUME_UNIT_NAMES.items():
            self.volume_unit.addItem(name, unit)
        self.time_unit = _compact_combo()
        for unit, name in TIME_UNIT_NAMES.items():
            self.time_unit.addItem(name, unit)
        form.addRow("Volumen", self.volume_unit)
        form.addRow("Tiempo", self.time_unit)
        return group

    def _build_storage_group(self):
        group = QGroupBox("Archivos")
        form = QFormLayout(group)
        self.data_directory = QLineEdit()
        browse_button = QPushButton("Elegir")
        browse_button.clicked.connect(self._browse_data_directory)
        data_row = QHBoxLayout()
        data_row.addWidget(self.data_directory, 1)
        data_row.addWidget(browse_button)
        self.arduino_cli = QLineEdit()
        form.addRow("Carpeta de datos", data_row)
        form.addRow("arduino-cli", self.arduino_cli)
        return group

    def _build_actions(self):
        row = QHBoxLayout()
        row.setContentsMargins(10, 0, 10, 0)
        self.feedback = QLabel("")
        self.feedback.setWordWrap(True)
        save_button = QPushButton("Guardar")
        save_button.setObjectName("primary")
        save_button.clicked.connect(self._save)
        row.addWidget(self.feedback, 1)
        row.addWidget(save_button)
        return row

    def show_settings(self, settings):
        self.board.setCurrentIndex(self.board.findData(settings.board.fqbn))
        self.refresh_ports()
        self.port.setCurrentText(settings.board.port)
        self.baud.setValue(settings.board.baud)
        self.paddle_pin.setValue(settings.pins.paddle)
        self.reference_pin.setValue(settings.pins.reference)
        self.beam_channel.setValue(settings.pins.beam_channel)
        self.threshold_channel.setValue(settings.pins.threshold_channel)
        self.paddle_connected.setChecked(settings.pins.paddle_connected)
        valve = settings.valve
        self.valve_connected.setChecked(valve.actuator is not ActuatorKind.NONE)
        self.encoder_connected.setChecked(settings.encoder.kind is not EncoderKind.NONE)
        self._select(self.actuator, valve.actuator)
        self.turns.setValue(valve.turns)
        self.positions.setValue(valve.positions)
        self.steps_per_revolution.setValue(valve.motor.steps_per_revolution)
        self.microsteps.setValue(valve.motor.microsteps)
        self.inverted.setChecked(valve.motor.inverted)
        self.find_zero.setChecked(valve.find_zero)
        self.step_interval.setValue(valve.motor.step_interval_us)
        for spin, pin in zip(self.motor_pins, valve.motor.pins, strict=True):
            spin.setValue(pin)
        encoder = settings.encoder
        self._select(self.encoder_kind, encoder.kind)
        self.encoder_a.setValue(encoder.pin_a)
        self.encoder_b.setValue(encoder.pin_b)
        self.encoder_counts.setValue(encoder.counts_per_turn)
        analog_base = board_profile(settings.board.fqbn).analog_base
        self.hall_pin.set_analog_base(analog_base)
        self.hall_connected.setChecked(settings.pins.hall_connected)
        self.hall_pin.setValue(settings.pins.hall)
        self.blower_connected.setChecked(settings.blower.connected)
        self.blower_knob_connected.setChecked(settings.blower.knob_connected)
        self.blower_pin.setValue(settings.blower.pwm_pin)
        self.knob_channel.setValue(settings.blower.knob_channel)
        self.knob_inverted.setChecked(settings.blower.knob_inverted)
        panel = settings.front_panel
        self.valve_knob_connected.setChecked(panel.valve_knob_connected)
        self.display_connected.setChecked(panel.display_connected)
        self.valve_knob_channel.setValue(panel.valve_knob_channel)
        self.valve_knob_inverted.setChecked(panel.valve_knob_inverted)
        self.encoder_inverted.setChecked(encoder.inverted)
        measurement = settings.measurement
        self.run_channel.select(measurement.run_channel)
        self.run_quiet.setValue(measurement.run_quiet_ms)
        self.min_pulses.setValue(measurement.min_run_pulses)
        self.rate_window.setValue(measurement.rate_window_ms)
        self.volume_resolution.setValue(measurement.volume_resolution_ml)
        control = settings.control
        self._select(self.control_method, control.method)
        self.kp.setValue(control.kp)
        self.ti.setValue(control.ti_s or 0)
        self.td.setValue(control.td_s)
        self.control_period.setValue(control.period_s)
        self._select(self.volume_unit, settings.units.volume)
        self._select(self.time_unit, settings.units.time)
        self.data_directory.setText(settings.storage.data_directory)
        self.arduino_cli.setText(settings.storage.arduino_cli_path)
        self._actuator_changed()
        self._encoder_changed()
        self._control_method_changed()
        self._parts_changed()

    def _select(self, combo, kind):
        index = combo.findData(kind)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _parts_changed(self, _checked=False):
        paddle = self.paddle_connected.isChecked()
        for row in (self.paddle_pin, self.beam_channel, self.threshold_channel):
            self.sensor_form.setRowVisible(row, paddle)
        self.measurement_form.setRowVisible(self.run_channel, paddle)
        self.sensor_form.setRowVisible(self.hall_pin, self.hall_connected.isChecked())
        valve = self.valve_connected.isChecked()
        self.valve_group.setVisible(valve)
        self.control_group.setVisible(valve)
        self.encoder_connected.setVisible(valve)
        self.encoder_group.setVisible(valve and self.encoder_connected.isChecked())
        self.valve_knob_connected.setVisible(valve)
        blower = self.blower_connected.isChecked()
        blower_knob = blower and self.blower_knob_connected.isChecked()
        self.blower_knob_connected.setVisible(blower)
        valve_knob = valve and self.valve_knob_connected.isChecked()
        self.front_form.setRowVisible(self.blower_pin, blower)
        for row in (self.knob_channel, self.knob_inverted):
            self.front_form.setRowVisible(row, blower_knob)
        for row in (self.valve_knob_channel, self.valve_knob_inverted):
            self.front_form.setRowVisible(row, valve_knob)
        self.front_group.setVisible(blower or valve_knob)

    def refresh_ports(self):
        current = self.port.currentText()
        self.port.clear()
        for port in self.controller.ports():
            self.port.addItem(port.device)
        self.port.addItem(SIMULATOR_PORT)
        self.port.setCurrentText(current)

    def _actuator_changed(self):
        kind = self.actuator.currentData()
        labels = PIN_LABELS.get(kind, ("", "", "", ""))
        for label, spin, text in zip(self.motor_pin_labels, self.motor_pins, labels, strict=True):
            label.setText(f"Pin {text}" if text else "")
            self.valve_form.setRowVisible(spin, bool(text))

    def _encoder_changed(self):
        labels = ENCODER_PIN_LABELS[self.encoder_kind.currentData()]
        rows = ((self.encoder_a_label, self.encoder_a), (self.encoder_b_label, self.encoder_b))
        for (label, spin), text in zip(rows, labels, strict=True):
            label.setText(text)
            self.encoder_form.setRowVisible(spin, bool(text))

    def _control_method_changed(self, _index=0):
        pid = self.control_method.currentData() is ControlMethod.PID
        for spin in (self.kp, self.ti, self.td):
            self.control_form.setRowVisible(spin, pid)

    def _browse_data_directory(self):
        directory = QFileDialog.getExistingDirectory(self, "Carpeta de datos", self.data_directory.text())
        if directory:
            self.data_directory.setText(directory)

    def form_settings(self):
        current = self.controller.settings
        board = BoardSettings(self.board.currentData(), self.port.currentText().strip(), self.baud.value())
        paddle = self.paddle_connected.isChecked()
        valve_connected = self.valve_connected.isChecked()
        encoder_connected = valve_connected and self.encoder_connected.isChecked()
        pins = PinSettings(
            self.paddle_pin.value(),
            self.reference_pin.value(),
            self.beam_channel.value(),
            self.threshold_channel.value(),
            paddle,
            self.hall_pin.value(),
            self.hall_connected.isChecked(),
        )
        blower = BlowerSettings(
            self.blower_connected.isChecked(),
            self.blower_pin.value(),
            self.knob_channel.value(),
            self.knob_inverted.isChecked(),
            self.blower_knob_connected.isChecked(),
        )
        front_panel = FrontPanelSettings(
            self.display_connected.isChecked(),
            valve_connected and self.valve_knob_connected.isChecked(),
            self.valve_knob_channel.value(),
            self.valve_knob_inverted.isChecked(),
        )
        motor = MotorSettings(
            tuple(spin.value() for spin in self.motor_pins),
            self.steps_per_revolution.value(),
            self.microsteps.value(),
            self.step_interval.value(),
            self.inverted.isChecked(),
        )
        valve = ValveSettings(
            self.actuator.currentData() if valve_connected else ActuatorKind.NONE,
            self.turns.value(),
            self.positions.value(),
            current.valve.sweep_dwell_s,
            motor,
            self.find_zero.isChecked(),
        )
        encoder = EncoderSettings(
            self.encoder_kind.currentData() if encoder_connected else EncoderKind.NONE,
            self.encoder_a.value(),
            self.encoder_b.value(),
            self.encoder_counts.value(),
            self.encoder_inverted.isChecked(),
        )
        home_switch = replace(current.home_switch, connected=False)
        measurement = MeasurementSettings(
            self.run_channel.channel() if paddle else FlowChannel.REFERENCE,
            self.run_quiet.value(),
            self.min_pulses.value(),
            self.rate_window.value(),
            self.volume_resolution.value(),
            current.measurement.fluid,
        )
        control = replace(
            current.control,
            method=self.control_method.currentData(),
            kp=self.kp.value(),
            ti_s=self.ti.value(),
            td_s=self.td.value(),
            period_s=self.control_period.value(),
        )
        storage = StorageSettings(self.data_directory.text().strip(), self.arduino_cli.text().strip())
        return replace(
            current,
            board=board,
            pins=pins,
            valve=valve,
            encoder=encoder,
            home_switch=home_switch,
            blower=blower,
            front_panel=front_panel,
            measurement=measurement,
            control=control,
            storage=storage,
            units=UnitSettings(self.volume_unit.currentData(), self.time_unit.currentData()),
        )

    def _save(self):
        try:
            self.controller.apply_settings(self.form_settings())
        except InvalidSettingsError as error:
            self._show_feedback(str(error), "issue")
            return
        self._show_feedback(SAVED_TEXT, "success")

    def _show_feedback(self, text, style):
        self.feedback.setObjectName(style)
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)
        self.feedback.setText(text)
