from PySide6.QtCore import QPointF
from PySide6.QtGui import QPainterPath

from needle_valve_instrument.domain.wiring import Device, DeviceTerminal, Hole, Rail, WireRole
from needle_valve_instrument.ui.protoboard.geometry import terminal_point

CORNER_RADIUS = 8.0
LED_LONG_LANE = (812.0, 36.0)
LED_SHORT_LANE = (824.0, 24.0)
RECEIVER_LONG_LANE = (812.0, 266.0)
RECEIVER_SHORT_LANE = (824.0, 278.0)
FLOW_RED_LANE = (836.0, 421.0)
FLOW_BLACK_X = 848.0
FLOW_YELLOW_X = 860.0
DRIVER_GROUND_LANE_Y = 428.0
DRIVER_POWER_LANE_Y = 435.0
ENCODER_POWER_LANES = {"VCC": (442.0, 1100.0), "GND": (449.0, 1100.0)}
REFERENCE_LANE_Y = 470.0
PADDLE_LANE_Y = 477.0
ENCODER_SIGNAL_LANES = {"A": (484.0, 1100.0), "B": (491.0, 1100.0), "D0": (484.0, 1100.0)}
MOTOR_LANES_Y = (728.0, 721.0, 714.0, 707.0)
POWER_BOTTOM_Y = 1006.0
GROUND_BOTTOM_Y = 990.0
THRESHOLD_LANE = (456.0, 750.0, POWER_BOTTOM_Y)
BEAM_LANE = (463.0, 735.0, GROUND_BOTTOM_Y)
SUPPLY_LANES_Y = {"+": 764.0, "−": 776.0}
BRIDGE_LIFT = 11.0
DIRECT_FLOW_LANES = {"rojo": (955.0, POWER_BOTTOM_Y), "negro": (945.0, GROUND_BOTTOM_Y), "amarillo": (935.0, 470.0)}
SUPPLY_FENCE = {WireRole.POWER: (428.0, -316.0, POWER_BOTTOM_Y), WireRole.GROUND: (436.0, -302.0, GROUND_BOTTOM_Y)}
KNOB_LANE = (-30.0, -328.0, 1022.0)
VALVE_KNOB_LANE = (-42.0, -342.0, 1036.0)
BLOWER_TOP_LANES_Y = {"VR": -18.0, "GND": -6.0}
PWM_LANE_Y = 503.0
HALL_LANES_Y = {"negro": 405.0, "rojo": 413.0, "amarillo": 520.0}
MOTOR_LANE_X = 1090.0


def _is_on_board(terminal):
    return isinstance(terminal, Hole | Rail)


def _is_device(terminal, device):
    return isinstance(terminal, DeviceTerminal) and terminal.device is device


def wire_route(wire, actuator):
    start = terminal_point(wire.start, actuator)
    end = terminal_point(wire.end, actuator)
    if _is_on_board(wire.start) and _is_on_board(wire.end):
        return [start, end]
    if _is_device(wire.start, Device.FLOW_SENSOR) and _is_device(wire.end, Device.ARDUINO):
        return _route_flow_to_arduino(wire, start, end)
    if _is_device(wire.end, Device.ENCODER):
        return _route_to_encoder(wire, start, end)
    if wire.role is WireRole.KNOB:
        return _around_outside(start, end, KNOB_LANE)
    if wire.role is WireRole.VALVE_KNOB:
        return _around_outside(start, end, VALVE_KNOB_LANE)
    if _is_device(wire.end, Device.BLOWER_DRIVER) and _is_on_board(wire.start):
        return _through_lane(start, end, BLOWER_TOP_LANES_Y[wire.end.name])
    if _is_device(wire.start, Device.ARDUINO) and wire.role is WireRole.BLOWER:
        return _through_lane(start, end, PWM_LANE_Y)
    if _is_device(wire.start, Device.HALL_SENSOR):
        return _route_from_hall(wire, start, end)
    if _is_device(wire.start, Device.DISPLAY):
        return [start, QPointF(end.x(), start.y()), end]
    if _is_device(wire.end, Device.ARDUINO):
        return _route_to_arduino(wire, start, end)
    if _is_device(wire.end, Device.LED):
        return _route_to_tube(wire, start, end, LED_LONG_LANE, LED_SHORT_LANE)
    if _is_device(wire.end, Device.RECEIVER):
        return _route_to_tube(wire, start, end, RECEIVER_LONG_LANE, RECEIVER_SHORT_LANE)
    if _is_device(wire.start, Device.FLOW_SENSOR):
        return _route_from_flow_sensor(wire, start, end)
    if _is_device(wire.start, Device.ARDUINO):
        return _route_arduino_to_driver(wire, start, end)
    if _is_device(wire.start, Device.MOTOR_SUPPLY):
        return _route_from_supply(wire, start, end)
    if _is_device(wire.start, Device.DRIVER) and _is_device(wire.end, Device.DRIVER):
        return [start, QPointF(start.x(), start.y() - BRIDGE_LIFT), QPointF(end.x(), end.y() - BRIDGE_LIFT), end]
    if _is_device(wire.end, Device.MOTOR):
        return _route_to_motor(start, end)
    if _is_device(wire.end, Device.DRIVER):
        return _route_board_to_driver(wire, start, end)
    return [start, end]


