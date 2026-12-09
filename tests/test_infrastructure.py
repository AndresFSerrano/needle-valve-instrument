import json
from dataclasses import replace

import pytest
from openpyxl import load_workbook

from needle_valve_instrument.application.ports import LinkState
from needle_valve_instrument.domain.exceptions import LinkError
from needle_valve_instrument.domain.sample import HomingState
from needle_valve_instrument.domain.settings import (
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
    FrontPanelSettings,
    HomeSwitchSettings,
    InstrumentSettings,
    MeasurementSettings,
    MotorSettings,
    PinSettings,
    RunPurpose,
    ValveSettings,
)
from needle_valve_instrument.domain.valve import (
    end_zone_steps,
    homing_backoff_steps,
    steps_per_turn,
    travel_steps,
)
from needle_valve_instrument.infrastructure import serial_instrument_link
from needle_valve_instrument.infrastructure.csv_session_recorder import CsvSessionRecorder
from needle_valve_instrument.infrastructure.json_settings_store import JsonSettingsStore
from needle_valve_instrument.infrastructure.serial_instrument_link import (
    SerialInstrumentLink,
    calibration_line,
    configuration_line,
    panel_line,
    parse_sample_line,
)
from needle_valve_instrument.infrastructure.simulated_instrument_link import SimulatedInstrumentLink
from needle_valve_instrument.infrastructure.table_export import export_table


class FakeSerial:
    def __init__(self, *_args, **_kwargs):
        self.incoming = b""
        self.written = []

    @property
    def in_waiting(self):
        return len(self.incoming)

    def read(self, size):
        data, self.incoming = self.incoming[:size], self.incoming[size:]
        return data

    def write(self, data):
        self.written.append(data.decode("ascii"))

    def close(self):
        pass


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def motor_settings(actuator=ActuatorKind.STEP_DIR):
    return replace(
        InstrumentSettings(),
        board=BoardSettings(port="COM9"),
        valve=ValveSettings(actuator=actuator, motor=MotorSettings(steps_per_revolution=200)),
    )


def open_link(settings):
    clock = Clock()
    connection = FakeSerial()
    link = SerialInstrumentLink(serial_factory=_factory(connection), clock=clock)
    link.open(settings)
    connection.written.clear()
    return link, connection, clock


def test_open_greets_the_board_after_a_blank_line():
    connection = FakeSerial()
    link = SerialInstrumentLink(serial_factory=_factory(connection), clock=Clock())
    link.open(motor_settings())
    assert connection.written == ["\nWHO?\n"]


def _factory(connection):
    def build(*_args, **_kwargs):
        return connection

    return build


def test_configuration_line_carries_pins_and_driver():
    assert configuration_line(motor_settings()) == "CFG 2 3 0 1 1 8 9 10 11 2441 2 4 5 0 12 -1"
    quadrature = replace(motor_settings(), encoder=EncoderSettings(kind=EncoderKind.QUADRATURE))
    assert configuration_line(quadrature).split()[-6:-3] == ["1", "4", "5"]
    assert configuration_line(motor_settings(ActuatorKind.FOUR_PHASE)).split()[5] == "2"


def test_parse_sample_without_valve_has_no_position():
    no_encoder = InstrumentSettings(encoder=EncoderSettings(kind=EncoderKind.NONE))
    sample = parse_sample_line("S 1000 512 400 7 9 0 0 0 0 0", no_encoder)
    assert sample.encoder_counts is None
    assert sample.t_ms == 1000
    assert sample.paddle_pulses == 7
    assert sample.reference_pulses == 9
    assert sample.valve_position is None


def test_parse_motor_sample_converts_steps_to_position():
    sample = parse_sample_line("S 1000 512 400 7 9 5120 2 40 0 0", InstrumentSettings())
    assert sample.valve_position == pytest.approx(10)
    assert sample.valve_moving is True
    assert sample.motor_steps == 5120
    assert sample.encoder_counts == 40


@pytest.mark.parametrize("line", ["", "S 1 2", "S a b c d e f g", "t_ms\tA0\tA1\tpaddle\tyf", "READY"])
def test_parse_rejects_other_lines(line):
    assert parse_sample_line(line, InstrumentSettings()) is None


