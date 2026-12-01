from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum


class LinkState(Enum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    READY = "ready"
    NO_RESPONSE = "no_response"
    LOST = "lost"


@dataclass(frozen=True)
class PortInfo:
    device: str
    description: str
    is_board: bool


class InstrumentLink(ABC):
    @property
    @abstractmethod
    def state(self):
        raise NotImplementedError

    @property
    @abstractmethod
    def supports_valve_motion(self):
        raise NotImplementedError

    @abstractmethod
    def open(self, settings):
        raise NotImplementedError

    @abstractmethod
    def close(self):
        raise NotImplementedError

    @abstractmethod
    def poll(self):
        raise NotImplementedError

    @abstractmethod
    def reset_counters(self):
        raise NotImplementedError

    @abstractmethod
    def move_valve(self, position):
        raise NotImplementedError

    @abstractmethod
    def jog_motor(self, steps):
        raise NotImplementedError

    @abstractmethod
    def set_step_interval(self, interval_us):
        raise NotImplementedError

    @abstractmethod
    def stop_valve(self):
        raise NotImplementedError

    @abstractmethod
    def zero_valve(self):
        raise NotImplementedError

    @abstractmethod
    def home_valve(self):
        raise NotImplementedError

    @abstractmethod
    def update_calibration(self, settings):
        raise NotImplementedError


class LinkProvider(ABC):
    @abstractmethod
    def link_for(self, settings):
        raise NotImplementedError


class PortCatalog(ABC):
    @abstractmethod
    def available_ports(self):
        raise NotImplementedError


class SettingsStore(ABC):
    @abstractmethod
    def load(self):
        raise NotImplementedError

    @abstractmethod
    def save(self, settings):
        raise NotImplementedError


class SessionRecorder(ABC):
    @property
    @abstractmethod
    def is_recording(self):
        raise NotImplementedError

    @abstractmethod
    def start(self, directory, settings):
        raise NotImplementedError

    @abstractmethod
    def stop(self):
        raise NotImplementedError

    @abstractmethod
    def record_sample(self, update):
        raise NotImplementedError

    @abstractmethod
    def record_runs(self, runs):
        raise NotImplementedError

    @abstractmethod
    def export_table(self, path, headers, rows, delimiter):
        raise NotImplementedError


class FirmwareInstaller(ABC):
    @abstractmethod
    def install(self, settings):
        raise NotImplementedError


class PressureSensor(ABC):
    @abstractmethod
    def read_pressure_hpa(self):
        raise NotImplementedError
