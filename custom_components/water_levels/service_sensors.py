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
    "second_water_temperature": "secondTemperature",
    "oxygen_saturation": "oxygenSaturation",
    "dissolved_gas": "dissolvedGas",
    "suspended_sediment": "suspendedSediment",
    "ammonium": "ammonium",
    "nitrate": "nitrate",
    "total_nitrogen": "totalNitrogen",
    "phosphorus": "phosphorus",
    "phosphate": "phosphate",
    "chloride": "chloride",
    "chlorophyll": "chlorophyll",
    "chlorophyll_fluorescence": "chlorophyllFluorescence",
    "phycocyanin": "phycocyanin",
    "phycocyanin_fluorescence": "phycocyaninFluorescence",
    "dissolved_organic_matter": "dissolvedOrganicMatter",
    "organic_matter": "organicMatter",
    "e_coli": "eColi",
    "water_density": "waterDensity",
    "flow_without_tide": "flowWithoutTide",
    "gate_opening": "gateOpening",
    "ice_thickness": "iceThickness",
    "snow_depth": "snowDepth",
    "soil_moisture": "soilMoisture",
    "soil_temperature": "soilTemperature",
    "leaf_wetness": "leafWetness",
    "snow_water_equivalent": "snowWaterEquivalent",
    "spring_flow": "springFlow",
    "groundwater_level": "groundwaterLevel",
    "clearance_height": "clearanceHeight",
    "significant_wave_height": "significantWaveHeight",
    "max_wave_height": "maximumWaveHeight",
    "wave_period": "wavePeriod",
    "wave_direction": "waveDirection",
    "swell_height": "swellHeight",
    "swell_direction": "swellDirection",
    "water_direction": "waterDirection",
    "visibility": "visibility",
    "humidity": "humidity",
    "air_pressure": "airPressure",
    "wind_gust": "windGust",
    "solar_radiation": "solarRadiation",
    "rain_intensity": "rainIntensity",
    "gauge_temperature": "gaugeTemperature",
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
