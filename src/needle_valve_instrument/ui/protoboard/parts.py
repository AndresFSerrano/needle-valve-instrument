import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainterPath, QPen

from needle_valve_instrument.domain.settings import ActuatorKind
from needle_valve_instrument.domain.wiring import DRIVER_OUTPUTS, encoder_signal_names
from needle_valve_instrument.ui.protoboard.geometry import (
    ANALOG_X,
    BLOWER_CENTER,
    BLOWER_DRIVER_PINS,
    BLOWER_DRIVER_RECT,
    BLOWER_INPUT,
    BLOWER_SUPPLY_RECT,
    BLOWER_SUPPLY_TERMINALS,
    BOARD_RECT,
    COLUMN_STEP,
    COLUMNS,
    DIGITAL_EXTRA_X,
    DIGITAL_HEADER_Y,
    DIGITAL_X,
    DISPLAY_PINS,
    DISPLAY_RECT,
    DRIVER_OUTPUT,
    DRIVER_RECT,
    ENCODER_PINS,
    ENCODER_RECT,
    FLOW_CENTER,
    FLOW_LABEL_RECT,
    FLOW_LEADS,
    HALL_LEADS,
    HALL_WINDOW,
    INLET_CENTER,
    INLET_LABEL_RECT,
    INLET_SIZE,
    LED_LEGS,
    MOTOR_LABEL_RECT,
    MOTOR_RECT,
    OPEN_INLET_LABEL_RECT,
    PADDLE_WINDOW,
    POWER_HEADER_Y,
    POWER_X,
    RAIL_Y,
    RECEIVER_LEGS,
    ROW_Y,
    SUPPLY_RECT,
    SUPPLY_TERMINALS,
    TUBE_POINTS,
    TUBE_WIDTH,
    UNO_RECT,
    VALVE_CENTER,
    column_x,
    driver_pin_names,
    driver_pin_point,
)
from needle_valve_instrument.ui.protoboard.routes import rounded_path

INK = "#2a2f36"
INK_MUTED = "#6b7480"
HOLE = "#3f4246"
RED = "#d9363e"
BLUE = "#2f62c9"
GOLD = "#d8b24a"
METAL = "#b8bec6"
BLACK = "#1b1d21"
UNO_GREEN = "#00838a"
UNO_EDGE = "#00646a"
BROWN = "#7a4a21"
ORANGE = "#e87d1e"
TOLERANCE = "#c9a227"
MARKER = "#e4572e"
BANDS_10K = (BROWN, BLACK, ORANGE, TOLERANCE)
BANDS_220 = (RED, RED, BROWN, TOLERANCE)
TUBE_RADIUS = 30.0
TUBE_ARROW_OFFSET = 70.0
TUBE_ARROW_STEP = 150.0


def _font(size, bold=False):
    font = QFont()
    font.setPixelSize(size)
    font.setBold(bold)
    return font


def _text(painter, rect, text, size=12, color=INK, align=Qt.AlignmentFlag.AlignCenter, bold=False):
    painter.setFont(_font(size, bold))
    painter.setPen(QColor(color))
    painter.drawText(rect, align, text)


def _box(painter, rect, fill, edge=None, radius=4.0, width=1.0):
    painter.setPen(QPen(QColor(edge), width) if edge else Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(QColor(fill)))
    painter.drawRoundedRect(rect, radius, radius)


def _shadow(painter, rect, radius=10.0):
    painter.setPen(Qt.PenStyle.NoPen)
    for offset, alpha in ((7.0, 14), (5.0, 18), (3.0, 24)):
        painter.setBrush(QColor(20, 25, 30, alpha))
        painter.drawRoundedRect(rect.translated(0, offset).adjusted(-1, 0, 1, 1), radius, radius)


def _horizontal_gradient(rect, left, right):
    gradient = QLinearGradient(rect.topLeft(), rect.topRight())
    gradient.setColorAt(0, QColor(left))
    gradient.setColorAt(1, QColor(right))
    return gradient


def _vertical_gradient(rect, top, bottom):
    gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    gradient.setColorAt(0, QColor(top))
    gradient.setColorAt(1, QColor(bottom))
    return QBrush(gradient)


def draw_panel(painter, rect):
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#e8ecf0"))
    painter.drawRoundedRect(rect, 10, 10)


def draw_breadboard(painter):
    _shadow(painter, BOARD_RECT)
    painter.setPen(QPen(QColor("#cfcbbf"), 1.2))
    painter.setBrush(_vertical_gradient(BOARD_RECT, "#fbfaf6", "#efece3"))
    painter.drawRoundedRect(BOARD_RECT, 8, 8)
    groove = QRectF(BOARD_RECT.left(), ROW_Y["f"] + 11, BOARD_RECT.width(), ROW_Y["e"] - ROW_Y["f"] - 22)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#ddd9cd"))
    painter.drawRect(groove)
    _draw_rail_lines(painter)
    _draw_holes(painter)
    _draw_board_labels(painter)


def _draw_rail_lines(painter):
    left = column_x(1) - 8
    right = column_x(COLUMNS) + 8
    lines = (
        (RED, RAIL_Y[("top", "+")] - 13),
        (BLUE, RAIL_Y[("top", "-")] + 13),
        (BLUE, RAIL_Y[("bottom", "-")] - 13),
        (RED, RAIL_Y[("bottom", "+")] + 13),
    )
    for color, y in lines:
        painter.setPen(QPen(QColor(color), 2.2))
        painter.drawLine(QPointF(left, y), QPointF(right, y))


