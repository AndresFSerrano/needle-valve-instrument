from dataclasses import replace

from PySide6.QtCore import QObject, QThread, QTimer, Signal

from needle_valve_instrument.application.ports import LinkState
from needle_valve_instrument.application.use_cases.calibration import calibration_pairs, fit_channel
from needle_valve_instrument.application.use_cases.connection import (
    available_ports,
    connect_instrument,
    disconnect_instrument,
    resolve_port,
)
from needle_valve_instrument.application.use_cases.firmware import install_firmware
from needle_valve_instrument.application.use_cases.measurement import (
    assign_run_position,
    assign_run_volume,
    discard_run,
    live_readings,
    poll_instrument,
    reset_counters,
    start_recording,
    stop_recording,
)
from needle_valve_instrument.application.use_cases.motor import change_step_interval, jog_motor, jog_motor_turns
from needle_valve_instrument.application.use_cases.sensor_comparison import compare_flow_sensors
from needle_valve_instrument.application.use_cases.settings_management import (
    load_settings,
    save_calibration,
    save_settings,
)
from needle_valve_instrument.application.use_cases.valve import (
    characterize_valve,
    control_flow,
    measured_flow,
    set_valve_position,
    stop_valve,
    zero_valve,
)
from needle_valve_instrument.domain.exceptions import FirmwareInstallError, LinkError
from needle_valve_instrument.domain.session import MeasurementSession
from needle_valve_instrument.domain.valve import sweep_positions

POLL_INTERVAL_MS = 40
NOT_FOUND_MESSAGE = "No se encontró la placa"
PORT_BUSY_MESSAGE = "No se pudo abrir el puerto"
FIRMWARE_DONE_MESSAGE = "Programa cargado"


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
        self.timer = QTimer(self)
        self.timer.setInterval(POLL_INTERVAL_MS)
        self.timer.timeout.connect(self._poll)
        self.sweep_queue = []
        self.sweep_timer = QTimer(self)
        self.sweep_timer.timeout.connect(self._sweep_tick)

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
        self.settings_changed.emit(self.settings)
        self.timer.start()
        self._refresh_state()

    def disconnect_board(self):
        self.timer.stop()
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
        self.sweep_queue = list(sweep_positions(self.settings.valve))
        self.sweep_timer.start(int(self.settings.valve.sweep_dwell_s * 1000))
        self.sweep_changed.emit(True)
        self._sweep_tick()

    def set_sweep_dwell(self, dwell_s):
        valve = replace(self.settings.valve, sweep_dwell_s=dwell_s)
        self.settings = save_settings(self.store, replace(self.settings, valve=valve))

    def set_flow_setpoint(self, value):
        self.setpoint_changed.emit(value)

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

    def stop_motion(self):
        stop_valve(self.link)

    def zero_position(self):
        zero_valve(self.link, self.session)

    def control_step(self, parameters, channel):
        if self.session.latest is None:
            return self.session.valve_position
        return control_flow(self.link, self.session, self.settings, parameters, channel)

    def latest_flow(self, channel):
        if self.session.latest is None:
            return None
        return measured_flow(self.session.latest, self.settings, channel)

    def assign_volume(self, number, volume_ml):
        assign_run_volume(self.session, self.recorder, number, volume_ml)
        self.runs_changed.emit()

    def assign_position(self, number, position):
        assign_run_position(self.session, self.recorder, number, position)
        self.runs_changed.emit()

    def discard_run(self, number):
        discard_run(self.session, self.recorder, number)
        self.runs_changed.emit()

    def calibration_fit(self, channel):
        return fit_channel(self.session, self.settings, channel)

    def calibration_points(self, channel):
        return calibration_pairs(self.session, channel)

    def save_calibration(self, channel):
        fit = self.calibration_fit(channel)
        if fit is None:
            return
        self.settings = save_calibration(self.store, self.settings, channel, fit)
        self.settings_changed.emit(self.settings)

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
