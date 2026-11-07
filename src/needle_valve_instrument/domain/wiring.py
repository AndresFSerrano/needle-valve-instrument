from dataclasses import dataclass
from enum import Enum

from needle_valve_instrument.domain.settings import ActuatorKind, EncoderKind


class Device(Enum):
    ARDUINO = "arduino"
    LED = "led"
    RECEIVER = "receiver"
    FLOW_SENSOR = "flow_sensor"
    DRIVER = "driver"
    MOTOR_SUPPLY = "motor_supply"
    MOTOR = "motor"
    ENCODER = "encoder"


class WireRole(Enum):
    POWER = "power"
    GROUND = "ground"
    CURSOR = "cursor"
    THRESHOLD = "threshold"
    BEAM = "beam"
    RECEIVER = "receiver"
    PADDLE = "paddle"
    LED = "led"
    REFERENCE = "reference"
    MOTOR = "motor"
    ENCODER = "encoder"


class ComponentKind(Enum):
    COMPARATOR = "comparator"
    TRIMMER = "trimmer"
    RESISTOR_10K = "resistor_10k"
    RESISTOR_220 = "resistor_220"


@dataclass(frozen=True)
class Hole:
    row: str
    column: int

    @property
    def label(self):
        return f"{self.row}{self.column}"


@dataclass(frozen=True)
class Rail:
    side: str
    polarity: str
    column: int

    @property
    def label(self):
        side = "arriba" if self.side == "top" else "abajo"
        symbol = "+" if self.polarity == "+" else "−"
        return f"riel {symbol} de {side} (col. {self.column})"


@dataclass(frozen=True)
class DeviceTerminal:
    device: Device
    name: str
    label: str


@dataclass(frozen=True)
class Wire:
    number: int
    start: object
    end: object
    role: WireRole


@dataclass(frozen=True)
class Component:
    kind: ComponentKind
    label: str
    terminals: tuple


@dataclass(frozen=True)
class WiringPlan:
    components: tuple
    wires: tuple
    actuator: ActuatorKind = ActuatorKind.MANUAL
    encoder: EncoderKind = EncoderKind.NONE


def arduino_pin(pin):
    return DeviceTerminal(Device.ARDUINO, str(pin), f"pin {pin} del Arduino")


def arduino_analog(channel):
    return DeviceTerminal(Device.ARDUINO, f"A{channel}", f"A{channel} del Arduino")


ARDUINO_5V = DeviceTerminal(Device.ARDUINO, "5V", "5V del Arduino")
ARDUINO_GND = DeviceTerminal(Device.ARDUINO, "GND", "GND del Arduino")
RECEIVER_LONG = DeviceTerminal(Device.RECEIVER, "larga", "pata larga del receptor IR")
RECEIVER_SHORT = DeviceTerminal(Device.RECEIVER, "corta", "pata corta del receptor IR")
LED_LONG = DeviceTerminal(Device.LED, "larga", "pata larga del LED IR")
LED_SHORT = DeviceTerminal(Device.LED, "corta", "pata corta del LED IR")
FLOW_RED = DeviceTerminal(Device.FLOW_SENSOR, "rojo", "cable rojo del YF-S401")
FLOW_BLACK = DeviceTerminal(Device.FLOW_SENSOR, "negro", "cable negro del YF-S401")
FLOW_YELLOW = DeviceTerminal(Device.FLOW_SENSOR, "amarillo", "cable amarillo del YF-S401")

COMPONENTS = (
    Component(
        ComponentKind.COMPARATOR,
        "LM358",
        (Hole("e", 20), Hole("e", 21), Hole("e", 22), Hole("e", 23), Hole("f", 23), Hole("f", 22), Hole("f", 21),
         Hole("f", 20)),
    ),
    Component(ComponentKind.TRIMMER, "Trimmer 20 kΩ", (Hole("e", 12), Hole("e", 13), Hole("e", 14))),
    Component(ComponentKind.RESISTOR_10K, "10 kΩ", (Hole("b", 22), Rail("bottom", "-", 22))),
    Component(ComponentKind.RESISTOR_220, "220 Ω", (Rail("top", "+", 28), Hole("j", 28))),
)


