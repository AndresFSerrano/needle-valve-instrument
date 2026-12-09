import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from dataclasses import replace

import pytest
from PySide6.QtCore import QLocale, QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication, QPushButton

from needle_valve_instrument.application.ports import FirmwareInstaller, PortCatalog, PortInfo, SettingsStore
from needle_valve_instrument.domain.calibration_model import CalibrationModel
from needle_valve_instrument.domain.flow_control import ControlMode
from needle_valve_instrument.domain.runs import FlowRun
from needle_valve_instrument.domain.sample import HomingState, Sample
from needle_valve_instrument.domain.settings import (
    SIMULATOR_PORT,
    ActuatorKind,
    BlowerSettings,
    BoardSettings,
    CalibrationRun,
    CalibrationSettings,
    ChannelCalibration,
    ControlMethod,
    ControlSettings,
    EncoderKind,
    EncoderSettings,
    FlowChannel,
    Fluid,
    FluidCalibrations,
    HomeSwitchSettings,
    InstrumentSettings,
    MotorSettings,
    PinSettings,
    RunPurpose,
    StorageSettings,
    ValveSettings,
)
from needle_valve_instrument.domain.units import TimeUnit, UnitSettings, VolumeUnit
from needle_valve_instrument.domain.wiring import wiring_plan
from needle_valve_instrument.infrastructure.csv_session_recorder import CsvSessionRecorder
from needle_valve_instrument.infrastructure.link_provider import DefaultLinkProvider
from needle_valve_instrument.ui.formatting import opening_text, start_opening_text
from needle_valve_instrument.ui.instrument_controller import InstrumentController
from needle_valve_instrument.ui.main_window import MainWindow
from needle_valve_instrument.ui.math_label import MathLabel, math_number
from needle_valve_instrument.ui.panels.export_dialog import ExportDialog
from needle_valve_instrument.ui.protoboard.geometry import (
    CANVAS_RECT,
    FLOW_CENTER,
    INLET_CENTER,
    INLET_SIZE,
    TUBE_POINTS,
    VALVE_CENTER,
)
from needle_valve_instrument.ui.protoboard.live import (
    BenchSignal,
    BenchState,
    GlowTracker,
    Rotation,
    Spin,
    advance_bench,
    changed_signals,
    pulses_to_degrees,
    rotation_of,
)
from needle_valve_instrument.ui.protoboard.routes import wire_route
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


def run_simulator_through_positions(controller, positions):
    for position in positions:
        run_simulator(controller, 50)
        controller.set_position(position)
    run_simulator(controller, 10)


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


def test_every_tab_draws_without_any_hardware(application):
    window = open_window(controller_with(InstrumentSettings()))
    window.resize(1500, 900)
    assert [window.tabs.tabText(index) for index in range(window.tabs.count())] == [
        "Medición",
        "Calibración",
        "Configuración",
    ]
    for index in range(window.tabs.count()):
        window.tabs.setCurrentIndex(index)
        assert not window.grab().isNull()


def test_commands_do_nothing_harmful_without_connection(application):
    controller = controller_with(InstrumentSettings())
    window = open_window(controller)
    controller.jog_steps(10)
    controller.jog_turns(1.0)
    controller.stop_motion()
    controller.zero_position()
    controller.reset_counters()
    window.motor_panel._jog(True)
    assert controller.session.valve_position == pytest.approx(0.1)


def test_simulated_measurement_reaches_every_panel(application):
    controller = controller_with(simulated_settings())
    window = open_window(controller)
    controller.connect_board()
    assert controller.is_connected
    assert window.simulated_badge.isVisibleTo(window)
    run_simulator_through_positions(controller, (8.0, 3.0))
    assert [run.valve_position for run in controller.session.runs] == [5.0, 8.0]
    assert window.metrics.encoder.value.text() != "—"
    assert window.metrics.motor.value.text() != "—"
    assert window.runs_panel.table.rowCount() == len(controller.session.runs) > 0
    assert window.comparison_plot.slope_label.expression.startswith("m = ")
    assert not window.comparison_plot.slope_label.pixmap().isNull()
    assert not window.grab().isNull()
    controller.shutdown()
    assert not window.simulated_badge.isVisibleTo(window)


