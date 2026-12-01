from dataclasses import dataclass, field, replace
from enum import Enum

from needle_valve_instrument.domain.valve import closing_direction, encoder_turns, opening_percent, steps_to_turns

PULSES_PER_ROTOR_TURN = 48
GLOW_MS = 150


class Rotation(Enum):
    STILL = "Detenido"
    OPENING = "Abriendo"
    CLOSING = "Cerrando"


class BenchSignal(Enum):
    SWITCH = "switch"
    ENCODER = "encoder"
    REFERENCE = "reference"
    PADDLE = "paddle"
    MOTOR = "motor"
    HALL = "hall"
    KNOB = "knob"


@dataclass(frozen=True)
class Spin:
    angle: float = 0.0
    rotation: Rotation = Rotation.STILL
    clockwise: bool = True

    @property
    def label(self):
        if self.rotation is Rotation.STILL:
            return self.rotation.value
        return f"{self.rotation.value} {'↻' if self.clockwise else '↺'}"


@dataclass(frozen=True)
class BenchState:
    sample: object = None
    motor: Spin = field(default_factory=Spin)
    encoder: Spin = field(default_factory=Spin)
    flow_angle: float = 0.0
    paddle_angle: float = 0.0
    switch_pressed: bool = False
    changed: frozenset = frozenset()
    hall_angle: float = 0.0
    knob_percent: float | None = None
    valve_knob_percent: float | None = None


def turns_to_degrees(turns):
    return (turns * 360.0) % 360.0


def pulses_to_degrees(pulses):
    return (pulses % PULSES_PER_ROTOR_TURN) * 360.0 / PULSES_PER_ROTOR_TURN


def rotation_of(delta_turns, valve):
    if delta_turns == 0:
        return Rotation.STILL
    closing = (delta_turns > 0) == (closing_direction(valve) > 0)
    return Rotation.CLOSING if closing else Rotation.OPENING


def next_spin(spin, turns, previous_turns, moving, valve):
    if turns is None:
        return Spin()
    delta = 0.0 if previous_turns is None else turns - previous_turns
    angle = turns_to_degrees(turns)
    if delta != 0:
        return Spin(angle, rotation_of(delta, valve), delta > 0)
    if moving:
        return replace(spin, angle=angle)
    return Spin(angle)


def motor_turns(sample, valve):
    if sample is None or sample.motor_steps is None:
        return None
    return steps_to_turns(sample.motor_steps, valve)


def encoder_turns_of(sample, encoder):
    if sample is None or sample.encoder_counts is None:
        return None
    return encoder_turns(sample.encoder_counts, encoder)


def changed_signals(previous, sample):
    changed = set()
    if sample.valve_moving:
        changed.add(BenchSignal.MOTOR)
    if previous is None:
        return frozenset(changed)
    if previous.motor_steps != sample.motor_steps:
        changed.add(BenchSignal.MOTOR)
    if previous.encoder_counts != sample.encoder_counts:
        changed.add(BenchSignal.ENCODER)
    if bool(previous.switch_pressed) != bool(sample.switch_pressed):
        changed.add(BenchSignal.SWITCH)
    if sample.reference_pulses > previous.reference_pulses:
        changed.add(BenchSignal.REFERENCE)
    if sample.paddle_pulses > previous.paddle_pulses:
        changed.add(BenchSignal.PADDLE)
    if sample.hall_pulses > previous.hall_pulses:
        changed.add(BenchSignal.HALL)
    if sample.blower_percent != previous.blower_percent:
        changed.add(BenchSignal.KNOB)
    return frozenset(changed)


def valve_knob_percent(sample, valve):
    if sample.valve_position is None:
        return None
    return max(0.0, min(100.0, opening_percent(sample.valve_position, valve)))


def advance_bench(bench, sample, settings):
    previous = bench.sample
    valve = settings.valve
    moving = sample.valve_moving
    return BenchState(
        sample,
        next_spin(bench.motor, motor_turns(sample, valve), motor_turns(previous, valve), moving, valve),
        next_spin(
            bench.encoder,
            encoder_turns_of(sample, settings.encoder),
            encoder_turns_of(previous, settings.encoder),
            moving,
            valve,
        ),
        pulses_to_degrees(sample.reference_pulses),
        pulses_to_degrees(sample.paddle_pulses),
        bool(sample.switch_pressed),
        changed_signals(previous, sample),
        pulses_to_degrees(sample.hall_pulses),
        sample.blower_percent,
        valve_knob_percent(sample, valve),
    )


class GlowTracker:
    def __init__(self, duration_ms=GLOW_MS):
        self.duration_ms = duration_ms
        self.until = {}

    def trigger(self, signals, now_ms):
        for signal in signals:
            self.until[signal] = now_ms + self.duration_ms

    def level(self, signal, now_ms):
        remaining = self.until.get(signal, now_ms) - now_ms
        return max(0.0, min(1.0, remaining / self.duration_ms))

    def is_active(self, now_ms):
        return any(until > now_ms for until in self.until.values())

    def clear(self):
        self.until = {}
