from dataclasses import replace

import pytest

from needle_valve_instrument.application.ports import LinkState
from needle_valve_instrument.domain.exceptions import LinkError
from needle_valve_instrument.domain.settings import (
    ActuatorKind,
    BoardSettings,
    CalibrationSettings,
    ChannelCalibration,
    EncoderKind,
    EncoderSettings,
    FlowChannel,
    InstrumentSettings,
    MeasurementSettings,
    MotorSettings,
    ValveSettings,
)
from needle_valve_instrument.infrastructure.csv_session_recorder import CsvSessionRecorder
from needle_valve_instrument.infrastructure.json_settings_store import JsonSettingsStore
from needle_valve_instrument.infrastructure.serial_instrument_link import (
    SerialInstrumentLink,
    configuration_line,
    parse_sample_line,
)
from needle_valve_instrument.infrastructure.simulated_instrument_link import SimulatedInstrumentLink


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
    return link, connection, clock


def _factory(connection):
    def build(*_args, **_kwargs):
        return connection

    return build


def test_configuration_line_carries_pins_and_driver():
    assert configuration_line(motor_settings()) == "CFG 2 3 0 1 1 8 9 10 11 2441 1 4 5"
    assert configuration_line(motor_settings(ActuatorKind.MANUAL)).split()[5] == "0"


def test_parse_manual_sample_has_no_position():
    no_encoder = InstrumentSettings(encoder=EncoderSettings(kind=EncoderKind.NONE))
    sample = parse_sample_line("S 1000 512 400 7 9 0 0 0", no_encoder)
    assert sample.encoder_counts is None
    assert sample.t_ms == 1000
    assert sample.paddle_pulses == 7
    assert sample.reference_pulses == 9
    assert sample.valve_position is None


def test_parse_motor_sample_converts_steps_to_position():
    sample = parse_sample_line("S 1000 512 400 7 9 5120 2 40", InstrumentSettings())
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
    connection.incoming = b"READY\r\nS 100 1 2 3 4 0 1 0\r\nS 20"
    samples = link.poll()
    assert link.state is LinkState.READY
    assert [sample.t_ms for sample in samples] == [100]
    connection.incoming = b"0 1 2 3 4 0 1 0\r\n"
    assert [sample.t_ms for sample in link.poll()] == [200]


def test_silent_board_reports_no_response():
    link, connection, clock = open_link(motor_settings())
    clock.now = 3.0
    link.poll()
    assert connection.written == ["WHO?\n"]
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
    assert parse_sample_line("S 1 2 3 4 5 -40 1 7", InstrumentSettings()).motor_steps == -40


def test_manual_link_does_not_support_motion():
    link, _, _ = open_link(motor_settings(ActuatorKind.MANUAL))
    assert link.supports_valve_motion is False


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
    settings = replace(
        motor_settings(ActuatorKind.FOUR_PHASE),
        measurement=MeasurementSettings(run_channel=FlowChannel.PADDLE),
        calibration=CalibrationSettings(reference=ChannelCalibration(5.5, 0.1)),
    )
    store.save(settings)
    assert store.load() == settings


def test_missing_settings_file_gives_defaults(tmp_path):
    assert JsonSettingsStore(tmp_path / "none.json").load() == InstrumentSettings()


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
