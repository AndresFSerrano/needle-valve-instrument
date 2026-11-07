from dataclasses import dataclass

from needle_valve_instrument.domain.settings import FlowChannel


@dataclass(frozen=True)
class Sample:
    t_ms: int
    beam: int
    threshold: int
    paddle_pulses: int
    reference_pulses: int
    valve_position: float | None = None
    valve_moving: bool = False
    motor_steps: int | None = None
    encoder_counts: int | None = None

    def pulses(self, channel):
        return self.paddle_pulses if channel is FlowChannel.PADDLE else self.reference_pulses
