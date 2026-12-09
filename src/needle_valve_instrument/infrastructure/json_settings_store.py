import json
from dataclasses import asdict, fields
from enum import Enum
from pathlib import Path

from platformdirs import user_config_path

from needle_valve_instrument.application.ports import SettingsStore
from needle_valve_instrument.domain.calibration_model import CalibrationModel
from needle_valve_instrument.domain.settings import (
    ActuatorKind,
    BlowerSettings,
    BoardSettings,
    CalibrationRun,
    CalibrationSettings,
    ChannelCalibration,
    ChartSettings,
    ControlMethod,
    ControlSettings,
    EncoderKind,
    EncoderSettings,
    FlowChannel,
    Fluid,
    FluidCalibrations,
    FrontPanelSettings,
    HomeSwitchSettings,
    InstrumentSettings,
    MeasurementSettings,
    MotorSettings,
    PinSettings,
    RunPurpose,
    StorageSettings,
    ValveSettings,
)
from needle_valve_instrument.domain.units import TimeUnit, UnitSettings, VolumeUnit

APPLICATION_NAME = "needle-valve-instrument"
SHARED_FILE_NAME = "instrument.json"
MACHINE_KEYS = {
    "board": ("port",),
    "storage": ("arduino_cli_path",),
    "measurement": ("fluid",),
    "units": ("volume", "time"),
    "chart": ("y_fixed", "y_min", "y_max"),
}


def default_settings_path():
    return user_config_path(APPLICATION_NAME, appauthor=False) / "settings.json"


def default_shared_path():
    root = Path(__file__).resolve().parents[3]
    base = root if (root / "pyproject.toml").exists() else Path.cwd()
    return base / "config" / SHARED_FILE_NAME


def split_settings(data):
    shared = {section: dict(values) if isinstance(values, dict) else values for section, values in data.items()}
    machine = {}
    for section, names in MACHINE_KEYS.items():
        values = shared.get(section)
        if not isinstance(values, dict):
            continue
        for name in names:
            if name in values:
                machine.setdefault(section, {})[name] = values.pop(name)
        if not values:
            del shared[section]
    return shared, machine


def merge_settings(shared, machine):
    if not shared:
        return machine
    merged = {section: dict(values) if isinstance(values, dict) else values for section, values in shared.items()}
    for section, names in MACHINE_KEYS.items():
        stored = machine.get(section)
        if not isinstance(stored, dict):
            continue
        for name in names:
            if name in stored:
                merged.setdefault(section, {})[name] = stored[name]
    return merged


def _read(path):
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _plain(value):
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(item) for item in value]
    return value


def settings_to_dict(settings):
    return _plain(asdict(settings))


def _known(cls, data):
    names = {field.name for field in fields(cls)}
    return {key: value for key, value in data.items() if key in names}


def _channel_calibration(data):
    if not data or data.get("pulses_per_ml", 0) <= 0:
        return None
    values = _known(ChannelCalibration, data)
    values["runs"] = tuple(_calibration_run(run) for run in values.get("runs", ()))
    if "model" in values:
        values["model"] = _member(CalibrationModel, values["model"], CalibrationModel.PROPORTIONAL)
    for name in ("coefficients", "coefficient_uncertainties"):
        if name in values:
            values[name] = tuple(values[name])
    return ChannelCalibration(**values)


def _calibration_run(data):
    values = _known(CalibrationRun, data)
    if "purpose" in values:
        values["purpose"] = _member(RunPurpose, values["purpose"], RunPurpose.CALIBRATION)
    return CalibrationRun(**values)


def _calibration(data):
    return CalibrationSettings(
        paddle=_channel_calibration(data.get("paddle")),
        reference=_channel_calibration(data.get("reference")),
        hall=_channel_calibration(data.get("hall")),
    )


def _calibrations(data):
    if "calibrations" not in data:
        return FluidCalibrations(liquid=_calibration(data.get("calibration", {})))
    stored = data["calibrations"]
    return FluidCalibrations(
        liquid=_calibration(stored.get("liquid", {})),
        gas=_calibration(stored.get("gas", {})),
        liquid_with_hall=_calibration(stored.get("liquid_with_hall", {})),
        gas_with_hall=_calibration(stored.get("gas_with_hall", {})),
    )


def _motor(data):
    values = _known(MotorSettings, data)
    if "pins" in values:
        values["pins"] = tuple(values["pins"])
    return MotorSettings(**values)


def _member(kind, value, default):
    try:
        return kind(value)
    except ValueError:
        return default


def _valve(data):
    values = _known(ValveSettings, data)
    if "actuator" in values:
        values["actuator"] = _member(ActuatorKind, values["actuator"], ValveSettings().actuator)
    values["motor"] = _motor(values.get("motor", {}))
    return ValveSettings(**values)


def _encoder(data):
    values = _known(EncoderSettings, data)
    if "kind" in values:
        values["kind"] = _member(EncoderKind, values["kind"], EncoderSettings().kind)
    return EncoderSettings(**values)


def _measurement(data):
    values = _known(MeasurementSettings, data)
    if "run_channel" in values:
        values["run_channel"] = FlowChannel(values["run_channel"])
    if "fluid" in values:
        values["fluid"] = _member(Fluid, values["fluid"], MeasurementSettings().fluid)
    return MeasurementSettings(**values)


def _control(data):
    values = _known(ControlSettings, data)
    if "method" in values:
        values["method"] = _member(ControlMethod, values["method"], ControlSettings().method)
    return ControlSettings(**values)


def _units(data):
    defaults = UnitSettings()
    return UnitSettings(
        _member(VolumeUnit, data.get("volume", defaults.volume.value), defaults.volume),
        _member(TimeUnit, data.get("time", defaults.time.value), defaults.time),
    )


def settings_from_dict(data):
    return InstrumentSettings(
        board=BoardSettings(**_known(BoardSettings, data.get("board", {}))),
        pins=PinSettings(**_known(PinSettings, data.get("pins", {}))),
        valve=_valve(data.get("valve", {})),
        encoder=_encoder(data.get("encoder", {})),
        home_switch=HomeSwitchSettings(**_known(HomeSwitchSettings, data.get("home_switch", {}))),
        blower=BlowerSettings(**_known(BlowerSettings, data.get("blower", {}))),
        front_panel=FrontPanelSettings(**_known(FrontPanelSettings, data.get("front_panel", {}))),
        measurement=_measurement(data.get("measurement", {})),
        control=_control(data.get("control", {})),
        calibrations=_calibrations(data),
        storage=StorageSettings(**_known(StorageSettings, data.get("storage", {}))),
        units=_units(data.get("units", {})),
        chart=ChartSettings(**_known(ChartSettings, data.get("chart", {}))),
    )


class JsonSettingsStore(SettingsStore):
    def __init__(self, path=None, shared_path=None):
        self.path = Path(path) if path else default_settings_path()
        if shared_path:
            self.shared_path = Path(shared_path)
        elif path:
            self.shared_path = self.path.with_name(SHARED_FILE_NAME)
        else:
            self.shared_path = default_shared_path()

    def load(self):
        data = merge_settings(_read(self.shared_path), _read(self.path))
        if not data:
            return InstrumentSettings()
        return settings_from_dict(data)

    def save(self, settings):
        shared, machine = split_settings(settings_to_dict(settings))
        _write(self.shared_path, shared)
        _write(self.path, machine)