def test_volume_typed_in_table_produces_fit_and_saves_both_sensors(application):
    controller = controller_with(simulated_settings())
    window = open_window(controller)
    controller.connect_board()
    run_simulator_through_positions(controller, (8.0, 3.0))
    window.calibration_runs_panel.table.item(0, 2).setText("30,5")
    assert controller.session.runs[0].volume_ml == pytest.approx(30.5)
    assert window.runs_panel.table.item(0, 2).text() == "30,5"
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
    open_window(controller)
    controller.connect_board()
    controller.toggle_sweep()
    assert controller.is_sweeping
    visited = [controller.session.valve_position]
    while controller.sweep_queue:
        controller._sweep_tick()
        visited.append(controller.session.valve_position)
    controller._sweep_tick()
    assert visited == [*map(float, range(1, 11)), 0.0]
    assert not controller.is_sweeping
    controller.shutdown()


def test_motor_speed_reaches_link_and_settings(application):
    controller = controller_with(simulated_settings())
    open_window(controller)
    controller.connect_board()
    controller.set_step_interval(1000)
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


def test_automatic_mode_runs_control_and_locks_manual_commands(application):
    controller = controller_with(simulated_settings())
    window = open_window(controller)
    controller.connect_board()
    controller.toggle_sweep()
    window.mode_panel.buttons[ControlMode.AUTOMATIC].click()
    assert controller.mode is ControlMode.AUTOMATIC
    assert not controller.is_sweeping
    assert controller.correction_timer.isActive()
    panel = window.mode_panel.setpoint_panel
    assert panel.isVisibleTo(window)
    assert not panel.tune_button.isVisibleTo(window)
    panel.setpoint.setValue(7.0)
    assert controller.flow_setpoint is None
    assert window.live_charts.setpoint_line.isVisible() is False
    panel.apply_button.click()
    assert controller.flow_setpoint == pytest.approx(7.0)
    assert window.live_charts.setpoint_line.value() == pytest.approx(7.0)
    assert not window.motor_panel.slider.isEnabled()
    controller.toggle_sweep()
    assert not controller.is_sweeping
    window.mode_panel.buttons[ControlMode.MANUAL].click()
    assert controller.mode is ControlMode.MANUAL
    assert controller.correction_timer.isActive() is False
    assert not window.mode_panel.setpoint_panel.isVisibleTo(window)
    assert window.live_charts.setpoint_line.isVisible() is False
    assert window.motor_panel.slider.isEnabled()
    controller.shutdown()


def calibrated_pid_settings():
    calibrations = FluidCalibrations(CalibrationSettings(reference=ChannelCalibration(5.5)))
    control = ControlSettings(method=ControlMethod.PID)
    return replace(simulated_settings(), calibrations=calibrations, control=control)


def run_control(controller, seconds):
    period_ticks = round(controller.settings.control.period_s * 10)
    for tick in range(round(seconds * 10)):
        run_simulator(controller, 1)
        if tick % period_ticks == 0:
            controller.control_step()


def test_automatic_mode_moves_nothing_until_a_setpoint_is_applied(application):
    controller = controller_with(calibrated_pid_settings())
    window = open_window(controller)
    controller.connect_board()
    run_simulator(controller, 30)
    start = controller.link.position
    window.mode_panel.buttons[ControlMode.AUTOMATIC].click()
    panel = window.mode_panel.setpoint_panel
    panel.setpoint.setValue(12.0)
    run_control(controller, 10)
    assert controller.link.target == start
    assert controller.link.position == start
    panel.setpoint.lineEdit().returnPressed.emit()
    run_control(controller, 40)
    assert controller.latest_flow(FlowChannel.REFERENCE) == pytest.approx(12.0, rel=0.05)
    controller.shutdown()


def test_tuning_saves_gains_and_holds_the_valve(application):
    controller = controller_with(calibrated_pid_settings())
    window = open_window(controller)
    controller.connect_board()
    run_simulator(controller, 30)
    window.mode_panel.buttons[ControlMode.AUTOMATIC].click()
    panel = window.mode_panel.setpoint_panel
    assert panel.tune_button.isVisibleTo(window)
    panel.tune_button.click()
    assert controller.is_tuning
    assert panel.tuning_label.text() == "Sintonizando…"
    run_control(controller, 60)
    assert not controller.is_tuning
    control = controller.store.settings.control
    assert control.kp != ControlSettings().kp
    assert window.settings_panel.kp.value() == pytest.approx(control.kp, abs=0.001)
    assert panel.tuning_label.text().startswith("Kp ")
    held = controller.link.target
    run_control(controller, 10)
    assert controller.link.target == held
    assert controller.link.target == pytest.approx(7.0)
    controller.shutdown()


