from dataclasses import dataclass
from enum import Enum

from needle_valve_instrument.domain.settings import (
    ActuatorKind,
    EncoderKind,
    board_profile,
    has_buttons,
    has_encoder,
    has_valve,
)


class Device(Enum):
    ARDUINO = "arduino"
    LED = "led"
    RECEIVER = "receiver"
    FLOW_SENSOR = "flow_sensor"
    DRIVER = "driver"
    MOTOR_SUPPLY = "motor_supply"
    MOTOR = "motor"
    ENCODER = "encoder"
    HALL_SENSOR = "hall_sensor"
    BLOWER_DRIVER = "blower_driver"
    BLOWER_SUPPLY = "blower_supply"
    BLOWER = "blower"
    OPEN_BUTTON = "open_button"
    CLOSE_BUTTON = "close_button"
    DISPLAY = "display"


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
    HALL = "hall"
    KNOB = "knob"
    BLOWER = "blower"
    BUTTON = "button"
    DISPLAY = "display"


class ComponentKind(Enum):
    COMPARATOR = "comparator"
    TRIMMER = "trimmer"
    RESISTOR_10K = "resistor_10k"
    RESISTOR_220 = "resistor_220"
    POTENTIOMETER = "potentiometer"
    CAPACITOR = "capacitor"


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
    actuator: ActuatorKind = ActuatorKind.FOUR_PHASE
    encoder: EncoderKind = EncoderKind.NONE
    paddle: bool = True
    breadboard: bool = True
    hall: bool = False
    blower: bool = False
    buttons: bool = False
    display: bool = False


def arduino_pin(pin):
    return DeviceTerminal(Device.ARDUINO, str(pin), f"pin {pin} del Arduino")


def arduino_analog(channel):
    return DeviceTerminal(Device.ARDUINO, f"A{channel}", f"A{channel} del Arduino")


ARDUINO_5V = DeviceTerminal(Device.ARDUINO, "5V", "5V del Arduino")
ARDUINO_GND = DeviceTerminal(Device.ARDUINO, "GND", "GND del Arduino")
ARDUINO_DIGITAL_GND = DeviceTerminal(Device.ARDUINO, "GND_DIGITAL", "GND junto al pin 13")
ARDUINO_GND_POWER = DeviceTerminal(Device.ARDUINO, "GND2", "segundo GND del Arduino")
ARDUINO_SDA = DeviceTerminal(Device.ARDUINO, "SDA", "SDA del Arduino")
ARDUINO_SCL = DeviceTerminal(Device.ARDUINO, "SCL", "SCL del Arduino")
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
        (
            Hole("e", 20),
            Hole("e", 21),
            Hole("e", 22),
            Hole("e", 23),
            Hole("f", 23),
            Hole("f", 22),
            Hole("f", 21),
            Hole("f", 20),
        ),
    ),
    Component(ComponentKind.TRIMMER, "Trimmer 20 kΩ", (Hole("e", 12), Hole("e", 13), Hole("e", 14))),
    Component(ComponentKind.RESISTOR_10K, "10 kΩ", (Hole("b", 22), Rail("bottom", "-", 22))),
    Component(ComponentKind.RESISTOR_10K, "10 kΩ", (Hole("a", 22), Rail("bottom", "-", 21))),
    Component(ComponentKind.RESISTOR_220, "220 Ω", (Rail("top", "+", 28), Hole("j", 28))),
)


def _rail_wires(bridged):
    supply = (
        (Rail("bottom", "+", 3), ARDUINO_5V, WireRole.POWER),
        (Rail("bottom", "-", 4), ARDUINO_GND, WireRole.GROUND),
    )
    if not bridged:
        return supply
    return (
        *supply,
        (Rail("bottom", "+", 1), Rail("top", "+", 1), WireRole.POWER),
        (Rail("bottom", "-", 2), Rail("top", "-", 2), WireRole.GROUND),
    )


def _paddle_wires(pins):
    return (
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
    )


