from PySide6.QtCore import QPointF, QRectF

from needle_valve_instrument.domain.settings import ActuatorKind
from needle_valve_instrument.domain.wiring import (
    DRIVER_OUTPUTS,
    FOUR_PHASE_PINS,
    STEP_DIR_PINS,
    Device,
    Hole,
    Rail,
)

CANVAS_WIDTH = 1280.0
CANVAS_HEIGHT = 850.0
COLUMNS = 30
COLUMN_START = 110.0
COLUMN_STEP = 22.0
ROW_Y = {
    "j": 112.0,
    "i": 134.0,
    "h": 156.0,
    "g": 178.0,
    "f": 200.0,
    "e": 244.0,
    "d": 266.0,
    "c": 288.0,
    "b": 310.0,
    "a": 332.0,
}
RAIL_Y = {("top", "+"): 50.0, ("top", "-"): 72.0, ("bottom", "-"): 372.0, ("bottom", "+"): 394.0}
BOARD_RECT = QRectF(66.0, 22.0, 728.0, 398.0)
UNO_RECT = QRectF(220.0, 536.0, 500.0, 240.0)
DIGITAL_HEADER_Y = 548.0
POWER_HEADER_Y = 768.0
DIGITAL_X = {
    0: 704.0,
    1: 682.0,
    2: 660.0,
    3: 638.0,
    4: 616.0,
    5: 594.0,
    6: 572.0,
    7: 550.0,
    8: 520.0,
    9: 498.0,
    10: 476.0,
    11: 454.0,
    12: 432.0,
    13: 410.0,
}
DIGITAL_EXTRA_X = {"GND": 388.0, "AREF": 366.0, "SDA": 344.0, "SCL": 322.0}
ANALOG_X = {0: 594.0, 1: 616.0, 2: 638.0, 3: 660.0, 4: 682.0, 5: 704.0}
POWER_X = {"5V": 498.0, "GND": 520.0, "VIN": 564.0, "GND2": 542.0, "3V3": 476.0, "RST": 454.0, "IOREF": 432.0}
TUBE_RECT = QRectF(905.0, 112.0, 340.0, 50.0)
LED_LEGS = {"larga": QPointF(1063.0, 56.0), "corta": QPointF(1087.0, 56.0)}
RECEIVER_LEGS = {"larga": QPointF(1063.0, 214.0), "corta": QPointF(1087.0, 214.0)}
FLOW_CENTER = QPointF(1090.0, 345.0)
FLOW_LEADS = {"rojo": QPointF(965.0, 322.0), "negro": QPointF(965.0, 345.0), "amarillo": QPointF(965.0, 368.0)}
DRIVER_RECT = QRectF(790.0, 590.0, 270.0, 170.0)
DRIVER_OUTPUT = QPointF(1060.0, 690.0)
MOTOR_RECT = QRectF(1095.0, 605.0, 150.0, 150.0)
MOTOR_INPUT = QPointF(1095.0, 690.0)
SUPPLY_RECT = QRectF(1090.0, 468.0, 160.0, 70.0)
SUPPLY_TERMINALS = {"+": QPointF(1130.0, 538.0), "−": QPointF(1210.0, 538.0)}
ENCODER_RECT = QRectF(830.0, 774.0, 230.0, 66.0)
ENCODER_PINS = {
    "VCC": QPointF(830.0, 783.0),
    "GND": QPointF(830.0, 799.0),
    "A": QPointF(830.0, 815.0),
    "B": QPointF(830.0, 831.0),
    "D0": QPointF(830.0, 815.0),
}
HOME_SWITCH_RECT = QRectF(356.0, 436.0, 150.0, 48.0)
HOME_SWITCH_PINS = {"C": QPointF(388.0, 506.0), "NO": QPointF(432.0, 506.0), "NC": QPointF(476.0, 506.0)}
DRIVER_PINS = {ActuatorKind.STEP_DIR: STEP_DIR_PINS, ActuatorKind.FOUR_PHASE: FOUR_PHASE_PINS}


def column_x(column):
    return COLUMN_START + (column - 1) * COLUMN_STEP


def driver_pin_names(actuator):
    return DRIVER_PINS.get(actuator, ())


def driver_pin_point(name, actuator):
    names = driver_pin_names(actuator)
    step = DRIVER_RECT.width() / (len(names) + 1)
    return QPointF(DRIVER_RECT.left() + step * (names.index(name) + 1), DRIVER_RECT.top())


def arduino_point(name):
    if name in ("5V", "GND"):
        return QPointF(POWER_X[name], POWER_HEADER_Y)
    if name == "GND_DIGITAL":
        return QPointF(DIGITAL_EXTRA_X["GND"], DIGITAL_HEADER_Y)
    if name.startswith("A"):
        return QPointF(ANALOG_X.get(int(name[1:]), ANALOG_X[5]), POWER_HEADER_Y)
    return QPointF(DIGITAL_X.get(int(name), DIGITAL_X[13]), DIGITAL_HEADER_Y)


def terminal_point(terminal, actuator):
    if isinstance(terminal, Hole):
        return QPointF(column_x(terminal.column), ROW_Y[terminal.row])
    if isinstance(terminal, Rail):
        return QPointF(column_x(terminal.column), RAIL_Y[(terminal.side, terminal.polarity)])
    return _device_point(terminal, actuator)


def _device_point(terminal, actuator):
    if terminal.device is Device.ARDUINO:
        return arduino_point(terminal.name)
    if terminal.device is Device.LED:
        return LED_LEGS[terminal.name]
    if terminal.device is Device.RECEIVER:
        return RECEIVER_LEGS[terminal.name]
    if terminal.device is Device.FLOW_SENSOR:
        return FLOW_LEADS[terminal.name]
    if terminal.device is Device.MOTOR_SUPPLY:
        return SUPPLY_TERMINALS[terminal.name]
    if terminal.device is Device.MOTOR:
        return MOTOR_INPUT
    if terminal.device is Device.ENCODER:
        return ENCODER_PINS[terminal.name]
    if terminal.device is Device.HOME_SWITCH:
        return HOME_SWITCH_PINS[terminal.name]
    if terminal.name == DRIVER_OUTPUTS:
        return DRIVER_OUTPUT
    return driver_pin_point(terminal.name, actuator)
