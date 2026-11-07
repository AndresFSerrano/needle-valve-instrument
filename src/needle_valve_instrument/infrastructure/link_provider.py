from needle_valve_instrument.application.ports import LinkProvider
from needle_valve_instrument.domain.settings import SIMULATOR_PORT
from needle_valve_instrument.infrastructure.serial_instrument_link import SerialInstrumentLink
from needle_valve_instrument.infrastructure.simulated_instrument_link import SimulatedInstrumentLink


class DefaultLinkProvider(LinkProvider):
    def link_for(self, settings):
        if settings.board.port == SIMULATOR_PORT:
            return SimulatedInstrumentLink()
        return SerialInstrumentLink()
