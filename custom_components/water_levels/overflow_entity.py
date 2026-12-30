"""The binary sensor of the sewer overflows beside a station."""

from __future__ import annotations

from typing import Any

# As in binary_sensor.py: Home Assistant 2026.10 doesn't list BinarySensorDeviceClass in __all__
from homeassistant.components.binary_sensor import (  # type: ignore[attr-defined]
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import Platform
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .country import CountryConfigEntry
from .entity import WaterlevelEntity
from .overflows import Overflow, SewerOverflows
from .service_station import ServiceStation

KEY = "sewer_overflow"


class SewerOverflowBinarySensor(WaterlevelEntity, BinarySensorEntity):
    """On while an overflow near the station runs.

    Off only when every monitor near answered. Unknown otherwise, which never means clean water.
    """

    coordinator: ServiceStation
    _attr_translation_key = KEY
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, station: ServiceStation, overflows: SewerOverflows) -> None:
        super().__init__(station, KEY)
        self._overflows = overflows

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._overflows.async_add_listener(self.async_write_ha_state))

    @property
    def available(self) -> bool:
        """A silent gauge says nothing about the overflows. They are unknown when not checked."""
        return True

    @property
    def is_on(self) -> bool | None:
        told = self._overflows.told(self.coordinator)
        return None if told is None else told.is_running

    @property
    def attribution(self) -> str | None:
        told = self._overflows.told(self.coordinator)
        if told is None or not told.companies:
            return super().attribution
        return f"Overflow monitors of {', '.join(told.companies)}"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if (told := self._overflows.told(self.coordinator)) is None:
            return self._location_attributes()
        return {
            "running": told.running,
            "monitors": told.monitors,
            "monitors_not_telling": told.not_known,
            "companies_not_asked": told.not_asked,
            "overflows": [as_attribute(overflow) for overflow in told.listed],
            **self._location_attributes(),
        }


def as_attribute(overflow: Overflow) -> dict[str, Any]:
    """An overflow with only what its company said of it."""
    told = {"water": overflow.water, "started": overflow.started, "ended": overflow.ended}
    return {
        "company": overflow.company,
        "running": overflow.is_running,
        "on_this_river": overflow.is_on_this_river,
        "distance_km": overflow.kilometres,
        **{name: value for name, value in told.items() if value is not None},
    }


def _is_registered(registry: er.EntityRegistry, station: ServiceStation) -> bool:
    unique_id = f"{DOMAIN}_{station.device_key}_{KEY}"
    return registry.async_get_entity_id(Platform.BINARY_SENSOR, DOMAIN, unique_id) is not None


@callback
def async_add_overflow_entities(
    entry: CountryConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add an entity for each station with a monitor near, now or once one is told of.

    A station that had one before keeps it while the service can't be asked.
    """
    overflows = entry.runtime_data.overflows
    if overflows is None:
        return
    registry = er.async_get(overflows.hass)
    added: set[str] = set()

    def _is_wanted(station: ServiceStation) -> bool:
        told = overflows.told(station)
        return bool(told and told.is_near_any) or _is_registered(registry, station)

    @callback
    def _async_add_new() -> None:
        new = [
            station
            for station in overflows.stations
            if station.device_key not in added and _is_wanted(station)
        ]
        added.update(station.device_key for station in new)
        if new:
            async_add_entities(SewerOverflowBinarySensor(station, overflows) for station in new)

    _async_add_new()
    entry.async_on_unload(overflows.async_add_listener(_async_add_new))