def test_handshake_sends_configuration_and_becomes_ready():
    settings = motor_settings()
    link, connection, _ = open_link(settings)
    assert link.state is LinkState.CONNECTING
    connection.incoming = b"HELLO needle-valve-instrument 1\r\n"
    assert link.poll() == []
    assert connection.written == [configuration_line(settings) + "\n"]
    connection.incoming = b"READY\r\nS 100 1 2 3 4 0 1 0 0 0\r\nS 20"
    samples = link.poll()
    assert link.state is LinkState.READY
    assert [sample.t_ms for sample in samples] == [100]
    travel = travel_steps(settings.valve)
    assert connection.written[-3:] == [
        f"LIM {travel} {end_zone_steps(settings.valve)}\n",
        "PNL -1 -1 -1 -1 0 0 0\n",
        "CAL 0 0 0\n",
    ]
    assert end_zone_steps(settings.valve) == round(0.03 * travel)
    connection.incoming = b"0 1 2 3 4 0 1 0 0 0\r\n"
    assert [sample.t_ms for sample in link.poll()] == [200]


def test_silent_board_reports_no_response():
    link, connection, clock = open_link(motor_settings())
    clock.now = 3.0
    link.poll()
    assert connection.written == ["\nWHO?\n"]
    clock.now = 7.0
    link.poll()
    assert link.state is LinkState.NO_RESPONSE


def test_board_that_answers_late_recovers():
    link, connection, clock = open_link(motor_settings())
    clock.now = 7.0
    link.poll()
    connection.incoming = b"READY\r\n"
    link.poll()
    assert link.state is LinkState.READY


def test_move_valve_sends_absolute_steps():
    link, connection, _ = open_link(motor_settings())
    link.move_valve(5)
    assert connection.written == ["MOV 250\n"]


def test_jog_and_speed_send_their_commands():
    link, connection, _ = open_link(motor_settings())
    link.jog_motor(-25)
    link.set_step_interval(1200)
    assert connection.written == ["JOG -25\n", "SPD 1200\n"]


def test_motor_sample_keeps_steps():
    assert parse_sample_line("S 1 2 3 4 5 -40 1 7 0 0", InstrumentSettings()).motor_steps == -40


def test_open_link_supports_motion():
    link, _, _ = open_link(motor_settings(ActuatorKind.FOUR_PHASE))
    assert link.supports_valve_motion is True


def test_settings_saved_with_removed_options_fall_back_to_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"valve": {"actuator": "manual", "turns": 3.0}, "encoder": {"kind": "old"}}', encoding="utf-8")
    loaded = JsonSettingsStore(path).load()
    assert loaded.valve.actuator is ActuatorKind.FOUR_PHASE
    assert loaded.valve.turns == 3.0
    assert loaded.encoder.kind is EncoderKind.SINGLE_CHANNEL


def test_open_failure_raises_link_error():
    def failing(*_args, **_kwargs):
        raise OSError("busy")

    link = SerialInstrumentLink(serial_factory=failing)
    with pytest.raises(LinkError):
        link.open(motor_settings())


def test_lost_port_is_reported():
    link, connection, _ = open_link(motor_settings())

    def failing_read(_size):
        raise OSError("gone")

    connection.incoming = b"x"
    connection.read = failing_read
    assert link.poll() == []
    assert link.state is LinkState.LOST


def test_settings_round_trip(tmp_path):
    store = JsonSettingsStore(tmp_path / "nested" / "settings.json")
    gas_runs = (CalibrationRun(9, 16.3, 0, 330, 60.0, RunPurpose.TEST),)
    settings = replace(
        motor_settings(ActuatorKind.FOUR_PHASE),
        measurement=MeasurementSettings(run_channel=FlowChannel.PADDLE, fluid=Fluid.GAS),
        calibrations=FluidCalibrations(gas=CalibrationSettings(reference=ChannelCalibration(5.5, 0.1, gas_runs))),
    )
    store.save(settings)
    assert store.load() == settings


def test_control_settings_are_shared_and_round_trip(tmp_path):
    shared_path = tmp_path / "repo" / "instrument.json"
    store = JsonSettingsStore(tmp_path / "pc" / "settings.json", shared_path)
    settings = replace(InstrumentSettings(), control=ControlSettings(ControlMethod.PID, 1.5, 3.0, 0.5, 1.0, 15.0))
    store.save(settings)
    shared = json.loads(shared_path.read_text(encoding="utf-8"))
    assert shared["control"]["method"] == "pid"
    assert "control" not in json.loads(store.path.read_text(encoding="utf-8"))
    assert store.load() == settings


def test_missing_settings_file_gives_defaults(tmp_path):
    assert JsonSettingsStore(tmp_path / "none.json").load() == InstrumentSettings()


