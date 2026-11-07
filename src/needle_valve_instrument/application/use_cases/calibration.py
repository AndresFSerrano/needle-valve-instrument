from needle_valve_instrument.domain.calibration import fit_pulses_per_ml


def calibration_pairs(session, channel):
    return [(run.volume_ml, run.pulses(channel)) for run in session.runs if run.volume_ml is not None]


def fit_channel(session, settings, channel):
    return fit_pulses_per_ml(calibration_pairs(session, channel), settings.measurement.volume_resolution_ml)