def test_stop_aborts_tuning_and_tuning_needs_calibration(application):
    controller = controller_with(replace(calibrated_pid_settings(), calibrations=FluidCalibrations()))
    window = open_window(controller)
    messages = []
    controller.message.connect(messages.append)
    controller.connect_board()
    run_simulator(controller, 30)
    window.mode_panel.buttons[ControlMode.AUTOMATIC].click()
    window.mode_panel.setpoint_panel.tune_button.click()
    assert messages == ["Falta la calibración de ese sensor"]
    assert not controller.is_tuning
    controller.shutdown()
    controller = controller_with(calibrated_pid_settings())
    window = open_window(controller)
    controller.connect_board()
    run_simulator(controller, 30)
    window.mode_panel.buttons[ControlMode.AUTOMATIC].click()
    window.mode_panel.setpoint_panel.tune_button.click()
    run_control(controller, 3)
    stop = next(button for button in window.motor_panel.findChildren(QPushButton) if button.text() == "Detener")
    stop.click()
    assert not controller.is_tuning
    assert window.mode_panel.setpoint_panel.tuning_label.text() == ""
    controller.shutdown()


def test_control_group_shows_pid_fields_only_for_pid(application):
    store = MemoryStore(InstrumentSettings())
    controller = InstrumentController(store, EmptyCatalog(), DefaultLinkProvider(), CsvSessionRecorder(), NoInstaller())
    window = open_window(controller)
    panel = window.settings_panel
    assert panel.control_group.isVisibleTo(panel)
    assert not panel.kp.isVisibleTo(panel)
    panel.control_method.setCurrentIndex(panel.control_method.findData(ControlMethod.PID))
    assert panel.kp.isVisibleTo(panel)
    panel.kp.setValue(3.5)
    panel.control_period.setValue(1.0)
    panel._save()
    assert store.settings.control.method is ControlMethod.PID
    assert store.settings.control.kp == pytest.approx(3.5)
    assert store.settings.control.period_s == pytest.approx(1.0)


def test_settings_panel_applies_valid_values_and_rejects_invalid(application):
    store = MemoryStore(InstrumentSettings())
    controller = InstrumentController(store, EmptyCatalog(), DefaultLinkProvider(), CsvSessionRecorder(), NoInstaller())
    window = open_window(controller)
    panel = window.settings_panel
    panel.positions.setValue(20)
    panel.encoder_counts.setValue(600)
    panel.find_zero.setChecked(False)
    panel._save()
    assert store.settings.valve.find_zero is False
    assert store.settings.valve.positions == 20
    assert store.settings.encoder.counts_per_turn == 600
    panel.paddle_pin.setValue(3)
    panel._save()
    assert panel.feedback.objectName() == "issue"
    assert store.settings.pins == PinSettings()


def test_wiring_panel_follows_settings_and_walks_cables(application):
    settings = replace(InstrumentSettings(), encoder=EncoderSettings(kind=EncoderKind.NONE))
    controller = controller_with(settings)
    window = open_window(controller)
    panel = window.wiring_panel
    assert len(panel.plan.wires) == 19 + 8
    assert not window.grab().isNull()
    single_channel = replace(settings, encoder=EncoderSettings())
    controller.apply_settings(single_channel)
    assert len(panel.plan.wires) == 19 + 8 + 3
    assert not window.grab().isNull()
    quadrature = replace(settings, encoder=EncoderSettings(kind=EncoderKind.QUADRATURE))
    controller.apply_settings(quadrature)
    assert len(panel.plan.wires) == 19 + 8 + 4
    step_dir = replace(single_channel, valve=ValveSettings(actuator=ActuatorKind.STEP_DIR))
    controller.apply_settings(step_dir)
    assert len(panel.plan.wires) == 19 + 9 + 3
    assert not window.grab().isNull()
    panel._next_wire()
    assert panel.view.highlighted == 1
    assert "→" in panel.cable_label.text()
    panel._previous_wire()
    assert panel.view.highlighted == len(panel.plan.wires)