def _through_lane(start, end, lane_y):
    return [start, QPointF(start.x(), lane_y), QPointF(end.x(), lane_y), end]


def _around_outside(start, end, lane):
    top, side, bottom = lane
    return [
        start,
        QPointF(start.x(), top),
        QPointF(side, top),
        QPointF(side, bottom),
        QPointF(end.x(), bottom),
        end,
    ]


def _route_from_hall(wire, start, end):
    return _through_lane(start, end, HALL_LANES_Y[wire.start.name])


def _route_to_motor(start, end):
    return [start, QPointF(MOTOR_LANE_X, start.y()), QPointF(MOTOR_LANE_X, end.y()), end]


def _route_to_encoder(wire, start, end):
    name = wire.end.name
    if name in ENCODER_POWER_LANES:
        lane_y, lane_x = ENCODER_POWER_LANES[name]
    else:
        lane_y, lane_x = ENCODER_SIGNAL_LANES[name]
    return [start, QPointF(start.x(), lane_y), QPointF(lane_x, lane_y), QPointF(lane_x, end.y()), end]


def _route_to_arduino(wire, start, end):
    if wire.role in SUPPLY_FENCE:
        return _around_outside(start, end, SUPPLY_FENCE[wire.role])
    if wire.role is WireRole.THRESHOLD:
        return _around_right(start, end, THRESHOLD_LANE)
    if wire.role is WireRole.BEAM:
        return _around_right(_step_aside(start), end, BEAM_LANE, start)
    return [start, QPointF(start.x(), PADDLE_LANE_Y), QPointF(end.x(), PADDLE_LANE_Y), end]


def _step_aside(point):
    return QPointF(point.x() + 11.0, point.y() + 11.0)


def _around_right(start, end, lane, origin=None):
    lane_y, lane_x, bottom = lane
    points = [] if origin is None else [origin]
    points += [
        start,
        QPointF(start.x(), lane_y),
        QPointF(lane_x, lane_y),
        QPointF(lane_x, bottom),
        QPointF(end.x(), bottom),
        end,
    ]
    return points


def _route_to_tube(wire, start, end, long_lane, short_lane):
    lane_x, lane_y = long_lane if wire.end.name == "larga" else short_lane
    return [start, QPointF(lane_x, start.y()), QPointF(lane_x, lane_y), QPointF(end.x(), lane_y), end]


def _route_from_flow_sensor(wire, start, end):
    if wire.start.name == "rojo":
        lane_x, lane_y = FLOW_RED_LANE
        return [start, QPointF(lane_x, start.y()), QPointF(lane_x, lane_y), QPointF(end.x(), lane_y), end]
    if wire.start.name == "negro":
        return [start, QPointF(FLOW_BLACK_X, start.y()), QPointF(FLOW_BLACK_X, end.y()), end]
    return [
        start,
        QPointF(FLOW_YELLOW_X, start.y()),
        QPointF(FLOW_YELLOW_X, REFERENCE_LANE_Y),
        QPointF(end.x(), REFERENCE_LANE_Y),
        end,
    ]


def _route_flow_to_arduino(wire, start, end):
    lane_x, bottom = DIRECT_FLOW_LANES[wire.start.name]
    return [start, QPointF(lane_x, start.y()), QPointF(lane_x, bottom), QPointF(end.x(), bottom), end]


def _route_arduino_to_driver(wire, start, end):
    index = int(wire.end.name[-1]) - 1 if wire.end.name.startswith("IN") else _step_dir_index(wire.end.name)
    lane_y = MOTOR_LANES_Y[index % len(MOTOR_LANES_Y)]
    return [start, QPointF(start.x(), lane_y), QPointF(end.x(), lane_y), end]


def _step_dir_index(name):
    return ("STEP", "DIR", "EN").index(name)


def _route_from_supply(wire, start, end):
    lane_y = SUPPLY_LANES_Y[wire.start.name]
    return [start, QPointF(start.x(), lane_y), QPointF(end.x(), lane_y), end]


def _route_board_to_driver(wire, start, end):
    lane_y = DRIVER_POWER_LANE_Y if wire.role is WireRole.POWER else DRIVER_GROUND_LANE_Y
    return [start, QPointF(start.x(), lane_y), QPointF(end.x(), lane_y), end]


def _distinct(points):
    kept = [points[0]]
    for point in points[1:]:
        if point != kept[-1]:
            kept.append(point)
    return kept


def rounded_path(points, radius=CORNER_RADIUS):
    points = _distinct(points)
    path = QPainterPath(points[0])
    for index in range(1, len(points) - 1):
        previous, corner, following = points[index - 1], points[index], points[index + 1]
        entry = _towards(corner, previous, radius)
        leaving = _towards(corner, following, radius)
        path.lineTo(entry)
        path.quadTo(corner, leaving)
    path.lineTo(points[-1])
    return path


def _towards(origin, target, distance):
    delta = target - origin
    length = (delta.x() ** 2 + delta.y() ** 2) ** 0.5
    if length == 0:
        return origin
    ratio = min(distance, length / 2) / length
    return QPointF(origin.x() + delta.x() * ratio, origin.y() + delta.y() * ratio)
