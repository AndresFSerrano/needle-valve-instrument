from dataclasses import dataclass

from needle_valve_instrument.domain.settings import FlowChannel, Fluid, RunPurpose


@dataclass(frozen=True)
class FlowRun:
    number: int
    started_ms: int
    duration_s: float
    paddle_pulses: int
    reference_pulses: int
    valve_position: float | None = None
    volume_ml: float | None = None
    fluid: Fluid = Fluid.LIQUID
    purpose: RunPurpose = RunPurpose.CALIBRATION

    def pulses(self, channel):
        return self.paddle_pulses if channel is FlowChannel.PADDLE else self.reference_pulses

    def rate_hz(self, channel):
        return self.pulses(channel) / self.duration_s if self.duration_s > 0 else 0.0


class RunDetector:
    def __init__(self, channel, quiet_ms, min_pulses):
        self.channel = channel
        self.quiet_ms = quiet_ms
        self.min_pulses = min_pulses
        self.previous = None
        self.start = None
        self.end = None

    def reset(self):
        self.previous = None
        self.start = None
        self.end = None

    def update(self, sample):
        if self.previous is not None and sample.pulses(self.channel) < self.previous.pulses(self.channel):
            self.reset()
        finished = None
        if sample.valve_moving:
            if self.start is not None:
                finished = self._close()
        elif self.previous is not None:
            if sample.pulses(self.channel) != self.previous.pulses(self.channel):
                if self.start is None:
                    self.start = sample if self.previous.valve_moving else self.previous
                self.end = sample
            elif self.start is not None and sample.t_ms - self.end.t_ms > self.quiet_ms:
                finished = self._close()
        self.previous = sample
        return finished

    def _close(self):
        start = self.start
        end = self.end
        self.start = None
        self.end = None
        if end.pulses(self.channel) - start.pulses(self.channel) < self.min_pulses:
            return None
        return FlowRun(
            number=0,
            started_ms=start.t_ms,
            duration_s=(end.t_ms - start.t_ms) / 1000,
            paddle_pulses=end.paddle_pulses - start.paddle_pulses,
            reference_pulses=end.reference_pulses - start.reference_pulses,
            valve_position=end.valve_position,
        )
