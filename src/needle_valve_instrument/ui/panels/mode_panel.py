from functools import partial

from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QVBoxLayout

from needle_valve_instrument.domain.flow_control import ControlMode
from needle_valve_instrument.ui.panels.setpoint_panel import SetpointPanel
from needle_valve_instrument.ui.widgets import Card, section_title

MODE_NAMES = {ControlMode.MANUAL: "Manual", ControlMode.AUTOMATIC: "Automático"}


class ModePanel(Card):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        layout.addWidget(section_title("Modo"))
        row = QHBoxLayout()
        row.setSpacing(4)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = {}
        for mode, name in MODE_NAMES.items():
            button = QPushButton(name)
            button.setObjectName("segment")
            button.setCheckable(True)
            button.clicked.connect(partial(self._choose, mode))
            self.group.addButton(button)
            self.buttons[mode] = button
            row.addWidget(button, 1)
        layout.addLayout(row)
        self.setpoint_panel = SetpointPanel(controller)
        layout.addWidget(self.setpoint_panel)
        controller.mode_changed.connect(self.show_mode)
        self.show_mode(controller.mode)

    def show_mode(self, mode):
        self.buttons[mode].setChecked(True)

    def _choose(self, mode, _checked=False):
        self.controller.set_mode(mode)
