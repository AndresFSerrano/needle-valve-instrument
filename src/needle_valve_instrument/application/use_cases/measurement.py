from dataclasses import dataclass

from needle_valve_instrument.domain.flow_rate import flow_ml_s
from needle_valve_instrument.domain.sensor_comparison import relative_difference
from needle_valve_instrument.domain.settings import FlowChannel
from needle_valve_instrument.domain.valve import encoder_turns, lost_turns, steps_to_turns


@dataclass(frozen=True)
class LiveReadings:
    reference_hz: float
    paddle_hz: float
    reference_ml_s: float | None
    paddle_ml_s: float | None
    difference_percent: float | None
    motor_turns: float | None
    encoder_turns: float | None
    lost_turns: float | None


def live_readings(update, settings):
    sample = update.sample
    calibration = settings.calibration
    reference = flow_ml_s(update.rates.reference_hz, calibration.for_channel(FlowChannel.REFERENCE))
    paddle = flow_ml_s(update.rates.paddle_hz, calibration.for_channel(FlowChannel.PADDLE))
    motor = None if sample.motor_steps is None else steps_to_turns(sample.motor_steps, settings.valve)
    encoder = None if sample.encoder_counts is None else encoder_turns(sample.encoder_counts, settings.encoder)
    return LiveReadings(
        update.rates.reference_hz,
        update.rates.paddle_hz,
        reference,
        paddle,
        relative_difference(reference, paddle),
        motor,
        encoder,
        lost_turns(sample, settings),
    )


def poll_instrument(link, session, recorder):
    updates = [session.ingest(sample) for sample in link.poll()]
    for update in updates:
        recorder.record_sample(update)
    if any(update.finished_run is not None for update in updates):
        recorder.record_runs(session.runs)
    return updates


def reset_counters(link, session):
    link.reset_counters()
    session.restart_counting()


def start_recording(recorder, settings, session):
    recorder.start(settings.storage.data_directory, settings)
    recorder.record_runs(session.runs)


def stop_recording(recorder):
    recorder.stop()


def assign_run_volume(session, recorder, number, volume_ml):
    session.assign_volume(number, volume_ml)
    recorder.record_runs(session.runs)


def assign_run_purpose(session, recorder, number, purpose):
    session.assign_purpose(number, purpose)
    recorder.record_runs(session.runs)


def assign_run_position(session, recorder, number, position):
    session.assign_position(number, position)
    recorder.record_runs(session.runs)


def discard_run(session, recorder, number):
    session.discard_run(number)
    recorder.record_runs(session.runs)
