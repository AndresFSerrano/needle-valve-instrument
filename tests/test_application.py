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
from needle_valve_instrument.application.use_cases.sensor_comparison import run_points
from needle_valve_instrument.application.use_cases.settings_management import (
    change_fluid,
    change_saved_run_purpose,
    discard_saved_run,
    save_calibration,
    save_control_gains,
    save_settings,
)
from needle_valve_instrument.application.use_cases.valve import (
    advance_tuning,
    control_flow,
    control_flow_pid,
    home_valve,
    set_valve_position,
    start_flow_search,
    start_pid,
    start_tuning,
)
from needle_valve_instrument.domain.calibration import CalibrationFit
from needle_valve_instrument.domain.calibration_model import CalibrationModel
from needle_valve_instrument.domain.exceptions import InvalidSettingsError
from needle_valve_instrument.domain.pid import PidGains
from needle_valve_instrument.domain.sample import Sample
from needle_valve_instrument.domain.session import MeasurementSession
from needle_valve_instrument.domain.settings import (
    SIMULATOR_PORT,
    BoardSettings,
    CalibrationRun,
    CalibrationSettings,
    ChannelCalibration,
    ControlSettings,
    FlowChannel,
    Fluid,
    FluidCalibrations,
    InstrumentSettings,
    MeasurementSettings,
    PinSettings,
    RunPurpose,
    ValveSettings,
)
from needle_valve_instrument.domain.step_tuning import TuningPhase


class MemoryLink(InstrumentLink):
    def __init__(self, samples=(), motion=True):
        self.samples = list(samples)
        self.motion = motion
        self.moves = []
        self.jogs = []
        self.intervals = []
        self.homed = False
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

    def home_valve(self):
        self.homed = True

    def update_calibration(self, settings):
        self.calibration_settings = settings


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

    def export_table(self, path, headers, rows, delimiter):
        self.exported = (path, headers, rows, delimiter)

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


def test_valve_without_motion_only_records_position():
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
    settings = replace(InstrumentSettings(), calibrations=FluidCalibrations(liquid=calibration))
    search = start_flow_search(settings, 4.0, FlowChannel.REFERENCE)
    assert control_flow(link, current, settings, search, FlowChannel.REFERENCE) == pytest.approx(7.5)
    assert link.moves == [pytest.approx(7.5)]


def test_control_needs_the_sensor_calibration():
    assert start_flow_search(InstrumentSettings(), 4.0, FlowChannel.REFERENCE) is None


def test_control_waits_while_motor_moves():
    link = MemoryLink()
    current = session()
    current.set_valve_position(5.0)
    current.ingest(Sample(0, 500, 400, 0, 0, 5.0, True))
    calibrations = FluidCalibrations(CalibrationSettings(reference=ChannelCalibration(5.0)))
    settings = replace(InstrumentSettings(), calibrations=calibrations)
    search = start_flow_search(settings, 4.0, FlowChannel.REFERENCE)
    assert control_flow(link, current, settings, search, FlowChannel.REFERENCE) == 5.0
    assert link.moves == []


def test_each_fluid_keeps_its_own_runs_and_calibration():
    store = MemoryStore()
    current = session()
    current.ingest(Sample(0, 500, 400, 0, 0))
    current.ingest(Sample(100, 500, 400, 0, 300))
    current.ingest(Sample(5000, 500, 400, 0, 300))
    current.assign_volume(1, 60.0)
    settings = InstrumentSettings()
    fit = fit_channel(current, settings, FlowChannel.REFERENCE)
    settings = save_calibration(store, settings, FlowChannel.REFERENCE, fit)
    assert settings.calibration.reference.pulses_per_ml == pytest.approx(5.0)
    gas = change_fluid(store, settings, Fluid.GAS)
    current.set_fluid(Fluid.GAS)
    assert gas.calibration == CalibrationSettings()
    assert fit_channel(current, gas, FlowChannel.REFERENCE) is None
    current.ingest(Sample(5100, 500, 400, 0, 330))
    current.ingest(Sample(9000, 500, 400, 0, 330))
    assert [run.fluid for run in current.runs] == [Fluid.LIQUID, Fluid.GAS]
    assert gas.calibrations.liquid.reference.pulses_per_ml == pytest.approx(5.0)
    points = run_points(current, gas)
    assert points[0].reference_flow is not None
    assert points[1].reference_flow is None


def test_test_runs_are_checked_against_the_calibration_but_left_out_of_the_fit():
    current = session()
    for t_ms, pulses in ((0, 0), (100, 300), (5000, 300), (5100, 600), (9000, 600)):
        current.ingest(Sample(t_ms, 500, 400, 0, pulses))
    current.assign_volume(1, 60.0)
    current.assign_volume(2, 50.0)
    current.assign_purpose(2, RunPurpose.TEST)
    fit = fit_channel(current, InstrumentSettings(), FlowChannel.REFERENCE)
    assert fit.pulses_per_ml == pytest.approx(5.0)
    assert fit.points == 1


