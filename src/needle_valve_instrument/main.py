import sys

from PySide6.QtWidgets import QApplication

from needle_valve_instrument.infrastructure.arduino_cli_installer import ArduinoCliInstaller
from needle_valve_instrument.infrastructure.csv_session_recorder import CsvSessionRecorder
from needle_valve_instrument.infrastructure.json_settings_store import JsonSettingsStore
from needle_valve_instrument.infrastructure.link_provider import DefaultLinkProvider
from needle_valve_instrument.infrastructure.serial_port_catalog import SerialPortCatalog
from needle_valve_instrument.ui.instrument_controller import InstrumentController
from needle_valve_instrument.ui.main_window import MainWindow
from needle_valve_instrument.ui.theme import apply_theme


def build_controller():
    return InstrumentController(
        JsonSettingsStore(),
        SerialPortCatalog(),
        DefaultLinkProvider(),
        CsvSessionRecorder(),
        ArduinoCliInstaller(),
    )


def main():
    application = QApplication(sys.argv)
    apply_theme(application)
    window = MainWindow(build_controller())
    window.showMaximized()
    sys.exit(application.exec())


if __name__ == "__main__":
    main()
