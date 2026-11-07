from dataclasses import dataclass

from needle_valve_instrument.domain.valve import clamp_position


@dataclass(frozen=True)
class FlowControlParameters:
    setpoint_ml_s: float
    gain_positions_per_ml_s: float
    deadband_ml_s: float


def next_valve_position(parameters, measured_ml_s, position, valve):
    error = parameters.setpoint_ml_s - measured_ml_s
    if abs(error) <= parameters.deadband_ml_s:
        return position
    return clamp_position(position + parameters.gain_positions_per_ml_s * error, valve)
