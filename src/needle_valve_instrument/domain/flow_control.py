from enum import Enum

from needle_valve_instrument.domain.valve import clamp_position, steps_per_position

INITIAL_STEP_FRACTION = 0.25
STEP_GROWTH = 1.2
TOLERANCE_FRACTION = 0.05
RESUME_FACTOR = 2


class ControlMode(Enum):
    MANUAL = "manual"
    AUTOMATIC = "automatic"


def flow_resolution(calibration, measurement):
    return 1000 / (measurement.rate_window_ms * calibration.pulses_per_ml)


def flow_tolerance(setpoint_ml_s, calibration, measurement):
    return max(TOLERANCE_FRACTION * setpoint_ml_s, flow_resolution(calibration, measurement))


class ValveSearch:
    def __init__(self, setpoint_ml_s, tolerance_ml_s, valve):
        self.setpoint_ml_s = setpoint_ml_s
        self.tolerance_ml_s = tolerance_ml_s
        self.valve = valve
        self.largest_step = valve.positions * INITIAL_STEP_FRACTION
        self.smallest_step = 1 / steps_per_position(valve)
        self.step = self.largest_step
        self.direction = 0
        self.holding = False

    def next_position(self, measured_ml_s, position):
        error = self.setpoint_ml_s - measured_ml_s
        if abs(error) <= self._band():
            self._hold()
            return position
        self.holding = False
        direction = 1 if error > 0 else -1
        self._adapt_step(direction)
        self.direction = direction
        return clamp_position(position + direction * self.step, self.valve)

    def _band(self):
        return self.tolerance_ml_s * RESUME_FACTOR if self.holding else self.tolerance_ml_s

    def _hold(self):
        if not self.holding:
            self._shrink()
        self.holding = True
        self.direction = 0

    def _adapt_step(self, direction):
        if self.direction == -direction:
            self._shrink()
        elif self.direction == direction:
            self.step = min(self.step * STEP_GROWTH, self.largest_step)

    def _shrink(self):
        self.step = max(self.step / 2, self.smallest_step)
