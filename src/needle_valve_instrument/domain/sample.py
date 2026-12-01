from dataclasses import dataclass
from enum import Enum

from needle_valve_instrument.domain.settings import FlowChannel


class HomingState(Enum):
    IDLE = 0
    SEARCHING = 1
    FOUND = 2
    FAILED = 3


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
    switch_pressed: bool | None = None
    homing: HomingState = HomingState.IDLE
    hall_pulses: int = 0
    blower_percent: float | None = None

    def pulses(self, channel):
        return self.paddle_pulses if channel is FlowChannel.PADDLE else self.reference_pulses
