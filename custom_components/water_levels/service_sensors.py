"""How the service's measurements are named here, and what is worked out from a day of them."""

from __future__ import annotations

from datetime import tzinfo

from .api import Reading
from .const import SOURCE_ECCC, SOURCE_FR, SOURCE_OPW, SOURCE_US, WATER_LEVEL

# The service's name of each measurement, by our sensor key
SERVICE_SENSORS = {
    WATER_LEVEL: "level",
    "discharge": "flow",
    "water_temperature": "waterTemperature",
    "air_temperature": "airTemperature",
    "rainfall": "rainfall",
    "water_speed": "waterSpeed",
    "wind_speed": "windSpeed",
    "wind_bearing": "windDirection",
    "stored_volume": "storedVolume",
    "oxygen": "dissolvedOxygen",
    "ph": "acidity",
    "conductivity": "conductivity",
    "turbidity": "turbidity",
    "downstream_water_level": "levelBelowWeir",
    "OD": "levelAboveDatum",
    "0015": "salinity",
    "0003": "gaugeBattery",
    "0011": "backupLevel",
    "0012": "backupTemperature",
    "0013": "backupBattery",
    "0014": "signalStrength",
}
# Where a source's sensors are named differently. The OPW's stations keep the sensor codes they
# always had, and the USGS calls the water's temperature only a temperature.
NAMED_DIFFERENTLY = {
    SOURCE_OPW: {"0002": "waterTemperature"},
    SOURCE_US: {"water_temperature": "temperature"},
}
# Some German gauges give the conductivity in mS/cm, which our sensor shows in µS/cm
IN_MILLISIEMENS = "conductivityInMillisiemens"
MICROSIEMENS_IN_A_MILLISIEMENS = 1000
# Measurements the service knows that a source's list of stations can't promise: they are found
# by asking the station itself
MAY_MEASURE = {
    SOURCE_FR: ("flow",),
    SOURCE_ECCC: ("flow",),
    SOURCE_US: ("flow", "temperature", "airTemperature"),
}


def sensor_key(source: str, measurement: str) -> str | None:
    """Our sensor key for a measurement of the service, or None where there is no such sensor."""
    if measurement == IN_MILLISIEMENS:
        return "conductivity"
    for key, name in NAMED_DIFFERENTLY.get(source, {}).items():
        if name == measurement:
            return key
    return next((key for key, name in SERVICE_SENSORS.items() if name == measurement), None)


def in_our_unit(measurement: str, readings: list[Reading]) -> list[Reading]:
    """The readings in the unit of our sensor."""
    if measurement != IN_MILLISIEMENS:
        return readings
    return [Reading(r.time, r.value * MICROSIEMENS_IN_A_MILLISIEMENS) for r in readings]


def day_so_far(readings: list[Reading], zone: tzinfo) -> dict[str, float]:
    """The lowest, mean and highest level since midnight at the gauge, or {} with none yet."""
    if not readings:
        return {}
    today = readings[-1].time.astimezone(zone).date()
    levels = [r.value for r in readings if r.time.astimezone(zone).date() == today]
    return {
        "min": round(min(levels), 3),
        "mean": round(sum(levels) / len(levels), 3),
        "max": round(max(levels), 3),
    }
