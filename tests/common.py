"""Helpers shared by the tests."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.water_levels.const import DOMAIN
from custom_components.water_levels.coordinator import StationCoordinator
from custom_components.water_levels.providers import COUNTRY_NAMES, country_unique_id, device_key


def country_entry(
    hass: HomeAssistant,
    *stations: dict[str, Any],
    source: str = "opw",
    options: dict[str, Any] | None = None,
) -> MockConfigEntry:
    """A country's config entry (version 2) with a subentry for each station's data."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        unique_id=country_unique_id(source),
        title=COUNTRY_NAMES[source],
        data={"source": source},
        options=options or {},
        subentries_data=[
            {
                "data": data,
                "subentry_type": "station",
                "title": data["station_name"],
                "unique_id": device_key(source, data["station"]),
            }
            for data in stations
        ],
    )
    entry.add_to_hass(hass)
    return entry


def station(entry: ConfigEntry, index: int = 0) -> ConfigSubentry:
    """One of a country entry's station subentries, the first by default."""
    return list(entry.subentries.values())[index]


def coordinator(entry: ConfigEntry, index: int = 0) -> StationCoordinator:
    """The coordinator of one of a loaded country entry's stations, the first by default."""
    return list(entry.runtime_data.coordinators.values())[index]


async def start_station_settings(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    """Open the first station's Reconfigure form."""
    return await hass.config_entries.subentries.async_init(
        (entry.entry_id, "station"),
        context={"source": "reconfigure", "subentry_id": station(entry).subentry_id},
    )


async def start_add_station(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    """Press a country's Add station button."""
    return await hass.config_entries.subentries.async_init(
        (entry.entry_id, "station"), context={"source": "user"}
    )
