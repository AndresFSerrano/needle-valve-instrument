from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from needle_valve_instrument.application.ports import LinkState
from needle_valve_instrument.domain.settings import SIMULATOR_PORT, has_valve
from needle_valve_instrument.ui.panels.analysis_plots import ComparisonPlot, ValveCurvePlot
from needle_valve_instrument.ui.panels.calibration_plot import CalibrationPlot
from needle_valve_instrument.ui.panels.fluid_selector import FluidSelector
from needle_valve_instrument.ui.panels.live_charts import LiveCharts
from needle_valve_instrument.ui.panels.metrics_strip import MetricsStrip
from needle_valve_instrument.ui.panels.mode_panel import ModePanel
from needle_valve_instrument.ui.panels.motor_panel import MotorPanel
from needle_valve_instrument.ui.panels.runs_panel import RunsPanel
from needle_valve_instrument.ui.panels.settings_panel import SettingsPanel
from needle_valve_instrument.ui.panels.wiring_panel import WiringPanel

APPLICATION_TITLE = "Instrumento de flujo"
MESSAGE_TIMEOUT_MS = 6000
LEFT_COLUMN_WIDTH = 320
LIVE_CHARTS_SHARE = 900
RUNS_SHARE = 640
MEASUREMENT_TAB = "Medición"
CALIBRATION_TAB = "Calibración"
SETTINGS_TAB = "Configuración"
STATE_TEXTS = {
    LinkState.DISCONNECTED: "Sin conexión",
    LinkState.CONNECTING: "Conectando…",
    LinkState.READY: "Conectado",
    LinkState.NO_RESPONSE: "La placa no responde",
    LinkState.LOST: "Se perdió la conexión",
}


