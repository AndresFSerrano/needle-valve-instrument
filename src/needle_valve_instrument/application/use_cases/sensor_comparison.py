from needle_valve_instrument.domain.sensor_comparison import compare_sensors
from needle_valve_instrument.domain.settings import Fluid


def compare_flow_sensors(session, settings):
    return compare_sensors(session.runs_of(settings.measurement.fluid), settings.calibration)


def run_points(session, settings):
    points = {}
    for fluid in Fluid:
        comparison = compare_sensors(
            session.runs_of(fluid), settings.calibrations.for_fluid(fluid, settings.pins.hall_connected)
        )
        points.update((point.run_number, point) for point in comparison.points)
    return [points[run.number] for run in session.runs]
