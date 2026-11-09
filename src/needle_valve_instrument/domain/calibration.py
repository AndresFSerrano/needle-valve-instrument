import warnings
from dataclasses import dataclass, replace
from itertools import product
from math import isfinite, sqrt

import numpy as np
from scipy.optimize import OptimizeWarning, curve_fit

from needle_valve_instrument.domain.calibration_model import (
    MODEL_POWERS,
    CalibrationModel,
    curve_slope,
    formula_for,
)

FORMULA_EVALUATIONS = 4000
STARTING_VALUES = (1.0, 0.1, 0.01, 10.0, -0.1)
MAXIMUM_STARTS = 400
GRADIENT_STEP = 1e-6


@dataclass(frozen=True)
class CalibrationFit:
    pulses_per_ml: float
    uncertainty: float
    points: int
    model: CalibrationModel = CalibrationModel.PROPORTIONAL
    coefficients: tuple = ()
    coefficient_uncertainties: tuple = ()
    r_squared: float | None = None
    formula: str = ""
    volume_scale: float = 1.0


def fit_pulses_per_ml(pairs, volume_resolution_ml):
    usable = [(volume, pulses) for volume, pulses in pairs if volume > 0]
    if not usable:
        return None
    sum_vv = sum(volume * volume for volume, _ in usable)
    slope = sum(volume * pulses for volume, pulses in usable) / sum_vv
    if slope <= 0:
        return None
    reading_limit = slope * volume_resolution_ml / sqrt(12) / sqrt(sum_vv)
    if len(usable) < 2:
        return CalibrationFit(slope, reading_limit, 1)
    residual = sum((pulses - slope * volume) ** 2 for volume, pulses in usable) / (len(usable) - 1)
    statistical = sqrt(residual / sum_vv)
    return CalibrationFit(slope, max(statistical, reading_limit), len(usable))


def fit_calibration(pairs, model, volume_resolution_ml, formula="", scale=1.0):
    usable = [(volume, pulses) for volume, pulses in pairs if volume > 0]
    if model is CalibrationModel.PROPORTIONAL:
        return _proportional(usable, volume_resolution_ml)
    if model is CalibrationModel.CUSTOM:
        return _custom(usable, formula, scale)
    return _polynomial(usable, model)


def _proportional(usable, volume_resolution_ml):
    fit = fit_pulses_per_ml(usable, volume_resolution_ml)
    if fit is None:
        return None
    pulses = np.array([count for _, count in usable], dtype=float)
    residual = pulses - fit.pulses_per_ml * np.array([volume for volume, _ in usable], dtype=float)
    return replace(
        fit,
        coefficients=(fit.pulses_per_ml,),
        coefficient_uncertainties=(fit.uncertainty,),
        r_squared=_r_squared(pulses, residual),
    )


def _polynomial(usable, model):
    powers = MODEL_POWERS[model]
    if len({volume for volume, _ in usable}) < len(powers):
        return None
    volumes = np.array([volume for volume, _ in usable], dtype=float)
    pulses = np.array([count for _, count in usable], dtype=float)
    design = np.column_stack([volumes**power for power in powers])
    coefficients = tuple(float(value) for value in np.linalg.lstsq(design, pulses, rcond=None)[0])
    residual = pulses - design @ np.array(coefficients)
    covariance = _covariance(design, residual)
    return _result(usable, model, coefficients, covariance, _r_squared(pulses, residual), "", 1.0)


def _custom(usable, formula, scale):
    parsed = formula_for(formula)
    count = len(parsed.parameters)
    if len(usable) < count:
        return None
    volumes = np.array([volume * scale for volume, _ in usable], dtype=float)
    pulses = np.array([value for _, value in usable], dtype=float)

    def model_pulses(volume, *values):
        return np.broadcast_to(parsed.evaluate(volume, values), np.shape(volume)).astype(float)

    best = None
    for start in _starts(count):
        attempt = _attempt(model_pulses, volumes, pulses, start)
        if attempt is not None and (best is None or attempt[2] < best[2]):
            best = attempt
    if best is None:
        return None
    values, covariance, _ = best
    covariance = np.where(np.isfinite(covariance), covariance, 0.0)
    residual = pulses - model_pulses(volumes, *values)
    coefficients = tuple(float(value) for value in values)
    r_squared = _r_squared(pulses, residual)
    return _result(usable, CalibrationModel.CUSTOM, coefficients, covariance, r_squared, formula, scale)


def _starts(count):
    starts = product(STARTING_VALUES, repeat=count)
    return [start for _, start in zip(range(MAXIMUM_STARTS), starts, strict=False)]


def _attempt(model_pulses, volumes, pulses, start):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            values, covariance = curve_fit(
                model_pulses, volumes, pulses, p0=np.array(start), maxfev=FORMULA_EVALUATIONS
            )
    except (RuntimeError, ValueError, OverflowError, ZeroDivisionError, np.linalg.LinAlgError, OptimizeWarning):
        return None
    with np.errstate(all="ignore"):
        residual = pulses - model_pulses(volumes, *values)
        squared = float(residual @ residual)
    if not np.all(np.isfinite(values)) or not np.isfinite(squared):
        return None
    return values, covariance, squared


def _result(usable, model, coefficients, covariance, r_squared, formula, scale):
    reference_volume = sum(volume for volume, _ in usable) / len(usable)
    sensitivity = curve_slope(model, coefficients, reference_volume, formula, scale)
    if not isfinite(sensitivity) or sensitivity <= 0:
        return None
    gradient = _slope_gradient(model, coefficients, reference_volume, formula, scale)
    return CalibrationFit(
        float(sensitivity),
        float(sqrt(max(gradient @ covariance @ gradient, 0.0))),
        len(usable),
        model,
        coefficients,
        tuple(float(sqrt(max(value, 0.0))) for value in np.diag(covariance)),
        r_squared,
        formula,
        scale,
    )


def _slope_gradient(model, coefficients, volume, formula, scale):
    gradient = []
    for index, value in enumerate(coefficients):
        step = GRADIENT_STEP * max(1.0, abs(value))
        shifted = list(coefficients)
        shifted[index] = value + step
        upper = curve_slope(model, tuple(shifted), volume, formula, scale)
        shifted[index] = value - step
        lower = curve_slope(model, tuple(shifted), volume, formula, scale)
        gradient.append((upper - lower) / (2 * step))
    return np.array(gradient)


def _covariance(design, residual):
    freedom = design.shape[0] - design.shape[1]
    if freedom <= 0:
        return np.zeros((design.shape[1], design.shape[1]))
    variance = float(residual @ residual) / freedom
    return variance * np.linalg.pinv(design.T @ design)


def _r_squared(pulses, residual):
    spread = float(((pulses - pulses.mean()) ** 2).sum())
    if len(pulses) < 2 or spread == 0:
        return None
    return 1 - float(residual @ residual) / spread
