from dataclasses import replace

import pytest

from needle_valve_instrument.application.ports import (
    InstrumentLink,
    LinkProvider,
    LinkState,
    PortCatalog,
    PortInfo,
    SessionRecorder,
    SettingsStore,
)
from needle_valve_instrument.application.use_cases.calibration import fit_channel
from needle_valve_instrument.application.use_cases.connection import connect_instrument, resolve_port
from needle_valve_instrument.application.use_cases.measurement import assign_run_volume, poll_instrument
from needle_valve_instrument.application.use_cases.motor import change_step_interval, jog_motor, jog_motor_turns
from needle_valve_instrument.application.use_cases.settings_management import save_calibration, save_settings
from needle_valve_instrument.application.use_cases.valve import control_flow, set_valve_position
from needle_valve_instrument.domain.calibration import CalibrationFit
from needle_valve_instrument.domain.exceptions import InvalidSettingsError
from needle_valve_instrument.domain.flow_control import FlowControlParameters
from needle_valve_instrument.domain.sample import Sample
from needle_valve_instrument.domain.session import MeasurementSession
from needle_valve_instrument.domain.settings import (
    SIMULATOR_PORT,
    BoardSettings,
    CalibrationSettings,
    ChannelCalibration,
    FlowChannel,
    InstrumentSettings,
    MeasurementSettings,
    PinSettings,
)


class MemoryLink(InstrumentLink):
    def __init__(self, samples=(), motion=True):
        self.samples = list(samples)
        self.motion = motion
        self.moves = []
        self.jogs = []
        self.intervals = []
        self.opened = None

    @property
    def state(self):
        return LinkState.READY

    @property
    def supports_valve_motion(self):
        return self.motion

    def open(self, settings):
        self.opened = settings

    def close(self):
        pass

    def poll(self):
        pending, self.samples = self.samples, []
        return pending

    def reset_counters(self):
        pass

    def move_valve(self, position):
        self.moves.append(position)

    def jog_motor(self, steps):
        self.jogs.append(steps)

    def set_step_interval(self, interval_us):
        self.intervals.append(interval_us)

    def stop_valve(self):
        pass

    def zero_valve(self):
        pass


class MemoryProvider(LinkProvider):
    def __init__(self, link):
        self.link = link

    def link_for(self, settings):
        return self.link


class MemoryCatalog(PortCatalog):
    def __init__(self, ports):
        self.ports = ports

    def available_ports(self):
        return self.ports


class MemoryStore(SettingsStore):
    def __init__(self):
        self.saved = None

    def load(self):
        return self.saved or InstrumentSettings()

    def save(self, settings):
        self.saved = settings


class MemoryRecorder(SessionRecorder):
    def __init__(self):
        self.samples = []
        self.runs = []

    @property
    def is_recording(self):
        return True

    def start(self, directory, settings):
        pass

    def stop(self):
        pass

    def record_sample(self, update):
        self.samples.append(update)

    def record_runs(self, runs):
        self.runs = list(runs)


