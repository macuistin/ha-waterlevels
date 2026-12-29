"""Sensor platform for Water Levels."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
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
    UnitOfLength,
    UnitOfSpeed,
    UnitOfTemperature,
    UnitOfTime,
    UnitOfVolume,
    UnitOfVolumeFlowRate,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import (
    FLOOD_STAGES,
    FLOW_PERCENTILE,
    SENSOR_TYPES,
    THRESHOLD_ENTITIES,
    TREND_RATE,
    WATER_LEVEL,
)
from .coordinator import StationCoordinator
from .country import CountryConfigEntry, station_coordinators
from .entity import WaterlevelEntity

# Entities only read the coordinator's data, so updates need no limit
PARALLEL_UPDATES = 0


# m³/s is a volume flow rate unit only in newer Home Assistant releases; on older ones
# Discharge has no device class, so the unit isn't rejected
CUBIC_METERS_PER_SECOND = "m³/s"
_FLOW_DEVICE_CLASS = (
    SensorDeviceClass.VOLUME_FLOW_RATE
    if CUBIC_METERS_PER_SECOND in {unit.value for unit in UnitOfVolumeFlowRate}
    else None
)
# An average of directions goes round the compass: 350° and 10° make north and not south. Older
# Home Assistant releases can't work that out, and then keep no statistics rather than wrong ones
_ANGLE_STATE_CLASS: SensorStateClass | None = getattr(SensorStateClass, "MEASUREMENT_ANGLE", None)


@dataclass(frozen=True, kw_only=True)
class WaterlevelSensorEntityDescription(SensorEntityDescription):
    """Describes a sensor; key is the OPW sensor code or summary key it reads."""


def _percent(key: str, *, enabled: bool = False) -> WaterlevelSensorEntityDescription:
    """A cover or share in per cent that a source reports now and then."""
    return WaterlevelSensorEntityDescription(
        key=key,
        translation_key=key,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_registry_enabled_default=enabled,
    )


def _level(
    key: str, translation_key: str, *, enabled: bool = True
) -> WaterlevelSensorEntityDescription:
    return WaterlevelSensorEntityDescription(
        key=key,
        translation_key=translation_key,
        native_unit_of_measurement=UnitOfLength.METERS,
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        entity_registry_enabled_default=enabled,
    )


SENSOR_DESCRIPTIONS: dict[str, WaterlevelSensorEntityDescription] = {
    description.key: description
    for description in (
        _level("0001", "water_level"),
        _level("0011", "backup_water_level"),
        _level("OD", "water_level_od"),
        WaterlevelSensorEntityDescription(
            key="0002",
            translation_key="temperature",
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=SensorDeviceClass.TEMPERATURE,
            state_class=SensorStateClass.MEASUREMENT,
            # The gauge housing's temperature, not the water's
            entity_registry_enabled_default=False,
        ),
        WaterlevelSensorEntityDescription(
            key="0003",
            translation_key="battery_voltage",
            native_unit_of_measurement=UnitOfElectricPotential.VOLT,
            device_class=SensorDeviceClass.VOLTAGE,
            state_class=SensorStateClass.MEASUREMENT,
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
        ),
        WaterlevelSensorEntityDescription(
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
        WaterlevelSensorEntityDescription(
            key="water_temperature",
            translation_key="water_temperature",
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=SensorDeviceClass.TEMPERATURE,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
        ),
        WaterlevelSensorEntityDescription(
            key="air_temperature",
            translation_key="air_temperature",
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=SensorDeviceClass.TEMPERATURE,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
            entity_registry_enabled_default=False,
        ),
        WaterlevelSensorEntityDescription(
            key="oxygen",
            translation_key="oxygen",
            native_unit_of_measurement="mg/L",
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
        ),
        WaterlevelSensorEntityDescription(
            key="ph",
            translation_key="ph",
            device_class=SensorDeviceClass.PH,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
        ),
        WaterlevelSensorEntityDescription(
            key="water_speed",
            translation_key="water_speed",
            native_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
            device_class=SensorDeviceClass.SPEED,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=2,
            entity_registry_enabled_default=False,
        ),
        WaterlevelSensorEntityDescription(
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
        WaterlevelSensorEntityDescription(
            key="conductivity",
            translation_key="conductivity",
            native_unit_of_measurement=UnitOfConductivity.MICROSIEMENS_PER_CM,
            device_class=SensorDeviceClass.CONDUCTIVITY,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=0,
            entity_registry_enabled_default=False,
        ),
        WaterlevelSensorEntityDescription(
            key="turbidity",
            translation_key="turbidity",
            native_unit_of_measurement="FNU",
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
            entity_registry_enabled_default=False,
        ),
        WaterlevelSensorEntityDescription(
            key="wind_speed",
            translation_key="wind_speed",
            native_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
            device_class=SensorDeviceClass.WIND_SPEED,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
            entity_registry_enabled_default=False,
        ),
        WaterlevelSensorEntityDescription(
            key="wind_bearing",
            translation_key="wind_bearing",
            native_unit_of_measurement=DEGREE,
            device_class=SensorDeviceClass.WIND_DIRECTION,
            state_class=_ANGLE_STATE_CLASS,
            suggested_display_precision=0,
            entity_registry_enabled_default=False,
        ),
        WaterlevelSensorEntityDescription(
            key="humidity",
            translation_key="humidity",
            native_unit_of_measurement=PERCENTAGE,
            device_class=SensorDeviceClass.HUMIDITY,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=0,
            entity_registry_enabled_default=False,
        ),
        WaterlevelSensorEntityDescription(
            key="rainfall",
            translation_key="rainfall",
            native_unit_of_measurement="mm",
            device_class=SensorDeviceClass.PRECIPITATION,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
            entity_registry_enabled_default=False,
        ),
        WaterlevelSensorEntityDescription(
            key="visibility",
            translation_key="visibility",
            native_unit_of_measurement=UnitOfLength.METERS,
            device_class=SensorDeviceClass.DISTANCE,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=0,
            entity_registry_enabled_default=False,
        ),
        WaterlevelSensorEntityDescription(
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
        WaterlevelSensorEntityDescription(
            key="wave_period",
            translation_key="wave_period",
            native_unit_of_measurement=UnitOfTime.SECONDS,
            device_class=SensorDeviceClass.DURATION,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
            entity_registry_enabled_default=False,
        ),
        _percent("ice_cover"),
        _percent("submerged_vegetation_cover"),
        _percent("floating_vegetation_cover"),
        _percent("emergent_vegetation_cover"),
        WaterlevelSensorEntityDescription(
            key="0012",
            translation_key="backup_temperature",
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=SensorDeviceClass.TEMPERATURE,
            state_class=SensorStateClass.MEASUREMENT,
            entity_registry_enabled_default=False,
        ),
        WaterlevelSensorEntityDescription(
            key="0013",
            translation_key="backup_battery_voltage",
            native_unit_of_measurement=UnitOfElectricPotential.VOLT,
            device_class=SensorDeviceClass.VOLTAGE,
            state_class=SensorStateClass.MEASUREMENT,
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
        ),
        WaterlevelSensorEntityDescription(
            key="0015",
            translation_key="salinity",
            native_unit_of_measurement="psu",
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
        ),
        _level("0001_daily_mean", "daily_mean_water_level"),
        _level("0001_daily_min", "daily_min_water_level"),
        _level("0001_daily_max", "daily_max_water_level"),
        WaterlevelSensorEntityDescription(
            key="discharge",
            translation_key="discharge",
            native_unit_of_measurement=CUBIC_METERS_PER_SECOND,
            device_class=_FLOW_DEVICE_CLASS,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=2,
        ),
    )
}

TREND_RATE_DESCRIPTION = WaterlevelSensorEntityDescription(
    key=TREND_RATE,
    translation_key="water_level_trend",
    native_unit_of_measurement="m/h",
    state_class=SensorStateClass.MEASUREMENT,
    suggested_display_precision=3,
)

FLOW_PERCENTILE_DESCRIPTION = WaterlevelSensorEntityDescription(
    key=FLOW_PERCENTILE,
    translation_key="flow_percentile",
    native_unit_of_measurement=PERCENTAGE,
    state_class=SensorStateClass.MEASUREMENT,
    suggested_display_precision=0,
)

FLOOD_STAGE_DESCRIPTION = SensorEntityDescription(
    key="flood_stage",
    translation_key="flood_stage",
    device_class=SensorDeviceClass.ENUM,
    options=FLOOD_STAGES,
)

# The stages NOAA publishes for a gauge, as station information attributes
FLOOD_STAGES_NOAA = ("action", "minor", "moderate", "major")

# Where the default thresholds came from, best source first
STATION_INFO_SOURCES = [
    "alarm_levels",
    "stage_scale",
    "gauge_marks",
    "flood_stages",
    "flood_degrees",
    "history",
    "fallback",
]

# Reference levels a station's source publishes, by name in the entry and attribute shown
PUBLISHED_LEVELS = {
    "warning": "warning_level_m",
    "alarm": "alarm_level_m",
    "prewaak": "pre_vigilance_level_m",
    "waak": "vigilance_level_m",
    "prealarm": "pre_alarm_level_m",
    "seuil1": "alarm_threshold_1_level_m",
    "seuil2": "alarm_threshold_2_level_m",
    "seuil3": "alarm_threshold_3_level_m",
    "seuil4": "alarm_threshold_4_level_m",
    "mhw": "mean_high_water_level_m",
    "m_i": "mark_i_level_m",
    "m_ii": "mark_ii_level_m",
    "hsw": "highest_navigable_level_m",
    "hhw": "highest_recorded_level_m",
    "mnw": "mean_low_water_level_m",
    "spa1": "flood_degree_1_level_m",
    "spa2": "flood_degree_2_level_m",
    "spa3": "flood_degree_3_level_m",
    "vv1": "flood_level_1_m",
    "vv2": "flood_level_2_m",
    "vv3": "flood_level_3_m",
}

STATION_INFO_DESCRIPTION = SensorEntityDescription(
    key="station_info",
    translation_key="station_info",
    device_class=SensorDeviceClass.ENUM,
    options=STATION_INFO_SOURCES,
    entity_category=EntityCategory.DIAGNOSTIC,
)

LAST_READING_DESCRIPTION = SensorEntityDescription(
    key="last_reading",
    translation_key="last_reading",
    device_class=SensorDeviceClass.TIMESTAMP,
)

DATA_AGE_DESCRIPTION = SensorEntityDescription(
    key="data_age",
    translation_key="data_age",
    device_class=SensorDeviceClass.DURATION,
    native_unit_of_measurement=UnitOfTime.MINUTES,
    state_class=SensorStateClass.MEASUREMENT,
    entity_category=EntityCategory.DIAGNOSTIC,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CountryConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    for _, coordinator in station_coordinators(entry):
        async_add_entities(_station_entities(coordinator))


def _station_entities(coordinator: StationCoordinator) -> list[SensorEntity]:
    entities: list[SensorEntity] = [
        WaterlevelSensor(coordinator, SENSOR_DESCRIPTIONS[key])
        for key in coordinator.available_sensors
        if key in SENSOR_DESCRIPTIONS
    ]
    if "discharge" in coordinator.available_sensors and coordinator.flow_percentiles:
        entities.append(FlowPercentileSensor(coordinator))
    if WATER_LEVEL in coordinator.available_sensors:
        if coordinator.supports_alerts:
            entities.append(FloodStageSensor(coordinator))
        entities += [
            StationInfoSensor(coordinator),
            WaterlevelSensor(coordinator, TREND_RATE_DESCRIPTION),
        ]
    if any(key in SENSOR_TYPES for key in coordinator.available_sensors):
        entities += [LastReadingSensor(coordinator), DataAgeSensor(coordinator)]
    entities += coordinator.extra_sensors()
    return entities


class WaterlevelSensor(WaterlevelEntity, SensorEntity):
    """A reading from the station's live or daily summary data."""

    entity_description: WaterlevelSensorEntityDescription

    def __init__(
        self,
        coordinator: StationCoordinator,
        description: WaterlevelSensorEntityDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        return self.coordinator.data.get(self.entity_description.key)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the reading's time, week range and trend, and the station location."""
        attrs = dict(self.coordinator.sensor_attrs.get(self.entity_description.key, {}))
        attrs.update(self._location_attributes())
        return attrs


class FlowPercentileSensor(WaterlevelSensor):
    """How the current discharge compares with the station's record: 50 is the median."""

    def __init__(self, coordinator: StationCoordinator) -> None:
        super().__init__(coordinator, FLOW_PERCENTILE_DESCRIPTION)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Add the flows the percentile is read from, in m³/s."""
        attrs = super().extra_state_attributes
        flows = self.coordinator.flow_percentiles or {}
        for name, label in (
            ("p50", "median_flow_m3s"),
            ("p05", "exceeded_5_percent_flow_m3s"),
            ("p95", "exceeded_95_percent_flow_m3s"),
        ):
            if name in flows:
                attrs[label] = flows[name]
        return attrs


class FloodStageSensor(WaterlevelEntity, SensorEntity):
    """The current flood stage: normal, watch, alert or serious."""

    entity_description = FLOOD_STAGE_DESCRIPTION

    def __init__(self, coordinator: StationCoordinator) -> None:
        super().__init__(coordinator, "flood_stage")

    @property
    def native_value(self) -> str | None:
        return self.coordinator.flood_stage()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        # When the level this stage comes from was reported, and whether it is old
        attrs: dict[str, Any] = dict(self.coordinator.sensor_attrs.get(WATER_LEVEL, {}))
        attrs.update(
            {
                f"{key}_level_m": value
                for key in THRESHOLD_ENTITIES
                if (value := self.coordinator.get_threshold(key)) is not None
            }
        )
        suggested = self.coordinator.suggested or {}
        if "typical" in suggested:
            attrs["typical_level_m"] = suggested["typical"]
            attrs["record_daily_mean_m"] = suggested["record"]
        info = self.coordinator.station_info or {}
        attrs.update(info.get("details", {}))
        if "annual_max_median" in info.get("levels", {}):
            attrs["median_annual_maximum_m"] = info["levels"]["annual_max_median"]
        if "annual_max_highest" in info.get("levels", {}):
            attrs["highest_annual_maximum_m"] = info["levels"]["annual_max_highest"]
        attrs.update(self._location_attributes())
        return attrs


class StationInfoSensor(WaterlevelEntity, SensorEntity):
    """What is known about the station, and where its default flood thresholds come from.

    The state is the source of the defaults: the station's OPW alarm levels, its daily
    record, or the fixed fallback values. The attributes hold the station details, its
    reference levels and the three default levels.
    """

    entity_description = STATION_INFO_DESCRIPTION

    def __init__(self, coordinator: StationCoordinator) -> None:
        super().__init__(coordinator, "station_info")

    @property
    def available(self) -> bool:
        """Local state only, so it stays usable while the station is down."""
        return True

    @property
    def native_value(self) -> str:
        return self.coordinator.default_thresholds()[1]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        coordinator = self.coordinator
        info = coordinator.station_info or {}
        levels = info.get("levels", {})
        attrs: dict[str, Any] = dict(info.get("details", {}))
        if "p01" in levels:
            attrs["exceeded_1_percent_level_m"] = levels["p01"]
        if "annual_max_median" in levels:
            attrs["median_annual_maximum_m"] = levels["annual_max_median"]
        if "annual_max_highest" in levels:
            attrs["highest_annual_maximum_m"] = levels["annual_max_highest"]
        # NOAA's flood stages, where the gauge has them
        for stage in FLOOD_STAGES_NOAA:
            if stage in levels:
                attrs[f"{stage}_stage_m"] = levels[stage]
        # Levels other countries publish, in metres on the same scale as the Water Level
        attrs.update(
            {label: levels[name] for name, label in PUBLISHED_LEVELS.items() if name in levels}
        )
        if coordinator.supports_alerts:
            attrs.update(
                {
                    f"default_{key}_level_m": value
                    for key, value in coordinator.default_thresholds()[0].items()
                }
            )
        return attrs


class _FreshnessSensor(WaterlevelEntity, SensorEntity):
    """Reports on the station's last reading; usable during an outage, when it matters most."""

    def __init__(self, coordinator: StationCoordinator, description: SensorEntityDescription):
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        return self.coordinator.last_reading_time is not None


class LastReadingSensor(_FreshnessSensor):
    """When the station last sent a reading."""

    def __init__(self, coordinator: StationCoordinator) -> None:
        super().__init__(coordinator, LAST_READING_DESCRIPTION)

    @property
    def native_value(self) -> datetime | None:
        return self.coordinator.last_reading_time


class DataAgeSensor(_FreshnessSensor):
    """Minutes since the station last sent a reading, as of the last update."""

    def __init__(self, coordinator: StationCoordinator) -> None:
        super().__init__(coordinator, DATA_AGE_DESCRIPTION)

    @property
    def native_value(self) -> int | None:
        if (last := self.coordinator.last_reading_time) is None:
            return None
        return int((dt_util.utcnow() - last).total_seconds() // 60)
