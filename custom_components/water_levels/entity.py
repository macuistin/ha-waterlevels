"""Base entity for Water Levels."""

from __future__ import annotations

from typing import Any, cast

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import StationCoordinator
from .country import CountryStationCoordinator, country_device_key


class WaterlevelEntity(CoordinatorEntity[StationCoordinator]):
    """An entity on one gauge station's device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: StationCoordinator, unique_suffix: str) -> None:
        super().__init__(coordinator)
        station = coordinator.device_key
        # Unique ids are f"{DOMAIN}_{station}_{suffix}" and must never change once released
        self._attr_unique_id = f"{DOMAIN}_{station}_{unique_suffix}"
        self._attr_attribution = coordinator.attribution
        info = DeviceInfo(
            identifiers={(DOMAIN, station)},
            name=coordinator.station_name,
            manufacturer=coordinator.manufacturer,
            model=coordinator.device_model,
            configuration_url=coordinator.configuration_url,
        )
        if isinstance(coordinator, CountryStationCoordinator):
            # A country's stations sit under the country's device. `via_device` is deprecated
            # from Home Assistant 2026.10 (a warning until 2027.8) but is the only form 2025.3
            # knows, and it is no longer in `DeviceInfo`'s type, hence the cast.
            cast("dict[str, Any]", info)["via_device"] = (
                DOMAIN,
                country_device_key(coordinator.source),
            )
        self._attr_device_info = info

    def _location_attributes(self) -> dict[str, Any]:
        """Return the station's coordinates, so it shows on map cards."""
        if self.coordinator.latitude is None:
            return {}
        return {"latitude": self.coordinator.latitude, "longitude": self.coordinator.longitude}
