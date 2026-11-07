from dataclasses import replace

from needle_valve_instrument.domain.exceptions import InvalidSettingsError
from needle_valve_instrument.domain.settings import ChannelCalibration, FlowChannel, validate_settings


def load_settings(store):
    return store.load()


def save_settings(store, settings):
    issues = validate_settings(settings)
    if issues:
        raise InvalidSettingsError(issues)
    store.save(settings)
    return settings


def save_calibration(store, settings, channel, fit):
    calibration = ChannelCalibration(fit.pulses_per_ml, fit.uncertainty)
    field_name = "paddle" if channel is FlowChannel.PADDLE else "reference"
    updated = replace(settings, calibration=replace(settings.calibration, **{field_name: calibration}))
    return save_settings(store, updated)
