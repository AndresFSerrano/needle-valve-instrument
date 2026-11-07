from needle_valve_instrument.domain.flow_control import next_valve_position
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
    return valve_curve(session.runs, channel, settings.valve)


def measured_flow(update, settings, channel):
    rate = update.rates.paddle_hz if channel is FlowChannel.PADDLE else update.rates.reference_hz
    return flow_ml_s(rate, settings.calibration.for_channel(channel))


def control_flow(link, session, settings, parameters, channel):
    flow = measured_flow(session.latest, settings, channel)
    if flow is None or (session.latest.sample.valve_moving):
        return session.valve_position
    target = next_valve_position(parameters, flow, session.valve_position, settings.valve)
    return set_valve_position(link, session, settings, target)