def _flow_wires(pins, breadboard):
    power = Rail("bottom", "+", 25) if breadboard else ARDUINO_5V
    ground = Rail("bottom", "-", 26) if breadboard else ARDUINO_GND
    return (
        (FLOW_RED, power, WireRole.POWER),
        (FLOW_BLACK, ground, WireRole.GROUND),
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


def encoder_signal_names(kind):
    if kind is EncoderKind.QUADRATURE:
        return ("A", "B")
    if kind is EncoderKind.SINGLE_CHANNEL:
        return ("D0",)
    return ()


def _encoder_wires(encoder):
    signals = tuple(
        (arduino_pin(pin), _encoder_terminal(name), WireRole.ENCODER)
        for name, pin in zip(encoder_signal_names(encoder.kind), (encoder.pin_a, encoder.pin_b), strict=False)
    )
    return (
        (Rail("bottom", "+", 28), _encoder_terminal("VCC"), WireRole.POWER),
        (Rail("bottom", "-", 28), _encoder_terminal("GND"), WireRole.GROUND),
        *signals,
    )


def _motor_wires(valve):
    if valve.actuator is ActuatorKind.STEP_DIR:
        return _step_dir_wires(valve.motor)
    return _four_phase_wires(valve.motor)


HALL_RED = DeviceTerminal(Device.HALL_SENSOR, "rojo", "cable rojo del YF-S201")
HALL_BLACK = DeviceTerminal(Device.HALL_SENSOR, "negro", "cable negro del YF-S201")
HALL_YELLOW = DeviceTerminal(Device.HALL_SENSOR, "amarillo", "cable amarillo del YF-S201")


def _hall_wires(pins):
    return (
        (HALL_RED, Rail("bottom", "+", 16), WireRole.POWER),
        (HALL_BLACK, Rail("bottom", "-", 17), WireRole.GROUND),
        (HALL_YELLOW, arduino_pin(pins.hall), WireRole.HALL),
    )


BLOWER_VR = DeviceTerminal(Device.BLOWER_DRIVER, "VR", "VR del driver BLDC")
BLOWER_DRIVER_GND = DeviceTerminal(Device.BLOWER_DRIVER, "GND", "GND del driver BLDC")
BLOWER_DRIVER_POSITIVE = DeviceTerminal(Device.BLOWER_DRIVER, "V+", "V+ del driver BLDC")
BLOWER_DRIVER_NEGATIVE = DeviceTerminal(Device.BLOWER_DRIVER, "V−", "V− del driver BLDC")
BLOWER_DRIVER_OUTPUTS = DeviceTerminal(Device.BLOWER_DRIVER, DRIVER_OUTPUTS, "fases y Hall del driver BLDC")
BLOWER_SUPPLY_POSITIVE = DeviceTerminal(Device.BLOWER_SUPPLY, "+", "+ de la fuente de 24 V")
BLOWER_SUPPLY_NEGATIVE = DeviceTerminal(Device.BLOWER_SUPPLY, "−", "− de la fuente de 24 V")
BLOWER_INPUTS = DeviceTerminal(Device.BLOWER, "fases", "fases y Hall del soplador")
KNOB_PINS = (Hole("f", 16), Hole("f", 17), Hole("f", 18))
FILTER_INPUT = Hole("a", 9)
FILTER_OUTPUT = Hole("e", 7)
BLOWER_COMPONENTS = (
    Component(ComponentKind.POTENTIOMETER, "Potenciómetro 10 kΩ", KNOB_PINS),
    Component(ComponentKind.RESISTOR_10K, "10 kΩ", (Hole("c", 9), Hole("c", 7))),
    Component(ComponentKind.CAPACITOR, "10 µF", (Hole("b", 7), Rail("bottom", "-", 7))),
)


def _blower_wires(blower):
    return (
        (Hole("j", 16), Rail("top", "+", 16), WireRole.POWER),
        (Hole("j", 18), Rail("top", "-", 18), WireRole.GROUND),
        (Hole("j", 17), arduino_analog(blower.knob_channel), WireRole.KNOB),
        (arduino_pin(blower.pwm_pin), FILTER_INPUT, WireRole.BLOWER),
        (FILTER_OUTPUT, BLOWER_VR, WireRole.BLOWER),
        (Rail("top", "-", 3), BLOWER_DRIVER_GND, WireRole.GROUND),
        (BLOWER_SUPPLY_POSITIVE, BLOWER_DRIVER_POSITIVE, WireRole.POWER),
        (BLOWER_SUPPLY_NEGATIVE, BLOWER_DRIVER_NEGATIVE, WireRole.GROUND),
        (BLOWER_DRIVER_OUTPUTS, BLOWER_INPUTS, WireRole.BLOWER),
    )


OPEN_SIGNAL = DeviceTerminal(Device.OPEN_BUTTON, "señal", "pata de señal del botón Abrir")
OPEN_GROUND = DeviceTerminal(Device.OPEN_BUTTON, "GND", "pata GND del botón Abrir")
CLOSE_SIGNAL = DeviceTerminal(Device.CLOSE_BUTTON, "señal", "pata de señal del botón Cerrar")
CLOSE_GROUND = DeviceTerminal(Device.CLOSE_BUTTON, "GND", "pata GND del botón Cerrar")
CLOSE_GROUND_OUT = DeviceTerminal(Device.CLOSE_BUTTON, "GND B", "otra pata GND del botón Cerrar")


def board_terminal(pin, profile):
    if pin >= profile.analog_base:
        return arduino_analog(pin - profile.analog_base)
    return arduino_pin(pin)


def _button_wires(front_panel, profile):
    return (
        (OPEN_SIGNAL, board_terminal(front_panel.open_pin, profile), WireRole.BUTTON),
        (CLOSE_SIGNAL, board_terminal(front_panel.close_pin, profile), WireRole.BUTTON),
        (OPEN_GROUND, CLOSE_GROUND, WireRole.GROUND),
        (CLOSE_GROUND_OUT, ARDUINO_GND_POWER, WireRole.GROUND),
    )


DISPLAY_GND = DeviceTerminal(Device.DISPLAY, "GND", "GND de la pantalla")
DISPLAY_VCC = DeviceTerminal(Device.DISPLAY, "VCC", "VCC de la pantalla")
DISPLAY_SDA = DeviceTerminal(Device.DISPLAY, "SDA", "SDA de la pantalla")
DISPLAY_SCL = DeviceTerminal(Device.DISPLAY, "SCL", "SCL de la pantalla")


def _display_wires():
    return (
        (DISPLAY_GND, Rail("bottom", "-", 5), WireRole.GROUND),
        (DISPLAY_VCC, Rail("bottom", "+", 6), WireRole.POWER),
        (DISPLAY_SDA, ARDUINO_SDA, WireRole.DISPLAY),
        (DISPLAY_SCL, ARDUINO_SCL, WireRole.DISPLAY),
    )


def wiring_plan(settings):
    paddle = settings.pins.paddle_connected
    valve = has_valve(settings)
    encoder = has_encoder(settings)
    hall = settings.pins.hall_connected
    blower = settings.blower.connected
    buttons = has_buttons(settings)
    display = settings.front_panel.display_connected
    breadboard = paddle or valve or hall or blower or display
    entries = (
        *(_rail_wires(paddle or blower) if breadboard else ()),
        *(_paddle_wires(settings.pins) if paddle else ()),
        *_flow_wires(settings.pins, breadboard),
        *(_motor_wires(settings.valve) if valve else ()),
        *(_encoder_wires(settings.encoder) if encoder else ()),
        *(_hall_wires(settings.pins) if hall else ()),
        *(_blower_wires(settings.blower) if blower else ()),
        *(_button_wires(settings.front_panel, board_profile(settings.board.fqbn)) if buttons else ()),
        *(_display_wires() if display else ()),
    )
    wires = tuple(Wire(number, start, end, role) for number, (start, end, role) in enumerate(entries, start=1))
    return WiringPlan(
        (*(COMPONENTS if paddle else ()), *(BLOWER_COMPONENTS if blower else ())),
        wires,
        settings.valve.actuator,
        settings.encoder.kind if encoder else EncoderKind.NONE,
        paddle,
        breadboard,
        hall,
        blower,
        buttons,
        display,
    )
