import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from dataclasses import replace

import pytest
from PySide6.QtCore import QLocale
from PySide6.QtWidgets import QApplication

from needle_valve_instrument.application.ports import FirmwareInstaller, PortCatalog, PortInfo, SettingsStore
from needle_valve_instrument.domain.settings import (
    SIMULATOR_PORT,
    ActuatorKind,
    BoardSettings,
    EncoderKind,
    EncoderSettings,
    FlowChannel,
    InstrumentSettings,
    PinSettings,
    ValveSettings,
)
from needle_valve_instrument.infrastructure.csv_session_recorder import CsvSessionRecorder
from needle_valve_instrument.infrastructure.link_provider import DefaultLinkProvider
from needle_valve_instrument.ui.instrument_controller import InstrumentController
from needle_valve_instrument.ui.main_window import MainWindow
from needle_valve_instrument.ui.math_label import MathLabel, math_number
from needle_valve_instrument.ui.theme import apply_theme


class MemoryStore(SettingsStore):
    def __init__(self, settings):
        self.settings = settings

    def load(self):
        return self.settings

    def save(self, settings):
        self.settings = settings


class EmptyCatalog(PortCatalog):
    def available_ports(self):
        return []


class NoInstaller(FirmwareInstaller):
    def install(self, settings):
        pass


class BoardCatalog(PortCatalog):
    def available_ports(self):
        return [PortInfo("/dev/ttyACM0", "Arduino Uno", True)]


class RecordingInstaller(FirmwareInstaller):
    def __init__(self):
        self.ports = []

    def install(self, settings):
        self.ports.append(settings.board.port)


@pytest.fixture(scope="module")
def application():
    return QApplication.instance() or QApplication([])


OPEN_WINDOWS = []


def open_window(controller):
    window = MainWindow(controller)
    OPEN_WINDOWS.append(window)
    return window


def controller_with(settings):
    store = MemoryStore(settings)
    return InstrumentController(store, EmptyCatalog(), DefaultLinkProvider(), CsvSessionRecorder(), NoInstaller())


def simulated_settings():
    return replace(InstrumentSettings(), board=BoardSettings(port=SIMULATOR_PORT))


def run_simulator(controller, ticks):
    for _ in range(ticks):
        controller.link.started_at -= 0.1
        controller._poll()


def test_theme_uses_comma_as_decimal_separator(application):
    apply_theme(application)
    assert QLocale().decimalPoint() == ","


def test_math_label_renders_every_formula_shape(application):
    expressions = (
        r"N = k\,V",
        r"k_{\mathrm{YF}} = 5{,}50 \pm 0{,}02",
        r"r = 1{,}0000,\ \ \overline{\Delta} = -0{,}3\,\%",
        r"n = \frac{2{,}5}{10}\,p",
        r"m = \cdots",
    )
    for expression in expressions:
        label = MathLabel(expression)
        assert not label.pixmap().isNull()
    assert math_number(5.5) == "5{,}50"


def test_single_window_draws_without_any_hardware(application):
    window = open_window(controller_with(InstrumentSettings()))
    window.resize(1500, 900)
    assert not window.grab().isNull()
    window.settings_button.setChecked(True)
    assert not window.grab().isNull()


def test_commands_do_nothing_harmful_without_connection(application):
    controller = controller_with(InstrumentSettings())
    window = open_window(controller)
    controller.jog_steps(10)
    controller.jog_turns(1.0)
    controller.stop_motion()
    controller.zero_position()
    controller.reset_counters()
    window.motor_panel._next()
    assert controller.session.valve_position == 1.0


def test_simulated_measurement_reaches_every_panel(application):
    controller = controller_with(simulated_settings())
    window = open_window(controller)
    controller.connect_board()
    assert controller.is_connected
    run_simulator(controller, 100)
    assert window.metrics.encoder.value.text() != "—"
    assert window.metrics.motor.value.text() != "—"
    assert window.runs_panel.table.rowCount() == len(controller.session.runs) > 0
    assert window.comparison_plot.slope_label.expression.startswith("m = ")
    assert not window.comparison_plot.slope_label.pixmap().isNull()
    assert not window.grab().isNull()
    controller.shutdown()


def test_volume_typed_in_table_produces_fit_and_saves_both_sensors(application):
    controller = controller_with(simulated_settings())
    window = open_window(controller)
    controller.connect_board()
    run_simulator(controller, 100)
    window.runs_panel.table.item(0, 2).setText("30,5")
    assert controller.session.runs[0].volume_ml == pytest.approx(30.5)
    fit_label = window.calibration_plot.fit_labels[FlowChannel.REFERENCE]
    assert r"\pm" in fit_label.expression
    assert "{,}" in fit_label.expression
    assert not fit_label.pixmap().isNull()
    window.calibration_plot._save()
    assert controller.settings.calibration.reference is not None
    assert controller.settings.calibration.paddle is not None
    controller.shutdown()


