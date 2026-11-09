from needle_valve_instrument.domain.flow_control import ValveSearch, flow_tolerance
from needle_valve_instrument.domain.flow_rate import flow_ml_s
from needle_valve_instrument.domain.settings import FlowChannel
from needle_valve_instrument.domain.valve import clamp_position, valve_curve


def set_valve_position(link, session, settings, position):
    target = clamp_position(position, settings.valve)
    session.set_valve_position(target)
    if link is not None and link.supports_valve_motion:
        link.move_valve(target)
    return target


def stop_valve(link):
    if link is not None and link.supports_valve_motion:
        link.stop_valve()


def zero_valve(link, session):
    session.set_valve_position(0.0)
    if link is not None and link.supports_valve_motion:
        link.zero_valve()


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
