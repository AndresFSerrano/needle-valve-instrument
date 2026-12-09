from dataclasses import replace

from PySide6.QtCore import QObject, QThread, QTimer, Signal

from needle_valve_instrument.application.ports import LinkState
from needle_valve_instrument.application.use_cases.calibration import (
    calibration_pairs,
    calibration_source_runs,
    calibration_table,
    fit_channel,
    view_runs,
)
from needle_valve_instrument.application.use_cases.connection import (
    available_ports,
    connect_instrument,
    disconnect_instrument,
    resolve_port,
)
from needle_valve_instrument.application.use_cases.firmware import install_firmware
from needle_valve_instrument.application.use_cases.measurement import (
    assign_run_position,
    assign_run_purpose,
    assign_run_volume,
    discard_run,
    live_readings,
    poll_instrument,
    reset_counters,
    start_recording,
    stop_recording,
)
from needle_valve_instrument.application.use_cases.motor import change_step_interval, jog_motor, jog_motor_turns
from needle_valve_instrument.application.use_cases.sensor_comparison import compare_flow_sensors, run_points
from needle_valve_instrument.application.use_cases.settings_management import (
    change_chart,
    change_fluid,
    change_saved_run_purpose,
    discard_saved_run,
    load_settings,
    save_calibration,
    save_control_gains,
    save_settings,
)
from needle_valve_instrument.application.use_cases.valve import (
    advance_tuning,
    characterize_valve,
    control_flow,
    control_flow_pid,
    home_valve,
    measured_flow,
    set_valve_position,
    start_flow_search,
    start_pid,
    start_tuning,
    stop_valve,
    zero_valve,
)
from needle_valve_instrument.domain.calibration_model import CalibrationModel
from needle_valve_instrument.domain.exceptions import FirmwareInstallError, LinkError
from needle_valve_instrument.domain.expression import ExpressionError
from needle_valve_instrument.domain.flow_control import ControlMode
from needle_valve_instrument.domain.session import MeasurementSession
from needle_valve_instrument.domain.settings import (
    SIMULATOR_PORT,
    ControlMethod,
    FlowChannel,
    RunPurpose,
    flow_channels,
    has_valve,
)
from needle_valve_instrument.domain.step_tuning import TuningPhase
from needle_valve_instrument.domain.valve import sweep_positions

POLL_INTERVAL_MS = 40
NOT_FOUND_MESSAGE = "No se encontró la placa"
PORT_BUSY_MESSAGE = "No se pudo abrir el puerto"
FIRMWARE_DONE_MESSAGE = "Programa cargado: el 0 % quedó donde está la válvula"
EXPORTED_MESSAGE = "Corridas exportadas"
NO_CALIBRATION_MESSAGE = "Falta la calibración de ese sensor"


class FirmwareThread(QThread):
    failed = Signal(str)
    succeeded = Signal()

    def __init__(self, installer, settings, parent=None):
        super().__init__(parent)
        self.installer = installer
        self.settings = settings

    def run(self):
        try:
            install_firmware(self.installer, self.settings)
        except FirmwareInstallError as error:
            self.failed.emit(str(error))
            return
        self.succeeded.emit()


