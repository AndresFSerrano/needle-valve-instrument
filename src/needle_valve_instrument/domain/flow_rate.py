from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class PulseRates:
    paddle_hz: float = 0.0
    reference_hz: float = 0.0
    hall_hz: float = 0.0


DECAY_PERIODS = 2
STOP_WINDOWS = 2


@dataclass(frozen=True)
class PulseEvent:
    pulses: int
    t_ms: int


class PulseTimer:
    def __init__(self, window_ms):
        self.window_ms = window_ms
        self.events = deque()
        self.last = None

    def reset(self):
        self.events.clear()
        self.last = None

    def update(self, t_ms, pulses):
        if self.last is not None and (t_ms < self.last.t_ms or pulses < self.last.pulses):
            self.reset()
        if self.last is not None and pulses != self.last.pulses:
            self.events.append(PulseEvent(pulses, t_ms))
        self.last = PulseEvent(pulses, t_ms)
        while len(self.events) > 2 and self.events[-1].t_ms - self.events[1].t_ms >= self.window_ms:
            self.events.popleft()
        return self._rate_hz(t_ms)

    def _rate_hz(self, now_ms):
        if len(self.events) < 2:
            return 0.0
        first = self.events[0]
        last = self.events[-1]
        span_ms = last.t_ms - first.t_ms
        if span_ms <= 0:
            return 0.0
        rate_hz = 1000 * (last.pulses - first.pulses) / span_ms
        waited_ms = now_ms - last.t_ms
        if waited_ms * rate_hz <= DECAY_PERIODS * 1000:
            return rate_hz
        if waited_ms > STOP_WINDOWS * self.window_ms:
            return 0.0
        return 1000 * DECAY_PERIODS / waited_ms


class PulseRateEstimator:
    def __init__(self, window_ms):
        self.paddle = PulseTimer(window_ms)
        self.reference = PulseTimer(window_ms)
        self.hall = PulseTimer(window_ms)

    def reset(self):
        self.paddle.reset()
        self.reference.reset()
        self.hall.reset()

    def update(self, sample):
        return PulseRates(
            paddle_hz=self.paddle.update(sample.t_ms, sample.paddle_pulses),
            reference_hz=self.reference.update(sample.t_ms, sample.reference_pulses),
            hall_hz=self.hall.update(sample.t_ms, sample.hall_pulses),
        )


def flow_ml_s(rate_hz, calibration):
    if calibration is None or calibration.pulses_per_ml <= 0:
        return None
    return rate_hz / calibration.pulses_per_ml