def _sensor_wires(pins):
    return (
        (Rail("bottom", "+", 3), ARDUINO_5V, WireRole.POWER),
        (Rail("bottom", "-", 4), ARDUINO_GND, WireRole.GROUND),
        (Rail("bottom", "+", 1), Rail("top", "+", 1), WireRole.POWER),
        (Rail("bottom", "-", 2), Rail("top", "-", 2), WireRole.GROUND),
        (Hole("j", 20), Rail("top", "+", 20), WireRole.POWER),
        (Hole("a", 23), Rail("bottom", "-", 23), WireRole.GROUND),
        (Hole("a", 12), Rail("bottom", "-", 11), WireRole.GROUND),
        (Hole("a", 14), Rail("bottom", "+", 14), WireRole.POWER),
        (Hole("b", 13), Hole("b", 21), WireRole.CURSOR),
        (Hole("a", 13), arduino_analog(pins.threshold_channel), WireRole.THRESHOLD),
        (Hole("c", 22), arduino_analog(pins.beam_channel), WireRole.BEAM),
        (Hole("d", 22), RECEIVER_LONG, WireRole.RECEIVER),
        (Rail("bottom", "+", 27), RECEIVER_SHORT, WireRole.POWER),
        (Hole("a", 20), arduino_pin(pins.paddle), WireRole.PADDLE),
        (Hole("h", 28), LED_LONG, WireRole.LED),
        (Rail("top", "-", 29), LED_SHORT, WireRole.GROUND),
        (FLOW_RED, Rail("bottom", "+", 25), WireRole.POWER),
        (FLOW_BLACK, Rail("bottom", "-", 26), WireRole.GROUND),
        (FLOW_YELLOW, arduino_pin(pins.reference), WireRole.REFERENCE),
    )


def _driver_terminal(name):
    return DeviceTerminal(Device.DRIVER, name, f"{name} del driver")


SUPPLY_POSITIVE = DeviceTerminal(Device.MOTOR_SUPPLY, "+", "+ de la fuente del motor")
SUPPLY_NEGATIVE = DeviceTerminal(Device.MOTOR_SUPPLY, "−", "− de la fuente del motor")
MOTOR_COILS = DeviceTerminal(Device.MOTOR, "bobinas", "bobinas del motor")
DRIVER_OUTPUTS = "Salidas"
STEP_DIR_PINS = ("STEP", "DIR", "EN", "RST", "SLP", "VDD", "GND", "VMOT", "GND M")
FOUR_PHASE_PINS = ("IN1", "IN2", "IN3", "IN4", "+", "−")


def _step_dir_wires(motor):
    step, direction, enable, _ = motor.pins
    return (
        (arduino_pin(step), _driver_terminal("STEP"), WireRole.MOTOR),
        (arduino_pin(direction), _driver_terminal("DIR"), WireRole.MOTOR),
        (arduino_pin(enable), _driver_terminal("EN"), WireRole.MOTOR),
        (_driver_terminal("RST"), _driver_terminal("SLP"), WireRole.MOTOR),
        (Rail("bottom", "+", 29), _driver_terminal("VDD"), WireRole.POWER),
        (Rail("bottom", "-", 30), _driver_terminal("GND"), WireRole.GROUND),
        (SUPPLY_POSITIVE, _driver_terminal("VMOT"), WireRole.POWER),
        (SUPPLY_NEGATIVE, _driver_terminal("GND M"), WireRole.GROUND),
        (_driver_terminal(DRIVER_OUTPUTS), MOTOR_COILS, WireRole.MOTOR),
    )


def _four_phase_wires(motor):
    coils = tuple(
        (arduino_pin(pin), _driver_terminal(f"IN{index}"), WireRole.MOTOR)
        for index, pin in enumerate(motor.pins, start=1)
    )
    return (
        *coils,
        (Rail("bottom", "-", 30), _driver_terminal("−"), WireRole.GROUND),
        (SUPPLY_POSITIVE, _driver_terminal("+"), WireRole.POWER),
        (SUPPLY_NEGATIVE, _driver_terminal("−"), WireRole.GROUND),
        (_driver_terminal(DRIVER_OUTPUTS), MOTOR_COILS, WireRole.MOTOR),
    )


def _encoder_terminal(name):
    return DeviceTerminal(Device.ENCODER, name, f"{name} del encoder")


def _encoder_wires(encoder):
    if encoder.kind is EncoderKind.NONE:
        return ()
    return (
        (Rail("bottom", "+", 28), _encoder_terminal("VCC"), WireRole.POWER),
        (Rail("bottom", "-", 28), _encoder_terminal("GND"), WireRole.GROUND),
        (arduino_pin(encoder.pin_a), _encoder_terminal("A"), WireRole.ENCODER),
        (arduino_pin(encoder.pin_b), _encoder_terminal("B"), WireRole.ENCODER),
    )


def _motor_wires(valve):
    if valve.actuator is ActuatorKind.STEP_DIR:
        return _step_dir_wires(valve.motor)
    if valve.actuator is ActuatorKind.FOUR_PHASE:
        return _four_phase_wires(valve.motor)
    return ()


def wiring_plan(settings):
    entries = (*_sensor_wires(settings.pins), *_motor_wires(settings.valve), *_encoder_wires(settings.encoder))
    wires = tuple(Wire(number, start, end, role) for number, (start, end, role) in enumerate(entries, start=1))
    return WiringPlan(COMPONENTS, wires, settings.valve.actuator, settings.encoder.kind)
