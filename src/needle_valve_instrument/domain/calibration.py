from dataclasses import dataclass
from math import sqrt


@dataclass(frozen=True)
class CalibrationFit:
    pulses_per_ml: float
    uncertainty: float
    points: int


def fit_pulses_per_ml(pairs, volume_resolution_ml):
    usable = [(volume, pulses) for volume, pulses in pairs if volume > 0]
    if not usable:
        return None
    sum_vv = sum(volume * volume for volume, _ in usable)
    slope = sum(volume * pulses for volume, pulses in usable) / sum_vv
    reading_limit = slope * volume_resolution_ml / sqrt(12) / sqrt(sum_vv)
    if len(usable) < 2:
        return CalibrationFit(slope, reading_limit, 1)
    residual = sum((pulses - slope * volume) ** 2 for volume, pulses in usable) / (len(usable) - 1)
    statistical = sqrt(residual / sum_vv)
    return CalibrationFit(slope, max(statistical, reading_limit), len(usable))
