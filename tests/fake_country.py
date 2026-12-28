"""A fake country, to test country entries without any real source."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime
from typing import Any, ClassVar

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.water_levels.api import Reading, StationNotFound, WaterlevelError
from custom_components.water_levels.const import (
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_HELD_STATIONS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_NAME,
    DOMAIN,
    ENTRY_KIND_SHARED,
    WATER_LEVEL,
)
from custom_components.water_levels.coordinator import StationCoordinator
from custom_components.water_levels.country import (
    COUNTRY_PROVIDERS,
    CountryProvider,
    Found,
)
from custom_components.water_levels.stations import Station, held

NOW = datetime.fromisoformat("2026-10-19T18:15:00+00:00")
# A station's level and what it takes to read: the test sets these
LEVELS: dict[str, float | None] = {"A1": 1.25, "B2": 0.5}
STATIONS = {
    "A1": Found("fake", "A1", "Upper Weir", 53.0, -7.0, "River Fake"),
    "B2": Found("fake", "B2", "Lower Bridge", 53.1, -7.1, "River Fake"),
    "C3": Found("fake", "C3", "Far Away", 60.0, 10.0, "River Distant"),
}


def station_data(found: Found) -> dict[str, Any]:
    """What a fake station stores."""
    return {
        CONF_STATION: found.ref,
        CONF_STATION_NAME: found.name,
        CONF_AVAILABLE_SENSORS: [WATER_LEVEL],
        CONF_LATITUDE: found.latitude,
        CONF_LONGITUDE: found.longitude,
    }


class FakeCoordinator(StationCoordinator):
    source = "fake"
    manufacturer = "Fakeland Water Agency"

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        self.provider.fetches += 1  # type: ignore[attr-defined]
        value = LEVELS.get(self.station)
        if value is None:
            if self.last_reading_time is None:
                raise self.no_reading()
            return {WATER_LEVEL: self._keep_reading(WATER_LEVEL, None)}
        return {WATER_LEVEL: self._keep_reading(WATER_LEVEL, Reading(NOW, value))}


class FakeProvider(CountryProvider):
    source = "fake"
    country_name = "Fakeland"
    country_code = "XX"
    publisher = "Fakeland Water Agency"
    attribution = "Contains Fakeland Water Agency data."
    licence = "Fakeland Open Licence"
    coordinator_class = FakeCoordinator
    # Set by a test to make the country's source fail
    down: ClassVar[bool] = False
    # Stations the fake source has nothing to read for
    no_data: ClassVar[set[str]] = set()

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.fetches = 0

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        if self.down:
            raise WaterlevelError("Fakeland is down")
        return list(STATIONS.values())

    async def async_station_data(self, found: Found) -> dict[str, Any]:
        if found.ref in self.no_data:
            raise StationNotFound(found.ref)
        if self.down:
            raise WaterlevelError("Fakeland is down")
        return station_data(found)


@pytest.fixture
def fake_country() -> Generator[None]:
    """Register the fake country for the test, with its stations reading normally."""
    COUNTRY_PROVIDERS["fake"] = FakeProvider
    levels = dict(LEVELS)
    FakeProvider.down = False
    FakeProvider.no_data = set()
    yield
    LEVELS.clear()
    LEVELS.update(levels)
    COUNTRY_PROVIDERS.pop("fake", None)


def saved(ref: str) -> Station:
    """A fake station as the entry keeps it."""
    found = STATIONS[ref]
    return Station(found.name, f"fake_{ref}", {**station_data(found), CONF_SOURCE: "fake"})


def country_entry(hass: HomeAssistant, *stations: str) -> MockConfigEntry:
    """The shared entry, ready to load, holding the given stations of the fake country."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Water Levels",
        unique_id="shared_stations",
        data={
            CONF_ENTRY_KIND: ENTRY_KIND_SHARED,
            CONF_HELD_STATIONS: held([saved(ref) for ref in stations]),
        },
    )
    entry.add_to_hass(hass)
    return entry
