from needle_valve_instrument.domain.settings import FlowChannel

CHANNEL_NAMES = {FlowChannel.REFERENCE: "YF-S401", FlowChannel.PADDLE: "Paletas"}


def decimal(value, digits=2):
    return f"{value:.{digits}f}".replace(".", ",")


def parse_decimal(text):
    cleaned = text.strip().replace(",", ".")
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def flow_text(rate_hz, calibration):
    if calibration is None or calibration.pulses_per_ml <= 0:
        return decimal(rate_hz, 1), "pulsos/s"
    return decimal(rate_hz / calibration.pulses_per_ml, 2), "mL/s"
