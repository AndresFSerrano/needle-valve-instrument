from dataclasses import dataclass, replace

from needle_valve_instrument.domain.flow_rate import PulseRateEstimator, PulseRates
from needle_valve_instrument.domain.runs import RunDetector
from needle_valve_instrument.domain.zero_search import StartOpeningTracker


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
        self.requested_position = None
        self.next_run_number = 1
        self.latest = None
        self.start_opening = StartOpeningTracker()

    def reconfigure(self, measurement):
        self.fluid = measurement.fluid
        self.detector = RunDetector(measurement.run_channel, measurement.run_quiet_ms, measurement.min_run_pulses)
        self.estimator = PulseRateEstimator(measurement.rate_window_ms)

    def set_fluid(self, fluid):
        self.fluid = fluid

    def runs_of(self, fluid):
        return [run for run in self.runs if run.fluid is fluid]

    def set_valve_position(self, position):
        self.valve_position = position
        self.requested_position = position

    def drop_request(self):
        self.requested_position = None

    def ingest(self, sample):
        if sample.valve_position is not None:
            self.valve_position = sample.valve_position
        self.start_opening.update(sample)
        rates = self.estimator.update(sample)
        run = self.detector.update(sample)
        finished = None
        if run is not None:
            position = self.valve_position if run.valve_position is None else run.valve_position
            finished = replace(run, number=self.next_run_number, valve_position=position, fluid=self.fluid)
            self.next_run_number += 1
            self.runs.append(finished)
        self.latest = SessionUpdate(sample, rates, finished)
        return self.latest

    def assign_volume(self, number, volume_ml):
        self.runs = [replace(run, volume_ml=volume_ml) if run.number == number else run for run in self.runs]

    def assign_purpose(self, number, purpose):
        self.runs = [replace(run, purpose=purpose) if run.number == number else run for run in self.runs]

    def assign_position(self, number, position):
        self.runs = [replace(run, valve_position=position) if run.number == number else run for run in self.runs]

    def discard_run(self, number):
        self.runs = [run for run in self.runs if run.number != number]

    def restart_counting(self):
        self.detector.reset()
        self.estimator.reset()
