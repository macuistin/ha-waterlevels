"""Sweden: stations read from SMHI's open hydrological observations."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .api import WaterlevelError
from .const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    SMHI_STATION_PAGE_URL,
    SOURCE_SE,
)
from .country import CountryProvider, CountryStationCoordinator, Found
from .smhi_api import SmhiApi

_LOGGER = logging.getLogger(__name__)
SMHI_ATTRIBUTION = "Source: SMHI (Swedish Meteorological and Hydrological Institute)."


class SwedenCoordinator(CountryStationCoordinator):
    """Coordinator for one Swedish station's Discharge."""

    source = SOURCE_SE
    manufacturer = "SMHI"
    attribution = SMHI_ATTRIBUTION
    # A Swedish station has a discharge and no level
    reading_keys = ("discharge",)
    provider: SwedenProvider

    @property
    def configuration_url(self) -> str | None:
        return SMHI_STATION_PAGE_URL.format(station=self.station)

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        try:
            readings = await self.provider.api.readings(self.station)
        except WaterlevelError as err:
            _LOGGER.debug("Failed to fetch station %s: %s", self.station, err)
            readings = []
        data = {"discharge": self._keep_reading("discharge", readings[-1] if readings else None)}
        if self.last_reading_time is None:
            raise self.no_reading()
        return data


class SwedenProvider(CountryProvider):
    """Sweden, from SMHI's open data. A station is one request."""

    source = SOURCE_SE
    country_name = "Sweden"
    country_code = "SE"
    publisher = "SMHI"
    attribution = SMHI_ATTRIBUTION
    licence = "CC BY 4.0"
    bounds = (55.0, 10.9, 69.1, 24.2)
    coordinator_class = SwedenCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = SmhiApi(async_get_clientsession(hass))

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [
            Found(
                SOURCE_SE,
                s["station"],
                s["name"],
                s["latitude"],
                s["longitude"],
                s["river"],
                data=s,
            )
            for s in await self.api.stations()
        ]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        await self.api.check(found.ref, dt_util.utcnow())
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_AVAILABLE_SENSORS: ["discharge"],
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
            CONF_STATION_INFO: {"details": {"catchment": found.river} if found.river else {}},
        }
