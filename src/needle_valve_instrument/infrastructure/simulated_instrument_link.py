import random
import time
from collections import deque

from needle_valve_instrument.application.ports import InstrumentLink, LinkState
from needle_valve_instrument.domain.sample import HomingState, Sample
from needle_valve_instrument.domain.settings import EncoderKind, has_home_switch, has_valve
from needle_valve_instrument.domain.valve import HOMING_MARGIN, position_to_steps, steps_per_position, turns_at

TICK_MS = 100
MAXIMUM_FLOW_ML_S = 25.0
PADDLE_PULSES_PER_ML = 2.3
REFERENCE_PULSES_PER_ML = 5.5
HALL_PULSES_PER_ML = 0.45
BLOWER_PERCENT = 60.0
POSITIONS_PER_SECOND = 1.5
FLOW_TIME_CONSTANT_S = 2.0
FLOW_DEAD_TIME_S = 0.5
NO_FLOW_ML_S = 0.01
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
        self.hall = 0.0
        self.position = 0.0
        self.target = 0.0
        self.step_interval_us = 0
        self.homing = HomingState.IDLE
        self.delayed_flows = deque()
        self.lagged_flow = 0.0
        self._state = LinkState.DISCONNECTED

    @property
    def state(self):
        return self._state

    @property
    def supports_valve_motion(self):
        return self.settings is not None and has_valve(self.settings)

    def open(self, settings):
        self.settings = settings
        self.started_at = self.clock()
        self.next_t_ms = 0
        self.position = settings.valve.positions / 2
        self.target = self.position
        self.homing = HomingState.IDLE
        self._settle_flow()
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
        self.hall = 0.0

    def move_valve(self, position):
        self._cancel_homing()
        self.target = position

    def jog_motor(self, steps):
        self._cancel_homing()
        self.target = self.target + steps / steps_per_position(self.settings.valve)

    def set_step_interval(self, interval_us):
        self.step_interval_us = interval_us

    def stop_valve(self):
        self._cancel_homing()
        self.target = self.position

    def update_calibration(self, settings):
        self.settings = settings

    def zero_valve(self):
        self._cancel_homing()
        self.position = 0.0
        self.target = 0.0

    def home_valve(self):
        if self._switch_pressed():
            self._finish_homing()
            return
        self.target = -HOMING_MARGIN * self.settings.valve.positions
        self.homing = HomingState.SEARCHING

    def _cancel_homing(self):
        if self.homing is HomingState.SEARCHING:
            self.homing = HomingState.IDLE

    def _finish_homing(self):
        self.position = 0.0
        self.target = 0.0
        self.homing = HomingState.FOUND

    def _switch_pressed(self):
        return self.position <= 0

    def _watch_switch(self):
        if self.homing is HomingState.SEARCHING and self._switch_pressed():
            self._finish_homing()

    def _tick(self, t_ms):
        self._advance_valve()
        self._watch_switch()
        flow = self._flow()
        previous_paddle = int(self.paddle)
        self.paddle += flow * PADDLE_PULSES_PER_ML * TICK_MS / 1000
        self.reference += flow * REFERENCE_PULSES_PER_ML * TICK_MS / 1000
        self.hall += flow * HALL_PULSES_PER_ML * TICK_MS / 1000
        hall = int(self.hall) if self.settings.pins.hall_connected else 0
        blower = BLOWER_PERCENT if self.settings.blower.connected else None
        blocked = int(self.paddle) != previous_paddle
        beam = BEAM_BLOCKED if blocked else BEAM_FREE
        beam += self.random.randint(-6, 6)
        if not has_valve(self.settings):
            return Sample(
                t_ms, beam, THRESHOLD, int(self.paddle), int(self.reference), hall_pulses=hall, blower_percent=blower
            )
        return Sample(
            t_ms,
            beam,
            THRESHOLD,
            int(self.paddle),
            int(self.reference),
            self.position,
            self.position != self.target,
            position_to_steps(self.position, self.settings.valve),
            self._encoder_counts(),
            self._switch_pressed() if has_home_switch(self.settings) else None,
            self.homing,
            hall,
            blower,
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

    def _valve_flow(self):
        opening = max(0.0, self.position / self.settings.valve.positions)
        return MAXIMUM_FLOW_ML_S * opening**1.5

    def _settle_flow(self):
        delay_ticks = round(FLOW_DEAD_TIME_S * 1000 / TICK_MS)
        self.delayed_flows = deque([self._valve_flow()] * delay_ticks, maxlen=delay_ticks)
        self.lagged_flow = self._valve_flow()

    def _flow(self):
        delayed = self.delayed_flows[0] if self.delayed_flows else self._valve_flow()
        self.delayed_flows.append(self._valve_flow())
        self.lagged_flow += (delayed - self.lagged_flow) * TICK_MS / 1000 / FLOW_TIME_CONSTANT_S
        if self.lagged_flow < NO_FLOW_ML_S:
            return 0.0
        return self.lagged_flow * self.random.uniform(0.97, 1.03)
