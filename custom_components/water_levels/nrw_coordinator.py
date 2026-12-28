"""Wales: stations read from Natural Resources Wales with the user's own API key."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .api import Reading, WaterlevelAuthError
from .const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    NRW_KEY_URL,
    NRW_WEB_URL,
    SOURCE_NRW,
    TREND_RATE,
    WATER_LEVEL,
)
from .country import (
    CountryProvider,
    CountryStationCoordinator,
    Found,
    SharedFetch,
    auth_failed,
)
from .nrw_api import NrwApi

NRW_ATTRIBUTION = (
    "Contains Natural Resources Wales information © Natural Resources Wales and Database Right. "
    "All rights reserved."
)


class WalesCoordinator(CountryStationCoordinator):
    """Coordinator for one Welsh station's water level."""

    source = SOURCE_NRW
    manufacturer = "Natural Resources Wales"
    attribution = NRW_ATTRIBUTION
    # Levels are in metres on each gauge's own zero
    threshold_limits = (-10.0, 50.0)
    provider: WalesProvider

    @property
    def configuration_url(self) -> str | None:
        return NRW_WEB_URL

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        try:
            stations = await self.provider.stations.get()
        except WaterlevelAuthError as err:
            raise auth_failed(self.provider) from err
        reading: Reading | None = stations.get(self.station)
        data: dict[str, Any] = {WATER_LEVEL: self._keep_reading(WATER_LEVEL, reading)}
        if self.last_reading_time is None:
            raise self.no_reading()
        # NRW gives only the newest value, so the trend comes from those seen
        data[TREND_RATE] = self.trend_from_seen(reading)
        return data


class WalesProvider(CountryProvider):
    """Wales, from NRW. Needs the user's own key; one request serves every station."""

    source = SOURCE_NRW
    country_name = "Wales"
    country_code = "GB"
    publisher = "Natural Resources Wales"
    attribution = NRW_ATTRIBUTION
    licence = "Open Government Licence v3.0"
    bounds = (51.3, -5.4, 53.5, -2.6)
    needs_api_key = True
    # Nobody is asked for a key of their own now that the service has one
    reads_itself = False
    api_key_url = NRW_KEY_URL
    coordinator_class = WalesCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = NrwApi(async_get_clientsession(hass), lambda: self.api_key)
        self.stations: SharedFetch[dict[str, Reading]] = SharedFetch(self._latest, {})

    async def _latest(self) -> dict[str, Reading]:
        return {
            s["station"]: s["reading"]
            for s in await self.api.stations()
            if s["reading"] is not None
        }

    async def async_check_key(self) -> None:
        await self.api.check_key()

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [
            Found(SOURCE_NRW, s["station"], s["name"], s["latitude"], s["longitude"], data=s)
            for s in await self.api.stations(dt_util.utcnow())
        ]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        await self.api.station(found.ref)
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_AVAILABLE_SENSORS: [WATER_LEVEL],
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
            CONF_STATION_INFO: {"details": {}},
        }
