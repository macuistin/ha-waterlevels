"""The stations an entry holds, kept in the entry's own data.

Each station is one device on the integration's page. Earlier versions kept a station as a
subentry, which Home Assistant lists as a row of its own above the device: `migration.py` moves
those here, with the same ids.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import ulid as ulid_util

from .const import CONF_HELD_STATIONS

_TITLE = "title"
_UNIQUE_ID = "unique_id"
_DATA = "data"


@dataclass(frozen=True)
class Station:
    """A station as it is saved: its name in lists, what tells it apart, and what it stores."""

    title: str
    # `<source>_<station>`, so a station can't be added twice
    unique_id: str | None
    data: Mapping[str, Any]
    # Never changes: repair issues and the stations of earlier versions are known by it
    station_id: str = field(default_factory=ulid_util.ulid_now)


def stations_of(entry: ConfigEntry[Any]) -> list[Station]:
    """The stations an entry holds, in the order they were added."""
    return [
        Station(saved[_TITLE], saved[_UNIQUE_ID], saved[_DATA], station_id)
        for station_id, saved in entry.data.get(CONF_HELD_STATIONS, {}).items()
    ]


def station_of(entry: ConfigEntry[Any], station_id: str) -> Station | None:
    """One station of an entry, None once it has been removed."""
    return next((each for each in stations_of(entry) if each.station_id == station_id), None)


def held(stations: list[Station]) -> dict[str, Any]:
    """Stations as an entry's data keeps them."""
    return {
        each.station_id: {_TITLE: each.title, _UNIQUE_ID: each.unique_id, _DATA: dict(each.data)}
        for each in stations
    }


@callback
def async_save_stations(
    hass: HomeAssistant, entry: ConfigEntry[Any], stations: list[Station]
) -> None:
    """Replace the stations an entry holds."""
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_HELD_STATIONS: held(stations)}
    )


@callback
def async_add_stations(hass: HomeAssistant, entry: ConfigEntry[Any], more: list[Station]) -> None:
    """Add stations to an entry, after those it has."""
    async_save_stations(hass, entry, [*stations_of(entry), *more])


@callback
def async_store_in_station(
    hass: HomeAssistant, entry: ConfigEntry[Any], station_id: str, data: Mapping[str, Any]
) -> None:
    """Replace what one station stores. Nothing happens for a station that has been removed."""
    async_save_stations(
        hass,
        entry,
        [
            replace(each, data=data) if each.station_id == station_id else each
            for each in stations_of(entry)
        ],
    )


@callback
def async_forget_station(hass: HomeAssistant, entry: ConfigEntry[Any], station_id: str) -> None:
    """Take a station out of an entry. Its device is the caller's to remove."""
    async_save_stations(
        hass, entry, [each for each in stations_of(entry) if each.station_id != station_id]
    )
