from dataclasses import dataclass
from math import sqrt

from needle_valve_instrument.domain.settings import FlowChannel


@dataclass(frozen=True)
class ComparisonPoint:
    run_number: int
    reference: float
    paddle: float
    difference_percent: float | None
    reference_error_percent: float | None
    paddle_error_percent: float | None
    reference_flow: float | None = None
    paddle_flow: float | None = None


@dataclass(frozen=True)
class SensorComparison:
    points: tuple
    in_flow_units: bool
    slope: float | None
    slope_uncertainty: float | None
    correlation: float | None
    mean_difference_percent: float | None
    deviation_percent: float | None


def relative_difference(reference, paddle):
    if reference is None or paddle is None or reference <= 0:
        return None
    return 100 * (paddle - reference) / reference


def compare_sensors(runs, calibration):
    reference_calibration = calibration.for_channel(FlowChannel.REFERENCE)
    paddle_calibration = calibration.for_channel(FlowChannel.PADDLE)
    calibrated = reference_calibration is not None and paddle_calibration is not None
    points = tuple(_point(run, reference_calibration, paddle_calibration, calibrated) for run in runs)
    slope, uncertainty = _slope_through_origin(points)
    mean_difference, deviation = _mean_and_deviation([p.difference_percent for p in points])
    return SensorComparison(points, calibrated, slope, uncertainty, _correlation(points), mean_difference, deviation)


def _point(run, reference_calibration, paddle_calibration, calibrated):
    reference = run.rate_hz(FlowChannel.REFERENCE)
    paddle = run.rate_hz(FlowChannel.PADDLE)
    if calibrated:
        reference /= reference_calibration.pulses_per_ml
        paddle /= paddle_calibration.pulses_per_ml
    difference = 100 * (paddle - reference) / reference if calibrated and reference > 0 else None
    return ComparisonPoint(
        run.number,
        reference,
        paddle,
        difference,
        _volume_error(run, FlowChannel.REFERENCE, reference_calibration),
        _volume_error(run, FlowChannel.PADDLE, paddle_calibration),
        _flow(run, FlowChannel.REFERENCE, reference_calibration),
        _flow(run, FlowChannel.PADDLE, paddle_calibration),
    )


def _flow(run, channel, calibration):
    return None if calibration is None else run.rate_hz(channel) / calibration.pulses_per_ml


def _volume_error(run, channel, calibration):
    if calibration is None or not run.volume_ml:
        return None
    measured = calibration.volume_for(run.pulses(channel))
    if measured is None:
        return None
    return 100 * (measured - run.volume_ml) / run.volume_ml


def _slope_through_origin(points):
    sum_rr = sum(point.reference**2 for point in points)
    if sum_rr == 0:
        return None, None
    slope = sum(point.reference * point.paddle for point in points) / sum_rr
    if len(points) < 2:
        return slope, None
    residual = sum((point.paddle - slope * point.reference) ** 2 for point in points) / (len(points) - 1)
    return slope, sqrt(residual / sum_rr)


def _correlation(points):
    if len(points) < 2:
        return None
    mean_reference = sum(point.reference for point in points) / len(points)
    mean_paddle = sum(point.paddle for point in points) / len(points)
    covariance = sum((p.reference - mean_reference) * (p.paddle - mean_paddle) for p in points)
    spread_reference = sum((p.reference - mean_reference) ** 2 for p in points)
    spread_paddle = sum((p.paddle - mean_paddle) ** 2 for p in points)
    if spread_reference == 0 or spread_paddle == 0:
        return None
    return covariance / sqrt(spread_reference * spread_paddle)


def _mean_and_deviation(values):
    usable = [value for value in values if value is not None]
    if not usable:
        return None, None
    mean = sum(usable) / len(usable)
    if len(usable) < 2:
        return mean, None
    return mean, sqrt(sum((value - mean) ** 2 for value in usable) / (len(usable) - 1))