def test_calibration_goes_to_the_shared_file_and_the_port_stays_on_the_machine(tmp_path):
    shared_path = tmp_path / "repo" / "config" / "instrument.json"
    store = JsonSettingsStore(tmp_path / "pc" / "settings.json", shared_path)
    settings = replace(
        motor_settings(),
        measurement=MeasurementSettings(fluid=Fluid.GAS),
        calibrations=FluidCalibrations(CalibrationSettings(reference=ChannelCalibration(4.87, 0.1))),
    )
    store.save(settings)
    shared = json.loads(shared_path.read_text(encoding="utf-8"))
    machine = json.loads(store.path.read_text(encoding="utf-8"))
    assert shared["calibrations"]["liquid"]["reference"]["pulses_per_ml"] == 4.87
    assert "port" not in shared["board"]
    assert "units" not in shared
    assert machine == {
        "board": {"port": "COM9"},
        "storage": {"arduino_cli_path": ""},
        "measurement": {"fluid": "gas"},
        "units": {"volume": "ml", "time": "s"},
        "chart": {"y_fixed": False, "y_min": 0.0, "y_max": 10.0},
    }
    other_machine = JsonSettingsStore(tmp_path / "mac" / "settings.json", shared_path).load()
    assert other_machine.calibrations == settings.calibrations
    assert other_machine.board.port == ""
    assert other_machine.measurement.fluid is Fluid.LIQUID


