from needle_valve_instrument.domain.sensor_comparison import compare_sensors


def compare_flow_sensors(session, settings):
    return compare_sensors(session.runs, settings.calibration)
