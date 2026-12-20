"""Ireland, England and Scotland as countries.

These three were the first sources, when every station was its own config entry. Their
coordinators and clients are unchanged. Each now has a provider, so their stations sit
under a country entry like every other country's, found by the same map search.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import StationNotFound, WaterlevelApi, WaterlevelError
from .const import (
    CONF_AVAILABLE_SENSORS,
    CONF_EXTRA_MEASURES,
    CONF_FLOW_MEASURE,
    CONF_FLOW_TS,
    CONF_LATITUDE,
    CONF_LEVEL_MEASURE,
    CONF_LEVEL_TS,
    CONF_LONGITUDE,
    CONF_RAIN_TS,
    CONF_RLOI_ID,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    SOURCE_EA,
    SOURCE_OPW,
    SOURCE_SEPA,
    WATER_LEVEL,
)
from .countries.england.api import EnvironmentAgencyApi
from .countries.england.coordinator import EnvironmentAgencyCoordinator
from .countries.ireland.coordinator import WaterlevelCoordinator
from .countries.scotland.api import SepaApi
from .countries.scotland.coordinator import SepaCoordinator
from .country import CountryProvider, Found

# The Environment Agency search is limited to this distance, in km
MAX_EA_DISTANCE_KM = 100


async def detect_station(
    api: WaterlevelApi, station: str, name_hint: str | None = None
) -> dict[str, Any]:
    """Probe an Irish station and build its subentry data.

    name_hint: preferred display name (e.g. from the river group picker).
    Falls back to the station page title, then to 'Station {station}'.
    """
    page_name, available = await api.detect_station(station)
    result: dict[str, Any] = {
        CONF_STATION: station,
        CONF_STATION_NAME: name_hint or page_name or f"Station {station}",
        CONF_AVAILABLE_SENSORS: available,
    }
    if coords := await api.station_coords(station):
        result[CONF_LATITUDE], result[CONF_LONGITUDE] = coords
    return result


def england_station_data(station: dict[str, Any]) -> dict[str, Any]:
    """The subentry data for an Environment Agency station from EnvironmentAgencyApi."""
    available = (
        [WATER_LEVEL]
        + (["discharge"] if station["flow_measure"] else [])
        + list(station["extra_measures"])
    )
    details = {"status": "active"}
    if station["catchment"]:
        details["catchment"] = station["catchment"]
    return {
        CONF_SOURCE: SOURCE_EA,
        CONF_STATION: station["station"],
        CONF_STATION_NAME: station["name"],
        CONF_AVAILABLE_SENSORS: available,
        CONF_LATITUDE: station["latitude"],
        CONF_LONGITUDE: station["longitude"],
        CONF_LEVEL_MEASURE: station["level_measure"],
        CONF_FLOW_MEASURE: station["flow_measure"],
        CONF_EXTRA_MEASURES: station["extra_measures"],
        CONF_RLOI_ID: station["rloi_id"],
        # The stage scale becomes the default flood thresholds (see thresholds.py)
        CONF_STATION_INFO: {"details": details, "levels": station["stage_scale"]},
    }


def scotland_station_data(
    station: dict[str, Any], level_ts: str, flow_ts: str | None, rain_ts: str | None = None
) -> dict[str, Any]:
    """The subentry data for a SEPA station and its time series."""
    return {
        CONF_SOURCE: SOURCE_SEPA,
        CONF_STATION: station["station"],
        CONF_STATION_NAME: station["name"],
        CONF_AVAILABLE_SENSORS: [WATER_LEVEL]
        + (["discharge"] if flow_ts else [])
        + (["rainfall"] if rain_ts else []),
        CONF_LATITUDE: station["latitude"],
        CONF_LONGITUDE: station["longitude"],
        CONF_LEVEL_TS: level_ts,
        CONF_FLOW_TS: flow_ts,
        CONF_RAIN_TS: rain_ts,
        CONF_STATION_INFO: {"details": {"river": station["river"]} if station["river"] else {}},
    }


def _found(country: str, station: dict[str, Any]) -> Found:
    """A station from the Environment Agency or SEPA, as a Found."""
    return Found(
        country,
        station["station"],
        station["name"],
        station["latitude"],
        station["longitude"],
        station["river"],
        station,
    )


class IrelandProvider(CountryProvider):
    """Ireland, from waterlevel.ie (OPW)."""

    source = SOURCE_OPW
    country_name = "Ireland"
    country_code = "IE"
    publisher = "Office of Public Works"
    attribution = (
        "Contains Irish Public Sector Information licensed under a Creative Commons Attribution"
        " 4.0 International (CC BY 4.0) licence (source http://waterlevel.ie — provided by the"
        " Office of Public Works.)"
    )
    licence = "Creative Commons Attribution 4.0"
    bounds = (51.3, -10.8, 55.5, -5.9)
    coordinator_class = WaterlevelCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = WaterlevelApi(async_get_clientsession(hass))

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        stations = await self.api.stations()
        return [
            Found(SOURCE_OPW, sid, name, lat, lon) for sid, (name, lat, lon) in stations.items()
        ]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        # A station typed in by its number has no name yet: the station's page gives it
        return await detect_station(self.api, found.ref, name_hint=found.name or None)


class EnglandProvider(CountryProvider):
    """England, from the Environment Agency's real-time flood-monitoring API."""

    source = SOURCE_EA
    country_name = "England"
    country_code = "GB"
    publisher = "Environment Agency"
    attribution = (
        "This uses Environment Agency flood and river level data from the real-time data API"
        " (Beta)."
    )
    licence = "Open Government Licence v3.0"
    bounds = (49.8, -6.5, 55.9, 1.9)
    coordinator_class = EnvironmentAgencyCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = EnvironmentAgencyApi(async_get_clientsession(hass))

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        stations = await self.api.stations_near(
            latitude, longitude, min(radius / 1000, MAX_EA_DISTANCE_KM)
        )
        return [_found(SOURCE_EA, item) for item in stations]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        # The station list leaves out some measures, so read the station itself
        station = await self.api.station(found.ref)
        # A station can stay listed as active long after its gauge stops reporting
        if station["level_measure"] not in await self.api.latest():
            raise StationNotFound(f"No recent reading for station {found.ref}")
        return england_station_data(station)


class ScotlandProvider(CountryProvider):
    """Scotland, from SEPA's time series service."""

    source = SOURCE_SEPA
    country_name = "Scotland"
    country_code = "GB"
    publisher = "SEPA"
    attribution = "Contains SEPA data © Scottish Environment Protection Agency and database right."
    licence = "Open Government Licence v3.0"
    bounds = (54.5, -8.8, 61.0, -0.6)
    coordinator_class = SepaCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = SepaApi(async_get_clientsession(hass))

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [_found(SOURCE_SEPA, item) for item in await self.api.stations()]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        level_ts, flow_ts = await self.api.station_series(found.ref)
        try:
            rain_ts = await self.api.rain_series(found.ref)
        except WaterlevelError:
            # The rain gauge is a bonus: a station is still added without it
            rain_ts = None
        return scotland_station_data(found.data, level_ts, flow_ts, rain_ts)
