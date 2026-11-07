import json
from dataclasses import asdict, fields
from enum import Enum
from pathlib import Path

from platformdirs import user_config_path

from needle_valve_instrument.application.ports import SettingsStore
from needle_valve_instrument.domain.settings import (
    ActuatorKind,
    BoardSettings,
    CalibrationSettings,
    ChannelCalibration,
    EncoderKind,
    EncoderSettings,
    FlowChannel,
    InstrumentSettings,
    MeasurementSettings,
    MotorSettings,
    PinSettings,
    StorageSettings,
    ValveSettings,
)

APPLICATION_NAME = "needle-valve-instrument"


def default_settings_path():
    return user_config_path(APPLICATION_NAME, appauthor=False) / "settings.json"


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
    return ChannelCalibration(**_known(ChannelCalibration, data)) if data else None


def _motor(data):
    values = _known(MotorSettings, data)
    if "pins" in values:
        values["pins"] = tuple(values["pins"])
    return MotorSettings(**values)


def _valve(data):
    values = _known(ValveSettings, data)
    if "actuator" in values:
        values["actuator"] = ActuatorKind(values["actuator"])
    values["motor"] = _motor(values.get("motor", {}))
    return ValveSettings(**values)


def _encoder(data):
    values = _known(EncoderSettings, data)
    if "kind" in values:
        values["kind"] = EncoderKind(values["kind"])
    return EncoderSettings(**values)


def _measurement(data):
    values = _known(MeasurementSettings, data)
    if "run_channel" in values:
        values["run_channel"] = FlowChannel(values["run_channel"])
    return MeasurementSettings(**values)


def settings_from_dict(data):
    calibration = data.get("calibration", {})
    return InstrumentSettings(
        board=BoardSettings(**_known(BoardSettings, data.get("board", {}))),
        pins=PinSettings(**_known(PinSettings, data.get("pins", {}))),
        valve=_valve(data.get("valve", {})),
        encoder=_encoder(data.get("encoder", {})),
        measurement=_measurement(data.get("measurement", {})),
        calibration=CalibrationSettings(
            paddle=_channel_calibration(calibration.get("paddle")),
            reference=_channel_calibration(calibration.get("reference")),
        ),
        storage=StorageSettings(**_known(StorageSettings, data.get("storage", {}))),
    )


class JsonSettingsStore(SettingsStore):
    def __init__(self, path=None):
        self.path = Path(path) if path else default_settings_path()

    def load(self):
        if not self.path.exists():
            return InstrumentSettings()
        return settings_from_dict(json.loads(self.path.read_text(encoding="utf-8")))

    def save(self, settings):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(settings_to_dict(settings), indent=2), encoding="utf-8")
