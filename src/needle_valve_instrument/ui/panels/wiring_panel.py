from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from needle_valve_instrument.domain.settings import board_profile
from needle_valve_instrument.domain.wiring import wiring_plan
from needle_valve_instrument.ui.protoboard.live import BenchState, advance_bench
from needle_valve_instrument.ui.protoboard.view import ProtoboardView
from needle_valve_instrument.ui.widgets import Card, section_title


class WiringPanel(Card):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.plan = None
        self.settings = None
        self.bench = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)
        header = QHBoxLayout()
        header.addWidget(section_title("Protoboard"))
        self.cable_label = QLabel("")
        self.cable_label.setObjectName("muted")
        header.addWidget(self.cable_label, 1)
        header.addWidget(self._button("‹", self._previous_wire))
        header.addWidget(self._button("›", self._next_wire))
        layout.addLayout(header)
        self.view = ProtoboardView()
        self.view.wire_clicked.connect(self._show_label)
        layout.addWidget(self.view, 1)
        controller.settings_changed.connect(self.show_settings)
        controller.updated.connect(self.show_update)
        controller.state_changed.connect(self._state_changed)
        self.show_settings(controller.settings)

    def _button(self, text, handler):
        button = QPushButton(text)
        button.clicked.connect(handler)
        return button

    def show_update(self, update):
        self.bench = advance_bench(self.bench or BenchState(), update.sample, self.settings)
        self.view.show_bench(self.bench)

    def _state_changed(self, _state):
        self._clear_bench()

    def _clear_bench(self):
        self.bench = None
        self.view.show_bench(None)

    def show_settings(self, settings):
        self.settings = settings
        self._clear_bench()
        self.plan = wiring_plan(settings)
        self.view.show_plan(self.plan, board_profile(settings.board.fqbn).name)
        self.view.highlight(None)
        self.cable_label.setText("")

    def _previous_wire(self):
        self._walk(-1)

    def _next_wire(self):
        self._walk(1)

    def _walk(self, delta):
        count = len(self.plan.wires)
        current = self.view.highlighted or (0 if delta > 0 else 1)
        number = (current - 1 + delta) % count + 1
        self.view.highlight(number)
        self._show_label(number)

    def _show_label(self, number):
        wire = self.plan.wires[number - 1]
        self.cable_label.setText(f"{wire.number}. {wire.start.label} → {wire.end.label}")