class InstrumentController(QObject):
    state_changed = Signal(object)
    updated = Signal(object)
    runs_changed = Signal()
    settings_changed = Signal(object)
    recording_changed = Signal(bool)
    firmware_busy = Signal(bool)
    message = Signal(str)
    sweep_changed = Signal(bool)
    setpoint_changed = Signal(object)
    mode_changed = Signal(object)
    tuning_changed = Signal(object)

    def __init__(self, store, catalog, link_provider, recorder, installer, parent=None):
        super().__init__(parent)
        self.store = store
        self.catalog = catalog
        self.link_provider = link_provider
        self.recorder = recorder
        self.installer = installer
        self.settings = load_settings(store)
        self.session = MeasurementSession(self.settings.measurement)
        self.link = None
        self.state = LinkState.DISCONNECTED
        self.firmware_thread = None
        self.mode = ControlMode.MANUAL
        self.timer = QTimer(self)
        self.timer.setInterval(POLL_INTERVAL_MS)
        self.timer.timeout.connect(self._poll)
        self.sweep_queue = []
        self.sweep_timer = QTimer(self)
        self.sweep_timer.timeout.connect(self._sweep_tick)
        self.flow_setpoint = None
        self.flow_channel = FlowChannel.REFERENCE
        self.flow_search = None
        self.pid = None
        self.tuning = None
        self.tuning_channel = FlowChannel.REFERENCE
        self.calibration_model = CalibrationModel.PROPORTIONAL
        self.calibration_formula = ""
        self.correction_timer = QTimer(self)
        self.correction_timer.timeout.connect(self.control_step)

    @property
    def is_tuning(self):
        return self.tuning is not None

    @property
    def is_sweeping(self):
        return self.sweep_timer.isActive()

    @property
    def is_connected(self):
        return self.link is not None

    @property
    def supports_motion(self):
        return self.link is not None and self.link.supports_valve_motion

    @property
    def is_recording(self):
        return self.recorder.is_recording

    @property
    def is_simulated(self):
        return self.link is not None and self.settings.board.port == SIMULATOR_PORT

    def set_mode(self, mode):
        if mode is self.mode:
            return
        if mode is ControlMode.AUTOMATIC and self.is_sweeping:
            self._finish_sweep()
        self.mode = mode
        self._abort_tuning()
        self.flow_setpoint = None
        self._restart_control()
        if mode is ControlMode.AUTOMATIC:
            self.correction_timer.start(self._control_interval_ms())
        else:
            self.correction_timer.stop()
        self.mode_changed.emit(mode)
        self.setpoint_changed.emit(None)

    def _control_interval_ms(self):
        return round(self.settings.control.period_s * 1000)

    def _restart_control(self):
        self.flow_search = None
        self.pid = None

    def ports(self):
        return available_ports(self.catalog)

    def connect_board(self):
        try:
            self.link, self.settings = connect_instrument(self.link_provider, self.catalog, self.settings)
        except LinkError:
            self.link = None
            self.message.emit(PORT_BUSY_MESSAGE if self.settings.board.port else NOT_FOUND_MESSAGE)
            return
        self.session.restart_counting()
        self.session.drop_request()
        self.settings_changed.emit(self.settings)
        self.timer.start()
        self._refresh_state()

    def disconnect_board(self):
        self.timer.stop()
        self._abort_tuning()
        if self.link is not None:
            disconnect_instrument(self.link)
        self.link = None
        self._refresh_state()

    def toggle_connection(self):
        if self.is_connected:
            self.disconnect_board()
        else:
            self.connect_board()

    def apply_settings(self, settings):
        was_connected = self.is_connected
        saved = save_settings(self.store, settings)
        self.disconnect_board()
        self.settings = saved
        self.session.reconfigure(saved.measurement)
        if not has_valve(saved):
            self.set_mode(ControlMode.MANUAL)
            if self.is_sweeping:
                self._finish_sweep()
        if self.flow_channel not in flow_channels(saved):
            self.flow_channel = FlowChannel.REFERENCE
        self._restart_control()
        if self.correction_timer.isActive():
            self.correction_timer.start(self._control_interval_ms())
        self.settings_changed.emit(saved)
        if was_connected:
            self.connect_board()

    def reset_counters(self):
        if self.link is not None:
            reset_counters(self.link, self.session)

    def toggle_recording(self):
        if self.recorder.is_recording:
            stop_recording(self.recorder)
        else:
            start_recording(self.recorder, self.settings, self.session)
        self.recording_changed.emit(self.recorder.is_recording)

    def set_position(self, position):
        return set_valve_position(self.link, self.session, self.settings, position)

    def toggle_sweep(self):
        if self.is_sweeping:
            self._finish_sweep()
            return
        if self.mode is ControlMode.AUTOMATIC:
            return
        self.sweep_queue = list(sweep_positions(self.settings.valve))
        self.sweep_timer.start(int(self.settings.valve.sweep_dwell_s * 1000))
        self.sweep_changed.emit(True)
        self._sweep_tick()

    def set_sweep_dwell(self, dwell_s):
        valve = replace(self.settings.valve, sweep_dwell_s=dwell_s)
        self.settings = save_settings(self.store, replace(self.settings, valve=valve))

    def set_flow_target(self, setpoint_ml_s, channel):
        if self.mode is not ControlMode.AUTOMATIC:
            return
        self._abort_tuning()
        self.flow_setpoint = setpoint_ml_s
        self.flow_channel = channel
        self._restart_control()
        self.setpoint_changed.emit(setpoint_ml_s)
        self.correction_timer.start(self._control_interval_ms())
        self.control_step()

    def start_tuning(self, channel):
        if self.mode is not ControlMode.AUTOMATIC or self.session.latest is None:
            return
        self._abort_tuning()
        self.flow_setpoint = None
        self._restart_control()
        self.setpoint_changed.emit(None)
        self.tuning = start_tuning(self.link, self.session, self.settings, channel)
        if self.tuning is None:
            self.message.emit(NO_CALIBRATION_MESSAGE)
            return
        self.tuning_channel = channel
        self.tuning_changed.emit(self.tuning.phase)

    def _abort_tuning(self):
        if self.tuning is None:
            return
        self.tuning = None
        self.tuning_changed.emit(None)

    def _advance_tuning(self, update):
        phase = advance_tuning(self.link, self.session, self.settings, self.tuning, self.tuning_channel, update)
        if not self.tuning.finished:
            return
        if phase is TuningPhase.DONE:
            self.settings = save_control_gains(self.store, self.settings, self.tuning.gains)
            self.settings_changed.emit(self.settings)
        self.tuning = None
        self.tuning_changed.emit(phase)

    def live_readings(self, update):
        return live_readings(update, self.settings)

    def jog_steps(self, steps):
        jog_motor(self.link, steps)

    def jog_turns(self, turns):
        jog_motor_turns(self.link, self.settings, turns)

    def set_step_interval(self, interval_us):
        self.settings = change_step_interval(self.link, self.store, self.settings, interval_us)
        self.settings_changed.emit(self.settings)

    def sensor_comparison(self):
        return compare_flow_sensors(self.session, self.settings)

    def run_points(self):
        return run_points(self.session, self.settings)

    def calibration_table(self):
        return calibration_table(self.session, self.settings)

    def set_fluid(self, fluid):
        if fluid is self.settings.measurement.fluid:
            return
        self.settings = change_fluid(self.store, self.settings, fluid)
        self.session.set_fluid(fluid)
        self._restart_control()
        self._send_calibration()
        self.settings_changed.emit(self.settings)
        self.runs_changed.emit()

    def set_chart(self, chart):
        if chart == self.settings.chart:
            return
        self.settings = change_chart(self.store, self.settings, chart)

    def stop_motion(self):
        self._abort_tuning()
        stop_valve(self.link, self.session)

    def zero_position(self):
        zero_valve(self.link, self.session)

    def home_position(self):
        return home_valve(self.link, self.settings)

    def control_step(self):
        if self.session.latest is None or self.flow_setpoint is None or self.tuning is not None:
            return self.session.valve_position
        if self.settings.control.method is ControlMethod.PID:
            return self._pid_step()
        if self.flow_search is None:
            self.flow_search = start_flow_search(self.settings, self.flow_setpoint, self.flow_channel)
        return control_flow(self.link, self.session, self.settings, self.flow_search, self.flow_channel)

    def _pid_step(self):
        if self.pid is None:
            self.pid = start_pid(self.session, self.settings, self.flow_channel)
        return control_flow_pid(self.link, self.session, self.settings, self.pid, self.flow_setpoint, self.flow_channel)

    def latest_flow(self, channel):
        if self.session.latest is None:
            return None
        return measured_flow(self.session.latest, self.settings, channel)

    def assign_volume(self, number, volume_ml):
        assign_run_volume(self.session, self.recorder, number, volume_ml)
        self.runs_changed.emit()

    def export_table(self, path, headers, rows, delimiter):
        self.recorder.export_table(path, headers, rows, delimiter)
        self.message.emit(EXPORTED_MESSAGE)

    def assign_purpose(self, number, purpose):
        assign_run_purpose(self.session, self.recorder, number, purpose)
        self.runs_changed.emit()

    def assign_position(self, number, position):
        assign_run_position(self.session, self.recorder, number, position)
        self.runs_changed.emit()

    def discard_run(self, number):
        discard_run(self.session, self.recorder, number)
        self.runs_changed.emit()

    def discard_saved_run(self, number):
        model, formula = self.calibration_model, self.calibration_formula
        self.settings = discard_saved_run(self.store, self.settings, number, model, formula)
        self.settings_changed.emit(self.settings)

    def change_saved_run_purpose(self, number, purpose):
        model, formula = self.calibration_model, self.calibration_formula
        self.settings = change_saved_run_purpose(self.store, self.settings, number, purpose, model, formula)
        self.settings_changed.emit(self.settings)

    def set_calibration_model(self, model, formula):
        self.calibration_model = model
        self.calibration_formula = formula

    def calibration_fit(self, channel):
        try:
            return fit_channel(self.session, self.settings, channel, self.calibration_model, self.calibration_formula)
        except ExpressionError:
            return None

    def view_runs(self, purpose):
        return view_runs(self.session, self.settings, purpose)

    def has_calibration_runs(self):
        return bool(self.view_runs(RunPurpose.CALIBRATION))

    def calibration_points(self, channel):
        return calibration_pairs(self.session, channel, self.settings.measurement.fluid)

    def save_calibration(self, channel):
        fit = self.calibration_fit(channel)
        if fit is None:
            return
        runs = calibration_source_runs(self.session, self.settings)
        self.settings = save_calibration(self.store, self.settings, channel, fit, runs)
        self._send_calibration()
        self.settings_changed.emit(self.settings)

    def _send_calibration(self):
        if self.link is not None:
            self.link.update_calibration(self.settings)

    def valve_curve(self, channel):
        return characterize_valve(self.session, self.settings, channel)

    def load_firmware(self, settings=None):
        target = resolve_port(self.catalog, settings if settings is not None else self.settings)
        if not target.board.port:
            self.message.emit(NOT_FOUND_MESSAGE)
            return
        self.disconnect_board()
        self.firmware_thread = FirmwareThread(self.installer, target, self)
        self.firmware_thread.failed.connect(self._firmware_failed)
        self.firmware_thread.succeeded.connect(self._firmware_succeeded)
        self.firmware_thread.finished.connect(self._firmware_finished)
        self.firmware_busy.emit(True)
        self.firmware_thread.start()

    def shutdown(self):
        self.set_mode(ControlMode.MANUAL)
        self.sweep_timer.stop()
        self.disconnect_board()
        if self.recorder.is_recording:
            stop_recording(self.recorder)

    def _sweep_tick(self):
        if not self.sweep_queue:
            self._finish_sweep()
            return
        self.set_position(float(self.sweep_queue.pop(0)))

    def _finish_sweep(self):
        self.sweep_timer.stop()
        self.sweep_queue = []
        self.sweep_changed.emit(False)

    def _firmware_failed(self, text):
        self.message.emit(text)

    def _firmware_succeeded(self):
        self.message.emit(FIRMWARE_DONE_MESSAGE)
        self.connect_board()

    def _firmware_finished(self):
        self.firmware_busy.emit(False)

    def _poll(self):
        for update in poll_instrument(self.link, self.session, self.recorder):
            if self.tuning is not None:
                self._advance_tuning(update)
            self.updated.emit(update)
            if update.finished_run is not None:
                self.runs_changed.emit()
        self._refresh_state()
        if self.state is LinkState.LOST:
            self.timer.stop()
            self.link = None

    def _refresh_state(self):
        state = self.link.state if self.link is not None else LinkState.DISCONNECTED
        if state is not self.state:
            self.state = state
            self.state_changed.emit(state)
            if state is LinkState.READY and not self.is_simulated:
                self.home_position()
