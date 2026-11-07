import argparse
import csv
import time
from datetime import datetime
from pathlib import Path

import serial

BAUD = 115200
SAMPLE_COLUMNS = ["host_time", "t_ms", "a0", "a1", "paddle", "yf"]
RUN_COLUMNS = ["run", "host_time", "duration_s", "yf_pulses", "paddle_pulses", "rate_hz"]
PADDLE_INDEX = 3
YF_INDEX = 4
CHANNEL_INDEX = {"yf": YF_INDEX, "paddle": PADDLE_INDEX}


def parse_args():
    default_output = Path(__file__).resolve().parents[1] / "datos"
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default="COM3")
    parser.add_argument("--channel", choices=sorted(CHANNEL_INDEX), default="yf")
    parser.add_argument("--quiet-ms", type=int, default=2000)
    parser.add_argument("--min-pulses", type=int, default=5)
    parser.add_argument("--output", type=Path, default=default_output)
    return parser.parse_args()


def parse_sample(raw_line):
    fields = raw_line.decode("ascii", errors="ignore").strip().split("\t")
    if len(fields) != len(SAMPLE_COLUMNS) - 1:
        return None
    try:
        return [int(field) for field in fields]
    except ValueError:
        return None


class RunTracker:
    def __init__(self, channel_index, quiet_ms, min_pulses):
        self.channel_index = channel_index
        self.quiet_ms = quiet_ms
        self.min_pulses = min_pulses
        self.run_number = 0
        self.reset()

    def reset(self):
        self.previous = None
        self.start = None
        self.end = None

    def update(self, sample):
        finished = None
        if self.previous is not None:
            if sample[self.channel_index] != self.previous[self.channel_index]:
                if self.start is None:
                    self.start = self.previous
                self.end = sample
            elif self.start is not None and sample[0] - self.end[0] > self.quiet_ms:
                finished = self.close_run()
        self.previous = sample
        return finished

    def close_run(self):
        start = self.start
        end = self.end
        self.start = None
        self.end = None
        if end[self.channel_index] - start[self.channel_index] < self.min_pulses:
            return None
        duration_s = (end[0] - start[0]) / 1000
        yf_pulses = end[YF_INDEX] - start[YF_INDEX]
        paddle_pulses = end[PADDLE_INDEX] - start[PADDLE_INDEX]
        channel_pulses = end[self.channel_index] - start[self.channel_index]
        rate_hz = channel_pulses / duration_s if duration_s > 0 else 0
        return duration_s, yf_pulses, paddle_pulses, rate_hz


def open_port(port):
    while True:
        try:
            return serial.Serial(port, BAUD, timeout=1)
        except serial.SerialException:
            time.sleep(1)


def read_connection(connection, tracker, samples_writer, samples_file, runs_writer, runs_file):
    while True:
        sample = parse_sample(connection.readline())
        if sample is None:
            continue
        host_time = datetime.now().isoformat(timespec="milliseconds")
        samples_writer.writerow([host_time, *sample])
        samples_file.flush()
        finished = tracker.update(sample)
        if finished is None:
            continue
        tracker.run_number += 1
        duration_s, yf_pulses, paddle_pulses, rate_hz = finished
        runs_writer.writerow([tracker.run_number, host_time, duration_s, yf_pulses, paddle_pulses, f"{rate_hz:.2f}"])
        runs_file.flush()
        print(
            f"run {tracker.run_number}: yf={yf_pulses} paddle={paddle_pulses} "
            f"duration={duration_s:.1f}s rate={rate_hz:.1f}Hz",
            flush=True,
        )


def main():
    args = parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    samples_path = args.output / f"muestras_{stamp}.csv"
    runs_path = args.output / f"corridas_{stamp}.csv"
    tracker = RunTracker(CHANNEL_INDEX[args.channel], args.quiet_ms, args.min_pulses)
    with open(samples_path, "w", newline="", encoding="utf-8") as samples_file, open(
        runs_path, "w", newline="", encoding="utf-8"
    ) as runs_file:
        samples_writer = csv.writer(samples_file)
        runs_writer = csv.writer(runs_file)
        samples_writer.writerow(SAMPLE_COLUMNS)
        runs_writer.writerow(RUN_COLUMNS)
        while True:
            connection = open_port(args.port)
            tracker.reset()
            print(f"port ready: {args.port} channel={args.channel}", flush=True)
            try:
                read_connection(connection, tracker, samples_writer, samples_file, runs_writer, runs_file)
            except (serial.SerialException, OSError):
                print("port lost", flush=True)
            finally:
                connection.close()


if __name__ == "__main__":
    main()
