from math import floor, isfinite, log10

from needle_valve_instrument.domain.sample import HomingState
from needle_valve_instrument.domain.settings import FlowChannel, Fluid, RunPurpose
from needle_valve_instrument.domain.units import TimeUnit, VolumeUnit
from needle_valve_instrument.domain.valve import opening_percent

CHANNEL_NAMES = {FlowChannel.REFERENCE: "YF-S401", FlowChannel.PADDLE: "Paletas"}
FLUID_NAMES = {Fluid.LIQUID: "Líquido", Fluid.GAS: "Gas"}
PURPOSE_NAMES = {RunPurpose.CALIBRATION: "Calibración", RunPurpose.TEST: "Prueba"}
VOLUME_UNIT_NAMES = {
    VolumeUnit.MILLILITER: "mL",
    VolumeUnit.LITER: "L",
    VolumeUnit.CUBIC_CENTIMETER: "cm³",
    VolumeUnit.CUBIC_METER: "m³",
    VolumeUnit.CUBIC_INCH: "in³",
    VolumeUnit.CUBIC_FOOT: "ft³",
    VolumeUnit.US_GALLON: "gal",
    VolumeUnit.US_FLUID_OUNCE: "fl oz",
}
TIME_UNIT_NAMES = {TimeUnit.SECOND: "s", TimeUnit.MINUTE: "min", TimeUnit.HOUR: "h"}
SIGNIFICANT_FIGURES = 3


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


def significant(value):
    if not value or not isfinite(value):
        return decimal(value, 2)
    digits = SIGNIFICANT_FIGURES - 1 - floor(log10(abs(value)))
    return decimal(value, max(0, min(6, digits)))


def volume_unit_name(units):
    return VOLUME_UNIT_NAMES[units.volume]


def flow_unit_name(units):
    return f"{VOLUME_UNIT_NAMES[units.volume]}/{TIME_UNIT_NAMES[units.time]}"


def flow_text(rate_hz, calibration, units):
    if calibration is None or calibration.pulses_per_ml <= 0:
        return decimal(rate_hz, 1), "pulsos/s"
    return significant(units.flow_from_ml_s(rate_hz / calibration.pulses_per_ml)), flow_unit_name(units)


def opening_text(position, valve, homing=None):
    if homing is HomingState.SEARCHING:
        return "—"
    if homing is HomingState.FAILED:
        return "Sin cero"
    return f"{decimal(max(0.0, opening_percent(position, valve)), 0)} %"


def start_opening_text(position, valve):
    return f"Al iniciar: {decimal(opening_percent(position, valve), 0)} %"
