from dataclasses import dataclass

OUTPUT_MIN = 0.0
OUTPUT_MAX = 100.0


@dataclass(frozen=True)
class PidGains:
    kp: float
    ti_s: float | None = None
    td_s: float = 0.0


def clamp_output(value):
    return max(OUTPUT_MIN, min(OUTPUT_MAX, value))


class PidController:
    def __init__(self, gains, period_s, output):
        self.gains = gains
        self.period_s = period_s
        self.integral = clamp_output(output)
        self.output = self.integral
        self.previous = None
        self.stamp = None

    def update(self, setpoint, measured, stamp=None):
        if stamp is not None and stamp == self.stamp:
            return None
        self.stamp = stamp
        error = setpoint - measured
        integral = self.integral + self._integral_step(error)
        raw = self.gains.kp * error + integral + self._derivative(measured)
        self.output = clamp_output(raw)
        if self._may_integrate(raw, error):
            self.integral = integral
        self.previous = measured
        return self.output

    def _integral_step(self, error):
        if not self.gains.ti_s:
            return 0.0
        return self.gains.kp * self.period_s / self.gains.ti_s * error

    def _derivative(self, measured):
        if not self.gains.td_s or self.previous is None:
            return 0.0
        return -self.gains.kp * self.gains.td_s * (measured - self.previous) / self.period_s

    def _may_integrate(self, raw, error):
        if raw > OUTPUT_MAX:
            return error < 0
        if raw < OUTPUT_MIN:
            return error > 0
        return True
