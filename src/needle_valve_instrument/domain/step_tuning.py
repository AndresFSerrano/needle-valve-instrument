from dataclasses import dataclass
from enum import Enum

from needle_valve_instrument.domain.pid import OUTPUT_MAX, OUTPUT_MIN, PidGains

LOW_OPENING_PERCENT = 10.0
RESTART_OPENING_PERCENT = 30.0
STEADY_WINDOW_S = 6.0
STEADY_FRACTION = 0.03
PHASE_TIMEOUT_S = 60.0
FIRST_LEVEL = 0.283
SECOND_LEVEL = 0.632
SMITH_FACTOR = 1.5
TAU_C_FLOOR_S = 1.0
SIMC_INTEGRAL_FACTOR = 4


class TuningPhase(Enum):
    SETTLING = "settling"
    STEPPING = "stepping"
    DONE = "done"
    FAILED = "failed"


@dataclass(frozen=True)
class FirstOrderModel:
    gain: float
    time_constant_s: float
    dead_time_s: float


def step_target(opening, step):
    if opening + step > OUTPUT_MAX:
        return max(OUTPUT_MIN, opening - step)
    return opening + step


def fit_first_order(points, baseline, final, input_change):
    change = final - baseline
    if not points or change == 0 or input_change == 0:
        return None
    first = _crossing(points, baseline, change, FIRST_LEVEL)
    second = _crossing(points, baseline, change, SECOND_LEVEL)
    if first is None or second is None or second <= first:
        return None
    time_constant = SMITH_FACTOR * (second - first)
    dead_time = max(second - time_constant, 0.0)
    return FirstOrderModel(change / input_change, time_constant, dead_time)


def _crossing(points, baseline, change, level):
    previous = None
    for t, flow in points:
        fraction = (flow - baseline) / change
        if fraction >= level:
            return t if previous is None else _interpolate(previous, (t, fraction), level)
        previous = (t, fraction)
    return None


def _interpolate(before, after, level):
    (t0, f0), (t1, f1) = before, after
    return t0 + (level - f0) * (t1 - t0) / (f1 - f0)


def simc_gains(model, period_s=0.0, tau_c_floor_s=TAU_C_FLOOR_S):
    if model.gain <= 0:
        return None
    dead_time = model.dead_time_s + period_s / 2
    tau_c = max(dead_time, tau_c_floor_s)
    closed = tau_c + dead_time
    kp = model.time_constant_s / (model.gain * closed)
    ti = min(model.time_constant_s, SIMC_INTEGRAL_FACTOR * closed)
    return PidGains(kp, ti, 0.0)


def _mean(values):
    return sum(values) / len(values)


class StepTuning:
    def __init__(self, opening, step, resolution, period_s=0.0, tau_c_floor_s=TAU_C_FLOOR_S):
        self.start = RESTART_OPENING_PERCENT if opening < LOW_OPENING_PERCENT else opening
        self.target = step_target(self.start, step)
        self.resolution = resolution
        self.period_s = period_s
        self.tau_c_floor_s = tau_c_floor_s
        self.phase = TuningPhase.SETTLING
        self.points = []
        self.phase_started = None
        self.baseline = None
        self.model = None
        self.gains = None

    @property
    def opening(self):
        return self.start if self.phase is TuningPhase.SETTLING else self.target

    @property
    def finished(self):
        return self.phase in (TuningPhase.DONE, TuningPhase.FAILED)

    def update(self, t_s, flow, moving):
        if self.finished:
            return self.phase
        if self.phase_started is None:
            self.phase_started = t_s
        self.points.append((t_s, flow))
        if not self._settled(t_s, moving):
            return self.phase
        if self.phase is TuningPhase.SETTLING:
            self._begin_step(t_s)
        else:
            self._finish()
        return self.phase

    def _settled(self, t_s, moving):
        elapsed = t_s - self.phase_started
        if elapsed >= PHASE_TIMEOUT_S:
            return True
        if moving or elapsed < STEADY_WINDOW_S:
            return False
        older, newer = self._halves(t_s)
        if not older or not newer:
            return False
        level = _mean(newer)
        return abs(level - _mean(older)) <= max(STEADY_FRACTION * abs(level), self.resolution)

    def _halves(self, t_s):
        middle = t_s - STEADY_WINDOW_S / 2
        start = t_s - STEADY_WINDOW_S
        older = [flow for t, flow in self.points if start <= t < middle]
        newer = [flow for t, flow in self.points if t >= middle]
        return older, newer

    def _recent_level(self):
        _, newer = self._halves(self.points[-1][0])
        return _mean(newer)

    def _begin_step(self, t_s):
        self.baseline = self._recent_level()
        self.points = []
        self.phase_started = t_s
        self.phase = TuningPhase.STEPPING

    def _finish(self):
        started = self.phase_started
        points = [(t - started, flow) for t, flow in self.points]
        final = self._recent_level()
        if abs(final - self.baseline) <= self.resolution:
            self.phase = TuningPhase.FAILED
            return
        self.model = fit_first_order(points, self.baseline, final, self.target - self.start)
        self.gains = None if self.model is None else simc_gains(self.model, self.period_s, self.tau_c_floor_s)
        self.phase = TuningPhase.DONE if self.gains is not None else TuningPhase.FAILED
