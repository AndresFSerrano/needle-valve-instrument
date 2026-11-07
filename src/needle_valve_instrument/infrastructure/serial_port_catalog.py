from serial.tools import list_ports

from needle_valve_instrument.application.ports import PortCatalog, PortInfo

BOARD_VENDOR_IDS = {0x2341, 0x2A03, 0x1A86, 0x0403, 0x10C4}


class SerialPortCatalog(PortCatalog):
    def available_ports(self):
        return [self._port_info(port) for port in list_ports.comports()]

    def _port_info(self, port):
        description = port.description or port.device
        is_board = port.vid in BOARD_VENDOR_IDS or "arduino" in description.lower()
        return PortInfo(port.device, description, is_board)
