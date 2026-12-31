"""Binary sensor platform for Water Levels: flood alert on/off."""

from __future__ import annotations

from typing import Any

# Home Assistant 2026.10 moved BinarySensorDeviceClass to binary_sensor.const without
# listing it in __all__; the package still exposes it, and older versions only have it there.
from homeassistant.components.binary_sensor import (  # type: ignore[attr-defined]
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import WATER_LEVEL
from .coordinator import StationCoordinator
from .country import CountryConfigEntry, station_coordinators
from .entity import WaterlevelEntity
from .official_warning_entity import (
    OfficialWarningEntity,
    as_attribute,
    async_add_warning_entities,
)
from .official_warnings import OfficialWarnings
from .overflow_entity import async_add_overflow_entities
from .service_station import ServiceStation

# Entities only read the coordinator's data, so updates need no limit
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CountryConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    for _, coordinator in station_coordinators(entry):
        entities: list[BinarySensorEntity] = []
        if coordinator.supports_alerts and WATER_LEVEL in coordinator.available_sensors:
            entities.append(FloodAlertBinarySensor(coordinator))
            entities.append(LowWaterBinarySensor(coordinator))
        if coordinator.main_sensor is not None:
            entities.append(DataStaleBinarySensor(coordinator))
        async_add_entities(entities)
    async_add_warning_entities(entry, async_add_entities, OfficialWarningBinarySensor)
    async_add_overflow_entities(entry, async_add_entities)


class OfficialWarningBinarySensor(OfficialWarningEntity, BinarySensorEntity):
    """On while an official warning about water reaches the station, in force or announced.

    Unknown when nobody could tell for an hour, which is not the same as off.
    """

    _attr_translation_key = "official_warning"
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, station: ServiceStation, warnings: OfficialWarnings) -> None:
        super().__init__(station, warnings, "official_warning")

    @property
    def is_on(self) -> bool | None:
        return None if (warnings := self._about_water) is None else bool(warnings)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return every warning, those about wind too, and who issues them."""
        attrs = self._issuer_attributes()
        if about_water := self._about_water:
            attrs["headline"] = about_water[0].shown_headline
        attrs["warnings"] = [as_attribute(warning) for warning in self._in_force or []]
        return {**attrs, **self._location_attributes()}


class FloodAlertBinarySensor(WaterlevelEntity, BinarySensorEntity):
    """On when the flood stage reaches the alert stage option (default watch).

    Unknown with no water level.
    """

    _attr_translation_key = "flood_alert"
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, coordinator: StationCoordinator) -> None:
        super().__init__(coordinator, "flood_alert")

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.is_alert()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return whether the water level is old, how it moves, and the location."""
        return {
            **self._level_attributes(),
            **self._location_attributes(),
        }


class LowWaterBinarySensor(WaterlevelEntity, BinarySensorEntity):
    """On when the water level is at or below the Low Water Level number.

    Unknown with no water level, or while that number has no value (most sources publish
    no low level, so the user sets one).
    """

    _attr_translation_key = "low_water"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: StationCoordinator) -> None:
        super().__init__(coordinator, "low_water")

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.is_low_water()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return whether the water level is old, how it moves, and the location."""
        return {
            **self._level_attributes(),
            **self._location_attributes(),
        }


class DataStaleBinarySensor(WaterlevelEntity, BinarySensorEntity):
    """On when the station hasn't sent a reading for a while (likely offline).

    It stays available during an outage, which is exactly when it turns on.
    """

    _attr_translation_key = "data_stale"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: StationCoordinator) -> None:
        super().__init__(coordinator, "data_stale")

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool:
        return self.coordinator.is_stale()

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        """Return since when a gauge with no reading here has been quiet, if known."""
        since = self.coordinator.quiet_since
        if since is None or self.coordinator.last_reading_time is not None:
            return {}
        return {"quiet_since": since}
