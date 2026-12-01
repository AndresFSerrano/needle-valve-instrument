import csv
import json
from datetime import datetime
from pathlib import Path

from needle_valve_instrument.application.ports import SessionRecorder
from needle_valve_instrument.domain.settings import SIMULATOR_PORT
from needle_valve_instrument.infrastructure.json_settings_store import settings_to_dict
from needle_valve_instrument.infrastructure.table_export import export_table

SAMPLE_COLUMNS = [
    "host_time",
    "t_ms",
    "a0",
    "a1",
    "paddle",
    "yf",
    "valve_position",
    "motor_steps",
    "encoder_counts",
    "paddle_hz",
    "yf_hz",
    "hall",
    "hall_hz",
    "blower_percent",
]
RUN_COLUMNS = [
    "run",
    "started_ms",
    "duration_s",
    "paddle_pulses",
    "yf_pulses",
    "valve_position",
    "volume_ml",
    "fluid",
    "purpose",
]
SIMULATED_PREFIX = "simulado_"


class CsvSessionRecorder(SessionRecorder):
    def __init__(self):
        self.samples_file = None
        self.samples_writer = None
        self.runs_path = None

    @property
    def is_recording(self):
        return self.samples_file is not None

    def start(self, directory, settings):
        target = Path(directory)
        target.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        prefix = SIMULATED_PREFIX if settings.board.port == SIMULATOR_PORT else ""
        frozen = json.dumps(settings_to_dict(settings), indent=2)
        (target / f"{prefix}configuracion_{stamp}.json").write_text(frozen, encoding="utf-8")
        self.samples_file = open(target / f"{prefix}muestras_{stamp}.csv", "w", newline="", encoding="utf-8")
        self.samples_writer = csv.writer(self.samples_file)
        self.samples_writer.writerow(SAMPLE_COLUMNS)
        self.runs_path = target / f"{prefix}corridas_{stamp}.csv"

    def stop(self):
        if self.samples_file is not None:
            self.samples_file.close()
        self.samples_file = None
        self.samples_writer = None
        self.runs_path = None

    def record_sample(self, update):
        if self.samples_writer is None:
            return
        sample = update.sample
        self.samples_writer.writerow(
            [
                datetime.now().isoformat(timespec="milliseconds"),
                sample.t_ms,
                sample.beam,
                sample.threshold,
                sample.paddle_pulses,
                sample.reference_pulses,
                sample.valve_position,
                sample.motor_steps,
                sample.encoder_counts,
                f"{update.rates.paddle_hz:.3f}",
                f"{update.rates.reference_hz:.3f}",
                sample.hall_pulses,
                f"{update.rates.hall_hz:.3f}",
                "" if sample.blower_percent is None else f"{sample.blower_percent:.1f}",
            ]
        )
        self.samples_file.flush()

    def record_runs(self, runs):
        if self.runs_path is None:
            return
        with open(self.runs_path, "w", newline="", encoding="utf-8") as runs_file:
            writer = csv.writer(runs_file)
            writer.writerow(RUN_COLUMNS)
            for run in runs:
                writer.writerow(
                    [
                        run.number,
                        run.started_ms,
                        run.duration_s,
                        run.paddle_pulses,
                        run.reference_pulses,
                        run.valve_position,
                        run.volume_ml,
                        run.fluid.value,
                        run.purpose.value,
                    ]
                )

    def export_table(self, path, headers, rows, delimiter):
        export_table(path, headers, rows, delimiter)
