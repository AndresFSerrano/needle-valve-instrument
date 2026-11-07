from dataclasses import dataclass, field
from enum import Enum

SIMULATOR_PORT = "simulador"


class FlowChannel(Enum):
    PADDLE = "paddle"
    REFERENCE = "reference"


class ActuatorKind(Enum):
    MANUAL = "manual"
    STEP_DIR = "step_dir"
    FOUR_PHASE = "four_phase"


class EncoderKind(Enum):
    NONE = "none"
    QUADRATURE = "quadrature"


class SettingsIssue(Enum):
    DUPLICATED_PULSE_PINS = "Las paletas y el YF-S401 no pueden usar el mismo pin"
    PADDLE_PIN_WITHOUT_INTERRUPT = "El pin de las paletas no admite interrupciones en esta placa"
    REFERENCE_PIN_WITHOUT_INTERRUPT = "El pin del YF-S401 no admite interrupciones en esta placa"
    DUPLICATED_ANALOG_CHANNELS = "El receptor y el trimmer no pueden usar la misma entrada analógica"
    ANALOG_CHANNEL_OUT_OF_RANGE = "La placa no tiene esa entrada analógica"
    INVALID_VALVE_TRAVEL = "El recorrido de la válvula debe ser mayor que cero"
    INVALID_VALVE_POSITIONS = "La válvula necesita al menos dos posiciones"
    MOTOR_PINS_REPEATED = "Los pines del motor no pueden repetirse ni coincidir con los de los sensores"
    MOTOR_PIN_OUT_OF_RANGE = "La placa no tiene alguno de los pines del motor"
    INVALID_MOTOR_STEPS = "Los pasos por vuelta y los micropasos deben ser mayores que cero"
    INVALID_STEP_INTERVAL = "El intervalo entre pasos debe ser mayor que cero"
    ENCODER_PINS_REPEATED = "Los pines del encoder no pueden repetirse ni coincidir con otros"
    INVALID_ENCODER_COUNTS = "Las cuentas por vuelta del encoder deben ser mayores que cero"


@dataclass(frozen=True)
class BoardProfile:
    fqbn: str
    name: str
    interrupt_pins: tuple[int, ...]
    digital_pins: tuple[int, ...]
    analog_channels: int


BOARD_PROFILES = (
    BoardProfile("arduino:avr:uno", "Arduino Uno", (2, 3), tuple(range(2, 14)), 6),
    BoardProfile("arduino:avr:nano", "Arduino Nano", (2, 3), tuple(range(2, 14)), 8),
    BoardProfile("arduino:avr:mega", "Arduino Mega", (2, 3, 18, 19, 20, 21), tuple(range(2, 54)), 16),
)


def board_profile(fqbn):
    for profile in BOARD_PROFILES:
        if profile.fqbn == fqbn:
            return profile
    return BOARD_PROFILES[0]


@dataclass(frozen=True)
class BoardSettings:
    fqbn: str = "arduino:avr:uno"
    port: str = ""
    baud: int = 115200


@dataclass(frozen=True)
class PinSettings:
    paddle: int = 2
    reference: int = 3
    beam_channel: int = 0
    threshold_channel: int = 1


@dataclass(frozen=True)
class MotorSettings:
    pins: tuple[int, int, int, int] = (8, 9, 10, 11)
    steps_per_revolution: int = 2048
    microsteps: int = 1
    step_interval_us: int = 2441
    inverted: bool = False


@dataclass(frozen=True)
class ValveSettings:
    actuator: ActuatorKind = ActuatorKind.FOUR_PHASE
    turns: float = 2.5
    positions: int = 10
    sweep_dwell_s: float = 5.0
    motor: MotorSettings = field(default_factory=MotorSettings)


@dataclass(frozen=True)
class EncoderSettings:
    kind: EncoderKind = EncoderKind.QUADRATURE
    pin_a: int = 4
    pin_b: int = 5
    counts_per_turn: int = 80
    inverted: bool = False


@dataclass(frozen=True)
class MeasurementSettings:
    run_channel: FlowChannel = FlowChannel.REFERENCE
    run_quiet_ms: int = 2000
    min_run_pulses: int = 5
    rate_window_ms: int = 1000
    volume_resolution_ml: float = 2.0


