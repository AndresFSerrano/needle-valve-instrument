import csv
import sys
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QTimer

from needle_valve_instrument.domain.flow_control import ControlMode
from needle_valve_instrument.domain.settings import FlowChannel
from needle_valve_instrument.main import build_controller

HOLD_S = 120
SETTLE_CLOSED_S = 15
RUNS = (
    ("paletas", FlowChannel.PADDLE, (21.0, 19.0, 17.5, 20.0)),
    ("yf-s401", FlowChannel.REFERENCE, (18.0, 14.0, 10.0, 16.0)),
)
OUT = Path(__file__).parent
app = QCoreApplication(sys.argv)
controller = build_controller()
positions = controller.settings.valve.positions
stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
path = OUT / f"control_busqueda_{stamp}.csv"
handle = path.open("w", newline="", encoding="utf-8")
writer = csv.writer(handle)
writer.writerow(["t_s", "corrida", "sensor_control", "q_deseado_l_min", "q_s401_l_min", "q_paletas_l_min", "apertura_pct", "apertura_pedida_pct", "motor_pasos", "encoder_cuentas", "moviendo"])
state = {"run": "", "channel": "", "setpoint": None, "t0": time.monotonic(), "last": 0.0}


def percent(position):
    return "" if position is None else f"{100 * position / positions:.2f}"


def flow(value):
    return "" if value is None else f"{value * 0.06:.3f}"


def log(update):
    now = time.monotonic() - state["t0"]
    if now - state["last"] < 0.1:
        return
    state["last"] = now
    readings = controller.live_readings(update)
    sample = update.sample
    writer.writerow([
        f"{now:.2f}", state["run"], state["channel"],
        "" if state["setpoint"] is None else state["setpoint"],
        flow(readings.reference_ml_s), flow(readings.paddle_ml_s),
        percent(sample.valve_position), percent(controller.session.requested_position),
        sample.motor_steps, sample.encoder_counts, int(sample.valve_moving),
    ])


controller.updated.connect(log)
steps = []


def at(delay, action):
    steps.append((delay, action))


def start_run(name, channel):
    def action():
        controller.set_mode(ControlMode.MANUAL)
        state.update(run=name, channel=channel.value, setpoint=None)
        controller.set_position(0)
        print(f"{name}: válvula a 0 %", flush=True)
    return action


def apply(channel, setpoint):
    def action():
        controller.set_mode(ControlMode.AUTOMATIC)
        state["setpoint"] = setpoint
        controller.set_flow_target(setpoint / 0.06, channel)
        print(f"  Q* = {setpoint} L/min con {channel.value}", flush=True)
    return action


def finish():
    controller.set_mode(ControlMode.MANUAL)
    controller.set_position(0)
    QTimer.singleShot(8000, close)


def close():
    controller.disconnect_board()
    handle.close()
    print("csv", path, flush=True)
    app.quit()


controller.connect_board()
clock = 5
for name, channel, setpoints in RUNS:
    at(clock, start_run(name, channel))
    clock += SETTLE_CLOSED_S
    for setpoint in setpoints:
        at(clock, apply(channel, setpoint))
        clock += HOLD_S
at(clock, finish)
for delay, action in steps:
    QTimer.singleShot(int(delay * 1000), action)
sys.exit(app.exec())
