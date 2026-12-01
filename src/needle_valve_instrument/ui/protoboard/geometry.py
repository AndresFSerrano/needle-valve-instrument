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

CANVAS_RECT = QRectF(-340.0, -40.0, 1620.0, 1090.0)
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
UNO_RECT = QRectF(220.0, 736.0, 500.0, 240.0)
DIGITAL_HEADER_Y = 748.0
POWER_HEADER_Y = 968.0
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
DRIVER_RECT = QRectF(790.0, 790.0, 270.0, 170.0)
DRIVER_OUTPUT = QPointF(1060.0, 890.0)
MOTOR_RECT = QRectF(1095.0, 805.0, 150.0, 150.0)
MOTOR_INPUT = QPointF(1095.0, 890.0)
SUPPLY_RECT = QRectF(1090.0, 668.0, 160.0, 70.0)
SUPPLY_TERMINALS = {"+": QPointF(1130.0, 738.0), "−": QPointF(1210.0, 738.0)}
ENCODER_RECT = QRectF(830.0, 974.0, 230.0, 66.0)
ENCODER_PINS = {
    "VCC": QPointF(830.0, 983.0),
    "GND": QPointF(830.0, 999.0),
    "A": QPointF(830.0, 1015.0),
    "B": QPointF(830.0, 1031.0),
    "D0": QPointF(830.0, 1015.0),
}
HALL_CENTER = QPointF(462.0, 612.0)
HALL_LEADS = {"rojo": QPointF(440.0, 536.0), "negro": QPointF(462.0, 536.0), "amarillo": QPointF(484.0, 536.0)}
BLOWER_DRIVER_RECT = QRectF(-290.0, 40.0, 240.0, 120.0)
BLOWER_DRIVER_PINS = {
    "VR": QPointF(-250.0, 40.0),
    "GND": QPointF(-215.0, 40.0),
    "V+": QPointF(-110.0, 160.0),
    "V−": QPointF(-80.0, 160.0),
    DRIVER_OUTPUTS: QPointF(-225.0, 160.0),
}
BLOWER_CENTER = QPointF(-225.0, 282.0)
BLOWER_INPUT = QPointF(-225.0, 214.0)
BLOWER_SUPPLY_RECT = QRectF(-150.0, 250.0, 186.0, 70.0)
BLOWER_SUPPLY_TERMINALS = {"+": QPointF(-110.0, 250.0), "−": QPointF(-80.0, 250.0)}
DISPLAY_RECT = QRectF(-280.0, 458.0, 214.0, 100.0)
DISPLAY_PINS = {
    "GND": QPointF(-48.0, 474.0),
    "VCC": QPointF(-48.0, 496.0),
    "SDA": QPointF(-48.0, 518.0),
    "SCL": QPointF(-48.0, 540.0),
}
BUTTON_CENTERS = {Device.OPEN_BUTTON: QPointF(-190.0, 840.0), Device.CLOSE_BUTTON: QPointF(-80.0, 840.0)}
BUTTON_LEGS = {
    (Device.OPEN_BUTTON, "señal"): QPointF(15.0, -40.0),
    (Device.OPEN_BUTTON, "GND"): QPointF(-15.0, -40.0),
    (Device.CLOSE_BUTTON, "GND"): QPointF(-15.0, -40.0),
    (Device.CLOSE_BUTTON, "GND B"): QPointF(15.0, 40.0),
    (Device.CLOSE_BUTTON, "señal"): QPointF(-15.0, 40.0),
}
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
    if name in POWER_X:
        return QPointF(POWER_X[name], POWER_HEADER_Y)
    if name == "GND_DIGITAL":
        return QPointF(DIGITAL_EXTRA_X["GND"], DIGITAL_HEADER_Y)
    if name in DIGITAL_EXTRA_X:
        return QPointF(DIGITAL_EXTRA_X[name], DIGITAL_HEADER_Y)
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
    if terminal.device is Device.HALL_SENSOR:
        return HALL_LEADS[terminal.name]
    if terminal.device is Device.BLOWER_DRIVER:
        return BLOWER_DRIVER_PINS[terminal.name]
    if terminal.device is Device.BLOWER_SUPPLY:
        return BLOWER_SUPPLY_TERMINALS[terminal.name]
    if terminal.device is Device.BLOWER:
        return BLOWER_INPUT
    if terminal.device is Device.DISPLAY:
        return DISPLAY_PINS[terminal.name]
    if terminal.device in BUTTON_CENTERS:
        return BUTTON_CENTERS[terminal.device] + BUTTON_LEGS[(terminal.device, terminal.name)]
    if terminal.name == DRIVER_OUTPUTS:
        return DRIVER_OUTPUT
    return driver_pin_point(terminal.name, actuator)