def test_window_opens_with_only_the_flow_sensor(application):
    settings = replace(
        simulated_settings(),
        pins=PinSettings(paddle_connected=False),
        valve=ValveSettings(actuator=ActuatorKind.NONE),
    )
    controller = controller_with(settings)
    window = open_window(controller)
    controller.connect_board()
    run_simulator(controller, 20)
    assert not window.grab().isNull()
    assert not window.settings_panel.paddle_connected.isChecked()
    assert not window.settings_panel.valve_connected.isChecked()
    controller.shutdown()


def test_only_the_flow_sensor_hides_paddles_motor_and_encoder(application):
    controller = controller_with(simulated_settings())
    window = open_window(controller)
    panel = window.settings_panel
    panel.paddle_connected.setChecked(False)
    panel.valve_connected.setChecked(False)
    assert not panel.valve_group.isVisibleTo(panel)
    assert not panel.encoder_group.isVisibleTo(panel)
    panel._save()
    settings = controller.settings
    assert settings.pins.paddle_connected is False
    assert settings.valve.actuator is ActuatorKind.NONE
    assert settings.encoder.kind is EncoderKind.NONE
    assert settings.measurement.run_channel is FlowChannel.REFERENCE
    assert not window.controls_column.isVisibleTo(window)
    assert not window.comparison_plot.isVisibleTo(window)
    assert not window.valve_plot.isVisibleTo(window)
    assert not window.live_charts.opening_button.isVisibleTo(window)
    assert not window.live_charts.opening_plot.isVisibleTo(window)
    assert not window.metrics.paddle.isVisibleTo(window)
    assert not window.metrics.position.isVisibleTo(window)
    assert window.runs_panel.table.isColumnHidden(5)
    assert window.runs_panel.table.isColumnHidden(1)
    assert len(window.wiring_panel.plan.wires) == 3
    assert not window.grab().isNull()
    controller.connect_board()
    run_simulator(controller, 30)
    assert controller.session.latest.sample.valve_position is None
    controller.shutdown()


