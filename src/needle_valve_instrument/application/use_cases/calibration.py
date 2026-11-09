from needle_valve_instrument.domain.calibration import fit_calibration
from needle_valve_instrument.domain.calibration_model import CalibrationModel
from needle_valve_instrument.domain.runs import FlowRun
from needle_valve_instrument.domain.sensor_comparison import compare_sensors
from needle_valve_instrument.domain.settings import FlowChannel, RunPurpose


def calibration_pairs(session, channel, fluid):
    return volume_pairs(runs_with_volume(session, fluid), channel, RunPurpose.CALIBRATION)


def volume_pairs(runs, channel, purpose):
    usable = [run for run in runs if run.volume_ml is not None and run.purpose is purpose]
    return [(run.volume_ml, run.pulses(channel)) for run in usable]


def fit_channel(session, settings, channel, model=CalibrationModel.PROPORTIONAL, formula=""):
    pairs = volume_pairs(calibration_runs(session, settings)[0], channel, RunPurpose.CALIBRATION)
    scale = settings.units.volume_from_ml(1.0)
    return fit_calibration(pairs, model, settings.measurement.volume_resolution_ml, formula, scale)


def calibration_source_runs(session, settings):
    return [run for run in calibration_runs(session, settings)[0] if run.volume_ml is not None]


def view_runs(session, settings, purpose):
    runs = calibration_runs(session, settings)[0]
    return [run for run in runs if run.volume_ml is not None and run.purpose is purpose]


def runs_with_volume(session, fluid):
    return [run for run in session.runs_of(fluid) if run.volume_ml is not None]


def calibration_runs(session, settings):
    fluid = settings.measurement.fluid
    runs = session.runs_of(fluid)
    saved = saved_calibration_runs(settings)
    if runs_with_volume(session, fluid) or not saved:
        return runs, True
    return saved, False


def calibration_table(session, settings):
    runs, editable = calibration_runs(session, settings)
    points = compare_sensors(runs, settings.calibration).points
    return list(zip(runs, points, strict=True)), editable


def saved_calibration_runs(settings):
    calibration = settings.calibration
    for channel in (FlowChannel.REFERENCE, FlowChannel.PADDLE):
        stored = calibration.for_channel(channel)
        if stored is not None and stored.runs:
            return [_flow_run(run, settings.measurement.fluid) for run in stored.runs]
    return []


def _flow_run(run, fluid):
    return FlowRun(
        number=run.number,
        started_ms=0,
        duration_s=run.duration_s,
        paddle_pulses=run.paddle_pulses,
        reference_pulses=run.reference_pulses,
        volume_ml=run.volume_ml,
        fluid=fluid,
        purpose=run.purpose,
    )
