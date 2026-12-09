from dataclasses import dataclass, field, replace
from enum import Enum

from needle_valve_instrument.domain.calibration_model import CalibrationModel, curve_volume
from needle_valve_instrument.domain.units import UnitSettings

SIMULATOR_PORT = "simulador"
YF_S201_NOMINAL_PULSES_PER_ML = 0.45


class FlowChannel(Enum):
    PADDLE = "paddle"
    REFERENCE = "reference"


class Fluid(Enum):
    LIQUID = "liquid"
    GAS = "gas"


class RunPurpose(Enum):
    CALIBRATION = "calibration"
    TEST = "test"


class ActuatorKind(Enum):
    NONE = "none"
    STEP_DIR = "step_dir"
    FOUR_PHASE = "four_phase"


class EncoderKind(Enum):
    NONE = "none"
    SINGLE_CHANNEL = "single_channel"
    QUADRATURE = "quadrature"


class ControlMethod(Enum):
    SEARCH = "search"
    PID = "pid"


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
    HOME_SWITCH_PIN_REPEATED = "El pin del final de carrera no puede coincidir con otro"
    HOME_SWITCH_PIN_OUT_OF_RANGE = "La placa no tiene el pin del final de carrera"
    INVALID_CONTROL_PERIOD = "El periodo del control debe ser mayor que cero"
    NEGATIVE_CONTROL_GAINS = "Kp, Ti y Td no pueden ser negativos"
    INVALID_TUNING_STEP = "El escalón de sintonía debe estar entre 0 y 100 %"
    HALL_PIN_REPEATED = "El pin del YF-S201 no puede coincidir con otro"
    HALL_PIN_WITHOUT_CHANGE = "El pin del YF-S201 no admite interrupciones por cambio en esta placa"
    BLOWER_PIN_REPEATED = "El pin del soplador no puede coincidir con otro"
    BLOWER_PIN_WITHOUT_PWM = "El pin del soplador no tiene PWM en esta placa"
    KNOB_CHANNEL_REPEATED = "El potenciómetro no puede usar una entrada analógica ocupada"
    VALVE_KNOB_CHANNEL_REPEATED = "El potenciómetro de la válvula no puede usar una entrada analógica ocupada"
    VALVE_KNOB_CHANNEL_OUT_OF_RANGE = "La placa no tiene la entrada analógica del potenciómetro de la válvula"
    DISPLAY_PINS_TAKEN = "La pantalla usa SDA y SCL, que ya tienen otra parte"
    INVALID_CHART_RANGE = "El máximo del eje Y debe ser mayor que el mínimo"


@dataclass(frozen=True)
class BoardProfile:
    fqbn: str
    name: str
    interrupt_pins: tuple[int, ...]
    digital_pins: tuple[int, ...]
    analog_channels: int
    analog_base: int
    io_pins: tuple[int, ...]
    change_pins: tuple[int, ...]
    pwm_pins: tuple[int, ...]
    i2c_pins: tuple[int, int]

    def analog_pin(self, channel):
        return self.analog_base + channel


