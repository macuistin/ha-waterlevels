"""A fake country, to test country entries without any real source."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime
from typing import Any, ClassVar

from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.water_levels.api import Reading, StationNotFound, WaterlevelError
from custom_components.water_levels.const import (
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_NAME,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    SUBENTRY_STATION,
    WATER_LEVEL,
)
from custom_components.water_levels.coordinator import StationCoordinator
from custom_components.water_levels.country import (
    COUNTRY_PROVIDERS,
    CountryProvider,
    Found,
)

NOW = datetime.fromisoformat("2026-10-19T18:15:00+00:00")
# A station's level and what it takes to read: the test sets these
LEVELS: dict[str, float | None] = {"A1": 1.25, "B2": 0.5}
STATIONS = {
    "A1": Found("fake", "A1", "Upper Weir", 53.0, -7.0, "River Fake"),
    "B2": Found("fake", "B2", "Lower Bridge", 53.1, -7.1, "River Fake"),
    "C3": Found("fake", "C3", "Far Away", 60.0, 10.0, "River Distant"),
}


def station_data(found: Found) -> dict[str, Any]:
    """What a fake station's subentry stores."""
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

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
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


def subentry(ref: str) -> ConfigSubentryData:
    """The subentry of a fake station."""
    found = STATIONS[ref]
    return ConfigSubentryData(
        data=station_data(found),
        subentry_type=SUBENTRY_STATION,
        title=found.name,
        unique_id=f"fake_{ref}",
    )


def country_entry(hass: HomeAssistant, *stations: str) -> MockConfigEntry:
    """A loaded-ready fake country entry holding the given stations."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Fakeland",
        unique_id="country_fake",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "fake"},
        subentries_data=[subentry(ref) for ref in stations],
    )
    entry.add_to_hass(hass)
    return entry
