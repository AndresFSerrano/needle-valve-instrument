import logging
import os
import shutil
import subprocess
from pathlib import Path

from needle_valve_instrument.application.ports import FirmwareInstaller
from needle_valve_instrument.domain.exceptions import FirmwareInstallError

LOGGER = logging.getLogger(__name__)
SKETCH_DIRECTORY = Path(__file__).resolve().parents[3] / "firmware" / "instrument"
TIMEOUT_S = 300
EXECUTABLES = ("arduino-cli", "arduino-cli.exe")


def _candidate_paths():
    home = Path.home()
    local = Path(os.environ.get("LOCALAPPDATA", home))
    folders = (local / "Programs" / "arduino-cli", home / ".local" / "bin", home / "bin", Path("/opt/homebrew/bin"))
    return [folder / name for folder in folders for name in EXECUTABLES]


def locate_arduino_cli(configured_path):
    if configured_path and Path(configured_path).is_file():
        return configured_path
    on_path = shutil.which("arduino-cli")
    if on_path:
        return on_path
    for candidate in _candidate_paths():
        if candidate.is_file():
            return str(candidate)
    return None


class ArduinoCliInstaller(FirmwareInstaller):
    def install(self, settings):
        executable = locate_arduino_cli(settings.storage.arduino_cli_path)
        if executable is None:
            raise FirmwareInstallError("No se encontró arduino-cli")
        fqbn = settings.board.fqbn
        platform = ":".join(fqbn.split(":")[:2])
        self._run(executable, "core", "install", platform)
        self._run(executable, "compile", "--fqbn", fqbn, "--upload", "-p", settings.board.port, str(SKETCH_DIRECTORY))

    def _run(self, executable, *arguments):
        try:
            result = subprocess.run(
                [executable, *arguments],
                capture_output=True,
                text=True,
                timeout=TIMEOUT_S,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            LOGGER.error("arduino-cli could not run: %s", error)
            raise FirmwareInstallError("No se pudo cargar el programa en la placa") from error
        if result.returncode != 0:
            LOGGER.error("arduino-cli failed: %s", result.stderr)
            raise FirmwareInstallError("No se pudo cargar el programa en la placa")
