from functools import partial

from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QWidget

from needle_valve_instrument.ui.formatting import FLUID_NAMES


class FluidSelector(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = {}
        for fluid, name in FLUID_NAMES.items():
            button = QPushButton(name)
            button.setObjectName("segment")
            button.setCheckable(True)
            button.clicked.connect(partial(self._choose, fluid))
            self.group.addButton(button)
            self.buttons[fluid] = button
            layout.addWidget(button)
        controller.settings_changed.connect(self.show_settings)
        self.show_settings(controller.settings)

    def show_settings(self, settings):
        self.buttons[settings.measurement.fluid].setChecked(True)

    def _choose(self, fluid, _checked=False):
        self.controller.set_fluid(fluid)