SMALL_BOARD_PWM_PINS = (3, 5, 6, 9, 10, 11)
BOARD_PROFILES = (
    BoardProfile(
        "arduino:avr:uno",
        "Arduino Uno",
        (2, 3),
        tuple(range(2, 14)),
        6,
        14,
        tuple(range(2, 20)),
        tuple(range(2, 20)),
        SMALL_BOARD_PWM_PINS,
        (18, 19),
    ),
    BoardProfile(
        "arduino:avr:nano",
        "Arduino Nano",
        (2, 3),
        tuple(range(2, 14)),
        8,
        14,
        tuple(range(2, 20)),
        tuple(range(2, 20)),
        SMALL_BOARD_PWM_PINS,
        (18, 19),
    ),
    BoardProfile(
        "arduino:avr:mega",
        "Arduino Mega",
        (2, 3, 18, 19, 20, 21),
        tuple(range(2, 54)),
        16,
        54,
        tuple(range(2, 70)),
        (10, 11, 12, 13, 50, 51, 52, 53, *range(62, 70)),
        (*range(2, 14), 44, 45, 46),
        (20, 21),
    ),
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
    paddle_connected: bool = True
    hall: int = 5
    hall_connected: bool = False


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
    find_zero: bool = True


@dataclass(frozen=True)
class EncoderSettings:
    kind: EncoderKind = EncoderKind.SINGLE_CHANNEL
    pin_a: int = 4
    pin_b: int = 5
    counts_per_turn: int = 80
    inverted: bool = False


@dataclass(frozen=True)
class HomeSwitchSettings:
    connected: bool = False
    pin: int = 12


@dataclass(frozen=True)
class BlowerSettings:
    connected: bool = False
    pwm_pin: int = 6
    knob_channel: int = 2
    knob_inverted: bool = False
    knob_connected: bool = True


@dataclass(frozen=True)
class FrontPanelSettings:
    display_connected: bool = False
    valve_knob_connected: bool = False
    valve_knob_channel: int = 5
    valve_knob_inverted: bool = False


@dataclass(frozen=True)
class MeasurementSettings:
    run_channel: FlowChannel = FlowChannel.REFERENCE
    run_quiet_ms: int = 2000
    min_run_pulses: int = 5
    rate_window_ms: int = 1000
    volume_resolution_ml: float = 2.0
    fluid: Fluid = Fluid.LIQUID


@dataclass(frozen=True)
class ControlSettings:
    method: ControlMethod = ControlMethod.SEARCH
    kp: float = 2.0
    ti_s: float = 4.0
    td_s: float = 0.0
    period_s: float = 2.0
    tuning_step_percent: float = 20.0


@dataclass(frozen=True)
class CalibrationRun:
    number: int
    duration_s: float
    paddle_pulses: int
    reference_pulses: int
    volume_ml: float
    purpose: RunPurpose = RunPurpose.CALIBRATION

    def pulses(self, channel):
        return self.paddle_pulses if channel is FlowChannel.PADDLE else self.reference_pulses


@dataclass(frozen=True)
class ChannelCalibration:
    pulses_per_ml: float
    uncertainty: float | None = None
    runs: tuple = ()
    model: CalibrationModel = CalibrationModel.PROPORTIONAL
    coefficients: tuple = ()
    coefficient_uncertainties: tuple = ()
    r_squared: float | None = None
    formula: str = ""
    volume_scale: float = 1.0
    offset_hz: float = 0.0

    def flow_ml_s(self, rate_hz):
        if rate_hz <= 0:
            return 0.0
        return max(0.0, (rate_hz - self.offset_hz) / self.pulses_per_ml)

    def volume_for(self, pulses):
        if not self.coefficients:
            return pulses / self.pulses_per_ml
        return curve_volume(self.model, self.coefficients, pulses, self.formula, self.volume_scale)


@dataclass(frozen=True)
class CalibrationSettings:
    paddle: ChannelCalibration | None = None
    reference: ChannelCalibration | None = None
    hall: ChannelCalibration | None = None

    def for_channel(self, channel):
        return self.paddle if channel is FlowChannel.PADDLE else self.reference

    @property
    def hall_or_nominal(self):
        return self.hall or ChannelCalibration(YF_S201_NOMINAL_PULSES_PER_ML)


@dataclass(frozen=True)
class FluidCalibrations:
    liquid: CalibrationSettings = field(default_factory=CalibrationSettings)
    gas: CalibrationSettings = field(default_factory=CalibrationSettings)
    liquid_with_hall: CalibrationSettings = field(default_factory=CalibrationSettings)
    gas_with_hall: CalibrationSettings = field(default_factory=CalibrationSettings)

    def for_fluid(self, fluid, with_hall=False):
        return getattr(self, _calibration_set(fluid, with_hall))

    def with_fluid(self, fluid, calibration, with_hall=False):
        return replace(self, **{_calibration_set(fluid, with_hall): calibration})


def _calibration_set(fluid, with_hall):
    return f"{fluid.value}_with_hall" if with_hall else fluid.value


@dataclass(frozen=True)
class StorageSettings:
    data_directory: str = "datos"
    arduino_cli_path: str = ""


@dataclass(frozen=True)
class ChartSettings:
    y_fixed: bool = False
    y_min: float = 0.0
    y_max: float = 10.0


@dataclass(frozen=True)
class InstrumentSettings:
    board: BoardSettings = field(default_factory=BoardSettings)
    pins: PinSettings = field(default_factory=PinSettings)
    valve: ValveSettings = field(default_factory=ValveSettings)
    encoder: EncoderSettings = field(default_factory=EncoderSettings)
    home_switch: HomeSwitchSettings = field(default_factory=HomeSwitchSettings)
    blower: BlowerSettings = field(default_factory=BlowerSettings)
    front_panel: FrontPanelSettings = field(default_factory=FrontPanelSettings)
    measurement: MeasurementSettings = field(default_factory=MeasurementSettings)
    control: ControlSettings = field(default_factory=ControlSettings)
    calibrations: FluidCalibrations = field(default_factory=FluidCalibrations)
    storage: StorageSettings = field(default_factory=StorageSettings)
    units: UnitSettings = field(default_factory=UnitSettings)
    chart: ChartSettings = field(default_factory=ChartSettings)

    @property
    def calibration(self):
        return self.calibrations.for_fluid(self.measurement.fluid, self.pins.hall_connected)


def flow_channels(settings):
    if settings.pins.paddle_connected:
        return (FlowChannel.REFERENCE, FlowChannel.PADDLE)
    return (FlowChannel.REFERENCE,)


def has_blower_knob(settings):
    return settings.blower.connected and settings.blower.knob_connected


def has_valve(settings):
    return settings.valve.actuator is not ActuatorKind.NONE


def has_encoder(settings):
    return has_valve(settings) and settings.encoder.kind is not EncoderKind.NONE


def has_home_switch(settings):
    return has_valve(settings) and settings.home_switch.connected


def can_find_zero(settings):
    return settings.valve.find_zero and (has_home_switch(settings) or has_encoder(settings))


def pulse_pins(settings):
    pins = settings.pins
    used = {pins.paddle, pins.reference} if pins.paddle_connected else {pins.reference}
    if pins.hall_connected:
        used.add(pins.hall)
    return used


def has_valve_knob(settings):
    return has_valve(settings) and settings.front_panel.valve_knob_connected


def validate_settings(settings):
    profile = board_profile(settings.board.fqbn)
    issues = _sensor_issues(settings.pins, profile)
    if has_valve(settings):
        issues.extend(_valve_issues(settings, profile))
    if has_encoder(settings):
        issues.extend(_encoder_issues(settings))
    if has_home_switch(settings):
        issues.extend(_home_switch_issues(settings, profile))
    issues.extend(_front_issues(settings, profile))
    issues.extend(_control_issues(settings.control))
    if settings.chart.y_max <= settings.chart.y_min:
        issues.append(SettingsIssue.INVALID_CHART_RANGE)
    return issues


def _occupied_pins(settings, profile):
    pins = settings.pins
    occupied = [pins.reference]
    if pins.paddle_connected:
        analog = (profile.analog_pin(pins.beam_channel), profile.analog_pin(pins.threshold_channel))
        occupied.extend((pins.paddle, *analog))
    if has_valve(settings):
        occupied.extend(active_motor_pins(settings.valve))
    if has_encoder(settings):
        occupied.extend(encoder_pins(settings.encoder))
    if has_home_switch(settings):
        occupied.append(settings.home_switch.pin)
    return occupied


def _front_issues(settings, profile):
    issues = []
    occupied = _occupied_pins(settings, profile)
    pins = settings.pins
    if pins.hall_connected:
        if pins.hall in occupied:
            issues.append(SettingsIssue.HALL_PIN_REPEATED)
        if pins.hall not in profile.change_pins:
            issues.append(SettingsIssue.HALL_PIN_WITHOUT_CHANGE)
        occupied.append(pins.hall)
    blower = settings.blower
    if blower.connected:
        if blower.pwm_pin in occupied:
            issues.append(SettingsIssue.BLOWER_PIN_REPEATED)
        if blower.pwm_pin not in profile.pwm_pins:
            issues.append(SettingsIssue.BLOWER_PIN_WITHOUT_PWM)
        occupied.append(blower.pwm_pin)
    if has_blower_knob(settings):
        knob = profile.analog_pin(blower.knob_channel)
        if knob in occupied:
            issues.append(SettingsIssue.KNOB_CHANNEL_REPEATED)
        if blower.knob_channel >= profile.analog_channels:
            issues.append(SettingsIssue.ANALOG_CHANNEL_OUT_OF_RANGE)
        occupied.append(knob)
    if has_valve_knob(settings):
        channel = settings.front_panel.valve_knob_channel
        knob = profile.analog_pin(channel)
        if knob in occupied:
            issues.append(SettingsIssue.VALVE_KNOB_CHANNEL_REPEATED)
        if not 0 <= channel < profile.analog_channels:
            issues.append(SettingsIssue.VALVE_KNOB_CHANNEL_OUT_OF_RANGE)
        occupied.append(knob)
    if settings.front_panel.display_connected and set(profile.i2c_pins).intersection(occupied):
        issues.append(SettingsIssue.DISPLAY_PINS_TAKEN)
    return issues


def _control_issues(control):
    issues = []
    if control.period_s <= 0:
        issues.append(SettingsIssue.INVALID_CONTROL_PERIOD)
    if min(control.kp, control.ti_s or 0, control.td_s) < 0:
        issues.append(SettingsIssue.NEGATIVE_CONTROL_GAINS)
    if not 0 < control.tuning_step_percent <= 100:
        issues.append(SettingsIssue.INVALID_TUNING_STEP)
    return issues


def _sensor_issues(pins, profile):
    issues = []
    if pins.reference not in profile.interrupt_pins:
        issues.append(SettingsIssue.REFERENCE_PIN_WITHOUT_INTERRUPT)
    if not pins.paddle_connected:
        return issues
    if pins.paddle == pins.reference:
        issues.append(SettingsIssue.DUPLICATED_PULSE_PINS)
    if pins.paddle not in profile.interrupt_pins:
        issues.append(SettingsIssue.PADDLE_PIN_WITHOUT_INTERRUPT)
    if pins.beam_channel == pins.threshold_channel:
        issues.append(SettingsIssue.DUPLICATED_ANALOG_CHANNELS)
    if max(pins.beam_channel, pins.threshold_channel) >= profile.analog_channels:
        issues.append(SettingsIssue.ANALOG_CHANNEL_OUT_OF_RANGE)
    return issues


def _valve_issues(settings, profile):
    issues = []
    if settings.valve.turns <= 0:
        issues.append(SettingsIssue.INVALID_VALVE_TRAVEL)
    if settings.valve.positions < 2:
        issues.append(SettingsIssue.INVALID_VALVE_POSITIONS)
    issues.extend(_motor_issues(settings, profile))
    return issues


def _encoder_issues(settings):
    issues = []
    encoder = settings.encoder
    occupied = {*pulse_pins(settings), *active_motor_pins(settings.valve)}
    pins = encoder_pins(encoder)
    if len(set(pins)) != len(pins) or occupied.intersection(pins):
        issues.append(SettingsIssue.ENCODER_PINS_REPEATED)
    if encoder.counts_per_turn <= 0:
        issues.append(SettingsIssue.INVALID_ENCODER_COUNTS)
    return issues


def _home_switch_issues(settings, profile):
    issues = []
    pin = settings.home_switch.pin
    occupied = {*pulse_pins(settings), *active_motor_pins(settings.valve)}
    if has_encoder(settings):
        occupied.update(encoder_pins(settings.encoder))
    if pin in occupied:
        issues.append(SettingsIssue.HOME_SWITCH_PIN_REPEATED)
    if pin not in profile.digital_pins:
        issues.append(SettingsIssue.HOME_SWITCH_PIN_OUT_OF_RANGE)
    return issues


def encoder_pins(encoder):
    if encoder.kind is EncoderKind.QUADRATURE:
        return (encoder.pin_a, encoder.pin_b)
    if encoder.kind is EncoderKind.SINGLE_CHANNEL:
        return (encoder.pin_a,)
    return ()


MOTOR_PIN_COUNTS = {ActuatorKind.NONE: 0, ActuatorKind.STEP_DIR: 3, ActuatorKind.FOUR_PHASE: 4}


def active_motor_pins(valve):
    return valve.motor.pins[: MOTOR_PIN_COUNTS[valve.actuator]]


def _motor_issues(settings, profile):
    issues = []
    motor = settings.valve.motor
    pins = active_motor_pins(settings.valve)
    occupied = pulse_pins(settings)
    if len(set(pins)) != len(pins) or occupied.intersection(pins):
        issues.append(SettingsIssue.MOTOR_PINS_REPEATED)
    if any(pin not in profile.digital_pins for pin in pins):
        issues.append(SettingsIssue.MOTOR_PIN_OUT_OF_RANGE)
    if motor.steps_per_revolution <= 0 or motor.microsteps <= 0:
        issues.append(SettingsIssue.INVALID_MOTOR_STEPS)
    if motor.step_interval_us <= 0:
        issues.append(SettingsIssue.INVALID_STEP_INTERVAL)
    return issues