def test_machine_file_with_everything_still_loads_without_shared_file(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(
        '{"board": {"port": "COM3"}, "calibrations": {"gas": {"reference": {"pulses_per_ml": 5.05}}}}',
        encoding="utf-8",
    )
    loaded = JsonSettingsStore(path).load()
    assert loaded.board.port == "COM3"
    assert loaded.calibrations.gas.reference.pulses_per_ml == 5.05


def test_recorder_writes_samples_and_rewrites_runs(tmp_path):
    from needle_valve_instrument.domain.runs import FlowRun
    from needle_valve_instrument.domain.sample import Sample
    from needle_valve_instrument.domain.session import MeasurementSession

    recorder = CsvSessionRecorder()
    recorder.start(tmp_path / "datos", InstrumentSettings(valve=ValveSettings(positions=7)))
    session = MeasurementSession(MeasurementSettings())
    recorder.record_sample(session.ingest(Sample(0, 1, 2, 3, 4)))
    recorder.record_runs([FlowRun(1, 0, 1.0, 3, 4)])
    recorder.record_runs([FlowRun(1, 0, 1.0, 3, 4, volume_ml=10.0)])
    recorder.stop()
    runs_file = next((tmp_path / "datos").glob("corridas_*.csv"))
    samples_file = next((tmp_path / "datos").glob("muestras_*.csv"))
    assert len(runs_file.read_text(encoding="utf-8").strip().splitlines()) == 2
    assert "10.0" in runs_file.read_text(encoding="utf-8")
    assert len(samples_file.read_text(encoding="utf-8").strip().splitlines()) == 2
    frozen = next((tmp_path / "datos").glob("configuracion_*.json"))
    assert '"positions": 7' in frozen.read_text(encoding="utf-8")


def test_simulated_recording_is_marked_in_file_names(tmp_path):
    from needle_valve_instrument.domain.settings import SIMULATOR_PORT

    recorder = CsvSessionRecorder()
    recorder.start(tmp_path, InstrumentSettings(board=BoardSettings(port=SIMULATOR_PORT)))
    recorder.record_runs([])
    recorder.stop()
    names = sorted(path.name.split("_")[0] for path in tmp_path.iterdir())
    assert names == ["simulado", "simulado", "simulado"]


def test_recorder_is_silent_when_not_recording(tmp_path):
    recorder = CsvSessionRecorder()
    recorder.record_runs([])
    assert recorder.is_recording is False


def test_simulator_produces_runs_related_to_valve():
    clock = Clock()
    link = SimulatedInstrumentLink(clock=clock)
    link.open(InstrumentSettings())
    clock.now = 5.0
    samples = link.poll()
    assert len(samples) == 51
    assert samples[-1].reference_pulses > samples[-1].paddle_pulses > 0
    link.move_valve(10)
    clock.now = 12.0
    assert link.poll()[-1].valve_position == pytest.approx(10)


def test_simulator_flow_follows_valve_without_pauses():
    clock = Clock()
    link = SimulatedInstrumentLink(clock=clock)
    link.open(InstrumentSettings())
    clock.now = 20.0
    samples = link.poll()
    per_second = [samples[index + 10].reference_pulses - samples[index].reference_pulses for index in range(0, 190, 10)]
    assert min(per_second) > 0
    link.move_valve(0)
    clock.now = 45.0
    closed = link.poll()
    assert closed[-1].reference_pulses == closed[-20].reference_pulses


def test_simulator_flow_lags_behind_the_valve():
    clock = Clock()
    link = SimulatedInstrumentLink(clock=clock)
    link.open(InstrumentSettings())
    before = link.lagged_flow
    link.position = link.target = 10.0
    clock.now = 0.4
    link.poll()
    assert link.lagged_flow == pytest.approx(before)
    clock.now = 2.5
    link.poll()
    reached = (link.lagged_flow - before) / (link._valve_flow() - before)
    assert reached == pytest.approx(0.63, abs=0.05)
    clock.now = 15.0
    link.poll()
    assert link.lagged_flow == pytest.approx(link._valve_flow(), rel=0.01)


def test_without_motor_the_board_gets_no_actuator_and_the_valve_does_not_move():
    settings = replace(InstrumentSettings(), valve=ValveSettings(actuator=ActuatorKind.NONE))
    assert configuration_line(settings).split()[5] == "0"
    link, _, _ = open_link(settings)
    assert link.supports_valve_motion is False


def test_connected_parts_round_trip_and_empty_calibrations_are_dropped(tmp_path):
    store = JsonSettingsStore(tmp_path / "settings.json")
    settings = replace(
        InstrumentSettings(),
        pins=PinSettings(paddle_connected=False),
        valve=ValveSettings(actuator=ActuatorKind.NONE),
        calibrations=FluidCalibrations(
            CalibrationSettings(paddle=ChannelCalibration(0.0, 0.0), reference=ChannelCalibration(5.03))
        ),
    )
    store.save(settings)
    loaded = store.load()
    assert loaded.pins.paddle_connected is False
    assert loaded.valve.actuator is ActuatorKind.NONE
    assert loaded.calibration == CalibrationSettings(reference=ChannelCalibration(5.03))
    assert loaded.calibrations.gas == CalibrationSettings()


def test_simulator_without_valve_sends_samples_without_position():
    clock = Clock()
    link = SimulatedInstrumentLink(clock=clock)
    link.open(replace(InstrumentSettings(), valve=ValveSettings(actuator=ActuatorKind.NONE)))
    clock.now = 2.0
    samples = link.poll()
    assert samples[-1].valve_position is None
    assert samples[-1].reference_pulses > 0
    assert link.supports_valve_motion is False


def test_old_settings_keep_their_calibration_as_liquid(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"calibration": {"reference": {"pulses_per_ml": 5.03}}}', encoding="utf-8")
    loaded = JsonSettingsStore(path).load()
    assert loaded.measurement.fluid is Fluid.LIQUID
    assert loaded.calibrations.liquid.reference == ChannelCalibration(5.03)
    assert loaded.calibrations.gas == CalibrationSettings()


def test_table_exports_to_csv_with_any_separator_and_to_excel_with_numbers(tmp_path):
    headers = ["#", "Volumen (mL)", "Uso"]
    rows = [["9", "60,0", "Calibración"], ["10", "—", "Prueba"]]
    export_table(tmp_path / "coma.csv", headers, rows, ",")
    assert (tmp_path / "coma.csv").read_text(encoding="utf-8-sig").splitlines()[1] == "9,60.0,Calibración"
    export_table(tmp_path / "punto_y_coma.csv", headers, rows, ";")
    assert (tmp_path / "punto_y_coma.csv").read_text(encoding="utf-8-sig").splitlines()[1] == "9;60,0;Calibración"
    export_table(tmp_path / "tabla.xlsx", headers, rows, ";")
    sheet = load_workbook(tmp_path / "tabla.xlsx").active
    assert [cell.value for cell in sheet[2]] == [9, 60.0, "Calibración"]
    assert sheet["B3"].value == "—"


def home_switch_settings(pin=12):
    return replace(motor_settings(), home_switch=HomeSwitchSettings(True, pin))


def test_configuration_line_carries_home_switch():
    assert configuration_line(home_switch_settings()).split()[-3:] == ["1", "12", "-1"]


def test_parse_sample_reads_switch_and_homing():
    sample = parse_sample_line("S 1 2 3 4 5 0 1 0 2 2", home_switch_settings())
    assert sample.switch_pressed is True
    assert sample.homing is HomingState.FOUND


def test_home_valve_sends_travel_with_margin():
    link, connection, _ = open_link(home_switch_settings())
    link.home_valve()
    backoff = homing_backoff_steps(home_switch_settings().valve)
    assert connection.written == [f"HOM 600 4 {backoff}\n"]


def test_home_valve_backs_off_a_quarter_turn_before_closing():
    valve = home_switch_settings().valve
    assert homing_backoff_steps(valve) == round(steps_per_turn(valve) / 4)


def test_simulator_finds_zero_at_the_switch():
    clock = Clock()
    link = SimulatedInstrumentLink(clock=clock)
    link.open(home_switch_settings())
    link.home_valve()
    clock.now = 10.0
    samples = link.poll()
    assert samples[-1].homing is HomingState.FOUND
    assert samples[-1].valve_position == 0


class _PortWatcher:
    opened = []

    def __init__(self, baudrate, timeout):
        self.baudrate = baudrate
        self.timeout = timeout
        self.port = None
        self.dtr = True

    def open(self):
        _PortWatcher.opened.append((self.port, self.baudrate, self.dtr))


def test_board_is_opened_without_resetting_it(monkeypatch):
    monkeypatch.setattr(serial_instrument_link.serial, "Serial", _PortWatcher)
    _PortWatcher.opened = []
    connection = serial_instrument_link.open_without_reset("COM3", 115200, 0)
    assert _PortWatcher.opened == [("COM3", 115200, False)]
    assert connection.timeout == 0


def front_settings():
    settings = motor_settings()
    return replace(
        settings,
        pins=replace(settings.pins, hall=5, hall_connected=True),
        blower=BlowerSettings(connected=True, pwm_pin=6, knob_channel=2),
        front_panel=FrontPanelSettings(display_connected=True, valve_knob_connected=True, valve_knob_channel=3),
    )


def test_panel_line_carries_hall_blower_valve_knob_and_display():
    assert panel_line(front_settings()) == "PNL 5 6 2 3 1 0 0"


def test_panel_line_leaves_out_the_valve_knob_without_a_valve():
    settings = replace(front_settings(), valve=ValveSettings(actuator=ActuatorKind.NONE))
    assert panel_line(settings) == "PNL 5 6 2 -1 1 0 0"


def test_panel_line_flags_an_inverted_valve_knob():
    settings = front_settings()
    settings = replace(settings, front_panel=replace(settings.front_panel, valve_knob_inverted=True))
    assert panel_line(settings) == "PNL 5 6 2 3 1 0 1"


def test_old_button_keys_still_load(tmp_path):
    shared = tmp_path / "instrument.json"
    shared.write_text(
        '{"front_panel": {"display_connected": true, "buttons_connected": true, "open_pin": 7, "close_pin": 17}}',
        encoding="utf-8",
    )
    loaded = JsonSettingsStore(tmp_path / "settings.json", shared).load()
    assert loaded.front_panel == FrontPanelSettings(display_connected=True)


def test_calibration_line_sends_pulses_per_liter_and_the_nominal_hall_factor():
    settings = front_settings()
    reference = ChannelCalibration(pulses_per_ml=5.0514)
    calibrations = settings.calibrations.with_fluid(Fluid.LIQUID, CalibrationSettings(reference=reference), True)
    settings = replace(settings, calibrations=calibrations)
    assert calibration_line(settings) == "CAL 450 0 5051"


def test_parse_sample_reads_hall_pulses_and_blower():
    sample = parse_sample_line("S 100 1 2 3 4 0 1 0 0 0 42 255", front_settings())
    assert sample.hall_pulses == 42
    assert sample.blower_percent == 100


def test_parse_sample_from_older_firmware_has_no_hall_or_blower():
    sample = parse_sample_line("S 100 1 2 3 4 0 1 0 0 0", front_settings())
    assert sample.hall_pulses == 0
    assert sample.blower_percent is None


def test_front_panel_settings_round_trip(tmp_path):
    store = JsonSettingsStore(tmp_path / "settings.json")
    settings = front_settings()
    store.save(settings)
    loaded = store.load()
    assert loaded.blower == settings.blower
    assert loaded.front_panel == settings.front_panel
    assert loaded.pins.hall_connected


def test_panel_line_flags_an_inverted_knob():
    settings = front_settings()
    settings = replace(settings, blower=replace(settings.blower, knob_inverted=True))
    assert panel_line(settings) == "PNL 5 6 2 3 1 1 0"


def test_panel_line_leaves_out_a_disconnected_blower_knob():
    settings = front_settings()
    settings = replace(settings, blower=replace(settings.blower, knob_connected=False, knob_inverted=True))
    assert panel_line(settings) == "PNL 5 6 -1 3 1 0 0"
