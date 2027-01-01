"""Sensor platform for Water Levels."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import (
    FLOOD_STAGES,
    FLOW_PERCENTILE,
    THRESHOLD_ENTITIES,
    TREND_RATE,
    WATER_LEVEL,
)
from .coordinator import StationCoordinator
from .country import CountryConfigEntry, station_coordinators
from .entity import LAST_REPORTED, WaterlevelEntity
from .measurements import SENSOR_DESCRIPTIONS
from .official_warning_entity import OfficialWarningEntity, async_add_warning_entities
from .official_warnings import GRADES, OfficialWarnings
from .past_flood_sensors import async_add_past_flood_sensors
from .service_station import ServiceStation

# Entities only read the coordinator's data, so updates need no limit
PARALLEL_UPDATES = 0

TREND_RATE_DESCRIPTION = SensorEntityDescription(
    key=TREND_RATE,
    translation_key="water_level_trend",
    native_unit_of_measurement="m/h",
    state_class=SensorStateClass.MEASUREMENT,
    suggested_display_precision=3,
)

FLOW_PERCENTILE_DESCRIPTION = SensorEntityDescription(
    key=FLOW_PERCENTILE,
    translation_key="flow_percentile",
    native_unit_of_measurement=PERCENTAGE,
    state_class=SensorStateClass.MEASUREMENT,
    suggested_display_precision=0,
)

# The state of the grade when no warning is in force
NO_WARNING = "none"

OFFICIAL_WARNING_GRADE_DESCRIPTION = SensorEntityDescription(
    key="official_warning_grade",
    translation_key="official_warning_grade",
    device_class=SensorDeviceClass.ENUM,
    options=[NO_WARNING, *GRADES],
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
    async_add_past_flood_sensors(entry, async_add_entities)
    async_add_warning_entities(entry, async_add_entities, OfficialWarningGradeSensor)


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
    if coordinator.main_sensor is not None:
        entities += [LastReadingSensor(coordinator), DataAgeSensor(coordinator)]
    entities += coordinator.extra_sensors()
    return entities


class WaterlevelSensor(WaterlevelEntity, SensorEntity):
    """A reading from the station's live or daily summary data."""

    entity_description: SensorEntityDescription

    def __init__(
        self,
        coordinator: StationCoordinator,
        description: SensorEntityDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description
        if coordinator.is_there_for(description.key):
            # Else a station with only waves, say, would have nothing to show
            self._attr_entity_registry_enabled_default = True

    @property
    def native_value(self) -> float | str | None:
        return self.coordinator.data.get(self.entity_description.key)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the reading's time, week range and trend, and the station location."""
        attrs = dict(self.coordinator.sensor_attrs.get(self.entity_description.key, {}))
        attrs.update(self._location_attributes())
        if self.entity_description.key in (WATER_LEVEL, "discharge"):
            attrs.update(self._drawing_attributes())
        return attrs

    def _drawing_attributes(self) -> dict[str, str]:
        """Where the station is, for the cards to draw the river of its country."""
        provider = self.coordinator.provider
        return {"source": provider.source, "country_code": provider.country_code}


class FlowPercentileSensor(WaterlevelSensor):
    """How the current discharge compares with the station's record: 50 is the median."""

    def __init__(self, coordinator: StationCoordinator) -> None:
        super().__init__(coordinator, FLOW_PERCENTILE_DESCRIPTION)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Add the flows the percentile is read from, in m³/s."""
        attrs = super().extra_state_attributes
        attrs.pop(LAST_REPORTED, None)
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
        attrs = self._level_attributes()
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


class OfficialWarningGradeSensor(OfficialWarningEntity, SensorEntity):
    """How serious the most serious official warning about water is, among those of its issuer."""

    entity_description = OFFICIAL_WARNING_GRADE_DESCRIPTION

    def __init__(self, station: ServiceStation, warnings: OfficialWarnings) -> None:
        super().__init__(station, warnings, "official_warning_grade")

    @property
    def native_value(self) -> str | None:
        if (warnings := self._about_water) is None:
            return None
        return warnings[0].grade if warnings else NO_WARNING

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self._issuer_attributes()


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