@dataclass(frozen=True)
class ChannelCalibration:
    pulses_per_ml: float
    uncertainty: float | None = None


@dataclass(frozen=True)
class CalibrationSettings:
    paddle: ChannelCalibration | None = None
    reference: ChannelCalibration | None = None

    def for_channel(self, channel):
        return self.paddle if channel is FlowChannel.PADDLE else self.reference


@dataclass(frozen=True)
class StorageSettings:
    data_directory: str = "datos"
    arduino_cli_path: str = ""


@dataclass(frozen=True)
class InstrumentSettings:
    board: BoardSettings = field(default_factory=BoardSettings)
    pins: PinSettings = field(default_factory=PinSettings)
    valve: ValveSettings = field(default_factory=ValveSettings)
    encoder: EncoderSettings = field(default_factory=EncoderSettings)
    measurement: MeasurementSettings = field(default_factory=MeasurementSettings)
    calibration: CalibrationSettings = field(default_factory=CalibrationSettings)
    storage: StorageSettings = field(default_factory=StorageSettings)


def validate_settings(settings):
    issues = []
    profile = board_profile(settings.board.fqbn)
    pins = settings.pins
    if pins.paddle == pins.reference:
        issues.append(SettingsIssue.DUPLICATED_PULSE_PINS)
    if pins.paddle not in profile.interrupt_pins:
        issues.append(SettingsIssue.PADDLE_PIN_WITHOUT_INTERRUPT)
    if pins.reference not in profile.interrupt_pins:
        issues.append(SettingsIssue.REFERENCE_PIN_WITHOUT_INTERRUPT)
    if pins.beam_channel == pins.threshold_channel:
        issues.append(SettingsIssue.DUPLICATED_ANALOG_CHANNELS)
    if max(pins.beam_channel, pins.threshold_channel) >= profile.analog_channels:
        issues.append(SettingsIssue.ANALOG_CHANNEL_OUT_OF_RANGE)
    if settings.valve.turns <= 0:
        issues.append(SettingsIssue.INVALID_VALVE_TRAVEL)
    if settings.valve.positions < 2:
        issues.append(SettingsIssue.INVALID_VALVE_POSITIONS)
    if settings.valve.actuator is not ActuatorKind.MANUAL:
        issues.extend(_motor_issues(settings, profile))
    if settings.encoder.kind is not EncoderKind.NONE:
        issues.extend(_encoder_issues(settings))
    return issues


def _encoder_issues(settings):
    issues = []
    encoder = settings.encoder
    occupied = {settings.pins.paddle, settings.pins.reference}
    if settings.valve.actuator is not ActuatorKind.MANUAL:
        occupied.update(active_motor_pins(settings.valve))
    if encoder.pin_a == encoder.pin_b or occupied.intersection((encoder.pin_a, encoder.pin_b)):
        issues.append(SettingsIssue.ENCODER_PINS_REPEATED)
    if encoder.counts_per_turn <= 0:
        issues.append(SettingsIssue.INVALID_ENCODER_COUNTS)
    return issues


def active_motor_pins(valve):
    count = 3 if valve.actuator is ActuatorKind.STEP_DIR else 4
    return valve.motor.pins[:count]


def _motor_issues(settings, profile):
    issues = []
    motor = settings.valve.motor
    pins = active_motor_pins(settings.valve)
    occupied = {settings.pins.paddle, settings.pins.reference}
    if len(set(pins)) != len(pins) or occupied.intersection(pins):
        issues.append(SettingsIssue.MOTOR_PINS_REPEATED)
    if any(pin not in profile.digital_pins for pin in pins):
        issues.append(SettingsIssue.MOTOR_PIN_OUT_OF_RANGE)
    if motor.steps_per_revolution <= 0 or motor.microsteps <= 0:
        issues.append(SettingsIssue.INVALID_MOTOR_STEPS)
    if motor.step_interval_us <= 0:
        issues.append(SettingsIssue.INVALID_STEP_INTERVAL)
    return issues
