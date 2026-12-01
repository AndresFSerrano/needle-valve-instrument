import time

import serial

from needle_valve_instrument.application.ports import InstrumentLink, LinkState
from needle_valve_instrument.domain.exceptions import LinkError
from needle_valve_instrument.domain.sample import HomingState, Sample
from needle_valve_instrument.domain.settings import (
    ActuatorKind,
    EncoderKind,
    FlowChannel,
    has_buttons,
    has_encoder,
    has_home_switch,
    has_valve,
)
from needle_valve_instrument.domain.valve import (
    closing_direction,
    end_zone_steps,
    homing_backoff_steps,
    homing_steps,
    position_to_steps,
    stall_steps,
    steps_per_position,
    steps_to_position,
    travel_steps,
)

ACTUATOR_CODES = {ActuatorKind.NONE: 0, ActuatorKind.STEP_DIR: 1, ActuatorKind.FOUR_PHASE: 2}
ENCODER_CODES = {EncoderKind.NONE: 0, EncoderKind.QUADRATURE: 1, EncoderKind.SINGLE_CHANNEL: 2}
HELLO_PREFIX = "HELLO needle-valve-instrument"
READY_LINE = "READY"
GREETING_LINE = "\nWHO?"
SAMPLE_PREFIX = "S "
SAMPLE_FIELDS = 12
LEGACY_SAMPLE_FIELDS = 10
ABSENT = -1
YF_S201_PULSES_PER_ML = 0.45
MAX_DUTY = 255
SWITCH_PRESSED = 2
STATE_WITHOUT_VALVE = 0
STATE_MOVING = 2
HANDSHAKE_RETRY_S = 2.5
HANDSHAKE_TIMEOUT_S = 6.0


def configuration_line(settings):
    pins = settings.pins
    motor = settings.valve.motor
    encoder = settings.encoder
    values = [
        pins.paddle,
        pins.reference,
        pins.beam_channel,
        pins.threshold_channel,
        ACTUATOR_CODES[settings.valve.actuator],
        *motor.pins,
        motor.step_interval_us,
        ENCODER_CODES[encoder.kind],
        encoder.pin_a,
        encoder.pin_b,
        1 if has_home_switch(settings) else 0,
        settings.home_switch.pin,
        closing_direction(settings.valve),
    ]
    return "CFG " + " ".join(str(value) for value in values)


def extras_line(settings):
    pins = settings.pins
    blower = settings.blower
    panel = settings.front_panel
    buttons = has_buttons(settings)
    values = [
        pins.hall if pins.hall_connected else ABSENT,
        blower.pwm_pin if blower.connected else ABSENT,
        blower.knob_channel if blower.connected else ABSENT,
        panel.open_pin if buttons else ABSENT,
        panel.close_pin if buttons else ABSENT,
        1 if panel.display_connected else 0,
        round(steps_per_position(settings.valve)) if has_valve(settings) else 0,
        1 if blower.connected and blower.knob_inverted else 0,
    ]
    return "EXT " + " ".join(str(value) for value in values)


def _pulses_per_liter(calibration, nominal_ml=0.0):
    pulses_per_ml = calibration.pulses_per_ml if calibration is not None else nominal_ml
    return max(0, round(1000 * pulses_per_ml))


def calibration_line(settings):
    calibration = settings.calibration
    paddle = calibration.for_channel(FlowChannel.PADDLE) if settings.pins.paddle_connected else None
    values = [
        _pulses_per_liter(None, YF_S201_PULSES_PER_ML) if settings.pins.hall_connected else 0,
        _pulses_per_liter(paddle),
        _pulses_per_liter(calibration.for_channel(FlowChannel.REFERENCE)),
    ]
    return "CAL " + " ".join(str(value) for value in values)


def blower_percent(duty):
    return None if duty < 0 else 100 * duty / MAX_DUTY


def limits_line(valve):
    return f"LIM {travel_steps(valve)} {end_zone_steps(valve)}"