class MainWindow(QMainWindow):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.setWindowTitle(APPLICATION_TITLE)
        self.resize(1500, 900)
        self.metrics = MetricsStrip(controller)
        self.mode_panel = ModePanel(controller)
        self.motor_panel = MotorPanel(controller)
        self.live_charts = LiveCharts(controller)
        self.calibration_plot = CalibrationPlot(controller)
        self.comparison_plot = ComparisonPlot(controller)
        self.valve_plot = ValveCurvePlot(controller)
        self.runs_panel = RunsPanel(controller)
        self.calibration_runs_panel = RunsPanel(controller, calibration_view=True)
        self.calibration_plot.run_selected.connect(self.calibration_runs_panel.select_run)
        self.calibration_runs_panel.run_selected.connect(self.calibration_plot.highlight_run)
        self.wiring_panel = WiringPanel(controller)
        self.settings_panel = SettingsPanel(controller)
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())
        root.addLayout(self._build_workspace(), 1)
        self.setCentralWidget(central)
        self.message_timer = QTimer(self)
        self.message_timer.setSingleShot(True)
        self.message_timer.timeout.connect(self._clear_message)
        controller.state_changed.connect(self.show_state)
        controller.settings_changed.connect(self._settings_changed)
        controller.recording_changed.connect(self._recording_changed)
        controller.firmware_busy.connect(self._firmware_busy)
        controller.message.connect(self.show_message)
        self.show_state(controller.state)
        self.show_parts(controller.settings)

    def _build_header(self):
        header = QFrame()
        header.setObjectName("header")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(14, 8, 14, 8)
        title = QLabel(APPLICATION_TITLE)
        title.setObjectName("appTitle")
        self.status = QLabel("")
        self.status.setObjectName("muted")
        self.simulated_badge = QLabel("Simulado")
        self.simulated_badge.setObjectName("simulatedBadge")
        self.simulated_badge.setVisible(False)
        self.fluid_selector = FluidSelector(self.controller)
        self.message_label = QLabel("")
        self.message_label.setObjectName("muted")
        self.firmware_button = QPushButton("Cargar programa")
        self.firmware_button.clicked.connect(self._load_firmware)
        self.record_button = QPushButton("Tomar datos")
        self.record_button.setCheckable(True)
        self.record_button.clicked.connect(self.controller.toggle_recording)
        self.connect_button = QPushButton("Conectar")
        self.connect_button.setObjectName("primary")
        self.connect_button.clicked.connect(self.controller.toggle_connection)
        layout.addWidget(title)
        layout.addSpacing(14)
        layout.addWidget(self.status)
        layout.addSpacing(8)
        layout.addWidget(self.simulated_badge)
        layout.addSpacing(14)
        layout.addWidget(self.fluid_selector)
        layout.addStretch(1)
        layout.addWidget(self.message_label)
        layout.addWidget(self.firmware_button)
        layout.addWidget(self.record_button)
        layout.addWidget(self.connect_button)
        return header

    def _build_workspace(self):
        workspace = QVBoxLayout()
        workspace.setContentsMargins(10, 10, 10, 10)
        workspace.setSpacing(10)
        workspace.addWidget(self.metrics)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_measurement_tab(), MEASUREMENT_TAB)
        self.tabs.addTab(self._build_calibration_tab(), CALIBRATION_TAB)
        self.tabs.addTab(self._build_settings_tab(), SETTINGS_TAB)
        workspace.addWidget(self.tabs, 1)
        return workspace

    def _build_measurement_tab(self):
        tab = QWidget()
        layout = QHBoxLayout(tab)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(self._build_controls_column())
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.live_charts)
        splitter.addWidget(self.runs_panel)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([LIVE_CHARTS_SHARE, RUNS_SHARE])
        layout.addWidget(splitter, 1)
        return tab

    def _build_controls_column(self):
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(self.mode_panel)
        layout.addWidget(self.motor_panel)
        layout.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFixedWidth(LEFT_COLUMN_WIDTH)
        scroll.setWidget(content)
        self.controls_column = scroll
        return scroll

    def _build_calibration_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 10, 0, 0)
        splitter = QSplitter(Qt.Orientation.Vertical)
        plots = QSplitter(Qt.Orientation.Horizontal)
        plots.addWidget(self.calibration_plot)
        plots.addWidget(self.comparison_plot)
        plots.addWidget(self.valve_plot)
        splitter.addWidget(plots)
        splitter.addWidget(self.calibration_runs_panel)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        layout.addWidget(splitter)
        return tab

    def _build_settings_tab(self):
        tab = QWidget()
        layout = QHBoxLayout(tab)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(self.wiring_panel, 1)
        layout.addWidget(self.settings_panel)
        return tab

    def show_state(self, state):
        text = STATE_TEXTS[state]
        if state is LinkState.READY:
            text = f"{text} · {self.controller.settings.board.port}"
        self.status.setText(text)
        self.simulated_badge.setVisible(self.controller.is_simulated)
        self.connect_button.setText("Desconectar" if self.controller.is_connected else "Conectar")

    def show_message(self, text):
        self.message_label.setText(text)
        self.message_timer.start(MESSAGE_TIMEOUT_MS)

    def closeEvent(self, event):
        self.controller.shutdown()
        super().closeEvent(event)

    def _settings_changed(self, settings):
        self.show_state(self.controller.state)
        self.show_parts(settings)

    def show_parts(self, settings):
        valve = has_valve(settings)
        self.controls_column.setVisible(valve)
        self.valve_plot.setVisible(valve)
        self.comparison_plot.setVisible(settings.pins.paddle_connected)

    def _recording_changed(self, recording):
        self.record_button.setChecked(recording)
        self.record_button.setText("Parar toma" if recording else "Tomar datos")

    def _firmware_busy(self, busy):
        self.firmware_button.setEnabled(not busy)
        self.connect_button.setEnabled(not busy)
        self.firmware_button.setText("Cargando…" if busy else "Cargar programa")

    def _load_firmware(self):
        if self.settings_panel.form_settings().board.port != SIMULATOR_PORT:
            self.controller.load_firmware(self.settings_panel.form_settings())

    def _clear_message(self):
        self.message_label.setText("")