def test_saved_calibration_runs_can_be_discarded_or_turned_into_tests():
    runs = tuple(
        CalibrationRun(number, 4.0, 0, pulses, volume)
        for number, volume, pulses in (
            (1, 20.0, 25),
            (2, 40.0, 125),
            (3, 60.0, 225),
            (4, 60.0, 400),
        )
    )
    calibration = CalibrationSettings(reference=ChannelCalibration(5.0, 0.1, runs))
    settings = replace(InstrumentSettings(), calibrations=FluidCalibrations(calibration))
    store = MemoryStore()
    cleaned = discard_saved_run(store, settings, 4, CalibrationModel.LINEAR, "")
    reference = cleaned.calibration.reference
    assert [run.number for run in reference.runs] == [1, 2, 3]
    assert reference.coefficients == pytest.approx((-75.0, 5.0))
    tested = change_saved_run_purpose(store, settings, 4, RunPurpose.TEST, CalibrationModel.LINEAR, "")
    assert tested.calibration.reference.coefficients == pytest.approx((-75.0, 5.0))
    assert tested.calibration.reference.runs[3].purpose is RunPurpose.TEST


def calibrated_settings(control=None):
    calibrations = FluidCalibrations(CalibrationSettings(reference=ChannelCalibration(5.0)))
    return replace(InstrumentSettings(), calibrations=calibrations, control=control or ControlSettings())


def session_at(position, flow_ml_s=0.0, t_ms=1000):
    current = session()
    for elapsed_ms in range(0, t_ms, 100):
        current.ingest(Sample(elapsed_ms, 500, 400, 0, round(flow_ml_s * 5.0 * elapsed_ms / 1000), position, False))
    current.ingest(Sample(t_ms, 500, 400, 0, round(flow_ml_s * 5.0 * t_ms / 1000), position, True))
    return current


def test_pid_commands_the_valve_while_it_moves_and_waits_for_a_fresh_reading():
    link = MemoryLink()
    settings = calibrated_settings(ControlSettings(kp=2.0, ti_s=None))
    current = session_at(5.0, flow_ml_s=2.0)
    pid = start_pid(current, settings, FlowChannel.REFERENCE)
    assert control_flow_pid(link, current, settings, pid, 4.0, FlowChannel.REFERENCE) == pytest.approx(5.4)
    assert control_flow_pid(link, current, settings, pid, 4.0, FlowChannel.REFERENCE) == pytest.approx(5.4)
    assert link.moves == [pytest.approx(5.4)]


def test_pid_needs_the_sensor_calibration():
    assert start_pid(session(), InstrumentSettings(), FlowChannel.REFERENCE) is None


def test_tuning_needs_calibration_and_starts_holding_the_opening():
    link = MemoryLink()
    assert start_tuning(link, session_at(5.0), InstrumentSettings(), FlowChannel.REFERENCE) is None
    tuning = start_tuning(link, session_at(0.5), calibrated_settings(), FlowChannel.REFERENCE)
    assert tuning.opening == 30.0
    assert link.moves == [pytest.approx(3.0)]


def test_tuning_moves_the_valve_when_the_flow_settles():
    link = MemoryLink()
    current = session_at(5.0, flow_ml_s=2.0)
    settings = calibrated_settings()
    tuning = start_tuning(link, current, settings, FlowChannel.REFERENCE)
    pulses = 10
    for t_ms in range(1100, 9000, 100):
        pulses += 1
        update = current.ingest(Sample(t_ms, 500, 400, 0, pulses, 5.0, False))
        advance_tuning(link, current, settings, tuning, FlowChannel.REFERENCE, update)
    assert tuning.phase is TuningPhase.STEPPING
    assert link.moves[-1] == pytest.approx(7.0)


def test_tuned_gains_are_saved():
    store = MemoryStore()
    saved = save_control_gains(store, InstrumentSettings(), PidGains(1.5, 3.0, 0.0))
    assert (saved.control.kp, saved.control.ti_s, saved.control.td_s) == (1.5, 3.0, 0.0)
    assert store.saved == saved


def test_home_valve_skips_the_zero_search_when_it_is_turned_off():
    link = MemoryLink()
    off = replace(InstrumentSettings(), valve=ValveSettings(find_zero=False))
    assert home_valve(link, off) is False
    assert link.homed is False
    assert home_valve(link, InstrumentSettings()) is True
    assert link.homed is True


def test_yf_s201_flow_uses_its_calibration_or_the_datasheet():
    from types import SimpleNamespace

    from needle_valve_instrument.application.use_cases.measurement import live_readings
    from needle_valve_instrument.domain.flow_rate import PulseRates
    from needle_valve_instrument.domain.settings import (
        CalibrationSettings,
        ChannelCalibration,
        FluidCalibrations,
        InstrumentSettings,
    )

    update = SimpleNamespace(sample=Sample(0, 0, 0, 0, 0), rates=PulseRates(hall_hz=90.0))
    nominal = live_readings(update, InstrumentSettings())
    assert nominal.hall_ml_s == pytest.approx(200.0)
    calibrated = replace(
        InstrumentSettings(),
        calibrations=FluidCalibrations(CalibrationSettings(hall=ChannelCalibration(0.3))),
    )
    assert live_readings(update, calibrated).hall_ml_s == pytest.approx(300.0)
