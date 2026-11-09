from enum import Enum
from functools import lru_cache
from math import isfinite

from needle_valve_instrument.domain.expression import parse_formula

INVERSE_TOLERANCE_ML = 1e-6
INVERSE_STEPS = 200
SEARCH_CEILING_ML = 1e6
SLOPE_STEP_ML = 1e-3


class CalibrationModel(Enum):
    PROPORTIONAL = "proportional"
    LINEAR = "linear"
    QUADRATIC = "quadratic"
    CUBIC = "cubic"
    CUSTOM = "custom"


MODEL_POWERS = {
    CalibrationModel.PROPORTIONAL: (1,),
    CalibrationModel.LINEAR: (0, 1),
    CalibrationModel.QUADRATIC: (0, 1, 2),
    CalibrationModel.CUBIC: (0, 1, 2, 3),
}


@lru_cache(maxsize=32)
def formula_for(text):
    return parse_formula(text)


def curve_pulses(model, coefficients, volume, formula="", scale=1.0):
    if model is CalibrationModel.CUSTOM:
        return float(formula_for(formula).evaluate(volume * scale, coefficients))
    pairs = zip(coefficients, MODEL_POWERS[model], strict=True)
    return sum(coefficient * volume**power for coefficient, power in pairs)


def curve_slope(model, coefficients, volume, formula="", scale=1.0):
    if model is CalibrationModel.CUSTOM:
        above = curve_pulses(model, coefficients, volume + SLOPE_STEP_ML, formula, scale)
        below = curve_pulses(model, coefficients, max(volume - SLOPE_STEP_ML, 0.0), formula, scale)
        return (above - below) / (volume + SLOPE_STEP_ML - max(volume - SLOPE_STEP_ML, 0.0))
    pairs = zip(coefficients, MODEL_POWERS[model], strict=True)
    return sum(coefficient * power * volume ** (power - 1) for coefficient, power in pairs if power > 0)


def curve_volume(model, coefficients, pulses, formula="", scale=1.0):
    if model is CalibrationModel.PROPORTIONAL:
        return pulses / coefficients[0]
    if model is CalibrationModel.LINEAR:
        return (pulses - coefficients[0]) / coefficients[1]
    low, high = 0.0, 1.0
    if _reaches(model, coefficients, low, pulses, formula, scale):
        return low
    while not _reaches(model, coefficients, high, pulses, formula, scale):
        high *= 2
        if high > SEARCH_CEILING_ML:
            return None
    for _ in range(INVERSE_STEPS):
        middle = (low + high) / 2
        if _reaches(model, coefficients, middle, pulses, formula, scale):
            high = middle
        else:
            low = middle
        if high - low < INVERSE_TOLERANCE_ML:
            break
    return (low + high) / 2


def _reaches(model, coefficients, volume, pulses, formula, scale):
    value = curve_pulses(model, coefficients, volume, formula, scale)
    return isfinite(value) and value >= pulses