def parse_sample_line(line, settings):
    if not line.startswith(SAMPLE_PREFIX):
        return None
    fields = line[len(SAMPLE_PREFIX) :].split()
    if len(fields) not in (SAMPLE_FIELDS, LEGACY_SAMPLE_FIELDS):
        return None
    try:
        values = [int(field) for field in fields]
        homing_state = HomingState(values[9])
    except ValueError:
        return None
    t_ms, beam, threshold, paddle, reference, steps, state, counts, switch, _homing = values[:LEGACY_SAMPLE_FIELDS]
    hall, duty = values[LEGACY_SAMPLE_FIELDS:] or (0, ABSENT)
    hall_pulses = hall if settings.pins.hall_connected else 0
    blower = blower_percent(duty) if settings.blower.connected else None
    encoder_counts = None if settings.encoder.kind is EncoderKind.NONE else counts
    if state == STATE_WITHOUT_VALVE:
        return Sample(
            t_ms,
            beam,
            threshold,
            paddle,
            reference,
            encoder_counts=encoder_counts,
            hall_pulses=hall_pulses,
            blower_percent=blower,
        )
    position = steps_to_position(steps, settings.valve)
    pressed = switch == SWITCH_PRESSED if has_home_switch(settings) else None
    return Sample(
        t_ms,
        beam,
        threshold,
        paddle,
        reference,
        position,
        state == STATE_MOVING,
        steps,
        encoder_counts,
        pressed,
        homing_state,
        hall_pulses,
        blower,
    )


def open_without_reset(port, baud, timeout):
    connection = serial.Serial(baudrate=baud, timeout=timeout)
    connection.port = port
    connection.dtr = False
    connection.open()
    return connection


class SerialInstrumentLink(InstrumentLink):
    def __init__(self, serial_factory=open_without_reset, clock=time.monotonic):
        self.serial_factory = serial_factory
        self.clock = clock
        self.connection = None
        self.settings = None
        self.buffer = b""
        self.opened_at = 0.0
        self.retried = False
        self._state = LinkState.DISCONNECTED

    @property
    def state(self):
        return self._state

    @property
    def supports_valve_motion(self):
        return self.settings is not None and has_valve(self.settings)

    def open(self, settings):
        self.settings = settings
        self.buffer = b""
        self.retried = False
        try:
            self.connection = self.serial_factory(settings.board.port, settings.board.baud, timeout=0)
        except (serial.SerialException, OSError, ValueError) as error:
            self._state = LinkState.DISCONNECTED
            raise LinkError(settings.board.port) from error
        self.opened_at = self.clock()
        self._state = LinkState.CONNECTING
        self._send(GREETING_LINE)

    def close(self):
        if self.connection is not None:
            self.connection.close()
        self.connection = None
        self._state = LinkState.DISCONNECTED

    def poll(self):
        if self.connection is None:
            return []
        try:
            lines = self._read_lines()
            samples = [sample for sample in (self._handle_line(line) for line in lines) if sample is not None]
            self._check_handshake()
        except (serial.SerialException, OSError):
            self.close()
            self._state = LinkState.LOST
            return []
        return samples

    def reset_counters(self):
        self._send("RST")

    def move_valve(self, position):
        self._send(f"MOV {position_to_steps(position, self.settings.valve)}")

    def jog_motor(self, steps):
        self._send(f"JOG {steps}")

    def set_step_interval(self, interval_us):
        self._send(f"SPD {interval_us}")

    def stop_valve(self):
        self._send("STP")

    def zero_valve(self):
        self._send("ZER")

    def update_calibration(self, settings):
        self.settings = settings
        if self._state is LinkState.READY:
            self._send(calibration_line(settings))

    def home_valve(self):
        if not has_encoder(self.settings):
            self._send(f"HOM {homing_steps(self.settings.valve)} 0 0")
            return
        stall = stall_steps(self.settings)
        backoff = homing_backoff_steps(self.settings.valve)
        self._send(f"HOM {homing_steps(self.settings.valve)} {stall} {backoff}")

    def _read_lines(self):
        waiting = self.connection.in_waiting
        if waiting:
            self.buffer += self.connection.read(waiting)
        *lines, self.buffer = self.buffer.split(b"\n")
        return [line.decode("ascii", errors="ignore").strip() for line in lines]

    def _handle_line(self, line):
        if line.startswith(HELLO_PREFIX):
            self._send(configuration_line(self.settings))
        elif line == READY_LINE:
            self._state = LinkState.READY
            if has_valve(self.settings):
                self._send(limits_line(self.settings.valve))
            self._send(extras_line(self.settings))
            self._send(calibration_line(self.settings))
        else:
            return parse_sample_line(line, self.settings)
        return None

    def _check_handshake(self):
        if self._state not in (LinkState.CONNECTING, LinkState.NO_RESPONSE):
            return
        elapsed = self.clock() - self.opened_at
        if elapsed > HANDSHAKE_RETRY_S and not self.retried:
            self.retried = True
            self._send(GREETING_LINE)
        if elapsed > HANDSHAKE_TIMEOUT_S:
            self._state = LinkState.NO_RESPONSE

    def _send(self, line):
        if self.connection is not None:
            self.connection.write(f"{line}\n".encode("ascii"))
