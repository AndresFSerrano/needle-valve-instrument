from dataclasses import replace

from needle_valve_instrument.domain.calibration import fit_calibration
from needle_valve_instrument.domain.exceptions import InvalidSettingsError
from needle_valve_instrument.domain.settings import (
    CalibrationRun,
    ChannelCalibration,
    FlowChannel,
    RunPurpose,
    validate_settings,
)


def load_settings(store):
    return store.load()


def save_settings(store, settings):
    issues = validate_settings(settings)
    if issues:
        raise InvalidSettingsError(issues)
    store.save(settings)
    return settings


def save_calibration(store, settings, channel, fit, runs=()):
    calibration = _channel_calibration(fit, tuple(_calibration_run(run) for run in runs))
    field_name = "paddle" if channel is FlowChannel.PADDLE else "reference"
    fluid = settings.measurement.fluid
    updated = settings.calibrations.with_fluid(
        fluid, replace(settings.calibration, **{field_name: calibration}), settings.pins.hall_connected
    )
    return save_settings(store, replace(settings, calibrations=updated))


def save_control_gains(store, settings, gains):
    control = replace(settings.control, kp=gains.kp, ti_s=gains.ti_s, td_s=gains.td_s)
    return save_settings(store, replace(settings, control=control))


def change_fluid(store, settings, fluid):
    return save_settings(store, replace(settings, measurement=replace(settings.measurement, fluid=fluid)))


def change_chart(store, settings, chart):
    return save_settings(store, replace(settings, chart=chart))


def _calibration_run(run):
    return CalibrationRun(
        run.number, run.duration_s, run.paddle_pulses, run.reference_pulses, run.volume_ml, run.purpose
    )


def discard_saved_run(store, settings, number, model, formula):
    return _rewrite_saved_runs(store, settings, model, formula, number, None)


def change_saved_run_purpose(store, settings, number, purpose, model, formula):
    return _rewrite_saved_runs(store, settings, model, formula, number, purpose)


def _rewrite_saved_runs(store, settings, model, formula, number, purpose):
    updated = settings.calibration
    for channel, field_name in ((FlowChannel.REFERENCE, "reference"), (FlowChannel.PADDLE, "paddle")):
        stored = updated.for_channel(channel)
        if stored is None:
            continue
        kept = [run for run in stored.runs if purpose is not None or run.number != number]
        runs = tuple(_edited_run(run, number, purpose) for run in kept)
        pairs = [(run.volume_ml, run.pulses(channel)) for run in runs if run.purpose is RunPurpose.CALIBRATION]
        scale = settings.units.volume_from_ml(1.0)
        fit = fit_calibration(pairs, model, settings.measurement.volume_resolution_ml, formula, scale)
        calibration = replace(stored, runs=runs) if fit is None else _channel_calibration(fit, runs)
        updated = replace(updated, **{field_name: calibration})
    calibrations = settings.calibrations.with_fluid(settings.measurement.fluid, updated, settings.pins.hall_connected)
    return save_settings(store, replace(settings, calibrations=calibrations))


def _edited_run(run, number, purpose):
    return replace(run, purpose=purpose) if run.number == number and purpose is not None else run


def _channel_calibration(fit, runs):
    return ChannelCalibration(
        fit.pulses_per_ml,
        fit.uncertainty,
        runs,
        fit.model,
        fit.coefficients,
        fit.coefficient_uncertainties,
        fit.r_squared,
        fit.formula,
        fit.volume_scale,
    )
