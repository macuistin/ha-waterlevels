"""Base entity for Water Levels."""

from __future__ import annotations

from typing import Any

from homeassistant.const import MATCH_ALL
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, WATER_LEVEL
from .coordinator import StationCoordinator

LAST_REPORTED = "last_reported"


class WaterlevelEntity(CoordinatorEntity[StationCoordinator]):
    """An entity on one gauge station's device."""

    _attr_has_entity_name = True
    # An attribute is a detail of the state now. What is worth a history has a sensor of its own
    _unrecorded_attributes = frozenset({MATCH_ALL})

    def __init__(self, coordinator: StationCoordinator, unique_suffix: str) -> None:
        super().__init__(coordinator)
        station = coordinator.device_key
        # Unique ids are f"{DOMAIN}_{station}_{suffix}" and must never change once released
        self._attr_unique_id = f"{DOMAIN}_{station}_{unique_suffix}"
        self._attr_attribution = coordinator.attribution
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, station)},
            name=coordinator.station_name,
            manufacturer=coordinator.manufacturer,
            model=coordinator.device_model,
            configuration_url=coordinator.configuration_url,
        )

    def _level_attributes(self) -> dict[str, Any]:
        """What is known of the water level behind this entity, but not when it was reported.

        That time changes with every reading, and each change is a row in the recorder, for an
        entity whose own state changes a few times a year.
        """
        attrs = self.coordinator.sensor_attrs.get(WATER_LEVEL, {})
        return {name: value for name, value in attrs.items() if name != LAST_REPORTED}

    def _location_attributes(self) -> dict[str, Any]:
        """Return the station's coordinates, so it shows on map cards."""
        if self.coordinator.latitude is None:
            return {}
        return {"latitude": self.coordinator.latitude, "longitude": self.coordinator.longitude}
