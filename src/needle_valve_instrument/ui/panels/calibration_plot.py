from functools import partial

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from needle_valve_instrument.domain.calibration_model import (
    MODEL_POWERS,
    CalibrationModel,
    curve_pulses,
    curve_volume,
)
from needle_valve_instrument.domain.expression import ExpressionError, parse_formula
from needle_valve_instrument.domain.settings import FlowChannel, RunPurpose, flow_channels
from needle_valve_instrument.domain.units import MILLILITERS_PER_UNIT
from needle_valve_instrument.ui.formatting import FLUID_NAMES, VOLUME_UNIT_NAMES, decimal, significant, volume_unit_name
from needle_valve_instrument.ui.math_label import MathLabel, math_number
from needle_valve_instrument.ui.panels.analysis_plots import CHANNEL_COLORS, NO_VALUE, _panel, _plot
from needle_valve_instrument.ui.theme import TEXT

MODEL_NAMES = {
    CalibrationModel.PROPORTIONAL: "Proporcional",
    CalibrationModel.LINEAR: "Lineal",
    CalibrationModel.QUADRATIC: "Cuadrático",
    CalibrationModel.CUBIC: "Cúbico",
    CalibrationModel.CUSTOM: "Fórmula propia",
}
MODEL_EQUATIONS = {
    CalibrationModel.PROPORTIONAL: r"N = k\,V",
    CalibrationModel.LINEAR: r"N = k\,V + b",
    CalibrationModel.QUADRATIC: r"N = a_2 V^2 + a_1 V + a_0",
    CalibrationModel.CUBIC: r"N = a_3 V^3 + a_2 V^2 + a_1 V + a_0",
}
COEFFICIENT_NAMES = {
    CalibrationModel.PROPORTIONAL: ("k",),
    CalibrationModel.LINEAR: ("b", "k"),
    CalibrationModel.QUADRATIC: ("a_0", "a_1", "a_2"),
    CalibrationModel.CUBIC: ("a_0", "a_1", "a_2", "a_3"),
}
CHANNEL_TAGS = {FlowChannel.REFERENCE: r"\mathrm{YF}", FlowChannel.PADDLE: r"\mathrm{pal}"}
DEFAULT_FORMULA = "a*exp(b*V) + c"
MISSING_DATA = r"\mathrm{faltan\ datos\ para\ este\ modelo}"
SAVED_CURVE_VOLUME_ML = 100.0
CURVE_SAMPLES = 120
SIGNIFICANT_DIGITS = 2


def _decimals(value, uncertainty):
    reference = uncertainty if uncertainty else abs(value)
    if not reference or not np.isfinite(reference):
        return 2
    return int(min(6, max(0, SIGNIFICANT_DIGITS - 1 - np.floor(np.log10(reference)))))


def _measured(value, uncertainty):
    digits = _decimals(value, uncertainty)
    text = math_number(value, digits)
    return text if not uncertainty else rf"{text} \pm {math_number(uncertainty, digits)}"


def _scatter(plot, color, hollow):
    if hollow:
        return plot.plot(pen=None, symbol="o", symbolSize=9, symbolBrush=None, symbolPen=pg.mkPen(color, width=2))
    return plot.plot(pen=None, symbol="o", symbolSize=8, symbolBrush=color, symbolPen=None)


