from dataclasses import dataclass
from math import sqrt


@dataclass(frozen=True)
class ValveCurvePoint:
    position: float
    turns: float
    runs: int
    mean_rate_hz: float
    deviation_hz: float


def turns_at(position, valve):
    return position * valve.turns / valve.positions


def opening_percent(position, valve):
    return 100 * position / valve.positions


def position_from_opening(percent, valve):
    return percent * valve.positions / 100


def clamp_position(position, valve):
    return max(0, min(valve.positions, position))


def steps_per_turn(valve):
    return valve.motor.steps_per_revolution * valve.motor.microsteps


def steps_to_turns(steps, valve):
    return steps / steps_per_turn(valve)


def encoder_turns(counts, encoder):
    turns = counts / encoder.counts_per_turn
    return -turns if encoder.inverted else turns


def lost_turns(sample, settings):
    if sample.motor_steps is None or sample.encoder_counts is None:
        return None
    return steps_to_turns(sample.motor_steps, settings.valve) - encoder_turns(sample.encoder_counts, settings.encoder)


def turns_per_minute(valve):
    return 60_000_000 / (valve.motor.step_interval_us * steps_per_turn(valve))


def steps_per_position(valve):
    motor = valve.motor
    return valve.turns * motor.steps_per_revolution * motor.microsteps / valve.positions


def position_to_steps(position, valve):
    steps = round(position * steps_per_position(valve))
    return -steps if valve.motor.inverted else steps


def steps_to_position(steps, valve):
    position = steps / steps_per_position(valve)
    return -position if valve.motor.inverted else position


HOMING_MARGIN = 1.2


def homing_steps(valve):
    return round(HOMING_MARGIN * valve.positions * steps_per_position(valve))


HOMING_BACKOFF_TURNS = 0.25


def homing_backoff_steps(valve):
    return round(HOMING_BACKOFF_TURNS * steps_per_turn(valve))


STALL_COUNTS = 1.5


def stall_steps(settings):
    return round(STALL_COUNTS * steps_per_turn(settings.valve) / settings.encoder.counts_per_turn)


def closing_direction(valve):
    return 1 if valve.motor.inverted else -1


END_ZONE_FRACTION = 0.03


def travel_steps(valve):
    return round(valve.positions * steps_per_position(valve))


def end_zone_steps(valve):
    return round(END_ZONE_FRACTION * travel_steps(valve))


def sweep_positions(valve):
    return (*range(1, valve.positions + 1), 0)


def valve_curve(runs, channel, valve):
    groups = {}
    for run in runs:
        if run.valve_position is not None:
            groups.setdefault(run.valve_position, []).append(run.rate_hz(channel))
    return [_curve_point(position, rates, valve) for position, rates in sorted(groups.items())]


def _curve_point(position, rates, valve):
    mean = sum(rates) / len(rates)
    deviation = 0.0
    if len(rates) > 1:
        deviation = sqrt(sum((rate - mean) ** 2 for rate in rates) / (len(rates) - 1))
    return ValveCurvePoint(position, turns_at(position, valve), len(rates), mean, deviation)
