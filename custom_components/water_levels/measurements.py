"""A sensor for each measurement a station may send."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    DEGREE,
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfConductivity,
    UnitOfElectricPotential,
    UnitOfIrradiance,
    UnitOfLength,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
    UnitOfTime,
    UnitOfVolume,
    UnitOfVolumeFlowRate,
    UnitOfVolumetricFlux,
)

CUBIC_METERS_PER_SECOND = "m³/s"
LITRES_PER_SECOND = "L/s"


def _flow_device_class(unit: str) -> SensorDeviceClass | None:
    """None where Home Assistant doesn't know the unit of a flow yet, or it would reject it."""
    known = {each.value for each in UnitOfVolumeFlowRate}
    return SensorDeviceClass.VOLUME_FLOW_RATE if unit in known else None


# An average of directions goes round the compass: 350° and 10° make north and not south. Older
# Home Assistant releases can't work that out, and then keep no statistics rather than wrong ones
_ANGLE_STATE_CLASS: SensorStateClass | None = getattr(SensorStateClass, "MEASUREMENT_ANGLE", None)


# What an observer may see of the ice on a river. A new kind needs its words in strings.json
KINDS_OF_ICE = [
    "none",
    "frazil_ice",
    "drifting_ice",
    "bank_ice",
    "ice_cover",
    "ice_jam",
    "bank_ice_and_frazil_ice",
    "bank_ice_and_drifting_ice",
    "frazil_ice_and_drifting_ice",
    "frazil_ice_jam",
    "bay_ice",
    "water_on_ice",
    "floating_ice",
    "rotten_ice",
]


def _percent(key: str, *, enabled: bool = False) -> SensorEntityDescription:
    """A cover or share in per cent that a source reports now and then."""
    return SensorEntityDescription(
        key=key,
        translation_key=key,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_registry_enabled_default=enabled,
    )


def _rarely_wanted(key: str, unit: str, precision: int, **more: Any) -> SensorEntityDescription:
    """A measurement few gauges have and few people want, so it is disabled by default."""
    return SensorEntityDescription(
        key=key,
        translation_key=key,
        native_unit_of_measurement=unit,
        suggested_display_precision=precision,
        entity_registry_enabled_default=False,
        **{"state_class": SensorStateClass.MEASUREMENT, **more},
    )


def _direction(key: str) -> SensorEntityDescription:
    return _rarely_wanted(key, DEGREE, 0, state_class=_ANGLE_STATE_CLASS)


def _level(key: str, translation_key: str, *, enabled: bool = True) -> SensorEntityDescription:
    return SensorEntityDescription(
        key=key,
        translation_key=translation_key,
        native_unit_of_measurement=UnitOfLength.METERS,
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        entity_registry_enabled_default=enabled,
    )


MILLIGRAMS_PER_LITRE = "mg/L"
MICROGRAMS_PER_LITRE = "µg/L"
# A probe that shines on the water gives the strength of the glow, not an amount
RELATIVE_FLUORESCENCE = "RFU"
# Dissolved plant matter glows as strongly as this much quinine sulphate would
QUININE_SULPHATE_EQUIVALENT = "QSE"
# How much light each metre of water takes away
PER_METRE = "m⁻¹"
KILOGRAMS_PER_CUBIC_METRE = "kg/m³"
BACTERIA_IN_100_ML = "/100 mL"
# Swiss turbidity is measured by the light thrown back, which can't be turned into FNU
BACKSCATTER_UNITS = "BSTU"