def burst():
    return [Sample(t, 500, 400, pulses // 2, pulses) for t, pulses in ((0, 0), (500, 30), (1000, 60), (2000, 60))]


def session():
    return MeasurementSession(MeasurementSettings(run_quiet_ms=500, min_run_pulses=5))


def test_resolve_port_prefers_detected_board():
    catalog = MemoryCatalog([PortInfo("COM1", "Bluetooth", False), PortInfo("COM7", "Arduino Uno", True)])
    assert resolve_port(catalog, InstrumentSettings()).board.port == "COM7"


def test_resolve_port_keeps_configured_port_and_simulator():
    catalog = MemoryCatalog([PortInfo("COM1", "x", False), PortInfo("COM7", "Arduino Uno", True)])
    configured = replace(InstrumentSettings(), board=BoardSettings(port="COM1"))
    simulated = replace(InstrumentSettings(), board=BoardSettings(port=SIMULATOR_PORT))
    assert resolve_port(catalog, configured).board.port == "COM1"
    assert resolve_port(catalog, simulated).board.port == SIMULATOR_PORT


def test_connect_opens_link_with_resolved_settings():
    link = MemoryLink()
    catalog = MemoryCatalog([PortInfo("/dev/ttyACM0", "Arduino Uno", True)])
    opened, settings = connect_instrument(MemoryProvider(link), catalog, InstrumentSettings())
    assert opened is link
    assert link.opened.board.port == "/dev/ttyACM0"
    assert settings.board.port == "/dev/ttyACM0"


def test_poll_records_samples_and_runs():
    recorder = MemoryRecorder()
    current = session()
    updates = poll_instrument(MemoryLink(burst()), current, recorder)
    assert len(updates) == 4
    assert len(recorder.samples) == 4
    assert recorder.runs[0].reference_pulses == 60


def test_calibration_uses_only_runs_with_volume():
    recorder = MemoryRecorder()
    current = session()
    poll_instrument(MemoryLink(burst()), current, recorder)
    settings = InstrumentSettings()
    assert fit_channel(current, settings, FlowChannel.REFERENCE) is None
    assign_run_volume(current, recorder, 1, 10.0)
    assert fit_channel(current, settings, FlowChannel.REFERENCE).pulses_per_ml == pytest.approx(6.0)
    assert recorder.runs[0].volume_ml == 10.0


def test_invalid_settings_are_not_saved():
    store = MemoryStore()
    invalid = replace(InstrumentSettings(), pins=PinSettings(paddle=3, reference=3))
    with pytest.raises(InvalidSettingsError):
        save_settings(store, invalid)
    assert store.saved is None


def test_saving_calibration_only_touches_its_channel():
    store = MemoryStore()
    updated = save_calibration(store, InstrumentSettings(), FlowChannel.PADDLE, CalibrationFit(2.5, 0.1, 4))
    assert updated.calibration.paddle == ChannelCalibration(2.5, 0.1)
    assert updated.calibration.reference is None
    assert store.saved == updated


def test_manual_valve_only_records_position():
    link = MemoryLink(motion=False)
    current = session()
    assert set_valve_position(link, current, InstrumentSettings(), 4.0) == 4.0
    assert current.valve_position == 4.0
    assert link.moves == []


def test_motor_valve_receives_clamped_position():
    link = MemoryLink()
    set_valve_position(link, session(), InstrumentSettings(), 99.0)
    assert link.moves == [10]


def test_jog_turns_converts_to_steps():
    link = MemoryLink()
    jog_motor_turns(link, InstrumentSettings(), 0.25)
    assert link.jogs == [512]


def test_jog_is_ignored_without_motor():
    link = MemoryLink(motion=False)
    jog_motor(link, 10)
    assert link.jogs == []


def test_change_speed_saves_and_reaches_the_board():
    link = MemoryLink()
    store = MemoryStore()
    updated = change_step_interval(link, store, InstrumentSettings(), 1500)
    assert updated.valve.motor.step_interval_us == 1500
    assert store.saved == updated
    assert link.intervals == [1500]


def test_control_moves_valve_towards_setpoint():
    link = MemoryLink()
    current = session()
    current.set_valve_position(5.0)
    current.ingest(Sample(0, 500, 400, 0, 0))
    current.ingest(Sample(1000, 500, 400, 0, 10))
    calibration = CalibrationSettings(reference=ChannelCalibration(5.0))
    settings = replace(InstrumentSettings(), calibration=calibration)
    parameters = FlowControlParameters(4.0, 0.5, 0.1)
    assert control_flow(link, current, settings, parameters, FlowChannel.REFERENCE) == pytest.approx(6.0)
    assert link.moves == [pytest.approx(6.0)]


def test_control_waits_while_motor_moves():
    link = MemoryLink()
    current = session()
    current.set_valve_position(5.0)
    current.ingest(Sample(0, 500, 400, 0, 0, 5.0, True))
    settings = replace(InstrumentSettings(), calibration=CalibrationSettings(reference=ChannelCalibration(5.0)))
    assert control_flow(link, current, settings, FlowControlParameters(4.0, 0.5, 0.1), FlowChannel.REFERENCE) == 5.0
    assert link.moves == []