def test_mouse_wheel_scrolls_the_form_instead_of_changing_values(application):
    controller = controller_with(InstrumentSettings())
    window = open_window(controller)
    spin = window.settings_panel.baud
    event = QWheelEvent(
        QPointF(5, 5),
        QPointF(5, 5),
        QPoint(0, 0),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(spin, event)
    assert spin.value() == 115200


def test_saved_calibration_is_drawn_as_a_dashed_line_before_new_runs(application):
    calibration = CalibrationSettings(reference=ChannelCalibration(5.0, 0.2))
    controller = controller_with(replace(InstrumentSettings(), calibrations=FluidCalibrations(liquid=calibration)))
    window = open_window(controller)
    xs, ys = window.calibration_plot.saved_lines[FlowChannel.REFERENCE].getData()
    assert (xs[0], xs[-1]) == (0, 100.0)
    assert ys[-1] == pytest.approx(500.0)


def test_fluid_selector_switches_between_liquid_and_gas_calibrations(application):
    runs = (CalibrationRun(9, 16.3, 0, 302, 60.0), CalibrationRun(10, 17.2, 0, 298, 60.0, RunPurpose.TEST))
    liquid = CalibrationSettings(reference=ChannelCalibration(5.03, 0.05, runs))
    controller = controller_with(replace(InstrumentSettings(), calibrations=FluidCalibrations(liquid)))
    window = open_window(controller)
    xs, ys = window.calibration_plot.points[FlowChannel.REFERENCE].getData()
    assert (list(xs), list(ys)) == ([60.0], [302])
    xs, ys = window.calibration_plot.test_points[FlowChannel.REFERENCE].getData()
    assert (list(xs), list(ys)) == ([60.0], [298])
    table = window.calibration_runs_panel
    assert table.table.rowCount() == 2
    assert not table.editable
    assert table.table.item(1, 12).text() == "Prueba"
    assert table.table.item(1, 9).text() == "-1,26"
    window.fluid_selector.buttons[Fluid.GAS].click()
    assert controller.settings.measurement.fluid is Fluid.GAS
    assert controller.settings.calibration == CalibrationSettings()
    assert "gas" in window.calibration_plot.plot.getPlotItem().titleLabel.text
    window.fluid_selector.buttons[Fluid.LIQUID].click()
    assert controller.settings.calibration == liquid


def test_live_plot_uses_clock_time_and_marks_each_take(application, tmp_path):
    settings = replace(simulated_settings(), storage=StorageSettings(data_directory=str(tmp_path)))
    controller = controller_with(settings)
    window = open_window(controller)
    controller.connect_board()
    run_simulator(controller, 10)
    assert window.live_charts.times[-1] > 1_000_000_000
    controller.toggle_recording()
    run_simulator(controller, 10)
    controller.toggle_recording()
    assert [line.label.format for line in window.live_charts.take_marks] == ["Inicio de la toma", "Fin de la toma"]
    controller.shutdown()


def test_opening_chart_is_optional_and_follows_the_valve(application):
    controller = controller_with(simulated_settings())
    window = open_window(controller)
    charts = window.live_charts
    assert charts.opening_button.isVisibleTo(window)
    assert not charts.opening_plot.isVisibleTo(window)
    charts.opening_button.click()
    assert charts.opening_plot.isVisibleTo(window)
    assert charts.opening_button.text() == "Ocultar apertura"
    assert not charts.flow_plot.getAxis("bottom").label.isVisible()
    controller.connect_board()
    controller.set_position(controller.settings.valve.positions / 2)
    run_simulator(controller, 100)
    assert charts.opening[-1] == pytest.approx(50)
    assert charts.requested[-1] == pytest.approx(50)
    controller.stop_motion()
    run_simulator(controller, 1)
    assert math.isnan(charts.requested[-1])
    charts.opening_button.click()
    assert not charts.opening_plot.isVisibleTo(window)
    assert charts.opening_button.text() == "Ver apertura"
    controller.shutdown()


def test_flow_axis_can_be_fixed_and_stays_saved(application):
    controller = controller_with(simulated_settings())
    charts = open_window(controller).live_charts
    view = charts.flow_plot.getPlotItem().getViewBox()
    assert not charts.y_min.isEnabled()
    charts.axis_button.click()
    charts.y_max.setValue(40)
    charts.y_max.editingFinished.emit()
    assert charts.axis_button.text() == "Eje Y fijo"
    assert controller.settings.chart.y_fixed
    assert controller.settings.chart.y_max == 40
    assert view.viewRange()[1] == pytest.approx([0, 40])
    controller.connect_board()
    controller.set_position(controller.settings.valve.positions)
    run_simulator(controller, 100)
    assert view.viewRange()[1] == pytest.approx([0, 40])
    charts.axis_button.click()
    assert not controller.settings.chart.y_fixed
    assert not charts.y_max.isEnabled()
    controller.shutdown()


def test_paddles_without_calibration_go_to_the_rate_axis(application):
    reference = ChannelCalibration(5.0, 0.1, (CalibrationRun(1, 10.0, 0, 300, 60.0),))
    calibrations = FluidCalibrations(CalibrationSettings(reference=reference))
    controller = controller_with(replace(simulated_settings(), calibrations=calibrations))
    window = open_window(controller)
    charts = window.live_charts
    assert charts.flow_plot.getPlotItem().getAxis("right").isVisible()
    assert charts.curve_on_rate_axis[charts.paddle_curve] is True
    assert charts.curve_on_rate_axis[charts.reference_curve] is False
    assert charts.flow_plot.getAxis("left").labelText == "mL/s"
    assert charts.flow_plot.getAxis("left").autoSIPrefix is False
    controller.connect_board()
    run_simulator(controller, 40)
    rates = controller.live_readings(controller.session.latest)
    assert charts.paddle[-1] == pytest.approx(rates.paddle_hz)
    controller.shutdown()


def test_zero_button_sets_the_current_opening_as_zero(application):
    controller = controller_with(simulated_settings())
    window = open_window(controller)
    controller.connect_board()
    controller.set_position(controller.settings.valve.positions / 2)
    run_simulator(controller, 100)
    buttons = {button.text(): button for button in window.motor_panel.findChildren(QPushButton)}
    buttons["Fijar aquí"].click()
    run_simulator(controller, 2)
    assert controller.session.valve_position == pytest.approx(0)
    assert window.metrics.motor.value.text() == "0,00"
    controller.shutdown()


def test_runs_table_exports_what_it_shows(application, tmp_path):
    runs = (CalibrationRun(9, 16.3, 0, 302, 60.0), CalibrationRun(10, 17.2, 0, 298, 60.0, RunPurpose.TEST))
    liquid = CalibrationSettings(reference=ChannelCalibration(5.03, 0.05, runs))
    settings = replace(
        InstrumentSettings(),
        pins=PinSettings(paddle_connected=False),
        valve=ValveSettings(actuator=ActuatorKind.NONE),
    )
    controller = controller_with(replace(settings, calibrations=FluidCalibrations(liquid)))
    window = open_window(controller)
    target = tmp_path / "corridas.csv"
    window.calibration_runs_panel.export_to(target)
    lines = target.read_text(encoding="utf-8-sig").splitlines()
    assert lines[0].split(";")[:3] == ["#", "Volumen (mL)", "Duración (s)"]
    assert "Pulsos pal." not in lines[0]
    assert lines[2].split(";")[-1] == "Prueba"


def test_export_dialog_asks_for_the_separator_only_for_csv(application):
    dialog = ExportDialog()
    assert dialog.suffix == ".csv"
    assert dialog.chosen_delimiter == ";"
    dialog.format.setCurrentIndex(1)
    assert dialog.suffix == ".xlsx"
    assert not dialog.delimiter.isVisibleTo(dialog)


def test_stopped_plot_shows_the_whole_history_and_keeps_measuring(application):
    controller = controller_with(simulated_settings())
    window = open_window(controller)
    charts = window.live_charts
    controller.connect_board()
    run_simulator(controller, 900)
    charts._redraw()
    left, right = charts.flow_plot.viewRange()[0]
    assert right - left == pytest.approx(60, abs=1)
    charts.pause_button.click()
    assert charts.pause_button.text() == "Seguir midiendo"
    left, right = charts.flow_plot.viewRange()[0]
    assert left <= charts.times[0] + 1
    measured = len(charts.times)
    run_simulator(controller, 10)
    assert len(charts.times) > measured
    charts.pause_button.click()
    assert charts.pause_button.text() == "Detener gráfica"
    controller.shutdown()


def test_calibration_tool_switches_models_shows_r_squared_and_finds_clicked_runs(application):
    settings = replace(
        simulated_settings(),
        pins=PinSettings(paddle_connected=False),
        valve=ValveSettings(actuator=ActuatorKind.NONE),
    )
    controller = controller_with(settings)
    window = open_window(controller)
    session = controller.session
    for number, (volume, pulses) in enumerate(((20.0, 25), (40.0, 125), (60.0, 225)), start=1):
        session.runs.append(FlowRun(number, 0, 2.0, 0, pulses, volume_ml=volume))
    controller.runs_changed.emit()
    plot = window.calibration_plot
    plot.model.setCurrentIndex(plot.model.findData(CalibrationModel.LINEAR))
    assert "R^2" in plot.fit_labels[FlowChannel.REFERENCE].expression
    plot._save()
    saved = controller.settings.calibration.reference
    assert saved.model is CalibrationModel.LINEAR
    assert saved.coefficients == pytest.approx((-75.0, 5.0))
    plot.model.setCurrentIndex(plot.model.findData(CalibrationModel.CUSTOM))
    plot.formula.setText("a*b")
    plot.formula.editingFinished.emit()
    assert plot.formula_issue.text()
    plot.run_selected.emit(2)
    table = window.calibration_runs_panel.table
    assert table.item(table.currentRow(), 0).text() == "2"
    plot.highlight_run(2)
    assert "#2" in plot.selection_label.textItem.toPlainText()


def test_units_from_settings_change_readings_tables_and_volume_entry(application):
    settings = replace(
        simulated_settings(),
        pins=PinSettings(paddle_connected=False),
        valve=ValveSettings(actuator=ActuatorKind.NONE),
        calibrations=FluidCalibrations(CalibrationSettings(reference=ChannelCalibration(5.0))),
    )
    controller = controller_with(settings)
    window = open_window(controller)
    panel = window.settings_panel
    panel.volume_unit.setCurrentIndex(panel.volume_unit.findData(VolumeUnit.US_GALLON))
    panel.time_unit.setCurrentIndex(panel.time_unit.findData(TimeUnit.MINUTE))
    panel._save()
    assert controller.settings.units == UnitSettings(VolumeUnit.US_GALLON, TimeUnit.MINUTE)
    controller.connect_board()
    run_simulator(controller, 30)
    assert window.metrics.reference.unit.text() == "gal/min"
    assert window.live_charts.flow_plot.getAxis("left").labelText == "gal/min"
    controller.session.runs.append(FlowRun(1, 0, 2.0, 0, 300))
    controller.runs_changed.emit()
    table = window.runs_panel.table
    assert table.horizontalHeaderItem(2).text() == "Volumen\n(gal)"
    table.item(0, 2).setText("0,5")
    assert controller.session.runs[0].volume_ml == pytest.approx(1892.705892)
    controller.shutdown()


def bench_sample(steps, counts, reference=0, paddle=0, moving=False, pressed=False):
    return Sample(0, 700, 450, paddle, reference, 1.0, moving, steps, counts, pressed)


def test_bench_turns_steps_counts_and_pulses_into_angles():
    settings = InstrumentSettings()
    bench = advance_bench(BenchState(), bench_sample(512, 20, reference=12, paddle=60), settings)
    assert bench.motor.angle == pytest.approx(90.0)
    assert bench.encoder.angle == pytest.approx(90.0)
    assert bench.flow_angle == pytest.approx(90.0)
    assert bench.paddle_angle == pytest.approx(90.0)
    assert pulses_to_degrees(48) == 0.0
    assert bench.motor.rotation is Rotation.STILL
    assert advance_bench(BenchState(), bench_sample(None, None), settings).motor == Spin()


def test_bench_says_whether_the_valve_opens_or_closes():
    settings = InstrumentSettings()
    first = advance_bench(BenchState(), bench_sample(600, 24, moving=True), settings)
    closing = advance_bench(first, bench_sample(500, 20, moving=True), settings)
    assert closing.motor.label == closing.encoder.label == "Cerrando ↺"
    opening = advance_bench(closing, bench_sample(700, 28, moving=True), settings)
    assert opening.motor.label == "Abriendo ↻"
    waiting = advance_bench(opening, bench_sample(700, 28, moving=True), settings)
    assert waiting.motor.rotation is Rotation.OPENING
    assert advance_bench(waiting, bench_sample(700, 28), settings).motor.label == "Detenido"
    inverted = replace(settings.valve, motor=MotorSettings(inverted=True))
    assert rotation_of(-0.1, inverted) is Rotation.OPENING
    assert rotation_of(0.1, inverted) is Rotation.CLOSING


def test_bench_signals_light_their_wires_briefly():
    before = bench_sample(600, 24, reference=5, paddle=3)
    after = bench_sample(600, 25, reference=6, paddle=3, pressed=True)
    assert changed_signals(before, after) == {BenchSignal.ENCODER, BenchSignal.REFERENCE, BenchSignal.SWITCH}
    assert changed_signals(before, bench_sample(600, 24, reference=0, paddle=4)) == {BenchSignal.PADDLE}
    assert changed_signals(None, bench_sample(600, 24, moving=True)) == {BenchSignal.MOTOR}
    glow = GlowTracker(150)
    glow.trigger({BenchSignal.SWITCH}, 1000)
    assert glow.level(BenchSignal.SWITCH, 1000) == 1.0
    assert glow.level(BenchSignal.SWITCH, 1075) == pytest.approx(0.5)
    assert glow.level(BenchSignal.ENCODER, 1075) == 0.0
    assert glow.is_active(1100)
    assert not glow.is_active(1150)


def test_wiring_panel_follows_the_simulated_bench_and_rests_when_disconnected(application):
    settings = replace(simulated_settings(), home_switch=HomeSwitchSettings(connected=True))
    controller = controller_with(settings)
    window = open_window(controller)
    panel = window.wiring_panel
    controller.connect_board()
    run_simulator(controller, 5)
    controller.home_position()
    run_simulator(controller, 120)
    assert panel.bench.switch_pressed
    assert panel.view.bench is panel.bench
    controller.set_position(4.0)
    run_simulator(controller, 3)
    assert panel.bench.motor.rotation is Rotation.OPENING
    assert BenchSignal.MOTOR in panel.bench.changed
    assert panel.view.glow_timer.isActive()
    assert not panel.view.grab().isNull()
    controller.shutdown()
    assert panel.view.bench is None
    assert not panel.view.grab().isNull()


def test_opening_text_marks_failed_zero_search():
    valve = ValveSettings()
    assert opening_text(0.0, valve, HomingState.FAILED) == "Sin cero"
    assert opening_text(0.0, valve, HomingState.SEARCHING) == "—"
    assert opening_text(0.0, valve, HomingState.FOUND) == "0 %"


def test_start_opening_text_shows_percent():
    assert start_opening_text(1.6, ValveSettings()) == "Al iniciar: 16 %"


def test_bench_turns_the_knob_with_the_blower_reading():
    settings = InstrumentSettings()
    sample = replace(bench_sample(None, None), blower_percent=75.0)
    assert advance_bench(BenchState(), sample, settings).knob_percent == 75.0
    inverted = replace(settings, blower=replace(settings.blower, knob_inverted=True))
    assert advance_bench(BenchState(), sample, inverted).knob_percent == 75.0


def test_bench_turns_the_valve_knob_with_the_opening():
    settings = InstrumentSettings()
    sample = replace(bench_sample(None, None), valve_position=3.0)
    assert advance_bench(BenchState(), sample, settings).valve_knob_percent == 30.0
    panel = replace(settings.front_panel, valve_knob_connected=True, valve_knob_inverted=True)
    assert advance_bench(BenchState(), sample, replace(settings, front_panel=panel)).valve_knob_percent == 30.0
    assert advance_bench(BenchState(), replace(sample, valve_position=None), settings).valve_knob_percent is None


def full_bench_settings():
    pins = PinSettings(hall_connected=True)
    return replace(InstrumentSettings(), pins=pins, blower=BlowerSettings(connected=True))


def flow_bodies():
    width, height = INLET_SIZE
    inlet = (INLET_CENTER.x() - width / 2, INLET_CENTER.y() - height / 2, INLET_CENTER.x() + width / 2)
    outlet = (FLOW_CENTER.x() - 54, FLOW_CENTER.y() - 54, FLOW_CENTER.x() + 54)
    return (
        (inlet[0], inlet[1], inlet[2], inlet[1] + height),
        (outlet[0], outlet[1], outlet[2], outlet[1] + 108),
        (VALVE_CENTER.x() - 26, VALVE_CENTER.y() - 24, VALVE_CENTER.x() + 26, VALVE_CENTER.y() + 24),
    )


def crosses(first, second, body):
    left, top, right, bottom = body
    steps = 40
    for index in range(steps + 1):
        x = first.x() + (second.x() - first.x()) * index / steps
        y = first.y() + (second.y() - first.y()) * index / steps
        if left < x < right and top < y < bottom:
            return True
    return False


def test_flow_parts_sit_in_series_along_one_tube_inside_the_canvas():
    assert all(CANVAS_RECT.contains(point) for point in TUBE_POINTS)
    horizontal_run = TUBE_POINTS[-3:-1]
    assert all(point.y() == INLET_CENTER.y() for point in horizontal_run)
    assert horizontal_run[0].x() < INLET_CENTER.x() < VALVE_CENTER.x() < horizontal_run[1].x()
    assert TUBE_POINTS[-1].x() == FLOW_CENTER.x()
    assert TUBE_POINTS[-2].y() < FLOW_CENTER.y() < TUBE_POINTS[-1].y()


def test_wires_stay_in_the_canvas_and_off_the_flow_bodies():
    plan = wiring_plan(full_bench_settings())
    for wire in plan.wires:
        points = wire_route(wire, plan.actuator)
        assert all(CANVAS_RECT.contains(point) for point in points), wire.number
        for first, second in zip(points, points[1:], strict=False):
            assert not any(crosses(first, second, body) for body in flow_bodies()), wire.number
