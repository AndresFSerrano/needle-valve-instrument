import csv
import sys
import time
from datetime import datetime
from pathlib import Path

from needle_valve_instrument.domain.valve import encoder_turns, steps_to_turns
from needle_valve_instrument.infrastructure.json_settings_store import JsonSettingsStore
from needle_valve_instrument.infrastructure.serial_instrument_link import SerialInstrumentLink

SETTLE_S = 3.0
MEASURE_S = 6.0
UP = [0, 5, 7.5, 10, 12.5, 15, 17.5, 20, 22.5, 25, 30, 35, 40, 50, 70, 100]
OUT = Path(__file__).parent

settings = JsonSettingsStore().load()
calibration = settings.calibration
link = SerialInstrumentLink()
link.open(settings)
latest = []


def pump(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        latest.extend(link.poll())
        del latest[:-2000]
        time.sleep(0.02)


while link.state.name != "READY":
    pump(0.2)
pump(1.0)
CYCLES = int(sys.argv[1]) if len(sys.argv) > 1 else 1
if "--sin-cero" not in sys.argv:
    link.zero_valve()
pump(1.0)
cycle = UP + UP[-2::-1]
percents = cycle * CYCLES
stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
path = OUT / f"barrido_{stamp}.csv"
with path.open("w", newline="", encoding="utf-8") as handle:
    writer = csv.writer(handle)
    writer.writerow(["ciclo", "paso", "sentido", "apertura_pct", "motor_vueltas", "encoder_vueltas", "s401_hz", "paletas_hz", "s201_hz", "s401_l_min", "paletas_l_min", "s201_l_min"])
    for index, percent in enumerate(percents):
        replica, step = divmod(index, len(cycle))
        direction = "sube" if step <= len(cycle) // 2 else "baja"
        link.move_valve(percent / 100 * settings.valve.positions)
        pump(0.5)
        while latest and latest[-1].valve_moving:
            pump(0.2)
        pump(SETTLE_S)
        start = latest[-1]
        pump(MEASURE_S)
        end = latest[-1]
        dt = (end.t_ms - start.t_ms) / 1000
        s401 = (end.reference_pulses - start.reference_pulses) / dt
        paddle = (end.paddle_pulses - start.paddle_pulses) / dt
        hall = (end.hall_pulses - start.hall_pulses) / dt
        motor = steps_to_turns(end.motor_steps, settings.valve)
        encoder = encoder_turns(end.encoder_counts, settings.encoder) if end.encoder_counts is not None else ""
        q401 = calibration.reference.flow_ml_s(s401) * 0.06
        qpad = calibration.paddle.flow_ml_s(paddle) * 0.06
        qhall = calibration.hall_or_nominal.flow_ml_s(hall) * 0.06
        writer.writerow([replica + 1, step, direction, percent, f"{motor:.3f}", encoder if encoder == "" else f"{encoder:.3f}", f"{s401:.2f}", f"{paddle:.2f}", f"{hall:.2f}", f"{q401:.2f}", f"{qpad:.2f}", f"{qhall:.2f}"])
        handle.flush()
        print(f"r{replica + 1} {direction} {percent:5.1f} % | motor {motor:.2f} v | S401 {q401:5.2f} L/min | paletas {qpad:5.2f} | S201 {qhall:5.2f} L/min", flush=True)
link.close()
print("csv", path, flush=True)
