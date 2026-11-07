from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class PulseRates:
    paddle_hz: float = 0.0
    reference_hz: float = 0.0


class PulseRateEstimator:
    def __init__(self, window_ms):
        self.window_ms = window_ms
        self.samples = deque()

    def reset(self):
        self.samples.clear()

    def update(self, sample):
        if self.samples and sample.t_ms < self.samples[-1].t_ms:
            self.samples.clear()
        if self.samples and sample.paddle_pulses < self.samples[-1].paddle_pulses:
            self.samples.clear()
        if self.samples and sample.reference_pulses < self.samples[-1].reference_pulses:
            self.samples.clear()
        self.samples.append(sample)
        while len(self.samples) > 2 and sample.t_ms - self.samples[0].t_ms > self.window_ms:
            self.samples.popleft()
        return self._rates()

    def _rates(self):
        oldest = self.samples[0]
        newest = self.samples[-1]
        elapsed_s = (newest.t_ms - oldest.t_ms) / 1000
        if elapsed_s <= 0:
            return PulseRates()
        return PulseRates(
            paddle_hz=(newest.paddle_pulses - oldest.paddle_pulses) / elapsed_s,
            reference_hz=(newest.reference_pulses - oldest.reference_pulses) / elapsed_s,
        )


def flow_ml_s(rate_hz, calibration):
    if calibration is None or calibration.pulses_per_ml <= 0:
        return None
    return rate_hz / calibration.pulses_per_ml