def _draw_holes(painter):
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(HOLE))
    rows = (*ROW_Y.values(), *RAIL_Y.values())
    for column in range(1, COLUMNS + 1):
        x = column_x(column)
        for y in rows:
            painter.drawRoundedRect(QRectF(x - 3, y - 3, 6, 6), 1, 1)


def _draw_board_labels(painter):
    left = QRectF(BOARD_RECT.left() + 6, 0, 22, 16)
    right = QRectF(BOARD_RECT.right() - 28, 0, 22, 16)
    for row, y in ROW_Y.items():
        _text(painter, left.translated(0, y - 8), row, 12, INK_MUTED)
        _text(painter, right.translated(0, y - 8), row, 12, INK_MUTED)
    for column in (1, 5, 10, 15, 20, 25, 30):
        x = column_x(column)
        _text(painter, QRectF(x - 12, ROW_Y["j"] - 26, 24, 16), str(column), 11, INK_MUTED)
        _text(painter, QRectF(x - 12, ROW_Y["a"] + 10, 24, 16), str(column), 11, INK_MUTED)
    for (_, polarity), y in RAIL_Y.items():
        color = RED if polarity == "+" else BLUE
        symbol = "+" if polarity == "+" else "−"
        _text(painter, left.translated(0, y - 8), symbol, 16, color, bold=True)


def draw_comparator(painter):
    x0 = column_x(20)
    x1 = column_x(23)
    for x in (x0, x0 + COLUMN_STEP, x0 + 2 * COLUMN_STEP, x1):
        _box(painter, QRectF(x - 3.5, ROW_Y["f"] - 4, 7, 12), METAL, None, 1)
        _box(painter, QRectF(x - 3.5, ROW_Y["e"] - 8, 7, 12), METAL, None, 1)
    rect = QRectF(x0 - 11, ROW_Y["f"] + 5, x1 - x0 + 22, ROW_Y["e"] - ROW_Y["f"] - 10)
    _shadow(painter, rect, 3)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(_vertical_gradient(rect, "#3a3d42", "#1f2125"))
    painter.drawRoundedRect(rect, 3, 3)
    painter.setBrush(QColor("#111214"))
    painter.drawChord(QRectF(rect.left() - 8, rect.center().y() - 8, 16, 16), -90 * 16, 180 * 16)
    painter.setBrush(QColor("#8d9096"))
    painter.drawEllipse(QPointF(rect.left() + 8, rect.bottom() - 7), 2.4, 2.4)
    _text(painter, rect, "LM358", 12, "#f2f3f4", bold=True)


def draw_trimmer(painter):
    rect = QRectF(column_x(12) - 13, ROW_Y["e"] - 28, 2 * COLUMN_STEP + 26, 36)
    _shadow(painter, rect, 3)
    painter.setPen(QPen(QColor("#1b3f8b"), 1))
    painter.setBrush(_vertical_gradient(rect, "#4a7fe6", "#2a5dc2"))
    painter.drawRoundedRect(rect, 3, 3)
    screw = QPointF(rect.right() - 12, rect.center().y())
    painter.setPen(QPen(QColor("#8c6d1f"), 1))
    painter.setBrush(QColor(GOLD))
    painter.drawEllipse(screw, 7, 7)
    painter.setPen(QPen(QColor("#6d5416"), 1.6))
    painter.drawLine(QPointF(screw.x() - 4, screw.y()), QPointF(screw.x() + 4, screw.y()))
    label = QRectF(rect.left() + 3, rect.top(), rect.width() - 24, rect.height())
    _text(painter, label, "20 k", 11, "#ffffff", bold=True)


