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

CANVAS_RECT = QRectF(-354.0, -110.0, 1794.0, 1196.0)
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
TUBE_WIDTH = 34.0
TUBE_POINTS = (
    QPointF(-20.0, 282.0),
    QPointF(30.0, 282.0),
    QPointF(30.0, -74.0),
    QPointF(885.0, -74.0),
    QPointF(885.0, 150.0),
    QPointF(1360.0, 150.0),
    QPointF(1360.0, 690.0),
)
INLET_LABEL_RECT = QRectF(-58.0, 176.0, 66.0, 18.0)
OPEN_INLET_LABEL_RECT = QRectF(-104.0, 273.0, 76.0, 18.0)
INLET_CENTER = QPointF(990.0, 150.0)
INLET_SIZE = (170.0, 104.0)
PADDLE_WINDOW = QPointF(952.0, 150.0)
HALL_WINDOW = QPointF(1028.0, 150.0)
LED_LEGS = {"larga": QPointF(940.0, 50.0), "corta": QPointF(964.0, 50.0)}
RECEIVER_LEGS = {"larga": QPointF(940.0, 250.0), "corta": QPointF(964.0, 250.0)}
HALL_LEADS = {"negro": QPointF(1030.0, 252.0), "rojo": QPointF(1051.0, 252.0), "amarillo": QPointF(1072.0, 252.0)}
VALVE_CENTER = QPointF(1200.0, 150.0)
FLOW_CENTER = QPointF(1360.0, 580.0)
FLOW_LEADS = {"amarillo": QPointF(1235.0, 557.0), "negro": QPointF(1235.0, 580.0), "rojo": QPointF(1235.0, 603.0)}
FLOW_LABEL_RECT = QRectF(1150.0, 620.0, 150.0, 20.0)
DRIVER_RECT = QRectF(790.0, 790.0, 270.0, 170.0)
DRIVER_OUTPUT = QPointF(1060.0, 890.0)
MOTOR_RECT = QRectF(1130.0, 250.0, 140.0, 140.0)
MOTOR_INPUT = QPointF(1130.0, 320.0)
MOTOR_LABEL_RECT = QRectF(1210.0, 222.0, 120.0, 20.0)
SUPPLY_RECT = QRectF(1110.0, 668.0, 160.0, 70.0)
SUPPLY_TERMINALS = {"+": QPointF(1150.0, 738.0), "−": QPointF(1230.0, 738.0)}
ENCODER_RECT = QRectF(1110.0, 420.0, 210.0, 88.0)
ENCODER_PINS = {
    "VCC": QPointF(1110.0, 434.0),
    "GND": QPointF(1110.0, 449.0),
    "A": QPointF(1110.0, 484.0),
    "B": QPointF(1110.0, 500.0),
    "D0": QPointF(1110.0, 484.0),
}
BLOWER_DRIVER_RECT = QRectF(-290.0, 40.0, 240.0, 120.0)
BLOWER_DRIVER_PINS = {
    "VR": QPointF(-250.0, 40.0),
    "GND": QPointF(-215.0, 40.0),
    "P+": QPointF(-268.0, 160.0),
    "P−": QPointF(-238.0, 160.0),
    DRIVER_OUTPUTS: QPointF(-82.0, 160.0),
}
BLOWER_CENTER = QPointF(-82.0, 282.0)
BLOWER_INPUT = QPointF(-82.0, 214.0)
BLOWER_SUPPLY_RECT = QRectF(-290.0, 250.0, 130.0, 84.0)
BLOWER_SUPPLY_TERMINALS = {"+": QPointF(-268.0, 250.0), "−": QPointF(-238.0, 250.0)}
DISPLAY_RECT = QRectF(-280.0, 458.0, 214.0, 100.0)
DISPLAY_PINS = {
    "GND": QPointF(-48.0, 474.0),
    "VCC": QPointF(-48.0, 496.0),
    "SDA": QPointF(-48.0, 518.0),
    "SCL": QPointF(-48.0, 540.0),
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
    if terminal.name == DRIVER_OUTPUTS:
        return DRIVER_OUTPUT
    return driver_pin_point(terminal.name, actuator)
