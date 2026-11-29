from needle_valve_instrument.domain.flow_control import ValveSearch, flow_resolution, flow_tolerance
from needle_valve_instrument.domain.flow_rate import flow_ml_s
from needle_valve_instrument.domain.pid import PidController, PidGains
from needle_valve_instrument.domain.settings import FlowChannel, can_find_zero
from needle_valve_instrument.domain.step_tuning import StepTuning
from needle_valve_instrument.domain.valve import clamp_position, opening_percent, valve_curve


def set_valve_position(link, session, settings, position):
    target = clamp_position(position, settings.valve)
    session.set_valve_position(target)
    if link is not None and link.supports_valve_motion:
        link.move_valve(target)
    return target


def stop_valve(link, session):
    session.drop_request()
    if link is not None and link.supports_valve_motion:
        link.stop_valve()


def zero_valve(link, session):
    session.set_valve_position(0.0)
    if link is not None and link.supports_valve_motion:
        link.zero_valve()


def home_valve(link, settings):
    if link is None or not link.supports_valve_motion or not can_find_zero(settings):
        return False
    link.home_valve()
    return True


def characterize_valve(session, settings, channel):
    return valve_curve(session.runs_of(settings.measurement.fluid), channel, settings.valve)


def measured_flow(update, settings, channel):
    rate = update.rates.paddle_hz if channel is FlowChannel.PADDLE else update.rates.reference_hz
    return flow_ml_s(rate, settings.calibration.for_channel(channel))


def start_flow_search(settings, setpoint_ml_s, channel):
    calibration = settings.calibration.for_channel(channel)
    if calibration is None:
        return None
    tolerance = flow_tolerance(setpoint_ml_s, calibration, settings.measurement)
    return ValveSearch(setpoint_ml_s, tolerance, settings.valve)


def control_flow(link, session, settings, search, channel):
    flow = measured_flow(session.latest, settings, channel)
    if search is None or flow is None or session.latest.sample.valve_moving:
        return session.valve_position
    target = search.next_position(flow, session.valve_position)
    if target == session.valve_position:
        return target
    return set_valve_position(link, session, settings, target)


def control_gains(control):
    return PidGains(control.kp, control.ti_s, control.td_s)


def set_valve_opening(link, session, settings, percent):
    return set_valve_position(link, session, settings, percent * settings.valve.positions / 100)


def current_opening(session, settings):
    return opening_percent(session.valve_position, settings.valve)


def start_pid(session, settings, channel):
    if settings.calibration.for_channel(channel) is None:
        return None
    control = settings.control
    return PidController(control_gains(control), control.period_s, current_opening(session, settings))


def control_flow_pid(link, session, settings, pid, setpoint_ml_s, channel):
    update = session.latest
    flow = None if update is None else measured_flow(update, settings, channel)
    if pid is None or flow is None:
        return session.valve_position
    output = pid.update(setpoint_ml_s, flow, update.sample.t_ms)
    if output is None:
        return session.valve_position
    return set_valve_opening(link, session, settings, output)


def start_tuning(link, session, settings, channel):
    calibration = settings.calibration.for_channel(channel)
    if calibration is None:
        return None
    resolution = flow_resolution(calibration, settings.measurement)
    control = settings.control
    tuning = StepTuning(current_opening(session, settings), control.tuning_step_percent, resolution, control.period_s)
    set_valve_opening(link, session, settings, tuning.opening)
    return tuning


def advance_tuning(link, session, settings, tuning, channel, update):
    flow = measured_flow(update, settings, channel)
    if flow is None:
        return tuning.phase
    opening = tuning.opening
    phase = tuning.update(update.sample.t_ms / 1000, flow, bool(update.sample.valve_moving))
    if tuning.opening != opening:
        set_valve_opening(link, session, settings, tuning.opening)
    return phase
