"""The sensors of what a station's publisher tells of the floods before."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import EntityCategory, UnitOfLength
from homeassistant.core import callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import WATER_LEVEL
from .coordinator import StationCoordinator
from .country import CountryConfigEntry, station_coordinators
from .entity import WaterlevelEntity
from .past_floods import PastFlood, PastFloods

HIGHEST_FLOOD_DESCRIPTION = SensorEntityDescription(
    key="highest_flood",
    translation_key="highest_flood",
    device_class=SensorDeviceClass.DISTANCE,
    native_unit_of_measurement=UnitOfLength.METERS,
    suggested_display_precision=2,
    entity_category=EntityCategory.DIAGNOSTIC,
)

NEXT_FLOOD_LEVEL_DESCRIPTION = SensorEntityDescription(
    key="next_flood_level",
    translation_key="next_flood_level",
    device_class=SensorDeviceClass.DISTANCE,
    native_unit_of_measurement=UnitOfLength.METERS,
    suggested_display_precision=2,
)


class _PastFloodsSensor(WaterlevelEntity, SensorEntity):
    """Shows what is on record, which a silent gauge doesn't change."""

    def __init__(
        self, coordinator: StationCoordinator, description: SensorEntityDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        return True

    @property
    def _known(self) -> PastFloods:
        return self.coordinator.past_floods


class HighestFloodSensor(_PastFloodsSensor):
    """The highest level on record, with the floods below it."""

    def __init__(self, coordinator: StationCoordinator) -> None:
        super().__init__(coordinator, HIGHEST_FLOOD_DESCRIPTION)

    @property
    def native_value(self) -> float | None:
        return self._known.floods[0].level if self._known.floods else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self._known.floods:
            return {}
        highest = _as_attribute(self._known.floods[0])
        del highest["level_m"]
        return {
            **highest,
            "noted_by": self._known.floods_by or self.coordinator.manufacturer,
            "floods": [_as_attribute(flood) for flood in self._known.floods],
        }


class NextFloodLevelSensor(_PastFloodsSensor):
    """The next level above the river at which its publisher says what the water reached.

    Unknown while the river's level is, and once the river is above all of them.
    """

    def __init__(self, coordinator: StationCoordinator) -> None:
        super().__init__(coordinator, NEXT_FLOOD_LEVEL_DESCRIPTION)

    @property
    def _river(self) -> float | None:
        level: float | None = (self.coordinator.data or {}).get(WATER_LEVEL)
        return level

    @property
    def native_value(self) -> float | None:
        if self._river is None or (impact := self._known.next_above(self._river)) is None:
            return None
        return impact.level

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs: dict[str, Any] = {}
        if self._river is not None:
            if following := self._known.next_above(self._river):
                attrs["reaches"] = following.text
            if reached := self._known.highest_reached(self._river):
                attrs |= {"reached_level_m": reached.level, "reached": reached.text}
        return {
            **attrs,
            "written_by": self._known.impacts_by or self.coordinator.manufacturer,
            "levels": [
                {"level_m": impact.level, "reaches": impact.text} for impact in self._known.impacts
            ],
        }


def _as_attribute(flood: PastFlood) -> dict[str, Any]:
    """A flood with only what its publisher said of it."""
    told = {"level_m": flood.level, "date": flood.date, "flow_m3s": flood.flow}
    unchecked = {"preliminary": True} if flood.is_preliminary else {}
    return {**{name: value for name, value in told.items() if value is not None}, **unchecked}


@callback
def async_add_past_flood_sensors(
    entry: CountryConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the sensors of each station with floods on record, now or once they are looked up."""
    for _, coordinator in station_coordinators(entry):
        _async_add_for_station(entry, coordinator, async_add_entities)


@callback
def _async_add_for_station(
    entry: CountryConfigEntry,
    coordinator: StationCoordinator,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    added: set[type[_PastFloodsSensor]] = set()

    def _new() -> Iterable[SensorEntity]:
        known = coordinator.past_floods
        for sensor, on_record in (
            (HighestFloodSensor, known.floods),
            (NextFloodLevelSensor, known.impacts),
        ):
            if on_record and sensor not in added:
                added.add(sensor)
                yield sensor(coordinator)

    @callback
    def _async_add_new() -> None:
        if new := list(_new()):
            async_add_entities(new)

    _async_add_new()
    entry.async_on_unload(coordinator.async_add_listener(_async_add_new))
