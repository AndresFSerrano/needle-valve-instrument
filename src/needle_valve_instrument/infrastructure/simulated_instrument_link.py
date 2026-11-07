import random
import time

from needle_valve_instrument.application.ports import InstrumentLink, LinkState
from needle_valve_instrument.domain.sample import Sample
from needle_valve_instrument.domain.settings import EncoderKind
from needle_valve_instrument.domain.valve import position_to_steps, steps_per_position, turns_at

TICK_MS = 100
PERIOD_MS = 10000
FLOWING_MS = 6000
MAXIMUM_FLOW_ML_S = 25.0
PADDLE_PULSES_PER_ML = 2.3
REFERENCE_PULSES_PER_ML = 5.5
POSITIONS_PER_SECOND = 1.5
BEAM_FREE = 760
BEAM_BLOCKED = 140
THRESHOLD = 450


class SimulatedInstrumentLink(InstrumentLink):
    def __init__(self, clock=time.monotonic, seed=7):
        self.clock = clock
        self.random = random.Random(seed)
        self.settings = None
        self.started_at = 0.0
        self.next_t_ms = 0
        self.paddle = 0.0
        self.reference = 0.0
        self.position = 0.0
        self.target = 0.0
        self.step_interval_us = 0
        self._state = LinkState.DISCONNECTED

    @property
    def state(self):
        return self._state

    @property
    def supports_valve_motion(self):
        return True

    def open(self, settings):
        self.settings = settings
        self.started_at = self.clock()
        self.next_t_ms = 0
        self.position = settings.valve.positions / 2
        self.target = self.position
        self._state = LinkState.READY

    def close(self):
        self._state = LinkState.DISCONNECTED

    def poll(self):
        if self._state is not LinkState.READY:
            return []
        elapsed_ms = int((self.clock() - self.started_at) * 1000)
        samples = []
        while self.next_t_ms <= elapsed_ms:
            samples.append(self._tick(self.next_t_ms))
            self.next_t_ms += TICK_MS
        return samples

    def reset_counters(self):
        self.paddle = 0.0
        self.reference = 0.0

    def move_valve(self, position):
        self.target = position

    def jog_motor(self, steps):
        self.target = self.target + steps / steps_per_position(self.settings.valve)

    def set_step_interval(self, interval_us):
        self.step_interval_us = interval_us

    def stop_valve(self):
        self.target = self.position

    def zero_valve(self):
        self.position = 0.0
        self.target = 0.0

    def _tick(self, t_ms):
        self._advance_valve()
        flow = self._flow(t_ms)
        previous_paddle = int(self.paddle)
        self.paddle += flow * PADDLE_PULSES_PER_ML * TICK_MS / 1000
        self.reference += flow * REFERENCE_PULSES_PER_ML * TICK_MS / 1000
        blocked = int(self.paddle) != previous_paddle
        beam = BEAM_BLOCKED if blocked else BEAM_FREE
        return Sample(
            t_ms,
            beam + self.random.randint(-6, 6),
            THRESHOLD,
            int(self.paddle),
            int(self.reference),
            self.position,
            self.position != self.target,
            position_to_steps(self.position, self.settings.valve),
            self._encoder_counts(),
        )

    def _encoder_counts(self):
        encoder = self.settings.encoder
        if encoder.kind is EncoderKind.NONE:
            return None
        counts = round(turns_at(self.position, self.settings.valve) * encoder.counts_per_turn)
        return -counts if encoder.inverted else counts

    def _advance_valve(self):
        step = POSITIONS_PER_SECOND * TICK_MS / 1000
        distance = self.target - self.position
        if abs(distance) <= step:
            self.position = self.target
        else:
            self.position += step if distance > 0 else -step

    def _flow(self, t_ms):
        if t_ms % PERIOD_MS >= FLOWING_MS:
            return 0.0
        opening = self.position / self.settings.valve.positions
        return MAXIMUM_FLOW_ML_S * opening**1.5 * self.random.uniform(0.97, 1.03)
