from dataclasses import replace

from needle_valve_instrument.domain.settings import SIMULATOR_PORT


def available_ports(catalog):
    return catalog.available_ports()


def resolve_port(catalog, settings):
    if settings.board.port == SIMULATOR_PORT:
        return settings
    ports = catalog.available_ports()
    if any(port.device == settings.board.port for port in ports):
        return settings
    boards = [port for port in ports if port.is_board]
    if boards:
        return replace(settings, board=replace(settings.board, port=boards[0].device))
    return settings


def connect_instrument(link_provider, catalog, settings):
    resolved = resolve_port(catalog, settings)
    link = link_provider.link_for(resolved)
    link.open(resolved)
    return link, resolved


def disconnect_instrument(link):
    link.close()
