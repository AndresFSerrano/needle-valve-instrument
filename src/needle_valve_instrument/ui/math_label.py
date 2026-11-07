from functools import lru_cache
from io import BytesIO

from matplotlib import mathtext, rc_context
from matplotlib.font_manager import FontProperties
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QSizePolicy

from needle_valve_instrument.ui.theme import TEXT

BASE_DPI = 100
FONT_SIZE = 10
MATH_STYLE = {"mathtext.fontset": "cm", "savefig.transparent": True}


def math_number(value, digits=2):
    return f"{value:.{digits}f}".replace(".", "{,}")


@lru_cache(maxsize=256)
def _render(expression, dpi):
    buffer = BytesIO()
    properties = FontProperties(size=FONT_SIZE)
    with rc_context(MATH_STYLE):
        mathtext.math_to_image(f"${expression}$", buffer, prop=properties, dpi=dpi, format="png", color=TEXT)
    return buffer.getvalue()


class MathLabel(QLabel):
    def __init__(self, expression="", parent=None):
        super().__init__(parent)
        self.expression = ""
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.show_math(expression)

    def show_math(self, expression):
        self.expression = expression
        if not expression:
            self.clear()
            self.setFixedHeight(0)
            return
        ratio = self.devicePixelRatioF()
        pixmap = QPixmap()
        pixmap.loadFromData(_render(expression, round(BASE_DPI * ratio)))
        pixmap.setDevicePixelRatio(ratio)
        self.setPixmap(pixmap)
        self.setFixedHeight(round(pixmap.height() / ratio) + 2)