def draw_resistor(painter, start, end, bands, label, length=32.0, body=0.5):
    painter.setPen(QPen(QColor("#9aa0a8"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(start, end)
    center = start + (end - start) * body
    delta = end - start
    angle = math.degrees(math.atan2(delta.y(), delta.x())) - 90
    painter.save()
    painter.translate(center)
    painter.rotate(angle)
    rect = QRectF(-7.5, -length / 2, 15, length)
    painter.setPen(QPen(QColor("#a98a5a"), 0.8))
    painter.setBrush(_vertical_gradient(rect, "#efd9b0", "#dcc08e"))
    painter.drawRoundedRect(rect, 6, 6)
    painter.setPen(Qt.PenStyle.NoPen)
    step = (length - 10) / len(bands)
    for index, color in enumerate(bands):
        painter.setBrush(QColor(color))
        offset = rect.top() + 5 + index * step * 0.85 + (step * 0.5 if index == len(bands) - 1 else 0)
        painter.drawRect(QRectF(rect.left() + 0.5, offset, rect.width() - 1, 3))
    painter.restore()
    if label:
        draw_resistor_label(painter, QPointF(center.x() - 7.5, center.y()), label)


def draw_resistor_label(painter, right_middle, label):
    label_rect = QRectF(right_middle.x() - 60, right_middle.y() - 9, 56, 18)
    _text(painter, label_rect, label, 11, INK, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, True)


def draw_board_components(painter):
    draw_trimmer(painter)
    draw_comparator(painter)
    bottom_resistor = QPointF(column_x(22), ROW_Y["b"]), QPointF(column_x(22), RAIL_Y[("bottom", "-")])
    parallel_resistor = QPointF(column_x(22), ROW_Y["a"]), QPointF(column_x(21), RAIL_Y[("bottom", "-")])
    top_resistor = QPointF(column_x(28), RAIL_Y[("top", "+")]), QPointF(column_x(28), ROW_Y["j"])
    draw_resistor(painter, *bottom_resistor, BANDS_10K, "", 26.0, 0.32)
    draw_resistor(painter, *parallel_resistor, BANDS_10K, "", 20.0, 0.62)
    draw_resistor_label(painter, QPointF(column_x(20) - 10, ROW_Y["a"] + 14), "2 × 10 kΩ")
    draw_resistor(painter, *top_resistor, BANDS_220, "")
    label = QRectF(column_x(28) + 6, BOARD_RECT.top(), 48, 15)
    _text(painter, label, "220 Ω", 11, INK, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, True)


def draw_arduino(painter, name):
    _shadow(painter, UNO_RECT, 8)
    _draw_usb_and_jack(painter)
    painter.setPen(QPen(QColor(UNO_EDGE), 1.4))
    painter.setBrush(_vertical_gradient(UNO_RECT, "#05959d", UNO_GREEN))
    painter.drawRoundedRect(UNO_RECT, 8, 8)
    _draw_uno_details(painter, name)
    _draw_header(painter, DIGITAL_HEADER_Y, sorted(DIGITAL_X.values()))
    _draw_header(painter, DIGITAL_HEADER_Y, sorted(DIGITAL_EXTRA_X.values()))
    _draw_header(painter, POWER_HEADER_Y, sorted(ANALOG_X.values()))
    _draw_header(painter, POWER_HEADER_Y, sorted(POWER_X.values()))
    _draw_uno_labels(painter)


def _draw_usb_and_jack(painter):
    usb = QRectF(UNO_RECT.left() - 22, UNO_RECT.top() + 26, 78, 62)
    painter.setPen(QPen(QColor("#7d848c"), 1))
    painter.setBrush(_vertical_gradient(usb, "#d9dde1", "#a5abb2"))
    painter.drawRoundedRect(usb, 3, 3)
    jack = QRectF(UNO_RECT.left() - 14, UNO_RECT.bottom() - 74, 66, 50)
    _box(painter, jack, BLACK, "#000000", 3)


def _draw_uno_details(painter, name):
    chip = QRectF(UNO_RECT.left() + 215, UNO_RECT.bottom() - 92, 200, 40)
    for index in range(14):
        x = chip.left() + 8 + index * 14
        _box(painter, QRectF(x, chip.top() - 4, 6, 5), METAL, None, 0.5)
        _box(painter, QRectF(x, chip.bottom() - 1, 6, 5), METAL, None, 0.5)
    _box(painter, chip, BLACK, None, 3)
    _text(painter, chip, "ATMEGA328P", 12, "#c9ccd1", bold=True)
    _text(painter, QRectF(UNO_RECT.left() + 80, UNO_RECT.top() + 62, 340, 46), name, 24, "#eefcfc", bold=True)
    _box(painter, QRectF(UNO_RECT.left() + 72, UNO_RECT.top() + 118, 18, 18), "#d6d8dc", "#8a8f96", 3)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#7dff8f"))
    painter.drawEllipse(QPointF(UNO_RECT.left() + 112, UNO_RECT.top() + 127), 3.2, 3.2)
    _text(painter, QRectF(UNO_RECT.left() + 118, UNO_RECT.top() + 118, 30, 18), "ON", 10, "#eefcfc")


def _draw_header(painter, y, positions):
    rect = QRectF(positions[0] - 10, y - 8, positions[-1] - positions[0] + 20, 16)
    _box(painter, rect, BLACK, "#000000", 2)
    for x in positions:
        _box(painter, QRectF(x - 3, y - 3, 6, 6), GOLD, None, 1)


def _draw_uno_labels(painter):
    top = DIGITAL_HEADER_Y + 10
    bottom = POWER_HEADER_Y - 26
    for pin, x in DIGITAL_X.items():
        _text(painter, QRectF(x - 11, top, 22, 15), str(pin), 10, "#ffffff")
    for label, x in DIGITAL_EXTRA_X.items():
        _text(painter, QRectF(x - 11, top, 22, 15), label, 8, "#d5f3f4")
    for channel, x in ANALOG_X.items():
        _text(painter, QRectF(x - 11, bottom, 22, 15), f"A{channel}", 10, "#ffffff")
    for label, x in POWER_X.items():
        text = "GND" if label == "GND2" else label
        _text(painter, QRectF(x - 13, bottom, 26, 15), text, 8, "#ffffff")


def draw_tube(painter, blower):
    path = rounded_path(list(TUBE_POINTS), TUBE_RADIUS)
    cap = Qt.PenCapStyle.FlatCap
    join = Qt.PenJoinStyle.RoundJoin
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(20, 25, 30, 24), TUBE_WIDTH + 2, Qt.PenStyle.SolidLine, cap, join))
    painter.drawPath(path.translated(0, 4))
    painter.setPen(QPen(QColor("#8fb2c8"), TUBE_WIDTH, Qt.PenStyle.SolidLine, cap, join))
    painter.drawPath(path)
    painter.setPen(QPen(QColor("#c4e1f1"), TUBE_WIDTH - 3, Qt.PenStyle.SolidLine, cap, join))
    painter.drawPath(path)
    painter.setPen(QPen(QColor(255, 255, 255, 110), 5, Qt.PenStyle.SolidLine, cap, join))
    painter.drawPath(path.translated(-5, -5))
    _draw_tube_arrows(painter, path)
    _draw_outlet(painter, TUBE_POINTS[-1])
    if not blower:
        _draw_open_inlet(painter, TUBE_POINTS[0])


def _draw_tube_arrows(painter, path):
    length = path.length()
    distance = TUBE_ARROW_OFFSET
    painter.setPen(QPen(QColor("#3f7ea3"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    while distance < length:
        percent = path.percentAtLength(distance)
        painter.save()
        painter.translate(path.pointAtPercent(percent))
        painter.rotate(-path.angleAtPercent(percent))
        painter.drawLine(QPointF(-7, -6), QPointF(0, 0))
        painter.drawLine(QPointF(-7, 6), QPointF(0, 0))
        painter.restore()
        distance += TUBE_ARROW_STEP


def _draw_outlet(painter, end):
    half = TUBE_WIDTH / 2
    _box(painter, QRectF(end.x() - half - 3, end.y() - 6, TUBE_WIDTH + 6, 8), "#a9d3ea", "#6f97b0", 2)
    painter.setPen(QPen(QColor("#3f7ea3"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    tip = QPointF(end.x(), end.y() + 40)
    painter.drawLine(QPointF(end.x(), end.y() + 10), tip)
    painter.drawLine(tip, QPointF(tip.x() - 7, tip.y() - 8))
    painter.drawLine(tip, QPointF(tip.x() + 7, tip.y() - 8))
    _text(painter, QRectF(end.x() - 50, tip.y() + 4, 100, 18), "Salida", 13, INK, bold=True)


def _draw_open_inlet(painter, start):
    half = TUBE_WIDTH / 2
    _box(painter, QRectF(start.x() - 2, start.y() - half - 3, 8, TUBE_WIDTH + 6), "#a9d3ea", "#6f97b0", 2)
    align = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    _text(painter, OPEN_INLET_LABEL_RECT, "Entrada", 13, INK, align, True)


def draw_inlet_sensor(painter, hall, paddle, hall_angle=0.0, paddle_angle=0.0):
    if hall:
        _draw_hall_leads(painter)
    if paddle:
        _draw_diode(painter, LED_LEGS, INLET_CENTER.y() - INLET_SIZE[1] / 2, "#f6f7fb", "LED IR", True)
        _draw_diode(painter, RECEIVER_LEGS, INLET_CENTER.y() + INLET_SIZE[1] / 2, "#17191c", "Receptor IR", False)
    width, height = INLET_SIZE
    body = QRectF(INLET_CENTER.x() - width / 2, INLET_CENTER.y() - height / 2, width, height)
    _shadow(painter, body, height / 2)
    painter.setPen(QPen(QColor("#2b2e33"), 1.4))
    painter.setBrush(_vertical_gradient(body, "#4a4e55", "#1f2125"))
    painter.drawRoundedRect(body, height / 2, height / 2)
    for center in (PADDLE_WINDOW, HALL_WINDOW):
        painter.setPen(QPen(QColor("#6b7078"), 1.6))
        painter.setBrush(QColor("#c9d6df"))
        painter.drawEllipse(center, 28, 28)
    _draw_rotor(painter, PADDLE_WINDOW, paddle_angle)
    _draw_flow_blades(painter, HALL_WINDOW, hall_angle)
    label = QRectF(body.left(), INLET_CENTER.y() + 31, body.width(), 16)
    _text(painter, label, "YF-S201", 12, "#ffffff", bold=True)


def _draw_hall_leads(painter):
    leads = (("rojo", RED), ("negro", BLACK), ("amarillo", "#e0b000"))
    for name, color in leads:
        point = HALL_LEADS[name]
        painter.setPen(QPen(QColor(color), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(point, QPointF(point.x(), INLET_CENTER.y()))


def draw_valve(painter):
    center = VALVE_CENTER
    stem = QRectF(center.x() - 4, center.y(), 8, MOTOR_RECT.top() - center.y() + 6)
    painter.setPen(QPen(QColor("#6a6e74"), 1))
    painter.setBrush(QBrush(_horizontal_gradient(stem, "#e3e6ea", "#8d939b")))
    painter.drawRect(stem)
    collar = QRectF(center.x() - 11, center.y() + 26, 22, 18)
    _box(painter, collar, "#c79a2e", "#7d5f17", 3)
    body = QRectF(center.x() - 26, center.y() - 24, 52, 48)
    _shadow(painter, body, 5)
    painter.setPen(QPen(QColor("#7d5f17"), 1.2))
    painter.setBrush(_vertical_gradient(body, "#f0cf6a", "#b8892a"))
    painter.drawRoundedRect(body, 5, 5)
    painter.setPen(QPen(QColor("#5b4410"), 1.2))
    painter.setBrush(QColor("#5b4410"))
    bowtie = QPainterPath(QPointF(center.x() - 15, center.y() - 10))
    bowtie.lineTo(QPointF(center.x() + 15, center.y() + 10))
    bowtie.lineTo(QPointF(center.x() + 15, center.y() - 10))
    bowtie.lineTo(QPointF(center.x() - 15, center.y() + 10))
    bowtie.closeSubpath()
    painter.drawPath(bowtie)
    label = QRectF(center.x() - 90, center.y() - 50, 180, 20)
    _text(painter, label, "Válvula de aguja", 13, INK, bold=True)


def _draw_rotor(painter, center, angle):
    painter.save()
    painter.translate(center)
    painter.rotate(angle)
    painter.setPen(QPen(QColor("#3a3d42"), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
    painter.drawLine(QPointF(-17, -17), QPointF(17, 17))
    painter.drawLine(QPointF(-17, 17), QPointF(17, -17))
    painter.setPen(QPen(QColor(MARKER), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
    painter.drawLine(QPointF(5, -5), QPointF(17, -17))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(METAL))
    painter.drawEllipse(QPointF(0, 0), 4, 4)
    painter.restore()


def _draw_diode(painter, legs, edge_y, color, label, above):
    long_leg = legs["larga"]
    short_leg = legs["corta"]
    center_x = (long_leg.x() + short_leg.x()) / 2
    body_height = 26.0
    body_y = edge_y - body_height - 2 if above else edge_y + 2
    near_y = body_y if above else body_y + body_height
    painter.setPen(QPen(QColor("#8c929a"), 2.2))
    painter.drawLine(long_leg, QPointF(long_leg.x(), near_y))
    painter.drawLine(short_leg, QPointF(short_leg.x(), near_y))
    painter.setPen(QPen(QColor("#6d737b"), 1))
    painter.setBrush(QColor(color))
    path = QPainterPath()
    body = QRectF(center_x - 13, body_y, 26, body_height)
    path.addRoundedRect(body, 12, 12)
    painter.drawPath(path)
    if above:
        align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        _text(painter, QRectF(center_x + 26, body_y + 2, 110, 20), label, 13, INK, align, True)
        return
    align = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    _text(painter, QRectF(center_x - 136, body_y + 2, 110, 20), label, 13, INK, align, True)


def draw_flow_sensor(painter, angle=0.0):
    center = FLOW_CENTER
    for y in (center.y() - 92, center.y() + 48):
        _box(painter, QRectF(center.x() - 22, y, 44, 44), "#f3f4f5", "#a8aeb6", 3)
    leads = (("rojo", RED), ("negro", BLACK), ("amarillo", "#e0b000"))
    for name, color in leads:
        point = FLOW_LEADS[name]
        painter.setPen(QPen(QColor(color), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(point, QPointF(center.x() - 48, center.y() + (point.y() - center.y()) * 0.55))
    body = QRectF(center.x() - 54, center.y() - 54, 108, 108)
    _shadow(painter, body, 54)
    painter.setPen(QPen(QColor("#9aa1a9"), 1.4))
    painter.setBrush(_vertical_gradient(body, "#ffffff", "#d9dde1"))
    painter.drawEllipse(body)
    painter.setPen(QPen(QColor("#a9afb7"), 1.6))
    painter.setBrush(QColor("#c9d6df"))
    painter.drawEllipse(center, 28, 28)
    _draw_flow_blades(painter, center, angle)
    align = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    _text(painter, FLOW_LABEL_RECT, "YF-S401", 14, INK, align, True)


def _draw_flow_blades(painter, center, angle):
    painter.save()
    painter.translate(center)
    painter.rotate(angle)
    painter.setPen(QPen(QColor("#5e6b76"), 3))
    for dx, dy in ((20, 0), (0, 20), (14, 14), (14, -14)):
        painter.drawLine(QPointF(-dx, -dy), QPointF(dx, dy))
    painter.setPen(QPen(QColor(MARKER), 3.4))
    painter.drawLine(QPointF(0, -6), QPointF(0, -20))
    painter.restore()


def _draw_spin_label(painter, rect, spin, color):
    if spin is not None:
        _text(painter, rect, spin.label, 12, color, bold=True)


def draw_driver(painter, actuator):
    if actuator is ActuatorKind.STEP_DIR:
        _draw_step_dir_driver(painter, actuator)
    elif actuator is ActuatorKind.FOUR_PHASE:
        _draw_four_phase_driver(painter, actuator)


def _draw_driver_board(painter, actuator, fill, edge):
    _shadow(painter, DRIVER_RECT, 6)
    painter.setPen(QPen(QColor(edge), 1.4))
    painter.setBrush(_vertical_gradient(DRIVER_RECT, fill, edge))
    painter.drawRoundedRect(DRIVER_RECT, 6, 6)
    for name in driver_pin_names(actuator):
        point = driver_pin_point(name, actuator)
        _box(painter, QRectF(point.x() - 6, point.y() - 1, 12, 13), BLACK, None, 1)
        _box(painter, QRectF(point.x() - 2.5, point.y() + 3, 5, 5), GOLD, None, 1)
        label = QRectF(point.x() - 14, point.y() + 15, 28, 16)
        _text(painter, label, name, 8, "#ffffff", bold=True)
    _box(painter, QRectF(DRIVER_OUTPUT.x() - 24, DRIVER_OUTPUT.y() - 18, 24, 36), "#f0f0ec", "#a7a79f", 2)


def _draw_step_dir_driver(painter, actuator):
    _draw_driver_board(painter, actuator, "#2c3e8c", "#1c2a66")
    sink = QRectF(DRIVER_RECT.left() + 70, DRIVER_RECT.top() + 56, 92, 62)
    _box(painter, sink, "#c9ced4", "#8d939b", 2)
    painter.setPen(QPen(QColor("#8d939b"), 2))
    for index in range(1, 8):
        x = sink.left() + index * sink.width() / 8
        painter.drawLine(QPointF(x, sink.top() + 4), QPointF(x, sink.bottom() - 4))
    label = QRectF(DRIVER_RECT.left(), DRIVER_RECT.bottom() - 42, 232, 36)
    _text(painter, label, "Driver A4988", 16, "#ffffff", bold=True)


def _draw_four_phase_driver(painter, actuator):
    _draw_driver_board(painter, actuator, "#1f7a4d", "#14573a")
    chip = QRectF(DRIVER_RECT.left() + 56, DRIVER_RECT.top() + 66, 120, 34)
    _box(painter, chip, BLACK, None, 2)
    _text(painter, chip, "ULN2003", 12, "#d9dde1", bold=True)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#ff5a5a"))
    for index in range(4):
        painter.drawEllipse(QPointF(DRIVER_RECT.left() + 28, DRIVER_RECT.top() + 58 + index * 16), 4.5, 4.5)
    label = QRectF(DRIVER_RECT.left(), DRIVER_RECT.bottom() - 42, 232, 36)
    _text(painter, label, "Driver ULN2003", 16, "#ffffff", bold=True)


def draw_motor(painter, actuator, spin=None):
    if actuator is ActuatorKind.STEP_DIR:
        _draw_square_motor(painter, spin)
    elif actuator is ActuatorKind.FOUR_PHASE:
        _draw_round_motor(painter, spin)


def _motor_label_rect(rect):
    return QRectF(rect.left(), rect.center().y() + 32, rect.width(), 20)


def _draw_square_motor(painter, spin):
    rect = MOTOR_RECT
    _shadow(painter, rect, 8)
    painter.setPen(QPen(QColor("#15171a"), 1.2))
    painter.setBrush(_vertical_gradient(rect, "#4b4f55", "#26282c"))
    painter.drawRoundedRect(rect, 8, 8)
    painter.setPen(QPen(QColor("#6a6e74"), 1))
    painter.setBrush(QColor(METAL))
    far_x = rect.width() - 14
    far_y = rect.height() - 14
    for dx, dy in ((14, 14), (far_x, 14), (14, far_y), (far_x, far_y)):
        painter.drawEllipse(QPointF(rect.left() + dx, rect.top() + dy), 5, 5)
    _draw_motor_shaft(painter, rect, spin)
    _draw_spin_label(painter, _motor_label_rect(rect), spin, "#ffffff")
    _draw_motor_label(painter)


def _draw_round_motor(painter, spin):
    rect = MOTOR_RECT
    _shadow(painter, rect, 75)
    painter.setPen(QPen(QColor("#878d94"), 1.2))
    painter.setBrush(_vertical_gradient(rect, "#e4e7ea", "#aeb4bb"))
    painter.drawEllipse(rect)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#2e62b5"))
    painter.drawRoundedRect(QRectF(rect.center().x() - 34, rect.top() - 6, 68, 18), 4, 4)
    _draw_motor_shaft(painter, rect, spin)
    _draw_spin_label(painter, _motor_label_rect(rect), spin, INK)
    _draw_motor_label(painter)


def _draw_motor_label(painter):
    align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
    _text(painter, MOTOR_LABEL_RECT, "Motor de paso", 13, INK, align, True)


def _draw_motor_shaft(painter, rect, spin):
    center = rect.center()
    painter.setPen(QPen(QColor("#7b8087"), 1))
    painter.setBrush(QColor("#c5c9ce"))
    painter.drawEllipse(center, 28, 28)
    painter.save()
    painter.translate(center)
    painter.rotate(spin.angle if spin is not None else 0.0)
    painter.setPen(QPen(QColor(MARKER), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(0, -12), QPointF(0, -24))
    painter.setPen(QPen(QColor("#7b8087"), 1))
    painter.setBrush(QColor("#f0f1f3"))
    painter.drawEllipse(QPointF(0, 0), 9, 9)
    painter.setPen(QPen(QColor("#7b8087"), 1.6))
    painter.drawLine(QPointF(-7, -5), QPointF(7, -5))
    painter.restore()


def draw_encoder(painter, kind, spin=None):
    rect = ENCODER_RECT
    painter.setPen(QPen(QColor("#6f757d"), 2.4, Qt.PenStyle.DashLine))
    coupling_y = rect.center().y()
    motor_x = MOTOR_RECT.center().x()
    painter.drawLine(QPointF(motor_x, MOTOR_RECT.bottom() - 4), QPointF(motor_x, rect.top()))
    _shadow(painter, rect, 5)
    painter.setPen(QPen(QColor("#0f3f33"), 1.2))
    painter.setBrush(_vertical_gradient(rect, "#1c6d58", "#11493b"))
    painter.drawRoundedRect(rect, 5, 5)
    _draw_encoder_disc(painter, QPointF(rect.right() - 36, coupling_y), spin)
    align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
    for name in ("VCC", "GND", *encoder_signal_names(kind)):
        point = ENCODER_PINS[name]
        _text(painter, QRectF(point.x() + 13, point.y() - 8, 38, 16), name, 10, "#ffffff", align, True)
    if spin is None:
        _text(painter, QRectF(rect.left() + 56, rect.top(), 110, rect.height()), "Encoder", 16, "#ffffff", bold=True)
        return
    _text(painter, QRectF(rect.left() + 56, rect.top() + 8, 110, 24), "Encoder", 16, "#ffffff", bold=True)
    _draw_spin_label(painter, QRectF(rect.left() + 56, rect.top() + 34, 110, 20), spin, "#dff5ec")


def _draw_encoder_disc(painter, center, spin):
    painter.save()
    painter.translate(center)
    painter.rotate(spin.angle if spin is not None else 0.0)
    painter.setPen(QPen(QColor("#2b2e33"), 1.2))
    painter.setBrush(QColor("#3b3f45"))
    painter.drawEllipse(QPointF(0, 0), 24, 24)
    painter.setPen(QPen(QColor("#d8dce0"), 1.2))
    for dx, dy in ((14, 0), (0, 14), (10, 10), (10, -10)):
        painter.drawLine(QPointF(-dx, -dy), QPointF(dx, dy))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(MARKER))
    painter.drawEllipse(QPointF(0, -19), 3.6, 3.6)
    painter.setBrush(QColor(METAL))
    painter.drawEllipse(QPointF(0, 0), 6, 6)
    painter.restore()


def draw_supply(painter):
    rect = SUPPLY_RECT
    _shadow(painter, rect, 6)
    painter.setPen(QPen(QColor("#000000"), 1))
    painter.setBrush(_vertical_gradient(rect, "#3b3f45", "#1c1e22"))
    painter.drawRoundedRect(rect, 6, 6)
    _text(painter, QRectF(rect.left(), rect.top() + 8, rect.width(), 22), "Fuente del motor", 13, "#ffffff", bold=True)
    for name, point in SUPPLY_TERMINALS.items():
        color = RED if name == "+" else "#111214"
        painter.setPen(QPen(QColor("#b8bec6"), 1.4))
        painter.setBrush(QColor(color))
        painter.drawEllipse(QPointF(point.x(), point.y() - 18), 10, 10)
        _text(painter, QRectF(point.x() - 10, point.y() - 28, 20, 20), name, 14, "#ffffff", bold=True)


KNOB_SWEEP_DEGREES = 270.0


def _knob_tip(knob, percent, length):
    degrees = -KNOB_SWEEP_DEGREES / 2 + KNOB_SWEEP_DEGREES * (percent or 0.0) / 100
    radians = math.radians(degrees)
    return QPointF(knob.x() + length * math.sin(radians), knob.y() - length * math.cos(radians))


def draw_potentiometer(painter, first_column, percent=None):
    left = column_x(first_column)
    right = column_x(first_column + 2)
    for x in (left, column_x(first_column + 1), right):
        _box(painter, QRectF(x - 2.5, ROW_Y["f"] - 4, 5, 10), METAL, None, 1)
    rect = QRectF(left - 13, ROW_Y["f"] + 2, right - left + 26, 30)
    _shadow(painter, rect, 3)
    painter.setPen(QPen(QColor("#0f1012"), 1))
    painter.setBrush(_vertical_gradient(rect, "#3a3d42", "#1f2125"))
    painter.drawRoundedRect(rect, 3, 3)
    knob = QPointF(rect.right() - 15, rect.center().y())
    painter.setPen(QPen(QColor("#6d737b"), 1))
    painter.setBrush(QColor(METAL))
    painter.drawEllipse(knob, 10, 10)
    painter.setPen(QPen(QColor(MARKER), 2))
    tip = QPointF(knob.x(), knob.y() - 9) if percent is None else _knob_tip(knob, percent, 9)
    painter.drawLine(knob, tip)
    label = QRectF(rect.left() + 2, rect.top(), rect.width() - 28, rect.height())
    _text(painter, label, "10 k", 11, "#ffffff", bold=True)
    if percent is not None:
        _draw_reading_pill(painter, QPointF(rect.center().x(), rect.bottom() + 11), f"{percent:.0f} %")


def _draw_reading_pill(painter, center, text):
    pill = QRectF(center.x() - 22, center.y() - 8, 44, 16)
    painter.setPen(QPen(QColor("#0f1012"), 1))
    painter.setBrush(_vertical_gradient(pill, "#3a3d42", "#1f2125"))
    painter.drawRoundedRect(pill, 8, 8)
    _text(painter, pill, text, 11, "#ffffff", bold=True)


def draw_filter(painter):
    start = QPointF(column_x(9), ROW_Y["c"])
    end = QPointF(column_x(7), ROW_Y["c"])
    draw_resistor(painter, start, end, BANDS_10K, "", 26.0)
    label = QRectF(column_x(7), ROW_Y["d"] - 10, column_x(9) - column_x(7), 16)
    _text(painter, label, "10 kΩ", 11, INK, bold=True)
    _draw_capacitor(painter, QPointF(column_x(7), ROW_Y["b"]), QPointF(column_x(7), RAIL_Y[("bottom", "-")]))


def _draw_capacitor(painter, top, bottom):
    painter.setPen(QPen(QColor("#9aa0a8"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(top, bottom)
    body = QRectF(top.x() - 9, top.y() + 8, 18, 30)
    painter.setPen(QPen(QColor("#0d1a3a"), 1))
    painter.setBrush(_vertical_gradient(body, "#2c4fa3", "#1a3270"))
    painter.drawRoundedRect(body, 4, 4)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#c9d3ea"))
    painter.drawRect(QRectF(body.left() + 2, body.bottom() - 9, body.width() - 4, 5))
    align = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    _text(painter, QRectF(body.left() - 50, body.top() - 2, 46, 16), "10 µF", 11, INK, align, True)


def draw_blower_driver(painter):
    rect = BLOWER_DRIVER_RECT
    _shadow(painter, rect, 6)
    painter.setPen(QPen(QColor("#5a1414"), 1.4))
    painter.setBrush(_vertical_gradient(rect, "#a8322e", "#6e1d1b"))
    painter.drawRoundedRect(rect, 6, 6)
    for name, point in BLOWER_DRIVER_PINS.items():
        if name == DRIVER_OUTPUTS:
            _box(painter, QRectF(point.x() - 26, point.y() - 22, 52, 22), "#f0f0ec", "#a7a79f", 2)
            continue
        top = point.y() == rect.top()
        pin = QRectF(point.x() - 6, point.y() - (1 if top else 12), 12, 13)
        _box(painter, pin, BLACK if top else "#2f7d3a", None, 1)
        _box(painter, QRectF(point.x() - 2.5, pin.top() + 4, 5, 5), GOLD, None, 1)
        label_y = point.y() + 14 if top else point.y() - 30
        _text(painter, QRectF(point.x() - 16, label_y, 32, 16), name, 9, "#ffffff", bold=True)
    chip = QRectF(rect.left() + 92, rect.top() + 30, 60, 34)
    _box(painter, chip, BLACK, None, 2)
    _text(painter, chip, "ZS-X11H", 9, "#d9dde1", bold=True)
    label = QRectF(rect.left(), rect.top() + 64, rect.width(), 26)
    _text(painter, label, "Driver BLDC", 16, "#ffffff", bold=True)


def draw_blower(painter, angle=0.0):
    center = BLOWER_CENTER
    frame = QRectF(center.x() - 62, center.y() - 62, 124, 124)
    _shadow(painter, frame, 12)
    painter.setPen(QPen(QColor("#15171a"), 1.2))
    painter.setBrush(_vertical_gradient(frame, "#43474d", "#24262a"))
    painter.drawRoundedRect(frame, 12, 12)
    painter.setPen(QPen(QColor("#6a6e74"), 1))
    painter.setBrush(QColor("#2c2f34"))
    painter.drawEllipse(center, 52, 52)
    painter.save()
    painter.translate(center)
    painter.rotate(angle)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#5b6068"))
    for index in range(7):
        painter.save()
        painter.rotate(index * 360.0 / 7)
        path = QPainterPath(QPointF(0, -14))
        path.quadTo(QPointF(22, -30), QPointF(8, -48))
        path.quadTo(QPointF(-2, -30), QPointF(-6, -14))
        painter.drawPath(path)
        painter.restore()
    painter.setBrush(QColor("#1b1d21"))
    painter.drawEllipse(QPointF(0, 0), 15, 15)
    painter.restore()
    _box(painter, QRectF(BLOWER_INPUT.x() - 26, BLOWER_INPUT.y(), 52, 14), "#f0f0ec", "#a7a79f", 2)
    outlet = QRectF(frame.right() - 2, center.y() - TUBE_WIDTH / 2 - 3, 10, TUBE_WIDTH + 6)
    _box(painter, outlet, "#43474d", "#15171a", 2)
    align = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    _text(painter, INLET_LABEL_RECT, "Entrada", 13, INK, align, True)
    title = QRectF(frame.left() - 20, frame.bottom() + 4, frame.width() + 40, 20)
    _text(painter, title, "Soplador", 13, INK, bold=True)
    _text(painter, title.translated(0, 18), "BFN0724SS · 24 V", 10, INK_MUTED)


def draw_blower_supply(painter):
    rect = BLOWER_SUPPLY_RECT
    _shadow(painter, rect, 6)
    painter.setPen(QPen(QColor("#000000"), 1))
    painter.setBrush(_vertical_gradient(rect, "#3b3f45", "#1c1e22"))
    painter.drawRoundedRect(rect, 6, 6)
    label = QRectF(rect.left(), rect.top() + 48, rect.width(), 28)
    _text(painter, label, "Fuente 12 V", 13, "#ffffff", bold=True)
    for name, point in BLOWER_SUPPLY_TERMINALS.items():
        color = RED if name == "+" else "#111214"
        painter.setPen(QPen(QColor("#b8bec6"), 1.4))
        painter.setBrush(QColor(color))
        painter.drawEllipse(QPointF(point.x(), point.y() + 28), 10, 10)
        _text(painter, QRectF(point.x() - 10, point.y() + 18, 20, 20), name, 14, "#ffffff", bold=True)


def draw_display(painter):
    rect = DISPLAY_RECT
    _shadow(painter, rect, 5)
    painter.setPen(QPen(QColor("#0d4d2a"), 1.2))
    painter.setBrush(_vertical_gradient(rect, "#1f8a4c", "#156a39"))
    painter.drawRoundedRect(rect, 5, 5)
    bezel = QRectF(rect.left() + 12, rect.top() + 14, rect.width() - 60, rect.height() - 28)
    _box(painter, bezel, BLACK, None, 3)
    screen = bezel.adjusted(6, 6, -6, -6)
    _box(painter, screen, "#3d6fd6", "#2a55b0", 2)
    font = QFont("Menlo")
    font.setPixelSize(13)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QColor("#eef4ff"))
    painter.drawText(screen, Qt.AlignmentFlag.AlignCenter, "Pantalla\n16x2")
    align = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    for name, point in DISPLAY_PINS.items():
        _box(painter, QRectF(rect.right() - 2, point.y() - 3, point.x() - rect.right() + 2, 6), GOLD, None, 1)
        _text(painter, QRectF(rect.right() - 44, point.y() - 8, 38, 16), name, 9, "#ffffff", align, True)
