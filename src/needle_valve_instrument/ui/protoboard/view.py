from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPathStroker, QPen
from PySide6.QtWidgets import QWidget

from needle_valve_instrument.domain.settings import ActuatorKind, EncoderKind
from needle_valve_instrument.domain.wiring import Device, DeviceTerminal, WireRole
from needle_valve_instrument.ui.protoboard.geometry import CANVAS_RECT
from needle_valve_instrument.ui.protoboard.live import BenchSignal, GlowTracker
from needle_valve_instrument.ui.protoboard.parts import (
    draw_arduino,
    draw_blower,
    draw_blower_driver,
    draw_blower_supply,
    draw_board_components,
    draw_breadboard,
    draw_display,
    draw_driver,
    draw_encoder,
    draw_filter,
    draw_flow_sensor,
    draw_inlet_sensor,
    draw_motor,
    draw_panel,
    draw_potentiometer,
    draw_supply,
    draw_tube,
    draw_valve,
)
from needle_valve_instrument.ui.protoboard.routes import rounded_path, wire_route

ROLE_COLORS = {
    WireRole.POWER: "#e23b3b",
    WireRole.GROUND: "#26292e",
    WireRole.CURSOR: "#f28c28",
    WireRole.THRESHOLD: "#3aa655",
    WireRole.BEAM: "#1fb6c9",
    WireRole.RECEIVER: "#8c5a42",
    WireRole.PADDLE: "#2f78c4",
    WireRole.LED: "#9467bd",
    WireRole.REFERENCE: "#e0b000",
    WireRole.MOTOR: "#d9539c",
    WireRole.ENCODER: "#6f4bd8",
    WireRole.HALL: "#8cc63f",
    WireRole.KNOB: "#607d8b",
    WireRole.BLOWER: "#00897b",
    WireRole.VALVE_KNOB: "#5c6bc0",
    WireRole.DISPLAY: "#c2185b",
}
DIM_ALPHA = 42
BLOWER_KNOB_COLUMN = 25
VALVE_KNOB_COLUMN = 16
WIRE_WIDTH = 4.6
SELECTED_WIDTH = 6.6
CAP_RADIUS = 9.5
PICK_WIDTH = 14.0
GLOW_WIDTH = 4.0
GLOW_INTERVAL_MS = 30
ROLE_SIGNALS = {
    WireRole.HALL: BenchSignal.HALL,
    WireRole.KNOB: BenchSignal.KNOB,
    WireRole.ENCODER: BenchSignal.ENCODER,
    WireRole.REFERENCE: BenchSignal.REFERENCE,
    WireRole.PADDLE: BenchSignal.PADDLE,
    WireRole.MOTOR: BenchSignal.MOTOR,
}


def _is_arduino(terminal):
    return isinstance(terminal, DeviceTerminal) and terminal.device is Device.ARDUINO


def role_color(role):
    return QColor(ROLE_COLORS[role])