# By the OPW sensor code or the summary key each reads
SENSOR_DESCRIPTIONS: dict[str, SensorEntityDescription] = {
    description.key: description
    for description in (
        _level("0001", "water_level"),
        _level("0011", "backup_water_level"),
        _level("OD", "water_level_od"),
        SensorEntityDescription(
            key="0002",
            translation_key="temperature",
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=SensorDeviceClass.TEMPERATURE,
            state_class=SensorStateClass.MEASUREMENT,
            # The gauge housing's temperature, not the water's
            entity_registry_enabled_default=False,
        ),
        SensorEntityDescription(
            key="0003",
            translation_key="battery_voltage",
            native_unit_of_measurement=UnitOfElectricPotential.VOLT,
            device_class=SensorDeviceClass.VOLTAGE,
            state_class=SensorStateClass.MEASUREMENT,
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
        ),
        SensorEntityDescription(
            key="0014",
            translation_key="signal_strength",
            native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
            device_class=SensorDeviceClass.SIGNAL_STRENGTH,
            state_class=SensorStateClass.MEASUREMENT,
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
        ),
        # Extra measurements some German and Polish gauges have. A gauge only gets the ones
        # it reports, and the rarely wanted ones are disabled by default
        SensorEntityDescription(
            key="water_temperature",
            translation_key="water_temperature",
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=SensorDeviceClass.TEMPERATURE,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
        ),
        SensorEntityDescription(
            key="air_temperature",
            translation_key="air_temperature",
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=SensorDeviceClass.TEMPERATURE,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
            entity_registry_enabled_default=False,
        ),
        SensorEntityDescription(
            key="oxygen",
            translation_key="oxygen",
            native_unit_of_measurement="mg/L",
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
        ),
        SensorEntityDescription(
            key="ph",
            translation_key="ph",
            device_class=SensorDeviceClass.PH,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
        ),
        SensorEntityDescription(
            key="water_speed",
            translation_key="water_speed",
            native_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
            device_class=SensorDeviceClass.SPEED,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=2,
            entity_registry_enabled_default=False,
        ),
        SensorEntityDescription(
            key="clearance_height",
            translation_key="clearance_height",
            native_unit_of_measurement=UnitOfLength.METERS,
            device_class=SensorDeviceClass.DISTANCE,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=2,
            entity_registry_enabled_default=False,
        ),
        _level("downstream_water_level", "downstream_water_level"),
        _level("groundwater_level", "groundwater_level", enabled=False),
        SensorEntityDescription(
            key="conductivity",
            translation_key="conductivity",
            native_unit_of_measurement=UnitOfConductivity.MICROSIEMENS_PER_CM,
            device_class=SensorDeviceClass.CONDUCTIVITY,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=0,
            entity_registry_enabled_default=False,
        ),
        SensorEntityDescription(
            key="turbidity",
            translation_key="turbidity",
            native_unit_of_measurement="FNU",
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
            entity_registry_enabled_default=False,
        ),
        SensorEntityDescription(
            key="wind_speed",
            translation_key="wind_speed",
            native_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
            device_class=SensorDeviceClass.WIND_SPEED,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
            entity_registry_enabled_default=False,
        ),
        SensorEntityDescription(
            key="wind_bearing",
            translation_key="wind_bearing",
            native_unit_of_measurement=DEGREE,
            device_class=SensorDeviceClass.WIND_DIRECTION,
            state_class=_ANGLE_STATE_CLASS,
            suggested_display_precision=0,
            entity_registry_enabled_default=False,
        ),
        SensorEntityDescription(
            key="humidity",
            translation_key="humidity",
            native_unit_of_measurement=PERCENTAGE,
            device_class=SensorDeviceClass.HUMIDITY,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=0,
            entity_registry_enabled_default=False,
        ),
        SensorEntityDescription(
            key="rainfall",
            translation_key="rainfall",
            native_unit_of_measurement="mm",
            device_class=SensorDeviceClass.PRECIPITATION,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
            entity_registry_enabled_default=False,
        ),
        SensorEntityDescription(
            key="visibility",
            translation_key="visibility",
            native_unit_of_measurement=UnitOfLength.METERS,
            device_class=SensorDeviceClass.DISTANCE,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=0,
            entity_registry_enabled_default=False,
        ),
        SensorEntityDescription(
            key="stored_volume",
            translation_key="stored_volume",
            native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
            device_class=SensorDeviceClass.VOLUME_STORAGE,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=0,
            entity_registry_enabled_default=False,
        ),
        _level("significant_wave_height", "significant_wave_height", enabled=False),
        _level("max_wave_height", "max_wave_height", enabled=False),
        SensorEntityDescription(
            key="wave_period",
            translation_key="wave_period",
            native_unit_of_measurement=UnitOfTime.SECONDS,
            device_class=SensorDeviceClass.DURATION,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
            entity_registry_enabled_default=False,
        ),
        _rarely_wanted("oxygen_saturation", PERCENTAGE, 0),
        _rarely_wanted("dissolved_gas", PERCENTAGE, 0),
        _rarely_wanted("suspended_sediment", MILLIGRAMS_PER_LITRE, 0),
        _rarely_wanted("ammonium", MILLIGRAMS_PER_LITRE, 2),
        _rarely_wanted("nitrate", MILLIGRAMS_PER_LITRE, 2),
        _rarely_wanted("total_nitrogen", MILLIGRAMS_PER_LITRE, 2),
        _rarely_wanted("phosphorus", MILLIGRAMS_PER_LITRE, 3),
        _rarely_wanted("phosphate", MILLIGRAMS_PER_LITRE, 3),
        _rarely_wanted("chloride", MILLIGRAMS_PER_LITRE, 0),
        _rarely_wanted("chlorophyll", MICROGRAMS_PER_LITRE, 1),
        _rarely_wanted("chlorophyll_fluorescence", RELATIVE_FLUORESCENCE, 2),
        _rarely_wanted("phycocyanin", MICROGRAMS_PER_LITRE, 1),
        _rarely_wanted("phycocyanin_fluorescence", RELATIVE_FLUORESCENCE, 2),
        _rarely_wanted("dissolved_organic_matter", QUININE_SULPHATE_EQUIVALENT, 1),
        _rarely_wanted("organic_matter", PER_METRE, 1),
        _rarely_wanted("e_coli", BACTERIA_IN_100_ML, 0),
        _rarely_wanted("water_density", KILOGRAMS_PER_CUBIC_METRE, 1),
        _rarely_wanted("backscatter_turbidity", BACKSCATTER_UNITS, 1),
        _rarely_wanted(
            "second_water_temperature",
            UnitOfTemperature.CELSIUS,
            1,
            device_class=SensorDeviceClass.TEMPERATURE,
        ),
        _rarely_wanted(
            "gauge_temperature",
            UnitOfTemperature.CELSIUS,
            1,
            device_class=SensorDeviceClass.TEMPERATURE,
            entity_category=EntityCategory.DIAGNOSTIC,
        ),
        _rarely_wanted(
            "flow_without_tide",
            CUBIC_METERS_PER_SECOND,
            2,
            device_class=_flow_device_class(CUBIC_METERS_PER_SECOND),
        ),
        _level("gate_opening", "gate_opening", enabled=False),
        _level("ice_thickness", "ice_thickness", enabled=False),
        _level("snow_depth", "snow_depth", enabled=False),
        _rarely_wanted("soil_moisture", PERCENTAGE, 0, device_class=SensorDeviceClass.MOISTURE),
        _rarely_wanted(
            "soil_temperature",
            UnitOfTemperature.CELSIUS,
            1,
            device_class=SensorDeviceClass.TEMPERATURE,
        ),
        _rarely_wanted("leaf_wetness", PERCENTAGE, 0),
        _rarely_wanted(
            "snow_water_equivalent",
            UnitOfLength.MILLIMETERS,
            0,
            device_class=SensorDeviceClass.DISTANCE,
        ),
        _rarely_wanted(
            "spring_flow",
            LITRES_PER_SECOND,
            2,
            device_class=_flow_device_class(LITRES_PER_SECOND),
        ),
        _level("swell_height", "swell_height", enabled=False),
        _direction("swell_direction"),
        _direction("wave_direction"),
        _direction("water_direction"),
        _rarely_wanted(
            "air_pressure",
            UnitOfPressure.HPA,
            1,
            device_class=SensorDeviceClass.ATMOSPHERIC_PRESSURE,
        ),
        _rarely_wanted(
            "wind_gust",
            UnitOfSpeed.METERS_PER_SECOND,
            1,
            device_class=SensorDeviceClass.WIND_SPEED,
        ),
        _rarely_wanted(
            "solar_radiation",
            UnitOfIrradiance.WATTS_PER_SQUARE_METER,
            0,
            device_class=SensorDeviceClass.IRRADIANCE,
        ),
        _rarely_wanted(
            "rain_intensity",
            UnitOfVolumetricFlux.MILLIMETERS_PER_HOUR,
            1,
            device_class=SensorDeviceClass.PRECIPITATION_INTENSITY,
        ),
        SensorEntityDescription(
            key="ice_cover",
            translation_key="ice_cover",
            device_class=SensorDeviceClass.ENUM,
            options=KINDS_OF_ICE,
            entity_registry_enabled_default=False,
        ),
        _percent("submerged_vegetation_cover"),
        _percent("floating_vegetation_cover"),
        _percent("emergent_vegetation_cover"),
        SensorEntityDescription(
            key="0012",
            translation_key="backup_temperature",
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=SensorDeviceClass.TEMPERATURE,
            state_class=SensorStateClass.MEASUREMENT,
            entity_registry_enabled_default=False,
        ),
        SensorEntityDescription(
            key="0013",
            translation_key="backup_battery_voltage",
            native_unit_of_measurement=UnitOfElectricPotential.VOLT,
            device_class=SensorDeviceClass.VOLTAGE,
            state_class=SensorStateClass.MEASUREMENT,
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
        ),
        SensorEntityDescription(
            key="0015",
            translation_key="salinity",
            native_unit_of_measurement="psu",
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
        ),
        _level("0001_daily_mean", "daily_mean_water_level"),
        _level("0001_daily_min", "daily_min_water_level"),
        _level("0001_daily_max", "daily_max_water_level"),
        SensorEntityDescription(
            key="discharge",
            translation_key="discharge",
            native_unit_of_measurement=CUBIC_METERS_PER_SECOND,
            device_class=_flow_device_class(CUBIC_METERS_PER_SECOND),
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=2,
        ),
    )
}
