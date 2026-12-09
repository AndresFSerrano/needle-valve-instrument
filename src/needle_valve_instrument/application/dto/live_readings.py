from dataclasses import dataclass


@dataclass(frozen=True)
class LiveReadings:
    reference_hz: float
    paddle_hz: float
    reference_ml_s: float | None
    paddle_ml_s: float | None
    difference_percent: float | None
    motor_turns: float | None
    encoder_turns: float | None
    lost_turns: float | None
    hall_hz: float = 0.0
    blower_percent: float | None = None
    hall_ml_s: float | None = None
