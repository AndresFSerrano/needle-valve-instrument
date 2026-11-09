from dataclasses import dataclass
from enum import Enum


class VolumeUnit(Enum):
    MILLILITER = "ml"
    LITER = "l"
    CUBIC_CENTIMETER = "cm3"
    CUBIC_METER = "m3"
    CUBIC_INCH = "in3"
    CUBIC_FOOT = "ft3"
    US_GALLON = "gal"
    US_FLUID_OUNCE = "fl_oz"


class TimeUnit(Enum):
    SECOND = "s"
    MINUTE = "min"
    HOUR = "h"


MILLILITERS_PER_UNIT = {
    VolumeUnit.MILLILITER: 1.0,
    VolumeUnit.LITER: 1000.0,
    VolumeUnit.CUBIC_CENTIMETER: 1.0,
    VolumeUnit.CUBIC_METER: 1e6,
    VolumeUnit.CUBIC_INCH: 16.387064,
    VolumeUnit.CUBIC_FOOT: 28316.846592,
    VolumeUnit.US_GALLON: 3785.411784,
    VolumeUnit.US_FLUID_OUNCE: 29.5735295625,
}
SECONDS_PER_UNIT = {TimeUnit.SECOND: 1.0, TimeUnit.MINUTE: 60.0, TimeUnit.HOUR: 3600.0}


@dataclass(frozen=True)
class UnitSettings:
    volume: VolumeUnit = VolumeUnit.MILLILITER
    time: TimeUnit = TimeUnit.SECOND

    def volume_from_ml(self, milliliters):
        return milliliters / MILLILITERS_PER_UNIT[self.volume]

    def volume_to_ml(self, value):
        return value * MILLILITERS_PER_UNIT[self.volume]

    def flow_from_ml_s(self, milliliters_per_second):
        return milliliters_per_second * SECONDS_PER_UNIT[self.time] / MILLILITERS_PER_UNIT[self.volume]

    def flow_to_ml_s(self, value):
        return value * MILLILITERS_PER_UNIT[self.volume] / SECONDS_PER_UNIT[self.time]

    def pulses_per_volume(self, pulses_per_ml):
        return pulses_per_ml * MILLILITERS_PER_UNIT[self.volume]

    def coefficient_from_ml(self, coefficient, power):
        return coefficient * MILLILITERS_PER_UNIT[self.volume] ** power