class CalibrationPlot(QWidget):
    run_selected = Signal(int)

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.shown_fluid = None
        self.selected_run = None
        self.units = controller.settings.units
        self.plot = _plot("Calibración", "Volumen (mL)", "Pulsos")
        self.points = {channel: _scatter(self.plot, color, False) for channel, color in CHANNEL_COLORS.items()}
        self.test_points = {channel: _scatter(self.plot, color, True) for channel, color in CHANNEL_COLORS.items()}
        for channel in CHANNEL_COLORS:
            self.points[channel].sigPointsClicked.connect(partial(self._points_clicked, channel))
            self.test_points[channel].sigPointsClicked.connect(partial(self._points_clicked, channel))
        self.lines = {
            channel: self.plot.plot(pen=pg.mkPen(color, width=1.5)) for channel, color in CHANNEL_COLORS.items()
        }
        self.saved_lines = {
            channel: self.plot.plot(pen=pg.mkPen(color, width=1.5, style=Qt.PenStyle.DashLine))
            for channel, color in CHANNEL_COLORS.items()
        }
        self.selection = self.plot.plot(
            pen=None, symbol="o", symbolSize=16, symbolBrush=None, symbolPen=pg.mkPen(TEXT, width=2)
        )
        self.selection_label = pg.TextItem(color=TEXT, anchor=(0, 1))
        self.plot.addItem(self.selection_label)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(_panel(self.plot, self._build_footer()))
        controller.runs_changed.connect(self.refresh)
        controller.settings_changed.connect(self._settings_changed)
        self._settings_changed(controller.settings)

    def _build_footer(self):
        self.model = QComboBox()
        for model, name in MODEL_NAMES.items():
            self.model.addItem(name, model)
        self.model.currentIndexChanged.connect(self._model_changed)
        self.formula = QLineEdit(DEFAULT_FORMULA)
        self.formula.editingFinished.connect(self._model_changed)
        self.formula_issue = QLabel("")
        self.formula_issue.setObjectName("issue")
        self.save_button = QPushButton("Guardar")
        self.save_button.clicked.connect(self._save)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Modelo"))
        controls.addWidget(self.model)
        controls.addWidget(self.formula, 1)
        controls.addWidget(self.formula_issue)
        controls.addStretch(0)
        controls.addWidget(self.save_button)
        self.model_label = MathLabel()
        self.formula_label = QLabel("")
        self.fit_labels = {channel: MathLabel() for channel in CHANNEL_COLORS}
        footer = QVBoxLayout()
        footer.setSpacing(2)
        footer.addLayout(controls)
        footer.addWidget(self.model_label)
        footer.addWidget(self.formula_label)
        for label in self.fit_labels.values():
            footer.addWidget(label)
        return footer

    @property
    def chosen_model(self):
        return self.model.currentData()

    def _settings_changed(self, settings):
        if settings.measurement.fluid is not self.shown_fluid:
            self.shown_fluid = settings.measurement.fluid
            self._show_saved_model()
        self.refresh()

    def _show_saved_model(self):
        calibration = self.controller.settings.calibration
        saved = calibration.reference or calibration.paddle
        model = saved.model if saved is not None and saved.coefficients else CalibrationModel.PROPORTIONAL
        self.model.blockSignals(True)
        self.model.setCurrentIndex(self.model.findData(model))
        self.model.blockSignals(False)
        if saved is not None and saved.formula:
            self.formula.setText(saved.formula)
        self._apply_model()

    def _model_changed(self, _index=None):
        self._apply_model()
        self.refresh()

    def _apply_model(self):
        custom = self.chosen_model is CalibrationModel.CUSTOM
        self.formula.setVisible(custom)
        self.formula_issue.setText("")
        if custom:
            try:
                parse_formula(self.formula.text())
            except ExpressionError as error:
                self.formula_issue.setText(str(error))
        self.controller.set_calibration_model(self.chosen_model, self.formula.text() if custom else "")

    def refresh(self):
        settings = self.controller.settings
        self.units = settings.units
        self.plot.setLabel("bottom", f"Volumen ({volume_unit_name(self.units)})")
        self.plot.setTitle(f"Calibración · {FLUID_NAMES[settings.measurement.fluid].lower()}")
        custom = self.chosen_model is CalibrationModel.CUSTOM
        self.model_label.setVisible(not custom)
        self.formula_label.setVisible(custom)
        if custom:
            self.formula_label.setText(f"N = {self.formula.text().strip()}")
        else:
            self.model_label.show_math(MODEL_EQUATIONS[self.chosen_model])
        active = flow_channels(settings)
        for channel, label in self.fit_labels.items():
            visible = channel in active
            for item in (label, self.points[channel], self.test_points[channel]):
                item.setVisible(visible)
            self.lines[channel].setVisible(visible)
            self.saved_lines[channel].setVisible(visible)
            label.show_math(self._channel_expression(channel))
            self._show_channel(channel)
        self.highlight_run(self.selected_run)

    def _channel_expression(self, channel):
        tag = CHANNEL_TAGS[channel]
        fit = self.controller.calibration_fit(channel)
        if fit is not None:
            return rf"{tag}:\ " + self._fit_text(fit)
        if self.controller.has_calibration_runs():
            return rf"{tag}:\ {MISSING_DATA}"
        saved = self.controller.settings.calibration.for_channel(channel)
        if saved is None:
            return rf"{tag}:\ k = {NO_VALUE}"
        if not saved.coefficients:
            return rf"{tag}:\ k = {_measured(saved.pulses_per_ml, saved.uncertainty)}"
        return rf"{tag}:\ " + self._fit_text(saved)

    def _fit_text(self, fit):
        model = fit.model
        custom = model is CalibrationModel.CUSTOM
        names = parse_formula(fit.formula).parameters if custom else COEFFICIENT_NAMES[model]
        uncertainties = fit.coefficient_uncertainties or (None,) * len(fit.coefficients)
        coefficients = fit.coefficients
        if not custom:
            powers = MODEL_POWERS[model]
            pairs = zip(coefficients, powers, strict=True)
            coefficients = [self.units.coefficient_from_ml(value, power) for value, power in pairs]
            uncertainties = [
                None if value is None else self.units.coefficient_from_ml(value, power)
                for value, power in zip(uncertainties, powers, strict=True)
            ]
        r_squared = fit.r_squared
        parts = [
            rf"{name} = {_measured(value, uncertainty)}"
            for name, value, uncertainty in zip(names, coefficients, uncertainties, strict=True)
        ]
        if model is not CalibrationModel.CUSTOM:
            parts.reverse()
        if r_squared is not None:
            parts.append(rf"R^2 = {math_number(r_squared, 4)}")
        if custom:
            parts.append(rf"\mathrm{{V\ en\ {self._formula_unit(fit.volume_scale)}}}")
        return r",\ \ ".join(parts)

    def _formula_unit(self, scale):
        for unit, milliliters in MILLILITERS_PER_UNIT.items():
            if abs(milliliters * scale - 1) < 1e-9:
                return VOLUME_UNIT_NAMES[unit].replace(" ", r"\ ")
        return "mL"

    def _show_channel(self, channel):
        calibration_runs = self.controller.view_runs(RunPurpose.CALIBRATION)
        test_runs = self.controller.view_runs(RunPurpose.TEST)
        for item, runs in ((self.points[channel], calibration_runs), (self.test_points[channel], test_runs)):
            item.setData(
                [self.units.volume_from_ml(run.volume_ml) for run in runs],
                [run.pulses(channel) for run in runs],
                data=[run.number for run in runs],
            )
        volumes = [run.volume_ml for run in (*calibration_runs, *test_runs)]
        maximum = max(volumes, default=SAVED_CURVE_VOLUME_ML)
        samples = np.linspace(0, maximum, CURVE_SAMPLES)
        shown = self.units.volume_from_ml(samples)
        fit = self.controller.calibration_fit(channel)
        if fit is not None:
            values = [
                curve_pulses(fit.model, fit.coefficients, volume, fit.formula, fit.volume_scale) for volume in samples
            ]
            self.lines[channel].setData(shown, values)
            self.saved_lines[channel].setData([], [])
            return
        self.lines[channel].setData([], [])
        saved = self.controller.settings.calibration.for_channel(channel)
        if saved is None:
            self.saved_lines[channel].setData([], [])
        elif saved.coefficients:
            values = [
                curve_pulses(saved.model, saved.coefficients, volume, saved.formula, saved.volume_scale)
                for volume in samples
            ]
            self.saved_lines[channel].setData(shown, values)
        else:
            self.saved_lines[channel].setData(shown, saved.pulses_per_ml * samples)

    def _points_clicked(self, channel, _item, points, *_event):
        if len(points) == 0:
            return
        number = int(points[0].data())
        self.highlight_run(number)
        self.run_selected.emit(number)

    def highlight_run(self, number):
        self.selected_run = number
        found = self._find_run(number)
        if found is None:
            self.selection.setData([], [])
            self.selection_label.setText("")
            return
        channel, run = found
        pulses = run.pulses(channel)
        shown = self.units.volume_from_ml(run.volume_ml)
        self.selection.setData([shown], [pulses])
        left, right = self.plot.viewRange()[0]
        on_right = shown > (left + right) / 2
        self.selection_label.setAnchor((1, 1) if on_right else (0, 1))
        self.selection_label.setPos(shown, pulses)
        text = self._run_text(channel, run, pulses)
        self.selection_label.setText(f"{text}  " if on_right else f"  {text}")

    def _find_run(self, number):
        if number is None:
            return None
        for channel in flow_channels(self.controller.settings):
            for purpose in RunPurpose:
                for run in self.controller.view_runs(purpose):
                    if run.number == number:
                        return channel, run
        return None

    def _run_text(self, channel, run, pulses):
        volume = significant(self.units.volume_from_ml(run.volume_ml))
        text = f"#{run.number} · {volume} {volume_unit_name(self.units)} · {pulses} pulsos"
        predicted = self._predicted_volume(channel, pulses)
        if predicted is None or not run.volume_ml:
            return text
        error = 100 * (predicted - run.volume_ml) / run.volume_ml
        sign = "+" if error > 0 else ""
        return f"{text} · {sign}{decimal(error, 1)} %"

    def _predicted_volume(self, channel, pulses):
        fit = self.controller.calibration_fit(channel)
        if fit is not None:
            return curve_volume(fit.model, fit.coefficients, pulses, fit.formula, fit.volume_scale)
        saved = self.controller.settings.calibration.for_channel(channel)
        return None if saved is None else saved.volume_for(pulses)

    def _save(self):
        for channel in flow_channels(self.controller.settings):
            self.controller.save_calibration(channel)
