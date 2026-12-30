"""Places that measure no river, lake or sea: rain gauges, boreholes, springs and weather stations.

They are found like any other station, but a person looks for a river first, so a search lists them
last and says what they measure.
"""

from __future__ import annotations

from collections.abc import Collection

GROUNDWATER = "groundwaterLevel"
# Water from below the ground: a borehole, or a spring
OF_THE_GROUND = (GROUNDWATER, "springFlow")
# What a place measures of a river, a lake or the sea. One of these makes it more than a borehole
OF_OPEN_WATER = frozenset(
    {
        "level",
        "flow",
        "levelBelowWeir",
        "levelAboveDatum",
        "waterSpeed",
        "storedVolume",
        "flowWithoutTide",
        "gateOpening",
        "iceThickness",
        "significantWaveHeight",
        "maximumWaveHeight",
    }
)
# What is measured anywhere, by a river or far from one
OF_THE_WEATHER = (
    "rainfall",
    "rainIntensity",
    "snowDepth",
    "soilMoisture",
    "soilTemperature",
    "leafWetness",
    "snowWaterEquivalent",
    "airTemperature",
    "humidity",
    "airPressure",
    "windSpeed",
    "windGust",
    "windDirection",
    "solarRadiation",
    "visibility",
)
# Of the gauge itself, which says nothing of what it is for
OF_THE_GAUGE = frozenset(
    {"gaugeBattery", "gaugeTemperature", "signalStrength", "backupBattery", "backupTemperature"}
)

RIVER_GAUGE = "River gauge station"


def device_model(measurements: Collection[str]) -> str:
    """What a station is, as its device says it. Home Assistant can't translate a model."""
    measured = measured_away_from_water(measurements)
    if measured is None:
        return RIVER_GAUGE
    if measured in OF_THE_GROUND:
        return "Groundwater station"
    others = set(measurements) - OF_THE_GAUGE - {"rainfall", "rainIntensity"}
    return "Weather station" if others else "Rain gauge"


def measured_away_from_water(measurements: Collection[str]) -> str | None:
    """What a place away from the water is there for, or None for a gauge in the water."""
    if OF_OPEN_WATER.intersection(measurements):
        return None
    if below := next((name for name in OF_THE_GROUND if name in measurements), None):
        return below
    if set(measurements) - OF_THE_GAUGE - set(OF_THE_WEATHER):
        return None
    return next((name for name in OF_THE_WEATHER if name in measurements), None)