class ProtoboardView(QWidget):
    wire_clicked = Signal(int)

    def __init__(self, board_name="Arduino Uno", parent=None):
        super().__init__(parent)
        self.plan = None
        self.board_name = board_name
        self.highlighted = None
        self.paths = {}
        self.bench = None
        self.glow = GlowTracker()
        self.clock = QElapsedTimer()
        self.clock.start()
        self.glow_timer = QTimer(self)
        self.glow_timer.setInterval(GLOW_INTERVAL_MS)
        self.glow_timer.timeout.connect(self._fade_glow)
        self.wire_clicked.connect(self.highlight)
        self.setMinimumSize(300, 200)

    def show_bench(self, bench):
        self.bench = bench
        if bench is None:
            self.glow.clear()
            self.glow_timer.stop()
        else:
            self.glow.trigger(bench.changed, self.clock.elapsed())
            if bench.changed and not self.glow_timer.isActive():
                self.glow_timer.start()
        self.update()

    def _fade_glow(self):
        if not self.glow.is_active(self.clock.elapsed()):
            self.glow_timer.stop()
        self.update()

    def show_plan(self, plan, board_name):
        self.plan = plan
        self.board_name = board_name
        self.paths = {wire.number: rounded_path(wire_route(wire, plan.actuator)) for wire in plan.wires}
        self.update()

    def highlight(self, number):
        self.highlighted = number
        self.update()

    def mousePressEvent(self, event):
        number = self._wire_at(event.position())
        if number is not None:
            self.wire_clicked.emit(number)

    def paintEvent(self, _event):
        if self.plan is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        scale, dx, dy = self._transform()
        painter.translate(dx, dy)
        painter.scale(scale, scale)
        self._draw_parts(painter)
        self._draw_wires(painter)

    def _transform(self):
        scale = min(self.width() / CANVAS_RECT.width(), self.height() / CANVAS_RECT.height())
        dx = (self.width() - CANVAS_RECT.width() * scale) / 2 - CANVAS_RECT.left() * scale
        dy = (self.height() - CANVAS_RECT.height() * scale) / 2 - CANVAS_RECT.top() * scale
        return scale, dx, dy

    def _wire_at(self, position):
        scale, dx, dy = self._transform()
        point = QPointF((position.x() - dx) / scale, (position.y() - dy) / scale)
        stroker = QPainterPathStroker()
        stroker.setWidth(PICK_WIDTH)
        for number, path in reversed(self.paths.items()):
            if stroker.createStroke(path).contains(point):
                return number
        return None

    def _draw_parts(self, painter):
        draw_panel(painter, CANVAS_RECT)
        draw_tube(painter, self.plan.blower)
        if self.plan.breadboard:
            draw_breadboard(painter)
        if self.plan.paddle:
            draw_board_components(painter)
        draw_arduino(painter, self.board_name)
        bench = self.bench
        draw_flow_sensor(painter, bench.flow_angle if bench else 0.0)
        if self.plan.hall or self.plan.paddle:
            hall_angle = bench.hall_angle if bench else 0.0
            paddle_angle = bench.paddle_angle if bench else 0.0
            draw_inlet_sensor(painter, self.plan.hall, self.plan.paddle, hall_angle, paddle_angle)
        if self.plan.actuator is not ActuatorKind.NONE:
            draw_driver(painter, self.plan.actuator)
            draw_valve(painter)
            draw_motor(painter, self.plan.actuator, bench.motor if bench else None)
            draw_supply(painter)
        if self.plan.encoder is not EncoderKind.NONE:
            draw_encoder(painter, self.plan.encoder, bench.encoder if bench else None)
        if self.plan.blower_knob:
            draw_potentiometer(painter, BLOWER_KNOB_COLUMN, bench.knob_percent if bench else None)
        if self.plan.blower:
            draw_filter(painter)
            draw_blower_supply(painter)
            draw_blower_driver(painter)
            draw_blower(painter)
        if self.plan.display:
            draw_display(painter)
        if self.plan.valve_knob:
            draw_potentiometer(painter, VALVE_KNOB_COLUMN, bench.valve_knob_percent if bench else None)

    def _draw_wires(self, painter):
        now_ms = self.clock.elapsed()
        for wire in sorted(self.plan.wires, key=self._draw_order):
            self._draw_wire(painter, wire, self._glow_level(wire, now_ms))

    def _draw_order(self, wire):
        return wire.number == self.highlighted

    def _glow_level(self, wire, now_ms):
        signal = ROLE_SIGNALS.get(wire.role)
        if self.bench is None or signal is None:
            return 0.0
        return self.glow.level(signal, now_ms)

    def _draw_wire(self, painter, wire, glow):
        path = self.paths[wire.number]
        selected = wire.number == self.highlighted
        dimmed = self.highlighted is not None and not selected and glow == 0.0
        color = role_color(wire.role)
        width = (SELECTED_WIDTH if selected else WIRE_WIDTH) + GLOW_WIDTH * glow
        if glow > 0.0:
            halo = QColor(color.lighter(150))
            halo.setAlpha(int(110 * glow))
            self._stroke(painter, path, halo, width + 7.0 * glow)
            color = color.lighter(100 + int(45 * glow))
        self._stroke(painter, path, self._with_alpha(color.darker(160), dimmed), width + 1.6)
        self._stroke(painter, path, self._with_alpha(color, dimmed), width)
        shine = QColor(255, 255, 255, 18 if dimmed else int(80 + 120 * glow))
        self._stroke(painter, path, shine, 1.3)
        if not _is_arduino(wire.start):
            self._draw_cap(painter, path.pointAtPercent(0.0), wire.number, color, dimmed)
        if not _is_arduino(wire.end):
            self._draw_cap(painter, path.pointAtPercent(1.0), wire.number, color, dimmed)

    def _stroke(self, painter, path, color, width):
        pen = QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    def _with_alpha(self, color, dimmed):
        adjusted = QColor(color)
        if dimmed:
            adjusted.setAlpha(DIM_ALPHA)
        return adjusted

    def _draw_cap(self, painter, center, number, color, dimmed):
        painter.setPen(QPen(self._with_alpha(color, dimmed), 2.2))
        painter.setBrush(QBrush(self._with_alpha(QColor("#ffffff"), dimmed)))
        painter.drawEllipse(center, CAP_RADIUS, CAP_RADIUS)
        font = QFont()
        font.setPixelSize(11)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(self._with_alpha(QColor("#15181c"), dimmed))
        rect = QRectF(center.x() - CAP_RADIUS, center.y() - CAP_RADIUS, 2 * CAP_RADIUS, 2 * CAP_RADIUS)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(number))
