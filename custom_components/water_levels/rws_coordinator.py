"""Netherlands: stations read from Rijkswaterstaat's WaterWebservices."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .api import Reading, WaterlevelError
from .const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    RWS_WATERINFO_URL,
    SOURCE_NL,
    TREND_RATE,
    WATER_LEVEL,
)
from .coordinator import TREND_WINDOW, trend_rate
from .country import CountryProvider, CountryStationCoordinator, Found
from .rws_api import RwsApi

_LOGGER = logging.getLogger(__name__)


class NetherlandsCoordinator(CountryStationCoordinator):
    """Coordinator for one Dutch location's Water Level, Discharge and Water Temperature."""

    source = SOURCE_NL
    manufacturer = "Rijkswaterstaat"
    # Heights are metres on NAP, which runs from below sea level to Limburg's hills
    threshold_limits = (-50.0, 100.0)
    # A discharge-only location has no level
    reading_keys = (WATER_LEVEL, "discharge")
    provider: NetherlandsProvider

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # Rijkswaterstaat gives only the newest reading, so the trend is worked out from
        # the ones seen since Home Assistant started
        self._history: list[Reading] = []

    @property
    def configuration_url(self) -> str | None:
        # Waterinfo has no stable page per location, so the device links to its home page
        return RWS_WATERINFO_URL

    def _remember(self, level: Reading | None) -> None:
        """Add a new level to the history the trend is worked out from."""
        if level is None or any(seen.time == level.time for seen in self._history):
            return
        self._history = sorted([*self._history, level], key=lambda reading: reading.time)
        newest = self._history[-1].time
        self._history = [r for r in self._history if r.time >= newest - TREND_WINDOW]

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        try:
            latest = await self.provider.api.latest(self.station)
        except WaterlevelError as err:
            _LOGGER.debug("Failed to fetch station %s: %s", self.station, err)
            latest = {}
        data: dict[str, Any] = {}
        for key, quantity in (
            (WATER_LEVEL, "level"),
            ("discharge", "discharge"),
            ("water_temperature", "temperature"),
        ):
            if key in self.available_sensors:
                reading = latest.get(quantity, {}).get("reading")
                data[key] = self._keep_reading(key, reading)
        if self.last_reading_time is None:
            raise self.no_reading()
        self._remember(self._readings.get(WATER_LEVEL))
        data[TREND_RATE] = trend_rate(self._history)
        return data


class NetherlandsProvider(CountryProvider):
    """The Netherlands, from Rijkswaterstaat's open data. A station is a location."""

    source = SOURCE_NL
    country_name = "Netherlands"
    country_code = "NL"
    publisher = "Rijkswaterstaat"
    attribution = "Source: Rijkswaterstaat (waterinfo.rws.nl)."
    licence = "Public domain"
    bounds = (50.7, 3.3, 53.6, 7.3)
    coordinator_class = NetherlandsCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = RwsApi(async_get_clientsession(hass))

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [
            Found(SOURCE_NL, s["station"], s["name"], s["latitude"], s["longitude"], data=s)
            for s in await self.api.stations()
        ]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        sensors, details = await self.api.sensors(found.ref, dt_util.utcnow())
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_AVAILABLE_SENSORS: sensors,
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
            CONF_STATION_INFO: {"details": details},
        }