def test_sweep_walks_every_position_and_returns(application):
    controller = controller_with(simulated_settings())
    window = open_window(controller)
    controller.connect_board()
    controller.toggle_sweep()
    assert controller.is_sweeping
    assert window.motor_panel.sweep_button.isChecked()
    visited = [controller.session.valve_position]
    while controller.sweep_queue:
        controller._sweep_tick()
        visited.append(controller.session.valve_position)
    controller._sweep_tick()
    assert visited == [*map(float, range(1, 11)), 0.0]
    assert not controller.is_sweeping
    assert not window.motor_panel.sweep_button.isChecked()
    controller.shutdown()


def test_motor_speed_reaches_link_and_settings(application):
    controller = controller_with(simulated_settings())
    window = open_window(controller)
    controller.connect_board()
    window.motor_panel.interval.setValue(1000)
    window.motor_panel._apply_speed()
    assert controller.settings.valve.motor.step_interval_us == 1000
    assert controller.link.step_interval_us == 1000
    start = controller.link.target
    controller.jog_turns(0.5)
    assert controller.link.target > start
    controller.shutdown()


def test_firmware_without_board_says_so_and_does_not_start(application):
    controller = controller_with(InstrumentSettings())
    open_window(controller)
    messages = []
    controller.message.connect(messages.append)
    controller.load_firmware()
    assert messages == ["No se encontró la placa"]
    assert controller.firmware_thread is None


def test_firmware_detects_the_board_port_by_itself(application):
    installer = RecordingInstaller()
    catalog = BoardCatalog()
    store = MemoryStore(InstrumentSettings())
    controller = InstrumentController(store, catalog, DefaultLinkProvider(), CsvSessionRecorder(), installer)
    open_window(controller)
    controller.load_firmware()
    controller.firmware_thread.wait(5000)
    assert installer.ports == ["/dev/ttyACM0"]


def test_setpoint_shows_on_flow_chart(application):
    controller = controller_with(simulated_settings())
    window = open_window(controller)
    window.control_panel.toggle_button.setChecked(True)
    assert window.live_charts.setpoint_line.isVisible() is not None
    assert window.live_charts.setpoint_line.value() == pytest.approx(5.0)
    window.control_panel.toggle_button.setChecked(False)
    assert window.control_panel.timer.isActive() is False


def test_settings_panel_applies_valid_values_and_rejects_invalid(application):
    store = MemoryStore(InstrumentSettings())
    controller = InstrumentController(store, EmptyCatalog(), DefaultLinkProvider(), CsvSessionRecorder(), NoInstaller())
    window = open_window(controller)
    panel = window.settings_panel
    panel.positions.setValue(20)
    panel.encoder_counts.setValue(600)
    panel._save()
    assert store.settings.valve.positions == 20
    assert store.settings.encoder.counts_per_turn == 600
    panel.paddle_pin.setValue(3)
    panel._save()
    assert panel.feedback.objectName() == "issue"
    assert store.settings.pins == PinSettings()


def test_wiring_panel_follows_settings_and_walks_cables(application):
    settings = replace(
        InstrumentSettings(),
        valve=ValveSettings(actuator=ActuatorKind.MANUAL),
        encoder=EncoderSettings(kind=EncoderKind.NONE),
    )
    controller = controller_with(settings)
    window = open_window(controller)
    panel = window.wiring_panel
    assert len(panel.plan.wires) == 19
    assert not window.grab().isNull()
    four_phase = replace(settings, valve=ValveSettings(), encoder=EncoderSettings())
    controller.apply_settings(four_phase)
    assert len(panel.plan.wires) == 19 + 8 + 4
    assert not window.grab().isNull()
    step_dir = replace(four_phase, valve=ValveSettings(actuator=ActuatorKind.STEP_DIR))
    controller.apply_settings(step_dir)
    assert len(panel.plan.wires) == 19 + 9 + 4
    assert not window.grab().isNull()
    panel._next_wire()
    assert panel.view.highlighted == 1
    assert "→" in panel.cable_label.text()
    panel._previous_wire()
    assert panel.view.highlighted == len(panel.plan.wires)
    panel.enlarge_button.setChecked(True)
    assert window.center_column.isHidden()
