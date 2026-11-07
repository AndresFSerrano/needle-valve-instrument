from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from needle_valve_instrument.application.ports import LinkState
from needle_valve_instrument.domain.settings import SIMULATOR_PORT
from needle_valve_instrument.ui.panels.analysis_plots import CalibrationPlot, ComparisonPlot, ValveCurvePlot
from needle_valve_instrument.ui.panels.control_panel import ControlPanel
from needle_valve_instrument.ui.panels.live_charts import LiveCharts
from needle_valve_instrument.ui.panels.metrics_strip import MetricsStrip
from needle_valve_instrument.ui.panels.motor_panel import MotorPanel
from needle_valve_instrument.ui.panels.runs_panel import RunsPanel
from needle_valve_instrument.ui.panels.settings_panel import SettingsPanel
from needle_valve_instrument.ui.panels.wiring_panel import WiringPanel

APPLICATION_TITLE = "Instrumento de flujo"
MESSAGE_TIMEOUT_MS = 6000
LEFT_COLUMN_WIDTH = 320
CENTER_COLUMN_SHARE = 700
RIGHT_COLUMN_SHARE = 860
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
        self.motor_panel = MotorPanel(controller)
        self.control_panel = ControlPanel(controller)
        self.live_charts = LiveCharts(controller)
        self.calibration_plot = CalibrationPlot(controller)
        self.comparison_plot = ComparisonPlot(controller)
        self.valve_plot = ValveCurvePlot(controller)
        self.runs_panel = RunsPanel(controller)
        self.wiring_panel = WiringPanel(controller)
        self.settings_panel = SettingsPanel(controller)
        self.settings_panel.setVisible(False)
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())
        body = QHBoxLayout()
        body.setContentsMargins(10, 10, 10, 10)
        body.setSpacing(10)
        body.addLayout(self._build_workspace(), 1)
        body.addWidget(self.settings_panel)
        root.addLayout(body, 1)
        self.setCentralWidget(central)
        self.message_timer = QTimer(self)
        self.message_timer.setSingleShot(True)
        self.message_timer.timeout.connect(self._clear_message)
        self.wiring_panel.enlarge_toggled.connect(self._enlarge_wiring)
        controller.state_changed.connect(self.show_state)
        controller.settings_changed.connect(self._settings_changed)
        controller.recording_changed.connect(self._recording_changed)
        controller.firmware_busy.connect(self._firmware_busy)
        controller.message.connect(self.show_message)
        self.show_state(controller.state)

    def _build_header(self):
        header = QFrame()
        header.setObjectName("header")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(14, 8, 14, 8)
        title = QLabel(APPLICATION_TITLE)
        title.setObjectName("appTitle")
        self.status = QLabel("")
        self.status.setObjectName("muted")
        self.message_label = QLabel("")
        self.message_label.setObjectName("muted")
        self.settings_button = QPushButton("Configuración")
        self.settings_button.setCheckable(True)
        self.settings_button.toggled.connect(self.settings_panel.setVisible)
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
        layout.addStretch(1)
        layout.addWidget(self.message_label)
        layout.addWidget(self.settings_button)
        layout.addWidget(self.firmware_button)
        layout.addWidget(self.record_button)
        layout.addWidget(self.connect_button)
        return header

    def _build_workspace(self):
        workspace = QVBoxLayout()
        workspace.setSpacing(10)
        workspace.addWidget(self.metrics)
        columns = QHBoxLayout()
        columns.setSpacing(10)
        columns.addWidget(self._build_left_column())
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.center_column = self._build_center_column()
        self.main_splitter.addWidget(self.center_column)
        self.main_splitter.addWidget(self._build_right_column())
        self.main_splitter.setStretchFactor(0, 1)
        self.main_splitter.setStretchFactor(1, 1)
        self.main_splitter.setSizes([CENTER_COLUMN_SHARE, RIGHT_COLUMN_SHARE])
        columns.addWidget(self.main_splitter, 1)
        workspace.addLayout(columns, 1)
        return workspace

    def _build_left_column(self):
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(self.motor_panel)
        layout.addWidget(self.control_panel)
        layout.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFixedWidth(LEFT_COLUMN_WIDTH)
        scroll.setWidget(content)
        return scroll

    def _build_center_column(self):
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(self.live_charts)
        analysis = QSplitter(Qt.Orientation.Horizontal)
        analysis.addWidget(self.calibration_plot)
        analysis.addWidget(self.comparison_plot)
        analysis.addWidget(self.valve_plot)
        splitter.addWidget(analysis)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        return splitter

    def _build_right_column(self):
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(self.wiring_panel)
        splitter.addWidget(self.runs_panel)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        self.right_column = splitter
        return splitter

    def show_state(self, state):
        text = STATE_TEXTS[state]
        if state is LinkState.READY:
            text = f"{text} · {self.controller.settings.board.port}"
        self.status.setText(text)
        self.connect_button.setText("Desconectar" if self.controller.is_connected else "Conectar")

    def show_message(self, text):
        self.message_label.setText(text)
        self.message_timer.start(MESSAGE_TIMEOUT_MS)

    def closeEvent(self, event):
        self.controller.shutdown()
        super().closeEvent(event)

    def _enlarge_wiring(self, active):
        self.center_column.setVisible(not active)
        self.runs_panel.setVisible(not active)

    def _settings_changed(self, _settings):
        self.show_state(self.controller.state)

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
