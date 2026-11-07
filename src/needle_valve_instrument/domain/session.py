from dataclasses import dataclass, replace

from needle_valve_instrument.domain.flow_rate import PulseRateEstimator, PulseRates
from needle_valve_instrument.domain.runs import RunDetector


@dataclass(frozen=True)
class SessionUpdate:
    sample: object
    rates: PulseRates
    finished_run: object | None


class MeasurementSession:
    def __init__(self, measurement):
        self.reconfigure(measurement)
        self.runs = []
        self.valve_position = 0.0
        self.next_run_number = 1
        self.latest = None

    def reconfigure(self, measurement):
        self.detector = RunDetector(measurement.run_channel, measurement.run_quiet_ms, measurement.min_run_pulses)
        self.estimator = PulseRateEstimator(measurement.rate_window_ms)

    def set_valve_position(self, position):
        self.valve_position = position

    def ingest(self, sample):
        if sample.valve_position is not None:
            self.valve_position = sample.valve_position
        rates = self.estimator.update(sample)
        run = self.detector.update(sample)
        finished = None
        if run is not None:
            finished = replace(run, number=self.next_run_number, valve_position=self.valve_position)
            self.next_run_number += 1
            self.runs.append(finished)
        self.latest = SessionUpdate(sample, rates, finished)
        return self.latest

    def assign_volume(self, number, volume_ml):
        self.runs = [replace(run, volume_ml=volume_ml) if run.number == number else run for run in self.runs]

    def assign_position(self, number, position):
        self.runs = [replace(run, valve_position=position) if run.number == number else run for run in self.runs]

    def discard_run(self, number):
        self.runs = [run for run in self.runs if run.number != number]

    def restart_counting(self):
        self.detector.reset()
        self.estimator.reset()
